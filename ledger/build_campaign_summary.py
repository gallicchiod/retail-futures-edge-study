"""Build the per-campaign summary of the public ledger.

Usage (from the repository root):

    <python> ledger/build_campaign_summary.py \
        --ledger ledger/ledger.csv \
        --annotations ledger/campaign_annotations.json \
        --out-csv ledger/campaign_summary.csv \
        --out-md ledger/campaign_summary.md \
        [--strict]

Everything countable comes from the ledger: number of rows, number of rows with a p-value, first and last
date, instruments, and the cumulative N per perimeter (NQ, ES, GC). Everything that needs reading a report
(English gloss, what was tried, verdict as the source writes it, verdict source, public summary path) comes
from the hand-curated annotation file, one entry per exact ledger campaign name.

The script fails hard if an annotation names a campaign that is not in the ledger, or (with ``--strict``)
if a ledger campaign has no annotation or an annotation has an empty field. Without ``--strict`` missing
fields are written as ``TBD``.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import OrderedDict
from pathlib import Path

FIELDS = ["gloss", "what_was_tried", "verdict", "verdict_source", "public_summary"]

# Perimeters for the cumulative N, copied from the private file
# pipeline_pulita/research/milestone_quando_sistema/m_ledger.py (PERIMETRI): a row belongs to a perimeter
# when its `instrument` value is exactly one of these strings.
PERIMETERS: dict[str, set[str]] = {
    "NQ": {"NQ", "MNQ", "ES/NQ", "MES, MNQ"},
    "ES": {"ES", "MES", "ES/NQ", "MES, MNQ", "gold_mgc, MES", "MES, MGC", "gold_mgc, MES, GLD (retest)", "RTY/ES"},
    "GC": {"GC", "MGC", "gold_mgc", "gold_mgc (gold_def2)", "gold_mgc (gold_def2, banco causale)", "GLD, GC, MGC",
           "ORO", "gold_mgc, MES", "MES, MGC", "gold_mgc, MES, GLD (retest)", "GC/SI"},
}


def day(value: str) -> str:
    """Return the YYYY-MM-DD part of a ledger date (the ledger mixes plain dates, ISO times and 'UTC' suffixes)."""
    return value.strip()[:10]


def load_ledger(path: Path) -> list[dict[str, str]]:
    """Read the public ledger."""
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    except OSError as exc:
        sys.exit(f"cannot read ledger: {exc}")


def summarise(rows: list[dict[str, str]]) -> "OrderedDict[str, dict]":
    """Count rows, p-values, dates and instruments per campaign, in ledger order of first appearance."""
    out: "OrderedDict[str, dict]" = OrderedDict()
    for i, row in enumerate(rows):
        e = out.setdefault(row["campaign"], {"rows": 0, "with_p": 0, "dates": [], "instruments": OrderedDict(),
                                             "first_row": i + 2})
        e["rows"] += 1
        e["with_p"] += row["p_value"].strip() != ""
        if row["date"].strip():
            e["dates"].append(day(row["date"]))
        if row["instrument"].strip():
            e["instruments"][row["instrument"].strip()] = None
    return out


def main() -> int:
    """Write campaign_summary.csv and campaign_summary.md. Returns the exit code."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger", required=True, type=Path)
    ap.add_argument("--annotations", required=True, type=Path)
    ap.add_argument("--out-csv", required=True, type=Path)
    ap.add_argument("--out-md", required=True, type=Path)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    rows = load_ledger(args.ledger)
    camps = summarise(rows)
    try:
        ann: dict[str, dict[str, str]] = json.loads(args.annotations.read_text(encoding="utf-8")) \
            if args.annotations.exists() else {}
    except (OSError, json.JSONDecodeError) as exc:
        sys.exit(f"cannot read annotations: {exc}")
    ann = {k: v for k, v in ann.items() if not k.startswith("_")}
    unknown = sorted(set(ann) - set(camps))
    if unknown:
        sys.exit("annotations for campaigns not in the ledger:\n" + "\n".join(unknown))
    missing = [c for c in camps if c not in ann or any(not str(ann[c].get(f, "")).strip() for f in FIELDS)]
    if args.strict and missing:
        sys.exit(f"{len(missing)} campaigns without a complete annotation, first: {missing[0]}")

    header = ["campaign", "gloss", "first_ledger_row", "period", "instruments", "what_was_tried", "n_rows",
              "n_with_p", "verdict", "verdict_source", "public_summary"]
    table = []
    for name, e in camps.items():
        a = ann.get(name, {})
        period = f"{min(e['dates'])}..{max(e['dates'])}" if e["dates"] else "no date (cells never run)"
        table.append({
            "campaign": name,
            "gloss": a.get("gloss") or "TBD",
            "first_ledger_row": e["first_row"],
            "period": period,
            "instruments": "; ".join(e["instruments"]) or "(not named in the ledger)",
            "what_was_tried": a.get("what_was_tried") or "TBD",
            "n_rows": e["rows"],
            "n_with_p": e["with_p"],
            "verdict": a.get("verdict") or "TBD",
            "verdict_source": a.get("verdict_source") or "TBD",
            "public_summary": a.get("public_summary") or "TBD",
        })

    perim = {k: sum(1 for r in rows if r["instrument"].strip() in v) for k, v in PERIMETERS.items()}
    # Rows the source marks "fuori dall'N cumulato" (controls, measurements) are counted above but not by the
    # cumulative Holm of appendix E of the report: the summary prints both numbers.
    outside = lambda r: any("fuori dall'n cumulato" in (val or "").lower() for val in r.values())
    perim_n = {k: sum(1 for r in rows if r["instrument"].strip() in v and not outside(r)) for k, v in PERIMETERS.items()}
    try:
        with args.out_csv.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
            w.writeheader()
            w.writerows(table)
        md = [
            "# Campaign summary",
            "",
            "Generated by `ledger/build_campaign_summary.py` from `ledger/ledger.csv` (counts, periods, instruments) and",
            "`ledger/campaign_annotations.json` (gloss, what was tried, verdict, verdict source, public summary).",
            "Do not edit by hand: change the annotation file and rerun the script.",
            "",
            f"- Ledger rows: **{len(rows)}**; rows with a p-value: **{sum(t['n_with_p'] for t in table)}**; "
            f"campaigns: **{len(table)}**.",
            f"- Rows per perimeter (rows whose `instrument` is in the perimeter set; sets in the script): "
            + ", ".join(f"{k} **{v}**" for k, v in perim.items())
            + "; cumulative N, without the rows marked \"outside the cumulative N\": "
            + ", ".join(f"{k} **{v}**" for k, v in perim_n.items()) + ".",
            "- `verdict` is written as the source writes it (Italian labels kept, English in brackets); "
            "`verdict_source` is a path in the private archive.",
            "- `period` is the first and last `date` of the campaign's rows in the ledger (when the rows were run or "
            "recorded), not the market period studied.",
            "",
            "| # | campaign | gloss | period | instruments | what was tried | rows | with p | verdict | verdict source | public summary |",
            "|---|---|---|---|---|---|---:|---:|---|---|---|",
        ]
        for i, t in enumerate(table, 1):
            cells = [str(i)] + [str(t[k]).replace("|", "\\|") for k in
                                ("campaign", "gloss", "period", "instruments", "what_was_tried", "n_rows", "n_with_p",
                                 "verdict", "verdict_source", "public_summary")]
            md.append("| " + " | ".join(cells) + " |")
        args.out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    except OSError as exc:
        sys.exit(f"cannot write output: {exc}")

    print(f"rows {len(rows)}, campaigns {len(table)}, with p {sum(t['n_with_p'] for t in table)}")
    print("perimeters: " + ", ".join(f"{k}={v}" for k, v in perim.items())
          + "; cumulative N: " + ", ".join(f"{k}={v}" for k, v in perim_n.items()))
    print(f"campaigns without a complete annotation: {len(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
