#!/usr/bin/env python
"""Risolve la policy dei segnali di un run, con default gold DICHIARATO.

Regola (2026-07-27, valida per ogni asset — gold_mgc, sp500, btc):

  1. se l'asset ha una policy propria per quel mese, si usa quella;
  2. altrimenti si usa quella del run gold corrispondente, **registrando la scelta**
     dentro il file stesso (`_policy_origin`), cosi' chi legge i risultati sa che le
     soglie e le ore vietate non sono state tarate su quell'asset;
  3. se il mese e' OLTRE l'ultimo run di gold spot (il mese finale di una
     ricostruzione: gold spot non ha ancora quel run), si usa l'ULTIMA policy
     gold esistente, e `_policy_origin.forward_fill_from` lo dichiara. Il mese
     finale non entra in fase 3 e non produce certificato: la sua policy serve
     solo agli step in-sample che nessuno consuma (2026-08-11);
  4. un buco IN MEZZO alla serie gold resta un errore duro: quello e' un guasto.
  5. se il mese e' PRIMA del primo run di gold spot (un asset con storia piu'
     lunga di gold spot, es. gold_def2 2025-05/06), si usa la PRIMA policy gold
     esistente, e `_policy_origin.backward_fill_from` lo dichiara — insieme al
     vizio di causalita': quella policy fu tarata su dati che INCLUDONO il mese
     OOS di questo run. Il mese serve alla base modello (misure a livello
     LSTM), NON produce certificati pubblicabili (2026-09-03).

Il punto 2 non e' un fallback silenzioso: e' un default dichiarato e tracciabile.
Serve perche' la pipeline pretende `sweep/best_config.json` e senza quel file nessun
asset nuovo puo' nemmeno partire — ma un risultato ottenuto con la policy di un altro
strumento va letto sapendolo.

La ritaratura di ore e soglie sull'asset e' un passo SEPARATO e successivo
(`scripts/select_hours_thresholds.py`), da eseguire a pipeline congelata.

Uso:
    venv/bin/python scripts/resolve_asset_policy.py --asset gold_mgc --train-id train_20251001_000000
    venv/bin/python scripts/resolve_asset_policy.py --asset gold_mgc --all
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLD_RUNS = ROOT / "storage/runs"
POLICY_REL = "sweep/best_config.json"


def runs_root(asset: str) -> Path:
    return GOLD_RUNS if asset in ("gold", "") else ROOT / f"storage/runs_{asset}"


def asset_policy_source(asset: str, train_id: str) -> Path | None:
    """Policy propria dell'asset, se esiste: prima per-run, poi per-asset."""
    for cand in (
        ROOT / f"config/assets/{asset}/policies/{train_id}.json",
        ROOT / f"config/assets/{asset}/policy.json",
    ):
        if cand.exists():
            return cand
    return None


def latest_gold_policy_before(train_id: str) -> Path | None:
    """Ultima policy gold ESISTENTE prima di train_id — solo forward-fill.

    Ammessa solo quando train_id e' oltre l'ultimo run di gold spot con policy
    (il mese finale della ricostruzione, che gold spot non ha ancora).
    Per un buco in mezzo alla serie ritorna None: quello resta un errore duro.
    """
    have = sorted(p.parent.parent.name for p in GOLD_RUNS.glob(f"train_*/{POLICY_REL}"))
    if not have or train_id <= have[-1]:
        return None
    return GOLD_RUNS / have[-1] / POLICY_REL


def earliest_gold_policy_after(train_id: str) -> Path | None:
    """Prima policy gold ESISTENTE dopo train_id — solo backward-fill.

    Ammessa solo quando train_id e' PRIMA del primo run di gold spot con policy
    (mesi iniziali di un asset con storia piu' lunga di gold spot).
    Per un buco in mezzo alla serie ritorna None: quello resta un errore duro.
    """
    have = sorted(p.parent.parent.name for p in GOLD_RUNS.glob(f"train_*/{POLICY_REL}"))
    if not have or train_id >= have[0]:
        return None
    return GOLD_RUNS / have[0] / POLICY_REL


