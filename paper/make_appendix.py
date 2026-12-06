"""Fill Appendices A (errata summary) and B (coverage map) of paper.md from the public files.

Usage, from the repository root:  python paper/make_appendix.py
The text between the <!-- ERRATA:BEGIN/END --> and <!-- MAP:BEGIN/END --> markers of paper/paper.md is replaced; nothing
else is touched.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = Path(__file__).resolve().parent / "paper.md"
# The coverage map and the report call the first state "proved"; the article shows it as "tested" (a verdict or a saved
# measurement exists), because "proved" suggests that a hypothesis was proved.
STATE_LABEL = {"proved": "tested"}


def errata_table() -> str:
    """One row per erratum: number, date, title, from the headings of errata/ERRATA.md."""
    lines = (ROOT / "errata" / "ERRATA.md").read_text(encoding="utf-8").splitlines()
    # The paper is based on version 2.1.3: it lists the entries up to errata.paper_last of number_check_expected.json.
    paper_last = json.loads((ROOT / "paper" / "number_check_expected.json").read_text(encoding="utf-8"))["errata"]["paper_last"]
    rows = []
    for line in lines:
        m = re.match(r"^## Entry (\d+(?:-FI)?) — (\d{2}/\d{2}/\d{4}) · (.+)$", line)
        if m and int(m.group(1).split("-")[0]) <= paper_last:
            rows.append((m.group(1), m.group(2), m.group(3).strip().replace("|", "/")))
    out = ["| entry | date | subject |", "|---|---|---|"]
    out += [f"| {n} | {d} | {t} |" for n, d, t in rows]
    return "\n".join(out), len(rows)


def map_table() -> str:
    """The 112 lines of ledger/coverage_map.csv: id, chapter, line, state, attachment (English)."""
    with open(ROOT / "ledger" / "coverage_map.csv", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    out = ["| id | chapter | line | state | attachment (power or cost) |", "|---|---|---|---|---|"]
    for r in rows:
        att = (r["attachment_en"] or "—").replace("|", "/").replace("\n", " ")
        out.append(f"| {r['id']} | {r['chapter']} | {r['line_en'].replace('|', '/')} | {STATE_LABEL.get(r['state_en'], r['state_en'])} | {att} |")
    return "\n".join(out)


def replace_block(text: str, tag: str, body: str) -> str:
    """Replace the content between the BEGIN and END markers of a tag."""
    begin, end = f"<!-- {tag}:BEGIN -->", f"<!-- {tag}:END -->"
    head, rest = text.split(begin, 1)
    _old, tail = rest.split(end, 1)
    return f"{head}{begin}\n\n{body}\n\n{end}{tail}"


def main() -> None:
    """Rewrite the two blocks."""
    text = PAPER.read_text(encoding="utf-8")
    table, n = errata_table()
    text = replace_block(text, "ERRATA", table)
    text = replace_block(text, "MAP", map_table())
    PAPER.write_text(text, encoding="utf-8")
    print(f"errata rows: {n}")


if __name__ == "__main__":
    main()
    sys.exit(0)
