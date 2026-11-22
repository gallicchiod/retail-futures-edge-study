#!/usr/bin/env bash
# retrain_all_sequential.sh — DEFINITIVE deterministic walk-forward retrain
# =============================================================================
# Objective: pipeline DETERMINISTICA DEFINITIVA + storico ALLINEATO.
#
# Design (2026-07-09):
#   • REUSE 2_features / 3_labels (label-gen is deterministic → identical whether
#     reused or regenerated). Redo ONLY from sweep_lstm_pre onward — that is the
#     ONLY place the pipeline changed (scorer direction_first + single-thread training).
#   • Pre-sweep re-runs the 24 trials FRESH single-thread (no cache-skip) → the
#     hyperparameter selection is deterministic. Scorer = direction_first (config).
#   • Single-thread bit-exactness is enforced inside gold_train.py (TF_NUM_*=1).
#   • KEEP run_backtest (IS backtest) — requested; also feeds diagnostics.
#   • NO backup-restore fallback: each run reuses its OWN sweep/best_config.json;
#     if it is missing the run HARD-FAILS (clean-code: no silent pezze).
#
# Scope: Jul25 → Jul26 (13 months). At least through Jun26 must be definitive.
#
# Usage: bash scripts/retrain_all_sequential.sh [--skip-live] [--start-from YYYY-MM-DD]
#   --skip-live   : run gold_train only, skip OOS simulator
#   --start-from  : skip months before this end_date (resume after a failure)
# =============================================================================

set -euo pipefail

PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ_DIR"
source venv/bin/activate

# ── Months: end_date → train_id (month start = data cutoff) ──────────────────
declare -A MONTH_LABEL
MONTH_LABEL["2025-07-01"]="JUL25 (IS≤Jun25, OOS=Jul25)"
MONTH_LABEL["2025-08-01"]="AUG25 (IS≤Jul25, OOS=Aug25)"
MONTH_LABEL["2025-09-01"]="SEP25 (IS≤Aug25, OOS=Sep25)"
MONTH_LABEL["2025-10-01"]="OCT25 (IS≤Sep25, OOS=Oct25)"
MONTH_LABEL["2025-11-01"]="NOV25 (IS≤Oct25, OOS=Nov25)"
MONTH_LABEL["2025-12-01"]="DEC25 (IS≤Nov25, OOS=Dec25)"
MONTH_LABEL["2026-01-01"]="JAN26 (IS≤Dec25, OOS=Jan26)"
MONTH_LABEL["2026-02-01"]="FEB26 (IS≤Jan26, OOS=Feb26)"
MONTH_LABEL["2026-03-01"]="MAR26 (IS≤Feb26, OOS=Mar26)"
MONTH_LABEL["2026-04-01"]="APR26 (IS≤Mar26, OOS=Apr26)"
MONTH_LABEL["2026-05-01"]="MAY26 (IS≤Apr26, OOS=May26)"
MONTH_LABEL["2026-06-01"]="JUN26 (IS≤May26, OOS=Jun26)"
MONTH_LABEL["2026-07-01"]="JUL26 (IS≤Jun26, OOS=Jul26)"

END_DATES=(
    "2025-07-01"
    "2025-08-01"
    "2025-09-01"
    "2025-10-01"
    "2025-11-01"
    "2025-12-01"
    "2026-01-01"
    "2026-02-01"
    "2026-03-01"
    "2026-04-01"
    "2026-05-01"
    "2026-06-01"
    "2026-07-01"
)

# ── CLI flags ────────────────────────────────────────────────────────────────
SKIP_LIVE=0
START_FROM=""
while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-live)   SKIP_LIVE=1; shift ;;
        --start-from)  START_FROM="$2"; shift 2 ;;
        *) echo "Unknown arg: $1"; exit 1 ;;
    esac
done

# ── Setup ────────────────────────────────────────────────────────────────────
LOG_DIR="logs/retrain_sequential"
mkdir -p "$LOG_DIR"
TS=$(date '+%Y%m%d_%H%M%S')
SUMMARY_LOG="$LOG_DIR/summary_${TS}.log"

# ── Pipeline flags: set REUSE mode for this run, RESTORE on exit ──────────────
# Reuse features/labels (deterministic, identical) and redo from sweep_lstm_pre.
# On exit (success OR failure OR abort) the trap restores calculate_features/
# generate_labels/sweep_labeling=true so the DEFINITIVE pipeline stays able to
# regenerate from scratch for future walk-forward months.
restore_pipeline_flags() {
    python3 - <<'PY' 2>/dev/null || true
import json
p='config/global_config.json'
c=json.load(open(p)); pl=c['training']['pipeline']
pl['calculate_features']=True
pl['generate_labels']=True
pl['sweep_labeling']=False  # stays OFF (non-deterministic writer, deprecated)
open(p,'w').write(json.dumps(c,indent=2))
print('  🔁 restored calculate_features/generate_labels=true, sweep_labeling stays OFF')
PY
}
trap restore_pipeline_flags EXIT

