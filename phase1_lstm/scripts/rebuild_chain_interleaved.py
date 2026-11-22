#!/usr/bin/env python
"""Ricostruzione INTERLACCIATA dello storico della catena (per-asset).

La semantica di produzione: alla promozione del mese i, i modelli X3 si
allenano sul ledger della CATENA dei mesi < i. Rifare lo storico richiede
quindi l'interlacciamento run-per-run:

    per ogni run in ordine:
        freeze_x3_state --mode train --train-id <run>   (vede i cert. catena < run)
        regenerate_chain_certificates --train-id <run>  (scrive il cert. catena)

(Il loop «prima tutti i freeze, poi tutti i certificati» allena ogni run sul
ledger di SOLA SELEZIONE: misurato su BTC il 31/07, perdeva 5,4 punti — la
lezione è codificata qui.)

Pre-condizioni: config con la catena accesa (enable_signal_chain), seed
P-ROLL congelati (freeze_proll_state --w <adottato>), frame annotati.

Uso: venv/bin/python scripts/rebuild_chain_interleaved.py --asset gold_mgc
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    args = ap.parse_args()

    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    from sweep_atr_params_mgc import runs_root

    root = runs_root(args.asset)
    py = str(ROOT / "venv/bin/python")
    runs = sorted(d.name for d in root.glob("train_*")
                  if (d / "config").is_dir())
    for tid in runs:
        has_frame = ((root / tid / "oos" / "gold_data_oos_upto_now.csv").exists()
                     or (root / tid / "oos" / "gold_data_oos_upto_now.zip").exists())
        for name, cmd in (
            ("freeze_x3", [py, str(ROOT / "scripts/freeze_x3_state.py"),
                           "--asset", args.asset, "--mode", "train",
                           "--train-id", tid]),
            ("certificato", [py, str(ROOT / "scripts/regenerate_chain_certificates.py"),
                             "--asset", args.asset, "--train-id", tid]),
        ):
            if name == "certificato" and not has_frame:
                print(f"{tid}: nessun frame (mese live) — solo freeze_x3")
                continue
            r = subprocess.run(cmd, capture_output=True, text=True)
            tail = "\n".join(((r.stdout or "") + (r.stderr or ""))
                             .strip().splitlines()[-3:])
            if r.returncode != 0:
                print(f"❌ {tid} {name} FALLITO:\n{tail}")
                return 2
            print(f"{tid} {name}: {tail.splitlines()[-1] if tail else 'ok'}",
                  flush=True)
    print("\n✅ ricostruzione interlacciata completa")
    return 0


if __name__ == "__main__":
    sys.exit(main())
