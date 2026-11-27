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

import datetime as dt

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
csv.field_size_limit(10**9)
C_PROVED, C_NOTEX, C_OUT = "#2a6f97", "#e9a03b", "#9a9a9a"
STATE_LABEL = {"proved": "tested"}  # the map calls the state "proved"; the article shows "tested"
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
        ax.barh(range(len(order)), vals, left=left, color=colour, label=STATE_LABEL.get(state, state), edgecolor="white", linewidth=0.6)
        left = [a + b for a, b in zip(left, vals)]
    ax.set_yticks(range(len(order)), order, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("lines of the coverage map")
    total = collections.Counter(r["state_en"] for r in rows)
    ax.set_title(f"Coverage map: {len(rows)} lines = {total['proved']} tested, {total['not examinable']} not examinable, "
                 f"{total['out of reach']} out of reach", fontsize=9.5)
    ax.legend(frameon=False, fontsize=8, loc="center right")
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig1_coverage_map")


def fig_growth() -> None:
    """Figure 2: cumulative ledger rows by calendar date of the source record (real dates on the x axis)."""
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
        xs.append(dt.date.fromisoformat(d))
        ya.append(a)
        yp.append(p)
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.step(xs, ya, where="post", color=C_PROVED, label="dated rows")
    ax.step(xs, yp, where="post", color=C_NOTEX, label="of which with a p-value")
    locator = mdates.MonthLocator()
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m/%Y"))
    ax.xaxis.set_minor_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.tick_params(axis="x", labelsize=8)
    undated = sum(1 for r in rows if not r["date"].strip())
    ax.set_xlabel("date of the source record (2026)")
    ax.set_ylabel("cumulative ledger rows")
    ax.set_title(f"Growth of the ledger ({len(rows)} rows; {undated} undated rows, cells never run, not drawn)", fontsize=9.5)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig2_ledger_growth")


def fig_pvalues() -> None:
    """Figure 3: recorded p-values (grey: all rows; blue: rows of the three perimeters) against the Holm thresholds."""
    rows = read(ROOT / "ledger" / "ledger.csv")
    outside = lambda r: any("fuori dall'n cumulato" in (v or "").lower() for v in r.values())  # noqa: E731
    union = set().union(*PERIMETERS.values())

    def pval(r: dict) -> float | None:
        try:
            return float(r["p_value"])
        except ValueError:
            return None

    all_p = [pval(r) for r in rows if pval(r) is not None]
    perim_p = [pval(r) for r in rows if pval(r) is not None and r["instrument"] in union and not outside(r)]
    n_per = {k: sum(1 for r in rows if r["instrument"] in names and not outside(r)) for k, names in PERIMETERS.items()}
    bins = [10 ** (e / 2) for e in range(-12, 1)]
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    ax.hist([max(p, 1e-6) for p in all_p], bins=bins, color=C_OUT, edgecolor="white",
            label=f"all {len(all_p)} rows with a p-value (no cumulative correction outside the perimeters)")
    ax.hist([max(p, 1e-6) for p in perim_p], bins=bins, color=C_PROVED, edgecolor="white",
            label="of them, the rows of the three perimeters (the rows the thresholds apply to)")
    ax.set_xscale("log")
    for (k, n), col, ls in zip(n_per.items(), ("#c0392b", "#7d3c98", "#1e8449"), ("--", "-.", ":")):
        ax.axvline(0.05 / n, color=col, linestyle=ls, linewidth=1.3, label=f"{k}: 0.05/{n}")
    ax.set_xlabel("recorded p-value (log scale; values below 1e-6 drawn in the first bin)")
    ax.set_ylabel("rows")
    ax.set_title("p-values of the ledger and first-rank thresholds of the cumulative Holm", fontsize=9.5)
    ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig3_p_values")


def fig_breakeven() -> None:
    """Figure 4: share of correct directions needed to pay the round trip, by horizon (realised-move rows only).

    Intraday horizons (15 to 240 minutes) are joined by a line; the one-decision-per-session point ("day") is a different
    measure and is drawn apart, not joined. English labels; the signal behind each series is in the legend.
    """
    rows = [r for r in read(ROOT / "report" / "figure" / "pareggio_per_orizzonte.csv") if r["misura"] == "realizzata"]
    name_of = {"BTCUSDT": "BTCUSDT (perpetual)", "ES": "ES (MES costs)", "NQ": "NQ (MNQ costs)", "GC": "GC (MGC costs)"}
    signal_of = {"GC": "signals of system S1"}
    default_signal = "top decile of the detector"
    intraday, daily = collections.defaultdict(list), {}
    for r in rows:
        key = r["mercato_prezzi"]
        if r["orizzonte"] == "giorno":
            daily[key] = float(r["a_star_pct"])
        else:
            intraday[key].append((float(r["orizzonte_minuti"]), float(r["a_star_pct"])))
    colours = {"BTCUSDT": "#2a6f97", "ES": "#c0392b", "GC": "#e9a03b", "NQ": "#1e8449"}
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    for key, pts in sorted(intraday.items()):
        pts.sort()
        ax.plot([x for x, _ in pts], [y for _, y in pts], marker="o", ms=3.5, color=colours[key],
                label=f"{name_of[key]}, {signal_of.get(key, default_signal)}")
    for key, y in sorted(daily.items()):
        ax.plot([1440], [y], marker="s", ms=5, color=colours[key], markerfacecolor="white", linestyle="none")
    ax.plot([], [], marker="s", ms=5, color="#555555", markerfacecolor="white", linestyle="none",
            label="open squares: one decision per session (a different measure, not joined)")
    ax.axhline(50, color="#999", linewidth=0.8)
    ax.set_xscale("log")
    ax.set_xticks([15, 30, 60, 120, 240, 1440], ["15", "30", "60", "120", "240", "day"])
    ax.minorticks_off()
    ax.set_xlabel("horizon (minutes; \"day\" = one decision per session)")
    ax.set_ylabel("correct directions needed (%)")
    ax.set_title("Break-even share of correct directions, on the realised move", fontsize=9.5)
    ax.legend(frameon=False, fontsize=7, loc="upper right")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig4_breakeven")


if __name__ == "__main__":
    fig_coverage()
    fig_growth()
    fig_pvalues()
    fig_breakeven()
    sys.exit(0)