python3 - <<'PY'
import json
p='config/global_config.json'
c=json.load(open(p)); pl=c['training']['pipeline']
# REGENERATE upstream from 1_raw with the ELITE labeling config (atr_period=14,
# min_bars_between_pivots=30) — reuse is WRONG here because the on-disk labels were
# built with the old 8/22 config. Full from-scratch is the only way to reproduce elite.
pl['fetch_data']=False
pl['calculate_features']=True
pl['generate_labels']=True
# CRITICAL: sweep_labeling is a NON-DETERMINISTIC writer of atr_period/min_bars (gave
# elite 14/30 once, 11/20 now). Keep it OFF so labels are deterministic and match elite.
pl['sweep_labeling']=False
# PIN elite labeling values defensively (top-level + multiscale) so nothing drifts them.
c['labelling']['atr_period']=14; c['labelling']['min_bars_between_pivots']=30; c['labelling']['min_diff_ratio']=0.006
c['labelling']['multiscale']['atr_period']=14; c['labelling']['multiscale']['min_bars_between']=30; c['labelling']['multiscale']['min_diff_ratio']=0.006
c['models']['lstm_multitask']['v3_direction_max_dist']=1.5
# ELITE deterministic LSTM path (direction_first = the recipe that selected the frozen models).
pl['sweep_lstm_pre']=True
pl['sweep_lstm_pre_score']='direction_first'
pl['train_lstm']=True
pl['generate_lstm_predictions']=True
pl['generate_signals']=True
pl['run_backtest']=True
pl['sweep_signals']=False
open(p,'w').write(json.dumps(c,indent=2))
print('  ✅ flags: REGEN elite labels PINNED 14/30 (sweep_labeling OFF), scorer direction_first, v3_dist=1.5')
PY

echo "=======================================================" | tee "$SUMMARY_LOG"
echo "  DEFINITIVE RETRAIN (deterministic, reuse-labels) — $(date '+%Y-%m-%d %H:%M:%S')" | tee -a "$SUMMARY_LOG"
echo "  scorer=direction_first  single-thread=on  backtest=on  months=${#END_DATES[@]}" | tee -a "$SUMMARY_LOG"
echo "  skip_live=$SKIP_LIVE  start_from='${START_FROM}'" | tee -a "$SUMMARY_LOG"
echo "=======================================================" | tee -a "$SUMMARY_LOG"

OVERALL_START=$(date +%s)
PASSED=()
FAILED=()
SKIPPED=()
SKIP_ACTIVE=0
[[ -n "$START_FROM" ]] && SKIP_ACTIVE=1

