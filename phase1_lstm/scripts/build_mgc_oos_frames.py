#!/usr/bin/env python
"""Costruisce il CSV di mercato OOS per i run MGC, senza fabbricare inferenza.

Il simulatore canonico (`gold_live.py --simulator`) legge un CSV di mercato
deterministico e fa l'inferenza bar-per-bar da solo. Qui si scrive SOLO mercato:
OHLCV + feature causali, nessuna colonna di predizione.

E' la distinzione che conta: iniettare probabilita' pre-calcolate nel frame OOS forza
la re-inferenza a saltare la calibrazione e produce over-trading (giugno, 451 trade).
Quel bootstrap non si fa. Qui il modello non e' mai coinvolto.

Il mese OOS di un run vive nel file del run SUCCESSIVO, che lo copre gia' con le stesse
feature causali calcolate dalla pipeline: nessun ricalcolo, nessuna deriva.

Uso: venv/bin/python scripts/build_mgc_oos_frames.py [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# Generico per asset (2026-07-29). Radice e sequenza erano cablate su gold_mgc: per
# sp500 o btc lo script avrebbe costruito i frame nel namespace sbagliato, in silenzio.
# La sequenza si deriva dai run che ESISTONO nella radice dell'asset, ordinati: non c'e'
# motivo di elencare a mano dei mesi che il filesystem gia' dichiara.
RUNS = ROOT / "storage/runs_gold_mgc"   # rimpiazzata da main() secondo --asset


def _runs_root(asset: str) -> Path:
    cfg = ROOT / "config/assets" / f"{asset}.json"
    if not cfg.exists():
        raise SystemExit(f"overlay asset inesistente: {cfg}")
    rr = (json.loads(cfg.read_text()).get("paths") or {}).get("runs_root")
    if not rr:
        raise SystemExit(f"{cfg.name} non dichiara paths.runs_root")
    root = ROOT / rr
    if not root.is_dir():
        raise SystemExit(f"radice run inesistente per '{asset}': {root} — l'asset non e' "
                         f"stato ancora allenato")
    return root


def _sequence(runs_root: Path) -> list[str]:
    seq = sorted(d.name for d in runs_root.iterdir()
                 if d.is_dir() and RUN_RE.match(d.name))
    if not seq:
        raise SystemExit(f"nessun run train_* in {runs_root}")
    return seq


RUN_RE = re.compile(r"^train_\d{8}_\d{6}$")
SEQUENCE: list[str] = []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="riscrive i frame gia' presenti")
    ap.add_argument("--train-id", default=None,
                    help="ricostruisce SOLO il frame di questo run (usato dal driver "
                         "prima di ogni OOS, per rompere l'anello di retroazione)")
    # Niente default (2026-08-12): con `default="gold_mgc"` un chiamante che
    # dimenticava --asset costruiva i frame di UN ALTRO asset nel namespace di
    # gold_mgc, in silenzio. E' successo alla fase 3 di btc: 9 mesi hanno scritto
    # frame in storage/runs_gold_mgc e poi il simulatore di btc e' morto perche'
    # il suo CSV non esisteva. L'asset si dichiara sempre.
    ap.add_argument("--asset", required=True,
                    help="asset di cui costruire i frame (determina la radice run)")
    args = ap.parse_args()

    global RUNS, SEQUENCE
    RUNS = _runs_root(args.asset)
    SEQUENCE = _sequence(RUNS)

    print(f"{'run':26}{'mese OOS':>10}{'righe':>9}{'da':>21}{'a':>21}")
    print("-" * 88)
    built = skipped = failed = 0

    pairs = list(zip(SEQUENCE, SEQUENCE[1:]))
    if args.train_id:
        pairs = [(a, b) for a, b in pairs if a == args.train_id]
        if not pairs:
            print(f"nessuna coppia per {args.train_id} — l'ultimo run non ha un successivo "
                  "che copra il suo mese OOS")
            return 0
    for tid, nxt in pairs:
        stamp = tid.split("_")[1]
        o0 = pd.Timestamp(f"{stamp[:4]}-{stamp[4:6]}-01", tz="UTC")
        o1 = o0 + pd.offsets.MonthBegin(1)
        out = RUNS / tid / "oos" / "gold_data_oos_upto_now.csv"

        if out.exists() and not args.force:
            print(f"{tid:26}{str(o0.date())[:7]:>10}   gia' presente, salto")
            skipped += 1
            continue

        src = RUNS / nxt / "2_features.csv"
        if not src.exists():
            print(f"{tid:26}{str(o0.date())[:7]:>10}   ERRORE: manca {src.name} di {nxt}")
            failed += 1
            continue

        df = pd.read_csv(src, low_memory=False)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp"]).sort_values("timestamp")
        m = (df["timestamp"] >= o0) & (df["timestamp"] < o1)
        oos = df[m].reset_index(drop=True)

        if oos.empty:
            print(f"{tid:26}{str(o0.date())[:7]:>10}   ERRORE: nessuna barra nel mese")
            failed += 1
            continue

        # nessuna colonna di inferenza deve finire nel frame di mercato
        leak = [c for c in oos.columns
                if c.startswith(("lstm_", "gbm_")) or c in {"is_event", "event_type",
                                                            "buy_signal", "sell_signal",
                                                            "signal", "signal_score"}]
        if leak:
            oos = oos.drop(columns=leak)

        # ── CANCELLO PURE-INPUT (2026-08-09) ─────────────────────────────────
        # Meta' gemella della correzione in gold_train.step_calculate_features
        # (mai correggere meta' di una divergenza): se 2_features porta colonne
        # di LABEL, lo step 2 non e' stato una funzione pura del raw — il frame
        # OOS erediterebbe stato del build precedente (e' la classe di difetto
        # della "colonna fantasma"). Errore duro, non si scarta in silenzio.
        _label_leak = sorted(set(oos.columns) & {
            "label", "label_numeric", "labeling_mode", "algorithm_used",
            "pivot_type_minmax", "pivot_within_N", "pivot_within_N_soft",
            "pivot_within_N_binary", "pivot_quality_tier", "pivot_time_bucket",
            "direction_class", "direction_buy", "direction_sell",
            "soft_swing_weight", "soft_swing_position", "sequence_id",
            "profit_percentage", "confidence_score"})
        if _label_leak:
            print(f"{tid:26}{str(o0.date())[:7]:>10}   ERRORE: {src} contaminato "
                  f"da colonne di label {_label_leak[:5]} — lo step features non "
                  f"e' puro, rigenerare 2_features prima dei frame")
            failed += 1
            continue

        print(f"{tid:26}{str(o0.date())[:7]:>10}{len(oos):>9,}"
              f"{str(oos['timestamp'].iloc[0]):>21}{str(oos['timestamp'].iloc[-1]):>21}"
              + (f"   [rimosse {len(leak)} col. di inferenza]" if leak else ""))

        if not args.dry_run:
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".csv.tmp")
            oos.to_csv(tmp, index=False)
            tmp.replace(out)
        built += 1

    print("-" * 88)
    print(f"costruiti {built}   saltati {skipped}   falliti {failed}")
    if SEQUENCE:
        print(f"\nNOTA: {SEQUENCE[-1]} non ha un run successivo che copra il suo mese OOS,")
        print("quindi resta fuori dal confronto per costruzione.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
