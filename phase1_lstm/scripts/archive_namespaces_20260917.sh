#!/usr/bin/env bash
# Archivi compressi (tar + zstd, multi-thread) dei namespace gold MGC e bitcoin: run LSTM completi (CSV di stadio, modelli,
# certificati) e dati di storage (grezzi IBKR + serie cucite v1/v2). Ogni archivio: sha256, conteggio file verificato
# contro il filesystem, poi sola lettura. Uscita: storage/archive/zip_20260917/. Idempotente: salta gli archivi gia' verificati.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$ROOT/storage/archive/zip_20260917"; mkdir -p "$OUT"
LOG="$OUT/ARCHIVE_LOG.txt"; touch "$LOG"
for src in storage/runs_gold_mgc storage/runs_btc storage/runs_gold_def2 storage/runs_btc_def storage/data/gold_ibkr storage/data/btc_ibkr; do
  name="$(echo "$src" | tr '/' '_' | sed 's/^storage_//')"; tgt="$OUT/$name.tar.zst"
  if [ -f "$tgt.sha256" ] && grep -q OK "$tgt.verified" 2>/dev/null; then echo "[$name] gia' verificato" | tee -a "$LOG"; continue; fi
  n_fs=$(find "$ROOT/$src" -type f | wc -l); t0=$(date +%s)
  echo "[$name] $(date -u +%FT%TZ) inizio: $n_fs file, $(du -sh "$ROOT/$src" | cut -f1)" | tee -a "$LOG"
  tar -C "$ROOT" -cf - "$src" | zstd -T0 -3 -q -o "$tgt" --force
  n_tar=$(tar --use-compress-program=unzstd -tf "$tgt" | grep -vc '/$' || true)
  sha=$(sha256sum "$tgt" | cut -d' ' -f1); echo "$sha  $name.tar.zst" > "$tgt.sha256"
  if [ "$n_tar" -eq "$n_fs" ]; then echo "OK $n_fs file" > "$tgt.verified"; else echo "MISMATCH tar=$n_tar fs=$n_fs" > "$tgt.verified"; fi
  chmod a-w "$tgt" "$tgt.sha256" "$tgt.verified"
  echo "[$name] $(date -u +%FT%TZ) fine in $(( $(date +%s) - t0 )) s: $(du -sh "$tgt" | cut -f1), file nel tar $n_tar / fs $n_fs, sha $sha, $(cat "$tgt.verified")" | tee -a "$LOG"
done
cat "$OUT"/*.sha256 > "$OUT/SHA256SUMS"; echo "[fine] $(date -u +%FT%TZ)" | tee -a "$LOG"
