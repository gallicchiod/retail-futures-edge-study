"""Step 2 — input: tutti gli input di ALL a 1 minuto, sulla griglia dello step 1, senza sfoltimento.

Legge le uscite dello step 1 dell'asset e dei mercati incrociati (stessa finestra, cartella indicata con ``--dati``),
il COT e i calendari degli eventi di quadro_ricerca (sha dal manifesto). Scrive ``input.parquet`` (ts, disponibile e
le colonne di ALL in float32, nell'ordine di DEF), ``catalogo.json`` e ``manifest.json``.

Regole: ogni input alla riga t usa solo dati esistenti alla chiusura di t (``disponibile``); nessun bfill, nessuno
shift negativo, nessuna statistica sull'intero campione; si calcola in float64 e si salva in float32. Ogni controllo
che fallisce ferma lo step senza scrivere uscite.

Blocchi (decisione di Dennis del 12/10/2026, tetto di 3 GB per processo): la finestra si divide in blocchi di mesi
interi di sessione (comune.json → input.blocchi). Ogni blocco si calcola dai dati che partono ``riscaldamento_giorni``
prima del suo inizio (mai prima della finestra), e se ne scrivono solo le righe del blocco. Le righe dello step 1 si
leggono per blocco e solo nelle colonne che servono, un mercato incrociato alla volta; l'uscita si scrive a flusso,
un row group per mese. Con un blocco solo il calcolo parte dalla prima riga della finestra; con più blocchi un valore
può differire dal calcolo dall'inizio solo per arrotondamento delle somme mobili e per la memoria delle EMA, che dopo
il riscaldamento pesa meno di 10⁻²⁰ (misurato nei test).

Oscuramento dei prezzi (nota di chiarimento del 18/10/2026, B2-B3; NOTA2 D3 punto 2): le colonne si calcolano su tutte le
righe (B3), ma da ``comune.json → conferma.oscura_prezzi_dal`` (la chiave degli step 1 e 3, ``step1_dati.
oscura_prezzi_dal_ns``) manifesto e messaggi non stampano prezzi né rendimenti. Nello step 2 l'unico numero che li
riassume è il massimo di ``plus_di``, ``minus_di`` e ``adx`` nel dettaglio dei loro controlli (indicatori di prezzo): sulle
righe dall'istante in poi si dice solo quante sono e quante cadono fuori da 0-100, mai il massimo. Il resto del manifesto
sono conteggi (NaN, righe, righe riempite), tempi e sha256. ``prepara`` legge la chiave (assente: errore duro, nessun
default) e la porta in ``Ingressi2.oscura_dal_ns``; ``calcola``, ``calcola_blocchi`` e ``scrivi_a_flusso`` la prendono
come parametro opzionale (``None`` solo per chi li chiama a mano, nei test: niente da oscurare). Per le righe prima
dell'istante ogni voce è identica a prima; ``input.parquet`` e ``catalogo.json`` non cambiano.
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import logging
import resource
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import RADICE_REPO, Config, ConfigError, carica, sha256_file
from pipeline.comune.manifesto import FlussoSha, ambiente, scrivi_bytes, scrivi_json, sha256_bytes, versione_codice
from pipeline.s02_ingressi.input import catalogo as K
from pipeline.s02_ingressi.input import esterni, fe, incrociati, orologio, propri
from pipeline.s02_ingressi.input.serie import Serie
from pipeline.s01_dati.s1_2_continui import NOME_STEP as STEP_1
from pipeline.s01_dati.s1_2_continui import nome_finestra, oscura_prezzi_dal_ns

LOG = logging.getLogger("pipeline.step2")
NOME_STEP = "2_input"


class ControlloFallito2(RuntimeError):
    """Un controllo dello step 2 non è passato."""


def _controllo(controlli: list[dict], nome: str, ok: bool, dettaglio: str) -> None:
    controlli.append({"controllo": nome, "esito": "passa" if ok else "fallisce", "dettaglio": dettaglio})
    if not ok:
        raise ControlloFallito2(f"{nome}: {dettaglio}")


# ------------------------------------------------------------------------------------------------ ingressi
def finestra_step1(mercato: str, d0: dt.date, d1: dt.date) -> tuple[dt.date, dt.date]:
    """Finestra dello step 1 di un mercato dentro [d0, d1]: dal più tardi fra d0 e l'inizio della copertura del suo
    calendario. Un mercato incrociato può nascere dopo l'asset (BTC il 18/12/2017): prima del suo primo giorno non ha
    righe e i suoi input sono NaN dichiarati (``incrociati.allinea``)."""
    cfg_m = carica(mercato)
    inizio = min(a for a, _b in Calendario.da_config(cfg_m.calendario, cfg_m.attivo["calendario"]["gruppo"]).copertura)
    if inizio > d1:
        raise ConfigError(f"{mercato}: il calendario comincia il {inizio}, dopo la fine della finestra {d1}")
    return max(d0, inizio), d1


def cartella_step1(cfg: Config, mercato: str, d0: dt.date, d1: dt.date, dati: str) -> Path:
    """storage/pipeline_pulita/<mercato>/1_dati/<finestra del mercato>/<dati>."""
    return (RADICE_REPO / cfg.comune["radice_uscite"] / mercato / STEP_1 / nome_finestra(*finestra_step1(mercato, d0, d1))
            / dati)


COLONNE_STEP_1 = ["ts", "open", "high", "low", "close", "volume", "riempito", "roll", "dopo_pausa", "agg_roll",
                  "agg_pausa", "sessione", "contratto"]


def controlla_step1(cartella: Path, ufficiale: bool) -> dict:
    """Controlli su minuto.parquet dello step 1, senza leggerne le righe: esito passa, sha uguale al manifesto e, per
    le uscite ufficiali dello step 2, uscite ufficiali dello step 1 con la verifica al bit passata."""
    p_man = cartella / "manifest.json"
    try:
        man = json.loads(p_man.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"step 1 assente o illeggibile: {p_man} ({e})") from e
    if man.get("esito") != "passa":
        raise ConfigError(f"{cartella}: lo step 1 non è passato")
    p = cartella / "minuto.parquet"
    sha = sha256_file(p)
    if sha != man["uscite"]["minuto.parquet"]["sha256"]:
        raise ConfigError(f"{p}: sha256 diverso dal manifesto dello step 1")
    verificato = None
    if ufficiale:
        if man.get("prova"):
            raise ConfigError(f"{cartella}: uscite di prova dello step 1, non ufficiali")
        p_ver = cartella / "verifica.json"
        try:
            ver = json.loads(p_ver.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise ConfigError(f"{cartella}: verifica dello step 1 assente ({e})") from e
        if not ver.get("passa"):
            raise ConfigError(f"{cartella}: la verifica dello step 1 non è passata")
        verificato = True
    return {"percorso": str(p), "sha256": sha, "righe": int(man["uscite"]["minuto.parquet"]["righe"]),
            "commit_step_1": man["codice"]["commit"], "verifica_step_1_passata": verificato}


def leggi_righe(percorso: Path, da: dt.date, a: dt.date) -> pa.Table:
    """Righe dello step 1 con sessione in [da, a], solo le colonne che servono (row group per mese)."""
    try:
        return pq.read_table(percorso, columns=COLONNE_STEP_1,
                             filters=[("sessione", ">=", da), ("sessione", "<=", a)])
    except OSError as e:
        raise ConfigError(f"{percorso}: lettura fallita ({e})") from e


Fonte = Callable[[str, dt.date, dt.date], pa.Table]


def fonte_da_file(percorsi: dict[str, Path]) -> Fonte:
    """Le righe di un mercato per un intervallo di sessioni, lette dal suo minuto.parquet."""
    return lambda mercato, da, a: leggi_righe(percorsi[mercato], da, a)


def fonte_da_tabelle(tabelle: dict[str, pa.Table]) -> Fonte:
    """Come ``fonte_da_file`` su tabelle in memoria (spostamento e test)."""
    def fonte(mercato: str, da: dt.date, a: dt.date) -> pa.Table:
        t = tabelle[mercato]
        g = t.column("sessione").cast(pa.int32()).to_numpy().astype("datetime64[D]")
        m = (g >= np.datetime64(da, "D")) & (g <= np.datetime64(a, "D"))
        return t.filter(pa.array(m)).select(COLONNE_STEP_1)
    return fonte


@dataclass
class Ingressi2:
    """Tutto ciò che lo step 2 legge, già controllato (le righe dello step 1 si leggono per blocco)."""

    cfg: Config
    d0: dt.date
    d1: dt.date
    taglio: int
    percorsi: dict[str, Path]
    eventi: dict[str, tuple[np.ndarray, np.ndarray]]
    cot: esterni.Cot | None
    fonti: list[dict]
    oscura_dal_ns: int | None = None      # ``conferma.oscura_prezzi_dal``; ``prepara`` lo imposta sempre, a mano resta None


def prepara(asset: str, d0: dt.date, d1: dt.date, dati: str, ufficiale: bool) -> Ingressi2:
    """Config sigillate dell'asset, uscite dello step 1 (asset e incrociati) controllate, COT e calendari."""
    cfg = carica(asset)
    taglio = T.taglio_ns(cfg.comune["taglio_utc"])
    oscura = oscura_prezzi_dal_ns(cfg)       # chiave obbligatoria: assente = errore duro, prima di leggere un dato
    nodo = cfg.attivo["input"]
    percorsi, fonti = {}, []
    for m in [asset] + list(nodo["incrociati"]):
        if m == asset and fonti:
            raise ConfigError("un asset non può essere incrociato con se stesso")
        info = controlla_step1(cartella_step1(cfg, m, d0, d1, dati), ufficiale)
        percorsi[m] = Path(info["percorso"])
        fonti.append({"ruolo": f"step 1 di {m}" + ("" if m == asset else " (incrociato)"), **info})
    # Fonti esterne per voce (correzione A3 del 20/10/2026): chiave «fonte» obbligatoria, sha del manifesto e copertura
    # fino all'ultima sessione richiesta (d1) controllati da esterni prima di leggere un file.
    par_in = cfg.comune["input"]
    eventi = {}
    for nome in nodo["eventi"]:
        tempi, prog, letti = esterni.leggi_calendario(par_in, nome, taglio, d1)
        eventi[nome] = (tempi, prog)
        fonti += [{"ruolo": f"calendario {nome}", **vars(f)} for f in letti]
    cot = None
    if nodo["cot"] is not None:
        cot = esterni.leggi_cot_config(par_in, nodo["cot"], taglio, d1)
        fonti.append({"ruolo": "COT", **vars(cot.file)})
    return Ingressi2(cfg=cfg, d0=d0, d1=d1, taglio=taglio, percorsi=percorsi, eventi=eventi, cot=cot, fonti=fonti,
                     oscura_dal_ns=oscura)


