"""Conteggio di D5.5 con un codice indipendente dalla pipeline (NOTA2 D5.5, NOTA3 F4.3, NOTA4 G6).

Calcola quante righe dell'asset, con chiusura dall'istante ``comune.json → conferma.oscura_prezzi_dal`` in poi (2025-09-28
00:00 UTC in conferma), hanno ``o_to_next_macro`` o ``o_since_last_macro`` diversi fra due versioni del calendario:

* la versione CAUSALE: a ogni chiusura x il calendario noto a x (D5.1). Il prossimo evento è il più vicino fra le righe
  PROGRAMMATE con ``noto_dal`` ≤ x < ``valido_fino`` e ora > x; l'ultimo è la più recente fra le righe SENZA ``valido_fino``
  con ora ≤ x (una riga ritirata non è mai uscita);
* la versione a DATE EFFETTIVE: le righe con ``valido_fino`` non esistono, le altre sono note da sempre (``noto_dal``
  ignorato); prossimo = la più vicina riga programmata con ora > x, ultimo = la più recente con ora ≤ x.

Entrambe con il tappo di ``input.eventi.tappo_min`` (10 080 minuti). Il conto usa i tempi di TUTTI gli eventi delle due
versioni (G6), non dei soli rinviati e annullati: un evento regolare più vicino nasconde un rinvio.

Perché è indipendente: non importa niente da ``pipeline``; legge i CSV dei calendari con ``csv`` (come li ha scritti
``docs/pipeline_pulita/calendario``), gli istanti con ``datetime``, e conta con un ciclo semplice riga per riga con la
ricerca binaria di ``bisect`` su una finestra di ±tappo attorno alla chiusura (fuori dal tappo la distanza vale il tappo,
quindi gli eventi più lontani non cambiano niente), in aritmetica intera sui nanosecondi. Dei dati dell'asset legge solo
le colonne ``ts`` e ``sessione`` del suo ``minuto.parquet`` dello step 1: nessun prezzo, nessun rendimento.

Si lancia PRIMA della corsa e il numero va nel registro, accanto a quello che riporta ``verifica-input``
(``conteggio_d55.righe_che_differiscono`` nel file della verifica del passo 2)::

    python pipeline/tools/conferma/conteggio_d55.py --minuto <minuto.parquet dell'asset> \\
        --d0 2017-01-02 --d1 2026-10-16 [--comune pipeline/config/comune.json] [--calendario macro]

Esce un JSON con soli tempi, conteggi e sha256 (dei CSV, del manifesto dei calendari, del ``comune.json`` e del
``minuto.parquet``). I CSV si leggono solo se il loro sha256 coincide con quello del manifesto della fonte; ogni cella
illeggibile è un errore duro (nessun ripiego).
"""
from __future__ import annotations

import argparse
import bisect
import csv
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

NS_MIN = 60_000_000_000
EPOCA = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
RADICE = Path(__file__).resolve().parents[3]
COMUNE = RADICE / "pipeline" / "config" / "comune.json"


class Errore(RuntimeError):
    """Input mancante o illeggibile: il conteggio si ferma."""


def sha256_file(percorso: Path) -> str:
    """Sha256 di un file, a blocchi."""
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def a_ns(testo: str, dove: str) -> int:
    """Istante ISO (con fuso; senza fuso vale UTC, come la lettura dei calendari della pipeline) → ns dall'epoca UTC."""
    t = testo.strip()
    try:
        d = dt.datetime.fromisoformat(t[:-1] + "+00:00" if t.endswith("Z") else t)
    except ValueError as e:
        raise Errore(f"{dove}: «{testo}» non è un istante ISO") from e
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    delta = d - EPOCA
    return (delta.days * 86_400 + delta.seconds) * 1_000_000_000 + delta.microseconds * 1_000


def chiave(nodo: object, *percorso: str) -> object:
    """``nodo[p0][p1]…`` di una config: una chiave assente è un errore duro con il suo percorso, mai un ripiego."""
    for k in percorso:
        if not isinstance(nodo, dict) or k not in nodo:
            raise Errore(f"comune.json: chiave «{'.'.join(percorso)}» assente (nessun default)")
        nodo = nodo[k]
    return nodo


def leggi_json(percorso: Path) -> dict:
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise Errore(f"{percorso}: non leggibile ({e})") from e


