"""Shared by evaluate.py, stress.py and the tests."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from co_extract import FIELDS, normalize  # noqa: E402
from co_extract.confidence import THRESHOLD, same  # noqa: E402

__all__ = ["FIELDS", "ROOT", "THRESHOLD", "auroc", "correct", "gold", "source", "table"]


def gold():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "eval/gold").glob("*.json"))}


def source(name):
    for p in (ROOT / "samples" / f"{name}.pdf", ROOT / "tests/fixtures" / f"{name}.txt"):
        if p.exists():
            return p
    return None


def correct(name, got, item):
    """Is this value right, given the answer key?"""
    answers = [item["fields"][name]["value"], *item.get("also_accept", {}).get(name, [])]
    return any(same(name, normalize.NORMALIZERS[name](a), got) for a in answers)


def auroc(rows):
    """Chance that a random right field scores above a random wrong one. 0.5 is useless, 1.0 is perfect."""
    right = [s for s, ok in rows if ok]
    wrong = [s for s, ok in rows if not ok]
    if not right or not wrong:
        return None
    return sum((r > w) + 0.5 * (r == w) for r in right for w in wrong) / (len(right) * len(wrong))


def bands(rows):
    out = []
    for low, high in ((0, 0.5), (0.5, 0.7), (0.7, 0.85), (0.85, 0.95), (0.95, 1.01)):
        part = [(s, ok) for s, ok in rows if low <= s < high]
        if part:
            n = len(part)
            average, actually_right = sum(s for s, _ in part) / n, sum(ok for _, ok in part) / n
            out.append((f"{low:.2f} to {min(high, 1):.2f}", n, average, actually_right))
    return out


def table(rows):
    lines = ["| Score band | Fields | Average score | Actually right |", "|---|---|---|---|"]
    return "\n".join(lines + [f"| {b} | {n} | {s:.2f} | {a:.0%} |" for b, n, s, a in bands(rows)])
