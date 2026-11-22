#!/usr/bin/env bash
# rebuild_asset_from_scratch.sh — ricostruzione COMPLETA di un asset portato, da zero.
# =============================================================================
# Sostituisce rebuild_mgc_from_scratch.sh (2026-07-28). Generico: --asset gold_mgc,
# sp500, btc. Il riferimento resta sempre gold in storage/runs/, che non si tocca.
#
# QUATTRO FASI, con un cancello dopo ognuna. Un cancello che fallisce ferma tutto:
# allenare o misurare sopra uno stadio divergente produce numeri che non valgono.
#
#   FASE 0  preflight   run-dir pulite (solo 1_raw), full label sweep acceso,
#                       config presenti, radice run != quella di gold
#   FASE 1  dati        per ogni mese: 2_features -> FULL LABEL SWEEP -> 3_labels
#           CANCELLO A  i pick dello sweep sono atterrati sulle chiavi che il
#                       labeller legge davvero, poi si congelano in label_picks
#   FASE 2  modello     per ogni mese: policy -> sweep LSTM full -> training ->
#                       predizioni -> segnali -> backtest (config completo)
#           CANCELLO B  i pick reggono dopo la rigenerazione della fase 2
#   FASE 3  OOS         per ogni mese confrontabile: il doppio passaggio (sotto)
#   FASE 4  catena      run_full_pipeline: costi, P-ROLL, VERDETTO GBM, stop
#                       catastrofico, punto fisso, preflight, tabella finale
#
# 2026-08-03 — gold spot e' DEPRECATO: non e' piu' il riferimento. I cancelli di
# parita' con gold sono stati rimossi (una divergenza dalle sue label ora e' lo
# scopo, non un difetto) e la fase 4 non confronta piu' col suo certificato: fa
# girare la catena vera. Il fetch NON si rifa': i 1_raw sono gia' sul disco.
#
# PERCHE' LE FASI SONO SEPARATE, non un ciclo unico per mese:
# il frame OOS del mese N si costruisce dalle feature del mese N+1. In un ciclo
# unico, al mese N le feature di N+1 sono ancora quelle della fase dati, mentre
# alla riesecuzione sarebbero quelle della fase modello: il frame dipenderebbe
# dall'ordine di esecuzione. Con le fasi separate ogni frame nasce sempre dallo
# stesso stadio, e la ricostruzione e' riproducibile.
#
# IL DOPPIO PASSAGGIO DELLA FASE 3 (2026-07-28, difetto bloccante corretto):
# le soglie orchestrator del certificato gold sono calibrate sulla popolazione di
# probabilita' del frame OOS del mese ("full-month OOS-self": verificato su tutti
# e 13 i run in storage/runs/). Ma il frame appena ricostruito NON ha le
# probabilita' — le acquisisce solo dopo un passaggio del simulatore — quindi il
# primo congelamento cade per forza sul ramo di bootstrap dagli eventi IS, che e'
# una popolazione diversa. Misurare li' significa confrontare col certificato un
# mese calibrato in un altro modo. Quindi: si congela, si simula, si RIcongela sul
# frame ormai popolato (ora la provenienza e' quella certificata), si ricostruisce
# il frame pulito e si simula di nuovo. Il secondo passaggio e' il risultato.
# Le probabilita' dipendono solo da modello e frame, non dalle soglie: un terzo
# congelamento deve quindi dare soglie bit-identiche al secondo. Il driver lo
# verifica — se non convergono, il mese non e' riproducibile e ci si ferma.
#
# Uso:
#   bash scripts/rebuild_asset_from_scratch.sh --asset gold_mgc
#   bash scripts/rebuild_asset_from_scratch.sh --asset gold_mgc --phase 3
# =============================================================================
set -uo pipefail

PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ_DIR"

# Nessun default (2026-08-13): con ASSET="gold_mgc" un'invocazione senza --asset
# ricostruiva gold_mgc credendo di lavorare su un altro asset — e la sequenza
# ufficiale della delega documentava proprio `--phase 2` senza --asset. Su fase 2
# sono 13 training LSTM che sovrascrivono storage/runs_gold_mgc/train_*/model/.
# Stessa famiglia del default --asset in build_mgc_oos_frames.py.
ASSET=""
PHASE="all"
RESUME=0
TEACHER=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --asset) ASSET="${2:?serve un nome asset}"; shift 2 ;;
    --phase) PHASE="${2:?serve un numero di fase}"; shift 2 ;;
    --resume) RESUME=1; shift ;;
    # Modalita' MAESTRO (braccio A, prereg label-teacher 13/08): le label
    # vengono dal maestro esterno (overlay `labelling_teacher`), lo sweep
    # label NON gira e i cancelli A/B verificano l'origine teacher invece
    # dei pick. Tutto il resto della catena e' identico.
    --teacher) TEACHER=1; shift ;;
    *) echo "argomento sconosciuto: $1"; exit 2 ;;
  esac
