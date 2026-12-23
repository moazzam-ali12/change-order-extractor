"""Ties the steps together: read -> ask twice -> clean -> score -> validate -> JSON."""
import json
from functools import lru_cache
from pathlib import Path

import jsonschema

from . import FIELDS, confidence, extract, normalize, reader, validate

SCHEMA = Path(__file__).resolve().parents[2] / "schema" / "change_order.schema.json"


@lru_cache
def schema():
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


def assemble(raw_first, raw_second, doc, today=None):
    """Everything after the model calls. Returns (result, reasons)."""
    first = normalize.clean(raw_first)
    second = normalize.clean(raw_second) if raw_second is not None else None
    doubts = []
    if second is not None and first["is_change_order"] != second["is_change_order"]:
        # One stray "no" must not throw a whole document away. Keep the reading that says yes, and flag it.
        doubts.append("the two readings disagree on whether this is a change order")
        if second["is_change_order"]:
            first, second = second, first
    elif not first["is_change_order"]:
        for reading in (first, second):
            if reading is not None:
                reading["values"] = dict.fromkeys(FIELDS)
    # Values come from one reading. The other one can only lower trust, never replace a value.
    maths, problems = validate.check_maths(first["values"]["amount"], first["checks"])
    scores = confidence.score_all(first, second, doc, maths)
    reasons = doubts + validate.validate(first, scores, doc, problems, today)
    if second is not None and first["is_change_order"]:
        _, extra = validate.check_maths(first["values"]["amount"], second["checks"])
        reasons += [f"second reading: {p}" for p in extra if p not in reasons]
    result = {n: {"value": first["values"][n], "confidence": scores[n]} for n in FIELDS}
    result["needs_review"] = bool(reasons)
    jsonschema.validate(result, schema())
    return result, reasons


def run(path, client):
    doc = reader.load(path)
    return assemble(*extract.read_twice(client, doc), doc)
