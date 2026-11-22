#!/usr/bin/env bash
# Chiude l'ORO: attende il recupero delle label, poi modelli e validazione.
#
# Gira come unita' systemd, non come processo di sessione: il passaggio di
# consegne precedente era legato alla sessione ed e' morto con essa, lasciando
# la ricostruzione a meta' senza che nessuno se ne accorgesse.
set -uo pipefail
cd "$(dirname "$0")/.."   # public release: was the private repository root
LOG="logs/completa_oro_$(date +%Y%m%d_%H%M%S).log"; mkdir -p logs
say() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }
export REBUILD_PAR2="${REBUILD_PAR2:-4}"   # 4 GB per training in fase LSTM: 7 insieme sforavano (28 GB su 17 disponibili)

say "attendo il recupero delle label"
while systemctl --user is-active --quiet recupero-oro; do sleep 30; done

N=$(ls storage/runs_gold_def2/train_*/3_labels.csv 2>/dev/null | wc -l)
T=$(ls -d storage/runs_gold_def2/train_*/ | wc -l)
say "label: $N/$T"
if [ "$N" -lt "$T" ]; then
  say "❌ mancano $((T-N)) mesi: mi fermo invece di allenare su una base incompleta"
  exit 2
fi

say "FASE MODELLO (pre-sweep LSTM full + training, $REBUILD_PAR2 in parallelo)"
if bash scripts/rebuild_asset_from_scratch.sh --asset gold_def2 --phase 2 --resume >> "$LOG" 2>&1; then
  say "  ✅ modelli completati: $(ls storage/runs_gold_def2/train_*/model/lstm_model.keras 2>/dev/null | wc -l)/$T"
else
  say "  ❌ fase modello FALLITA — $LOG"; exit 1
fi

say "COERENZA: i pivot prodotti sono quelli che lo sweep prevedeva?"
venv/bin/python - <<'PY' 2>&1 | tee -a "$LOG" | tail -20
import json, pathlib, pandas as pd
ok = ko = 0
for d in sorted(pathlib.Path("storage/runs_gold_def2").glob("train_*")):
    lab, sw = d / "3_labels.csv", d / "label_sweep" / "result.json"
    if not lab.exists():
        print(f"  KO {d.name[6:12]}: label assenti"); ko += 1; continue
    att = ((json.loads(sw.read_text()).get("result") or {})
           .get("best_metrics_full_month") or {}).get("n_total")
    n = pd.read_csv(lab, usecols=lambda c: c in ("is_min", "is_max"), low_memory=False)
    prod = int(n["is_min"].sum() + n["is_max"].sum())
    # tolleranza 2: il cleanup dei duplicati toglie qualche pivot
    if att is None or abs(prod - int(att)) <= 2:
        print(f"  OK {d.name[6:12]}: {prod} (atteso {att})"); ok += 1
    else:
        print(f"  KO {d.name[6:12]}: {prod} contro {att} attesi"); ko += 1
print(f"{ok} coerenti, {ko} no")
PY

say "VALIDAZIONE (5 cancelli)"
venv/bin/python scripts/valida_base_lstm.py --asset gold_def2 --salta-label >> "$LOG" 2>&1 \
  && say "  ✅ BASE ORO VALIDATA" || say "  ❌ validazione fallita — $LOG"
say "=== ORO CHIUSO ==="
