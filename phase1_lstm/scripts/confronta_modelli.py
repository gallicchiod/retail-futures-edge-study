"""Due (o piu') modelli sono lo STESSO modello? Confronto sui pesi, non sul file.

    venv/bin/python scripts/confronta_modelli.py A.keras B.keras C.keras

PERCHE' NON L'HASH DEL FILE: un `.keras` e' un archivio zip che contiene
`metadata.json` con l'ora di salvataggio e un `.h5` con metadati propri. Due
modelli *identici* salvati in momenti diversi hanno sha256 diversi — un cancello
che confronta i file dichiara «non deterministico» qualunque cosa accada.

PERCHE' PIU' DI DUE MODELLI: la non-riproducibilita' che ha morso questo
progetto aveva **due soli esiti alternati**, quindi due esecuzioni a caso
coincidevano una volta su due. Un cancello su una coppia sola ha il 50% di
assolvere un training rotto. Da qui in poi: almeno tre.
"""
from __future__ import annotations

import argparse
import io
import sys
import zipfile
from pathlib import Path

import h5py
import numpy as np


def leggi_pesi(percorso: Path) -> dict:
    """Estrae i tensori di un modello `.keras`.

    Args:
        percorso: file `.keras` da leggere.

    Returns:
        Mappa nome-tensore -> array.

    Raises:
        SystemExit: se il file non esiste o non e' leggibile.
    """
    if not percorso.exists():
        raise SystemExit(f"modello assente: {percorso}")
    try:
        z = zipfile.ZipFile(percorso)
        pesi: dict = {}
        with h5py.File(io.BytesIO(z.read("model.weights.h5")), "r") as f:
            def visita(nome, oggetto):
                if isinstance(oggetto, h5py.Dataset):
                    pesi[nome] = np.array(oggetto)
            f.visititems(visita)
        return pesi
    except Exception as e:
        raise SystemExit(f"modello illeggibile {percorso}: {e}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modelli", nargs="+", type=Path)
    ap.add_argument("--tolleranza", type=float, default=0.0,
                    help="scarto massimo ammesso (default 0: identita' esatta)")
    a = ap.parse_args()
    if len(a.modelli) < 2:
        raise SystemExit("servono almeno due modelli da confrontare")
    if len(a.modelli) == 2:
        print("⚠️  due soli modelli: un cancello su una coppia puo' assolvere per "
              "caso un training rotto (vedi docs/DIFETTO_DETERMINISMO_20260901.md)")

    riferimento = leggi_pesi(a.modelli[0])
    n_par = sum(v.size for v in riferimento.values())
    print(f"riferimento: {a.modelli[0]}\n  {len(riferimento)} tensori · {n_par:,} parametri\n")

    tutto_uguale = True
    for m in a.modelli[1:]:
        pesi = leggi_pesi(m)
        if set(pesi) != set(riferimento):
            print(f"❌ {m.parents[2].name}: struttura diversa")
            tutto_uguale = False
            continue
        peggiore, dove = 0.0, ""
        for k in riferimento:
            if riferimento[k].shape != pesi[k].shape:
                peggiore, dove = float("inf"), f"{k} (forma)"
                break
            if riferimento[k].size:
                d = float(np.max(np.abs(riferimento[k].astype("float64")
                                        - pesi[k].astype("float64"))))
                if d > peggiore:
                    peggiore, dove = d, k
        if peggiore <= a.tolleranza:
            print(f"✅ {m.parents[2].name}: identico (maxΔ {peggiore:.3e})")
        else:
            print(f"❌ {m.parents[2].name}: maxΔ {peggiore:.3e} su {dove}")
            tutto_uguale = False

    print()
    if tutto_uguale:
        print(f"✅ DETERMINISTICO — {len(a.modelli)} esecuzioni, un solo modello")
        return 0
    print("❌ NON DETERMINISTICO — esecuzioni identiche danno modelli diversi")
    return 1


if __name__ == "__main__":
    sys.exit(main())
