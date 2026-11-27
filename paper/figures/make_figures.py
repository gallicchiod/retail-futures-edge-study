"""Regenerate the figures of the paper from the public files of the study.

Inputs (all inside this repository): ledger/ledger.csv, ledger/coverage_map.csv, report/figure/pareggio_per_orizzonte.csv.
Outputs: paper/figures/fig1_coverage_map.png, fig2_ledger_growth.png, fig3_p_values.png, fig4_breakeven.png (and .svg).

Usage, from the repository root:  python paper/figures/make_figures.py
"""
from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
csv.field_size_limit(10**9)
C_PROVED, C_NOTEX, C_OUT = "#2a6f97", "#e9a03b", "#9a9a9a"
PERIMETERS = {
    "NQ": {"NQ", "MNQ", "ES/NQ", "MES, MNQ"},
    "ES": {"ES", "MES", "ES/NQ", "MES, MNQ", "gold_mgc, MES", "MES, MGC", "gold_mgc, MES, GLD (retest)", "RTY/ES"},
    "GC": {"GC", "MGC", "gold_mgc", "gold_mgc (gold_def2)", "gold_mgc (gold_def2, banco causale)", "GLD, GC, MGC",
           "ORO", "gold_mgc, MES", "MES, MGC", "gold_mgc, MES, GLD (retest)", "GC/SI"},
}


def read(path: Path) -> list[dict]:
    """Read a CSV file as a list of dictionaries."""
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def save(fig: plt.Figure, name: str) -> None:
    """Write PNG and SVG."""
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=170, bbox_inches="tight")
    plt.close(fig)
    print("written", name)


def fig_coverage() -> None:
    """Figure 1: lines of the coverage map by chapter and state."""
    rows = read(ROOT / "ledger" / "coverage_map.csv")
    order: list[str] = []
    count: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for r in rows:
        if r["chapter"] not in order:
            order.append(r["chapter"])
        count[r["chapter"]][r["state_en"]] += 1
    fig, ax = plt.subplots(figsize=(7.2, 5.6))
    left = [0] * len(order)
    for state, colour in (("proved", C_PROVED), ("not examinable", C_NOTEX), ("out of reach", C_OUT)):
        vals = [count[c][state] for c in order]
        ax.barh(range(len(order)), vals, left=left, color=colour, label=state, edgecolor="white", linewidth=0.6)
        left = [a + b for a, b in zip(left, vals)]
    ax.set_yticks(range(len(order)), order, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("lines of the coverage map")
    total = collections.Counter(r["state_en"] for r in rows)
    ax.set_title(f"Coverage map: {len(rows)} lines = {total['proved']} proved, {total['not examinable']} not examinable, "
                 f"{total['out of reach']} out of reach", fontsize=9.5)
    ax.legend(frameon=False, fontsize=8, loc="center right")
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig1_coverage_map")


def fig_growth() -> None:
    """Figure 2: cumulative ledger rows by date of the source record."""
    rows = read(ROOT / "ledger" / "ledger.csv")
    dated = sorted(r["date"][:10] for r in rows if r["date"].strip())
    with_p = sorted(r["date"][:10] for r in rows if r["date"].strip() and r["p_value"].strip())
    days = sorted(set(dated))
    cum_all = collections.Counter(dated)
    cum_p = collections.Counter(with_p)
    xs, ya, yp, a, p = [], [], [], 0, 0
    for d in days:
        a += cum_all[d]
        p += cum_p[d]
        xs.append(d)
        ya.append(a)
        yp.append(p)
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.plot(range(len(xs)), ya, color=C_PROVED, label="dated rows")
    ax.plot(range(len(xs)), yp, color=C_NOTEX, label="of which with a p-value")
    ticks = [i for i, d in enumerate(xs) if d.endswith("-01") or d.endswith("-15") or i == len(xs) - 1][::3]
    ax.set_xticks(ticks, [xs[i] for i in ticks], fontsize=7, rotation=30)
    undated = sum(1 for r in rows if not r["date"].strip())
    ax.set_ylabel("cumulative ledger rows")
    ax.set_title(f"Growth of the ledger ({len(rows)} rows; {undated} undated rows, cells never run, not drawn)", fontsize=9.5)
    ax.legend(frameon=False, fontsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig2_ledger_growth")


def fig_pvalues() -> None:
    """Figure 3: distribution of the recorded p-values against the cumulative Holm first-rank thresholds."""
    rows = read(ROOT / "ledger" / "ledger.csv")
    ps = []
    for r in rows:
        try:
            ps.append(float(r["p_value"]))
        except ValueError:
            pass
    outside = lambda r: any("fuori dall'n cumulato" in (v or "").lower() for v in r.values())  # noqa: E731
    n_per = {k: sum(1 for r in rows if r["instrument"] in names and not outside(r)) for k, names in PERIMETERS.items()}
    bins = [10 ** (e / 2) for e in range(-12, 1)]
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.hist([max(p, 1e-6) for p in ps], bins=bins, color=C_PROVED, edgecolor="white")
    ax.set_xscale("log")
    for (k, n), col, dy in zip(n_per.items(), ("#c0392b", "#7d3c98", "#1e8449"), (1.0, 0.88, 0.76)):
        ax.axvline(0.05 / n, color=col, linestyle="--", linewidth=1)
        ax.text(0.05 / n * 1.15, ax.get_ylim()[1] * dy, f"{k}: 0.05/{n}", color=col, fontsize=7.5, va="top")
    ax.set_xlabel("recorded p-value (log scale; values below 1e-6 drawn in the first bin)")
    ax.set_ylabel(f"rows (of {len(ps)} with a p-value)")
    ax.set_title("p-values of the ledger and first-rank thresholds of the cumulative Holm", fontsize=9.5)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig3_p_values")


def fig_breakeven() -> None:
    """Figure 4: share of correct directions needed to pay the round trip, by horizon (realised-move rows only)."""
    rows = [r for r in read(ROOT / "report" / "figure" / "pareggio_per_orizzonte.csv") if r["misura"] == "realizzata"]
    by = collections.defaultdict(list)
    for r in rows:
        by[f"{r['mercato_prezzi']} ({r['contratto_costi']})"].append((float(r["orizzonte_minuti"]), float(r["a_star_pct"])))
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    cols = ["#2a6f97", "#c0392b", "#e9a03b", "#1e8449", "#7d3c98", "#555555"]
    for (name, pts), col in zip(sorted(by.items()), cols):
        pts.sort()
        ax.plot([x for x, _ in pts], [y for _, y in pts], marker="o", ms=3.5, label=name, color=col)
    ax.axhline(50, color="#999", linewidth=0.8)
    ax.set_xscale("log")
    ax.set_xlabel("horizon (minutes)")
    ax.set_ylabel("correct directions needed (%)")
    ax.set_title("Break-even share of correct directions, on the realised move", fontsize=9.5)
    ax.legend(frameon=False, fontsize=7.5)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig4_breakeven")


if __name__ == "__main__":
    fig_coverage()
    fig_growth()
    fig_pvalues()
    fig_breakeven()
    sys.exit(0)
