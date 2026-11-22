#!/usr/bin/env bash
# Supervisore del fetch IBKR — rilancia finché il piano non è completo.
#
# Serve perché TWS si riavvia (timer systemd giornaliero, documentato) e alla caduta
# `fetch_ibkr_historical.py` NON si riconnette: marca in silenzio tutti i chunk
# rimanenti come VUOTI e prosegue a vuoto fino in fondo. Misurato il 2026-07-28: dopo
# "Peer closed connection" ha bruciato 47 chunk in un secondo senza scaricare nulla.
#
# Rilanciare è gratis: il fetch è resumibile per chunk (ogni chunk è un file; se c'è
# ed è non vuoto viene saltato), quindi un tentativo nuovo riprende da dov'era.
#
# Uso: bash scripts/fetch_supervisor.sh <asset> <TRADES|BID_ASK> <chunk_attesi> [client_id] [extra...]
#
# Tutto cio' che segue il client_id viene passato di peso a fetch_ibkr_historical.py.
# Serve per `--from-segments`, che e' il piano CORRETTO: `plan_chunks` pianifica per
# contratto e fino al 2026-07-29 arretrava di 14 giorni chiedendone 7, lasciando meta'
# del calendario mai richiesta (84 chunk su 119 fuori piano, misurato su BTC BID_ASK).
# Il bug del passo e' corretto, ma `--from-segments` resta preferibile: misura lo spread
# SOLO dove il contratto era front, che e' l'unico periodo in cui qualcuno lo eseguiva.
set -uo pipefail
cd "$(dirname "$0")/.."   # public release: was the private repository root

ASSET="${1:?serve un asset: gold_mgc, btc o sp500}"
WHAT="${2:?serve TRADES o BID_ASK}"
TARGET="${3:?serve il numero di chunk attesi}"
CID="${4:-90}"
shift $(( $# < 4 ? $# : 4 ))
EXTRA=("$@")

case "$ASSET" in
  gold_mgc) DIR="storage/data/gold_ibkr" ;;
  btc)      DIR="storage/data/btc_ibkr" ;;
  sp500)    DIR="storage/data/sp500_ibkr" ;;
  *) echo "asset sconosciuto: $ASSET"; exit 2 ;;
esac
RAW="$DIR/raw/$WHAT"
mkdir -p logs/fetch_ibkr
LOG="logs/fetch_ibkr/${ASSET}_${WHAT}_supervisor.log"
RUNLOG="logs/fetch_ibkr/${ASSET}_${WHAT}_run.log"

say() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }
count() { ls "$RAW" 2>/dev/null | wc -l; }

say "supervisore: asset=$ASSET what=$WHAT obiettivo=$TARGET raw=$RAW"

# `TARGET` è il piano teorico, ma NON è raggiungibile: alcuni chunk sono legittimamente
# vuoti — la finestra cade prima che quel contratto iniziasse a quotare, e IBKR risponde
# "HMDS query returned no data". La condizione di fine giusta non è "ho tutti i chunk"
# ma "un giro intero non ha aggiunto niente", ripetuta due volte per distinguere il
# vuoto vero da una caduta di TWS.
# BUDGET A TEMPO, NON A TENTATIVI (2026-07-29). Prima erano 40 tentativi fissi. Ma
# quando TWS non e' proprio in ascolto (porta 7497 rifiutata, non solo HMDS giu') il
# tentativo fallisce in ~1 secondo: i 40 tentativi bruciano in ~2 ore di sola attesa e
# il supervisore muore mentre l'interruzione e' ancora in corso. Successo davvero:
# il budget si e' esaurito alle 13:33 su questa stessa interruzione, senza scaricare
# nulla. Un budget a tentativi misura la cosa sbagliata — il costo di un tentativo
# fallito non e' costante. `MAX_HOURS` copre una notte intera; l'attesa cresce fino a
# 15 min per non martellare un gateway spento.
MAX_HOURS="${MAX_HOURS:-14}"
DEADLINE=$(( $(date +%s) + MAX_HOURS * 3600 ))
DRY=0
try=0
BACKOFF=60
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
  try=$((try+1))
  n=$(count)
  if [ "$n" -ge "$TARGET" ]; then
    say "COMPLETO: $n/$TARGET chunk (piano esaurito)"
    exit 0
  fi
  say "tentativo $try — $n/$TARGET presenti (scadenza fra $(( (DEADLINE - $(date +%s)) / 60 )) min)"
  nice -n 15 venv/bin/python scripts/fetch_ibkr_historical.py \
       --asset "$ASSET" --what "$WHAT" --client-id "$CID" "${EXTRA[@]}" >> "$RUNLOG" 2>&1
  rc=$?
  after=$(count)
  if [ "$after" -gt "$n" ]; then
    DRY=0
    BACKOFF=60
    say "progresso: $n -> $after"
  elif [ "$rc" -ne 0 ]; then
    # IL PUNTO CHE MI E' COSTATO UN FETCH (2026-07-29): "nessun chunk nuovo" da solo
    # NON significa "non c'e' piu' niente da scaricare". Alle 06:53 il fetch e' uscito
    # con `HMDS non stabile — niente fetch` (rc=2) perche' la farm dei dati storici era
    # giu', e il supervisore l'ha letto come completamento: si e' fermato a 119/300
    # dichiarando FINITO. Il silenzio sembrava successo.
    # Solo un'uscita PULITA (rc=0) senza chunk nuovi prova che i mancanti sono vuoti veri.
    DRY=0
    say "il fetch e' uscito con rc=$rc senza progredire: e' un FALLIMENTO, non la fine. Attendo 180s"
    sleep 180
  else
    DRY=$((DRY+1))
    if [ "$DRY" -ge 2 ]; then
      say "FINITO: due giri PULITI (rc=0) senza un chunk nuovo a $after/$TARGET."
      say "I mancanti sono finestre in cui il contratto non quotava ancora."
      exit 0
    fi
    say "giro pulito senza progresso ($DRY/2): attendo 120s"
    sleep 120
  fi
done

say "ESAURITI I 40 TENTATIVI a $(count)/$TARGET chunk"
exit 1
