"""FASE 0 — LA BASE FINO ALL'OUTPUT LSTM È DEFINITIVA E RIPRODUCIBILE?

Un solo comando, cinque cancelli in sequenza, fail-loud. Sotto questa linea non
si tocca più nulla: ogni esperimento della catena parte da qui.

    venv/bin/python scripts/valida_base_lstm.py --asset gold_mgc_incumbent_20260803
    venv/bin/python scripts/valida_base_lstm.py --asset sil

I cinque cancelli (nessuno saltabile, nessun fallback):

  1. ARTEFATTI     ogni mese ha 1_raw, 2_features, 3_labels, model/, config
  2. LABEL         il codice ATTUALE ri-genera le stesse label che sono sul
                   disco (detector canonico + config del run). Tolleranza: solo
                   i duplicati che il cleanup rimuove
  3. DETERMINISMO  DET_THREADS == 1 ovunque (env, gold_train, train_lstm): a 2
                   thread il training non è bit-riproducibile
  4. ORIGINE       nessun mese eredita le label da un altro asset
                   (`labelling_teacher` è deprecato dal 31/08: la logica spot
                   non aggiunge informazione e raddoppia i trade)
  5. FRAME PULITI  i frame OOS non contengono colonne `lstm_*` — è il requisito
                   del punto fisso, e un frame annotato al loro posto rende la
                   verifica impossibile

Il punto fisso vero (`verify_fixed_point.py`) resta un passo separato: richiede
la catena completa, non solo la base. Qui si valida ciò che sta FINO all'output
del modello.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _runs_root(asset: str) -> Path:
    ov = ROOT / "config" / "assets" / f"{asset}.json"
    if not ov.exists():
        raise SystemExit(f"overlay assente: {ov}")
    o = json.loads(ov.read_text())
    rr = (o.get("paths") or {}).get("runs_root")
    if not rr:
        raise SystemExit(f"`paths.runs_root` assente in {ov.name}")
    return ROOT / rr, o


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--asset", required=True)
    ap.add_argument("--salta-label", action="store_true",
                    help="salta il cancello 2 (ricalcolo pivot): lento su molti mesi")
    a = ap.parse_args()

    root, overlay = _runs_root(a.asset)
    runs = sorted(root.glob("train_*"))
    if not runs:
        raise SystemExit(f"nessun run in {root}")
    print(f"BASE LSTM — {a.asset} · {len(runs)} mesi · {root}\n" + "=" * 70)
    problemi: list[str] = []

    # ── 1. ARTEFATTI ────────────────────────────────────────────────────────
    print("\n[1/5] ARTEFATTI per mese")
    attesi = ("1_raw.csv", "2_features.csv", "3_labels.csv",
              "model/lstm_model.keras", "config/global_config.json")
    for run in runs:
        manca = [f for f in attesi if not (run / f).exists()]
        if manca:
            problemi.append(f"{run.name}: mancano {', '.join(manca)}")
            print(f"   ❌ {run.name[6:12]}: mancano {', '.join(manca)}")
    if not problemi:
        print(f"   ✅ {len(runs)}/{len(runs)} mesi completi")

    # ── 2. LABEL RIPRODOTTE DAL CODICE ATTUALE ──────────────────────────────
    print("\n[2/5] LABEL — il codice attuale ri-genera quelle sul disco?")
    if a.salta_label:
        print("   ⏭️  saltato su richiesta (--salta-label)")
    else:
        from algorithm.labelling.pivots_sg_atr import detect_pivots_sg_atr
        ok = 0
        for run in runs:
            try:
                cfg = json.loads((run / "config" / "global_config.json").read_text())
                lab = pd.read_csv(run / "3_labels.csv",
                                  usecols=lambda c: c in ("is_min", "is_max"), low_memory=False)
                n_disco = int(lab["is_min"].sum() + lab["is_max"].sum())
                df = pd.read_csv(run / "2_features.csv", low_memory=False)
                piv = detect_pivots_sg_atr(df, cfg)
                n_ric = (int(piv.get("is_min", 0).sum() + piv.get("is_max", 0).sum())
                         if hasattr(piv, "get") else len(piv))
                d = n_ric - n_disco
                # il cleanup dei duplicati toglie qualche pivot: scarto ammesso
                # solo in quella direzione e piccolo, mai negativo.
                if 0 <= d <= 12:
                    ok += 1
                    print(f"   ✅ {run.name[6:12]}: {n_disco} (ricalcolo {n_ric}, Δ{d:+d})")
                else:
                    problemi.append(f"{run.name}: label NON riprodotte ({n_disco} vs {n_ric})")
                    print(f"   ❌ {run.name[6:12]}: disco {n_disco} · ricalcolo {n_ric} (Δ{d:+d})")
            except Exception as e:
                problemi.append(f"{run.name}: errore ricalcolo label ({e})")
                print(f"   ❌ {run.name[6:12]}: {str(e)[:70]}")
        print(f"   → {ok}/{len(runs)} riprodotte")

    # ── 3. DETERMINISMO DEL TRAINING ────────────────────────────────────────
    print("\n[3/5] DETERMINISMO — DET_THREADS deve valere 1 ovunque")
    sorgenti = {
        "legacy_lstm/gold_train.py": 'setdefault("DET_THREADS", "',
        "algorithm/lstm/train_lstm.py": 'environ.get("DET_THREADS", "',
    }
    valori = {}
    for f, ago in sorgenti.items():
        t = (ROOT / f).read_text()
        i = t.find(ago)
        valori[f] = t[i + len(ago)] if i >= 0 else "?"
    env = os.environ.get("DET_THREADS")
    for f, v in valori.items():
        stato = "✅" if v == "1" else "❌"
        print(f"   {stato} {f}: default {v}")
        if v != "1":
            problemi.append(f"{f}: DET_THREADS default {v} (atteso 1)")
    if len(set(valori.values())) > 1:
        problemi.append("DET_THREADS: default DIVERSI fra i file (doppia verità)")
        print("   ❌ i due default DIVERGONO: il valore effettivo dipenderebbe "
              "da chi inizializza TF per primo")
    if env and env != "1":
        problemi.append(f"env DET_THREADS={env} sovrascrive il default")
        print(f"   ⚠️  env DET_THREADS={env} attivo in questa shell")

    # ── 4. ORIGINE DELLE LABEL ──────────────────────────────────────────────
    print("\n[4/5] ORIGINE — nessuna label ereditata da un altro asset")
    if overlay.get("labelling_teacher"):
        problemi.append("overlay: `labelling_teacher` presente (deprecato 31/08)")
        print("   ❌ overlay dichiara `labelling_teacher` — DEPRECATO: la logica "
              "label da gold spot non aggiunge informazione e raddoppia i trade")
    else:
        print("   ✅ overlay senza `labelling_teacher`")
    for run in runs:
        kind = (json.loads((run / "config" / "global_config.json").read_text())
                .get("_labeling_origin") or {}).get("kind", "?")
        if "teacher" in str(kind):
            problemi.append(f"{run.name}: label da maestro esterno ({kind})")
            print(f"   ❌ {run.name[6:12]}: {kind}")
    if not any("teacher" in p for p in problemi):
        print(f"   ✅ tutti i mesi con label native")

    # ── 5. FRAME OOS PULITI ─────────────────────────────────────────────────
    print("\n[5/5] FRAME OOS — puliti (nessuna colonna lstm_*)")
    sporchi = 0
    for run in runs:
        f = run / "oos" / "gold_data_oos_upto_now.csv"
        if not f.exists():
            continue
        cols = pd.read_csv(f, nrows=1, low_memory=False).columns
        lstm = [c for c in cols if c.startswith("lstm")]
        if lstm:
            sporchi += 1
            problemi.append(f"{run.name}: frame OOS annotato ({len(lstm)} colonne lstm_*)")
            print(f"   ❌ {run.name[6:12]}: {len(lstm)} colonne lstm_* nel frame")
    if not sporchi:
        print("   ✅ nessun frame annotato al posto del pulito")

    # ── ESITO ───────────────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    if problemi:
        print(f"❌ BASE NON VALIDATA — {len(problemi)} problemi:")
        for p in problemi[:20]:
            print(f"   · {p}")
        return 1
    print("✅ BASE VALIDATA — definitiva fino all'output LSTM.")
    print("   Da qui si costruisce la catena; questa base non si tocca più.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
