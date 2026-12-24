"""Checks beyond types: sums, dates, ranges and signatures. Every problem found is a reason for a person to look."""
from datetime import date, timedelta

from .confidence import THRESHOLD

CENTS = 0.01
ROUNDING = 1.00   # breakdowns are often rounded to whole dollars
# Plausibility limits. Outside them a person should look; they are not rules about the contract itself.
MAX_AMOUNT = 1e9
MAX_SHARE_OF_CONTRACT = 0.5
MAX_DAYS = 1095   # three years
MUST_HAVE = ("project_name", "change_order_number", "date", "description", "amount", "approval_status")


def check_maths(amount, c):
    """Return (verdict, problems). Verdict is None if nothing could be checked or the checks are mixed."""
    results, problems = [], []
    before, after = c["contract_sum_before"], c["contract_sum_after"]
    original, previous = c["original_contract_sum"], c["net_previous_changes"]
    if None not in (original, previous, before) and abs(original + previous - before) > CENTS:
        problems.append(f"original {original:,.2f} + previous changes {previous:,.2f} is not {before:,.2f}")
    if amount is None:
        return None, problems
    if before is None and None not in (original, previous):
        before = original + previous
    if None not in (before, after):
        ok = abs(before + amount - after) <= CENTS
        results.append(ok)
        if not ok:
            problems.append(f"{before:,.2f} + ({amount:,.2f}) = {before + amount:,.2f}, "
                            f"but the document says {after:,.2f}")
    if len(c["line_items"]) >= 2:
        total = sum(c["line_items"])
        ok = abs(total - amount) <= ROUNDING
        results.append(ok)
        if not ok:
            problems.append(f"cost breakdown adds up to {total:,.2f}, not {amount:,.2f}")
    verdict = results[0] if results and len(set(results)) == 1 else None
    return verdict, problems


def validate(first, scores, doc, maths_problems, today=None):
    today = today or date.today()
    v, c = first["values"], first["checks"]
    problems = list(doc.warnings)
    if not first["is_change_order"]:
        problems.append("this does not look like a change order")
    problems += [f"{n}: not found" for n in MUST_HAVE if v[n] is None]
    problems += maths_problems

    amount = v["amount"]
    base = c["contract_sum_before"] or c["original_contract_sum"]
    if amount is not None:
        if abs(amount) > MAX_AMOUNT:
            problems.append("amount: outside the plausible range")
        elif base and abs(amount) > MAX_SHARE_OF_CONTRACT * abs(base):
            problems.append("amount: more than half of the contract value")

    d = date.fromisoformat(v["date"]) if v["date"] else None
    if d:
        if not date(1990, 1, 1) <= d <= today + timedelta(days=30):
            problems.append(f"date: {d} is outside the plausible range")
        if c["contract_date"] and c["contract_date"] > d:
            problems.append(f"date: contract date {c['contract_date']} is after the change order date {d}")

    n = v["schedule_impact_days"]
    if n is not None and abs(n) > MAX_DAYS:
        problems.append("schedule_impact_days: more than three years")

    signatures = c["signatures"]
    unsigned = [s["party"] for s in signatures if not s["signed"]]
    if v["approval_status"] == "approved" and unsigned:
        problems.append("approval_status: approved, but not signed by " + ", ".join(unsigned))
    if v["approval_status"] == "pending" and signatures and not unsigned:
        problems.append("approval_status: pending, but every signature is present")
    if d:
        problems += [f"signature of {s['party']} ({s['date']}) is before the change order date {d}"
                     for s in signatures if s["signed"] and s["date"] and s["date"] < d]

    problems += [f"{n}: low confidence {s:.2f}" for n, s in scores.items() if s < THRESHOLD]
    return problems
