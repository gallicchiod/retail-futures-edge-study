#!/usr/bin/env python
"""STADIO GBM PER-ASSET — decide, coi cancelli, quali usi del GBM adottare.

Richiesta utente 2026-08-01: «uno script per validare i singoli asset e
calcolare GBM sì/no, e la config se serve; farlo come stadio della pipeline
che salva il risultato».

Il GBM di regime (p_bigwin) ha DUE usi possibili, indipendenti:
  1. USCITA graduata (escalation): p basso → time-stop corto. Adottato su
     gold (+8,4 sopra la selezione), bocciato su btc (null non battuto).
  2. DIMENSIONAMENTO: moltiplicatori 0,5/1,0/1,5 sui trade. Adottato su
     gold (+12,43), bocciato su btc (nessuna separazione).
Nessuno dei due si eredita fra asset: si misura ognuno sui SUOI dati.

CANCELLI (identici a quelli usati a mano su gold e btc):
  USCITA:  la catena con escalation batte la sola selezione su totale ∧
           mesi positivi ∧ peggiore, E l'osservato supera il p95 del NULL
           DI ASSEGNAZIONE (stessa frazione di trade toccata, bersagli
           casuali, 20 giri).
  SIZING:  Δ > 0 ∧ CI90 bootstrap sopra zero ∧ il mese peggiore non
           peggiora oltre 0,5 ∧ osservato > p95 del null (moltiplicatori
           mescolati dentro il mese, 200 giri) ∧ LOMO tutti positivi.

USCITA: `<runs_root>/gbm_validation.json` (verdetti + tutte le evidenze).
Con `--write-config` scrive anche i flag nei config dei run:
  exit_rules.x3_enabled / x3_tiers  ·  sizing.enabled

Uso:
    venv/bin/python scripts/validate_gbm_uses.py --asset btc
    venv/bin/python scripts/validate_gbm_uses.py --asset sp500 --write-config
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "storage/research/policy_sweep/gold_mgc/scripts"))

TIERS_DEFAULT = [(0.30, 3), (0.55, 4)]
N_NULL_EXIT, N_NULL_SIZING, N_BOOT = 20, 200, 2000


def validate_exit(h, keep: float, w: int, tiers) -> dict:
    """Uso 1: uscita graduata. Catena con vs senza, poi null di assegnazione."""
    import m7_gbm_elite_campaign as m7
    m7.KEEP, m7.W = keep, w
    inh = {m: h.inherited_hours for m in h.months}
    # ENTRAMBI i rami dallo STESSO valutatore. Prima la baseline usciva da
    # eval_chain e il ramo con escalation da extended_eval: sul secondo i due
    # coincidono alla cifra col certificato, sul primo divergono di 20,8 punti
    # (gold_mgc, 2026-08-02) — e il "guadagno" era in gran parte quello scarto.
    sel = m7.extended_eval(h, {"strategy": ("none",)})
    exi = m7.extended_eval(h, {"strategy": ("timestop", [tuple(t) for t in tiers])})
    beats = (exi["total"] > sel["total"] and exi["pos"] >= sel["pos"]
             and exi["worst"] >= sel["worst"])
    print(f"  selezione sola : {sel['total']:+8.3f} · {sel['pos']}/{len(h.months)} "
          f"· {sel['worst']:+.3f}")
    print(f"  con escalation : {exi['total']:+8.3f} · {exi['pos']}/{len(h.months)} "
          f"· {exi['worst']:+.3f} → {'batte' if beats else 'NON batte'}", flush=True)
    nulls = []
    if beats:
        for s in range(N_NULL_EXIT):
            nulls.append(m7.extended_eval(
                h, {"strategy": ("timestop", [tuple(t) for t in tiers])},
                null_seed=s + 1)["total"])
        p95 = float(np.quantile(np.asarray(nulls), 0.95))
        ok = exi["total"] > p95
        print(f"  null (bersagli casuali): mediana {float(np.median(nulls)):+.3f} · "
              f"p95 {p95:+.3f} → {'BATTUTO' if ok else 'NON battuto'}")
    else:
        p95, ok = None, False
    return {"adopt": bool(ok), "tiers": [list(t) for t in tiers],
            "selection_only": {k: sel[k] for k in ("total", "pos", "worst")},
            "with_exit": {k: exi[k] for k in ("total", "pos", "worst")},
            "beats_selection": bool(beats),
            "null_p95": (round(p95, 3) if p95 is not None else None),
            "null_median": (round(float(np.median(nulls)), 3) if nulls else None)}


def validate_sizing(root: Path) -> dict:
    """Uso 2: dimensionamento. Gate + null + LOMO + separazione, dai certificati."""
    rows = []
    for p in sorted(root.glob("train_*/oos/trades.json")):
        d = json.loads(p.read_text())
        tr = d.get("trades", d) if isinstance(d, dict) else d
        for t in tr:
            rows.append({"m": p.parent.parent.name[6:12],
                         "pnl": float(t.get("pnl_pct_net", 0.0)),
                         "mult": float(t.get("sizing_mult") or 1.0)})
    if not rows:
        return {"adopt": False, "status": "nessun certificato"}
    df = pd.DataFrame(rows)
    if (df["mult"] == 1.0).all():
        return {"adopt": False, "status": "nessuna annotazione sizing_mult "
                                          "(l'annotatore shadow non ha girato)"}
    eq = df.groupby("m").pnl.sum()
    sz = (df.pnl * df["mult"]).groupby(df.m).sum()
    delta = float(sz.sum() - eq.sum())
    rng = np.random.default_rng(42)
    dm = (sz - eq).values
    boots = [float(sum(rng.choice(dm, size=len(dm), replace=True)))
             for _ in range(N_BOOT)]
    lo, hi = float(np.quantile(boots, .05)), float(np.quantile(boots, .95))
    worst_delta = float(sz.min() - eq.min())
    nulls = []
    for _ in range(N_NULL_SIZING):
        tot = 0.0
        for m, g in df.groupby("m"):
            tot += float((g.pnl.to_numpy() * rng.permutation(g["mult"].to_numpy())).sum())
        nulls.append(tot - float(eq.sum()))
    p95 = float(np.quantile(np.asarray(nulls), 0.95))
    lomo = {m: float(sz.drop(m).sum() - eq.drop(m).sum()) for m in eq.index}
    sep = df.groupby("mult").pnl.mean().to_dict()
    ok = (delta > 0 and lo > 0 and worst_delta >= -0.5 and delta > p95
          and all(v > 0 for v in lomo.values()))
    print(f"  sizing: {eq.sum():+.3f} → {sz.sum():+.3f} (Δ {delta:+.3f}) · "
          f"CI90 [{lo:+.2f}, {hi:+.2f}] · worst Δ {worst_delta:+.3f}")
    print(f"  null: p95 {p95:+.3f} → {'battuto' if delta > p95 else 'NON battuto'} · "
          f"LOMO min {min(lomo.values()):+.3f} · separazione "
          f"{ {k: round(v, 4) for k, v in sep.items()} }")
    return {"adopt": bool(ok), "delta": round(delta, 4),
            "equal": round(float(eq.sum()), 4), "sized": round(float(sz.sum()), 4),
            "ci90": [round(lo, 3), round(hi, 3)],
            "worst_delta": round(worst_delta, 3), "null_p95": round(p95, 3),
            "lomo_min": round(min(lomo.values()), 3),
            "separation": {str(k): round(v, 5) for k, v in sep.items()}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--tiers", default="0.30:3,0.55:4")
    ap.add_argument("--only", choices=("exit", "sizing", "both"), default="both",
                    help="quale uso valutare. L'ordine causale corretto li separa: "
                         "l'uscita si valuta sul ledger della selezione, il "
                         "dimensionamento sul ledger FINALE della catena (che "
                         "l'uscita ha già modificato) e sul dataset dell'asset.")
    ap.add_argument("--write-config", action="store_true",
                    help="scrive i verdetti nei config dei run (x3_enabled, "
                         "x3_tiers, sizing.enabled)")
    args = ap.parse_args()

    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    from sweep_atr_params_mgc import runs_root
    from chain_variant_eval import VariantHarness

    root = runs_root(args.asset)
    cfg0 = json.loads(next(root.glob("train_*/config/global_config.json")).read_text())
    keep = float((cfg0.get("edge_filters") or {}).get("score_roll_keep_frac") or 0)
    w = int((cfg0.get("edge_filters") or {}).get("score_roll_w") or 0)
    if not (0 < keep < 1 and w > 0):
        raise SystemExit(f"{args.asset}: selezione P-ROLL non congelata "
                         f"(keep={keep}, w={w}) — eseguire prima policy_sweep.")
    tiers = [(float(q), int(k)) for q, k in
             (t.split(":") for t in args.tiers.split(","))]
    print("=" * 66)
    print(f"VALIDAZIONE USI DEL GBM — {args.asset} (selezione keep={keep} W={w})")
    print("=" * 66)
    h = VariantHarness(args.asset, ROOT / f"storage/research/policy_sweep/{args.asset}",
                       reuse=True)
    prev = {}
    vp = root / "gbm_validation.json"
    if args.only != "both" and vp.exists():
        prev = json.loads(vp.read_text())   # conserva il verdetto dell'altro uso
    if args.only in ("exit", "both"):
        print("\n[1] USCITA GRADUATA")
        ex = validate_exit(h, keep, w, tiers)
    else:
        ex = prev.get("exit_escalation") or {"adopt": False, "status": "non valutata"}
        print(f"\n[1] USCITA GRADUATA — non rivalutata, verdetto precedente: "
              f"{'SÌ' if ex.get('adopt') else 'NO'}")
    if args.only in ("sizing", "both"):
        print("\n[2] DIMENSIONAMENTO")
        sz = validate_sizing(root)
    else:
        sz = prev.get("sizing") or {"adopt": False, "status": "non valutato"}
        print(f"\n[2] DIMENSIONAMENTO — non rivalutato, verdetto precedente: "
              f"{'SÌ' if sz.get('adopt') else 'NO'}")

    verdict = {"asset": args.asset, "keep": keep, "w": w,
               "exit_escalation": ex, "sizing": sz,
               "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    out = root / "gbm_validation.json"
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(verdict, indent=1))
    tmp.replace(out)
    print(f"\nVERDETTI — uscita: {'SÌ' if ex['adopt'] else 'NO'} · "
          f"dimensionamento: {'SÌ' if sz['adopt'] else 'NO'}")
    print(f"scritto: {out.relative_to(ROOT)}")

    if args.write_config:
        n = 0
        for cp in sorted(root.glob("train_*/config/global_config.json")):
            c = json.loads(cp.read_text())
            if ex["adopt"]:
                c["exit_rules"] = {"x3_enabled": True,
                                   "x3_tiers": [list(t) for t in tiers],
                                   "_comment": "adottato da validate_gbm_uses "
                                               "(null di assegnazione battuto)"}
            else:
                c["exit_rules"] = {"x3_enabled": False,
                                   "_comment": "GBM non adottato in uscita su "
                                               "questo asset (vedi gbm_validation.json)"}
            c.setdefault("sizing", {})["enabled"] = False
            c["sizing"]["_comment"] = (
                "gate " + ("PASSATO" if sz.get("adopt") else "FALLITO") +
                "; l'attivazione live richiede base contratti >= 2 (l'automate "
                "manda ±1): finché non c'è, enabled resta false per non "
                "creare live != sim")
            tmp = cp.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(c, indent=2))
            tmp.replace(cp)
            n += 1
        print(f"config aggiornati: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
