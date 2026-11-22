#!/usr/bin/env python
"""Esecutore di griglie per il laboratorio GBM (delega 2026-08-02).

Ogni esperimento è una lista di varianti dichiarate; il risultato va in
`storage/research/gbm_elite/<asset>/<nome>.json`. Tutte le varianti passano
dallo stesso valutatore ancorato ai certificati (`gbm_elite_harness`), quindi
i confronti fra righe dello stesso file sono legittimi per costruzione.

Uso:
    venv/bin/python scripts/gbm_elite_run.py --asset gold_mgc --exp tiers
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def experiments(name: str) -> list[tuple[str, dict]]:
    """(etichetta, kwargs per eval_variant) — le griglie pre-registrate."""
    out: list[tuple[str, dict]] = []

    if name == "tiers1":
        # §2.5 — un solo scaglione: griglia q × K completa.
        for q in (0.15, 0.30, 0.45, 0.55, 0.70, 0.85):
            for k in (2, 3, 4, 5, 6, 8, 10):
                out.append((f"1tier q={q:.2f} K={k}",
                            {"exit_spec": {"kind": "tiers", "tiers": [(q, k)]}}))

    elif name == "tiers2":
        # §2.5 — due scaglioni attorno e oltre la cella adottata.
        for q1 in (0.15, 0.30, 0.45):
            for k1 in (2, 3, 4):
                for q2 in (0.45, 0.55, 0.70, 0.85):
                    if q2 <= q1:
                        continue
                    for k2 in (3, 4, 5, 6):
                        if k2 < k1:
                            continue
                        out.append((f"2tier {q1:.2f}:{k1} {q2:.2f}:{k2}",
                                    {"exit_spec": {"kind": "tiers",
                                                   "tiers": [(q1, k1), (q2, k2)]}}))

    elif name == "null_x3":
        # §5.3 — null di assegnazione sulla cella incumbent.
        for s in range(1, 21):
            out.append((f"null x3 seed={s}",
                        {"exit_spec": {"kind": "tiers",
                                       "tiers": [(0.30, 3), (0.55, 4)]},
                         "null_seed": s}))

    elif name == "selector":
        # §2.1 — GBM al posto della soglia, e GBM + soglia insieme.
        for f in (0.4, 0.5, 0.6, 0.7, 0.8):
            out.append((f"GBM solo keep={f:.1f} (P-ROLL off)",
                        {"keep": 0.0, "selector": {"kind": "gbm", "keep": f},
                         "exit_spec": None}))
        for f in (0.6, 0.7, 0.8, 0.9):
            out.append((f"P-ROLL .6 + GBM keep={f:.1f}",
                        {"keep": 0.6, "selector": {"kind": "gbm", "keep": f},
                         "exit_spec": None}))
        for f in (0.6, 0.7, 0.8, 0.9):
            out.append((f"P-ROLL .6 + GBM keep={f:.1f} + X3",
                        {"keep": 0.6, "selector": {"kind": "gbm", "keep": f},
                         "exit_spec": {"kind": "tiers",
                                       "tiers": [(0.30, 3), (0.55, 4)]}}))

    elif name == "veto":
        # §2.3 — veto puro, e il continuum veto ↔ time-stop corto.
        for q in (0.10, 0.20, 0.30, 0.45, 0.55):
            out.append((f"veto q={q:.2f}", {"exit_spec": {"kind": "veto", "q": q}}))
        for k in (1, 2, 3, 4, 5, 6, 8, 12, 20, 40):
            out.append((f"timestop q=0.30 K={k}",
                        {"exit_spec": {"kind": "tiers", "tiers": [(0.30, k)]}}))

    elif name == "linear":
        # §3.1 — K continuo in p invece che a gradini.
        for q_hi in (0.55, 0.70, 0.85):
            for k_lo, k_hi in ((2, 5), (2, 6), (3, 6), (2, 8), (3, 8), (2, 10)):
                out.append((f"linear q≤{q_hi:.2f} K {k_lo}→{k_hi}",
                            {"exit_spec": {"kind": "linear", "q_lo": 0.0,
                                           "q_hi": q_hi, "k_lo": k_lo,
                                           "k_hi": k_hi}}))

    elif name == "perside":
        # §3.2 — un GBM per lato, sulla cella incumbent e vicine.
        for tiers in ([(0.30, 3), (0.55, 4)], [(0.30, 3)], [(0.45, 3), (0.70, 5)]):
            lab = " ".join(f"{q:.2f}:{k}" for q, k in tiers)
            out.append((f"per-lato {lab}",
                        {"exit_spec": {"kind": "tiers", "tiers": tiers},
                         "per_side": True}))

    elif name == "target":
        # §3.4 — bersagli alternativi per il GBM di regime.
        for tg in ("positive", "mfe_mae", "best_k"):
            for tiers in ([(0.30, 3), (0.55, 4)], [(0.30, 3)]):
                lab = " ".join(f"{q:.2f}:{k}" for q, k in tiers)
                out.append((f"target={tg} {lab}",
                            {"exit_spec": {"kind": "tiers", "tiers": tiers},
                             "target": tg}))

    elif name == "keepw":
        # cella di selezione: la leva a monte, per sapere se l'incumbent è
        # un ottimo di bordo (§5.6) una volta che l'uscita è quella giusta.
        for keep in (0.4, 0.5, 0.6, 0.7, 0.8):
            for w in (50, 75, 100, 150, 200):
                out.append((f"keep={keep:.1f} W={w} + X3",
                            {"keep": keep, "w": w,
                             "exit_spec": {"kind": "tiers",
                                           "tiers": [(0.30, 3), (0.55, 4)]}}))
    elif name == "stop":
        # §2.2 — stop condizionato, RIFATTO nello spazio dove può mordere.
        # Sulla sola selezione lo stop è sempre valutabile (nessun K corto).
        for q, mult in ((0.30, 0.6), (0.30, 1.0), (0.30, 1.2),
                        (0.55, 0.6), (0.55, 1.2)):
            out.append((f"solaSel + SL {mult} su p≤q{q:.2f}",
                        {"exit_spec": {"kind": "sl", "tiers": [(q, mult)]}}))
        for q, mult in ((0.55, 0.6), (0.55, 1.0), (0.55, 1.2), (0.55, 1.5),
                        (0.70, 1.2), (0.70, 1.5)):
            out.append((f"catena + SL {mult} su p≥q{q:.2f}",
                        {"exit_spec": {"kind": "compound", "parts": [
                            {"kind": "tiers", "tiers": [(0.30, 3), (0.55, 4)]},
                            {"kind": "sl_high", "q": q, "mult": mult}]}}))

    elif name == "trail":
        # §3.3 — il GBM sul TRAILING: quanto lasciar correre i forti.
        for q, mult in ((0.55, 2.0), (0.55, 2.5), (0.55, 3.5), (0.55, 4.0),
                        (0.55, 5.0), (0.70, 4.0), (0.70, 5.0), (0.85, 5.0)):
            out.append((f"catena + trail {mult}ATR su p≥q{q:.2f}",
                        {"exit_spec": {"kind": "compound", "parts": [
                            {"kind": "tiers", "tiers": [(0.30, 3), (0.55, 4)]},
                            {"kind": "trail_high", "q": q, "mult": mult}]}}))
        for q, mult in ((0.55, 2.0), (0.55, 4.0), (0.55, 5.0)):
            out.append((f"solaSel + trail {mult}ATR su p≥q{q:.2f}",
                        {"exit_spec": {"kind": "trail_high", "q": q,
                                       "mult": mult}}))

    elif name == "trail2":
        # §5.6 — la cella vincente di `trail` (5,0 ATR su p≥q0,55) stava sul
        # BORDO della griglia: o si estende o si scarta. 99 ATR = trailing di
        # fatto spento (il livello non viene mai toccato), cioè l'estremo
        # «lasciali correre col solo TP/SL/time-stop del config».
        for q in (0.40, 0.55, 0.70):
            for mult in (5.5, 6.0, 7.0, 8.0, 10.0, 99.0):
                out.append((f"catena + trail {mult}ATR su p≥q{q:.2f}",
                            {"exit_spec": {"kind": "compound", "parts": [
                                {"kind": "tiers", "tiers": [(0.30, 3), (0.55, 4)]},
                                {"kind": "trail_high", "q": q, "mult": mult}]}}))

    elif name == "exitcheck":
        # Verifica dell'uscita graduata su un asset secondario, sulla macchina
        # corretta: sola selezione, la cella adottata su gold_mgc, e le vicine.
        out.append(("sola selezione", {"exit_spec": None}))
        out.append(("incumbent gold_mgc 0,30:3 · 0,55:4",
                    {"exit_spec": {"kind": "tiers",
                                   "tiers": [(0.30, 3), (0.55, 4)]}}))
        for q in (0.15, 0.30, 0.45, 0.55):
            for k in (3, 4, 5):
                out.append((f"1tier q={q:.2f} K={k}",
                            {"exit_spec": {"kind": "tiers", "tiers": [(q, k)]}}))

    elif name == "hours":
        # §3.6 — gate orario adattivo: vieta le N ore col p medio più basso del
        # mese precedente. Si può solo STRINGERE (le 9 ore ereditate non stanno
        # nell'universo annotato), quindi è un test parziale e va detto.
        for n in (1, 2, 3, 4, 6):
            out.append((f"catena + veto delle {n} ore a p più bassa",
                        {"exit_spec": {"kind": "tiers",
                                       "tiers": [(0.30, 3), (0.55, 4)]},
                         "hour_ban": {"n": n}}))

    elif name == "features":
        # §3.8 — lo stato della CATENA come input del GBM, mai provato.
        for tiers in ([(0.30, 3), (0.55, 4)], [(0.45, 4)], [(0.30, 3)]):
            lab = " ".join(f"{q:.2f}:{k}" for q, k in tiers)
            out.append((f"feature-catena {lab}",
                        {"exit_spec": {"kind": "tiers", "tiers": tiers},
                         "chain_features": True}))

    else:
        raise SystemExit(f"esperimento sconosciuto: {name}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--exp", required=True)
    args = ap.parse_args()

    from gbm_elite_harness import _install_asset, ProdHarness
    _install_asset(args.asset)
    h = ProdHarness(args.asset)
    from gbm_elite_lab import eval_variant

    specs = experiments(args.exp)
    out_dir = ROOT / f"storage/research/gbm_elite/{args.asset}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_p = out_dir / f"{args.exp}.json"

    # La selezione di DEFAULT è quella di PRODUZIONE dell'asset, non una
    # costante: gold_mgc gira a keep=0,6 W=75, btc a keep=0,2 W=100. Ereditare
    # i numeri di gold su btc misurerebbe una catena che non esiste.
    print(f"selezione di produzione: keep={h.keep_prod} W={h.w_prod}")
    rows = []
    t0 = time.time()
    for i, (lab, kw) in enumerate(specs, 1):
        kw = {"keep": h.keep_prod, "w": h.w_prod, **kw}
        t = time.time()
        r = eval_variant(h, **kw)
        rows.append({"label": lab, "kwargs": _jsonable(kw),
                     "total": r["total"], "pos": r["pos"], "worst": r["worst"],
                     "n_trades": r["n_trades"], "by_month": r["by_month"]})
        print(f"[{i:3}/{len(specs)}] {lab:44} {r['total']:+9.4f} · "
              f"{r['pos']:2}/12 · {r['worst']:+8.4f} · {r['n_trades']:5}t "
              f"({time.time()-t:.0f}s)", flush=True)
        out_p.write_text(json.dumps(rows, indent=1))
    print(f"\n{len(rows)} varianti in {(time.time()-t0)/60:.1f} min → "
          f"{out_p.relative_to(ROOT)}")
    best = sorted(rows, key=lambda r: -r["total"])[:10]
    print("\nMIGLIORI 10")
    for r in best:
        print(f"  {r['label']:44} {r['total']:+9.4f} · {r['pos']:2}/12 · "
              f"{r['worst']:+8.4f}")
    return 0


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    return o


if __name__ == "__main__":
    sys.exit(main())
