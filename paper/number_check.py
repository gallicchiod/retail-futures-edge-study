"""Check the numbers of paper/paper.md against their sources, using only files of this public repository.

For every row of paper/NUMBERS.csv:
  * the tag [Pn] must appear in paper/paper.md, and every tag of the paper must have a row;
  * every number written in the row must appear in paper/paper.md;
  * for rows of kind "text", every number must also appear in the cited section of report/RESEARCH_REPORT.md
    (section = the heading numbered as the locator, with its subsections);
  * rows of kind "ledger", "map" and "errata" are recomputed from ledger/ledger.csv, ledger/coverage_map.csv and
    errata/ERRATA.md and compared with paper/number_check_expected.json.
Also checks that the 112 rows of Appendix B are those of ledger/coverage_map.csv and that the errata table of Appendix A
has one row per heading of errata/ERRATA.md up to the last entry the paper covers (key errata.paper_last; the paper is
based on version 2.1.3, later entries are in the errata file only).

Usage, from the repository root:  python paper/number_check.py        (exit code 1 if any check fails)
Standard library only.
"""
from __future__ import annotations

import collections
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
EXPECTED = json.loads((HERE / "number_check_expected.json").read_text(encoding="utf-8"))
csv.field_size_limit(10**9)
PERIMETERS = {
    "NQ": {"NQ", "MNQ", "ES/NQ", "MES, MNQ"},
    "ES": {"ES", "MES", "ES/NQ", "MES, MNQ", "gold_mgc, MES", "MES, MGC", "gold_mgc, MES, GLD (retest)", "RTY/ES"},
    "GC": {"GC", "MGC", "gold_mgc", "gold_mgc (gold_def2)", "gold_mgc (gold_def2, banco causale)", "GLD, GC, MGC",
           "ORO", "gold_mgc, MES", "MES, MGC", "gold_mgc, MES, GLD (retest)", "GC/SI"},
}
RESULTS: list[tuple[str, bool, str]] = []
# Threshold of P21 ("44 of the 47 campaigns"): 0.05/1006 = 4.97e-05, the highest of the three cumulative thresholds at the
# closure of 22/11 (the S&P 500 perimeter had 1 006 rows then; report, section 6.5). It is used as ONE common benchmark
# for every campaign with a p, including campaigns whose instruments belong to no perimeter (they have no cumulative
# threshold of their own). The count does not change with 0.05/1013 (report, appendix E), so the choice is immaterial.
CLOSURE_THRESHOLD = 0.05 / 1006


def record(tag: str, ok: bool, detail: str) -> None:
    """Store and print one check."""
    RESULTS.append((tag, ok, detail))
    print(f"{'OK  ' if ok else 'FAIL'} {tag}: {detail}")


def norm(text: str) -> str:
    """Normalise text for matching: case, minus signs, markdown marks, thousands separators, whitespace."""
    text = text.replace("−", "-").replace(" ", " ").replace(" ", " ").replace(" ", " ")
    text = re.sub(r"[*`_]", "", text)
    text = re.sub(r"(?<=\d)[ ,](?=\d{3}(?!\d))", "", text)
    return re.sub(r"\s+", " ", text).lower()


def read_csv(path: Path) -> list[dict]:
    """Read a CSV file as a list of dictionaries."""
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def report_sections(text: str) -> dict[str, str]:
    """Map a section locator (e.g. '8.9', '5b', '1') to the text of that section and its subsections."""
    lines = text.splitlines()
    heads = []
    for i, line in enumerate(lines):
        m = re.match(r"^(#{2,4}) (\d+[a-z]?(?:\.\d+)*)\.? ", line)
        if m:
            heads.append((i, len(m.group(1)), m.group(2)))
    out = {}
    for k, (i, level, loc) in enumerate(heads):
        end = len(lines)
        for j, lv, _ in heads[k + 1:]:
            if lv <= level:
                end = j
                break
        out[loc] = "\n".join(lines[i:end])
    return out


