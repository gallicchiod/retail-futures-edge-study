#!/usr/bin/env python3
"""Build ledger/method_coverage.csv: per campaign, whether a plan was sealed, whether power was
computed before the data, and whether a separate validator issued the verdict.

Values. sealed: yes / plan / no. power: yes (a power or minimum-detectable-effect figure, or a
positive-control procedure with declared planted effect sizes, written in the plan before the
measurement) / after (a power or minimum-detectable figure computed from or with the measurement) /
canary-gate (a planted-signal gate: the test proceeds only if the model recovers enough of a
synthetic signal planted in the real series; not a power computation) / no / nr (not recorded).
validator: yes / part / no. Definitions in ledger/method_coverage_input.json, key _note.

Inputs: ledger/campaign_summary.csv (campaign order, row counts, public summary path) and
ledger/method_coverage_input.json (hand classification per public summary, with overrides per
campaign number). The script fails hard if a campaign has no classification.

Usage:
    build_method_coverage.py --summary ledger/campaign_summary.csv \
        --input ledger/method_coverage_input.json --out ledger/method_coverage.csv [--check]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

VALUES = {
    "sealed": {"yes", "plan", "no"},
    "power": {"yes", "after", "canary-gate", "no", "nr"},
    "validator": {"yes", "part", "no"},
}
FIELDS = ["number", "campaign", "n_rows", "sealed_plan", "power_before_data", "separate_validator"]


def build(summary: Path, inp: Path) -> tuple[str, dict[str, dict[str, list[int]]]]:
    """Return the CSV text and, per column, {value: [campaigns, rows]}."""
    spec = json.loads(inp.read_text(encoding="utf-8"))
    by_summary: dict[str, list[str]] = spec["by_summary"]
    by_number: dict[str, list[str]] = spec["by_campaign_number"]
    rows = list(csv.DictReader(summary.open(encoding="utf-8", newline="")))
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(FIELDS)
    totals: dict[str, dict[str, list[int]]] = {k: {} for k in VALUES}
    for i, r in enumerate(rows, 1):
        first = r["public_summary"].split(";")[0].strip()
        cls = by_number.get(str(i)) or by_summary.get(first)
        if cls is None:
            raise SystemExit(f"campaign {i} ({r['campaign']}): no classification for {first}")
        for key, val in zip(VALUES, cls):
            if val not in VALUES[key]:
                raise SystemExit(f"campaign {i}: invalid value {val!r} for {key}")
            t = totals[key].setdefault(val, [0, 0])
            t[0] += 1
            t[1] += int(r["n_rows"])
        w.writerow([i, r["campaign"], r["n_rows"], *cls])
    return out.getvalue(), totals


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--summary", required=True, type=Path)
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--check", action="store_true", help="compare with the file on disk, write nothing")
    a = ap.parse_args()
    text, totals = build(a.summary, a.input)
    if a.check:
        if a.out.read_text(encoding="utf-8") != text:
            sys.stderr.write("method_coverage.csv differs from a rebuild\n")
            return 1
    else:
        a.out.write_text(text, encoding="utf-8")
    for key, d in totals.items():
        sys.stdout.write(key + ": " + "; ".join(f"{v} = {c} campaigns, {n} rows" for v, (c, n) in sorted(d.items())) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
