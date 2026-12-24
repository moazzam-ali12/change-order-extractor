"""A small client for any OpenAI-compatible chat API."""
import json
import os
import re
import time
from pathlib import Path

import requests

DEFAULT_MODEL = "gpt-5.6-terra"
ANTHROPIC_MODEL = "claude-sonnet-5-6"
MAX_TOKENS = 8000   # Anthropic's API requires an explicit limit; the OpenAI default is fine
TIMEOUT = 240       # seconds; a request with several page images can take a while
RETRIES = 4         # for network errors, 408/409/429 and 5xx, with exponential back-off


class LLMError(Exception):
    pass


class AuthError(LLMError):
    """The key was refused, so trying more files is pointless."""


def load_dotenv(path=".env"):
    """Read KEY=VALUE lines. Real environment variables win."""
    p = Path(path)
    if p.is_file():
        for line in p.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


class Client:
    def __init__(self, key=None, base_url=None, model=None):
        self.key = key or os.environ.get("LLM_API_KEY", "")
        self.base_url = (base_url or os.environ.get("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        anthropic = "anthropic.com" in self.base_url
        self.model = model or os.environ.get("LLM_MODEL") or (ANTHROPIC_MODEL if anthropic else DEFAULT_MODEL)
        if "openrouter" in self.base_url and "/" not in self.model:
            self.model = "openai/" + self.model
        if not self.key:
            raise LLMError("LLM_API_KEY is not set (see .env.example)")
        # Stop before sending a key to the wrong company.
        if self.key.startswith("sk-ant-") and "api.openai.com" in self.base_url:
            raise AuthError("this is an Anthropic key, but LLM_BASE_URL points to OpenAI. "
                            "Set LLM_BASE_URL=https://api.anthropic.com/v1")
        self.extra = {"max_tokens": MAX_TOKENS} if anthropic else {}
        self.json_mode = not anthropic   # Anthropic's compatible API refuses json_object

    def ask(self, system, content):
        """Send one request and return the JSON object in the reply."""
        messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
        for _ in range(2):
            reply = self._post(messages)
            try:
                return parse_json(reply)
            except ValueError:
                messages += [{"role": "assistant", "content": reply or "(empty)"},
                             {"role": "user", "content": "That was not one valid JSON object. Send only the JSON."}]
        raise LLMError("the model did not return valid JSON")

    def _post(self, messages):
        problem = "no reply"
        for attempt in range(RETRIES):
            body = {"model": self.model, "messages": messages, **self.extra}
            if self.json_mode:
                body["response_format"] = {"type": "json_object"}
            try:
                r = requests.post(f"{self.base_url}/chat/completions", json=body, timeout=TIMEOUT,
                                  headers={"Authorization": f"Bearer {self.key}"})
            except requests.RequestException as e:
                problem = f"cannot reach {self.base_url} ({type(e).__name__})"
                time.sleep(2 ** attempt)
                continue
            if r.status_code == 200:
                try:
                    return r.json()["choices"][0]["message"]["content"] or ""
                except (ValueError, KeyError, IndexError, TypeError) as e:
                    raise LLMError("unexpected reply format from the API") from e
            detail = r.text[:300].replace(self.key, "***")
            problem = f"API error {r.status_code} for model {self.model}: {detail}"
            if r.status_code == 400 and self.json_mode:
                self.json_mode = False   # some providers have no JSON mode, so try once without it
                continue
            if r.status_code in (401, 403):
                raise AuthError(problem)
            if r.status_code not in (408, 409, 429) and r.status_code < 500:
                break
            time.sleep(2 ** attempt)
        raise LLMError(problem)


def parse_json(text):
    text = re.sub(r"^\s*```(?:json)?|```\s*$", "", text or "")
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object")
    return json.loads(text[start:end + 1])
