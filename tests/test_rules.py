"""Each test starts from a correct reading and breaks one thing."""
import copy
from datetime import date

import jsonschema
import pytest

from co_extract import pipeline
from co_extract.reader import Document, Page

TEXT = """CHANGE ORDER NO. 4  Date: 05/06/2026  Project: Oak Hall  Contract No: OH-12
Requested by: Dana Reed. Replace the west windows.
Contract sum before 100,000.00 this change 5,000.00 new contract sum 105,000.00
Contract time increased by 10 days."""
TODAY = date(2026, 6, 1)


def reading(**values):
    base = {
        "project_name": ("Oak Hall", "Project: Oak Hall"), "contract_number": ("OH-12", "Contract No: OH-12"),
        "change_order_number": ("4", "CHANGE ORDER NO. 4"), "date": ("2026-05-06", "Date: 05/06/2026"),
        "requested_by": ("Dana Reed", "Requested by: Dana Reed"),
        "description": ("Replace the west windows", "Replace the west windows"),
        "amount": (5000, "this change 5,000.00"), "schedule_impact_days": (10, "increased by 10 days"),
        "approval_status": ("approved", "")}
    fields = {k: {"value": values.get(k, v), "evidence": q} for k, (v, q) in base.items()}
    return {"is_change_order": True, "fields": fields, "checks": {
        "contract_sum_before": 100000, "contract_sum_after": 105000, "line_items": [],
        "signatures": [{"party": "Owner", "signed": True, "date": "2026-05-07"}]}}


def run(first, second=None, text=TEXT, scanned=False):
    return pipeline.assemble(first, second or copy.deepcopy(first), Document([Page(1, text, scanned)]), TODAY)


def test_clean_document_passes():
    out, reasons = run(reading())
    assert reasons == [] and out["needs_review"] is False
    assert min(out[f]["confidence"] for f in out if f != "needs_review") >= 0.9


def test_wrong_total_is_flagged():
    r = reading()
    r["checks"]["contract_sum_after"] = 121000
    out, reasons = run(r)
    assert out["needs_review"] and any("105,000.00" in x for x in reasons)
    assert out["amount"]["confidence"] < 0.7
    assert out["amount"]["value"] == 5000   # reported as written, never "fixed"


def test_wrong_sign_is_flagged():
    out, _ = run(reading(amount=-5000))
    assert out["needs_review"] and out["amount"]["confidence"] < 0.7


def test_breakdown_mismatch_is_flagged():
    r = reading()
    r["checks"]["line_items"] = [3000, 2460]
    assert any("breakdown" in x for x in run(r)[1])


def test_approved_without_signature_is_flagged():
    r = reading()
    r["checks"]["signatures"].append({"party": "Contractor", "signed": False, "date": None})
    out, reasons = run(r)
    assert any("not signed by Contractor" in x for x in reasons) and out["approval_status"]["confidence"] < 0.7


@pytest.mark.parametrize("field,value,word", [
    ("date", "2031-01-01", "plausible"), ("schedule_impact_days", 5000, "three years"),
    ("amount", 80000, "half"), ("project_name", None, "not found")])
def test_range_and_missing_rules(field, value, word):
    assert any(word in x for x in run(reading(**{field: value}))[1])


def test_signature_before_change_order_date_is_flagged():
    r = reading()
    r["checks"]["signatures"][0]["date"] = "2026-05-01"
    assert any("before the change order date" in x for x in run(r)[1])


def test_readings_that_differ_lower_confidence():
    out, _ = run(reading(), reading(schedule_impact_days=20))
    assert out["schedule_impact_days"]["confidence"] < 0.7 and out["needs_review"]


def test_value_absent_from_document_scores_low_even_if_both_readings_agree():
    out, _ = run(reading(contract_number="ZX-999"))
    assert out["contract_number"]["confidence"] < 0.7


def test_consistent_sums_cannot_rescue_an_amount_that_is_not_in_the_text():
    r = reading(amount=7000)
    r["checks"]["contract_sum_after"] = 107000
    assert run(r)[0]["amount"]["confidence"] < 0.7


def test_null_next_to_a_visible_label_scores_low():
    out, _ = run(reading(contract_number=None))
    assert out["contract_number"] == {"value": None, "confidence": 0.6}


def test_scan_that_cannot_be_checked_goes_to_review():
    assert run(reading(), text="", scanned=True)[0]["needs_review"]


def test_failed_second_reading_still_gives_an_answer():
    out, _ = pipeline.assemble(reading(), None, Document([Page(1, TEXT)], ["second reading failed"]), TODAY)
    assert out["amount"]["value"] == 5000 and out["needs_review"]


def test_other_documents_give_all_nulls():
    r = reading()
    r["is_change_order"] = False
    out, _ = run(r)
    assert out["needs_review"] and all(out[f]["value"] is None for f in out if f != "needs_review")


def test_one_stray_no_does_not_discard_the_document():
    no = reading()
    no["is_change_order"] = False
    for first, second in ((no, reading()), (reading(), no)):
        out, reasons = run(first, second)
        assert out["amount"]["value"] == 5000 and out["needs_review"]
        assert any("disagree" in x for x in reasons)


def test_schema_rejects_bad_output():
    out, _ = run(reading())
    for field, bad in (("date", "05/06/2026"), ("amount", "5000"), ("approval_status", "maybe")):
        broken = copy.deepcopy(out)
        broken[field]["value"] = bad
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(broken, pipeline.schema())
