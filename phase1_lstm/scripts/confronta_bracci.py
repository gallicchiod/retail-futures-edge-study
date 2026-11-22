"""Confronta i due bracci del test sullo scorer del pre-sweep LSTM.

Braccio A: `direction_first` — archiviato in
           storage/research/label_elite/braccio_direction_first/<asset>/<mese>.json
Braccio B: `pivot_prob`      — i certificati correnti in
           storage/runs_<asset>/train_<mese>_000000/oos/trades.json

Il metro e' il NET dei certificati, sommato come lo somma la produzione:
`pnl_pct_sized` se c'e', altrimenti `pnl_pct_net` (stessa regola di
`preflight_live.py`). Nessuna metrica inventata per l'occasione.

Si riporta anche il numero di mesi positivi e il mese peggiore, perche' un
totale piu' alto ottenuto peggiorando la coda non e' un miglioramento.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]   # public release: was the private repository root
ARCH = ROOT / "storage/research/label_elite/braccio_direction_first"

# riferimenti storici, prodotti con le label EREDITATE da gold spot
STORICO = {"gold_mgc": 36.2277, "btc": 34.3859}


def somma(p: Path) -> tuple[float, int] | None:
    try:
        d = json.loads(p.read_text())
    except Exception:
        return None
    trades = d if isinstance(d, list) else d.get("trades", [])
    if not isinstance(trades, list) or not trades:
        return 0.0, 0
    tot = 0.0
    for t in trades:
        if not isinstance(t, dict):
            continue
        v = t.get("pnl_pct_sized")
        if not isinstance(v, (int, float)):
            v = t.get("pnl_pct_net")
        if isinstance(v, (int, float)) and np.isfinite(v):
            tot += float(v)
    return tot, len(trades)


def braccio(asset: str, quale: str) -> dict[str, tuple[float, int]]:
    out = {}
    if quale == "A":
        d = ARCH / asset
        if not d.exists():
            return out
        for f in sorted(d.glob("*.json")):
            if f.stem in ("gbm_validation", "catastrophe_stop"):
                continue
            r = somma(f)
            if r:
                out[f.stem] = r
    else:
        for f in sorted((ROOT / f"storage/runs_{asset}").glob("train_*/oos/trades.json")):
            m = f.parent.parent.name[6:12]
            r = somma(f)
            if r:
                out[m] = r
    return out


def main() -> None:
    for asset in ("btc", "gold_mgc"):
        A = braccio(asset, "A")
        B = braccio(asset, "B")
        comuni = sorted(set(A) & set(B))
        print(f"\n{'='*74}\nASSET {asset}   mesi confrontabili: {len(comuni)}")
        if not comuni:
            print("  nessun mese in comune: uno dei due bracci non e' pronto.")
            continue
        print(f"{'mese':8} {'direction_first':>18} {'pivot_prob':>14} {'delta':>10}")
        print("-" * 56)
        sa = sb = 0.0
        pa = pb = 0
        wa = wb = 0.0
        for m in comuni:
            va, na = A[m]
            vb, nb = B[m]
            sa += va; sb += vb
            pa += int(va > 0); pb += int(vb > 0)
            wa = min(wa, va); wb = min(wb, vb)
            print(f"{m:8} {va:14.4f} ({na:3d}) {vb:10.4f} ({nb:3d}) {vb-va:+10.4f}")
        print("-" * 56)
        print(f"{'TOTALE':8} {sa:14.4f}       {sb:10.4f}       {sb-sa:+10.4f}")
        print(f"  mesi positivi : {pa}/{len(comuni)}  vs  {pb}/{len(comuni)}")
        print(f"  mese peggiore : {wa:.4f}  vs  {wb:.4f}")
        rif = STORICO.get(asset)
        if rif:
            print(f"  riferimento storico (label ereditate): {rif:+.4f}")
            print(f"     direction_first vs storico: {sa-rif:+.4f}")
            print(f"     pivot_prob      vs storico: {sb-rif:+.4f}")
        print()
        if sb > sa:
            print("  -> pivot_prob rende di piu'. Verificare che NON peggiori "
                  "mesi positivi e mese peggiore prima di adottarlo.")
        elif sb < sa:
            print("  -> direction_first rende di piu': l'argomento "
                  "dell'allineamento alla policy NON si traduce in net.")
        else:
            print("  -> pari: si tiene quello congelato (direction_first).")


if __name__ == "__main__":
    main()
