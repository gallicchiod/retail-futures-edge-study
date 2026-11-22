#!/usr/bin/env python
"""STADIO MENSILE — audit dei parametri con ISTERESI (auto-adattivo, non nervoso).

Mandato utente 2026-07-31: «col retrain la pipeline dev'essere autoindipendente
sul mese stesso: lo sweep trova il parametro corretto per quel mese».

MISURA CHE HA DEFINITO IL DISEGNO (M.9, 2026-07-31 notte): la ri-scelta
mensile "prendi il migliore del passato" COSTA — su gold_mgc: menù 26
configurazioni +26,49 · menù 8 +26,95/+27,12 · contro il FISSO +31,67. Il
migliore del passato NON predice il migliore del mese dopo (celle adiacenti
oscillano di ±4 punti). Isteresi misurata: margine 0 → 4 switch → +27,92;
margine 2 → 2 switch → +28,50; **margine ≥5 → 0 switch → +31,67**.

DISEGNO ADOTTATO: l'incumbent (i parametri congelati dell'asset) resta, e
si cambia SOLO se un candidato lo batte sul passato di oltre `--margin`
(default 5,0 — calibrato perché il rumore non lo superi mai). Ogni mese la
pipeline comunque RI-DERIVA da sola tutto ciò che dipende dallo stato:
seed P-ROLL, soglie e modelli X3, stop catastrofico, soglie orchestrator.

COSA FA (alla promozione del mese M, dentro chain_promotion):
  1. valuta ogni configurazione del MENÙ pre-registrato sulla storia
     CERTIFICATA (mesi < M) — ogni cella è una catena causale completa;
  2. sceglie con criterio pre-registrato: totale cumulato passato, a parità
     mediana mensile; con meno di MIN_HIST mesi usa il DEFAULT pre-registrato;
  3. scrive (score_roll_w, x3_tiers) NEL CONFIG DEL SOLO run M e l'artefatto
     `calibration/monthly_policy.json` con la tabella delle evidenze.

Nessuna scelta guarda il mese M: il numero che il sistema produrrà su M è
live-equivalente per costruzione, scelta dei parametri inclusa.

MENÙ (pre-registrato, stabile fra asset — non si cura a mano per asset:
se una cella non è adatta all'asset, il criterio la scarta da solo):
  W ∈ {75, 200} × { (0,30:5) singolo · (0,30:3, 0,55:4) · (0,30:3, 0,50:4)
                    · (0,30:3, 0,55:6) }

Uso:
    venv/bin/python scripts/derive_monthly_policy.py --asset gold_mgc \
        --train-id train_20260701_000000 [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "storage/research/policy_sweep/gold_mgc/scripts"))

MIN_HIST = 6            # storia minima per giudicare uno sfidante
DEFAULT_MARGIN = 5.0    # isteresi: sotto questo margine NON si cambia (M.9)
DEFAULT_W, DEFAULT_TIERS = 200, [(0.30, 5)]      # pre-registrato
TIER_OPTIONS = [None,                      # X3 OFF (sola selezione)
                [(0.30, 5)],
                [(0.30, 3), (0.55, 4)],
                [(0.30, 3), (0.50, 4)],
                [(0.30, 3), (0.55, 6)]]


def build_menu(inc_w: int, inc_tiers):
    """Menù = incumbent SEMPRE + griglia attorno (W dell'asset, 75, 200).

    Includere l'incumbent è obbligatorio: senza, l'audit lo scarterebbe per
    assenza invece che per merito (trappola trovata su BTC 2026-07-31: W100
    con X3 spenta non era nel menù fisso e l'audit stava per accendere l'X3
    contro il verdetto del suo null)."""
    ws = sorted({int(inc_w), 75, 200})
    menu = [(w, t) for w in ws for t in TIER_OPTIONS]
    if (int(inc_w), inc_tiers) not in [(w, t) for w, t in menu]:
        menu.append((int(inc_w), inc_tiers))
    return menu


def label(w, tiers) -> str:
    if not tiers:
        return f"W{w} X3-OFF"
    return f"W{w} " + ",".join(f"{q:.2f}:{k}" for q, k in tiers)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--train-id", required=True)
    ap.add_argument("--keep", type=float, default=None,
                    help="keep P-ROLL dell'asset (default: quello del config "
                         "del run — congelato dal bootstrap per-asset)")
    ap.add_argument("--margin", type=float, default=DEFAULT_MARGIN,
                    help="isteresi: si cambia solo se lo sfidante batte "
                         "l'incumbent di oltre questo margine sul passato")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    from sweep_atr_params_mgc import runs_root
    from chain_variant_eval import VariantHarness
    import m7_gbm_elite_campaign as m7

    root = runs_root(args.asset)
    target = root / args.train_id
    if not (target / "config" / "global_config.json").exists():
        raise SystemExit(f"run {args.train_id} senza config snapshot")
    if args.keep is None:
        _c0 = json.loads((target / "config" / "global_config.json").read_text())
        _k0 = (_c0.get("edge_filters") or {}).get("score_roll_keep_frac")
        if not _k0:
            raise SystemExit(
                f"{args.train_id}: keep P-ROLL assente dal config e non passato "
                f"con --keep. Il keep si congela al bootstrap (policy_sweep) — "
                f"niente default silenzioso.")
        args.keep = float(_k0)
        print(f"keep dal config del run: {args.keep}")

    # mesi con certificato STRETTAMENTE precedenti al run target
    past = sorted(d.name[6:12] for d in root.glob("train_*")
                  if (d / "oos" / "trades.json").exists()
                  and d.name < args.train_id)
    print(f"storia disponibile: {len(past)} mesi ({past[0]}→{past[-1]})"
          if past else "storia vuota")

    if len(past) < MIN_HIST:
        pick_w, pick_tiers, why = DEFAULT_W, DEFAULT_TIERS, \
            f"warmup: {len(past)} mesi < {MIN_HIST} → default pre-registrato"
        table = {}
    else:
        h = VariantHarness(args.asset, ROOT / f"storage/research/policy_sweep/{args.asset}",
                           reuse=True)
        _c1 = json.loads((target / "config" / "global_config.json").read_text())
        _xr1 = _c1.get("exit_rules") or {}
        inc_w0 = int((_c1.get("edge_filters") or {}).get("score_roll_w") or DEFAULT_W)
        inc_tiers0 = ([tuple(t) for t in _xr1["x3_tiers"]]
                      if _xr1.get("x3_enabled") and _xr1.get("x3_tiers")
                      else ([tuple(DEFAULT_TIERS)] if _xr1.get("x3_enabled")
                            else None))
        inc_x3_off = inc_tiers0 is None
        table = {}
        for w, tiers in build_menu(inc_w0, inc_tiers0):
            m7.KEEP, m7.W = args.keep, w
            t0 = time.time()
            inh = {mm: h.inherited_hours for mm in h.months}
            v = (h.eval_chain(inh, x3=None, keep=args.keep, w=w) if not tiers
                 else m7.extended_eval(h, {"strategy": ("timestop",
                                                        [tuple(t) for t in tiers])}))
            hist_vals = [v["by_month"][m] for m in past if m in v["by_month"]]
            if not hist_vals:
                continue
            table[label(w, tiers)] = {
                "w": w, "tiers": ([list(t) for t in tiers] if tiers else None),
                "x3_off": not bool(tiers),
                "past_total": round(float(sum(hist_vals)), 4),
                "past_median": round(float(np.median(hist_vals)), 4),
                "past_pos": int(sum(1 for x in hist_vals if x > 0)),
                "past_worst": round(float(min(hist_vals)), 4)}
            print(f"  {label(w, tiers):26s} passato {table[label(w,tiers)]['past_total']:+8.3f} "
                  f"· {table[label(w,tiers)]['past_pos']}/{len(hist_vals)} "
                  f"· med {table[label(w,tiers)]['past_median']:+6.3f} "
                  f"· {time.time()-t0:.0f}s", flush=True)
        # ISTERESI: l'incumbent (config attuale del run) resta, salvo che uno
        # sfidante lo batta sul passato di oltre --margin (M.9: senza questo
        # guard la ri-scelta mensile costa ~5 punti inseguendo il rumore).
        inc_w, inc_tiers = inc_w0, inc_tiers0
        inc_lbl = label(inc_w, inc_tiers)
        # Se l'incumbent ha X3 SPENTA (decisione presa dal null di assegnazione,
        # es. BTC), l'audit mensile NON può riaccenderla: il gate dell'X3 è il
        # null, non il totale passato. Gli sfidanti X3-on restano nel report.
        cand = {k: r for k, r in table.items()
                if not (inc_x3_off and not r.get("x3_off"))}
        best = max(cand.items(),
                   key=lambda kv: (kv[1]["past_total"], kv[1]["past_median"]))
        inc_total = table.get(inc_lbl, {}).get("past_total")
        if inc_total is None:
            pick_w, pick_tiers = best[1]["w"], [tuple(t) for t in best[1]["tiers"]]
            why = (f"incumbent {inc_lbl} non nel menù → adottato il migliore "
                   f"del passato ({best[1]['past_total']:+.3f})")
        elif best[0] != inc_lbl and best[1]["past_total"] > inc_total + args.margin:
            pick_w, pick_tiers = best[1]["w"], [tuple(t) for t in best[1]["tiers"]]
            why = (f"CAMBIO: {best[0]} batte l'incumbent {inc_lbl} di "
                   f"{best[1]['past_total'] - inc_total:+.3f} > margine "
                   f"{args.margin} sui {len(past)} mesi passati")
        else:
            pick_w, pick_tiers = inc_w, inc_tiers
            gap = (best[1]["past_total"] - inc_total) if inc_total is not None else 0.0
            why = (f"CONFERMATO l'incumbent {inc_lbl}: il miglior sfidante "
                   f"({best[0]}) è avanti di {gap:+.3f} ≤ margine {args.margin} "
                   f"→ sotto la soglia del rumore (M.9)")

    print(f"\nSCELTA per {args.train_id}: {label(pick_w, pick_tiers)} — {why}")

    cfg_p = target / "config" / "global_config.json"
    cfg = json.loads(cfg_p.read_text())
    cfg.setdefault("edge_filters", {})["score_roll_w"] = pick_w
    cfg.setdefault("edge_filters", {})["score_roll_keep_frac"] = args.keep
    if pick_tiers:
        cfg["exit_rules"] = {"x3_enabled": True,
                             "x3_tiers": [[q, k] for q, k in pick_tiers],
                             "_comment": "audit mensile con isteresi "
                                         "(derive_monthly_policy.py) — nessuna "
                                         "scelta ha visto questo mese"}
    else:
        cfg["exit_rules"] = {"x3_enabled": False,
                             "_comment": "X3 non adottata su questo asset "
                                         "(null di assegnazione non battuto); "
                                         "l'audit mensile non la riaccende"}
    art = {"asset": args.asset, "train_id": args.train_id,
           "chosen": {"score_roll_w": pick_w, "keep": args.keep,
                      "x3_tiers": ([[q, k] for q, k in pick_tiers]
                                   if pick_tiers else None),
                      "x3_enabled": bool(pick_tiers)},
           "reason": why, "menu_evaluated": table,
           "history_months": past, "min_hist": MIN_HIST,
           "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if args.dry_run:
        print("[dry-run] nessuna scrittura")
        return 0
    tmp = cfg_p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, indent=2))
    tmp.replace(cfg_p)
    ap_ = target / "calibration" / "monthly_policy.json"
    ap_.parent.mkdir(parents=True, exist_ok=True)
    tmp2 = ap_.with_suffix(".json.tmp")
    tmp2.write_text(json.dumps(art, indent=1))
    tmp2.replace(ap_)
    print(f"scritto: {cfg_p.relative_to(ROOT)} + {ap_.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
