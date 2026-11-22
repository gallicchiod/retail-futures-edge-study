#!/usr/bin/env bash
# Porta UN asset dai grezzi all'output LSTM, tutto intero, prima di passare oltre.
#
#   bash scripts/chiudi_asset.sh <asset>
#
# Perche' esiste: l'orchestratore a due asset faceva i DATI di entrambi e poi i
# MODELLI di entrambi. Cosi' l'oro, finiti i suoi dati, restava fermo per tutta
# la fase dati dell'argento: cinque ore di attesa per niente. Un asset alla
# volta, chiuso fino in fondo, e' l'ordine giusto quando la priorita' e' avere
# UNA base pronta invece di due a meta'.
set -uo pipefail
cd "$(dirname "$0")/.."   # public release: was the private repository root
ASSET="${1:?serve l asset}"
STAMP=$(date +%Y%m%d_%H%M%S)
LOG="logs/chiudi_${ASSET}_${STAMP}.log"
mkdir -p logs
say() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }

export REBUILD_PAR="${REBUILD_PAR:-14}"
export REBUILD_PAR2="${REBUILD_PAR2:-7}"

say "=== CHIUSURA $ASSET: dati poi modelli, senza attese incrociate ==="

say "FASE DATI (sweep label full, poi label)"
if bash scripts/rebuild_asset_from_scratch.sh --asset "$ASSET" --phase 1 --resume >> "$LOG" 2>&1; then
  say "  OK dati completati"
else
  say "  FALLITA la fase dati; vedere $LOG"; exit 1
fi

say "FASE MODELLO (pre-sweep LSTM full, poi training)"
if bash scripts/rebuild_asset_from_scratch.sh --asset "$ASSET" --phase 2 --resume >> "$LOG" 2>&1; then
  say "  OK modelli completati"
else
  say "  FALLITA la fase modello; vedere $LOG"; exit 1
fi

say "VALIDAZIONE (5 cancelli)"
if venv/bin/python scripts/valida_base_lstm.py --asset "$ASSET" >> "$LOG" 2>&1; then
  say "  BASE $ASSET VALIDATA"
else
  say "  validazione fallita; vedere $LOG"; exit 1
fi
say "=== $ASSET CHIUSO ==="
