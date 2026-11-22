#!/usr/bin/env bash
# PRIMO STEP — basi LSTM definitive per ORO e ARGENTO (01/09/2026).
#
# Porta entrambi gli asset da `1_raw` fino all'OUTPUT LSTM, da zero, col codice
# attuale: sweep label nativo -> label -> pre-sweep LSTM -> training. Nessun
# artefatto ereditato, DET_THREADS=1, label native (zero gold USD).
#
# PERCHE' DA ZERO: i modelli dell'incumbent sono del 12/08, prima del flip a 1
# thread (verbale 23/08) — non riproducibili. Rifarli e' l'unico modo per avere
# una base che due esecuzioni identiche riproducono.
#
# DUE CANCELLI DI DETERMINISMO, non uno (01/09, dopo il fix dello shuffle):
#   A. repro5 vs repro6  — SENZA pre-sweep, ~6 min: il fix funziona?
#   B. repro7 vs repro8  — CON pre-sweep, ~90 min: il percorso di PRODUZIONE
#                          e' deterministico? (e' quello che gira davvero)
# La fase DATI (sweep label + label) non allena nulla e parte dopo A; la fase
# MODELLO parte solo dopo B. Cosi' le due ore del cancello B non sono ore ferme.
#
# Non tocca produzione (`storage/runs_gold_mgc`, `storage/runs`) ne' il live.
# Al termine esegue `valida_base_lstm.py` su entrambi e scrive il rapporto.
set -uo pipefail
cd "$(dirname "$0")/.."   # public release: was the private repository root
STAMP=$(date +%Y%m%d_%H%M%S)
LOG=logs/basi_lstm_${STAMP}.log
RAPP=docs/RAPPORTO_BASI_LSTM_${STAMP}.md
mkdir -p logs
say() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }

# PARALLELISMO — la macchina ha 14 core e 30 GB. A 1 thread ogni training usa
# UN core, quindi il limite vero e' la RAM (~4,5 GB per training LSTM, ~1,2 GB
# per lo sweep label). Mentre girano repro7/8 due slot sono gia' occupati.
export REBUILD_PAR="${REBUILD_PAR:-14}"   # fase dati:  0,7 GB e UN core per mese (misurato) -> uno per core
export REBUILD_PAR2="${REBUILD_PAR2:-7}"  # fase modello: 4,0 GB per training -> il limite e la RAM, non i core
                                          # 5 e' il tetto storico e la corsa dura ore
                                          # senza sorveglianza: sopra 5 c'e' OOM, sotto si buttano ore.
                                          # Misurato: 4,0 GB per training, non 4,5.

say "=== PRIMO STEP: basi LSTM oro + argento ==="
say "parallelismo: dati=$REBUILD_PAR mesi · modello=$REBUILD_PAR2 mesi"

# ── cancello di determinismo generico ────────────────────────────────────────
# Attende i due run indicati e confronta l'hash del modello. Esce 2 se diversi:
# ricostruire su un training irripetibile produrrebbe una base irripetibile.
cancello_determinismo() {
  local ETICHETTA="$1"; shift
  local UNITA=("$@")
  say ""
  say "CANCELLO $ETICHETTA — attendo ${UNITA[*]}"
  local ancora=1
  while [[ $ancora -eq 1 ]]; do
    ancora=0
    for U in "${UNITA[@]}"; do systemctl --user is-active --quiet "$U" && ancora=1; done
    [[ $ancora -eq 1 ]] && sleep 60
  done
  local MODELLI=()
  for U in "${UNITA[@]}"; do
    MODELLI+=("storage/runs_gold_mgc_${U}/train_20260601_000000/model/lstm_model.keras")
  done
  # Confronto sui PESI: l'hash del file .keras include l'ora di salvataggio e
  # direbbe «diverso» anche per due modelli identici. E TRE esecuzioni, non due:
  # il difetto chiuso il 01/09 aveva due soli esiti alternati, quindi una coppia
  # sola aveva il 50% di assolvere un training rotto.
  if venv/bin/python scripts/confronta_modelli.py "${MODELLI[@]}" >> "$LOG" 2>&1; then
    say "   ✅ DETERMINISTICO — ${#UNITA[@]} esecuzioni, un solo modello"
    return 0
  fi
  say "   ❌ NON deterministico — vedere $LOG"
  say "      Ricostruire adesso produrrebbe una base irripetibile: MI FERMO."
  return 2
}

