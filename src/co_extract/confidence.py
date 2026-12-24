"""Score each field from evidence. The model is never asked how sure it is.

score = 0.55
        + 0.25 if both readings agree      - 0.25 if they differ
        + 0.15 if the document backs it    - 0.20 if it should but does not
                                           - 0.15 if a scan makes it impossible to check
        + 0.10 if the arithmetic agrees    - 0.30 if it disagrees             (amount only)
"""
import re
from datetime import date

from .normalize import WORDS

BASE = 0.55
AGREE, DIFFER = 0.25, -0.25
BACKED, NOT_BACKED, UNCHECKABLE = 0.15, -0.20, -0.15
MATH_OK, MATH_BAD = 0.10, -0.30
THRESHOLD = 0.70   # below this a field goes to review
# All weights and match thresholds below were set by hand, not fitted (see WRITEUP.md).

LABELS = {  # a label with a value next to it means "null" is probably a miss
    "contract_number": r"contract\s*(?:no|number|#)\s*[.:]*\s*(?=[\w-]*\d)[\w-]{3,}",
    "change_order_number": r"change\s*order\s*(?:no|number|#)\s*[.:]*\s*\d+",
}
STOP = {"the", "a", "an", "of", "to", "and", "or", "in", "on", "for", "is", "be", "will", "this", "that", "with",
        "by", "from", "at", "as", "it", "its", "are", "was"}


def tokens(s):
    return re.findall(r"[a-z0-9]+", str(s).lower())


def overlap(needle, haystack):
    """Share of the meaningful words in needle that are also in haystack."""
    want = {t for t in tokens(needle) if t not in STOP}
    return len(want & set(tokens(haystack))) / len(want) if want else 0.0


def same(name, a, b):
    if a is None or b is None:
        return a is b
    # Names and descriptions are paraphrased between readings, so they match on shared words, not exactly.
    if name in ("project_name", "requested_by"):
        return max(overlap(a, b), overlap(b, a)) >= 0.75
    if name == "description":
        return max(overlap(a, b), overlap(b, a)) >= 0.40
    if name == "contract_number":
        return "".join(tokens(a)) == "".join(tokens(b))
    return a == b


def _numbers(s):
    return {round(float(n.replace(",", "")), 2) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def _date_forms(iso):
    d = date.fromisoformat(iso)
    m, y = d.strftime("%B"), d.year
    forms = [iso]
    for yy in (str(y), f"{y % 100:02d}"):
        for sep in "/-.":
            forms += [f"{d.month}{sep}{d.day}{sep}{yy}", f"{d.month:02d}{sep}{d.day:02d}{sep}{yy}"]
    return forms + [f"{name} {d.day}, {y}" for name in (m, m[:3])] + [f"{d.day} {m} {y}"]


def backed(name, value, quote, doc):
    """True, False, or None when it cannot be checked (scan or handwriting)."""
    text = re.sub(r"\s+", " ", doc.text).lower()
    scanned = any(p.scanned or not p.text.strip() for p in doc.pages)
    if name in ("project_name", "requested_by"):
        ok = overlap(value, text) >= 0.8
    elif name == "description":
        ok = overlap(value, text) >= 0.7
    elif name == "amount":
        ok = abs(value) in _numbers(text)
    elif name == "date":
        ok = any(re.search(rf"(?<!\d){re.escape(f.lower())}(?!\d)", text) for f in _date_forms(value))
    elif name == "contract_number":
        # It must sit close after the words "contract no/number", not just anywhere.
        ok = any(value.lower() in m.group(1)
                 for m in re.finditer(r"contract\s*(?:no|number|#)(.{0,60})", text))
    else:
        # Small numbers appear everywhere, so the model's quote itself must be real and contain it.
        real = overlap(quote, text) >= 0.8 and bool(tokens(quote))
        q = quote.lower()
        found = _numbers(q) | {WORDS[t] for t in tokens(q) if t in WORDS}
        if name == "schedule_impact_days":
            ok = real and (abs(value) in found or
                           (value == 0 and re.search(r"unchanged|no change|not change|zero|\bno\b", q) is not None))
        else:
            ok = real and (str(value).lower() in tokens(q) or (value.isdigit() and int(value) in found))
    return True if ok else (None if scanned else False)


STATUS_WORDS = {
    "approved": r"(?<!not )(approved|executed|accepted)",
    "rejected": r"reject|denied|declined|turned.{0,4}down",
}


def status_check(value, signatures, quote, doc):
    if not signatures or value == "rejected":   # no signature lines, so look for the decision in words
        said = value in STATUS_WORDS and re.search(STATUS_WORDS[value], quote.lower())
        return True if said and overlap(quote, doc.text) >= 0.8 else None
    every = all(s["signed"] for s in signatures)
    return every if value == "approved" else (not every if value == "pending" else None)


def score_all(first, second, doc, maths):
    """maths: True, False or None from validate.check_maths."""
    out = {}
    for name, value in first["values"].items():
        s = BASE
        if second is not None:
            s += AGREE if same(name, value, second["values"][name]) else DIFFER
        if value is None:
            label = LABELS.get(name)
            missed = name in first["unreadable"] or bool(label and re.search(label, doc.text, re.I))
            s += NOT_BACKED if missed else 0.10
        else:
            if name == "approval_status":
                check = status_check(value, first["checks"]["signatures"], first["evidence"][name], doc)
            else:
                check = backed(name, value, first["evidence"][name], doc)
            s += {True: BACKED, False: NOT_BACKED, None: UNCHECKABLE}[check]
            if name == "amount" and not (maths and check is False):  # good sums cannot rescue an amount not in the text
                s += {True: MATH_OK, False: MATH_BAD, None: 0}[maths]
        out[name] = round(min(0.99, max(0.01, s)), 2)
    return out
