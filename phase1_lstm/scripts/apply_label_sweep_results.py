#!/usr/bin/env python
"""Applica i risultati del label sweep ai run gold_mgc e rigenera le label.

## Perché serve

`gold_train.py:156` forza `auto_apply = False` quando `asset != 'gold'`, per impedire a
un run non-gold di scrivere nel `config/global_config.json` **condiviso** — protezione
giusta, è già successo che SP500 sovrascrivesse gli orari di gold. Ma `auto_apply`
governa *tutta* l'applicazione del risultato, non solo la scrittura condivisa: per
`gold_mgc` lo sweep calcola 300 trial e li getta.

Misurato: 6 mesi su 6 hanno densità pivot identica al terzo decimale fra la corsa CON
sweep e quella SENZA (0,531 / 0,517 / 0,264 / 0,386 / 0,499 / 0,576).

## Cosa fa questo script

I trial NON sono persi: ogni sweep salva la tabella completa in
`storage/label_sweep/sweep_full_<YYYYMMDD>_<HHMMSS>.csv`, dove il timestamp è l'istante
di avvio. Lo script associa ogni CSV al mese che lo ha generato, estrae la riga con lo
score migliore, scrive quei parametri nel config **run-scoped** (mai in quello
condiviso) e rigenera le sole label. Recupera così ~50 minuti di calcolo per mese senza
rifare lo sweep.

L'associazione CSV→mese non è euristica: si legge dal log del batch, che registra
l'orario di avvio di ogni run, e si prende il CSV il cui timestamp cade nella finestra
di quel run. Se un mese non ha un CSV associabile, viene **saltato con avviso** — mai
applicato un config di un altro mese.

Uso::

    venv/bin/python scripts/apply_label_sweep_results.py --dry-run
    venv/bin/python scripts/apply_label_sweep_results.py
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd

LOG = logging.getLogger("apply_sweep")
ROOT = Path(__file__).resolve().parents[1]
VENV_PY = ROOT / "venv/bin/python"
# Niente asset cablato (2026-08-13): questo script lancia `gold_train.py
# --force-relabel`, che RISCRIVE 3_labels.csv. Con ASSET fisso, dargli il
# --batch-log di uno sweep di un altro asset rietichettava gold_mgc in silenzio,
# e il nome del file di log non contiene l'asset. Ora si dichiara (vedi main()).
ASSET = ""
RUNS_ROOT: Path | None = None
SWEEP_DIR = ROOT / "storage/label_sweep"
CFG_DIR = ROOT / "config/runs"

# Mappatura nomi sweep -> chiavi config. Estratta dal bytecode di
# algorithm/sweep/sweep_labels.pyc (sourceless): l'unico rinomino è min_bars_between.
PARAM_MAP = {
    "sg_window_small": "sg_window_small",
    "sg_window_medium": "sg_window_medium",
    "sg_window_large": "sg_window_large",
    "atr_period": "atr_period",
    "sensitivity": "sensitivity",
    "min_bars_between": "min_bars_between_pivots",
    "min_diff_ratio": "min_diff_ratio",
}


def run_windows(batch_log: Path) -> list[tuple[datetime, str]]:
    """(istante di avvio, train_id) per ogni run, letti dal log del batch."""
    if not batch_log.exists():
        raise FileNotFoundError(f"log del batch assente: {batch_log}")
    out: list[tuple[datetime, str]] = []
    pat = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d+ INFO \[\d+/\d+\] (train_\S+) — avvio")
    for line in batch_log.read_text(errors="replace").splitlines():
        m = pat.match(line)
        if m:
            out.append((datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"), m.group(2)))
    return out


def sweep_files() -> list[tuple[datetime, Path]]:
    """(istante nel nome, file) per ogni tabella di sweep."""
    out = []
    for p in SWEEP_DIR.glob("sweep_full_*.csv"):
        m = re.search(r"sweep_full_(\d{8})_(\d{6})\.csv$", p.name)
        if m:
            out.append((datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S"), p))
    return sorted(out)


def match(windows: list[tuple[datetime, str]],
          sweeps: list[tuple[datetime, Path]]) -> dict[str, Path]:
    """Associa a ogni run il CSV avviato dentro la sua finestra temporale."""
    pairs: dict[str, Path] = {}
    for i, (t0, tid) in enumerate(windows):
        t1 = windows[i + 1][0] if i + 1 < len(windows) else datetime.max
        cand = [p for ts, p in sweeps if t0 <= ts < t1]
        if len(cand) == 1:
            pairs[tid] = cand[0]
        elif len(cand) > 1:
            LOG.warning("%s: %d CSV nella stessa finestra — saltato per ambiguità", tid, len(cand))
        else:
            LOG.warning("%s: nessun CSV di sweep nella sua finestra — saltato", tid)
    return pairs


def best_params(csv: Path) -> tuple[dict[str, Any], float]:
    """Riga col punteggio migliore, tradotta in chiavi di config."""
    d = pd.read_csv(csv)
    if "score" not in d.columns:
        raise ValueError(f"{csv.name}: manca la colonna 'score'")
    d = d[d["score"].notna()]
    if d.empty:
        raise ValueError(f"{csv.name}: nessun trial con score valido")
    row = d.loc[d["score"].idxmax()]
    params = {}
    for src, dst in PARAM_MAP.items():
        if src in d.columns and pd.notna(row[src]):
            v = row[src]
            params[dst] = int(v) if float(v).is_integer() else float(v)
    return params, float(row["score"])


def apply_to_config(train_id: str, params: dict[str, Any], score: float) -> Path:
    """Scrive i parametri nel config RUN-SCOPED. Mai nel global_config condiviso."""
    p = CFG_DIR / f"{ASSET}_{train_id}.json"
    if not p.exists():
        raise FileNotFoundError(f"config run assente: {p}")
    cfg = json.loads(p.read_text())
    lb = cfg.setdefault("labelling", {})
    before = {k: lb.get(k) for k in params}
    lb.update(params)
    lb["_comment_sweep_applied"] = (
        f"Parametri dal label sweep full (score {score:.2f}), applicati "
        f"{datetime.now().isoformat(timespec='seconds')} da apply_label_sweep_results.py. "
        f"Prima erano: {before}. gold_train non li applica da solo per gli asset non-gold "
        f"(auto_apply forzato a False per non scrivere nel config condiviso).")
    pl = cfg.setdefault("training", {}).setdefault("pipeline", {})
    pl["fetch_data"] = False          # 1_raw gia' su disco
    pl["calculate_features"] = False  # 2_features non dipende dalle label
    pl["generate_labels"] = True
    pl["sweep_labeling"] = False      # gia' fatto, non rifarlo
    p.write_text(json.dumps(cfg, indent=2))
    return p


def regen_labels(train_id: str, cfg: Path, timeout_s: int) -> tuple[bool, str]:
    log_path = RUNS_ROOT / "_logs" / f"{train_id}_relabel.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    # --force-relabel e' OBBLIGATORIO: senza, la pipeline vede 3_labels.csv gia' presente
    # e stampa "⚡ Reuse existing labels", riscrivendo lo stesso file. Misurato: pivot
    # identici prima e dopo su 10 mesi su 10, con i parametri sweepati gia' nel config.
    cmd = [str(VENV_PY), "-u", "legacy_lstm/gold_train.py", "--asset", ASSET,
           "--config", str(cfg.relative_to(ROOT)), "--train-id", train_id,
           "--force-relabel", "--verbose"]
    with log_path.open("w") as fh:
        rc = subprocess.call(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout_s)
    return rc == 0, str(log_path.relative_to(ROOT))


def pivots(train_id: str) -> Optional[tuple[int, float]]:
    f = RUNS_ROOT / train_id / "3_labels.csv"
    if not f.exists():
        return None
    d = pd.read_csv(f, usecols=lambda c: c in ("is_min", "is_max"))
    n = len(d)
    p = int(d["is_min"].fillna(0).sum() + d["is_max"].fillna(0).sum())
    return p, 100 * p / n if n else 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description="Applica i risultati del label sweep e rigenera le label")
    ap.add_argument("--batch-log", required=True, help="log del batch che ha eseguito gli sweep")
    ap.add_argument("--asset", required=True,
                    help="asset da rietichettare — obbligatorio: questo script "
                         "lancia gold_train --force-relabel, che riscrive 3_labels.csv")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--timeout", type=int, default=1800)
    args = ap.parse_args()
    global ASSET, RUNS_ROOT
    ASSET = args.asset
    RUNS_ROOT = ROOT / ("storage/runs" if ASSET == "gold" else f"storage/runs_{ASSET}")
    if not RUNS_ROOT.is_dir():
        LOG.error("radice run inesistente per '%s': %s", ASSET, RUNS_ROOT)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    pairs = match(run_windows(Path(args.batch_log)), sweep_files())
    if not pairs:
        LOG.error("nessuna associazione run↔sweep: niente da applicare")
        return 1
    LOG.info("%d run con risultato di sweep recuperabile", len(pairs))

    print(f"\n{'train_id':<26} {'score':>7} {'parametri dal sweep'}")
    plan = {}
    for tid, csv in sorted(pairs.items()):
        try:
            params, score = best_params(csv)
        except Exception as exc:
            LOG.warning("%s: %s", tid, exc)
            continue
        plan[tid] = (params, score)
        short = " ".join(f"{k.replace('_pivots','').replace('sg_window_','sg_')}={v}" for k, v in params.items())
        print(f"{tid:<26} {score:>7.2f} {short}")
    if args.dry_run:
        print("\n[dry-run] nessuna scrittura")
        return 0

    print(f"\n{'train_id':<26} {'pivot prima':>12} {'pivot dopo':>11} {'esito':>8}")
    ok = 0
    for tid, (params, score) in sorted(plan.items()):
        before = pivots(tid)
        cfg = apply_to_config(tid, params, score)
        try:
            good, log = regen_labels(tid, cfg, args.timeout)
        except subprocess.TimeoutExpired:
            good, log = False, "timeout"
        after = pivots(tid)
        ok += 1 if good else 0
        b = f"{before[0]} ({before[1]:.3f}%)" if before else "-"
        a = f"{after[0]} ({after[1]:.3f}%)" if after else "-"
        print(f"{tid:<26} {b:>12} {a:>11} {'OK' if good else 'FALLITO':>8}")
    print(f"\n{ok}/{len(plan)} rigenerati")
    return 0 if ok == len(plan) else 1


if __name__ == "__main__":
    sys.exit(main())
