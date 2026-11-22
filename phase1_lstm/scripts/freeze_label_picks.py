#!/usr/bin/env python
"""Congela i pick del label sweep FULL di un asset in config/assets/label_picks/<asset>.json.

E' il passo «sweep una volta → pick congelati» del protocollo cartelle-pulite
(DELEGA_SISTEMA_DEFINITIVO §7-bis): i risultati vivono DENTRO la radice run che il
rebuild definitivo azzera, quindi vanno estratti PRIMA del wipe. Questo script:

  1. legge `storage/runs_<asset>/<tid>/label_sweep/result.json` per ogni mese;
  2. scrive `config/assets/label_picks/<asset>.json` (train_id → 7 pick + provenienza);
  3. archivia i result completi in `storage/research/label_sweep_archive/<asset>/`.

Il generatore di config (make_asset_run_config) applica i pick sopra la base
ereditata; il cancello di parita' li riconosce come divergenze dichiarate.

Uso:
    venv/bin/python scripts/freeze_label_picks.py --asset btc
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PICK_KEYS = ("sg_window_small", "sg_window_medium", "sg_window_large",
             "atr_period", "sensitivity", "min_bars_between", "min_diff_ratio")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--min-months", type=int, default=10,
                    help="mesi minimi con risultato: sotto, errore duro (sweep incompleto)")
    args = ap.parse_args()

    runs_root = ROOT / ("storage/runs" if args.asset == "gold" else f"storage/runs_{args.asset}")
    results = sorted(runs_root.glob("train_*/label_sweep/result.json"))
    if len(results) < args.min_months:
        print(f"❌ solo {len(results)} mesi con label sweep sotto {runs_root} "
              f"(minimo {args.min_months}): sweep incompleto, non congelo pick parziali.")
        return 2

    picks: dict[str, dict] = {}
    arch = ROOT / "storage/research/label_sweep_archive" / args.asset
    arch.mkdir(parents=True, exist_ok=True)
    for rj in results:
        tid = rj.parts[-3]
        d = json.loads(rj.read_text())
        best = (d.get("result") or {}).get("best_config") or {}
        missing = [k for k in PICK_KEYS if k not in best]
        if missing:
            print(f"❌ {tid}: best_config senza {missing} — risultato malformato, stop.")
            return 2
        picks[tid] = {k: best[k] for k in PICK_KEYS}
        picks[tid]["_provenance"] = {
            "mode": d.get("mode"),
            "best_score": (d.get("result") or {}).get("best_score"),
            "test_score": (d.get("result") or {}).get("test_score"),
            "total_trials": (d.get("result") or {}).get("total_trials"),
            "swept_at": d.get("seconds") and datetime.now(timezone.utc).isoformat(),
            "source": str(rj.relative_to(ROOT)),
        }
        # archivio fuori dalla radice che verra' azzerata
        dst = arch / tid
        dst.mkdir(parents=True, exist_ok=True)
        for f in rj.parent.iterdir():
            shutil.copy2(f, dst / f.name)

    out = ROOT / "config/assets/label_picks" / f"{args.asset}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "_comment": (f"Pick del label sweep FULL di {args.asset} (2026-07-29): 7 chiavi "
                     "per mese, applicate da make_asset_run_config sopra la base "
                     "ereditata da gold. Il cancello di parita' le riconosce. "
                     "Rigenerabile con scripts/freeze_label_picks.py; archivio completo "
                     f"in storage/research/label_sweep_archive/{args.asset}/."),
        **picks,
    }
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(out)
    print(f"✅ {len(picks)} mesi congelati in {out.relative_to(ROOT)}")
    print(f"   archivio: storage/research/label_sweep_archive/{args.asset}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
