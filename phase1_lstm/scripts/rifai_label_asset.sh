#!/usr/bin/env bash
# rifai_label_asset.sh — rifà sweep e label di TUTTI i mesi di un asset, senza
# cancellare nulla.
# =============================================================================
# PERCHE' ESISTE (2026-08-09). Per rifare le label c'era un solo strumento,
# `rebuild_asset_from_scratch.sh --phase 1`, che pretende run-dir contenenti il
# solo `1_raw.csv`: nato per ricostruire da zero, e giustamente severo (un backup
# ripristinato di nascosto aveva gia' inquinato una ricostruzione). Ma quando a
# cambiare e' il criterio del labelling, le feature non c'entrano nulla: buttarle
# significa ricalcolare ore di roba identica.
#
# Questo script fa il minimo indispensabile, per ogni mese:
#     config del mese  ->  gold_train (sweep label + generazione label)
# e riscrive SOLO:
#     <run>/label_sweep/result.json     il risultato dello sweep
#     <run>/3_labels.csv                le label
#     <run>/config/global_config.json   le 13 chiavi di labelling scelte
# `1_raw.csv` e `2_features.csv` non vengono toccati.
#
# CANCELLI ATTIVI durante il giro (2026-08-08/09, tutti fail-loud):
#   * lo sweep valuta col config DEL RUN, non con quello condiviso di gold spot;
#   * lo sweep misura sul MESE INTERO, non su una fetta;
#   * un solo selettore, con la banda della sentinella;
#   * coerenza sweep<->produzione: i pivot previsti devono essere ESATTAMENTE
#     quelli generati, altrimenti il mese si ferma.
#
# Uso:
#   bash scripts/rifai_label_asset.sh --asset gold_mgc [--par 12] [--solo TID]
# =============================================================================
set -uo pipefail

ASSET=""; PAR="${RIFAI_PAR:-12}"; SOLO=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --asset) ASSET="${2:?serve un asset}"; shift 2 ;;
    --par)   PAR="${2:?serve un numero}"; shift 2 ;;
    --solo)  SOLO="${2:?serve un train_id}"; shift 2 ;;
    *) echo "argomento sconosciuto: $1"; exit 2 ;;
  esac
done
[[ -n "$ASSET" ]] || { echo "❌ serve --asset"; exit 2; }

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="venv/bin/python"
[[ -x "$PY" ]] || { echo "❌ $PY assente"; exit 2; }

CFG_DATA="config/runs/research/${ASSET}_labels_only.json"
[[ -f "$CFG_DATA" ]] || { echo "❌ config assente: $CFG_DATA"; exit 2; }