def ledger_checks(rows: list[dict]) -> dict[str, tuple[bool, str]]:
    """Recompute the ledger-derived numbers."""
    exp = EXPECTED["ledger"]

    def pval(v: str) -> float | None:
        try:
            return float(v)
        except ValueError:
            return None

    outside = lambda r: any("fuori dall'n cumulato" in (v or "").lower() for v in r.values())  # noqa: E731
    dates = sorted(r["date"][:10] for r in rows if r["date"].strip())
    with_p = [r for r in rows if pval(r["p_value"]) is not None]
    camps = {r["campaign"] for r in rows}
    out = {}
    out["P1"] = ((len(rows), len(camps), dates[0], dates[-1]) ==
                 (exp["rows"], exp["campaigns"], exp["first_date"], exp["last_date"]),
                 f"rows {len(rows)}, campaigns {len(camps)}, dates {dates[0]} .. {dates[-1]}")
    n_out = sum(1 for r in rows if outside(r))
    out["P18"] = (n_out == exp["outside_n"], f"rows outside the cumulative N: {n_out}")
    per, passing, thr = {}, {}, {}
    for k, names in PERIMETERS.items():
        ps = sorted(pval(r["p_value"]) if pval(r["p_value"]) is not None else 1.0
                    for r in rows if r["instrument"] in names and not outside(r))
        n, passa = len(ps), 0
        while passa < n and ps[passa] * (n - passa) < 0.05:
            passa += 1
        per[k], passing[k], thr[k] = n, passa, f"{0.05 / n:.3g}"
    ok = all(per[k] == EXPECTED["perimeters"][k]["n"] and thr[k] == EXPECTED["perimeters"][k]["threshold"] for k in per)
    out["P19"] = (ok, f"N {per}, thresholds {thr}")
    ok = all(passing[k] == EXPECTED["perimeters"][k]["passing"] for k in per) and sum(passing.values()) == 22
    out["P20"] = (ok, f"rows passing the cumulative Holm {passing}")
    below = sum(1 for r in with_p if pval(r["p_value"]) < 1e-4)
    cp: dict[str, list[float]] = collections.defaultdict(list)
    for r in with_p:
        cp[r["campaign"]].append(pval(r["p_value"]))
    above = sum(1 for v in cp.values() if min(v) > CLOSURE_THRESHOLD)
    out["P21"] = ((len(with_p), below, len(cp), above) ==
                  (exp["with_p"], exp["below_1e-4"], exp["campaigns_with_p"], exp["campaigns_min_p_above_threshold"]),
                  f"rows with p {len(with_p)}, p<1e-4 {below}, campaigns with p {len(cp)}, min p above 0.05/1006 in {above}")
    direction = [pval(r["p_value"]) for r in with_p if ("49 999" in r["campaign"] and r["direction"] not in ("B1 quando", ""))
                 or "notte sistema intraday MNQ" in r["campaign"]]
    out["P22"] = (min(direction) == exp["min_p_direction_49999"], f"minimum p among direction trials with 49 999 replicas: {min(direction)}")
    undated = sum(1 for r in rows if not r["date"].strip())
    union = set().union(*PERIMETERS.values())
    n_union = sum(1 for r in rows if r["instrument"] in union)
    out["P67"] = ((undated, n_union) == (exp["undated"], exp["union_rows"]), f"undated rows {undated}, rows in the three perimeters {n_union}")
    return out


