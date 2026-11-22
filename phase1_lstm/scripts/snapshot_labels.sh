#!/usr/bin/env bash
# snapshot_labels.sh — congela su disco lo stadio LABEL di un asset, VALIDATO.
# =============================================================================
# PERCHE' (2026-08-10, richiesta del committente): ogni stadio chiuso va
# validato e copiato, cosi' un difetto a valle non costa mai piu' il rifacimento
# di uno stadio gia' buono (~10 ore di sweep label per asset).
#
# Ordine NON negoziabile: prima la VALIDAZIONE, poi la copia. Uno snapshot di
# dati non validati sarebbe il "backup ripristinato di nascosto" che ha gia'
# inquinato una ricostruzione. Quindi:
#   1. sentinella_label DEVE dare "LABEL CONGELABILI" ADESSO (un verdetto
#      vecchio scade appena qualcosa riscrive i file);
#   2. copia per run: 3_labels.csv (zstd), label_sweep/result.json,
#      config/global_config.json + label_picks dell'asset;
#   3. MANIFEST.sha256 calcolato sugli ORIGINALI: al go/no-go dello step
#      successivo si puo' provare che nessuno li ha riscritti nel frattempo:
#        sha256sum -c storage/backup_labels_<asset>_<ts>/MANIFEST.sha256
#
# Uso:  bash scripts/snapshot_labels.sh --asset gold_mgc
# =============================================================================
set -euo pipefail

ASSET=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --asset) ASSET="${2:?serve un asset}"; shift 2 ;;
    *) echo "argomento sconosciuto: $1"; exit 2 ;;
  esac
done
[[ -n "$ASSET" ]] || { echo "❌ serve --asset"; exit 2; }

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$ROOT"
PY="venv/bin/python"

RUNS_ROOT=$("$PY" -c "
import json,sys
c=json.load(open('config/assets/${ASSET}.json'))
r=(c.get('paths') or {}).get('runs_root')
sys.exit('runs_root assente') if not r else print(r)")

# ── 1. VALIDAZIONE ──────────────────────────────────────────────────────────
echo "Sentinella su ${ASSET} (il verdetto deve essere di ADESSO):"
SENT=$("$PY" scripts/sentinella_label.py --asset "$ASSET" 2>&1) || {
  echo "$SENT" | tail -8
  echo "❌ sentinella NON passa: NIENTE snapshot di dati non validati."
  exit 1
}
echo "$SENT" | grep -q "LABEL CONGELABILI" || {
  echo "$SENT" | tail -8
  echo "❌ verdetto senza 'LABEL CONGELABILI': niente snapshot."
  exit 1
}
echo "  ✅ sentinella PASS"

# ── 2. COPIA (in .tmp, poi rename: mai uno snapshot parziale visibile) ─────
TS=$(date '+%Y%m%d_%H%M%S')
DEST="storage/backup_labels_${ASSET}_${TS}"
TMP="${DEST}.tmp"
rm -rf "$TMP"; mkdir -p "$TMP"

N=0
for run in "$RUNS_ROOT"/train_*/; do
  tid=$(basename "$run")
  [[ -f "$run/3_labels.csv" ]] || { echo "❌ $tid senza 3_labels.csv"; exit 1; }
  [[ -f "$run/label_sweep/result.json" ]] || { echo "❌ $tid senza label_sweep/result.json"; exit 1; }
  [[ -f "$run/config/global_config.json" ]] || { echo "❌ $tid senza config del run"; exit 1; }
  mkdir -p "$TMP/$tid"
  sha256sum "$run/3_labels.csv" "$run/label_sweep/result.json" \
            "$run/config/global_config.json" >> "$TMP/MANIFEST.sha256"
  zstd -q -T4 "$run/3_labels.csv" -o "$TMP/$tid/3_labels.csv.zst"
  cp "$run/label_sweep/result.json" "$TMP/$tid/label_sweep_result.json"
  cp "$run/config/global_config.json" "$TMP/$tid/global_config.json"
  N=$((N+1))
done

PICKS="config/assets/label_picks/${ASSET}.json"
[[ -f "$PICKS" ]] || { echo "❌ pick congelati assenti: $PICKS"; exit 1; }
sha256sum "$PICKS" >> "$TMP/MANIFEST.sha256"
cp "$PICKS" "$TMP/label_picks_${ASSET}.json"
printf '%s\n' "$SENT" > "$TMP/SENTINELLA.txt"

mv "$TMP" "$DEST"
echo "  ✅ snapshot di $N run in $DEST  ($(du -sh "$DEST" | cut -f1))"
echo "     verifica futura: sha256sum -c $DEST/MANIFEST.sha256"
