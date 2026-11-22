#!/usr/bin/env bash
# Avvia UNA prova di determinismo: stesso mese, stessi dati, codice attuale.
#
#   bash scripts/avvia_prova_determinismo.sh <n> <con_presweep 0|1>
#
# Le prove sono ripetizioni identiche: differiscono solo per il namespace, cosi'
# i modelli si possono confrontare senza che si sovrascrivano. I dati di
# partenza (1_raw, 2_features, 3_labels) sono COPIATI da un run gia' costruito:
# la domanda e' se il TRAINING e' riproducibile, non il fetch.
set -uo pipefail
cd "$(dirname "$0")/.."   # public release: was the private repository root
N="${1:?serve il numero della prova}"
PRESWEEP="${2:?serve 0 (senza pre-sweep) o 1 (con pre-sweep)}"
BASE=3                       # sorgente dei dati: run gia' costruito
TID=train_20260601_000000
ASSET="gold_mgc_repro${N}"

systemctl --user is-active --quiet "repro${N}" && { echo "repro${N} gia' in corso"; exit 0; }

sed "s/gold_mgc_repro${BASE}/${ASSET}/g" "config/assets/gold_mgc_repro${BASE}.json" \
  > "config/assets/${ASSET}.json"

venv/bin/python - "$N" "$PRESWEEP" <<'PY'
import json, sys
n, pre = sys.argv[1], sys.argv[2] == "1"
c = json.load(open("config/runs/research/gold_mgc_repro3_train.json"))
c.setdefault("training", {}).setdefault("pipeline", {})["sweep_lstm_pre"] = pre
c["_comment_test"] = (f"Prova di determinismo {n}: ripetizione identica, "
                      f"pre-sweep={'sì' if pre else 'no'}.")
json.dump(c, open(f"config/runs/research/gold_mgc_repro{n}_train.json", "w"), indent=2)
PY

SRC="storage/runs_gold_mgc_repro${BASE}/${TID}"
DST="storage/runs_gold_mgc_repro${N}/${TID}"
rm -rf "storage/runs_gold_mgc_repro${N}"; mkdir -p "$DST"
cp "$SRC"/1_raw.csv "$SRC"/2_features.csv "$SRC"/3_labels.csv "$DST"/
cp -r "$SRC"/config "$DST"/ 2>/dev/null
cp -r "$SRC"/sweep  "$DST"/ 2>/dev/null

systemd-run --user --collect \
  -p WorkingDirectory="$PWD" \
  -p Environment=DET_THREADS=1 --unit "repro${N}" \
  bash -c "venv/bin/python legacy_lstm/gold_train.py --config config/runs/research/${ASSET}_train.json \
           --asset ${ASSET} --train-id ${TID} > logs/repro${N}.log 2>&1" >/dev/null 2>&1 \
  && echo "repro${N} avviato (pre-sweep=${PRESWEEP})"