# ── SEMINA DELLE RUN-DIR ─────────────────────────────────────────────────────
# `rebuild_asset_from_scratch.sh` deriva i mesi dalle run-dir che hanno gia' il
# loro `1_raw.csv`: su un asset nuovo non ce n'e' nessuna e la fase 1 uscirebbe
# con «nulla da ricostruire». La semina estrae i grezzi dalla serie cucita
# rispettando i 120 giorni di storia che il training pretende.
semina() {
  local ASSET="$1" ETICHETTA="$2" ATTESI="$3"
  local RR; RR=$(radice_run "$ASSET") || return 1
  local FATTI; FATTI=$(ls "$RR"/train_*/1_raw.csv 2>/dev/null | wc -l)
  if [[ "$FATTI" -ge "$ATTESI" ]]; then
    say " [$ETICHETTA] grezzi gia' presenti: $FATTI mesi — semina saltata"
    return 0
  fi
  say " [$ETICHETTA] SEMINA: $FATTI/$ATTESI mesi, estraggo i mancanti"
  venv/bin/python scripts/build_gold_mgc_runs.py --asset "$ASSET" --solo-grezzi >> "$LOG" 2>&1
  FATTI=$(ls "$RR"/train_*/1_raw.csv 2>/dev/null | wc -l)
  [[ "$FATTI" -ge "$ATTESI" ]] && { say "   ✅ [$ETICHETTA] $FATTI mesi"; return 0; }
  say "   ❌ [$ETICHETTA] solo $FATTI mesi su $ATTESI — vedere $LOG"
  return 1
}

# Radice dei run dell'asset, letta dall'overlay (nessun percorso indovinato).
radice_run() {
  venv/bin/python -c "
import json, sys
p = 'config/assets/$1.json'
try:
    print((json.load(open(p)).get('paths') or {})['runs_root'])
except Exception as e:
    sys.exit(f'overlay {p}: {e}')
"
}

# ── FASE DATI (dopo il cancello A) ───────────────────────────────────────────
fase_dati() {
  local ASSET="$1" ETICHETTA="$2"
  say " [$ETICHETTA] FASE DATI: sweep label nativo -> label"
  if bash scripts/rebuild_asset_from_scratch.sh --asset "$ASSET" --phase 1 >> "$LOG" 2>&1; then
    say "   ✅ [$ETICHETTA] fase dati completata"; return 0
  fi
  say "   ❌ [$ETICHETTA] fase dati FALLITA — vedere $LOG"; return 1
}

# ── FASE MODELLO (dopo il cancello B) ────────────────────────────────────────
fase_modello() {
  local ASSET="$1" ETICHETTA="$2"
  say " [$ETICHETTA] FASE MODELLO: pre-sweep LSTM (full) -> training"
  if bash scripts/rebuild_asset_from_scratch.sh --asset "$ASSET" --phase 2 >> "$LOG" 2>&1; then
    say "   ✅ [$ETICHETTA] fase modello completata"; return 0
  fi
  say "   ❌ [$ETICHETTA] fase modello FALLITA — vedere $LOG"; return 1
}

# ── 1. cancello A: il fix dello shuffle funziona? ────────────────────────────
cancello_determinismo "A (senza pre-sweep)" repro21 repro22 repro23 || exit 2

# ── 2. fase dati per entrambi ────────────────────────────────────────────────
# Il trio del cancello B (repro24/25/26) e' gia' in corso: gira mentre si
# costruiscono i dati, cosi' le sue due ore non sono ore ferme.
ORO=1; ARG=1
DATI_ORO=1; DATI_ARG=1
# oro 14 mesi (come il sistema attuale), argento 12 (tutta la sua storia).
semina gold_def2 "ORO"     14 && fase_dati gold_def2 "ORO"     && DATI_ORO=0
# ARGENTO TOLTO DALLA PIPELINE (02/09/2026, decisione utente): la priorita' e'
# chiudere l'oro. I 17 mesi di grezzi restano in storage/runs_sil, pronti.
# DATI_ARG resta 1: la fase modello dell'argento non parte.

