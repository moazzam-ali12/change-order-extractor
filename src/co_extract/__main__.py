"""python -m co_extract <file>   (use - to paste text on stdin)"""
import json
import sys

from . import llm, pipeline, reader


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m co_extract <file.pdf | file.txt | ->", file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    llm.load_dotenv()
    try:
        result, reasons = pipeline.run(args[0], llm.Client())
    except (reader.ReadError, llm.LLMError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    for r in reasons:
        print(f"review: {r}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
