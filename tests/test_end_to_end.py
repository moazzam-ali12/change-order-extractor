"""Runs the real command against a small stand-in for the LLM API. No key or internet needed."""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from common import ROOT, correct, gold, source

from co_extract import FIELDS, llm, reader

GOLD = gold()


class Api(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append((self.path, self.headers["Authorization"], body))
        code, reply = self.server.script(len(self.server.seen), body)
        data = json.dumps({"choices": [{"message": {"content": reply}}]} if code == 200 else {"error": reply}).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


@pytest.fixture
def api():
    server = HTTPServer(("127.0.0.1", 0), Api)
    server.seen = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()


def command(api, arg, stdin=None, **env):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "LLM_API_KEY": "test-key", "NO_PROXY": "127.0.0.1",
           "LLM_BASE_URL": f"http://127.0.0.1:{api.server_port}/v1", **env}
    return subprocess.run([sys.executable, "-m", "co_extract", str(arg)], cwd=ROOT, env=env, input=stdin,
                          capture_output=True, text=True, encoding="utf-8")


def answer(name):
    item = GOLD[name]
    return json.dumps({"is_change_order": True, "fields": item["fields"], "checks": item["checks"]})


@pytest.mark.parametrize("name", [n for n in GOLD if n.startswith("CO-")])
def test_samples(api, name):
    """If the model reads the page correctly, the pipeline must keep the values and set the right flag."""
    path = source(name)
    if path is None:
        pytest.skip("sample PDFs are not in the repo, see README")
    api.script = lambda n, body: (200, answer(name))
    r = command(api, path)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert all(correct(f, out[f]["value"], GOLD[name]) for f in FIELDS)
    assert out["needs_review"] == GOLD[name]["needs_review"], r.stderr
    first, second = (b["messages"][1]["content"] for _, _, b in api.seen)
    assert any(p["type"] == "image_url" for p in first)
    assert not any("TEXT" in p.get("text", "") for p in second)   # second reading sees images only


def test_pasted_text_on_stdin(api):
    api.script = lambda n, body: (200, answer("text-01-credit"))
    r = command(api, "-", stdin=source("text-01-credit").read_text())
    out = json.loads(r.stdout)
    assert out["amount"]["value"] == -12400 and out["schedule_impact_days"]["value"] == -4
    path, auth, _ = api.seen[0]
    assert path == "/v1/chat/completions" and auth == "Bearer test-key"


def test_recovers_from_busy_server_missing_json_mode_and_bad_json(api):
    good = "```json\n" + answer("text-01-credit") + "\n```"
    steps = {1: (429, "slow down"), 2: (400, "response_format is not supported"), 3: (200, "Sure! Here you go")}
    api.script = lambda n, body: steps.get(n, (200, good))
    r = command(api, source("text-01-credit"))
    assert r.returncode == 0 and json.loads(r.stdout)["needs_review"] is False
    assert "response_format" not in api.seen[-1][2]


def test_errors_are_clear_and_never_show_the_key(api, tmp_path):
    api.script = lambda n, body: (401, "bad key test-key")
    r = command(api, source("text-01-credit"))
    assert r.returncode == 1 and r.stdout == "" and "401" in r.stderr and "test-key" not in r.stderr
    empty = tmp_path / "empty.txt"
    empty.write_text("")
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4 nonsense")
    for bad in (empty, broken, tmp_path / "missing.pdf"):
        r = command(api, bad)
        assert r.returncode == 1 and r.stdout == "" and r.stderr.startswith("error:")


def test_anthropic_settings(monkeypatch):
    for name in ("LLM_MODEL", "LLM_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(llm.AuthError, match="Anthropic key"):
        llm.Client(key="sk-ant-example")   # refused before anything is sent to OpenAI
    client = llm.Client(key="sk-ant-example", base_url="https://api.anthropic.com/v1/")
    assert client.model.startswith("claude-") and not client.json_mode and client.extra["max_tokens"]


def test_typed_in_form_boxes_are_read():
    path = source("CO-05")
    if path is None:
        pytest.skip("sample PDFs are not in the repo, see README")
    assert "SR 530 Utility Crossing" in reader.load(path).pages[1].text
