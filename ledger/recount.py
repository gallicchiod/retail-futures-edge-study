"""Recount the labels of appendix E of the report from the public ledger.

Usage, from anywhere:  python ledger/recount.py [--with-extension]        (Python 3.9 or later, standard library only)

Reads ``ledger/ledger.csv`` and ``ledger/campaign_summary.csv`` (next to this file) and prints one line per label
([N1] ... [N127] of the report). On the public copy of 27/11/2026 the expected output is, line by line:

    N1 7394 133 4117 283 21
    N2 2026-08-29 2026-11-27
    N7-N9 NQ 1362 3.67e-05 7
    N7-N9 ES 1021 4.9e-05 9
    N7-N9 GC 2363 2.12e-05 6
    N-distinct 22
    N112 3441
    N114 4740
    N122 0acd7967e63faa402360658de903bd9446fbc61c92b53f76e302113b182da0d1
    N123 133
    N124 25 23
    N126 47 44
    N127 492 0.0052

``N-distinct`` is the number of distinct ledger rows that pass the cumulative Holm in at least one of the three
perimeters (a row on ES/NQ, for example, belongs to two perimeters). The perimeters are the ones of the report,
section 6.5; a row marked "outside the cumulative N" never enters N. Exit code 0 always: the command only prints.

With ``--with-extension`` it prints instead the cumulative Holm per perimeter with the 65 rows of
``ledger_hf_extension_2026-12.csv`` appended to ``ledger.csv`` (appendix I.6 of the report, version 2.2.0):

    EXT rows 7459
    EXT NQ 1392 3.59e-05 7
    EXT ES 1026 4.87e-05 9
    EXT GC 2393 2.09e-05 6
    EXT distinct 22
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
LEDGER = HERE / "ledger.csv"
SUMMARY = HERE / "campaign_summary.csv"
EXTENSION = HERE / "ledger_hf_extension_2026-12.csv"
csv.field_size_limit(10**9)

PERIMETERS = {
    "NQ": {"NQ", "MNQ", "ES/NQ", "MES, MNQ"},
    "ES": {"ES", "MES", "ES/NQ", "MES, MNQ", "gold_mgc, MES", "MES, MGC", "gold_mgc, MES, GLD (retest)", "RTY/ES"},
    "GC": {"GC", "MGC", "gold_mgc", "gold_mgc (gold_def2)", "gold_mgc (gold_def2, banco causale)", "GLD, GC, MGC",
           "ORO", "gold_mgc, MES", "MES, MGC", "gold_mgc, MES, GLD (retest)", "GC/SI"},
}
# 0.05/1006 is the closure threshold of the report ([N126]); the count does not change with 0.05/1013.
CLOSURE_THRESHOLD = 0.05 / 1006


def p_value(value: str) -> Optional[float]:
    """Return the p-value written in a ledger cell, or None if the cell is empty or not a number."""
    try:
        return float(value)
    except ValueError:
        return None


def outside_n(row: dict) -> bool:
    """True if the row is marked as outside the cumulative N (the marker is in the Italian text of the ledger)."""
    return any("fuori dall'n cumulato" in (v or "").lower() for v in row.values())


def holm_passing(rows: list[dict], names: set[str]) -> tuple[int, list[int]]:
    """Cumulative Holm on the rows of a perimeter: return N and the indexes (in ``rows``) of the rows that pass.

    Rows without a p enter with p = 1; rows outside the cumulative N are excluded.
    """
    members = [(i, p_value(r["p_value"]) if p_value(r["p_value"]) is not None else 1.0)
               for i, r in enumerate(rows) if r["instrument"] in names and not outside_n(r)]
    members.sort(key=lambda t: t[1])
    n, passing = len(members), 0
    while passing < n and members[passing][1] * (n - passing) < 0.05:
        passing += 1
    return n, [i for i, _ in members[:passing]]


def with_extension() -> None:
    """Print the cumulative Holm per perimeter with the extension's rows appended (appendix I.6)."""
    rows = list(csv.DictReader(open(LEDGER, encoding="utf-8", newline="")))
    rows += list(csv.DictReader(open(EXTENSION, encoding="utf-8", newline="")))
    print("EXT rows", len(rows))
    distinct: set[int] = set()
    for name, names in PERIMETERS.items():
        n, passing = holm_passing(rows, names)
        distinct.update(passing)
        print("EXT", name, n, f"{0.05 / n:.3g}", len(passing))
    print("EXT distinct", len(distinct))


def main() -> None:
    """Print the labels of appendix E."""
    rows = list(csv.DictReader(open(LEDGER, encoding="utf-8", newline="")))
    dates = [r["date"] for r in rows if r["date"].strip()]
    print("N1", len(rows), len({r["campaign"] for r in rows}), sum(p_value(r["p_value"]) is not None for r in rows),
          len(rows) - len(dates), sum(outside_n(r) for r in rows))
    print("N2", min(dates), max(dates))
    distinct: set[int] = set()
    for name, names in PERIMETERS.items():
        n, passing = holm_passing(rows, names)
        distinct.update(passing)
        print("N7-N9", name, n, f"{0.05 / n:.3g}", len(passing))
    print("N-distinct", len(distinct))
    print("N112", sum(1 for r in rows if r["model"].strip()))
    print("N114", sum(1 for r in rows if r["instrument"] in set().union(*PERIMETERS.values())))
    print("N122", hashlib.sha256(LEDGER.read_bytes()).hexdigest())
    print("N123", len(list(csv.DictReader(open(SUMMARY, encoding="utf-8")))))
    print("N124", sum(1 for r in rows if (p_value(r["p_value"]) or 1) < 1e-4),
          sum(1 for r in rows if (p_value(r["p_value"]) or 1) <= 5e-5))
    by_campaign: dict[str, list[float]] = {}
    for r in rows:
        if p_value(r["p_value"]) is not None:
            by_campaign.setdefault(r["campaign"], []).append(p_value(r["p_value"]))
    print("N126", len(by_campaign), sum(1 for v in by_campaign.values() if min(v) > CLOSURE_THRESHOLD))
    direction = [p_value(r["p_value"]) for r in rows if p_value(r["p_value"]) is not None and (
        ("49 999" in r["campaign"] and r["direction"] not in ("B1 quando", ""))
        or "notte sistema intraday MNQ" in r["campaign"])]
    print("N127", len(direction), min(direction))


if __name__ == "__main__":
    import sys
    with_extension() if "--with-extension" in sys.argv[1:] else main()
