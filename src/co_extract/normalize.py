"""Turn whatever the model wrote into clean, comparable values."""
import math
import re
from datetime import date, datetime

EMPTY = {"", "null", "none", "n/a", "na", "unknown", "not stated", "not specified", "not provided", "-"}
WORDS = {w: i for i, w in enumerate([
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"])}
STATUS = {"approved": "approved", "executed": "approved", "accepted": "approved", "pending": "pending",
          "unsigned": "pending", "not approved": "pending", "rejected": "rejected", "denied": "rejected"}


def text(v):
    if v is None or isinstance(v, (dict, list, bool)):
        return None
    v = re.sub(r"\s+", " ", str(v)).strip()
    return None if v.lower() in EMPTY else v


def number(v):
    if v is None or isinstance(v, (bool, list, dict)):
        return None
    if isinstance(v, (int, float)):
        return round(float(v), 2) if math.isfinite(v) else None
    s = str(v).strip()
    negative = bool(re.match(r"^\$?\s*[-\u2212(]", s)) or s.endswith("-")
    m = re.search(r"\d[\d,]*(?:\.\d+)?|\.\d+", s)
    if not m:
        return None
    n = round(float(m.group().replace(",", "")), 2)
    return -n if negative else n


def days(v):
    # "(90)" is how forms print the days blank, so brackets are not a minus sign here.
    n = number(v.strip().lstrip("(") if isinstance(v, str) else v)
    return int(n) if n is not None and n == int(n) else None


def iso_date(v):
    s = text(v)
    if not s:
        return None
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s)
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y", "%m-%d-%y", "%B %d, %Y", "%b %d, %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def as_date(v):
    s = iso_date(v)
    return date.fromisoformat(s) if s else None


def co_number(v):
    s = text(v)
    if not s:
        return None
    s = re.sub(r"^(change order|co|no|number|#|\.|:|\s)+", "", s, flags=re.I) or s
    if s.lower() in WORDS:
        return str(WORDS[s.lower()])
    return s.lstrip("0") or "0" if re.fullmatch(r"\d+", s) else s


def status(v):
    return STATUS.get((text(v) or "").lower())


NORMALIZERS = {
    "project_name": text, "contract_number": text, "change_order_number": co_number, "date": iso_date,
    "requested_by": text, "description": text, "amount": number, "schedule_impact_days": days,
    "approval_status": status,
}


def clean(raw):
    """Model reply -> {"is_change_order", "values", "evidence", "checks"}. Tolerates bad shapes."""
    raw = raw if isinstance(raw, dict) else {}
    fields = raw.get("fields") if isinstance(raw.get("fields"), dict) else {}
    checks = raw.get("checks") if isinstance(raw.get("checks"), dict) else {}
    values, evidence, unreadable = {}, {}, []
    for name, fn in NORMALIZERS.items():
        item = fields.get(name)
        item = item if isinstance(item, dict) else {"value": item}
        values[name] = fn(item.get("value"))
        evidence[name] = text(item.get("evidence")) or ""
        if values[name] is None and text(item.get("value")):
            unreadable.append(name)
    money = ("original_contract_sum", "net_previous_changes", "contract_sum_before", "contract_sum_after")
    items = checks.get("line_items") if isinstance(checks.get("line_items"), list) else []
    signatures = checks.get("signatures") if isinstance(checks.get("signatures"), list) else []
    return {
        "is_change_order": raw.get("is_change_order") is not False,
        "values": values, "evidence": evidence, "unreadable": unreadable,
        "checks": {
            **{k: number(checks.get(k)) for k in money},
            "line_items": [n for n in map(number, items) if n],
            "contract_date": as_date(checks.get("contract_date")),
            "signatures": [{"party": text(s.get("party")) or "unknown", "signed": s.get("signed") is True,
                            "date": as_date(s.get("date"))} for s in signatures if isinstance(s, dict)],
        },
    }
