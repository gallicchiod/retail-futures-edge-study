#!/bin/bash
# QUALE SCORER PER IL PRE-SWEEP LSTM: deciso sul NET, non per plausibilita.
#
# Con la head pivot_within_N attiva (2026-08-07) ci sono TRE scorer operativi,
# e scelgono trial diversi:
#     direction_first vs pivot_time  -> diverso in 7 mesi su 9
#     direction_first vs pivot_prob  -> diverso in 9 mesi su 9  (SEMPRE)
# pivot_prob e lunico allineato alla testa che la policy consuma davvero, ma
# "allineato" e un argomento, non una misura: su questo progetto quel tipo di
# ragionamento ha gia prodotto numeri ritirati.
#
# Metodo: stessi mesi, stesse label, stesso tutto. Cambia SOLO lo scorer.
# Vince chi rende sul net dei certificati, non chi convince.
#
# Uso:  bash scripts/decidi_scorer_lstm.sh <asset> <mese1> [mese2 ...]
set -uo pipefail
cd "$(dirname "$0")/.."

ASSET="${1:?serve lasset}"
shift
MESI=("$@")
if [ ${#MESI[@]} -eq 0 ]; then
  echo "servono i mesi, es: 20250701 20250801"
  exit 2
fi

LOG="logs/scorer_$(date +%Y%m%d)"
mkdir -p "$LOG"
BANCO="storage/research/label_elite/scorer_${ASSET}"
mkdir -p "$BANCO"

for SC in direction_first pivot_prob; do
  echo "=============================================================="
  echo "  SCORER = $SC   asset=$ASSET   mesi=${MESI[*]}"
  echo "=============================================================="
  for M in "${MESI[@]}"; do
    CFG="config/runs/research/_generated/${ASSET}_full_train_${M}_000000.json"
    if [ ! -f "$CFG" ]; then
      echo "  config assente: $CFG - salto $M"
      continue
    fi
    venv/bin/python scripts/_set_scorer.py "$CFG" "$SC" || exit 1

    D="storage/runs_${ASSET}/train_${M}_000000"
    find "$D" -mindepth 1 -maxdepth 1 \
      ! -name '1_raw.csv' ! -name '2_features.csv' ! -name '3_labels.csv' \
      ! -name 'config' ! -name 'label_sweep' ! -name 'logs' ! -name 'manifest.json' \
      ! -name '.labels_config_fingerprint' ! -name 'config_snapshot.json' \
      -exec rm -rf {} + 2>/dev/null

    echo "  -> $M con $SC  $(date '+%T')"
    nice -n 19 venv/bin/python -u legacy_lstm/gold_train.py --asset "$ASSET" --config "$CFG" \
      --train-id "train_${M}_000000" --no-auto-disable --verbose \
      >> "$LOG/${ASSET}_${SC}_${M}.log" 2>&1
    rc=$?
    echo "     uscita=$rc $(date '+%T')"

    mkdir -p "$BANCO/$SC"
    cp -p "$D/pre_sweep_lstm_v3/results.json" "$BANCO/$SC/${M}.json" 2>/dev/null
  done
done

echo "=== fatto: ora servono i certificati per confrontare il net ==="
