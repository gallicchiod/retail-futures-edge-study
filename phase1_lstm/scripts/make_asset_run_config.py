#!/usr/bin/env python
"""Genera il config di UN mese per un asset, coi pick del suo label sweep.

RISCRITTO 2026-08-03. Prima questo script ereditava il blocco `labelling` dal
run GOLD SPOT dello stesso mese, e senza quel run si rifiutava di partire.
Gold spot e' **deprecato**: gold_mgc e' la base di riferimento. L'eredita' non
ha piu' un sorgente ne' un senso, quindi e' stata rimossa.

Da dove vengono ora i parametri di labelling:

  1. il blocco `labelling` del config BASE (`--base`), che e' il punto di
     partenza comune a tutti i mesi;
  2. sovrascritto dai **pick del full sweep di QUESTO asset per QUESTO mese**
     (`config/assets/label_picks/<asset>.json`), quando esistono.

Il punto 2 e' cio' che rende le label tarate sull'asset invece che su un altro
strumento. Se i pick non ci sono ancora (primo giro, prima che il sweep abbia
girato) si usa la base e lo si dichiara in `_labeling_origin`.

DOVE ATTERRANO I PICK — corretto il 2026-08-03.
Lo sweep cerca 7 parametri, ma la versione precedente ne scriveva 4 sotto
`labelling.multiscale.*`, che **nessun labeller legge**. Verificato sul codice:

    algorithm/labelling/pivots_sg_atr   → labelling.window_list,
                                           labelling.atr_period,
                                           labelling.min_diff_ratio
    algorithm/labelling/labelling_manager → labelling.min_bars_between_pivots,
                                           labelling.min_swing_amplitude_atr

Prova che erano inerti: `labelling.window_list` valeva `[20, 40, 60, 80]`
identico in tutti e 27 i run, mentre `multiscale.sg_windows` aveva 7 valori
distinti su gold_mgc e 13 su btc; e `min_swing_amplitude_atr` su btc portava
gli stessi 6 valori di gold spot mentre `multiscale.sensitivity` ne aveva 8.
Le tre finestre dello sweep ora compongono `window_list`, e `sensitivity`
scrive `min_swing_amplitude_atr`. Le chiavi `multiscale.*` restano scritte
come RECORD (sono quelle col nome dello sweep), ma non sono piu' le sole.

Uso:
    venv/bin/python scripts/make_asset_run_config.py --asset gold_mgc \\
        --train-id train_20251001_000000 \\
        --base config/runs/research/gold_mgc_prod_full.json \\
        --out config/runs/research/_generated/gold_mgc_full_train_20251001_000000.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 2026-08-08 — la mappa e' stata SPOSTATA in `algorithm/labelling/label_picks.py`.
# Motivo: viveva qui, dentro uno script non importabile, e chi doveva applicare
# gli stessi pick se li riscriveva a mano. Il valutatore dello sweep lo faceva, e
# la sua copia era divergente (`strict_alternation` dal config root invece che da
# quello del run): stessi parametri, 248 pivot contro i 196 della produzione.
# Qui restano i nomi ri-esportati perche' `verify_mgc_vs_gold.py` e `gold_train.py`
# li importano da questo modulo.
from algorithm.labelling.label_picks import (  # noqa: E402
    PICK_MAP, WINDOW_KEYS, apply_picks, load_label_picks,
)

__all__ = ["PICK_MAP", "WINDOW_KEYS", "apply_picks", "load_label_picks", "main"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--asset", required=True)
    ap.add_argument("--train-id", required=True)
    ap.add_argument("--base", required=True, help="config di ricerca di partenza")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    base_path = Path(args.base)
    if not base_path.exists():
        print(f"❌ config base assente: {base_path}")
        return 1

    cfg = json.loads(base_path.read_text())
    if not isinstance(cfg.get("labelling"), dict) or not cfg["labelling"]:
        print(f"❌ il config base non dichiara un blocco 'labelling': {base_path}")
        return 1

    # SERIE-LABEL GENERICA (28/08/2026, mandato utente): se l'overlay dichiara
    # `labelling_data.source_csv`, lo STEP SWEEP-LABEL del run misura i
    # parametri su QUELLA serie (frame featurizzato costruito nello step);
    # la detection resta sul prezzo NATIVO (il braccio A-forte — detection
    # sulla serie esterna — e' KILL misurato, mai in produzione). Assente =
    # barre native dell'asset, nessun default silenzioso. Sostituisce per i
    # run FUTURI il meccanismo `labelling_teacher` (eredita dai run del
    # maestro): quel sistema e' morto a train_20260701 e i suoi run non
    # crescono piu'. `labelling_teacher` resta letto per provenance/replays.
    overlay_p = ROOT / "config" / "assets" / f"{args.asset}.json"
    _overlay = json.loads(overlay_p.read_text()) if overlay_p.exists() else {}
    lab_data = _overlay.get("labelling_data")
    if lab_data:
        src = str(lab_data.get("source_csv") or "")
        if not src or not (ROOT / src).exists():
            print(f"❌ labelling_data.source_csv assente o inesistente: {src!r}")
            return 1

    # MAESTRO ESTERNO (braccio A, 2026-08-14) — ⛔ DEPRECATO il 2026-08-31.
    #
    # Se l'overlay dichiara `labelling_teacher`, il blocco `labelling` si eredita
    # VERBATIM dal run del maestro dello stesso mese. Il verdetto storico lo
    # dichiarava NECESSARIO («grezzo +6 contro −6 native»), ma quel confronto era
    # un P&L calcolato con l'ingresso look-ahead scoperto il 31/08 — che regala
    # ~0,020% per trade e quindi premia la variante che fa PIÙ trade. La variante
    # maestro ne fa il doppio (1533 contro 746): sembrava migliore perché
    # incassava il doppio del sussidio.
    #
    # Rimisurato con metriche indipendenti dall'esecuzione (movimento e
    # escursione dopo il segnale, 30 min, ingresso causale):
    #     NATIVE  : 1,694x il caso · favorevole 0,2670% · margine 35,1x i costi
    #     MAESTRO : 1,492x il caso · favorevole 0,2487% · margine 32,7x i costi
    # La native vince su OGNI metrica con METÀ dei trade. La logica del maestro
    # non aggiunge informazione: raddoppia le operazioni e con esse i costi.
    #
    # Resta leggibile per riprodurre le catene storiche (`_def`, `_ens`, `labAw`),
    # NON va usata per catene nuove. Base nativa di riferimento:
    # `storage/runs_gold_mgc_incumbent_20260803` (label `swept:asset_full_sweep`,
    # 1 thread deterministico, riprodotta dal codice attuale 14/14 il 31/08).
    teacher = _overlay.get("labelling_teacher")
    if teacher:
        print("  ⚠️  labelling_teacher DEPRECATO (31/08/2026): la logica label da "
              "gold spot non aggiunge informazione e raddoppia i trade — vedi il "
              "commento in questo file. Ammesso solo per riprodurre catene storiche.")
    if teacher:
        t_root = ROOT / teacher["inherit_labelling_from_runs_root"]
        t_cfg_p = t_root / args.train_id / "config" / "global_config.json"
        tail_da = None
        if not t_cfg_p.exists():
            # CODA DICHIARATA (prereg braccio A §4.2): il mese oltre la fine
            # del sistema maestro (es. train_20260801, spot fermo a 202607)
            # eredita i parametri dall'ULTIMO run maestro disponibile. Le sue
            # label alimentano solo il suo modello, nessun certificato le
            # consuma. Origine tracciata, mai un default muto.
            prima = sorted(
                d for d in t_root.glob("train_*")
                if d.name < args.train_id
                and (d / "config" / "global_config.json").exists())
            if not prima:
                print(f"❌ nessun run maestro disponibile ≤ {args.train_id} "
                      f"sotto {t_root}")
                return 1
            tail_da = prima[-1].name
            t_cfg_p = prima[-1] / "config" / "global_config.json"
            print(f"  ⚠️  {args.train_id}: maestro dello stesso mese assente — "
                  f"coda dichiarata, parametri da {tail_da}")
        t_lab = json.loads(t_cfg_p.read_text()).get("labelling")
        if not isinstance(t_lab, dict) or not t_lab:
            print(f"❌ blocco labelling assente nel maestro: {t_cfg_p}")
            return 1
        cfg["labelling"] = t_lab
        # Versione FORTE: detection sulla serie maestro (teacher_ohlc_csv).
        # Versione DEBOLE (params_only, 15/08 — replica fedele dell'incidente
        # +36, prereg label-teacher §4-bis): SOLO i parametri del maestro,
        # detection sul prezzo nativo — l'overlay omette teacher_ohlc_csv.
        params_only = "teacher_ohlc_csv" not in teacher
        if not params_only:
            cfg["labelling"]["teacher_ohlc_csv"] = teacher["teacher_ohlc_csv"]
            if tail_da:
                # mese di CODA: scopertura del maestro oltre la fine della
                # sua serie, dichiarata (prereg braccio A §4.2) — soglia 20%
                cfg["labelling"]["teacher_max_missing"] = 0.20
        etichetta = teacher.get("kind_label", "gold_spot_run")
        base_kind = (f"teacher:{etichetta}:params_only" if params_only
                     else f"teacher:{etichetta}")
        cfg["_labeling_origin"] = {
            "kind": (base_kind + ":tail_inherited" if tail_da else base_kind),
            "source": str(t_cfg_p.relative_to(ROOT)),
            "teacher_ohlc_csv": teacher.get("teacher_ohlc_csv"),
            "train_id": args.train_id,
            "asset": args.asset,
            "resolved_at": datetime.now(timezone.utc).isoformat(),
            "note": ("Braccio A (prereg label-teacher 13/08 §2): blocco "
                     "`labelling` VERBATIM dal run gold spot del mese "
                     "(parametri sweppati sul maestro dal suo sistema) + "
                     "detection sulla serie maestro. Feature ed esecuzione "
                     "restano native MGC."),
        }
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(json.dumps(cfg, indent=2))
        tmp.replace(out)
        print(f"  {args.train_id}: labelling dal MAESTRO {t_cfg_p.parent.parent.name} "
              f"({len(t_lab)} chiavi) — "
              + ("SOLO parametri, detection nativa" if params_only
                 else "detection sulla serie maestro"))
        return 0

    picks_all = load_label_picks(args.asset)
    pick = (picks_all.get(args.train_id) or {})
    applied = apply_picks(cfg, pick) if pick else {}

    cfg["_labeling_origin"] = {
        "kind": "swept:asset_full_sweep" if pick else "base:asset_template",
        "source": str(base_path.resolve().relative_to(ROOT))
                  if base_path.resolve().is_relative_to(ROOT) else str(base_path),
        "train_id": args.train_id,
        "asset": args.asset,
        "resolved_at": datetime.now(timezone.utc).isoformat(),
        "note": (
            "Pick del FULL SWEEP di questo asset per questo mese, sopra il blocco "
            "`labelling` del config base. Gold spot NON e' piu' una sorgente: e' "
            "deprecato (2026-08-03)."
            if pick else
            "Nessun pick ancora disponibile per questo mese: si usa il blocco "
            "`labelling` del config base. Il full sweep girera' dentro la "
            "pipeline e i pick andranno congelati con freeze_label_picks.py."
        ),
    }
    if pick:
        cfg["_labeling_origin"]["picks_file"] = \
            f"config/assets/label_picks/{args.asset}.json"
        cfg["_labeling_origin"]["picks_applied"] = applied
        cfg["_labeling_origin"]["picks_provenance"] = pick.get("_provenance")

    # SERIE-LABEL GENERICA (28/08): chiavi scalari nel blocco labelling → entrano
    # nel fingerprint. Lo step sweep-label del run misurera' i parametri sul
    # frame costruito da questa serie; la detection resta nativa.
    if lab_data:
        cfg["labelling"]["sweep_source_csv"] = str(lab_data["source_csv"])
        cfg["labelling"]["sweep_source_min_coverage"] = \
            float(lab_data.get("min_coverage", 0.80))
        cfg["_labeling_origin"]["kind"] += ":sweep_on_source"
        cfg["_labeling_origin"]["sweep_source_csv"] = str(lab_data["source_csv"])
        cfg["_labeling_origin"]["note"] += (
            " | SWEEP SU SERIE-LABEL dichiarata (labelling_data.source_csv): i "
            "parametri si misurano sul frame della serie dichiarata, la "
            "detection resta sul prezzo nativo (A-forte = KILL, mai detection "
            "sulla serie esterna).")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(cfg, indent=2))
    tmp.replace(out)

    if pick:
        print(f"  {args.train_id}: {len(applied)} chiavi di labelling dai pick "
              f"dello sweep di {args.asset}")
        for k, v in sorted(applied.items()):
            print(f"     {k} = {v!r}")
    else:
        print(f"  {args.train_id}: labelling dal config base "
              f"(nessun pick ancora congelato per questo mese)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