# ── 3. cancello B: il percorso di produzione e' deterministico? ──────────────
cancello_determinismo "B (con pre-sweep — percorso di produzione)" repro24 repro25 repro26 || exit 2

# ── 4. fase modello + validazione ────────────────────────────────────────────
if [[ $DATI_ORO -eq 0 ]] && fase_modello gold_def2 "ORO"; then
  venv/bin/python scripts/valida_base_lstm.py --asset gold_def2 >> "$LOG" 2>&1 \
    && { say "   ✅ BASE ORO VALIDATA"; ORO=0; } || say "   ❌ validazione ORO fallita"
fi
# (fase modello argento rimossa: vedi sopra)

# ── rapporto ─────────────────────────────────────────────────────────────────
{
  echo "# RAPPORTO — basi LSTM definitive ($(date '+%d/%m/%Y %H:%M'))"
  echo
  echo "Ricostruzione DA ZERO col codice attuale: sweep label nativo, label,"
  echo "pre-sweep LSTM full, training a 1 thread. Nessun artefatto ereditato."
  echo
  echo "| asset | esito |"
  echo "|---|---|"
  echo "| ORO (gold_def2) | $([ $ORO -eq 0 ] && echo '✅ validata' || echo '❌ fallita') |"
  echo "| ARGENTO (sil) | $([ $ARG -eq 0 ] && echo '✅ validata' || echo '❌ fallita') |"
  echo
  echo "## Determinismo — due cancelli, superati PRIMA di costruire"
  echo
  echo "Confronto sui PESI (l'hash del file .keras include l'ora di salvataggio)"
  echo "e su TRE esecuzioni, non due: il difetto chiuso il 01/09 aveva due soli"
  echo "esiti alternati, quindi una coppia sola aveva il 50% di assolvere un"
  echo "training rotto."
  echo
  echo "| cancello | percorso | prove |"
  echo "|---|---|---|"
  echo "| A | training senza pre-sweep | repro21 · repro22 · repro23 |"
  echo "| B | percorso di produzione, con pre-sweep | repro24 · repro25 · repro26 |"
  echo
  echo '```'
  venv/bin/python scripts/confronta_modelli.py \
    storage/runs_gold_mgc_repro2{1,2,3}/train_20260601_000000/model/lstm_model.keras 2>&1 | tail -5
  venv/bin/python scripts/confronta_modelli.py \
    storage/runs_gold_mgc_repro2{4,5,6}/train_20260601_000000/model/lstm_model.keras 2>&1 | tail -5
  echo '```'
  echo
  echo "Causa radice: \`keras.initializers.Orthogonal\`, il recurrent_initializer"
  echo "di default dell'LSTM, non e' deterministico nemmeno col seed (la QR e'"
  echo "definita a meno del segno delle colonne) — e si manifesta SOLO SOTTO"
  echo "CARICO. Chiuso in \`algorithm/lstm/inizializzatori.py\`."
  echo "Storia completa: \`docs/DIFETTO_DETERMINISMO_20260901.md\`."
  echo
  echo "## Validazione (per asset)"
  echo '```'
  for A in gold_def2 sil; do
    echo "--- $A ---"
    venv/bin/python scripts/valida_base_lstm.py --asset "$A" --salta-label 2>&1 | tail -22
  done
  echo '```'
  echo
  echo "Log completo: \`$LOG\`"
} > "$RAPP"

say ""
say "=== FINE — oro:$([ $ORO -eq 0 ] && echo OK || echo KO) argento:$([ $ARG -eq 0 ] && echo OK || echo KO) ==="
say "rapporto: $RAPP"
[ $ORO -eq 0 ] && [ $ARG -eq 0 ]
