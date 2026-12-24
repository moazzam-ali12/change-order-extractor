"""Test the scoring on its own, without a model. Writes eval/stress.md.

It replays the answer key as if it were the model's reply, then plants one error at a time and
looks at whether the score drops and the document gets flagged. This says nothing about how often
a model makes such errors. For that, see evaluate.py.
"""
import copy

from common import FIELDS, ROOT, THRESHOLD, auroc, correct, gold, source, table

from co_extract import pipeline, reader

FAKE = {"project_name": "Riverside Tower Phase Two", "contract_number": "ZX-90417", "change_order_number": "41",
        "date": "2021-08-19", "requested_by": "Harold Whitcombe", "amount": 53219.44, "schedule_impact_days": 37,
        "description": "Install rooftop solar panels and battery storage."}


def replay(item):
    return {"is_change_order": any(f["value"] is not None for f in item["fields"].values()),
            "fields": copy.deepcopy(item["fields"]), "checks": copy.deepcopy(item["checks"])}


def plant(item, field, value, quote, both):
    first, second = replay(item), replay(item)
    for r in (first, second) if both else (first,):
        r["fields"][field] = {"value": value, "evidence": quote}
    return first, second


def cases():
    for name, item in gold().items():
        path = source(name)
        if not path:
            continue
        doc = reader.load(path)
        yield "no error", name, None, item, doc, replay(item), replay(item)
        if not replay(item)["is_change_order"]:
            continue
        for f, fake in FAKE.items():
            yield "invented, one reading", name, f, item, doc, *plant(item, f, fake, str(fake), False)
            yield "invented, both readings", name, f, item, doc, *plant(item, f, fake, str(fake), True)
            if item["fields"][f]["value"] is not None:
                yield "missed, one reading", name, f, item, doc, *plant(item, f, None, "", False)
        for f, d in item.get("distractors", {}).items():
            kind = "wrong number from the page"
            yield f"{kind}, one reading", name, f, item, doc, *plant(item, f, d["value"], d["evidence"], False)
            yield f"{kind}, both readings", name, f, item, doc, *plant(item, f, d["value"], d["evidence"], True)


def main():
    rows, kinds, slipped = [], {}, []
    for kind, name, field, item, doc, first, second in cases():
        out, _ = pipeline.assemble(first, second, doc)
        if field is None:
            rows += [(out[f]["confidence"], correct(f, out[f]["value"], item)) for f in FIELDS]
            continue
        score = out[field]["confidence"]
        rows.append((score, False))
        kinds.setdefault(kind, []).append((score, score < THRESHOLD, out["needs_review"]))
        if not out["needs_review"]:
            slipped.append(f"- {name} `{field}` = `{out[field]['value']}` ({kind}, score {score:.2f})")
    lines = ["# Stress test of the confidence score", "",
             "Planted errors, no model involved. It shows what the score can and cannot notice.", "",
             "| Planted error | Cases | Average score | Score below threshold | Document flagged |",
             "|---|---|---|---|---|"]
    for kind, v in kinds.items():
        n = len(v)
        average, low, flagged = sum(x[0] for x in v) / n, sum(x[1] for x in v), sum(x[2] for x in v)
        lines.append(f"| {kind} | {n} | {average:.2f} | {low}/{n} | {flagged}/{n} |")
    lines += ["", f"AUROC, right fields against planted errors: {auroc(rows):.2f}", "", table(rows), "",
              "## Errors that got through without a flag", "", *(slipped or ["None."]), ""]
    text = "\n".join(lines)
    (ROOT / "eval/stress.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
