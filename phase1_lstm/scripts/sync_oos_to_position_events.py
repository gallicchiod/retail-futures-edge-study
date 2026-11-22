#!/usr/bin/env python3
"""Sync OOS trades → position_events.json (file letto dal web per il mese live).

Il simulator genera i trade OOS in `storage/runs/<train_id>/oos/trades.json`, ma il
web, per il mese live corrente, legge `gold_sistem/gold_app/backend/data/position_events.json`
(eventi OPEN/CLOSE scritti dal motore live). Questo script converte i trade OOS di un
mese in eventi OPEN/CLOSE e li riversa in position_events, SOSTITUENDO le voci di quel
mese (così spariscono i residui live stale e resta un solo set coerente).

Uso:
    python3 scripts/sync_oos_to_position_events.py --train-id train_20260601_000000 [--apply]
Senza --apply è dry-run (mostra cosa farebbe, non scrive).
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PE_PATH = PROJECT_ROOT / "gold_sistem" / "gold_app" / "backend" / "data" / "position_events.json"


def _norm_ts(ts: str) -> str:
    """Normalizza un timestamp a 'YYYY-MM-DDTHH:MM:SSZ' (UTC)."""
    s = str(ts or "").strip()
    if not s:
        return s
    s = s.replace("Z", "").split(".")[0]  # drop frazioni e Z
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return s + "Z" if not s.endswith("Z") else s
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _trade_to_events(trade: dict[str, Any], idx: int, train_id: str,
                     asset: str) -> list[dict[str, Any]]:
    """Converte un trade OOS in una coppia di eventi OPEN + CLOSE.

    26/08 sera: ogni evento è timbrato con l'asset — il ledger è condiviso fra
    asset e i rimpiazzi-mese devono colpire SOLO il proprio (una sync btc non
    deve mai toccare gli eventi gold dello stesso mese, e viceversa)."""
    entry_ts = _norm_ts(trade.get("entry_time"))
    exit_ts = _norm_ts(trade.get("exit_time"))
    side = str(trade.get("side") or "").upper()
    signal = str(trade.get("signal") or ("SELL" if side == "SHORT" else "BUY")).upper()
    pid = f"oossim_{train_id}_{idx}"
    pnl_pct = float(trade.get("pnl_pct") or 0.0)
    base_pos = {
        "position_id": pid,
        "side": side,
        "signal": signal,
        "entry_price": trade.get("entry_price"),
        "entry_time": entry_ts,
        "prob_score": float(trade.get("prob_score") or 0.0),
        "size_fraction": 1.0,
        "regime_type": "UNKNOWN",
        "ats_v3": True,
    }
    open_ev = {
        "event_type": "OPEN",
        "timestamp": entry_ts,
        "asset": asset,
        "run_id": f"oossim_{train_id}",
        "position": {**base_pos, "status": "OPEN", "exit_time": None, "exit_price": None, "pnl_realized": 0.0},
    }
    close_ev = {
        "event_type": "CLOSE",
        "timestamp": exit_ts,
        "asset": asset,
        "run_id": f"oossim_{train_id}",
        "position": {
            **base_pos,
            "status": "CLOSED",
            "exit_price": trade.get("exit_price"),
            "exit_time": exit_ts,
            "exit_reason": str(trade.get("exit_reason") or "").upper(),
            "pnl_realized": float(trade.get("pnl") or 0.0),
            "pnl_pct": pnl_pct,
            "gross_pnl_pct": float(trade.get("gross_pnl_pct") or pnl_pct),
            "pnl_pct_net": pnl_pct,
            "source": "oos_sim",
        },
    }
    return [open_ev, close_ev]


def _runs_root(asset: str) -> Path:
    """Radice run dell'asset. `gold` = gold spot, cioè `storage/runs`.

    Prima del 2026-08-13 la radice era cablata su `storage/runs`: chiamato dal
    live di un asset in catena leggeva i trade di gold SPOT e li pubblicava nel
    backend. Non falliva — i `train_id` sono omonimi fra i namespace, quindi il
    file esisteva ed era quello sbagliato.
    """
    if asset in ("gold", ""):
        return PROJECT_ROOT / "storage" / "runs"
    root = PROJECT_ROOT / f"storage/runs_{asset}"
    if not root.is_dir():
        raise SystemExit(f"radice run inesistente per '{asset}': {root}")
    return root


def sync(train_id: str, apply: bool, asset: str, mirror_history: bool = False, era_start: str | None = None) -> None:
    """Converte i trade OOS del train_id e li riversa in position_events (sostituendo il mese)."""
    oos_path = _runs_root(asset) / train_id / "oos" / "trades.json"
    raw = json.loads(oos_path.read_text())
    trades = raw if isinstance(raw, list) else raw.get("trades", [])
    if not trades:
        print(f"⚠️  Nessun trade OOS in {oos_path}")
        return
    month = str(trades[0].get("oos_month") or _norm_ts(trades[0].get("entry_time"))[:7])
    new_events: list[dict[str, Any]] = []
    for i, t in enumerate(trades):
        new_events.extend(_trade_to_events(t, i, train_id, asset))

    existing = json.loads(PE_PATH.read_text()) if PE_PATH.exists() else []
    if not isinstance(existing, list):
        existing = []
    # Il rimpiazzo-mese rimuove SOLO gli eventi propri: run_id oossim_* E asset
    # coincidente. Gli eventi del motore live (run_id live_*) sono SSOT del mese
    # e non si toccano MAI (26/08: filtro mancante = 3 trade live cancellati,
    # recuperati dai .bak); gli oossim di ALTRI asset nello stesso mese nemmeno
    # (il ledger è condiviso: una sync btc non deve spazzare l'oro). Eventi
    # oossim senza chiave 'asset' sono gold_mgc: pregresso migrato il 26/08.
    kept = [
        e for e in existing
        if isinstance(e, dict)
        and not (str(e.get("timestamp") or "")[:7] == month
                 and str(e.get("run_id") or "").startswith("oossim")
                 and str(e.get("asset") or "gold_mgc") == asset)
    ]
    removed = len(existing) - len(kept)
    merged = kept + new_events
    merged.sort(key=lambda e: str(e.get("timestamp") or ""))

    print(f"  mese: {month} | trade OOS: {len(trades)} → {len(new_events)} eventi (OPEN+CLOSE)")
    print(f"  position_events: rimuovo {removed} voci del mese, tengo {len(kept)}, totale nuovo {len(merged)}")
    if not apply:
        print("  DRY-RUN (nessuna scrittura). Aggiungi --apply per scrivere.")
        return
    PE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if PE_PATH.exists():
        bak = PE_PATH.with_suffix(f".json.bak_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        shutil.copy2(PE_PATH, bak)
        print(f"  backup: {bak}")
    tmp = PE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(merged, indent=2))
    tmp.replace(PE_PATH)
    if era_start:
        vecchi_ev = [e for e in merged if str(e.get("timestamp", ""))[:10] < era_start]
        if vecchi_ev:
            bak_ev = PE_PATH.with_suffix(".pre_era.json")
            if not bak_ev.exists():
                bak_ev.write_text(json.dumps({"events": vecchi_ev}, indent=1))
            merged = [e for e in merged if str(e.get("timestamp", ""))[:10] >= era_start]
            PE_PATH.write_text(json.dumps(merged, indent=2))
            print(f"  ✂️  era-start {era_start}: {len(vecchi_ev)} eventi pre-era archiviati")
    print(f"  ✅ scritto {PE_PATH} ({len(merged)} eventi)")
    if mirror_history:
        import json as _json
        run_th = _runs_root(asset) / train_id / "oos" / "trades_history.json"
        bk_th = Path("gold_sistem/gold_app/backend/data/trades_history.json")
        if run_th.exists():
            rj = _json.loads(run_th.read_text())
            rtr = rj.get("trades", rj) if isinstance(rj, dict) else rj
            try:
                cj = _json.loads(bk_th.read_text())
            except (OSError, ValueError):
                cj = {"trades": []}
            ctr = cj.get("trades", cj) if isinstance(cj, dict) else cj
            # 26/08 sera: il mirror SOSTITUISCE il mese sincronizzato (come gli
            # eventi) — un resync del mese non deve lasciare residui della
            # versione precedente (i 21 trade-fantasma insegnano). SOLO il
            # proprio asset: il registro backend è condiviso, una sync btc non
            # deve spazzare il mese gold. Righe senza chiave 'asset' sono
            # gold_mgc (pregresso migrato il 26/08); i nuovi si timbrano qui.
            mese_pref = month if "-" in str(month) else f"{month[:4]}-{month[4:6]}"
            ctr = [t for t in ctr
                   if str(t.get("entry_time", ""))[:7] != mese_pref
                   or str(t.get("asset") or "gold_mgc") != asset]
            nuovi = [{**t, "asset": asset} for t in rtr]
            ctr.extend(nuovi)
            ctr.sort(key=lambda t: str(t.get("entry_time")))
            out_j = cj if isinstance(cj, dict) else {"trades": ctr}
            out_j["trades"] = ctr
            if era_start:
                vecchi = [t for t in ctr if str(t.get("entry_time", ""))[:10] < era_start]
                if vecchi:
                    bak = bk_th.with_suffix(".pre_era.json")
                    if not bak.exists():
                        bak.write_text(_json.dumps({"trades": vecchi}, indent=1))
                    ctr = [t for t in ctr if str(t.get("entry_time", ""))[:10] >= era_start]
                    out_j["trades"] = ctr
                    print(f"  ✂️  era-start {era_start}: {len(vecchi)} trade pre-era archiviati")
            bk_th.write_text(_json.dumps(out_j, indent=1))
            print(f"  ✅ mirror-history: +{len(nuovi)} trade nel registro live ({len(ctr)} totali)")
        else:
            print("  ⚠️ mirror-history: trades_history del run assente")


def main() -> None:
    ap = argparse.ArgumentParser(description="Sync OOS trades → position_events.json")
    ap.add_argument("--train-id", required=True)
    # Obbligatorio: i train_id sono OMONIMI fra i namespace (storage/runs,
    # runs_gold_mgc, runs_btc), quindi una radice sbagliata non fallisce — trova
    # un file plausibile e pubblica i trade dell'asset sbagliato nel backend.
    ap.add_argument("--asset", required=True,
                    help="asset dei trade OOS da pubblicare ('gold' = gold spot)")
    ap.add_argument("--apply", action="store_true", help="Scrive davvero (default dry-run)")
    ap.add_argument("--era-start", default=None,
                    help="26/08: inizio dell'ERA di produzione (YYYY-MM-DD). Eventi e "
                         "trade del registro live PRECEDENTI vengono archiviati in "
                         "*.pre_era.json (una volta) e rimossi: il vecchio sistema non "
                         "somma piu' col nuovo. STRADA UNICA per lo stato della UI live.")
    ap.add_argument("--mirror-history", action="store_true",
                    help="26/08: specchia ANCHE i trade OOS del run nel registro live del "
                         "backend (trades_history.json), dedup per entry_time. Serve al "
                         "bootstrap del mese live: senza, la UI 'storico' non vede il mese "
                         "in corso finche' il motore live non scrive il primo trade. "
                         "STRADA UNICA: questo e' l'unico generatore di quello stato.")
    args = ap.parse_args()
    sync(args.train_id, args.apply, args.asset, mirror_history=args.mirror_history, era_start=args.era_start)


if __name__ == "__main__":
    main()
