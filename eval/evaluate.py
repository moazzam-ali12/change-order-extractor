"""Compare real outputs with the answer key. Writes eval/results.md."""
import json

from common import FIELDS, ROOT, THRESHOLD, auroc, correct, gold, table


def main():
    rows, wrong, invented, flags, docs = [], [], [], [], 0
    groups = {"The 6 samples": [], "My own test texts": []}
    for name, item in gold().items():
        path = next((p for p in (ROOT / "outputs" / f"{name}.json", ROOT / "outputs/fixtures" / f"{name}.json")
                     if p.exists()), None)
        if not path:
            continue
        docs += 1
        out = json.loads(path.read_text(encoding="utf-8"))
        for f in FIELDS:
            value, score = out[f]["value"], out[f]["confidence"]
            ok = correct(f, value, item)
            rows.append((score, ok))
            groups["The 6 samples" if name.startswith("CO-") else "My own test texts"].append(ok)
            if not ok:
                want = item["fields"][f]["value"]
                wrong.append(f"- {name} `{f}`: got `{value}`, expected `{want}` (score {score:.2f})")
                invented += [f"{name}.{f}"] if want is None else []
        flags.append((name, out["needs_review"], item["needs_review"]))
    if not docs:
        print("No outputs yet. Run: make samples")
        return 1
    n = len(rows)
    trusted = [ok for s, ok in rows if s >= THRESHOLD]
    a = auroc(rows)
    report = [
        "# Results", "", f"{docs} documents, {n} fields. Small sample, so read these numbers with care.", "",
        f"- Fields right: {sum(ok for _, ok in rows)}/{n} ({sum(ok for _, ok in rows) / n:.0%})",
        *[f"  - {g}: {sum(v)}/{len(v)}" for g, v in groups.items() if v],
        f"- Right among fields scoring {THRESHOLD:.2f} or more: {sum(trusted)}/{len(trusted)}",
        f"- Values given where the document has none: {len(invented)}",
        f"- AUROC of the score: {'not defined (needs both right and wrong fields)' if a is None else f'{a:.2f}'}",
        f"- Brier score (0 is best): {sum((s - ok) ** 2 for s, ok in rows) / n:.3f}",
        "", "## Do the scores match reality?", "", table(rows), "", "## Wrong fields", "",
        *(wrong or ["None."]), "", "## Review flag", "", "| Document | Got | Expected |", "|---|---|---|",
        *[f"| {d} | {g} | {w} |" for d, g, w in flags], ""]
    text = "\n".join(report)
    (ROOT / "eval/results.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
