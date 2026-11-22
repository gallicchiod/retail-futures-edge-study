#!/bin/bash
# SECONDO BRACCIO DEL CONFRONTO: stessa pipeline, scorer `pivot_prob`.
#
# Il primo braccio (`direction_first`) e' il giro in corso dal 2026-08-07.
# Qui si rifa' fase 2->3->4 cambiando SOLO lo scorer del pre-sweep, e si
# confronta il NET dei certificati. Vince chi rende.
#
# Le LABEL non si toccano mai: sono congelate e validate (sentinella PASS 14/14
# su entrambi gli asset). Si rifanno solo modelli, frame OOS e catena.
#
# PRIMA di lanciare: i certificati del primo braccio vanno messi al sicuro,
# altrimenti questo giro li sovrascrive e il confronto diventa impossibile.
#
# Uso:  bash scripts/confronto_scorer_completo.sh
set -uo pipefail
cd "$(dirname "$0")/.."
LOG="logs/confronto_scorer_$(date +%Y%m%d)"
mkdir -p "$LOG"
ARCHIVIO="storage/research/label_elite/braccio_direction_first"

echo "[$(date '+%T')] === 1. metto al sicuro il primo braccio ==="
mkdir -p "$ARCHIVIO"
for A in btc gold_mgc; do
  n=$(find "storage/runs_$A" -name trades.json -path '*oos*' 2>/dev/null | wc -l)
  echo "  $A: $n certificati da archiviare"
  if [ "$n" -eq 0 ]; then
    echo "  ATTENZIONE: nessun certificato per $A. Il primo braccio non e' completo."
    echo "  Non proseguo: senza il termine di paragone questo giro non serve a nulla."
    exit 1
  fi
  mkdir -p "$ARCHIVIO/$A"
  for f in storage/runs_$A/train_*/oos/trades.json; do
    m=$(echo "$f" | sed 's|.*/train_\([0-9]*\)_.*|\1|')
    cp -p "$f" "$ARCHIVIO/$A/${m}.json"
  done
  cp -p "storage/runs_$A/gbm_validation.json" "$ARCHIVIO/$A/" 2>/dev/null || true
  cp -p "storage/runs_$A/catastrophe_stop.json" "$ARCHIVIO/$A/" 2>/dev/null || true
done
echo "[$(date '+%T')] archiviato in $ARCHIVIO"

echo "[$(date '+%T')] === 2. scorer -> pivot_prob su tutti i config ==="
for f in config/runs/research/_generated/*_full_train_*.json; do
  venv/bin/python scripts/_set_scorer.py "$f" pivot_prob > /dev/null || exit 1
done
for f in config/runs/research/btc_prod_full.json config/runs/research/gold_mgc_prod_full.json; do
  venv/bin/python scripts/_set_scorer.py "$f" pivot_prob || exit 1
done
echo "[$(date '+%T')] scorer impostato su $(ls config/runs/research/_generated/*_full_train_*.json | wc -l) config di run"

echo "[$(date '+%T')] === 3. pulizia da 4_* in poi (label e feature restano) ==="
for A in btc gold_mgc; do
  for d in storage/runs_$A/train_*/; do
    [ -d "$d" ] || continue
    find "$d" -mindepth 1 -maxdepth 1 \
      ! -name '1_raw.csv' ! -name '2_features.csv' ! -name '3_labels.csv' \
      ! -name 'config' ! -name 'label_sweep' ! -name 'logs' ! -name 'manifest.json' \
      ! -name 'sweep' ! -name '.labels_config_fingerprint' ! -name 'config_snapshot.json' \
      -exec rm -rf {} + 2>/dev/null
  done
  echo "  $A ripulito: $(du -sh storage/runs_$A | cut -f1)"
done

for FASE in 2 3 4; do
  for A in btc gold_mgc; do
    echo "[$(date '+%T')] === FASE $FASE $A (pivot_prob) ==="
    bash scripts/rebuild_asset_from_scratch.sh --asset "$A" --phase "$FASE" --resume \
      2>&1 | tee -a "$LOG/f${FASE}_${A}.log" | tail -2
    rc=${PIPESTATUS[0]}
    echo "[$(date '+%T')] fase$FASE $A uscita=$rc"
    if [ "$rc" -ne 0 ]; then
      echo "[$(date '+%T')] STOP: fase $FASE di $A fallita"
      exit "$rc"
    fi
  done
done

echo "[$(date '+%T')] === CONFRONTO PRONTO ==="
echo "  braccio direction_first: $ARCHIVIO"
echo "  braccio pivot_prob     : storage/runs_<asset>/train_*/oos/trades.json"
echo "  confronta con: venv/bin/python scripts/confronta_bracci.py"