# ------------------------------------------------------------------------------------------------ calcolo
@dataclass
class Risultato2:
    """Uscita in memoria dello step 2."""

    tabella: pa.Table
    catalogo: dict
    misure: dict
    controlli: list[dict]


def colonne_attese(cfg: Config) -> list[str]:
    """Ordine delle colonne di ALL per l'asset, come la tabella di DEF (build_data.py:45-66)."""
    nodo = cfg.attivo["input"]
    cols = list(fe.COLONNE_FE) + list(propri.COLONNE_PROPRIE) + ["o_mod_et", "o_dow_et", "o_min_since_open"]
    for nome in nodo["eventi"]:
        cols += [f"o_to_next_{nome}", f"o_since_last_{nome}"]
    if nodo["cot"] is not None:
        cols += ["e_cot_net", "e_cot_dnet"]
    for m in nodo["incrociati"]:
        cols += [f"{x}_{m}" for x in incrociati.NOMI]
    return cols


def _dettaglio_massimo(x: np.ndarray, ts: np.ndarray, oscura_dal_ns: int | None) -> str:
    """Dettaglio del controllo «fra 0 e 100»: il massimo dell'indicatore. Un indicatore di prezzo (DI, ADX) riassume i
    prezzi delle sue righe, quindi il massimo si stampa solo sulle righe con istante < ``oscura_dal_ns``; di quelle
    dall'istante in poi restano il numero e quante cadono fuori da 0-100 (mai il massimo, mai il verso). Senza righe da
    oscurare il testo è quello di sempre."""
    dopo = np.zeros(ts.shape, bool) if oscura_dal_ns is None else ts >= oscura_dal_ns
    if not dopo.any():
        return f"max {np.nanmax(x):.6g}"
    istante = str(pd.Timestamp(int(oscura_dal_ns), tz="UTC"))
    prima = x[~dopo]
    massimo = (f"max {np.nanmax(prima):.6g} sulle righe prima di {istante}" if prima.size
               else f"nessuna riga prima di {istante}")
    fuori = int((np.isfinite(x[dopo]) & ((x[dopo] < 0) | (x[dopo] > 100 + 1e-9))).sum())
    return f"{massimo}; dal {istante}: {int(dopo.sum())} righe, {fuori} fuori intervallo (massimo non stampato)"


