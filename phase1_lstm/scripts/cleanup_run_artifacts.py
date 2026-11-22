#!/usr/bin/env python3
"""
cleanup_run_artifacts.py
------------------------
Rimuove dalle cartelle storage/runs/<train_id>/ tutti gli artifact inutili:
  - backup/          (CSV backups)
  - models/          (dir legacy vuota — SSOT è model/)
  - data/            (dir legacy vuota)
  - model_seed42_bak/
  - oos_seed42_bak/

Uso:
    python3 scripts/cleanup_run_artifacts.py [--dry-run] [--train-id TRAIN_ID]

Flags:
    --dry-run     Mostra cosa verrebbe rimosso senza toccare niente
    --train-id    Limita la pulizia a un singolo train_id
"""

import argparse
import shutil
import sys
from pathlib import Path

RUNS_DIR = Path("storage/runs")

# Directory da rimuovere completamente se presenti
DIRS_TO_REMOVE = [
    "backup",
    "models",       # dir legacy vuota (SSOT è model/)
    "data",         # dir legacy vuota
    "model_seed42_bak",
    "oos_seed42_bak",
]


def cleanup_run(run_dir: Path, dry_run: bool) -> dict:
    removed = []
    freed_bytes = 0

    for name in DIRS_TO_REMOVE:
        target = run_dir / name
        if not target.exists():
            continue

        # Calcola dimensione prima di rimuovere
        size = sum(f.stat().st_size for f in target.rglob("*") if f.is_file())

        if dry_run:
            print(f"  [DRY] rimuoverei: {target.relative_to(RUNS_DIR.parent)}  ({_fmt(size)})")
            freed_bytes += size  # conta anche in dry-run per mostrare totale
        else:
            try:
                shutil.rmtree(target)
                print(f"  ✅ rimosso: {target.relative_to(RUNS_DIR.parent)}  ({_fmt(size)})")
                removed.append(str(target))
                freed_bytes += size
            except Exception as e:
                print(f"  ⚠️  errore rimuovendo {target}: {e}", file=sys.stderr)

    return {"removed": removed, "freed_bytes": freed_bytes}


def _fmt(b: int) -> str:
    if b >= 1_000_000_000:
        return f"{b/1_000_000_000:.1f} GB"
    if b >= 1_000_000:
        return f"{b/1_000_000:.1f} MB"
    if b >= 1_000:
        return f"{b/1_000:.0f} KB"
    return f"{b} B"


def main():
    parser = argparse.ArgumentParser(description="Cleanup run artifact directories")
    parser.add_argument("--dry-run", action="store_true", help="Mostra cosa verrebbe rimosso senza agire")
    parser.add_argument("--train-id", default=None, help="Limita a un train_id specifico")
    # Obbligatoria dal 2026-08-13: questo script fa rmtree ricorsivi e la radice
    # era cablata su storage/runs (gold spot). Lanciato durante una campagna su
    # un altro asset cancellava nel namespace sbagliato, senza che nulla lo
    # dicesse — e senza --train-id itera TUTTE le run-dir.
    parser.add_argument("--runs-root", required=True,
                        help="radice dei run, esplicita (storage/runs per gold spot, "
                             "storage/runs_btc, storage/runs_gold_mgc, …)")
    args = parser.parse_args()
    global RUNS_DIR
    RUNS_DIR = Path(args.runs_root)

    if not RUNS_DIR.exists():
        print(f"❌ {RUNS_DIR} non trovata. Lanciare dalla root del progetto.")
        sys.exit(1)

    if args.train_id:
        run_dirs = [RUNS_DIR / args.train_id]
        if not run_dirs[0].exists():
            print(f"❌ Run dir non trovata: {run_dirs[0]}")
            sys.exit(1)
    else:
        run_dirs = sorted([d for d in RUNS_DIR.iterdir() if d.is_dir()])

    print(f"{'[DRY RUN] ' if args.dry_run else ''}Pulizia di {len(run_dirs)} run dir(s)\n")

    total_freed = 0
    for run_dir in run_dirs:
        print(f"📂 {run_dir.name}")
        result = cleanup_run(run_dir, dry_run=args.dry_run)
        total_freed += result["freed_bytes"]
        if not result["removed"] and not args.dry_run:
            print("   (nulla da rimuovere)")

    print(f"\n{'[DRY RUN] ' if args.dry_run else ''}Spazio liberato: {_fmt(total_freed)}")


if __name__ == "__main__":
    main()
