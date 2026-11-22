"""Draw the two figures of section 5b from the CSV files in this folder.

Usage (any directory):  <python> genera_figure.py

Reads only ``anatomia_costi.csv`` and ``pareggio_per_orizzonte.csv`` next to this script and writes
``anatomia_costi.png/.svg`` and ``pareggio_per_orizzonte.png/.svg`` (PNG at 200 dpi). Deterministic: no dates or
random identifiers in the output metadata. Labels are in Italian, like the section.

Since the academic review of 2026-11-21 the cost figure shows list tariffs and the one-tick spread floor in US dollars
per round trip: the measured spreads and the round-trip costs in basis points are not published (licence of the quote
data, decision of 18/11 still in force).
"""

from __future__ import annotations

import csv
from collections import OrderedDict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
plt.rcParams.update({"svg.hashsalt": "05b", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

COLORI = OrderedDict([
    ("commissione IBKR", "#1f4e79"),
    ("tariffa di borsa", "#5b9bd5"),
    ("tariffa regolamentare", "#bdd7ee"),
    ("spread al pavimento di un tick (due mezzi spread)", "#ed7d31"),
])
NOMI_LEGENDA = {"spread al pavimento di un tick (due mezzi spread)": "spread al pavimento di un tick"}


def leggi(nome: str) -> list[dict[str, str]]:
    """Rows of a CSV in this folder."""
    with (HERE / nome).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def salva(fig: plt.Figure, base: str) -> None:
    """PNG 200 dpi and SVG, without variable metadata."""
    fig.savefig(HERE / f"{base}.png", dpi=200, bbox_inches="tight", metadata={"Software": None})
    fig.savefig(HERE / f"{base}.svg", bbox_inches="tight", metadata={"Date": None, "Creator": None})
    plt.close(fig)


def figura_anatomia() -> None:
    """Stacked bars: list tariffs and one-tick spread floor in USD per round trip, micro (left) and large (right)."""
    righe = leggi("anatomia_costi.csv")
    per: "OrderedDict[str, dict[str, float]]" = OrderedDict()
    totali: dict[str, float] = {}
    for r in righe:
        if r["componente"] == "TOTALE tariffe più pavimento":
            totali[r["contratto"]] = float(r["usd_per_giro"])
        elif r["componente"] in COLORI and r["usd_per_giro"] != "":
            per.setdefault(r["contratto"], OrderedDict())[r["componente"]] = float(r["usd_per_giro"])
    gruppi = [("Micro (MGC, MES, MNQ)", ["MGC", "MES", "MNQ"]), ("Contratti grandi (GC, ES, NQ)", ["GC", "ES", "NQ"])]
    fig, assi = plt.subplots(1, 2, figsize=(11, 4.8))
    usati: set[str] = set()
    for ax, (titolo, contratti) in zip(assi, gruppi):
        for i, c in enumerate(contratti):
            fondo = 0.0
            for comp, col in COLORI.items():
                v = per[c].get(comp)
                if v is None:
                    continue
                ax.bar(i, v, bottom=fondo, color=col, edgecolor="white", linewidth=0.5,
                       label=NOMI_LEGENDA.get(comp, comp) if comp not in usati else None)
                usati.add(comp)
                fondo += v
            ax.text(i, fondo * 1.02, f"{totali[c]:.2f}".replace(".", ","), ha="center", va="bottom", fontsize=9)
        ax.set_xticks(range(len(contratti)), contratti)
        ax.set_title(titolo)
        ax.set_ylim(0, max(totali[c] for c in contratti) * 1.18)
        ax.yaxis.grid(True, color="#dddddd", linewidth=0.6)
        ax.set_axisbelow(True)
    assi[0].set_ylabel("dollari per giro (andata e ritorno, un contratto)")
    h, l = assi[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.suptitle("Tariffe di listino e pavimento dello spread per un giro (scala diversa nei due pannelli)", y=1.0)
    fig.text(0.5, -0.12, "Il numero sopra la barra è la somma, un limite inferiore del costo: lo spread misurato, "
             "che sui micro può superare il tick, e lo scivolamento non sono inclusi.", ha="center", fontsize=8,
             color="#555555")
    salva(fig, "anatomia_costi")


def figura_pareggio() -> None:
    """Break-even direction accuracy a* by horizon, one line per market, with the 50 % line."""
    righe = [r for r in leggi("pareggio_per_orizzonte.csv") if r["a_star_pct"] not in ("", "non misurato")]
    serie: "OrderedDict[str, list[tuple[float, float, bool]]]" = OrderedDict()
    for r in righe:
        nome = f"{r['mercato_prezzi']} (costi {r['contratto_costi']})"
        serie.setdefault(nome, []).append((float(r["orizzonte_minuti"]), float(r["a_star_pct"]),
                                           r["misura"] == "realizzata"))
    colori = ["#1f4e79", "#ed7d31", "#c9a227", "#7f7f7f"]
    fig, ax = plt.subplots(figsize=(9, 5.2))
    for (nome, punti), col in zip(serie.items(), colori):
        punti.sort()
        real = [(x, y) for x, y, ok in punti if ok]
        barr = [(x, y) for x, y, ok in punti if not ok]
        ax.plot([x for x, _ in real], [y for _, y in real], "-o", color=col, label=nome, markersize=5)
        if barr:
            ax.plot([x for x, _ in barr], [y for _, y in barr], "o", mfc="white", color=col, markersize=6,
                    label=f"{nome}, 1' e 5' (misura sulla barriera)")
    ax.axhline(50, color="black", linewidth=1)
    ax.text(1.05, 50.4, "50 %: verso a caso", fontsize=9)
    ax.set_xscale("log")
    tick = [1, 5, 15, 30, 60, 120, 240, 1440]
    ax.set_xticks(tick, ["1'", "5'", "15'", "30'", "60'", "120'", "240'", "giorno"])
    ax.minorticks_off()
    ax.set_ylim(48, 76)
    ax.set_xlabel("orizzonte di uscita")
    ax.set_ylabel("versi giusti necessari per pareggiare, a* (%)")
    ax.yaxis.grid(True, color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    ax.set_title("Quanti versi giusti servono per pagare il giro")
    salva(fig, "pareggio_per_orizzonte")


if __name__ == "__main__":
    figura_anatomia()
    figura_pareggio()