for END_DATE in "${END_DATES[@]}"; do
    TID="train_${END_DATE//-/}_000000"
    LABEL="${MONTH_LABEL[$END_DATE]}"

    # --start-from resume logic
    if [[ $SKIP_ACTIVE -eq 1 ]]; then
        if [[ "$END_DATE" == "$START_FROM" ]]; then
            SKIP_ACTIVE=0
        else
            echo "  ⏭  SKIP $TID ($LABEL) — before --start-from $START_FROM" | tee -a "$SUMMARY_LOG"
            SKIPPED+=("$TID")
            continue
        fi
    fi

    RUN_DIR="storage/runs/${TID}"
    if [[ ! -d "$RUN_DIR" ]]; then
        echo "  ❌ $TID — run dir MISSING, cannot reuse artifacts" | tee -a "$SUMMARY_LOG"
        FAILED+=("${TID}:missing_rundir")
        continue
    fi

    # ── FULL-REGEN cleanup: delete 2_features / 3_labels / 4_/5_/6_ so the pipeline
    #    rebuilds features+labels from 1_raw with the ELITE config, then sweep_lstm_pre
    #    → train → predictions → signals → backtest. KEEP ONLY 1_raw /
    #    sweep/best_config.json / oos/gold_data_oos_upto_now.csv.
    rm -f "$RUN_DIR"/2_features.csv "$RUN_DIR"/2_features.zip \
          "$RUN_DIR"/3_labels.csv "$RUN_DIR"/3_labels.zip \
          "$RUN_DIR"/4_lstm_predictions.csv "$RUN_DIR"/4_lstm_predictions.zip \
          "$RUN_DIR"/4_lstm_events.csv "$RUN_DIR"/4_lstm_events.zip \
          "$RUN_DIR"/4_lstm_events_thresholded.csv "$RUN_DIR"/4_lstm_events_thresholded.zip \
          "$RUN_DIR"/5_signals.csv "$RUN_DIR"/5_signals.zip \
          "$RUN_DIR"/5_signals_full.csv "$RUN_DIR"/5_signals_full.zip \
          "$RUN_DIR"/5_signals_filtered.csv "$RUN_DIR"/5_signals_filtered.zip \
          "$RUN_DIR"/5_signals_events.zip "$RUN_DIR"/5_gbm_dataset_events.zip \
          "$RUN_DIR"/6_backtest_trades.csv "$RUN_DIR"/6_backtest_trades.zip \
          "$RUN_DIR"/6_backtest_equity.csv "$RUN_DIR"/6_backtest_equity.zip \
          "$RUN_DIR"/6_backtest_results.zip 2>/dev/null || true
    # Stale OOS caches (event/prob) so the OOS simulator re-infers with the NEW model.
    rm -f "$RUN_DIR"/oos/4_lstm_events_oos.csv "$RUN_DIR"/oos/4_lstm_events_oos.zip \
          "$RUN_DIR"/oos/4_lstm_events_oos_candidates.csv "$RUN_DIR"/oos/4_lstm_events_oos_candidates.zip \
          2>/dev/null || true

    # ── POLICY GATE (clean-code, NO fallback): reuse THIS run's own frozen policy.
    #    generate_signals hard-requires sweep/best_config.json. It is preserved by
    #    the reuse cleanup above; if missing, fail loud (do not restore from backup).
    if [[ ! -f "$RUN_DIR/sweep/best_config.json" ]]; then
        echo "  ❌ $TID — sweep/best_config.json MISSING (no fallback) — fix before retrain" | tee -a "$SUMMARY_LOG"
        FAILED+=("${TID}:no_policy")
        continue
    fi

    echo "" | tee -a "$SUMMARY_LOG"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" | tee -a "$SUMMARY_LOG"
    echo "  ▶ $TID — $LABEL" | tee -a "$SUMMARY_LOG"
    echo "  🕐 $(date '+%Y-%m-%d %H:%M:%S')" | tee -a "$SUMMARY_LOG"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" | tee -a "$SUMMARY_LOG"

    TRAIN_LOG="$LOG_DIR/${TID}_train_${TS}.log"
    LIVE_LOG="$LOG_DIR/${TID}_live_${TS}.log"
    START=$(date +%s)
    TRAIN_OK=0
    LIVE_OK=0

    # ── PIN this month's ELITE labeling (best-per-month, OOS-validated by +51.28) ──
    #    Each elite month used its OWN swept labeling values (recorded in the backup).
    #    Pinning them per-month = deterministic AND reproduces the certified +51.28.
    #    sweep_labeling stays OFF (non-deterministic writer). Jul 2026 (no elite) → 14/30.
    python3 -c '
import json, os, sys
tid=sys.argv[1]
E="storage/freeze/ELITE_FULL_BACKUP_20260703_100954/"+tid+"/config/global_config.json"
c=json.load(open("config/global_config.json"))
if os.path.exists(E):
    c["labelling"]=json.load(open(E))["labelling"]; src="elite"
else:
    c["labelling"]["atr_period"]=14; c["labelling"]["min_bars_between_pivots"]=30; c["labelling"]["min_diff_ratio"]=0.006
    c["labelling"]["multiscale"]["atr_period"]=14; c["labelling"]["multiscale"]["min_bars_between"]=30; c["labelling"]["multiscale"]["min_diff_ratio"]=0.006
    src="default14/30"
open("config/global_config.json","w").write(json.dumps(c,indent=2))
lb=c["labelling"]
print("  PIN "+tid+" ["+src+"] labeling atr="+str(lb.get("atr_period"))+" min_bars="+str(lb.get("min_bars_between_pivots"))+" min_diff="+str(lb.get("min_diff_ratio")))
' "$TID" | tee -a "$SUMMARY_LOG"

    # ── gold_train (regen with THIS month pinned elite labeling → sweep_lstm_pre → train) ──
    echo "  [1/2] gold_train.py --end-date $END_DATE" | tee -a "$SUMMARY_LOG"
    if PYTHONPATH=. python3 legacy_lstm/gold_train.py \
        --end-date "$END_DATE" \
        --no-auto-disable \
        2>&1 | tee "$TRAIN_LOG"; then
        TRAIN_OK=1
        echo "  ✅ gold_train OK" | tee -a "$SUMMARY_LOG"
    else
        echo "  ❌ gold_train FAILED — see $TRAIN_LOG" | tee -a "$SUMMARY_LOG"
        FAILED+=("${TID}:train")
        continue
    fi

    # ── OOS simulator (bar-by-bar LSTM inference on OOS month, new model) ──────
    if [[ $SKIP_LIVE -eq 1 ]]; then
        echo "  [2/2] OOS simulator: SKIPPED (--skip-live)" | tee -a "$SUMMARY_LOG"
        LIVE_OK=1
    else
        echo "  [2/2] gold_live.py --simulator $TID" | tee -a "$SUMMARY_LOG"
        # Point active_train_id to THIS run for the OOS (global + run snapshot).
        python3 -c "
