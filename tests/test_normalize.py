import pytest

from co_extract import normalize as n


@pytest.mark.parametrize("raw,want", [
    ("(17,180.23)", -17180.23), ("$ (18,542.00)", -18542.0), ("-$35,209.00", -35209.0), ("$1,779.00", 1779.0),
    (780000, 780000.0), ("$0", 0.0), ("n/a", None), (None, None), (True, None), (float("nan"), None),
])
def test_number(raw, want):
    assert n.number(raw) == want


@pytest.mark.parametrize("raw,want", [("( 90 )", 90), ("-4", -4), (0, 0), ("20 days", 20), (2.5, None), (None, None)])
def test_days_brackets_are_not_a_minus_sign(raw, want):
    assert n.days(raw) == want


@pytest.mark.parametrize(
    "raw,want", [("SIX", "6"), ("02", "2"), ("CO No. 3", "3"), ("3A", "3A"), ("0", "0"), (None, None)]
)
def test_change_order_number(raw, want):
    assert n.co_number(raw) == want


@pytest.mark.parametrize("raw,want", [
    ("10/14/19", "2019-10-14"), ("April 11, 2025", "2025-04-11"), ("2025-11-05", "2025-11-05"),
    ("2025-02-30", None), ("soon", None)])
def test_date(raw, want):
    assert n.iso_date(raw) == want


@pytest.mark.parametrize("raw", [None, [], "text", {}, {"fields": 3, "checks": "x"}, {"fields": {"amount": [1]}},
                                 {"checks": {"signatures": [1, None], "line_items": ["a", None]}}])
def test_clean_survives_bad_replies(raw):
    assert set(n.clean(raw)["values"].values()) == {None}
