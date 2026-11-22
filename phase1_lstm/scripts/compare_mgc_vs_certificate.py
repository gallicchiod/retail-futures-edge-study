#!/usr/bin/env python
"""Confronto per mese di un asset portato contro il certificato gold, con verdetto.

Stessa policy, stessa pipeline, stessi mesi: l'unica variabile e' la SORGENTE DATI.
Legge la SSOT di entrambi — `storage/runs*/<tid>/oos/trades.json` — e non tocca
`reports/release/official_results_*.csv`, che ombreggerebbe la canonica.

CRITERIO (milestone 2026-07-28): l'asset portato deve dare risultati "uguali o
migliori" del certificato. Sono TRE numeri, non uno:

  1. rendimento complessivo   sulla stessa finestra di mesi
  2. mesi positivi            sulla stessa finestra
  3. mese peggiore            (la perdita massima non deve peggiorare)

Il confronto e' sempre LIKE-FOR-LIKE: si sommano solo i mesi in cui ENTRAMBI gli
asset hanno un OOS. L'ultimo run della sequenza (train_20260701) non ha un run
successivo da cui costruire il frame OOS, quindi sull'asset portato non esiste e
resta fuori da entrambi i totali — sommare i 13 mesi di gold contro i 12
dell'asset sarebbe un confronto truccato (di 0,388 punti, a favore dell'asset).

Riferimenti gold letti dalla SSOT: 13 mesi +88,250% · 12 mesi (senza lug-2026)
+88,638% · 9 mesi certificati (ott-2025 → giu-2026) +85,008%.

Uso:
    venv/bin/python scripts/compare_mgc_vs_certificate.py
    venv/bin/python scripts/compare_mgc_vs_certificate.py --asset btc
Esce != 0 se il verdetto non e' PASS o se mancano mesi attesi.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "storage/runs"

# (train_id, mese OOS, fa parte del certificato di produzione)
# I mesi 2025-07/08/09 sono run di ricerca: il backend li ignora. Restano nel
# confronto perche' il numero della milestone (+88,25%) li include, ma il
# sottoinsieme certificato viene riportato a parte.
RUNS = [
    ("train_20250701_000000", "2025-07", False),
    ("train_20250801_000000", "2025-08", False),
    ("train_20250901_000000", "2025-09", False),
    ("train_20251001_000000", "2025-10", True),
    ("train_20251101_000000", "2025-11", True),
    ("train_20251201_000000", "2025-12", True),
    ("train_20260101_000000", "2026-01", True),
    ("train_20260201_000000", "2026-02", True),
    ("train_20260301_000000", "2026-03", True),
    ("train_20260401_000000", "2026-04", True),
    ("train_20260501_000000", "2026-05", True),
    ("train_20260601_000000", "2026-06", True),
    ("train_20260701_000000", "2026-07", True),
]

# L'ultimo run non ha successore: nessun frame OOS costruibile per l'asset portato.
NO_OOS_FRAME = {"train_20260701_000000"}


def read(path: Path) -> tuple[int, float] | None:
    """(n_trade, somma pnl_pct) dal ledger OOS, o None se assente/illeggibile."""
    if not path.exists():
        return None
    try:
        d = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    t = d if isinstance(d, list) else d.get("trades", [])
    if not isinstance(t, list):
        return None
    pnl = 0.0
    for x in t:
        if not isinstance(x, dict):
            continue
        v = x.get("pnl_pct", x.get("profit_percentage", x.get("pnl", 0.0)))
        try:
            pnl += float(v)
        except (TypeError, ValueError):
            pass
    return len(t), pnl


def _runs_root(asset: str) -> Path:
    """Radice run dell'asset, dichiarata nel suo overlay. Errore duro se manca."""
    cfg = ROOT / "config/assets" / f"{asset}.json"
    if not cfg.exists():
        raise SystemExit(f"❌ overlay asset inesistente: {cfg}")
    rr = ((json.loads(cfg.read_text()).get("paths") or {}).get("runs_root"))
    if not rr:
        raise SystemExit(f"❌ {cfg.name} non dichiara paths.runs_root")
    if Path(rr) == Path("storage/runs"):
        raise SystemExit(f"❌ {asset} usa storage/runs: sarebbe il certificato stesso")
    return ROOT / rr


