"""Riporta al solo grezzo i mesi NON iniziati. Non tocca il lavoro fatto.

    venv/bin/python scripts/ripulisci_run_incompleti.py --asset <A> [--applica]

Nato da un errore vero (02/09/2026): una pulizia a mano considerava «incompleto»
un mese senza `3_labels.csv`. Sei mesi avevano finito lo sweep — quattro ore e
mezza di calcolo — e le label si scrivono DOPO: sono stati cancellati.

Qui il lavoro fatto e' definito per intero, non per l'ultimo file della catena:

    lavoro fatto = label_sweep/result.json  OPPURE  3_labels.csv

Un mese che ha uno dei due non viene toccato, mai. Senza `--applica` stampa e
basta.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
LAVORO_FATTO = ("label_sweep/result.json", "3_labels.csv")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--asset", required=True)
    ap.add_argument("--applica", action="store_true")
    a = ap.parse_args()

    ov = RADICE / "config" / "assets" / f"{a.asset}.json"
    if not ov.exists():
        raise SystemExit(f"overlay assente: {ov}")
    radice = RADICE / (json.loads(ov.read_text()).get("paths") or {})["runs_root"]

    protetti, da_ripulire = [], []
    for d in sorted(radice.glob("train_*")):
        if any((d / f).exists() for f in LAVORO_FATTO):
            protetti.append(d)
        elif [x for x in d.iterdir() if x.name != "1_raw.csv"]:
            da_ripulire.append(d)

    print(f"{a.asset}: {len(protetti)} mesi con lavoro fatto (INTOCCABILI) · "
          f"{len(da_ripulire)} da riportare al grezzo")
    for d in protetti:
        quali = [f for f in LAVORO_FATTO if (d / f).exists()]
        print(f"   🔒 {d.name[6:12]}: {', '.join(quali)}")
    for d in da_ripulire:
        print(f"   ↺  {d.name[6:12]}: {len([x for x in d.iterdir() if x.name != '1_raw.csv'])} artefatti")

    if not a.applica:
        print("\n(solo lettura — usare --applica per eseguire)")
        return 0
    for d in da_ripulire:
        for x in d.iterdir():
            if x.name != "1_raw.csv":
                shutil.rmtree(x) if x.is_dir() else x.unlink()
    print(f"\n✅ {len(da_ripulire)} mesi riportati al grezzo · {len(protetti)} intatti")
    return 0


if __name__ == "__main__":
    sys.exit(main())