RUNS_ROOT=$("$PY" -c "
import json,sys
c=json.load(open('config/assets/${ASSET}.json'))
r=(c.get('paths') or {}).get('runs_root')
sys.exit('runs_root assente') if not r else print(r)") || exit 2
[[ "$RUNS_ROOT" == "storage/runs" ]] && { echo "❌ runs_root=storage/runs: e' la SSOT di gold spot. Rifiuto."; exit 2; }

# Lo sweep DEVE essere acceso in modalita' full: e' lui a scegliere i parametri.
"$PY" -c "
import json,sys
p=json.load(open('$CFG_DATA'))['training']['pipeline']
sys.exit(0 if (p.get('sweep_labeling') and p.get('sweep_labeling_mode')=='full') else 1)
" || { echo "❌ $CFG_DATA non ha sweep_labeling=true + mode=full"; exit 2; }

LOG_DIR="logs/rifai_label_${ASSET}"; mkdir -p "$LOG_DIR"
GEN_DIR="config/runs/research/_generated"; mkdir -p "$GEN_DIR"
TS=$(date '+%Y%m%d_%H%M%S'); SUM="$LOG_DIR/summary_${TS}.log"
say() { echo "$*" | tee -a "$SUM"; }

mapfile -t MONTHS < <(
  for d in "$RUNS_ROOT"/train_*/; do
    [[ -f "$d/1_raw.csv" && -f "$d/2_features.csv" ]] || continue
    b=$(basename "$d"); b=${b#train_}; b=${b%%_*}
    echo "${b:0:4}-${b:4:2}-${b:6:2}"
  done | sort
)
[[ ${#MONTHS[@]} -gt 0 ]] || { echo "❌ nessun run con 1_raw + 2_features sotto $RUNS_ROOT"; exit 2; }

say "======================================================="
say "  RIFACIMENTO LABEL — $ASSET — $(date '+%Y-%m-%d %H:%M:%S')"
say "  mesi: ${#MONTHS[@]}   parallelismo: $PAR   runs_root: $RUNS_ROOT"
say "  NON tocca: 1_raw.csv, 2_features.csv"
say "======================================================="

for D in "${MONTHS[@]}"; do
  TID="train_${D//-/}_000000"
  [[ -n "$SOLO" && "$TID" != "$SOLO" ]] && continue
  while [[ $(jobs -rp | wc -l) -ge $PAR ]]; do wait -n; done
  LOG="$LOG_DIR/${TID}_${TS}.log"
  say "  ▶ $TID  $(date '+%H:%M:%S')"
  (
    CFG="$GEN_DIR/${ASSET}_data_${TID}.json"
    if ! "$PY" scripts/make_asset_run_config.py --asset "$ASSET" --train-id "$TID" \
         --base "$CFG_DATA" --out "$CFG" > "$LOG" 2>&1; then
      echo CONFIG_FAIL > "$LOG.rc"; exit 1
    fi
    if "$PY" -u legacy_lstm/gold_train.py --asset "$ASSET" --config "$CFG" --train-id "$TID" \
        --end-date "$D" --force-relabel --no-auto-disable --verbose >> "$LOG" 2>&1; then
      echo OK > "$LOG.rc"
    else
      echo FAIL > "$LOG.rc"
    fi
  ) &
done
wait

FALLITI=()
for D in "${MONTHS[@]}"; do
  TID="train_${D//-/}_000000"
  [[ -n "$SOLO" && "$TID" != "$SOLO" ]] && continue
  LOG="$LOG_DIR/${TID}_${TS}.log"
  [[ -f "$LOG.rc" ]] || continue
  if [[ "$(cat "$LOG.rc")" == "OK" ]]; then
    COER=$(grep -o "coerenza sweep↔produzione: [0-9]* pivot" "$LOG" | tail -1)
    say "     ✅ $TID  ${COER:-nessuna riga di coerenza nel log}"
  else
    FALLITI+=("$TID")
    say "     ❌ $TID  — $LOG"
    grep -E "COERENZA|RuntimeError|FileNotFoundError|NESSUNA delle" "$LOG" | tail -3 | sed 's/^/        /' | tee -a "$SUM"
  fi
done

say ""
if [[ ${#FALLITI[@]} -gt 0 ]]; then
  say "  ❌ mesi falliti: ${FALLITI[*]}"
  say "     Il giro NON e' valido finche' restano mesi rossi: un mese etichettato"
  say "     con un criterio diverso dagli altri e' il difetto che questo script evita."
  exit 1
fi

# ── CONGELAMENTO DEI PICK ───────────────────────────────────────────────────
# 2026-08-09 — mancava, e la mancanza si vede sul disco: su btc il config di
# `train_20260801` porta il pick scelto dallo sweep di oggi, mentre
# `config/assets/label_picks/btc.json` porta ancora quello del 6 agosto. Chi
# legge il file dei pick crede che il mese sia etichettato con parametri che non
# sono quelli usati. Il congelamento va fatto SEMPRE dopo un giro di sweep.
say ""
say "  Congelamento dei pick:"
if ! "$PY" scripts/freeze_label_picks.py --asset "$ASSET" 2>&1 | tee -a "$SUM"; then
  say "  ❌ congelamento dei pick fallito: il file resterebbe disallineato dai config."
  exit 1
fi

# ── COERENZA PICK CONGELATI ↔ CONFIG DEI RUN ────────────────────────────────
say ""
say "  Verifica che i pick congelati coincidano con i config dei run:"
"$PY" - "$ASSET" <<'EOF' 2>&1 | tee -a "$SUM"
import json, sys
from pathlib import Path
sys.path.insert(0, '.')
from algorithm.labelling.label_picks import PICK_MAP, WINDOW_KEYS
asset = sys.argv[1]
picks = json.loads(Path(f'config/assets/label_picks/{asset}.json').read_text())
bad = []
for tid, pk in picks.items():
    if not tid.startswith('train_'):
        continue
    cf = Path(f'storage/runs_{asset}/{tid}/config/global_config.json')
    if not cf.exists():
        continue
    cfg = json.loads(cf.read_text())
    for sk, flats in PICK_MAP.items():
        if sk not in pk:
            continue
        for fk in flats:
            cur = cfg
            for part in fk.split('.'):
                cur = (cur or {}).get(part) if isinstance(cur, dict) else None
            if cur != pk[sk]:
                bad.append(f"{tid}: {fk} config={cur} pick={pk[sk]}")
    if all(k in pk for k in WINDOW_KEYS):
        if (cfg.get('labelling') or {}).get('window_list') != [int(pk[k]) for k in WINDOW_KEYS]:
            bad.append(f"{tid}: window_list disallineata")
if bad:
    print("    ❌ pick congelati diversi dai config dei run:")
    for b in bad[:10]:
        print("      ", b)
    sys.exit(1)
print("    ✅ pick congelati == config dei run, per ogni mese")
EOF
[[ ${PIPESTATUS[0]} -eq 0 ]] || { say "  ❌ coerenza pick/config fallita"; exit 1; }

say ""
say "  ✅ tutti i mesi rifatti. Sentinella:"
"$PY" scripts/sentinella_label.py --asset "$ASSET" 2>&1 | tee -a "$SUM"