done
if [[ -z "$ASSET" ]]; then
  echo "❌ serve --asset <nome> — nessun default: questo driver RICOSTRUISCE"
  echo "   (fase 1 riscrive le label, fase 2 riallena, fase 3-4 rifanno i certificati)."
  echo "   Esempio: bash scripts/rebuild_asset_from_scratch.sh --asset btc --phase 3"
  exit 2
fi

PY="venv/bin/python"
PAR="${REBUILD_PAR:-4}"     # mesi in parallelo, FASE 1 (~1,2 GB a mese)
PAR2="${REBUILD_PAR2:-3}"   # mesi in parallelo, FASE 2: il training LSTM
                            # pesa di piu', e la RAM e' il limite, non i core
RUN=(nice -n 10 "$PY")
CFG_DATA="config/runs/research/${ASSET}_labels_only.json"
CFG_FULL="config/runs/research/${ASSET}_prod_full.json"
LOG_DIR="logs/rebuild_${ASSET}"
mkdir -p "$LOG_DIR"
TS=$(date '+%Y%m%d_%H%M%S')
SUM="$LOG_DIR/summary_${TS}.log"

# Mesi della ricostruzione. L'ULTIMO non ha un run successivo da cui costruire il
# frame OOS, quindi entra nelle fasi 1-2 (serve come sorgente per il mese prima)
# ma non nella fase 3.

GEN_DIR="config/runs/research/_generated"
mkdir -p "$GEN_DIR"

FAILED=()
say()    { echo "$*" | tee -a "$SUM"; }
tid_of() { echo "train_${1//-/}_000000"; }

# Config del mese: la base piu' il blocco `labelling` del run gold dello STESSO
# mese. I parametri di labeling del certificato sono per-mese (atr_period 5-14,
# min_bars 18-32, ampiezza 0,5-1,5) mentre i config di ricerca ne portano uno solo:
# senza questa derivazione 12 mesi su 13 verrebbero etichettati con i parametri di
# ottobre 2025, cioe' su un problema di apprendimento diverso da quello di gold.
gen_config() {  # gen_config <base> <tid> <etichetta> -> stampa il path generato
  local base="$1" tid="$2" tag="$3"
  local out="$GEN_DIR/${ASSET}_${tag}_${tid}.json"
  if "${RUN[@]}" scripts/make_asset_run_config.py --asset "$ASSET" --train-id "$tid" \
     --base "$base" --out "$out" >> "$SUM" 2>&1; then
    echo "$out"
  else
    return 1
  fi
}

# ── esecuzione di uno stadio, con log e attribuzione del fallimento ──────────
STEP_FAILED=""
run_step() {  # run_step <etichetta> <file log> <comando...>
  local label="$1" log="$2"; shift 2
  if "$@" >> "$log" 2>&1; then return 0; fi
  say "     ❌ $label FALLITO — $log"
  tail -4 "$log" | sed 's/^/        /' | tee -a "$SUM"
  STEP_FAILED="$label"
  return 1
}

# ── stadi della fase 3, sul run corrente (TID_CUR / LOG_CUR) ────────────────
frame()  { run_step "frame OOS" "$LOG_CUR" "${RUN[@]}" scripts/build_mgc_oos_frames.py \
                    --asset "$ASSET" --force --train-id "$TID_CUR"; }
freeze() { run_step "freeze soglie" "$LOG_CUR" "${RUN[@]}" scripts/freeze_orchestrator_thresholds.py \
                    --runs-root "$RUNS_ROOT" --train-id "$TID_CUR" --force; }
sim()    { run_step "simulatore ($1)" "$LOG_CUR" "${RUN[@]}" -u legacy_lstm/gold_live.py \
                    --asset "$ASSET" --train-id "$TID_CUR" --simulator; }
oos_result() {
  "$PY" - "$RUNS_ROOT/$TID_CUR/oos/trades.json" <<'EOF' 2>/dev/null || echo "n/d"
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    t = d if isinstance(d, list) else d.get("trades", [])
    print(f"{len(t)} trade, {sum(float(x.get('pnl_pct', 0) or 0) for x in t):+.3f}%")
except Exception as e:
    print(f"n/d ({e})")
EOF
}

