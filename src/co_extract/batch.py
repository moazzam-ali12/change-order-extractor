"""python -m co_extract.batch <input folder> <output folder>"""
import json
import sys
from pathlib import Path

from . import llm, pipeline, reader


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("usage: python -m co_extract.batch <input folder> <output folder>", file=sys.stderr)
        return 2
    llm.load_dotenv()
    source, target = Path(args[0]), Path(args[1])
    files = sorted(p for p in source.iterdir() if p.suffix.lower() in (".pdf", ".txt"))
    if not files:
        print(f"error: no .pdf or .txt files in {source}", file=sys.stderr)
        return 1
    target.mkdir(parents=True, exist_ok=True)
    failed = 0
    try:
        client = llm.Client()
    except llm.LLMError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"Model: {client.model}")
    for f in files:
        try:
            result, reasons = pipeline.run(f, client)
        except llm.AuthError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        except (reader.ReadError, llm.LLMError) as e:
            failed += 1
            print(f"{f.name}: failed: {e}", file=sys.stderr)
            continue
        (target / f"{f.stem}.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{f.name}: {'needs review' if reasons else 'ok'}")
        for r in reasons:
            print(f"    - {r}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