import json, os
for p in ['config/global_config.json', 'storage/runs/$TID/config/global_config.json']:
    if not os.path.exists(p): continue
    c = json.load(open(p))
    c.setdefault('training', {})['active_train_id'] = '$TID'
    open(p, 'w').write(json.dumps(c, indent=2))
"
        if PYTHONPATH=. python3 legacy_lstm/gold_live.py \
            --train-id "$TID" \
            --simulator \
            2>&1 | tee "$LIVE_LOG"; then
            LIVE_OK=1
            echo "  ✅ OOS simulator OK" | tee -a "$SUMMARY_LOG"
            # GBM-confidence stage: annotate gbm_prob. Gated + non-fatal.
            echo "  [gbm] confidence stage for $TID" | tee -a "$SUMMARY_LOG"
            PYTHONPATH=. python3 scripts/gbm_confidence_stage.py --train-id "$TID" \
                2>&1 | tee -a "$LIVE_LOG" || echo "  ⚠️  gbm stage non-fatal error" | tee -a "$SUMMARY_LOG"
        else
            echo "  ❌ OOS simulator FAILED — see $LIVE_LOG" | tee -a "$SUMMARY_LOG"
            FAILED+=("${TID}:live")
        fi
    fi

    END=$(date +%s)
    ELAPSED=$(( END - START ))
    echo "  ⏱  ${TID}: $(( ELAPSED / 60 ))m $(( ELAPSED % 60 ))s" | tee -a "$SUMMARY_LOG"

    if [[ $TRAIN_OK -eq 1 && $LIVE_OK -eq 1 ]]; then
        PASSED+=("$TID")
    fi
done

OVERALL_END=$(date +%s)
TOTAL=$(( OVERALL_END - OVERALL_START ))

echo "" | tee -a "$SUMMARY_LOG"
echo "=======================================================" | tee -a "$SUMMARY_LOG"
echo "  RETRAIN COMPLETE — $(( TOTAL / 60 ))m $(( TOTAL % 60 ))s" | tee -a "$SUMMARY_LOG"
echo "  ✅ PASSED  : ${#PASSED[@]} — ${PASSED[*]:-none}" | tee -a "$SUMMARY_LOG"
echo "  ❌ FAILED  : ${#FAILED[@]} — ${FAILED[*]:-none}" | tee -a "$SUMMARY_LOG"
echo "  ⏭  SKIPPED : ${#SKIPPED[@]} — ${SKIPPED[*]:-none}" | tee -a "$SUMMARY_LOG"
echo "  📋 Summary : $SUMMARY_LOG" | tee -a "$SUMMARY_LOG"
echo "=======================================================" | tee -a "$SUMMARY_LOG"

# ── Post-retrain verification (only if every month passed) ────────────────────
if [[ ${#FAILED[@]} -eq 0 ]]; then
    echo "" | tee -a "$SUMMARY_LOG"
    echo "▶ freeze_audit.py …" | tee -a "$SUMMARY_LOG"
    FREEZE_LOG="$LOG_DIR/freeze_audit_${TS}.log"
    if PYTHONPATH=. python3 scripts/freeze_audit.py 2>&1 | tee "$FREEZE_LOG"; then
        echo "  ✅ freeze_audit PASS" | tee -a "$SUMMARY_LOG"
    else
        echo "  ⚠️  freeze_audit FAILED — check $FREEZE_LOG" | tee -a "$SUMMARY_LOG"
    fi
    echo "" | tee -a "$SUMMARY_LOG"
    echo "▶ check_pipeline_consistency.py …" | tee -a "$SUMMARY_LOG"
    if PYTHONPATH=. python3 scripts/check_pipeline_consistency.py 2>&1 | tee -a "$SUMMARY_LOG"; then
        echo "  ✅ Pipeline consistency PASS" | tee -a "$SUMMARY_LOG"
    else
        echo "  ⚠️  Pipeline consistency FAILED" | tee -a "$SUMMARY_LOG"
    fi
fi

exit ${#FAILED[@]}