def _stats(rows: list[tuple[str, float]]) -> tuple[float, int, float, str]:
    """(somma, mesi positivi, peggiore, mese peggiore)."""
    if not rows:
        return 0.0, 0, 0.0, "—"
    tot = sum(v for _, v in rows)
    pos = sum(1 for _, v in rows if v > 0)
    worst_m, worst_v = min(rows, key=lambda r: r[1])
    return tot, pos, worst_v, worst_m


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--asset", default="gold_mgc",
                    help="asset portato da confrontare col certificato (default gold_mgc)")
    args = ap.parse_args()
    other = _runs_root(args.asset)
    label = args.asset.upper()

    print(f"CONFRONTO {label} ↔ certificato gold — SSOT storage/runs*/<tid>/oos/trades.json\n")
    print(f"{'mese':9}{'cert':>7}{f'{label}':>9}{'  |':>3}{'cert pnl%':>12}"
          f"{label + ' pnl%':>14}{'delta':>10}   nota")
    print("-" * 86)

    both_g: list[tuple[str, float]] = []
    both_m: list[tuple[str, float]] = []
    cert_g: list[tuple[str, float]] = []
    cert_m: list[tuple[str, float]] = []
    gold_all: list[tuple[str, float]] = []
    missing: list[str] = []

    for tid, month, certified in RUNS:
        g = read(GOLD / tid / "oos" / "trades.json")
        m = read(other / tid / "oos" / "trades.json")
        no_frame = tid in NO_OOS_FRAME
        nota = "" if certified else "(ricerca, fuori certificato)"
        if no_frame:
            nota = "(nessun run successivo: fuori confronto)"
        elif m is None:
            nota = (nota + " ⚠ mancante").strip()
            missing.append(month)

        print(f"{month:9}{(str(g[0]) if g else '—'):>7}"
              f"{(str(m[0]) if m else '—'):>9}{'  |':>3}"
              f"{(f'{g[1]:+.3f}' if g else '—'):>12}"
              f"{(f'{m[1]:+.3f}' if m else '—'):>14}"
              f"{(f'{m[1] - g[1]:+.3f}' if (g and m) else '—'):>10}   {nota}")

        if g:
            gold_all.append((month, g[1]))
        if no_frame:
            continue
        if g and m:
            both_g.append((month, g[1]))
            both_m.append((month, m[1]))
            if certified:
                cert_g.append((month, g[1]))
                cert_m.append((month, m[1]))

    print("-" * 86)
    tg, pg, wg, wgm = _stats(both_g)
    tm, pm, wm, wmm = _stats(both_m)
    n = len(both_g)

    print(f"\nRIFERIMENTO gold (SSOT): {len(gold_all)} mesi {sum(v for _, v in gold_all):+.3f}%"
          f"   ·   finestra confrontabile ({n} mesi) {tg:+.3f}%")
    if cert_g:
        print(f"   sottoinsieme certificato ({len(cert_g)} mesi): gold "
              f"{sum(v for _, v in cert_g):+.3f}%   {label} "
              f"{sum(v for _, v in cert_m):+.3f}%")

    if n == 0:
        print(f"\n❌ nessun mese confrontabile: {label} non ha ancora prodotto OOS.")
        return 1

    print(f"\n{'criterio':22}{'gold':>14}{label:>14}   esito")
    print("-" * 66)
    crit = [
        ("rendimento totale", f"{tg:+.3f}%", f"{tm:+.3f}%", tm >= tg),
        ("mesi positivi", f"{pg}/{n}", f"{pm}/{n}", pm >= pg),
        ("mese peggiore", f"{wg:+.3f}% ({wgm})", f"{wm:+.3f}% ({wmm})", wm >= wg),
    ]
    for name, a, b, ok in crit:
        print(f"{name:22}{a:>14}{b:>14}   {'✅' if ok else '❌'}")

    print()
    if missing:
        print(f"⚠️  {len(missing)} mesi attesi non ancora prodotti da {label}: "
              f"{', '.join(missing)} — il verdetto e' parziale.")
    passed = all(ok for *_, ok in crit) and not missing
    if passed:
        print(f"✅ VERDETTO: {label} e' uguale o migliore del certificato su tutti e "
              f"tre i criteri, su {n} mesi.")
        return 0
    failed = [name for name, _, _, ok in crit if not ok]
    print(f"❌ VERDETTO: NON raggiunto"
          + (f" — criteri falliti: {', '.join(failed)}" if failed else " (mesi mancanti)"))
    print("   Prima di ritarare qualunque parametro, isolare la causa: la prima")
    print("   ipotesi da rimisurare e' la microstruttura (milestone §5.1).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