# ── i pick dello sweep sono ATTERRATI nel config del run? ───────────────────
# Sostituisce il vecchio cancello di parita' con gold spot (2026-08-03): gold e'
# deprecato, e da quando le label sono tarate sull'asset una divergenza da gold
# non e' piu' un difetto — e' lo scopo. Il difetto da intercettare oggi e' un
# altro: che lo sweep giri e i suoi parametri non arrivino al labeller, che e'
# esattamente quel che e' successo per 13 mesi su gold_mgc.
gate_picks() {  # gate_picks <etichetta>
  local vfail=0 tid
  say ""
  say "### $1"
  for D in "${MONTHS_LAVORO[@]}"; do
    tid=$(tid_of "$D")
    if "$PY" - "$RUNS_ROOT" "$tid" "$ASSET" <<'EOF' >> "$SUM" 2>&1
import json, sys
from pathlib import Path
runs_root, tid, asset = sys.argv[1], sys.argv[2], sys.argv[3]
res = Path(runs_root)/tid/"label_sweep"/"result.json"
cfg = Path(runs_root)/tid/"config"/"global_config.json"
if not res.exists():
    sys.exit(f"{tid}: label_sweep/result.json assente — lo sweep non ha girato")
if not cfg.exists():
    sys.exit(f"{tid}: config del run assente")
best = (json.loads(res.read_text()).get("result") or {}).get("best_config") or {}
lab = json.loads(cfg.read_text()).get("labelling") or {}
want = {
    "labelling.window_list": [int(best[k]) for k in
        ("sg_window_small", "sg_window_medium", "sg_window_large")],
    "labelling.atr_period": best["atr_period"],
    "labelling.min_swing_amplitude_atr": best["sensitivity"],
    "labelling.min_bars_between_pivots": best["min_bars_between"],
    "labelling.min_diff_ratio": best["min_diff_ratio"],
}
bad = [f"{k}: config={lab.get(k.split('.')[-1])!r} ≠ sweep={v!r}"
       for k, v in want.items() if lab.get(k.split('.')[-1]) != v]
if bad:
    sys.exit(f"{tid}: pick NON applicati -> " + " | ".join(bad))
EOF
    then
      say "  ✅ $tid  pick dello sweep applicati alle chiavi lette dal labeller"
    else
      say "  ❌ $tid  — dettaglio in $SUM"
      vfail=$((vfail+1))
    fi
  done
  return $vfail
}

# Cancello equivalente per la modalita' maestro: ogni run deve dichiarare
# l'origine teacher nel config e avere il maestro nel blocco labelling.
gate_teacher() {  # gate_teacher <etichetta>
  local vfail=0 tid
  say ""
  say "### $1"
  for D in "${MONTHS_LAVORO[@]}"; do
    tid=$(tid_of "$D")
    if "$PY" - "$RUNS_ROOT" "$tid" <<'EOF' >> "$SUM" 2>&1
import json, sys
from pathlib import Path
runs_root, tid = sys.argv[1], sys.argv[2]
cfg_p = Path(runs_root)/tid/"config"/"global_config.json"
if not cfg_p.exists():
    sys.exit(f"{tid}: config del run assente")
cfg = json.loads(cfg_p.read_text())
orig = cfg.get("_labeling_origin") or {}
lab = cfg.get("labelling") or {}
kind = str(orig.get("kind", ""))
if not kind.startswith("teacher:"):
    sys.exit(f"{tid}: _labeling_origin.kind={kind!r} non e' teacher:*")
# versione FORTE: serve la serie maestro; params_only (DEBOLE): non deve esserci
if ":params_only" in kind:
    if lab.get("teacher_ohlc_csv"):
        sys.exit(f"{tid}: params_only ma teacher_ohlc_csv presente — incoerente")
elif not lab.get("teacher_ohlc_csv"):
    sys.exit(f"{tid}: labelling.teacher_ohlc_csv assente dal config del run")
if not (Path(runs_root)/tid/"3_labels.csv").exists():
    sys.exit(f"{tid}: 3_labels.csv assente")
EOF
    then
      say "  ✅ $tid  origine teacher dichiarata e label presenti"
    else
      say "  ❌ $tid  — dettaglio in $SUM"
      vfail=$((vfail+1))
    fi
  done
  return $vfail
}

