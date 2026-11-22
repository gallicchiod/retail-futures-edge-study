#!/usr/bin/env python
"""Cancello sull'artefatto delle soglie orchestrator: provenienza e punto fisso.

PERCHE' (2026-07-28). `freeze_orchestrator_thresholds.py` ha due rami:

  * `is_events_bootstrap` — il frame OOS non ha ancora le probabilita', quindi la
    popolazione arriva dagli eventi IS. Serve solo a rompere la circolarita'
    (il simulatore non parte senza soglie, le soglie non esistono senza un OOS).
  * `oos_frame` — la popolazione e' quella del frame OOS del mese, cioe' la
    semantica "full-month OOS-self" con cui e' stato prodotto il certificato gold
    (verificato: tutti e 13 i run in `storage/runs/` hanno
    `provenance.source_frame` sul frame OOS).

Un run misurato con soglie di bootstrap NON e' confrontabile col certificato: i
gate sono calibrati su una popolazione IS, distribuita diversamente. Questo
script rende quella differenza un errore duro invece di una riga di log.

Il punto fisso: le probabilita' che il simulatore deposita nel frame dipendono
solo da modello e frame, non dalle soglie. Quindi, ricostruito il frame pulito,
il secondo passaggio del simulatore riproduce le stesse probabilita' del primo e
un terzo freeze deve dare soglie BIT-IDENTICHE al secondo. Se non le da', il
processo non e' convergente e il numero del mese non e' riproducibile.

Uso:
    # dopo il freeze post-OOS: la provenienza deve essere quella certificata
    check_orchestrator_thresholds.py --runs-root storage/runs_gold_mgc \\
        --train-id train_20251001_000000 --expect-source oos_frame \\
        --snapshot storage/runs_gold_mgc/train_20251001_000000/calibration/.thr_pass2.json

    # dopo il secondo OOS: le soglie devono essere immutate
    check_orchestrator_thresholds.py --runs-root storage/runs_gold_mgc \\
        --train-id train_20251001_000000 --expect-source oos_frame \\
        --compare storage/runs_gold_mgc/train_20251001_000000/calibration/.thr_pass2.json

Esce != 0 a ogni violazione. Nessun fallback silenzioso.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ARTIFACT = "calibration/orchestrator_thresholds.json"
TOL = 1e-12


def _load(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"❌ artefatto soglie assente: {path}")
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"❌ artefatto soglie illeggibile ({path}): {exc}") from exc


def _confs(payload: dict) -> dict:
    """Estrae i soli campi che definiscono il comportamento dei gate."""
    out = {}
    for k in ("buy_conf", "sell_conf", "quantile"):
        v = payload.get(k)
        if v is None:
            raise SystemExit(f"❌ artefatto soglie senza campo '{k}' — schema inatteso")
        out[k] = float(v)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs-root", required=True,
                    help="radice dei run, es. storage/runs_gold_mgc")
    ap.add_argument("--train-id", required=True)
    ap.add_argument("--expect-source", choices=("oos_frame", "is_events_bootstrap"),
                    default=None,
                    help="provenienza richiesta della popolazione (provenance."
                         "population_source). La semantica certificata e' oos_frame.")
    ap.add_argument("--snapshot", default=None,
                    help="scrive buy_conf/sell_conf/quantile correnti in questo file")
    ap.add_argument("--compare", default=None,
                    help="confronta con uno snapshot precedente: qualunque scarto "
                         f"oltre {TOL:g} e' un errore duro (punto fisso non raggiunto)")
    args = ap.parse_args()

    path = Path(args.runs_root) / args.train_id / ARTIFACT
    payload = _load(path)
    cur = _confs(payload)
    prov = payload.get("provenance") or {}
    src = prov.get("population_source")
    pop = payload.get("population") or {}

    print(f"  soglie {args.train_id}: buy={cur['buy_conf']:.10f} "
          f"sell={cur['sell_conf']:.10f} q={cur['quantile']:g} "
          f"pop={pop.get('n_buy')}/{pop.get('n_sell')} source={src}")

    if args.expect_source:
        # Gli artefatti gold sono stati congelati prima che il campo esistesse
        # (2026-07-15): li' la provenienza si legge da source_frame. Per i run
        # nuovi il campo c'e' sempre, e la sua assenza e' essa stessa un difetto.
        if src is None:
            print(f"  ❌ provenance.population_source assente: artefatto prodotto da "
                  f"una versione precedente del freeze — rigenerarlo")
            return 1
        if src != args.expect_source:
            print(f"  ❌ provenienza '{src}', attesa '{args.expect_source}'. "
                  f"Con '{args.expect_source}'=oos_frame i gate sono calibrati sulla "
                  f"popolazione del frame OOS del mese, come il certificato gold; "
                  f"col bootstrap IS il mese NON e' confrontabile.")
            return 1

    if args.compare:
        prev = _confs(_load(Path(args.compare)))
        drift = {k: (prev[k], cur[k]) for k in cur if abs(cur[k] - prev[k]) > TOL}
        if drift:
            print(f"  ❌ punto fisso NON raggiunto: le soglie sono cambiate fra i due "
                  f"passaggi del simulatore")
            for k, (a, b) in drift.items():
                print(f"       {k}: {a!r} → {b!r}  (Δ={b - a:+.3e})")
            return 1
        print(f"  ✓  punto fisso: soglie identiche a {Path(args.compare).name}")

    if args.snapshot:
        snap = Path(args.snapshot)
        snap.parent.mkdir(parents=True, exist_ok=True)
        tmp = snap.with_suffix(snap.suffix + ".tmp")
        tmp.write_text(json.dumps(cur, indent=2))
        tmp.replace(snap)

    return 0


if __name__ == "__main__":
    sys.exit(main())
