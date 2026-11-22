#!/usr/bin/env python
"""§3.7 — un solo segnale per DUE leve: corda e taglia (2026-08-02).

La delega chiede di combinare i due usi del GBM. C'è una ragione in più per
farlo, emersa misurando: il net-GBM del dimensionamento joina le feature alla
**barra d'ingresso**, che al momento del fill non è ancora chiusa
(`scripts/sizing_causal_gate.py`: il guadagno cade da +14,16 a +5,54 e il
cancello non passa). Il `p_bigwin` dell'uscita graduata invece è calcolato
sulla **barra del segnale** (`freeze_x3_state.build_signal_matrix`), quindi è
causale per costruzione: è già noto quando l'ordine parte.

Qui si usa quel medesimo p — nient'altro, nessun secondo modello — anche per
la taglia, con la stessa regola auto-calibrante del S1d
(`gbm_net_sizing.selfcal_multipliers`, quintili espansivi dentro il mese,
warmup 25, quantizzazione 0,5). Il cancello è quello di
`validate_gbm_uses.validate_sizing`, con lo stimatore a capitale costante
accanto a quello grezzo.

Uso:
    venv/bin/python scripts/gbm_elite_sizing_by_p.py --asset gold_mgc
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

WARMUP, QUANT, SCHEME = 25, 0.5, "med"
N_BOOT, N_NULL = 2000, 200


def ledger_with_p(h, ledger, p_maps) -> pd.DataFrame:
    """(mese, pnl, p) per ogni trade, in ordine cronologico dentro il mese."""
    rows = []
    for m, trades in ledger.items():
        pf = h.frames[m]
        pm = p_maps.get(m) or {}
        for t in sorted(trades, key=lambda x: int(x["entry_bar"])):
            key = pd.Timestamp(pf.at[int(t["signal_bar"]), "timestamp"]) \
                .strftime("%Y-%m-%d %H:%M")
            rows.append({"mo": m, "pnl": float(t.get("pnl_pct_net", 0.0)),
                         "p": pm.get(key, np.nan)})
    return pd.DataFrame(rows)


def multipliers(df: pd.DataFrame) -> pd.DataFrame:
    """Moltiplicatori auto-calibranti sul p, mese per mese."""
    from algorithm.sizing.gbm_net_sizing import selfcal_multipliers
    out = []
    for mo in sorted(df.mo.unique()):
        g = df[df.mo == mo].copy()
        if g.p.isna().all():
            g["mult"] = 1.0          # warmup WF: nessun p, nessun ridimensionamento
        else:
            g["mult"] = selfcal_multipliers(g.p.fillna(g.p.median()).to_numpy(),
                                            SCHEME, WARMUP, QUANT)
        out.append(g)
    return pd.concat(out, ignore_index=True)


def gate(df: pd.DataFrame, normalize: bool) -> dict:
    def month_sum(g):
        w = g["mult"].to_numpy(dtype=float)
        p = g["pnl"].to_numpy(dtype=float)
        return float((p * w / (w.mean() if normalize else 1.0)).sum())

    eq = df.groupby("mo").pnl.sum()
    sz = df.groupby("mo")[["pnl", "mult"]].apply(month_sum)
    delta = float(sz.sum() - eq.sum())
    dm = (sz - eq).to_numpy()
    rng = np.random.default_rng(42)
    boots = [float(rng.choice(dm, size=len(dm), replace=True).sum())
             for _ in range(N_BOOT)]
    lo, hi = float(np.quantile(boots, .05)), float(np.quantile(boots, .95))
    nulls = []
    for _ in range(N_NULL):
        tot = 0.0
        for _mo, g in df.groupby("mo"):
            gg = g.copy()
            gg["mult"] = rng.permutation(gg["mult"].to_numpy())
            tot += month_sum(gg)
        nulls.append(tot - float(eq.sum()))
    p95 = float(np.quantile(np.asarray(nulls), 0.95))
    lomo = {m: float(sz.drop(m).sum() - eq.drop(m).sum()) for m in eq.index}
    sep = df.groupby("mult").pnl.mean().to_dict()
    vs = [sep[k] for k in sorted(sep)]
    worst_delta = float(sz.min() - eq.min())
    ok = (delta > 0 and lo > 0 and worst_delta >= -0.5 and delta > p95
          and all(v > 0 for v in lomo.values()))
    return {"adopt": bool(ok), "equal": round(float(eq.sum()), 4),
            "sized": round(float(sz.sum()), 4), "delta": round(delta, 4),
            "ci90": [round(lo, 3), round(hi, 3)], "null_p95": round(p95, 3),
            "lomo_min": round(min(lomo.values()), 3),
            "worst_delta": round(worst_delta, 3),
            "pos": int((sz > 0).sum()), "worst": round(float(sz.min()), 4),
            "separation": {str(round(k, 2)): round(v, 5) for k, v in sep.items()},
            "monotone": all(b >= a for a, b in zip(vs, vs[1:]))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--tiers", default="0.30:3,0.55:4")
    args = ap.parse_args()

    from gbm_elite_harness import _install_asset, ProdHarness
    _install_asset(args.asset)
    h = ProdHarness(args.asset)
    from gbm_elite_lab import eval_variant

    tiers = [(float(q), int(k)) for q, k in
             (t.split(":") for t in args.tiers.split(","))]
    res = {}
    for lab, spec in (("catena (selezione + uscita graduata)",
                       {"kind": "tiers", "tiers": tiers}),
                      ("sola selezione", None)):
        r = eval_variant(h, exit_spec=spec, return_ledger=True)
        df = multipliers(ledger_with_p(h, r["ledger"], r["p_maps"]))
        n_p = int(df.p.notna().sum())
        print(f"\n{'='*74}\n{lab}: {r['total']:+.4f} · {r['pos']}/12 · "
              f"{r['n_trades']} trade ({n_p} con p)")
        for norm in (False, True):
            g = gate(df, norm)
            tag = "capitale costante" if norm else "grezzo (pnl·m)"
            print(f"  [{tag:18}] {g['equal']:+8.4f} → {g['sized']:+8.4f} "
                  f"(Δ {g['delta']:+7.4f}) · {g['pos']}/12 · peggiore "
                  f"{g['worst']:+.4f}")
            print(f"  {'':20} CI90 [{g['ci90'][0]:+.2f} {g['ci90'][1]:+.2f}] · "
                  f"null p95 {g['null_p95']:+.3f} · LOMO {g['lomo_min']:+.3f} · "
                  f"worstΔ {g['worst_delta']:+.3f}")
            print(f"  {'':20} separazione {g['separation']} "
                  f"{'monotona' if g['monotone'] else 'NON MONOTONA'} → "
                  f"{'ADOTTABILE' if g['adopt'] else 'RESPINTO'}")
            res[f"{lab}|{'norm' if norm else 'raw'}"] = g

    out = ROOT / f"storage/research/gbm_elite/{args.asset}/sizing_by_p.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    print(f"\nscritto: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
