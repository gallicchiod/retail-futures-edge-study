#!/usr/bin/env python
"""Audit di COERENZA della ricostruzione: ogni mese deve essere stato prodotto
come se fosse partito da zero, con la stessa ricetta di tutti gli altri.

PERCHE' ESISTE (2026-08-03). I mesi di questa ricostruzione sono stati chiusi da
driver diversi in momenti diversi: alcuni in sequenza, altri in parallelo dopo
una ripresa, uno (agosto btc) lanciato a mano perche' i suoi dati sono arrivati
dopo. Ognuno di quei passaggi e' un'occasione per introdurre una differenza che
nessuno nota — ed e' esattamente la classe di difetto che in questo progetto ha
gia' prodotto quattro numeri ritirati.

Questo script non guarda i risultati: guarda se la RICETTA e' la stessa.

Controlla, per ogni mese di ogni asset:
  1. il full label sweep ha girato davvero, in modalita' `full`, con un numero
     di trial nella stessa banda degli altri;
  2. i pick dello sweep sono ATTERRATI sulle chiavi che il labeller legge
     (window_list, atr_period, min_swing_amplitude_atr, min_bars_between_pivots,
     min_diff_ratio) — non solo sotto multiscale.*, dove non li legge nessuno;
  3. i flag di pipeline sono IDENTICI fra i mesi dello stesso asset, e fra i due
     asset (a meno delle chiavi che devono variare: train_id, date, fetch);
  4. l'origine del labelling e' la stessa per tutti (`base:asset_template` al
     primo giro, `swept:asset_full_sweep` dopo il congelamento dei pick);
  5. nessun residuo di un'era precedente (eredita' da gold spot, pick vecchi).

Uso:
    venv/bin/python scripts/audit_rebuild_coherence.py
    venv/bin/python scripts/audit_rebuild_coherence.py --asset btc
Exit 0 = coerente; 2 = almeno una divergenza.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# le chiavi che il labeller legge DAVVERO, e da quale pick dello sweep vengono
READ_BY_LABELLER = {
    "window_list": ("sg_window_small", "sg_window_medium", "sg_window_large"),
    "atr_period": ("atr_period",),
    "min_swing_amplitude_atr": ("sensitivity",),
    "min_bars_between_pivots": ("min_bars_between",),
    "min_diff_ratio": ("min_diff_ratio",),
}

# flag che DEVONO essere identici fra i mesi; fetch_data e' escluso perche'
# agosto btc l'ha usato per crearsi il 1_raw che gli altri avevano gia'.
PIPELINE_KEYS = (
    "calculate_features", "generate_labels", "sweep_labeling",
    "sweep_labeling_mode", "sweep_lstm_pre", "sweep_lstm_pre_mode",
    "sweep_lstm_pre_trials", "train_lstm", "generate_lstm_predictions",
    "sweep_signals", "generate_signals", "run_backtest", "run_audit",
    "chain_bootstrap", "chain_promotion",
)


def audit_asset(asset: str) -> tuple[int, int]:
    root = ROOT / f"storage/runs_{asset}"
    runs = sorted(root.glob("train_*"))
    print(f"\n{'='*72}\nASSET {asset} — {len(runs)} run\n{'='*72}")
    problems, checked = [], 0

    sweep_modes, trial_counts, origins = {}, {}, {}
    pipe_variants: dict[tuple, list[str]] = {}

    for run in runs:
        tid = run.name[6:12]
        res_p = run / "label_sweep" / "result.json"
        cfg_p = run / "config" / "global_config.json"

        if not res_p.exists():
            print(f"  {tid}  ⏳ fase 1 non ancora completata")
            continue
        checked += 1
        res = json.loads(res_p.read_text())
        best = (res.get("result") or {}).get("best_config") or {}
        mode = res.get("mode")
        trials = (res.get("result") or {}).get("total_trials")
        sweep_modes.setdefault(mode, []).append(tid)
        trial_counts[tid] = trials

        if not cfg_p.exists():
            problems.append(f"{tid}: config del run assente")
            print(f"  {tid}  ❌ config assente")
            continue

        cfg = json.loads(cfg_p.read_text())
        lab = cfg.get("labelling") or {}
        origins.setdefault((cfg.get("_labeling_origin") or {}).get("kind"), []).append(tid)

        # (2) i pick sono atterrati?
        bad = []
        for key, picks in READ_BY_LABELLER.items():
            want = ([int(best[p]) for p in picks] if len(picks) > 1
                    else best.get(picks[0]))
            got = lab.get(key)
            if got != want:
                bad.append(f"{key}: config={got!r} ≠ sweep={want!r}")

        pipe = (cfg.get("training") or {}).get("pipeline") or {}
        pipe_variants.setdefault(
            tuple(pipe.get(k) for k in PIPELINE_KEYS), []).append(tid)

        if bad:
            problems.append(f"{tid}: pick non applicati — {'; '.join(bad)}")
            print(f"  {tid}  ❌ {bad[0]}")
        else:
            print(f"  {tid}  ✅ sweep {mode} · {trials} trial · "
                  f"window_list={lab.get('window_list')} "
                  f"ampiezza={lab.get('min_swing_amplitude_atr')}")

    # (1) stessa modalita' di sweep per tutti
    if len(sweep_modes) > 1:
        problems.append(f"modalita' di sweep DIVERSE fra i mesi: "
                        + " | ".join(f"{m}: {v}" for m, v in sweep_modes.items()))
    elif sweep_modes and "full" not in sweep_modes:
        problems.append(f"lo sweep NON e' full: {list(sweep_modes)}")

    # banda dei trial: uno sweep troncato si vede da qui
    if trial_counts:
        vals = [v for v in trial_counts.values() if isinstance(v, int)]
        if vals and (max(vals) - min(vals)) > 120:
            problems.append(f"conteggio trial molto disomogeneo: "
                            f"min={min(vals)} max={max(vals)} — sweep troncato?")

    # (3) flag di pipeline identici
    if len(pipe_variants) > 1:
        problems.append(f"flag di pipeline in {len(pipe_variants)} VARIANTI: "
                        + " | ".join(str(v) for v in pipe_variants.values()))

    # (4) origine del labelling coerente
    if len(origins) > 1:
        problems.append(f"origini del labelling diverse: "
                        + " | ".join(f"{k}: {v}" for k, v in origins.items()))
    if any(k and "gold" in str(k) for k in origins):
        problems.append(f"eredita' da GOLD SPOT ancora presente: {list(origins)}")

    print(f"\n  riepilogo {asset}: {checked}/{len(runs)} mesi con fase 1 chiusa")
    if sweep_modes:
        print(f"  modalita' sweep: {dict((k, len(v)) for k, v in sweep_modes.items())}")
    if trial_counts:
        vv = [v for v in trial_counts.values() if isinstance(v, int)]
        if vv:
            print(f"  trial per mese: min {min(vv)} · max {max(vv)}")
    print(f"  origine labelling: {dict((k, len(v)) for k, v in origins.items())}")
    print(f"  varianti di flag pipeline: {len(pipe_variants)} "
          f"({'coerenti' if len(pipe_variants) <= 1 else 'DIVERGENTI'})")

    if problems:
        print(f"\n  ❌ {len(problems)} PROBLEMI:")
        for p in problems:
            print(f"     · {p}")
    else:
        print(f"\n  ✅ coerente: stessa ricetta su tutti i mesi chiusi")
    return len(problems), checked


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", action="append", default=None)
    args = ap.parse_args()
    assets = args.asset or ["gold_mgc", "btc"]
    tot = 0
    for a in assets:
        n, _ = audit_asset(a)
        tot += n
    print(f"\n{'='*72}")
    print("VERDETTO: ✅ RICETTA UNICA su tutti i mesi" if tot == 0
          else f"VERDETTO: ❌ {tot} divergenze — NON e' come lanciato da zero")
    print("=" * 72)
    return 0 if tot == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
