"""Verifica «al bit con la ricerca»: confronto dell'uscita dello stadio con i file della corsa SWEEP (``plateau.uscita_sweep`` in
config). Si confrontano FILE DI ETICHETTE (sha256 dei parquet) e NUMERI (Δ in r = 0 entro 1e-9, profili, decisioni), mai gli sha
dei JSON, che portano durate e orari.

Formato della corsa SWEEP letto (``research/s03_etichette/sw_lavori.py`` e ``sw_aggrega.py``):

    etichette/<mercato>/<cella>.parquet     ``Esiti.salva``
    gara/<mercato>/r0/<famiglia>.npz        nomi, auc_pieno, auc_base, delta, misurabile (celle × 5 pieghe)
    aggrega/regola.json                     {livello: {famiglia: {decisione, adotta_nome, riserva, profili{mercato}, ...}}}
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from pipeline.comune.config import RADICE_REPO, ConfigError, sha256_file
from pipeline.s03_etichette.parametri import Parametri

TOLLERANZA = 1e-9


class RiferimentoMancante(ConfigError):
    """La corsa SWEEP di riferimento non è consegnata (``plateau.uscita_sweep`` null) o non ha i file attesi."""


def uscita_sweep(p: Parametri, obbligatoria: bool) -> Path | None:
    """La cartella della corsa SWEEP dichiarata in config. Null: errore duro se ``obbligatoria``, altrimenti None."""
    v = p.sezione("plateau")["uscita_sweep"]
    if v is None:
        if obbligatoria:
            raise RiferimentoMancante("plateau.uscita_sweep non è dichiarato in s03_etichette.json: la verifica al bit con la ricerca "
                                      "(livello esteso, uscita ufficiale) esige la corsa SWEEP di riferimento")
        return None
    d = Path(v) if Path(v).is_absolute() else RADICE_REPO / v        # relativo alla radice del repo, mai alla cartella corrente
    if not d.is_dir():
        raise RiferimentoMancante(f"{d}: la corsa SWEEP di riferimento non esiste")
    return d


def _uguali(a: np.ndarray, b: np.ndarray, tol: float) -> bool:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape or not np.array_equal(np.isnan(a), np.isnan(b)):
        return False
    f = np.isfinite(a)
    return bool(np.all(np.abs(a[f] - b[f]) <= tol))


def confronta_etichette(p: Parametri, cartella: Path, sweep: Path, mercato: str, livello: str) -> dict:
    """sha256 di ogni file di etichette contro quello della corsa SWEEP (stesso nome di cella)."""
    voci = {}
    for c in p.celle(livello, mercato):
        mio, rif = cartella / "etichette" / f"{c.nome}.parquet", sweep / "etichette" / mercato / f"{c.nome}.parquet"
        if not rif.is_file():
            raise RiferimentoMancante(f"{rif}: etichette di riferimento assenti")
        voci[c.nome] = sha256_file(mio) == sha256_file(rif)
    return {"celle": len(voci), "diverse": sorted(n for n, ok in voci.items() if not ok), "passa": all(voci.values())}


def confronta_delta(p: Parametri, misura: dict, sweep: Path, mercato: str, livello: str) -> dict:
    """Δ in r = 0 (AUC pieno e base, misurabilità) contro ``gara/<mercato>/r0/<famiglia>.npz`` entro 1e-9. ``misura`` è il
    ``misura.json`` letto ({cella: {auc_pieno, auc_base, misurabile}})."""
    diverse, n = [], 0
    for fam in p.famiglie_mercato(mercato):
        f = sweep / "gara" / mercato / "r0" / f"{fam}.npz"
        if not f.is_file():
            raise RiferimentoMancante(f"{f}: gara di riferimento assente")
        z = np.load(f)
        nomi = [str(x) for x in z["nomi"]]
        for c in p.celle_etichetta(fam, livello):
            if c.nome not in nomi:
                diverse.append(f"{c.nome} (assente nel riferimento)")
                continue
            i = nomi.index(c.nome)
            m = misura[c.nome]
            n += 1
            nan = lambda x: np.array([np.nan if v is None else v for v in x], float)       # noqa: E731
            ok = (_uguali(nan(m["auc_pieno"]), z["auc_pieno"][i], TOLLERANZA) and _uguali(nan(m["auc_base"]), z["auc_base"][i], TOLLERANZA)
                  and np.array_equal(np.asarray(m["misurabile"], bool), z["misurabile"][i]))
            if not ok:
                diverse.append(c.nome)
    return {"celle": n, "diverse": diverse, "tolleranza": TOLLERANZA, "passa": not diverse and n > 0}


def _regola(sweep: Path, livello: str) -> dict:
    f = sweep / "aggrega" / "regola.json"
    if not f.is_file():
        raise RiferimentoMancante(f"{f}: decisioni di riferimento assenti")
    d = json.loads(f.read_text(encoding="utf-8"))
    if livello not in d:
        raise RiferimentoMancante(f"{f}: manca il livello {livello}")
    return d[livello]


def confronta_profili(plateau: dict, sweep: Path, mercato: str, livello: str) -> dict:
    """Profilo del centro in un mercato (``plateau.json`` dello stadio) contro quello di ``aggrega/regola.json``."""
    ref = _regola(sweep, livello)
    diverse = {f: [prof, ref[f]["profili"][mercato]] for f, prof in plateau["profili"].items() if ref[f]["profili"][mercato] != prof}
    return {"famiglie": len(plateau["profili"]), "diverse": diverse, "passa": not diverse}


def confronta_decisioni(dec: dict, sweep: Path, livello: str) -> dict:
    """Decisione (MANTIENI/ADOTTA), cella adottata, riserva e profili per mercato contro ``aggrega/regola.json`` (SWEEP_ESITO)."""
    ref = _regola(sweep, livello)
    diverse = {}
    for f, d in dec.items():
        r = ref[f]
        mio = {"decisione": d["decisione"], "adotta_nome": d["adotta_nome"], "riserva": bool(d["riserva"]),
               "profili": {m: d["profili"][m] for m in d["mercati"]}}
        att = {"decisione": r["decisione"], "adotta_nome": r["adotta_nome"], "riserva": bool(r["riserva"]),
               "profili": {m: r["profili"][m] for m in d["mercati"]}}
        if mio != att:
            diverse[f] = [mio, att]
    return {"famiglie": len(dec), "diverse": diverse, "passa": not diverse}
