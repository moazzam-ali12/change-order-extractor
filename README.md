# Change-order extractor

Turns a messy construction change order (PDF or pasted text) into checked JSON.

## Run it

```bash
make setup                          # once: creates .venv and installs packages, including pytest (Python 3.10+)
export LLM_API_KEY=...              # or copy .env.example to .env and fill it in
export LLM_BASE_URL=https://api.openai.com/v1
make extract FILE=path/to/file.pdf  # JSON on stdout, reasons for review on stderr
```

Any OpenAI-compatible API works. The model must accept images. The default is `gpt-5.6-terra`
(`claude-sonnet-5-6` when `LLM_BASE_URL` is `https://api.anthropic.com/v1`); set `LLM_MODEL` to use another one. For pasted text, use `make extract FILE=-` and paste.

On Windows, double-click `run_windows.bat` to set up, test and run the samples. Or, without `make`:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.venv\Scripts\python -m co_extract path\to\file.pdf
```

## Output

```json
{ "amount": {"value": -18542.0, "confidence": 0.99}, "...": "...", "needs_review": false }
```

Every field is always present. A field that is not in the document has `"value": null`, and its
confidence then says how sure we are that it is absent. Full schema:
[`schema/change_order.schema.json`](schema/change_order.schema.json).

## How it works

| Step | File |
|---|---|
| Read the text and draw each page as an image | `reader.py` |
| Ask the model twice: text and images, then images only | `extract.py`, `llm.py` |
| Clean numbers, dates and statuses | `normalize.py` |
| Score each field from evidence | `confidence.py` |
| Check sums, dates, ranges and signatures | `validate.py` |

## Other commands

| Command | What it does |
|---|---|
| `make test` | Automated tests. No API key needed |
| `make samples` | Runs `samples/` and the text fixtures, and saves JSON in `outputs/` |
| `make eval` | Compares `outputs/` with the answer key in `eval/gold/` |
| `make stress` | Plants errors to test the scoring. No API key needed |

The six sample PDFs hold real names, emails and signatures, so they are git-ignored. Put them in
`samples/` to run `make samples`. Tests that need them are skipped if they are missing.

See [WRITEUP.md](WRITEUP.md) for the approach and failure modes.