def resolve(asset: str, train_id: str, force: bool = False) -> str:
    run_dir = runs_root(asset) / train_id
    if not run_dir.is_dir():
        raise FileNotFoundError(f"run assente: {run_dir}")
    dest = run_dir / POLICY_REL

    if dest.exists() and not force:
        try:
            origin = json.loads(dest.read_text()).get("_policy_origin", {}).get("kind", "?")
        except Exception:
            origin = "?"
        return f"gia' presente ({origin})"

    own = asset_policy_source(asset, train_id)
    forward_fill: Path | None = None
    backward_fill: Path | None = None
    if own is not None:
        src, kind = own, f"asset:{asset}"
    else:
        src = GOLD_RUNS / train_id / POLICY_REL
        kind = "default:gold"
        if not src.exists():
            forward_fill = latest_gold_policy_before(train_id)
            backward_fill = None if forward_fill else earliest_gold_policy_after(train_id)
            if forward_fill is None and backward_fill is None:
                raise FileNotFoundError(
                    f"{train_id}: nessuna policy per '{asset}' e nemmeno la gold di default "
                    f"({src}) — impossibile procedere")
            src = forward_fill or backward_fill

    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = json.loads(src.read_text())
    payload["_policy_origin"] = {
        "kind": kind,
        "source": str(src.relative_to(ROOT)),
        "asset": asset,
        "resolved_at": datetime.now(timezone.utc).isoformat(),
        "note": ("Default gold dichiarato: soglie e ore vietate NON sono tarate su "
                 "questo asset. Ritaratura in select_hours_thresholds.py, a pipeline "
                 "congelata." if kind == "default:gold" else "Policy propria dell'asset."),
    }
    if forward_fill is not None:
        payload["_policy_origin"]["forward_fill_from"] = forward_fill.parent.parent.name
        payload["_policy_origin"]["requested_source"] = str(
            (GOLD_RUNS / train_id / POLICY_REL).relative_to(ROOT))
        payload["_policy_origin"]["note"] += (
            " FORWARD-FILL: gold spot non ha ancora questo run; usata l'ultima "
            "policy gold esistente. Mese finale della ricostruzione: nessun "
            "certificato ne dipende.")
        kind = f"default:gold (forward-fill da {forward_fill.parent.parent.name})"
    if backward_fill is not None:
        payload["_policy_origin"]["backward_fill_from"] = backward_fill.parent.parent.name
        payload["_policy_origin"]["requested_source"] = str(
            (GOLD_RUNS / train_id / POLICY_REL).relative_to(ROOT))
        payload["_policy_origin"]["certificato_pubblicabile"] = False
        payload["_policy_origin"]["note"] += (
            " BACKWARD-FILL: questo mese precede il primo run di gold spot; usata la "
            "PRIMA policy gold esistente. VIZIO DI CAUSALITA' DICHIARATO: quella policy "
            "fu tarata su dati che includono il mese OOS di questo run. Il run serve "
            "alla base modello; il suo certificato NON e' pubblicabile.")
        kind = f"default:gold (backward-fill da {backward_fill.parent.parent.name}, cert. non pubblicabile)"
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2))
    tmp.replace(dest)
    return kind


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--train-id", default=None)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    root = runs_root(args.asset)
    if args.all:
        ids = sorted(d.name for d in root.iterdir()
                     if d.is_dir() and d.name.startswith("train_"))
    elif args.train_id:
        ids = [args.train_id]
    else:
        print("serve --train-id oppure --all")
        return 1

    rc = 0
    for tid in ids:
        try:
            kind = resolve(args.asset, tid, force=args.force)
            print(f"  {tid}: {kind}")
        except FileNotFoundError as e:
            print(f"  {tid}: ERRORE — {e}")
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
