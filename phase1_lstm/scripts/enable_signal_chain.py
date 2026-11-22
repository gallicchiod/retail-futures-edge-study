#!/usr/bin/env python
"""Accende DEFINITIVAMENTE la catena del segnale validata nei config di un asset.

Catena (replay-validata su gold_mgc 2026-07-30, parità bit-identica 12/12:
+12,65 la selezione, +21,08 con l'exit — docs/SEGNALE_COMPLETO_MGC_20260730.md):

  edge_filters.score_roll_keep_frac / score_roll_w   → gate P-ROLL (selezione)
  exit_rules.x3_enabled / x3_timestop_bars           → time-stop difensivo X3

Scrive i parametri in TUTTI i config SSOT dell'asset:
  * storage/<runs_root>/<tid>/config/global_config.json  (snapshot per-run)
  * config/runs/<asset>_train_*.json                     (sorgenti dei run)
  * config/runs/research/<asset>_prod_full.json          (template, se esiste)

Pre-condizione fail-loud: ogni run DEVE già avere gli artefatti
calibration/proll_state.json e calibration/x3_state.json (freeze_proll_state.py,
freeze_x3_state.py) — la catena accesa senza stato è un errore duro nel motore.

I parametri vengono dal policy sweep per-asset (scripts/policy_sweep.py) o, per
gold_mgc, dai valori replay-validati (default). Scritture atomiche (tmp→rename).

Uso:
    venv/bin/python scripts/enable_signal_chain.py --asset gold_mgc
    venv/bin/python scripts/enable_signal_chain.py --asset gold_mgc --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def patch(path: Path, keep: float, w: int, x3_k: int, dry: bool,
          with_x3: bool = True, tiers: list | None = None) -> str:
    d = json.loads(path.read_text())
    ef = d.get("edge_filters")
    if not isinstance(ef, dict) or not ef.get("enabled", False):
        return "SKIP (edge_filters assenti/spenti)"
    ef["score_roll_keep_frac"] = keep
    ef["score_roll_w"] = w
    if with_x3 and tiers:
        d["exit_rules"] = {"x3_enabled": True, "x3_tiers": tiers,
                           "_comment": "X3 ESCALATION a livelli (2026-07-31, "
                                       "logica unica): p ≤ soglia(q) del primo "
                                       "tier → time-stop K; soglie per-run in "
                                       "calibration/x3_state.json (tier_thresholds)"}
    elif with_x3:
        d["exit_rules"] = {"x3_enabled": True, "x3_timestop_bars": x3_k,
                           "_comment": "X3 time-stop difensivo (2026-07-30, replay-"
                                       "validato +12,65→+21,08); stato per-run "
                                       "calibration/x3_state.json"}
    else:
        # spegnimento ESPLICITO: «X3 non adottata» è uno stato, non un'assenza
        # (--no-x3 che lasciava un eventuale true = trappola trovata su BTC).
        d["exit_rules"] = {"x3_enabled": False,
                           "_comment": "X3 NON adottata su questo asset (null di "
                                       "assegnazione non battuto) — decisione in "
                                       "storage/research/policy_sweep/<asset>/"
                                       "x3_default_null.json"}
    d["_signal_chain"] = {"enabled_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          "reference": "docs/SEGNALE_COMPLETO_MGC_20260730.md"}
    if not dry:
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(d, indent=2))
        tmp.replace(path)
    return f"OK (keep={keep} w={w} x3_k={x3_k})"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--keep", type=float, default=0.6)
    ap.add_argument("--w", type=int, default=200)
    ap.add_argument("--x3-k", type=int, default=5, dest="x3_k")
    ap.add_argument("--tiers", default=None,
                    help="X3 escalation: 'q:K,q:K' (es. '0.30:3,0.55:4') — "
                         "scrive exit_rules.x3_tiers (logica unica 2026-07-31)")
    ap.add_argument("--no-x3", action="store_true", dest="no_x3",
                    help="accendi SOLO la selezione P-ROLL (passo 3 del bootstrap "
                         "per asset nuovo: X3 si allena sul ledger della selezione)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    from sweep_atr_params_mgc import runs_root
    tiers = None
    if args.tiers:
        tiers = [[float(q), int(k)] for q, k in
                 (t.split(":") for t in args.tiers.split(","))]
    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    root = runs_root(args.asset)

    runs = sorted(d for d in root.glob("train_*")
                  if (d / "config" / "global_config.json").exists())
    if not runs:
        raise SystemExit(f"nessun run con config snapshot sotto {root}")
    missing = [r.name for r in runs
               if not (r / "calibration" / "proll_state.json").exists()
               or (not args.no_x3
                   and not (r / "calibration" / "x3_state.json").exists())]
    if missing:
        raise SystemExit(
            f"artefatti catena assenti per {missing} — eseguire prima "
            f"freeze_proll_state.py e freeze_x3_state.py. Niente catena senza stato.")

    targets = [r / "config" / "global_config.json" for r in runs]
    targets += sorted((ROOT / "config/runs").glob(f"{args.asset}_train_*.json"))
    tpl = ROOT / f"config/runs/research/{args.asset}_prod_full.json"
    if tpl.exists():
        targets.append(tpl)

    for t in targets:
        res = patch(t, args.keep, args.w, args.x3_k, args.dry_run,
                    with_x3=not args.no_x3, tiers=tiers)
        print(f"{t.relative_to(ROOT)}: {res}{' [dry-run]' if args.dry_run else ''}")
    print(f"\n{len(targets)} config aggiornati — la catena è la pipeline di "
          f"'{args.asset}'. Rivalidare col replay (parità attesa: riferimenti "
          f"in storage/research/signal_complete/).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
