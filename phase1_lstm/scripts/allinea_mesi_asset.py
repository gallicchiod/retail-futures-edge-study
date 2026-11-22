"""Quali mesi possono avere ORO e ARGENTO, e quali hanno in comune?

    venv/bin/python scripts/allinea_mesi_asset.py [--applica]

Un mese richiede `training.fetch_days` giorni di storia prima della sua
end-date: il primo mese costruibile non e' l'inizio dei dati, e' l'inizio dei
dati piu' quella storia. I due asset hanno serie di lunghezza diversa, quindi
il periodo confrontabile e' l'intersezione.

Senza `--applica` stampa soltanto. Con `--applica` crea le run-dir mancanti nel
periodo comune (solo i grezzi) e segnala quelle da rimuovere perche' fuori.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

RADICE = Path(__file__).resolve().parent.parent
ASSET = ("gold_def2", "sil")


def _overlay(asset: str) -> dict:
    p = RADICE / "config" / "assets" / f"{asset}.json"
    if not p.exists():
        raise SystemExit(f"overlay assente: {p}")
    return json.loads(p.read_text())


def _giorni_storia() -> int:
    """`fetch_days` dal template di config: quanta storia pretende un run."""
    t = RADICE / "storage/runs/train_20260601_000000/config/global_config.json"
    return int((json.loads(t.read_text()).get("training") or {}).get("fetch_days", 120))


# Il training rifiuta un mese con meno di ~98.500 barre nella finestra di storia:
# e' la soglia che stampa lui stesso quando fallisce. Contare i GIORNI di
# calendario non basta — l'argento ha 4,5 mesi di dati radi all'inizio della
# serie, che sul calendario sembrano storia e per il training non lo sono.
BARRE_MINIME = 98_495


def mesi_possibili(asset: str, storia: int) -> list[str]:
    """Mesi che l'asset puo' costruire davvero, come `YYYY-MM-01`.

    Il criterio e' il numero di BARRE nella finestra di storia, non la sua
    ampiezza sul calendario.
    """
    o = _overlay(asset)
    csv = RADICE / (o.get("paths") or {})["data_csv"]
    if not csv.exists():
        raise SystemExit(f"serie assente: {csv}")
    ts = pd.to_datetime(pd.read_csv(csv, usecols=[0]).iloc[:, 0], utc=True, format="mixed")
    fine = ts.max().tz_localize(None).to_period("M").to_timestamp()
    buoni = []
    for m in pd.date_range(ts.min().tz_localize(None).to_period("M").to_timestamp(), fine, freq="MS"):
        a = pd.Timestamp(m, tz="UTC")
        if int(((ts >= a - pd.Timedelta(days=storia)) & (ts < a)).sum()) >= BARRE_MINIME:
            buoni.append(m.strftime("%Y-%m-%d"))
    return buoni


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--applica", action="store_true",
                    help="semina le run-dir mancanti nel periodo comune")
    a = ap.parse_args()

    storia = _giorni_storia()
    print(f"storia richiesta da ogni mese: {storia} giorni\n")
    possibili = {}
    for asset in ASSET:
        m = mesi_possibili(asset, storia)
        possibili[asset] = m
        print(f"{asset:10s} {len(m):3d} mesi possibili: {m[0][:7]} → {m[-1][:7]}")

    comuni = sorted(set(possibili[ASSET[0]]) & set(possibili[ASSET[1]]))
    print(f"\nPERIODO COMUNE: {len(comuni)} mesi — {comuni[0][:7]} → {comuni[-1][:7]}")

    for asset in ASSET:
        radice = RADICE / (_overlay(asset).get("paths") or {})["runs_root"]
        presenti = {d.name[6:12] for d in radice.glob("train_*") if (d / "1_raw.csv").exists()}
        attesi = {c.replace("-", "")[:6] for c in comuni}
        print(f"\n{asset}: {len(presenti)} mesi sul disco")
        if attesi - presenti:
            print(f"   da costruire ({len(attesi - presenti)}): {' '.join(sorted(attesi - presenti))}")
        if presenti - attesi:
            print(f"   fuori periodo ({len(presenti - attesi)}): {' '.join(sorted(presenti - attesi))}")

    if not a.applica:
        print("\n(solo lettura — usare --applica per seminare i mesi mancanti)")
        return 0

    for asset in ASSET:
        ids = [f"train_{c.replace('-', '')[:8]}_000000" for c in comuni]
        print(f"\n▶ semina {asset}: {len(ids)} mesi")
        r = subprocess.run([sys.executable, "scripts/build_gold_mgc_runs.py",
                            "--asset", asset, "--solo-grezzi", "--train-ids", *ids],
                           cwd=RADICE)
        if r.returncode != 0:
            print(f"   ❌ semina {asset} fallita")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
