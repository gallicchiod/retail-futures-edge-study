"""Verifiche dello step 1 sui dati veri, dopo una corsa ufficiale: rilancio al bit e test dello spostamento.

* Rilancio: si ricalcola in memoria con gli stessi ingressi e si confronta lo sha256 di ogni uscita col manifesto, senza
  scrivere una seconda copia su disco.
* Spostamento: si ricalcola con i dati disponibili fino a un istante T (barre chiuse entro T, quote campionate entro T)
  e si confrontano al bit tutte le colonne delle righe fino all'ultima barra vera chiusa entro T. Le sole righe che
  possono mancare sono i minuti riempiti di un buco ancora aperto in T: la regola «buchi < 30 minuti» li decide solo
  quando il buco si chiude (allegato §5.2). Si contano e si elencano.

Tagli dichiarati (nota di chiarimento del 18/10/2026, NOTA2 D6). I tagli di ``punti_di_taglio`` stanno sui primi
eventi della finestra e sulla sua metà: su una finestra estesa fino al 2026, quelli dello step 1 e dello step 2 cadono
tutti nel periodo vecchio. La chiave ``comune.json → verifica.tagli_aggiuntivi`` (obbligatoria, anche vuota: nessun
default) aggiunge tagli dichiarati, uno per istante T, ai troncamenti al bit di ``verifica-dati``, ``verifica-input`` e
``verifica-prep``::

    "verifica": {"tagli_aggiuntivi": [
        {"istante": "2025-10-03T12:30:00+00:00", "descrizione": "uscita del 03/10/2025: ultima riga prima"},
        {"istante": "2025-10-03T12:31:00+00:00", "descrizione": "uscita del 03/10/2025: prima riga dopo"}]}

Ogni T è un istante ISO con fuso, su un minuto intero, e vale come i tagli di oggi: si usano le sole barre chiuse
entro T (inizio + 1 minuto ≤ T) e le quote campionate fino a lì. «Ultima riga prima di P» e «prima riga dopo P» si
dichiarano con T = P e T = P + 1 minuto. I tagli dichiarati seguono quelli di oggi, che restano invariati e nello
stesso ordine, e hanno l'ordine della config. Ciascuno deve cadere dentro i dati del mercato verificato (da un minuto
dopo la prima riga fino all'ultima), perché fuori il troncamento sarebbe vuoto o coinciderebbe con la corsa intera.
Con l'elenco vuoto la verifica è quella di prima, uscita per uscita. Nel file della verifica un taglio dichiarato ha
``punto`` = «taglio dichiarato in config: » + descrizione; i confronti escono come booleani, conteggi e nomi di
colonna (nessun prezzo).
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa

from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import Config, ConfigError, Nodo
from pipeline.comune.manifesto import scrivi_json, sha256_bytes, versione_codice
from pipeline.s01_dati.s1_2_continui import a_parquet, calcola_da, prepara

PREFISSO_DICHIARATO = "taglio dichiarato in config: "
CHIAVI_TAGLIO_DICHIARATO = frozenset({"istante", "descrizione"})


def _come_numeri(col: pa.ChunkedArray) -> np.ndarray:
    """Rappresentazione esatta di una colonna per il confronto al bit."""
    a = col.combine_chunks()
    if pa.types.is_dictionary(a.type):
        a = a.cast(pa.string())
    t = a.type
    if pa.types.is_floating(t):
        return a.to_numpy(zero_copy_only=False).astype(np.float64).view(np.int64)
    if pa.types.is_timestamp(t):
        return a.cast(pa.int64()).to_numpy(zero_copy_only=False)
    if pa.types.is_date32(t):
        return a.cast(pa.int32()).to_numpy(zero_copy_only=False).astype(np.int64)
    if pa.types.is_string(t):
        return np.array(a.to_pylist(), dtype=object)
    return a.to_numpy(zero_copy_only=False)


def _ts(tab: pa.Table) -> np.ndarray:
    return tab.column("ts").cast(pa.int64()).to_numpy()


def punti_di_taglio(minuto: pa.Table, cal: Calendario) -> list[tuple[str, int]]:
    """Istanti T scelti dove la causalità è più fragile: roll, buco riempito, cambio d'ora, fine sessione, metà."""
    ts = _ts(minuto)
    riempito = minuto.column("riempito").to_numpy(zero_copy_only=False)
    roll = minuto.column("roll").to_numpy(zero_copy_only=False)
    sessione = minuto.column("sessione").cast(pa.int32()).to_numpy()
    punti = []
    r = np.flatnonzero(roll)
    if r.size:
        punti.append(("subito prima del primo roll", int(ts[r[0]])))
    corsa = np.flatnonzero(riempito[:-1] & riempito[1:])
    if corsa.size:
        punti.append(("dentro un buco riempito (ancora aperto in T)", int(ts[corsa[0]]) + 2 * NS_MIN))
    locali = pd.DatetimeIndex(ts.astype("datetime64[ns]"), tz="UTC").tz_convert(cal.fuso)
    scarto = np.array([x.utcoffset().total_seconds() for x in locali[::60]])
    cambio = np.flatnonzero(np.diff(scarto) != 0)
    if cambio.size:
        k = min((cambio[0] + 1) * 60 + 60, ts.size - 1)
        punti.append(("un'ora dopo la riapertura col nuovo orario legale", int(ts[k])))
    fine = np.flatnonzero(np.diff(sessione) != 0)
    if fine.size:
        punti.append(("fine della prima sessione", int(ts[fine[0]]) + NS_MIN))
    punti.append(("metà della finestra", int(ts[ts.size // 2]) + NS_MIN))
    return punti


def nodo_verifica(cfg: Config) -> Nodo:
    """``comune.json → verifica``: sezione obbligatoria, nessun default (una chiave assente ferma la verifica)."""
    nodo = cfg.comune["verifica"]
    if not isinstance(nodo, Nodo):
        raise ConfigError(f"comune.json: «verifica» deve essere un oggetto, non {nodo!r}")
    return nodo


def istante_di_config(valore: object, dove: str) -> int:
    """Istante ISO con fuso della config, in nanosecondi UTC; errore duro (``ConfigError``) se non lo è."""
    if not isinstance(valore, str):
        raise ConfigError(f"{dove}: serve un istante ISO con fuso (testo), non {valore!r}")
    try:
        return T.taglio_ns(valore)
    except (ValueError, OverflowError, T.TaglioViolato) as e:      # OverflowError: oltre l'anno 2262, fuori dai ns
        raise ConfigError(f"{dove}: «{valore}» non è un istante ISO con fuso ({e})") from e


def tagli_dichiarati(cfg: Config) -> list[tuple[str, int]]:
    """I tagli aggiuntivi di ``comune.json → verifica.tagli_aggiuntivi``, come coppie (descrizione, T in ns UTC).

    La chiave è obbligatoria, anche vuota. Ogni voce ha le sole chiavi ``istante`` (ISO con fuso, su un minuto intero) e
    ``descrizione`` (testo non vuoto); due voci con lo stesso istante sono un errore. L'ordine è quello della config."""
    dove = "comune.json: verifica.tagli_aggiuntivi"
    voci = nodo_verifica(cfg)["tagli_aggiuntivi"]
    if not isinstance(voci, list):
        raise ConfigError(f"{dove}: serve un elenco (anche vuoto), non {voci!r}")
    tagli: list[tuple[str, int]] = []
    posizione: dict[int, int] = {}
    for i, voce in enumerate(voci):
        qui = f"{dove}[{i}]"
        if not isinstance(voce, dict) or set(voce) != CHIAVI_TAGLIO_DICHIARATO:
            raise ConfigError(f"{qui}: serve un oggetto con le sole chiavi «istante» e «descrizione»")
        descrizione = voce["descrizione"]
        if not isinstance(descrizione, str) or not descrizione.strip():
            raise ConfigError(f"{qui}.descrizione: serve un testo non vuoto")
        fino = istante_di_config(voce["istante"], f"{qui}.istante")
        if fino % NS_MIN:
            raise ConfigError(f"{qui}.istante «{voce['istante']}»: deve cadere su un minuto intero")
        if fino in posizione:
            raise ConfigError(f"{qui}.istante {pd.Timestamp(fino, tz='UTC')}: già dichiarato nella voce "
                              f"[{posizione[fino]}]")
        posizione[fino] = i
        tagli.append((PREFISSO_DICHIARATO + descrizione, fino))
    return tagli


def unisci_tagli(automatici: list[tuple[str, int]], dichiarati: list[tuple[str, int]],
                 istanti_righe: Callable[[], np.ndarray]) -> list[tuple[str, int]]:
    """I tagli di oggi, invariati e nello stesso ordine, seguiti dai dichiarati nell'ordine della config.

    ``istanti_righe()`` dà gli istanti (ns UTC, ordinati) delle righe del mercato verificato nella corsa intera, e si
    chiama solo se ci sono tagli dichiarati. Un taglio dichiarato deve cadere dentro i dati: T da un minuto dopo la
    prima riga (almeno una riga prima di T) fino all'ultima riga (almeno una riga che il troncamento toglie). Fuori da
    questo intervallo il troncamento sarebbe vuoto o coinciderebbe con la corsa intera e non proverebbe niente: errore
    duro. Con ``dichiarati`` vuoto restituisce i tagli di oggi, uguali."""
    if not dichiarati:
        return list(automatici)
    ts = istanti_righe()
    if ts.size == 0:
        raise ConfigError("tagli dichiarati: il mercato verificato non ha righe nella finestra")
    primo, ultimo = int(ts[0]) + NS_MIN, int(ts[-1])
    for descrizione, fino in dichiarati:
        if not primo <= fino <= ultimo:
            raise ConfigError(f"{descrizione}: T = {pd.Timestamp(fino, tz='UTC')} fuori dai dati della finestra "
                              f"(da {pd.Timestamp(primo, tz='UTC')} a {pd.Timestamp(ultimo, tz='UTC')}): un "
                              "troncamento fuori dai dati non prova niente")
    return [*automatici, *dichiarati]


def verifica(asset: str, d0: dt.date, d1: dt.date, cartella: Path) -> dict:
    """Esegue rilancio e spostamento e scrive ``verifica.json`` accanto alle uscite ufficiali.

    Gli istanti di taglio sono quelli di ``punti_di_taglio`` più i tagli dichiarati in config (``tagli_dichiarati``):
    la chiave mancante o malformata ferma la verifica prima del ricalcolo, un taglio dichiarato fuori dai dati prima del
    primo troncamento."""
    manifesto = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
    if manifesto.get("esito") != "passa":
        raise ConfigError(f"{cartella}: la corsa ufficiale non è passata")
    ing = prepara(asset, d0, d1)
    dichiarati = tagli_dichiarati(ing.cfg)
    ris = calcola_da(ing)
    rilancio = {}
    for nome, tab in (("minuto.parquet", ris.minuto), ("buchi.parquet", ris.buchi), ("sessioni.parquet", ris.sessioni)):
        sha = sha256_bytes(a_parquet(tab))
        rilancio[nome] = {"sha256": sha, "uguale_al_manifesto": sha == manifesto["uscite"][nome]["sha256"]}
    tagli = []
    ts_full = _ts(ris.minuto)
    for descrizione, fino in unisci_tagli(punti_di_taglio(ris.minuto, ing.cal), dichiarati, lambda: ts_full):
        etichetta = pd.Timestamp(ing.cal.etichette(np.array([fino - NS_MIN]))[0]).date()
        parziale = calcola_da(dataclasses.replace(ing, d1=min(etichetta, d1)), fino_ns=fino)
        ts_t = _ts(parziale.minuto)
        ultimo = int(ts_t.max())
        n = int(np.searchsorted(ts_full, ultimo, side="right"))
        colonne_diverse = []
        if n != ts_t.size:
            colonne_diverse.append("numero di righe")
        else:
            for nome in ris.minuto.column_names:
                a = _come_numeri(ris.minuto.column(nome).slice(0, n))
                b = _come_numeri(parziale.minuto.column(nome))
                if a.shape != b.shape or not np.array_equal(a, b):
                    colonne_diverse.append(nome)
        dopo = ts_full[(ts_full > ultimo) & (ts_full < fino)]
        riemp_dopo = ris.minuto.column("riempito").to_numpy(zero_copy_only=False)[(ts_full > ultimo) & (ts_full < fino)]
        tagli.append({"punto": descrizione, "T_utc": str(pd.Timestamp(fino, tz="UTC")), "righe_confrontate": n,
                      "colonne_diverse": colonne_diverse, "identiche_al_bit": not colonne_diverse,
                      "righe_che_dipendono_dal_futuro": int(dopo.size),
                      "di_cui_minuti_riempiti_di_un_buco_aperto": int(riemp_dopo.sum())})
    codice = versione_codice()
    esito = {"step": "1_dati", "asset": asset, "finestra": [str(d0), str(d1)], "cartella": str(cartella),
             "commit_delle_uscite": manifesto["codice"]["commit"], "commit_della_verifica": codice["commit"],
             "albero_pulito_alla_verifica": codice["albero_pulito"], "rilancio": rilancio, "spostamento": tagli,
             "passa": all(v["uguale_al_manifesto"] for v in rilancio.values())
             and all(t["identiche_al_bit"] and t["righe_che_dipendono_dal_futuro"] == t["di_cui_minuti_riempiti_di_un_buco_aperto"]
                     for t in tagli)}
    scrivi_json(esito, cartella / "verifica.json")
    return esito