RUNS_ROOT=$("$PY" -c "
import json, sys
p = 'config/assets/${ASSET}.json'
try:
    print((json.load(open(p)).get('paths') or {})['runs_root'])
except Exception as e:
    sys.exit(f'overlay {p}: {e}')
") || { echo "❌ impossibile risolvere runs_root per '$ASSET'"; exit 2; }

# I mesi NON sono piu' una lista fissa: si derivano dai run che esistono sul
# disco col loro 1_raw.csv (2026-08-03). La lista hardcoded si fermava a luglio
# e andava modificata a mano ogni mese; peggio, su un asset con meno storia
# avrebbe chiesto mesi inesistenti. Il fetch NON viene rifatto: i dati grezzi
# sono gia' li', ed e' il presupposto di "ricostruire tutto tranne il fetch".
mapfile -t MONTHS < <(
  for d in "$RUNS_ROOT"/train_*/; do
    [[ -f "$d/1_raw.csv" ]] || continue
    b=$(basename "$d"); b=${b#train_}; b=${b%%_*}
    echo "${b:0:4}-${b:4:2}-${b:6:2}"
  done | sort
)
if [[ ${#MONTHS[@]} -eq 0 ]]; then
  echo "❌ nessun run con 1_raw.csv sotto $RUNS_ROOT: non c'e' nulla da ricostruire"
  exit 2
fi
OOS_MONTHS=("${MONTHS[@]:0:$((${#MONTHS[@]}-1))}")

# ORDINE DI LAVORAZIONE (01/09/2026) — le fasi 1 e 2 trattano i mesi come
# indipendenti, quindi l'ordine e' libero. Si parte dai PIU' RECENTI: sono
# quelli che la catena usa davvero, e su una corsa di ore significa avere una
# base utilizzabile molto prima di averla completa. I mesi vecchi arrivano
# dopo, e se la corsa si interrompe si e' perso il pezzo meno importante.
# Le fasi 3-4 restano in ordine cronologico: li' i mesi si concatenano.
MONTHS_LAVORO=()
for ((_i=${#MONTHS[@]}-1; _i>=0; _i--)); do MONTHS_LAVORO+=("${MONTHS[$_i]}"); done

say "======================================================="
say "  RICOSTRUZIONE $ASSET DA ZERO — $(date '+%Y-%m-%d %H:%M:%S')"
say "  fase=$PHASE   runs_root=$RUNS_ROOT"
say "  dati=$CFG_DATA"
say "  completo=$CFG_FULL"
say "======================================================="

# ── FASE 0 — preflight, sempre ──────────────────────────────────────────────
say ""
say "### FASE 0 — preflight"
if [[ "$RUNS_ROOT" == "storage/runs" ]]; then
  say "  ❌ runs_root='$RUNS_ROOT': e' la SSOT del certificato gold. Rifiuto."
  exit 2
fi
for f in "$CFG_DATA" "$CFG_FULL"; do
  [[ -f "$f" ]] || { say "  ❌ config assente: $f"; exit 2; }
done
# Il full sweep delle label DEVE essere acceso nella fase dati: e' lui a
# decidere i parametri di produzione. Spento, la ricostruzione userebbe la base
# del template e lo sweep non servirebbe a niente — e' lo stato in cui il
# sistema e' rimasto per 13 mesi senza che nessuno se ne accorgesse.
# ECCEZIONE dichiarata (--teacher): i parametri vengono dal maestro esterno,
# per-mese e gia' sweppati SUL maestro dal suo sistema: lo sweep DEVE essere
# spento, e l'overlay DEVE dichiarare `labelling_teacher`.
if [[ "$TEACHER" == "1" ]]; then
  if ! "$PY" -c "
import json, sys
p = json.load(open('$CFG_DATA'))['training']['pipeline']
o = json.load(open('config/assets/${ASSET}.json'))
sys.exit(0 if (not p.get('sweep_labeling') and o.get('labelling_teacher')) else 1)
" 2>/dev/null; then
    say "  ❌ --teacher richiede sweep_labeling=false in $CFG_DATA e"
    say "     `labelling_teacher` nell'overlay config/assets/${ASSET}.json."
    exit 2
  fi
  say "  ✅ modalita' MAESTRO: sweep spento, overlay labelling_teacher presente"
  # Trappola dei template ereditati (2026-08-17): l'accensione della catena
  # di un braccio scrive keep/X3/sizing NEL TEMPLATE dell'asset; una replica
  # scaffoldata copiandolo parte coi flag gia' accesi e la fase 3 muore
  # sull'uovo-e-gallina del proll. Da zero i flag DEVONO essere spenti.
  if ! "$PY" -c "
import json, sys
ok = True
for p in ('$CFG_DATA', '$CFG_FULL'):
    c = json.load(open(p))
    if (c.get('edge_filters') or {}).get('score_roll_keep_frac'):
        ok = False
    if (c.get('exit_rules') or {}).get('x3_enabled'):
        ok = False
    if (c.get('sizing') or {}).get('enabled'):
        ok = False
sys.exit(0 if ok else 1)
" 2>/dev/null; then
    say "  ❌ template con flag di catena ACCESI (keep>0, x3 o sizing on):"
    say "     una ricostruzione da zero li pretende spenti — li decide la"
    say "     catena di QUESTA estrazione, non quella copiata. Rifiuto."
    exit 2
  fi
  say "  ✅ template puliti: keep=0, x3 off, sizing off (li decideranno i cancelli)"
elif ! "$PY" -c "
import json, sys
p = json.load(open('$CFG_DATA'))['training']['pipeline']
sys.exit(0 if (p.get('sweep_labeling') and p.get('sweep_labeling_mode') == 'full') else 1)
" 2>/dev/null; then
  say "  ❌ $CFG_DATA non ha sweep_labeling=true + mode=full."
  say "     Senza, le label non sono tarate su questo asset. Rifiuto."
  exit 2
else
  say "  ✅ full label sweep acceso nella fase dati"
fi
# Le run-dir devono contenere IL SOLO 1_raw.csv, nient'altro.
#
# La versione precedente cercava solo 3_labels.csv e 4_lstm_predictions.csv, e
# il 2026-08-03 alle 18:43 un ripristino del backup ha rimesso 3106 file in
# storage/runs_gold_mgc (model/, oos/, sweep/, calibration/, config/) sette
# minuti prima del lancio: il preflight non li cercava e disse "pulite".
# Il danno non e' teorico: `oos/trades.json` dei vecchi certificati sarebbe
# sopravvissuto a un mese fallito e sarebbe finito nella tabella finale come se
# fosse nuovo, e i flag di catena gia' nei config fanno saltare la riderivazione
# di keep/W (run_full_pipeline stadio 6 dichiara "selezione GIA' CONGELATA").
# Quindi: elenco chiuso, non lista nera.
EXTRA=$("$PY" - "$RUNS_ROOT" <<'EOF'
import sys
from pathlib import Path
root = Path(sys.argv[1])
bad = []
for run in sorted(root.glob("train_*")):
    for item in run.iterdir():
        if item.name != "1_raw.csv":
            bad.append(f"{run.name}/{item.name}")
# Contabilita' che la SEMINA scrive di suo: non e' un resto di una passata
# precedente. Elencata per nome, non esentata in blocco.
CONTABILITA = {"registry.json", "registry.json.lock", "build_summary.json"}
for item in root.iterdir():
    if item.is_file() and not item.name.startswith(".") and item.name not in CONTABILITA:
        bad.append(item.name)
print(len(bad))
for b in bad[:8]:
    print("   ", b, file=sys.stderr)
EOF
)
if [[ "$RESUME" == "1" ]]; then
  say "  ⚠️  --resume: il controllo «solo 1_raw.csv» e' SALTATO di proposito."
  say "     I mesi gia' chiusi vengono riconosciuti e saltati; quelli parziali"
  say "     vanno ripuliti a mano prima, o verranno rifatti sopra artefatti vecchi."
elif [[ "${EXTRA:-0}" -gt 0 ]]; then
  say "  ❌ le run-dir contengono $EXTRA elementi oltre a 1_raw.csv:"
  say "     non e' una ricostruzione da zero. Ripulire e rilanciare."
  say "     (se qualcuno ha ripristinato un backup, il ripristino va annullato)"
  exit 2
fi
say "  ✅ run-dir pulite (solo 1_raw.csv, verificato per elenco chiuso)"
if pgrep -f 'gold_live[.]py' > /dev/null 2>&1; then
  say "  ⚠️  un processo gold_live e' attivo. La ricostruzione e' pesante."
  say "     Nessuna azione automatica sui processi."
fi
if [[ "$PHASE" != "all" && "$PHASE" != "1" ]]; then
  say "  ⚠️  fase=$PHASE: i cancelli delle fasi precedenti NON vengono rieseguiti."
fi
mkdir -p "$RUNS_ROOT"

# ── FASE 1 — dati ───────────────────────────────────────────────────────────
if [[ "$PHASE" == "all" || "$PHASE" == "1" ]]; then
  say ""
  say "### FASE 1 — fetch, feature e label (${#MONTHS[@]} mesi)"
  # I mesi sono INDIPENDENTI in questa fase: ognuno legge il proprio 1_raw e
  # scrive nella propria run-dir. In sequenza la fase 1 costava ~20 ore su btc
  # con undici core fermi. L'unico stato condiviso e' il gold_data.csv di root
  # che lo sweep scrive e nessuno rilegge (il sweep prende run_dir/2_features).
  # Concorrenza limitata: il collo di bottiglia e' la RAM, non la CPU.
  say "  parallelismo: $PAR mesi insieme"
  for D in "${MONTHS_LAVORO[@]}"; do
    TID=$(tid_of "$D")
    # gia' fatto? (ripresa dopo un'interruzione: non si rifa' un mese chiuso)
    # in modalita' maestro lo sweep non gira: basta 3_labels.csv
    if [[ "$TEACHER" == "1" && -f "$RUNS_ROOT/$TID/3_labels.csv" ]]; then
      say "  ⏭️  $TID gia' completo (teacher) — salto"
      continue
    fi
    if [[ "$TEACHER" == "0" && -f "$RUNS_ROOT/$TID/3_labels.csv" && -f "$RUNS_ROOT/$TID/label_sweep/result.json" ]]; then
      say "  ⏭️  $TID gia' completo — salto"
      continue
    fi
    while [[ $(jobs -rp | wc -l) -ge $PAR ]]; do wait -n; done
    LOG="$LOG_DIR/${TID}_data_${TS}.log"
    say "  ▶ $TID  $(date '+%H:%M:%S')"
    (
      CFG=$(gen_config "$CFG_DATA" "$TID" data) || { echo "CONFIG_FAIL" > "$LOG.rc"; exit 1; }
      if "${RUN[@]}" -u legacy_lstm/gold_train.py --asset "$ASSET" --config "$CFG" \
          --train-id "$TID" --end-date "$D" --force-relabel --no-auto-disable --verbose \
          > "$LOG" 2>&1; then echo OK > "$LOG.rc"; else echo FAIL > "$LOG.rc"; fi
    ) &
  done
  wait
  for D in "${MONTHS_LAVORO[@]}"; do
    TID=$(tid_of "$D"); LOG="$LOG_DIR/${TID}_data_${TS}.log"
    [[ -f "$LOG.rc" ]] || continue
    if [[ "$(cat "$LOG.rc")" == "OK" ]]; then
      PIV=$(grep -oE "Pivot rilevati: MIN=[0-9]+, MAX=[0-9]+, TOT=[0-9]+" "$LOG" | tail -1)
      say "     ✅ $TID  ${PIV:-nessun conteggio pivot nel log}"
    else
      say "     ❌ $TID FALLITO — $LOG"
      tail -4 "$LOG" 2>/dev/null | sed 's/^/        /' | tee -a "$SUM"
      FAILED+=("$TID:data")
    fi
    rm -f "$LOG.rc"
  done

  say ""
  say "### CANCELLO A — integrita' dei raw, poi parita' con gold"
  if [[ ${#FAILED[@]} -gt 0 ]]; then
    say "  ❌ ${#FAILED[@]} mesi non hanno prodotto i dati: ${FAILED[*]}"
    say "  Mi fermo: verificare una ricostruzione incompleta non ha senso."
    exit 1
  fi
  if "${RUN[@]}" scripts/verify_mgc_raw.py --asset "$ASSET" > "$LOG_DIR/raw_${TS}.log" 2>&1; then
    say "  ✅ 1_raw integri (colonne, copertura, duplicati, OHLC, volume, cuciture, sorgente)"
  else
    say "  ❌ 1_raw NON integri — $LOG_DIR/raw_${TS}.log"
    grep -E "^  ❌" "$LOG_DIR/raw_${TS}.log" | sed 's/^/     /' | tee -a "$SUM"
    exit 1
  fi
  if [[ "$TEACHER" == "1" ]]; then
    gate_teacher "CANCELLO A (teacher) — origine maestro dichiarata in ogni run"
    VFAIL=$?
    if [[ $VFAIL -gt 0 ]]; then
      say ""
      say "  $VFAIL mesi senza origine teacher — mi fermo qui."
      exit 1
    fi
    say "  ${#MONTHS[@]}/${#MONTHS[@]} con origine teacher. (Niente pick da"
    say "  congelare: i parametri per-mese vivono nei run del maestro.)"
  else
    gate_picks "CANCELLO A — i pick del full sweep sono arrivati al labeller"
    VFAIL=$?
    if [[ $VFAIL -gt 0 ]]; then
      say ""
      say "  $VFAIL mesi con pick non applicati — mi fermo qui."
      say "  Uno sweep che gira e non applica e' peggio di uno sweep spento:"
      say "  costa ore e lascia credere che le label siano tarate sull'asset."
      exit 1
    fi
    say "  ${#MONTHS[@]}/${#MONTHS[@]} con pick applicati."

    # I pick vanno estratti PRIMA della fase 2: la fase 2 rigenera il config del
    # mese dal template, e senza il file congelato ripartirebbe dalla base.
    say ""
    say "### CONGELAMENTO DEI PICK -> config/assets/label_picks/${ASSET}.json"
    if "${RUN[@]}" scripts/freeze_label_picks.py --asset "$ASSET" \
         --min-months "${#MONTHS[@]}" >> "$SUM" 2>&1; then
      say "  ✅ pick congelati per ${#MONTHS[@]} mesi"
    else
      say "  ❌ congelamento dei pick fallito — $SUM"
      exit 1
    fi
  fi
fi

# ── FASE 2 — modello ────────────────────────────────────────────────────────
if [[ "$PHASE" == "all" || "$PHASE" == "2" ]]; then
  say ""
  say "### FASE 2 — policy, sweep LSTM, training, segnali, backtest"
  # Come la fase 1: mesi indipendenti, parallelismo limitato. Il training LSTM
  # e' single-thread per costruzione (OMP_NUM_THREADS=1, scelta di determinismo),
  # quindi in sequenza usava un core su quattordici.
  say "  parallelismo: $PAR2 mesi insieme"
  for D in "${MONTHS_LAVORO[@]}"; do
    TID=$(tid_of "$D")
    if [[ -d "$RUNS_ROOT/$TID/model" && -f "$RUNS_ROOT/$TID/4_lstm_predictions.csv" ]]; then
      say "  ⏭️  $TID gia' allenato — salto"
      continue
    fi
    while [[ $(jobs -rp | wc -l) -ge $PAR2 ]]; do wait -n; done
    LOG="$LOG_DIR/${TID}_train_${TS}.log"
    say "  ▶ $TID  $(date '+%H:%M:%S')"
    (
      # La policy dei segnali: il config completo ha sweep_signals=false, quindi
      # sweep/best_config.json non nasce dal training e va risolto prima. --force
      # perche' un residuo di un tentativo precedente sarebbe letto in silenzio.
      if ! "${RUN[@]}" scripts/resolve_asset_policy.py --asset "$ASSET" \
             --train-id "$TID" --force >> "$LOG" 2>&1; then
        echo POLICY_FAIL > "$LOG.rc"; exit 1
      fi
      # --force-relabel anche qui: il ramo di riuso della cache label rimette in
      # pipeline il frame della corsa precedente e il suo fingerprint ignora i
      # parametri annidati.
      CFG=$(gen_config "$CFG_FULL" "$TID" full) || { echo CONFIG_FAIL > "$LOG.rc"; exit 1; }
      if "${RUN[@]}" -u gold_train.py --asset "$ASSET" --config "$CFG" \
          --train-id "$TID" --end-date "$D" --force-relabel --no-auto-disable --verbose \
          >> "$LOG" 2>&1; then echo OK > "$LOG.rc"; else echo FAIL > "$LOG.rc"; fi
    ) &
  done
  wait
  for D in "${MONTHS_LAVORO[@]}"; do
    TID=$(tid_of "$D"); LOG="$LOG_DIR/${TID}_train_${TS}.log"
    [[ -f "$LOG.rc" ]] || continue
    RC=$(cat "$LOG.rc"); rm -f "$LOG.rc"
    if [[ "$RC" == "OK" ]]; then
      say "     ✅ $TID train"
    else
      say "     ❌ $TID $RC — $LOG"
      tail -4 "$LOG" 2>/dev/null | sed 's/^/        /' | tee -a "$SUM"
      FAILED+=("$TID:train")
    fi
  done

  if [[ "$TEACHER" == "1" ]]; then
    gate_teacher "CANCELLO B (teacher) — origine maestro regge dopo la fase 2"
  else
    gate_picks "CANCELLO B — i pick reggono dopo la rigenerazione della fase 2"
  fi
  VFAIL=$?
  if [[ $VFAIL -gt 0 || ${#FAILED[@]} -gt 0 ]]; then
    say ""
    say "  $VFAIL mesi coi pick non applicati, ${#FAILED[@]} falliti: ${FAILED[*]:-}"
    say "  Mi fermo prima dell'OOS."
    exit 1
  fi
fi

# ── FASE 3 — OOS, doppio passaggio ──────────────────────────────────────────
if [[ "$PHASE" == "all" || "$PHASE" == "3" ]]; then
  say ""
  say "### FASE 3 — OOS in doppio passaggio (${#OOS_MONTHS[@]} mesi confrontabili)"
  for D in "${OOS_MONTHS[@]}"; do
    TID_CUR=$(tid_of "$D")
    LOG_CUR="$LOG_DIR/${TID_CUR}_oos_${TS}.log"
    SNAP="$RUNS_ROOT/$TID_CUR/calibration/.thresholds_pass2.json"
    say ""
    say "  ▶ $TID_CUR  (OOS ${D:0:7})  $(date '+%H:%M:%S')"
    START=$(date +%s)
    STEP_FAILED=""

    # frame pulito -> soglie di bootstrap -> primo OOS (popola le probabilita')
    frame && freeze && sim "passaggio 1" || { FAILED+=("$TID_CUR:$STEP_FAILED"); continue; }
    say "     [1/2] passaggio 1 (soglie di bootstrap): $(oos_result)"

    # ricongelamento sul frame popolato: e' la semantica del certificato
    freeze || { FAILED+=("$TID_CUR:$STEP_FAILED"); continue; }
    run_step "provenienza soglie" "$LOG_CUR" "${RUN[@]}" scripts/check_orchestrator_thresholds.py \
        --runs-root "$RUNS_ROOT" --train-id "$TID_CUR" \
        --expect-source oos_frame --snapshot "$SNAP" \
      || { FAILED+=("$TID_CUR:soglie"); continue; }

    # frame di nuovo pulito, poi l'OOS che conta
    frame && sim "passaggio 2" || { FAILED+=("$TID_CUR:$STEP_FAILED"); continue; }
    RES=$(oos_result)

    # cancello: un terzo congelamento deve dare soglie identiche al secondo
    freeze || { FAILED+=("$TID_CUR:$STEP_FAILED"); continue; }
    if ! run_step "punto fisso" "$LOG_CUR" "${RUN[@]}" scripts/check_orchestrator_thresholds.py \
         --runs-root "$RUNS_ROOT" --train-id "$TID_CUR" \
         --expect-source oos_frame --compare "$SNAP"; then
      say "     Le soglie cambiano fra i due passaggi: il mese non e' riproducibile."
      FAILED+=("$TID_CUR:punto_fisso"); continue
    fi

    # si lascia il frame pulito: un OOS manuale successivo non riparte dall'anello
    frame || { FAILED+=("$TID_CUR:$STEP_FAILED"); continue; }
    say "     [2/2] passaggio 2 (soglie OOS-self) ✅  $RES   ⏱ $(( ($(date +%s)-START)/60 ))m"
  done
fi

# ── FASE 4 — CATENA COMPLETA ────────────────────────────────────────────────
# Sostituisce il confronto col certificato gold (2026-08-03): gold e' deprecato,
# non c'e' piu' un bersaglio esterno. Qui gira la catena vera e propria — libro
# dei costi, selezione P-ROLL, VERDETTO GBM sui due usi, stop catastrofico,
# punto fisso — e il risultato finale e' il suo, non un confronto con altro.
# Il GBM decide da solo: validate_gbm_uses lo adotta o lo boccia sui dati di
# QUESTO asset, e se lo adotta rebuild_chain_interleaved ne allena i booster.
if [[ "$PHASE" == "all" || "$PHASE" == "4" ]]; then
  say ""
  say "### FASE 4 — catena completa (run_full_pipeline, 16 stadi)"
  CHAIN_LOG="$LOG_DIR/chain_${TS}.log"
  "${RUN[@]}" scripts/run_full_pipeline.py --asset "$ASSET" > "$CHAIN_LOG" 2>&1
  CHAIN_RC=$?
  tail -40 "$CHAIN_LOG" | tee -a "$SUM"
  if [[ $CHAIN_RC -ne 0 ]]; then
    say "  ❌ catena FALLITA (rc=$CHAIN_RC) — $CHAIN_LOG"
    FAILED+=("catena")
  else
    say "  ✅ catena completata — $CHAIN_LOG"
  fi
fi

say ""
say "======================================================="
say "  FINE $(date '+%Y-%m-%d %H:%M:%S') — falliti: ${#FAILED[@]} ${FAILED[*]:-}"
say "  riepilogo: $SUM"
say "======================================================="
exit ${#FAILED[@]}