def main() -> int:
    """Run all checks."""
    paper = (HERE / "paper.md").read_text(encoding="utf-8")
    paper_n = norm(paper)
    report = (ROOT / "report" / "RESEARCH_REPORT.md").read_text(encoding="utf-8")
    sections = {k: norm(v) for k, v in report_sections(report).items()}
    errata = (ROOT / "errata" / "ERRATA.md").read_text(encoding="utf-8")
    numbers = read_csv(HERE / "NUMBERS.csv")
    rows = read_csv(ROOT / "ledger" / "ledger.csv")
    record("ledger sha256", True, hashlib.sha256((ROOT / "ledger" / "ledger.csv").read_bytes()).hexdigest())
    led = ledger_checks(rows)

    tags_paper = set(re.findall(r"\[(P\d+)\]", paper))
    tags_csv = {r["id"] for r in numbers}
    record("tags", tags_paper == tags_csv, f"{len(tags_paper)} tags in the paper, {len(tags_csv)} rows in NUMBERS.csv; "
           f"only in paper {sorted(tags_paper - tags_csv)}, only in csv {sorted(tags_csv - tags_paper)}")

    cmap = read_csv(ROOT / "ledger" / "coverage_map.csv")
    states = collections.Counter(r["state_en"] for r in cmap)
    exp_map = EXPECTED["map"]
    map_ok = len(cmap) == exp_map["lines"] and all(states[k] == exp_map[k] for k in ("proved", "not examinable", "out of reach"))
    entries = re.findall(r"^## Entry (\d+)(?:-FI)? — ", errata, re.M)
    nums = sorted({int(e) for e in entries})
    errata_ok = nums == list(range(1, EXPECTED["errata"]["last"] + 1))
    e89 = errata.split("## Entry 89 —", 1)[1].split("\n## ", 1)[0]

    for row in numbers:
        tag, kind = row["id"], row["check"]
        tokens = [t.strip() for t in row["numbers_as_written"].split(" ; ")]
        missing_paper = [t for t in tokens if norm(t) not in paper_n]
        problems = []
        if missing_paper:
            problems.append(f"not in the paper: {missing_paper}")
        if kind.startswith("text"):
            sec = sections.get(row["locator"])
            if sec is None:
                problems.append(f"section {row['locator']} not found in the report")
            else:
                missing_src = [t for t in tokens if norm(t) not in sec]
                if missing_src:
                    problems.append(f"not in report section {row['locator']}: {missing_src}")
        if "ledger" in kind:
            ok, detail = led[tag]
            if not ok:
                problems.append("ledger recount differs: " + detail)
        if "map" in kind and not map_ok:
            problems.append(f"coverage map recount differs: {len(cmap)} lines {dict(states)}")
        if kind == "errata" and not errata_ok:
            problems.append(f"errata numbering is not 1..{EXPECTED['errata']['last']} without gaps")
        if kind == "errata-text":
            missing_src = [t for t in tokens if norm(t) not in norm(e89)]
            if missing_src:
                problems.append(f"not in erratum 89: {missing_src}")
        detail = led[tag][1] if "ledger" in kind else f"{len(tokens)} numbers"
        record(tag, not problems, detail if not problems else "; ".join(problems))

    # appendices generated from the public files
    app_b = paper.split("<!-- MAP:BEGIN -->")[1].split("<!-- MAP:END -->")[0]
    ids = [i for i in re.findall(r"^\| ([^ |]+) \|", app_b, re.M) if i not in ("id", "---")]
    record("Appendix B", ids == [r["id"] for r in cmap] and len(ids) == exp_map["lines"],
           f"{len(ids)} rows, same ids and order as ledger/coverage_map.csv")
    app_a = paper.split("<!-- ERRATA:BEGIN -->")[1].split("<!-- ERRATA:END -->")[0]
    n_rows = len(re.findall(r"^\| \d+(?:-FI)? \|", app_a, re.M))
    paper_last = EXPECTED["errata"]["paper_last"]
    n_entries = sum(1 for e in entries if int(e) <= paper_last)
    record("Appendix A", n_rows == n_entries,
           f"{n_rows} rows, {n_entries} entry headings up to {paper_last} in errata/ERRATA.md ({len(entries)} in all)")
    words = len(re.sub(r"\[P\d+\]", "", paper.split("## 1. Abstract")[1].split("---")[0]).split())
    record("Abstract length", 150 <= words <= 250, f"{words} words")
    bad = [p for p in ("/ho" + "me/", "@gmail", "@pm.me") if p in paper]
    record("no personal paths", not bad, f"found: {bad}" if bad else "none")

    failed = [t for t, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)} checks passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