def leggi_calendario(comune: dict, nome: str) -> tuple[list[dict], dict]:
    """Tutte le righe dei file del calendario ``nome``: dizionari {ora, programmato, noto, fino} (ns; ``noto`` None = da
    sempre, ``fino`` None = mai ritirata) e gli sha256 dei file. Le righe senza ora si tolgono, come nella pipeline."""
    fonte = chiave(comune, "input", "fonti", "cot_calendari")
    cartella = Path(chiave(fonte, "cartella"))
    p_manifest = cartella / chiave(fonte, "manifest")
    voci = chiave(leggi_json(p_manifest), "file")
    eventi, shas = [], {fonte["manifest"]: sha256_file(p_manifest)}
    for desc in chiave(comune, "input", "eventi", nome):
        for k in ("file", "colonna_ora", "colonna_non_programmata"):
            chiave(desc, k)
        trovate = [v for v in voci if v.get("file") == desc["file"]]
        if len(trovate) != 1 or not trovate[0].get("sha256"):
            raise Errore(f"{fonte['manifest']}: nessuna voce con sha per {desc['file']}")
        percorso = cartella / desc["file"]
        sha = sha256_file(percorso)
        if sha != trovate[0]["sha256"]:
            raise Errore(f"{desc['file']}: sha256 diverso dal manifesto")
        shas[desc["file"]] = sha
        with open(percorso, newline="", encoding="utf-8") as f:
            lettore = csv.DictReader(f)
            colonne = lettore.fieldnames or []
            for obbligatoria in (desc["colonna_ora"], desc["colonna_non_programmata"]):
                if obbligatoria is not None and obbligatoria not in colonne:
                    raise Errore(f"{desc['file']}: colonna «{obbligatoria}» assente")
            for n, riga in enumerate(lettore, start=2):
                if not (riga[desc["colonna_ora"]] or "").strip():
                    continue
                dove = f"{desc['file']} riga {n}"
                ora = a_ns(riga[desc["colonna_ora"]], dove)
                if desc["colonna_non_programmata"] is None:
                    programmato = True
                else:
                    valore = (riga[desc["colonna_non_programmata"]] or "").strip().lower()
                    if valore not in ("true", "false"):
                        raise Errore(f"{dove}: «{desc['colonna_non_programmata']}» vale «{valore}», serve True o False")
                    programmato = valore == "false"
                extra = {c: (riga.get(c) or "").strip() for c in ("noto_dal", "valido_fino")}
                eventi.append({"ora": ora, "programmato": programmato,
                               "noto": a_ns(extra["noto_dal"], dove + " noto_dal") if extra["noto_dal"] else None,
                               "fino": a_ns(extra["valido_fino"], dove + " valido_fino") if extra["valido_fino"] else None})
    eventi.sort(key=lambda e: e["ora"])
    return eventi, shas


def distanze(x: int, ore: list[int], eventi: list[dict], tappo: int, causale: bool) -> tuple[int, int]:
    """(minuti al prossimo evento, dall'ultimo) a ``x``, in ns e col tappo, scorrendo gli eventi con ora a meno di un tappo
    da ``x`` (``ore`` = le loro ore ordinate). Fuori da lì la distanza vale il tappo."""
    prossimo = ultimo = tappo
    da = bisect.bisect_right(ore, x - tappo)       # ora > x − tappo: più vecchi danno già il tappo
    a = bisect.bisect_left(ore, x + tappo)         # ora < x + tappo: più lontani danno già il tappo
    for e in eventi[da:a]:
        ritirata = e["fino"] is not None
        if e["ora"] <= x:
            if not ritirata:
                ultimo = min(ultimo, x - e["ora"])
        elif e["programmato"]:
            attiva = (e["noto"] is None or e["noto"] <= x) and (not ritirata or x < e["fino"]) if causale \
                else not ritirata
            if attiva:
                prossimo = min(prossimo, e["ora"] - x)
    return prossimo, ultimo


def conta(comune_json: Path, minuto: Path, d0: dt.date, d1: dt.date, nome: str = "macro") -> dict:
    """Il conteggio di D5.5 (vedi la docstring del modulo). ``minuto``: ``minuto.parquet`` dello step 1 dell'asset, sessioni
    [d0, d1]."""
    comune = leggi_json(comune_json)
    dal = a_ns(chiave(comune, "conferma", "oscura_prezzi_dal"), "comune.json: conferma.oscura_prezzi_dal")
    tappo_min = chiave(comune, "input", "eventi", "tappo_min")
    tappo = int(round(float(tappo_min) * NS_MIN))
    eventi, shas = leggi_calendario(comune, nome)
    ore = [e["ora"] for e in eventi]
    try:
        tab = pq.read_table(minuto, columns=["ts"], filters=[("sessione", ">=", d0), ("sessione", "<=", d1)])
    except OSError as e:
        raise Errore(f"{minuto}: lettura fallita ({e})") from e
    righe = tab.column("ts").cast(pa.int64()).to_pylist()
    chiusure = [t + NS_MIN for t in righe if t + NS_MIN >= dal]
    prossimo_diverso = ultimo_diverso = qualunque = 0
    for x in chiusure:
        pc, uc = distanze(x, ore, eventi, tappo, True)
        pe, ue = distanze(x, ore, eventi, tappo, False)
        prossimo_diverso += pc != pe
        ultimo_diverso += uc != ue
        qualunque += (pc != pe) or (uc != ue)
    return {"calendario": nome, "dal_utc": str(EPOCA + dt.timedelta(microseconds=dal // 1_000)),
            "tappo_min": tappo_min, "righe_dell_asset": len(righe), "righe_dal_istante": len(chiusure),
            "righe_che_differiscono": int(qualunque),
            f"o_to_next_{nome}_differisce": int(prossimo_diverso), f"o_since_last_{nome}_differisce": int(ultimo_diverso),
            "righe_del_calendario": len(eventi), "con_noto_dal": sum(e["noto"] is not None for e in eventi),
            "con_valido_fino": sum(e["fino"] is not None for e in eventi),
            "sha256": {"comune.json": sha256_file(comune_json), "minuto.parquet": sha256_file(minuto), **shas}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--minuto", required=True, type=Path, help="minuto.parquet dello step 1 dell'asset")
    ap.add_argument("--d0", required=True, type=dt.date.fromisoformat, help="prima sessione della finestra (YYYY-MM-DD)")
    ap.add_argument("--d1", required=True, type=dt.date.fromisoformat, help="ultima sessione della finestra (YYYY-MM-DD)")
    ap.add_argument("--comune", type=Path, default=COMUNE, help="comune.json della pipeline")
    ap.add_argument("--calendario", default="macro", help="nome del calendario in comune.json → input.eventi")
    a = ap.parse_args(argv)
    try:
        esito = conta(a.comune, a.minuto, a.d0, a.d1, a.calendario)
    except Errore as e:
        print(f"ERRORE: {e}", file=sys.stderr)
        return 2
    print(json.dumps(esito, indent=1, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
