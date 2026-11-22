#!/usr/bin/env python
"""Rigenera i certificati per-run (oos/trades.json) col motore della CATENA.

I trades.json storici di gold_mgc erano il vecchio mondo (fill di stop a prezzi
mai esistiti, +49,27 — INVALIDI, docs/STATO_GOLD_MGC_20260729_SERA.md §2.1;
riproducibili dal tag freeze-20260716-live-paper, regola: il rollback è git).
Con la catena P-ROLL+X3 accesa nei config (enable_signal_chain.py) il replay
canonico standard produce il ledger della catena: questo script lo scrive come
NUOVO certificato del run, così ogni cancello di baseline (sweep_atr, parità)
confronta contro la pipeline vera.

Schema trade: quello del replay canonico (pnl_pct_net, signal_bar, entry_bar…),
lo stesso del ledger onesto di ricerca. Scritture atomiche.

Uso:
    venv/bin/python scripts/regenerate_chain_certificates.py --asset gold_mgc
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def main() -> int:
    from algorithm.chain_switch import assert_lstm_chain_enabled  # interruttore: config/system_mode.json
    assert_lstm_chain_enabled('regenerate_chain_certificates.py')
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--train-id", default=None,
                    help="rigenera SOLO questo run (per la ricostruzione "
                         "interlacciata: freeze_x3 del run i vede i certificati "
                         "CATENA dei run < i)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--entry-mode", default=None,
                    choices=["open_of_entry_bar", "limit_at_threshold"],
                    help="modalita' del prezzo d'ingresso (D0, 04/09/2026): input "
                         "DICHIARATO, stampato dentro ogni certificato. Assente = "
                         "si legge da `execution.entry_mode` dell'overlay; assente "
                         "anche li' = ERRORE DURO (FAIL CLOSED, 08/09/2026).")
    args = ap.parse_args()

    from algorithm.engine.canonical_replay import (resolve_entry_price_mode,
                                                   declare_entry_price_mode,
                                                   entry_mode_for_asset)
    if args.entry_mode:
        declare_entry_price_mode(args.entry_mode, source="--entry-mode")
    elif not os.environ.get("GOLD_ENTRY_PRICE_MODE"):
        # FAIL CLOSED: nessun default. La provenienza e' l'overlay dell'asset.
        entry_mode_for_asset(args.asset)
    entry_mode = resolve_entry_price_mode()
    print(f"ENTRY MODE: {entry_mode}"
          + ("  (CAUSALE ed eseguibile)" if entry_mode == "limit_at_threshold"
             else "  ⚠️ look-ahead storico: NON pubblicabile (CLAUDE.md §CAUSALITA')"),
          flush=True)

    from sweep_atr_params_mgc import MonthReplay, runs_root, net_of
    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    if args.asset == "gold":
        raise SystemExit("gold ha il suo certificato ufficiale — questo script "
                         "è per gli asset della catena (gold_mgc, btc, …).")

    root = runs_root(args.asset)
    runs = sorted(d for d in root.glob("train_*")
                  if ((d / "oos" / "gold_data_oos_upto_now.csv").exists()
                      or (d / "oos" / "gold_data_oos_upto_now.zip").exists()))
    if args.train_id:
        runs = [r for r in runs if r.name == args.train_id]
        if not runs:
            raise SystemExit(f"run {args.train_id} senza frame OOS")
    tot, pos, worst = 0.0, 0, 0.0
    for run in runs:
        mr = MonthReplay(args.asset, run)
        trades = sorted(mr.baseline_trades, key=lambda t: t["entry_bar"])
        net = net_of(trades)
        tot += net; pos += net > 0; worst = min(worst, net)
        payload = {
            "train_id": run.name, "asset": args.asset,
            "entry_mode": entry_mode,
            "engine": "canonical chain (P-ROLL + X3, fill onesti, libro dei costi)",
            "reference": "docs/SEGNALE_COMPLETO_MGC_20260730.md",
            "n_trades": len(trades), "net": net,
            "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "trades": trades,
        }
        out = run / "oos" / "trades.json"
        if not args.dry_run:
            tmp = out.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(payload, indent=1))
            tmp.replace(out)
        print(f"{run.name[6:12]}: {len(trades)} trade · {net:+.4f} → "
              f"{out.relative_to(ROOT)}{' [dry-run]' if args.dry_run else ''}",
              flush=True)
    print(f"\nTOTALE {tot:+.4f} · pos {pos}/{len(runs)} · peggiore {worst:+.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