def calcola(cfg: Config, minuto: pa.Table, inc: dict[str, pa.Table | Callable[[], pa.Table]], eventi: dict,
            cot: esterni.Cot | None, taglio: int, colonne_extra: dict | None = None,
            oscura_dal_ns: int | None = None) -> Risultato2:
    """Calcola tutti gli input e i controlli su un tratto contiguo di righe. ``inc`` dà per ogni mercato incrociato
    la tabella o una funzione che la legge (un mercato alla volta in memoria). ``colonne_extra`` (nome →
    funzione(Serie) → array) serve solo al controllo negativo del test dello spostamento: mai in una corsa.
    ``oscura_dal_ns`` (``conferma.oscura_prezzi_dal``; ``esegui`` lo passa sempre): dalle righe con istante ≥ non si
    stampano prezzi né indicatori che li riassumono nei messaggi e nel manifesto (``_dettaglio_massimo``)."""
    t0 = time.time()
    controlli: list[dict] = []
    par = cfg.comune["input"]
    nodo = cfg.attivo["input"]
    s = Serie.da_tabella(minuto)
    _controllo(controlli, "righe dello step 1 ordinate e uniche", bool(np.all(np.diff(s.ts) > 0)), f"{s.n} righe")
    _controllo(controlli, "prezzi positivi", bool(np.all((s.o > 0) & (s.h > 0) & (s.l > 0) & (s.c > 0))),
               "servono ai logaritmi")
    T.verifica(s.ts, taglio, "minuto dello step 1 dell'asset")
    disp = s.disponibile()

    orol = orologio.calcola(s.ts, par["orologio"])
    chiave = orol["o_mod_et"].astype(np.int64)
    valori: dict[str, np.ndarray] = {}
    valori.update(fe.calcola(s, par["fe"], chiave))
    valori.update(propri.calcola(s, par["propri"], chiave))
    valori.update(orol)
    tappo = float(par["eventi"]["tappo_min"])
    for nome in nodo["eventi"]:
        tempi, prog = eventi[nome]
        valori.update(orologio.eventi(s.ts, nome, tempi, prog, tappo))
    cot_disp = np.zeros(0, np.int64)
    if nodo["cot"] is not None:
        valori["e_cot_net"], valori["e_cot_dnet"] = esterni.allinea_cot(cot, s.ts + NS_MIN)
        cot_disp = cot.disponibile
    misure_inc, allineamenti = {}, {}
    for m in nodo["incrociati"]:
        s_m = Serie.da_tabella(inc[m]() if callable(inc[m]) else inc[m])
        T.verifica(s_m.ts, taglio, f"minuto dello step 1 di {m}")
        tab_m = incrociati.tabella(s_m, par["incrociati"])
        col_m, mis, ok_m, jj_m = incrociati.allinea(s.ts, s_m, tab_m, int(par["incrociati"]["tolleranza_min"]), m)
        valori.update(col_m)
        misure_inc[m] = mis
        allineamenti[m] = (ok_m, jj_m)
        del s_m, tab_m
    if colonne_extra:
        for nome, f in colonne_extra.items():
            valori[nome] = f(s)

    cols = colonne_attese(cfg) + (list(colonne_extra) if colonne_extra else [])
    _controllo(controlli, "colonne di ALL", sorted(valori) == sorted(cols) and len(valori) == len(cols),
               f"{len(cols)} colonne attese, {len(valori)} calcolate")

    # catalogo e NaN dichiarati
    cat = {}
    cat.update(K.voci_fe(par["fe"]))
    cat.update(K.voci_proprie(par["propri"]))
    cat.update(K.voci_orologio_eventi(list(nodo["eventi"])))
    if nodo["cot"] is not None:
        cat.update(K.voci_cot())
    cat.update(K.voci_incrociati(list(nodo["incrociati"]), par["incrociati"]))
    gr = K.gruppi([c for c in cols if c in cat], par["gruppi"])
    for c in cat:
        cat[c]["gruppi"] = [g for g, membri in gr.items() if c in membri]
    contesto = {"n": s.n, "volume": s.volume, "chiave_orologio": chiave, "sessione": s.sessione,
                "chiusura": s.ts + NS_MIN, "cot_disponibile": cot_disp, "incrociati": allineamenti}
    non_dichiarati, infiniti, nan_per_colonna = {}, {}, {}
    for c in cols:
        x = valori[c]
        if c not in cat:  # solo le colonne del controllo negativo
            continue
        atteso = K.nan_attesi(c, cat[c], valori, contesto)
        vero = np.isnan(x)
        infiniti[c] = int(np.isinf(x).sum())
        nan_per_colonna[c] = int(vero.sum())
        diversi = int((vero != atteso).sum())
        if diversi:
            non_dichiarati[c] = {"diversi": diversi, "nan": int(vero.sum()), "attesi": int(atteso.sum()),
                                 "primo_ts": str(np.datetime64(int(s.ts[np.flatnonzero(vero != atteso)[0]]), "ns"))}
    _controllo(controlli, "nessun valore infinito", not any(infiniti.values()),
               str({k: v for k, v in infiniti.items() if v}))
    _controllo(controlli, "NaN = esattamente quelli dichiarati nel catalogo", not non_dichiarati, str(non_dichiarati))
    for nome in ("plus_di", "minus_di", "adx"):
        x = valori[nome]
        ok = bool(np.all((x[np.isfinite(x)] >= 0) & (x[np.isfinite(x)] <= 100 + 1e-9)))
        _controllo(controlli, f"{nome} fra 0 e 100", ok, _dettaglio_massimo(x, s.ts, oscura_dal_ns))

    campi = [pa.field("ts", pa.timestamp("ns", tz="UTC")), pa.field("disponibile", pa.timestamp("ns", tz="UTC")),
             pa.field("sessione", pa.date32())]
    arr = [pa.array(s.ts, pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
           pa.array(disp, pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
           pa.array(s.sessione.astype("datetime64[D]"), pa.date32())]
    for c in cols:
        campi.append(pa.field(c, pa.float32()))
        arr.append(pa.array(valori[c].astype(np.float32), pa.float32()))
    tabella = pa.Table.from_arrays(arr, schema=pa.schema(campi))
    _controllo(controlli, "ts uguale a quello dello step 1", tabella.column("ts").equals(minuto.column("ts")),
               "stessa griglia, riga per riga")
    T.verifica(s.ts, taglio, "uscita input.parquet")

    riscaldamento = {c: int(cat[c]["nan"]["righe"]) for c in cat if cat[c]["nan"]["tipo"] == "riscaldamento"}
    misure = {"righe": s.n, "colonne": len(cols), "nan_per_colonna": nan_per_colonna,
              "riscaldamento_righe_massimo": max(riscaldamento.values()) if riscaldamento else 0,
              "righe_riempite": int(s.riempito.sum()),
              "righe_disponibili_dopo_la_chiusura": int((disp > s.ts + NS_MIN).sum()),
              "incrociati": misure_inc,
              "cot": None if cot is None else {"rapporti": int(cot.disponibile.size),
                                               "righe_prima_del_primo": int(((s.ts + NS_MIN) < cot.disponibile[0]).sum())},
              "secondi": round(time.time() - t0, 2)}
    catalogo = {"asset": cfg.asset, "colonne": cols, "gruppi": gr, "voci": {c: cat[c] for c in cols if c in cat},
                "nota": "versione 1 = stessa formula e serie di DEF; 2 = cambiata, col motivo. Equivalenza misurata "
                        "a parte (verifica dello step 2)."}
    return Risultato2(tabella=tabella, catalogo=catalogo, misure=misure, controlli=controlli)


@dataclass(frozen=True)
class Blocco:
    """Un blocco di sessioni in uscita [inizio, fine], calcolato dai dati che partono da ``da``."""

    inizio: dt.date
    fine: dt.date
    da: dt.date


def blocchi(d0: dt.date, d1: dt.date, mesi: int, riscaldamento_giorni: int) -> list[Blocco]:
    """Blocchi di mesi interi: il primo va da d0 alla fine del suo mese + (mesi − 1); i seguenti partono il giorno 1."""
    if mesi < 1 or riscaldamento_giorni < 0:
        raise ConfigError("blocchi: mesi ≥ 1 e riscaldamento ≥ 0")
    out, inizio = [], d0
    while inizio <= d1:
        a, m = inizio.year, inizio.month + mesi - 1
        a, m = a + (m - 1) // 12, (m - 1) % 12 + 1
        fine = min(dt.date(a, m, calendar.monthrange(a, m)[1]), d1)
        out.append(Blocco(inizio=inizio, fine=fine, da=max(d0, inizio - dt.timedelta(days=riscaldamento_giorni))))
        inizio = fine + dt.timedelta(days=1)
    return out


def calcola_blocchi(cfg: Config, d0: dt.date, d1: dt.date, fonte: Fonte, eventi: dict, cot: esterni.Cot | None,
                    taglio: int, colonne_extra: dict | None = None,
                    oscura_dal_ns: int | None = None) -> Iterator[tuple[Blocco, Risultato2, pa.Table]]:
    """Per ogni blocco: il calcolo sul tratto con riscaldamento e la tabella delle sole righe del blocco.
    ``oscura_dal_ns``: vedi ``calcola``."""
    par = cfg.comune["input"]["blocchi"]
    for b in blocchi(d0, d1, int(par["mesi"]), int(par["riscaldamento_giorni"])):
        minuto = fonte(cfg.asset, b.da, b.fine)
        if minuto.num_rows == 0:
            raise ConfigError(f"blocco {b.inizio} → {b.fine}: nessuna riga dello step 1")
        inc = {m: (lambda m=m, b=b: fonte(m, b.da, b.fine)) for m in cfg.attivo["input"]["incrociati"]}
        ris = calcola(cfg, minuto, inc, eventi, cot, taglio, colonne_extra, oscura_dal_ns)
        g = ris.tabella.column("sessione").cast(pa.int32()).to_numpy()
        tieni = g >= np.datetime64(b.inizio, "D").astype(np.int64)
        yield b, ris, ris.tabella.filter(pa.array(tieni))


@dataclass
class Scritto:
    """Esito della scrittura a flusso: sha, byte, righe, catalogo e misure riunite dei blocchi."""

    sha256: str
    byte: int
    righe: int
    colonne: int
    catalogo: dict
    misure: dict
    controlli: list[dict]


def scrivi_a_flusso(parti: Iterator[tuple[Blocco, Risultato2, pa.Table]], percorso: Path | None,
                    oscura_dal_ns: int | None = None) -> Scritto:
    """Scrive (o, senza percorso, misura soltanto) input.parquet a flusso, un row group per mese di sessione. Se un
    blocco fallisce, il file temporaneo si cancella: nessuna uscita parziale. Con ``oscura_dal_ns`` le misure portano la
    voce ``oscuramento`` (l'istante e le righe scritte dall'istante in poi: solo tempi e conteggi)."""
    flusso = FlussoSha(percorso)
    try:
        scrittore, schema, catalogo = None, None, None
        righe, nan_tot, per_blocco, controlli, dal_istante = 0, {}, [], [], 0
        for b, ris, tab in parti:
            if scrittore is None:
                schema, catalogo = tab.schema, ris.catalogo
                scrittore = pq.ParquetWriter(flusso, schema, compression="snappy", use_dictionary=True,
                                             write_statistics=True)
            elif tab.schema != schema or ris.catalogo != catalogo:
                raise ConfigError("blocchi con schema o catalogo diversi")
            mesi = tab.column("sessione").cast(pa.int32()).to_numpy().astype("datetime64[D]").astype("datetime64[M]")
            tagli = np.flatnonzero(np.diff(mesi.astype(np.int64))) + 1
            for x, z in zip(np.r_[0, tagli], np.r_[tagli, tab.num_rows]):
                scrittore.write_table(tab.slice(int(x), int(z - x)), row_group_size=int(z - x))
            righe += tab.num_rows
            if oscura_dal_ns is not None:
                dal_istante += int(np.count_nonzero(tab.column("ts").cast(pa.int64()).to_numpy() >= oscura_dal_ns))
            for nome in tab.column_names[3:]:
                nan_tot[nome] = nan_tot.get(nome, 0) + int(np.isnan(tab.column(nome).to_numpy(zero_copy_only=False)).sum())
            per_blocco.append({"inizio": str(b.inizio), "fine": str(b.fine), "dati_da": str(b.da),
                               "righe_calcolate": ris.misure["righe"], "righe_scritte": tab.num_rows,
                               "secondi": ris.misure["secondi"], "incrociati": ris.misure["incrociati"],
                               "righe_riempite_calcolate": ris.misure["righe_riempite"]})
            controlli += [{**c, "blocco": str(b.inizio)} for c in ris.controlli]
        if scrittore is None:
            raise ConfigError("nessun blocco calcolato")
        scrittore.close()
        sha, n_byte = flusso.chiudi()
    except BaseException:
        flusso.scarta()
        raise
    misure = {"righe": righe, "colonne": len(schema.names) - 3, "blocchi": per_blocco, "nan_per_colonna": nan_tot}
    if oscura_dal_ns is not None:
        misure["oscuramento"] = {"dal_utc": str(pd.Timestamp(int(oscura_dal_ns), tz="UTC")), "dal_ns": int(oscura_dal_ns),
                                 "righe_dal_istante": dal_istante}
    return Scritto(sha256=sha, byte=n_byte, righe=righe, colonne=len(schema.names), catalogo=catalogo, misure=misure,
                   controlli=controlli)


def calcola_da(ing: Ingressi2, colonne_extra: dict | None = None) -> Iterator[tuple[Blocco, Risultato2, pa.Table]]:
    """``calcola_blocchi`` sugli ingressi preparati, leggendo lo step 1 dai file."""
    return calcola_blocchi(ing.cfg, ing.d0, ing.d1, fonte_da_file(ing.percorsi), ing.eventi, ing.cot, ing.taglio,
                           colonne_extra, ing.oscura_dal_ns)


def cartella_uscite(cfg: Config, asset: str, d0: dt.date, d1: dt.date, commit: str, prova: bool) -> Path:
    """storage/pipeline_pulita/<asset>/2_input/<finestra>/<commit7 | prova>."""
    return (RADICE_REPO / cfg.comune["radice_uscite"] / asset / NOME_STEP / nome_finestra(d0, d1)
            / ("prova" if prova else commit[:7]))


def esegui(asset: str, d0: dt.date, d1: dt.date, dati: str, prova: bool) -> Path:
    """Esegue lo step 2 e scrive uscite e manifesto. Uscite ufficiali solo con albero pulito, dati dello step 1
    ufficiali e verificati, cartella nuova."""
    t0 = time.time()
    avvio = dt.datetime.now(dt.timezone.utc).isoformat()
    codice = versione_codice()
    if not prova and not codice["albero_pulito"]:
        raise ConfigError("albero non pulito: committare codice e config prima delle uscite ufficiali "
                          f"(modifiche: {codice['modifiche']}); per una prova usare --prova")
    ing = prepara(asset, d0, d1, dati, ufficiale=not prova)
    cartella = cartella_uscite(ing.cfg, asset, d0, d1, codice["commit"], prova)
    if cartella.exists() and not prova:
        raise ConfigError(f"{cartella} esiste già: le uscite ufficiali non si sovrascrivono")
    try:
        w = scrivi_a_flusso(calcola_da(ing), cartella / "input.parquet", ing.oscura_dal_ns)
    except ControlloFallito2 as e:
        scrivi_json({"step": NOME_STEP, "asset": asset, "finestra": [str(d0), str(d1)], "esito": "fallito",
                     "errore": str(e), "codice": codice, "avviato_utc": avvio}, cartella / "FALLITO.json")
        raise
    testo_cat = (json.dumps(w.catalogo, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    scrivi_bytes(testo_cat, cartella / "catalogo.json")
    uscite = {"input.parquet": {"sha256": w.sha256, "righe": w.righe, "byte": w.byte, "colonne": w.colonne},
              "catalogo.json": {"sha256": sha256_bytes(testo_cat), "byte": len(testo_cat)}}
    manifesto = {
        "step": NOME_STEP, "asset": asset, "finestra": {"da": str(d0), "a": str(d1), "nome": nome_finestra(d0, d1)},
        "esito": "passa", "avviato_utc": avvio, "durata_s": round(time.time() - t0, 2),
        "picco_memoria_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "prova": prova, "dati_step_1": dati, "codice": codice, "ambiente": ambiente(),
        "config": {k: str(p) for k, p in ing.cfg.file_letti.items()},
        "parametri": ing.cfg.comune["input"].dati, "parametri_asset": ing.cfg.attivo["input"].dati,
        "taglio_utc": ing.cfg.comune["taglio_utc"], "fonti": ing.fonti, "uscite": uscite, "misure": w.misure,
        "controlli": w.controlli,
    }
    scrivi_json(manifesto, cartella / "manifest.json")
    LOG.info("step 2 %s %s → %s: %d righe × %d colonne, %.1f s", asset, nome_finestra(d0, d1), cartella,
             w.righe, w.colonne, time.time() - t0)
    return cartella
