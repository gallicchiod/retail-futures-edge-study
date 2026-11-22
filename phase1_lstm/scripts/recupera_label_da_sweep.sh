#!/usr/bin/env bash
# Genera le label riusando i pick di uno sweep gia' fatto.
#
#   bash scripts/recupera_label_da_sweep.sh <asset>
#
# Serve dopo un run che ha COMPLETATO lo sweep e non ha scritto le label (il 02/09
# un NameError uccideva la pipeline subito dopo `save_config`: 17 mesi d'oro con
# lo sweep riuscito e zero label). I pick sono gia' nel config del run: rifare lo
# sweep costerebbe cinque ore a mese per riscoprire gli stessi numeri.
#
# Al termine confronta i pivot prodotti con l'atteso dichiarato dallo sweep:
# e' lo stesso cancello di coerenza che gira nel percorso normale.
set -uo pipefail
cd "$(dirname "$0")/.."   # public release: was the private repository root
ASSET="${1:?serve l asset}"
PAR="${REBUILD_PAR:-14}"
STAMP=$(date +%Y%m%d_%H%M%S)
LOG_DIR="logs/recupero_${ASSET}"; mkdir -p "$LOG_DIR"
RIEPILOGO="$LOG_DIR/riepilogo_${STAMP}.log"
say() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$RIEPILOGO"; }

RUNS_ROOT=$(venv/bin/python -c "
import json,sys
try: print((json.load(open('config/assets/${ASSET}.json')).get('paths') or {})['runs_root'])
except Exception as e: sys.exit(str(e))")
[ -z "$RUNS_ROOT" ] && { echo "runs_root non risolto"; exit 2; }

say "=== RECUPERO LABEL $ASSET (pick gia' scelti, sweep spento) ==="
GEN="config/runs/research/_recupero"; mkdir -p "$GEN"

for d in "$RUNS_ROOT"/train_*/; do
  TID=$(basename "$d")
  [ -f "$d/label_sweep/result.json" ] || { say "  salto $TID: nessuno sweep"; continue; }
  [ -f "$d/3_labels.csv" ] && { say "  salto $TID: label gia' presenti"; continue; }
  BASE="config/runs/research/_generated/${ASSET}_data_${TID}.json"
  [ -f "$BASE" ] || { say "  ❌ $TID: manca il config coi pick ($BASE)"; continue; }

  CFG="$GEN/${ASSET}_label_${TID}.json"
  venv/bin/python - "$BASE" "$CFG" "$TID" <<'PY'
import json, sys
base, out, tid = sys.argv[1], sys.argv[2], sys.argv[3]
c = json.load(open(base))
pl = c.setdefault("training", {}).setdefault("pipeline", {})
pl["fetch_data"] = False          # il grezzo c'e'
pl["calculate_features"] = True   # le feature si ricalcolano: sono l'ingresso del labeller
pl["generate_labels"] = True
pl["sweep_labeling"] = False      # i pick sono gia' in questo config
c["_comment_recupero"] = (
    f"Recupero label {tid}: sweep gia' eseguito e vinto, pick applicati in questo "
    f"config. Rifarlo costerebbe cinque ore per riscoprire gli stessi numeri.")
json.dump(c, open(out, "w"), indent=2)
PY

  while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do wait -n; done
  D="${TID:6:4}-${TID:10:2}-${TID:12:2}"
  say "  ▶ $TID (end-date $D)"
  ( venv/bin/python -u legacy_lstm/gold_train.py --asset "$ASSET" --config "$CFG" --train-id "$TID" \
      --end-date "$D" --force-relabel --no-auto-disable --verbose \
      > "$LOG_DIR/${TID}_${STAMP}.log" 2>&1 && echo OK > "$LOG_DIR/${TID}.rc" \
      || echo FAIL > "$LOG_DIR/${TID}.rc" ) &
done
wait

say ""
say "=== CANCELLO DI COERENZA: i pivot prodotti sono quelli che lo sweep prevedeva? ==="
venv/bin/python - "$RUNS_ROOT" <<'PY'
import json, pathlib, sys
import pandas as pd
radice = pathlib.Path(sys.argv[1])
ok = ko = 0
for d in sorted(radice.glob("train_*")):
    lab, sw = d / "3_labels.csv", d / "label_sweep" / "result.json"
    if not lab.exists():
        print(f"  ❌ {d.name[6:12]}: label ASSENTI"); ko += 1; continue
    atteso = ((json.loads(sw.read_text()).get("result") or {})
              .get("best_metrics_full_month") or {}).get("n_total")
    df = pd.read_csv(lab, usecols=lambda c: c in ("is_min", "is_max"), low_memory=False)
    prodotti = int(df["is_min"].sum() + df["is_max"].sum())
    if atteso is None:
        print(f"  ⚠️  {d.name[6:12]}: {prodotti} pivot (lo sweep non dichiara l'atteso)"); ok += 1
    elif prodotti == int(atteso):
        print(f"  ✅ {d.name[6:12]}: {prodotti} pivot = atteso"); ok += 1
    else:
        print(f"  ❌ {d.name[6:12]}: {prodotti} prodotti vs {int(atteso)} attesi"); ko += 1
print(f"\n{ok} coerenti · {ko} no")
sys.exit(1 if ko else 0)
PY
