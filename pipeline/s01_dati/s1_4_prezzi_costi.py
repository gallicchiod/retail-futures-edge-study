"""Step 3 — preparazione al labeling: ``prep.parquet``, ``interfaccia.json`` e i sette controlli su un bersaglio piantato.

Legge lo step 1 dell'asset (prezzi non corretti, correzioni ai roll e alle pause, quote del contratto negoziato) e lo
step 2 (stessa griglia: ts e atr_pct si confrontano al bit; gli input servono ai controlli 4 e 5). Scrive, sulla stessa
griglia: log OHLC aggiustati (serie R), atr_pct e atr60_pct, il contratto negoziato della riga e, per quello, mid non
corretto, moltiplicatore, tick, tariffa e costo e mezzo spread per lato in frazione del nozionale (REGOLA_COSTI). Un
costo assente ha il suo motivo scritto nella riga; nessun costo inventato o copiato da un altro contratto.

Tempi: la decisione è alla chiusura della riga t (ts + 1 minuto), l'esecuzione all'open della riga t+1, al costo della
riga t (l'ultima quota uscita entro la chiusura di t).

Blocchi (tetto di 3 GB per processo, decisione di Dennis del 12/10/2026): le colonne di prezzo, atr_pct e atr60_pct si
calcolano negli stessi blocchi dello step 2 (``comune.json → input.blocchi``: stessi inizi, stesso riscaldamento),
così atr_pct coincide al bit con quello dello step 2 anche sulla storia intera; atr60_pct guarda 839 righe indietro,
meno del riscaldamento, ed è identico al calcolo dall'inizio. Il contratto negoziato, le quote e i costi si calcolano
in un passaggio solo su tutta la finestra (il riconoscimento delle quote ha memoria; sono poche colonne). L'uscita si
scrive a flusso, un row group per mese.

Filtro dei calcoli che guardano avanti (decisione di Dennis del 18/10/2026, nota di chiarimento B4): il bersaglio
piantato close(t+h) > open(t+1) con la sua quota di uno, i campioni casuali di c1 e c2, gli addestramenti e le AUC di c4 e
c5, c6, il segno del lordo di c7 e la diagnostica del volume al roll usano SOLO righe con istante < ``comune.json →
prep.controlli_fino_a``. Le righe da quell'istante in poi non arrivano ai controlli: ``leggi_prep`` le scarta alla lettura,
ma «non lette» sarebbe inesatto. Con le statistiche del piè di pagina pyarrow salta i row group tutti da quell'istante in
poi, mentre quello che lo contiene lo decodifica per intero (il prep ha un row group per mese) e ne scarta le righe dopo
l'istante prima di restituire la tabella: restano in memoria un momento e non entrano mai in un calcolo. ``controlli_piantati``
si ferma se ne riceve una; le ultime ``h`` righe prima dell'istante hanno etichetta NaN (la loro finestra uscirebbe).
Restano calcolate su tutte le righe le colonne del prep (log OHLC, ATR, contratto negoziato, quote, costi), i controlli
d'integrità e le statistiche dei costi del manifest, che non guardano avanti. Chiave obbligatoria,
nessun default (una chiave assente ferma lo step: un filtro dimenticato aprirebbe il periodo chiuso); il mese dei controlli
(``--confronto``) deve cadere per intero prima di quell'istante. Con l'istante oltre l'ultima riga della finestra il filtro
non toglie niente e ``prep.parquet``, ``interfaccia.json`` e ``controlli.json`` sono identici al bit a quelli di prima del
filtro; nel manifest si aggiunge la voce ``controlli_fino_a`` (e la chiave omonima nel dump dei ``parametri`` di prep).

Oscuramento dei prezzi (nota di chiarimento del 18/10/2026, B2-B3; NOTA2 D3 punto 2). È un'altra cosa dal filtro: il filtro
toglie righe ai calcoli che guardano avanti, l'oscuramento toglie numeri a ciò che si STAMPA. ``comune.json →
conferma.oscura_prezzi_dal`` (istante ISO con fuso, chiave obbligatoria, ``step1_dati.oscura_prezzi_dal_ns``) lo fissa;
``esegui`` la legge prima di leggere un dato e la passa ai calcoli (``oscura_dal_ns``, ``None`` solo per chi chiama le
funzioni a mano, nei test). La tariffa per lato in bps si inverte nel prezzo, e così il mezzo spread di un tick: per questo
nei messaggi del controllo sull'intervallo atteso della tariffa minimo e massimo si stampano solo sulle righe prima
dell'istante (per le altre, il numero delle righe e di quelle fuori intervallo, mai in che verso), e nelle statistiche dei
costi per mese (``misure.per_mese``, ``costi_in_testa.giro_bps_mediano_per_mese``) le tre mediane in bps dei mesi che
hanno righe dall'istante in poi sono ``None``, con ``prezzi_oscurati`` vero; restano i conteggi e i motivi. I controlli
girano e fermano lo step come prima; ``prep.parquet``, ``interfaccia.json`` e ``controlli.json`` non cambiano; per i mesi
senza righe oscurate ogni voce è identica a prima. ``misure.oscuramento`` dice l'istante e quanti mesi si sono oscurati.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
import resource
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pac
import pyarrow.parquet as pq

from pipeline.s02_ingressi import step2_input as S2
from pipeline.comune import costi as K
from pipeline.comune import taglio as T
from pipeline.comune.calendario import Calendario
from pipeline.comune.config import RADICE_REPO, Config, ConfigError, carica, sha256_file
from pipeline.comune.manifesto import FlussoSha, ambiente, scrivi_json, versione_codice
from pipeline.s02_ingressi.input import fe
from pipeline.s02_ingressi.input.serie import Serie
from pipeline.s01_dati.prep import colonne as C
from pipeline.s01_dati.prep import controlli as Q
from pipeline.s01_dati.prep import negoziato as N
from pipeline.s01_dati.prep.piantato import Prezzi, RendimentoH
from pipeline.s01_dati.s1_2_continui import NOME_STEP as STEP_1
from pipeline.s01_dati.s1_2_continui import nome_finestra, oscura_prezzi_dal_ns

LOG = logging.getLogger("pipeline.step3")
NOME_STEP = "3_prep"
COLONNE_COSTI = ["ts", "close", "contratto", "sessione", "q_bid", "q_ask", "q_instrument_id", "q_ok_ordine",
                 "q_ok_griglia", "q_ok_banda", "q_ok_spread", "q_ok_eta", "q_contratto"]
COLONNE_PREZZI = ["ts", "open", "high", "low", "close", "volume", "riempito", "roll", "dopo_pausa", "agg_roll",
                  "agg_pausa", "sessione", "min_sessione", "contratto"]
COLONNE_1 = list(dict.fromkeys(COLONNE_PREZZI + COLONNE_COSTI + ["q_eta_s"]))
COLONNE_CONTROLLI = ["ts", "sessione", "min_sessione", "riempito", "roll", "contratto_ricerca", "lo", "lh", "ll", "lc",
                     "costo_lato", "mezzo_spread"]


class ControlloFallito3(RuntimeError):
    """Un controllo dello step 3 non è passato."""


def _controllo(controlli: list[dict], nome: str, ok: bool, dettaglio: str) -> None:
    controlli.append({"controllo": nome, "esito": "passa" if ok else "fallisce", "dettaglio": dettaglio})
    if not ok:
        raise ControlloFallito3(f"{nome}: {dettaglio}")


# ------------------------------------------------------------------------------------------------ ingressi
def cartella(cfg: Config, asset: str, step: str, d0: dt.date, d1: dt.date, c: str) -> Path:
    return RADICE_REPO / cfg.comune["radice_uscite"] / asset / step / nome_finestra(d0, d1) / c


def controlla_step2(c: Path, ufficiale: bool) -> dict:
    """input.parquet dello step 2: esito passa, sha uguale al manifesto e, per le uscite ufficiali, verifica passata."""
    try:
        man = json.loads((c / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"step 2 assente o illeggibile: {c} ({e})") from e
    if man.get("esito") != "passa":
        raise ConfigError(f"{c}: lo step 2 non è passato")
    p = c / "input.parquet"
    sha = sha256_file(p)
    if sha != man["uscite"]["input.parquet"]["sha256"]:
        raise ConfigError(f"{p}: sha256 diverso dal manifesto dello step 2")
    ver = None
    if ufficiale:
        if man.get("prova"):
            raise ConfigError(f"{c}: uscite di prova dello step 2, non ufficiali")
        try:
            ver = json.loads((c / "verifica.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise ConfigError(f"{c}: verifica dello step 2 assente ({e})") from e
        if not ver.get("passa"):
            raise ConfigError(f"{c}: la verifica dello step 2 non è passata")
    return {"percorso": str(p), "sha256": sha, "catalogo": str(c / "catalogo.json"),
            "commit_step_2": man["codice"]["commit"], "dati_step_1": man["dati_step_1"],
            "verifica_step_2_passata": None if ver is None else bool(ver.get("passa"))}


@dataclass
class Ingressi3:
    """Tutto ciò che lo step 3 legge, già controllato (lo step 1 si legge per blocco, dal file)."""

    cfg: Config
    d0: dt.date
    d1: dt.date
    taglio: int
    cal: Calendario
    tariffa: K.Tariffa
    p_minuto: Path
    p_input: Path
    p_catalogo: Path
    fonti: list[dict]


def prepara(asset: str, d0: dt.date, d1: dt.date, dati: str, input_: str, ufficiale: bool) -> Ingressi3:
    """Config sigillate, step 1 e step 2 controllati, tariffa del contratto negoziato dal lettore ufficiale."""
    cfg = carica(asset)
    taglio = T.taglio_ns(cfg.comune["taglio_utc"])
    info1 = S2.controlla_step1(cartella(cfg, asset, STEP_1, d0, d1, dati), ufficiale)
    info2 = controlla_step2(cartella(cfg, asset, S2.NOME_STEP, d0, d1, input_), ufficiale)
    if info2["dati_step_1"] != dati:
        raise ConfigError(f"lo step 2 {input_} viene dallo step 1 {info2['dati_step_1']}, non da {dati}")
    cal = Calendario.da_config(cfg.calendario, cfg.attivo["calendario"]["gruppo"])
    tar = K.tariffa(cfg, cfg.attivo["negoziato"]["voce_costi"])
    fonti = [{"ruolo": f"step 1 di {asset}", **info1}, {"ruolo": f"step 2 di {asset}", **info2},
             {"ruolo": "costi", "percorso": str(cfg.comune["fonti"]["costi"]["file"]), "sha256": tar.sha256_costi}]
    return Ingressi3(cfg=cfg, d0=d0, d1=d1, taglio=taglio, cal=cal, tariffa=tar, p_minuto=Path(info1["percorso"]),
                     p_input=Path(info2["percorso"]), p_catalogo=Path(info2["catalogo"]), fonti=fonti)


Fonte1 = Callable[[list[str], dt.date, dt.date], pa.Table]


def fonte_da_file(p: Path) -> Fonte1:
    """Righe dello step 1 con sessione in [da, a], solo le colonne chieste (row group per mese)."""
    def leggi(colonne: list[str], da: dt.date, a: dt.date) -> pa.Table:
        try:
            mancanti = sorted(set(colonne) - set(pq.read_schema(p).names))
        except OSError as e:
            raise ConfigError(f"{p}: schema non leggibile ({e})") from e
        if mancanti:
            raise ConfigError(f"{p}: colonne assenti {mancanti}: uscite dello step 1 di un codice precedente, rifare "
                              "lo step 1")
        try:
            return pq.read_table(p, columns=colonne, filters=[("sessione", ">=", da), ("sessione", "<=", a)])
        except OSError as e:
            raise ConfigError(f"{p}: lettura fallita ({e})") from e
    return leggi


def fonte_da_tabella(tab: pa.Table) -> Fonte1:
    """Come ``fonte_da_file`` su un minuto dello step 1 in memoria (test dello spostamento)."""
    g = tab.column("sessione").cast(pa.int32()).to_numpy()

    def leggi(colonne: list[str], da: dt.date, a: dt.date) -> pa.Table:
        m = (g >= np.datetime64(da, "D").astype(np.int64)) & (g <= np.datetime64(a, "D").astype(np.int64))
        return tab.select(colonne).filter(pa.array(m))
    return leggi


# ------------------------------------------------------------------------------------------------ calcolo
def _sulla_griglia(x: np.ndarray, tick: float, tol: float) -> np.ndarray:
    q = x / tick
    return np.abs(q - np.round(q)) <= tol


def _codici(col: pa.ChunkedArray) -> np.ndarray:
    """Colonna di stringhe → array object che riusa le poche stringhe distinte (nessun oggetto per riga)."""
    d = col.cast(pa.string()).combine_chunks().dictionary_encode()
    return np.array(d.dictionary.to_pylist(), dtype=object)[d.indices.to_numpy(zero_copy_only=False)]


@dataclass
class Costi:
    """Contratto negoziato, quote e costi su tutta la finestra (un passaggio solo)."""

    ts: np.ndarray
    sessione: np.ndarray
    contratti: list[dict]
    negoziato: np.ndarray
    codice_q: np.ndarray
    ha_q: np.ndarray
    cc: dict[str, np.ndarray]
    costo: np.ndarray


def _dettaglio_tariffa(bps: np.ndarray, ts_u: np.ndarray, dentro: np.ndarray, oscura_dal_ns: int | None) -> str:
    """Dettaglio del controllo sull'intervallo atteso della tariffa. La tariffa per lato in bps è tariffa / (prezzo ×
    moltiplicatore): minimo e massimo si invertono nel prezzo, e dalle righe con istante ≥ ``oscura_dal_ns`` non si
    stampano. Di quelle restano il numero e quante cadono fuori intervallo (mai in che verso: direbbe da che parte è il
    prezzo). Senza righe oscurate il testo è quello di sempre."""
    def minimo_massimo(x: np.ndarray) -> str:
        return f"min {float(x.min()) if x.size else None}, max {float(x.max()) if x.size else None}"
    dopo = np.zeros(ts_u.shape, bool) if oscura_dal_ns is None else ts_u >= oscura_dal_ns
    if not dopo.any():
        return minimo_massimo(bps)
    istante = str(pd.Timestamp(int(oscura_dal_ns), tz="UTC"))
    return (f"{minimo_massimo(bps[~dopo])} sulle righe prima di {istante}; dal {istante}: {int(dopo.sum())} righe con "
            f"quota usabile, {int((~dentro[dopo]).sum())} fuori intervallo (minimo e massimo non stampati)")


def costi_finestra(cfg: Config, tab: pa.Table, tar: K.Tariffa, cal: Calendario, d0: dt.date, d1: dt.date,
                   taglio: int, controlli: list[dict], oscura_dal_ns: int | None = None) -> Costi:
    """Contratto negoziato della riga (calendario fissato dalle specifiche), consegna delle quote riconosciuta in modo
    causale, quota usabile, costi per lato e i controlli sui costi. ``oscura_dal_ns``: vedi ``_dettaglio_tariffa``."""
    par = cfg.comune["prep"]
    neg = cfg.attivo["negoziato"]
    ts = tab.column("ts").cast(pa.int64()).to_numpy()
    T.verifica(ts, taglio, "minuto dello step 1")
    _controllo(controlli, "righe ordinate e uniche", bool(np.all(np.diff(ts) > 0)), f"{ts.size} righe")
    contratti = N.calendario_negoziato(neg["contratto_negoziato"], neg["radice"], cal, d0, d1,
                                       ricerca=(cfg.attivo["ricerca"]["radice"], _codici(tab.column("contratto")), ts))
    negoziato = N.contratto_negoziato(ts, contratti)

    def col(nome: str) -> np.ndarray:
        return tab.column(nome).to_numpy(zero_copy_only=False)
    bid, ask, q_inst = col("q_bid").astype(np.float64), col("q_ask").astype(np.float64), col("q_instrument_id")
    ha_q = q_inst >= 0
    q_ok = ha_q & col("q_ok_ordine") & col("q_ok_griglia") & col("q_ok_banda") & col("q_ok_spread") & col("q_ok_eta")
    mid_q = (bid + ask) / 2.0
    noto = _codici(tab.column("q_contratto")).astype(str)      # contratto noto dal simbolo: seconda fonte ai roll
    seconda = noto != ""
    _controllo(controlli, "seconda fonte ai roll sul contratto negoziato della riga",
               bool(np.all(noto[seconda] == negoziato[seconda].astype(str))), f"{int(seconda.sum())} righe")
    riconosciuto = N.riconosci_quote(q_inst, q_ok & ~seconda, mid_q, col("close").astype(np.float64),
                                     _codici(tab.column("contratto")), cfg.attivo["ricerca"]["radice"], neg["radice"],
                                     tar.tick, par["quote"])
    codice_q = N.con_codici_noti(riconosciuto, noto, q_inst)
    cc = N.costi_per_riga(negoziato, codice_q, ha_q, q_ok, bid, ask, tar.tick)
    costo = K.costo_lato(cfg, tar.voce, cc["mid"], ts)   # ts: l'errore di un prezzo fuori banda dice la riga, mai il prezzo
    u = cc["quota_usabile"]
    tol = float(cfg.comune["dati"]["tolleranza_griglia_tick"])
    _controllo(controlli, "bid e ask delle quote usate sulla griglia del tick e nella banda",
               bool(np.all(_sulla_griglia(bid[u], tar.tick, tol) & _sulla_griglia(ask[u], tar.tick, tol)
                           & (cc["mid"][u] >= tar.banda[0]) & (cc["mid"][u] <= tar.banda[1]))),
               f"{int(u.sum())} righe con quota usabile")
    _controllo(controlli, "mezzo spread ≥ mezzo tick", bool(np.all(cc["mezzo_spread"][u] * cc["mid"][u] >= tar.tick / 2 * (1 - 1e-12))),
               "pavimento di 1 tick (REGOLA_COSTI, punto 4)")
    bps = costo[u] * 1e4
    lo_b, hi_b = tar.intervallo_atteso_bps_lato
    nell_intervallo = (bps >= lo_b) & (bps <= hi_b)
    _controllo(controlli, f"tariffa per lato nell'intervallo atteso di COSTI_IBKR [{lo_b}, {hi_b}] bps",
               bool(np.all(nell_intervallo)), _dettaglio_tariffa(bps, ts[u], nell_intervallo, oscura_dal_ns))
    _controllo(controlli, "costo assente solo con un motivo", bool(np.all((np.isfinite(costo)) == u)
                                                                   and np.all((cc["motivo_senza_costo"] == "") == u)),
               "ogni riga senza costo ha il suo motivo")
    sess = tab.column("sessione").cast(pa.int32()).to_numpy().astype("datetime64[D]")
    return Costi(ts=ts, sessione=sess, contratti=contratti, negoziato=negoziato, codice_q=codice_q, ha_q=ha_q, cc=cc,
                 costo=costo)


def misure_costi(c: Costi, oscura_dal_ns: int | None = None) -> dict:
    """Conti e mediane dei costi, per mese di sessione.

    I mesi con righe dall'istante ``oscura_dal_ns`` (``conferma.oscura_prezzi_dal``) in poi hanno le tre mediane in bps a
    ``None`` e ``prezzi_oscurati`` vero: la mediana della tariffa in bps si inverte nel prezzo (tariffa / (prezzo ×
    moltiplicatore)), e così quella del mezzo spread (di norma un tick) e del giro. Di quei mesi restano righe, righe con
    costo e motivi, che sono conteggi. Gli altri mesi sono identici a prima."""
    u = c.cc["quota_usabile"]
    motivi = pd.Series(c.cc["motivo_senza_costo"]).value_counts().to_dict()
    mesi = c.sessione.astype("datetime64[M]")
    per_mese = {}
    for m_ in np.unique(mesi):
        sel = mesi == m_
        uu = u & sel
        oscurato = oscura_dal_ns is not None and bool(np.any(c.ts[sel] >= oscura_dal_ns))
        voce = {
            "righe": int(sel.sum()), "con_costo": int(uu.sum()),
            "mezzo_spread_bps_mediana": float(np.median(c.cc["mezzo_spread"][uu]) * 1e4) if uu.any() else None,
            "tariffa_lato_bps_mediana": float(np.median(c.costo[uu]) * 1e4) if uu.any() else None,
            "giro_bps_mediana": float(np.median(2 * (c.costo[uu] + c.cc["mezzo_spread"][uu])) * 1e4) if uu.any() else None,
            "motivi": pd.Series(c.cc["motivo_senza_costo"][sel]).value_counts().to_dict()}
        if oscurato:
            voce = {**voce, "mezzo_spread_bps_mediana": None, "tariffa_lato_bps_mediana": None,
                    "giro_bps_mediana": None, "prezzi_oscurati": True}
        per_mese[str(m_)] = voce
    return {"righe": int(c.ts.size), "con_costo": int(u.sum()),
            "motivi_senza_costo": {str(k): int(v) for k, v in motivi.items()}, "per_mese": per_mese,
            "contratti_delle_quote": pd.Series(c.codice_q[c.ha_q]).value_counts().to_dict(),
            "contratti_negoziati": pd.Series(c.negoziato).value_counts().to_dict(),
            "righe_con_contratto_quote_diverso_dal_negoziato":
                int((c.ha_q & (c.codice_q != "") & (c.codice_q != c.negoziato)).sum()),
            "oscuramento": None if oscura_dal_ns is None else {
                "dal_utc": str(pd.Timestamp(int(oscura_dal_ns), tz="UTC")), "dal_ns": int(oscura_dal_ns),
                "righe_dal_istante": int(np.count_nonzero(c.ts >= oscura_dal_ns)),
                "mesi_oscurati": [m for m, v in per_mese.items() if v.get("prezzi_oscurati")]}}


def tabella_blocco(cfg: Config, minuto: pa.Table, inizio: dt.date, c: Costi, da_riga: int, tar: K.Tariffa
                   ) -> tuple[pa.Table, np.ndarray]:
    """Colonne di prep delle righe del blocco (sessione ≥ ``inizio``), calcolate sul tratto letto con riscaldamento;
    le colonne dei costi vengono da ``c`` a partire dalla riga ``da_riga`` della finestra. Restituisce anche atr60_pct
    di tutto il tratto (per la misura del riscaldamento)."""
    par = cfg.comune["prep"]
    s = Serie.da_tabella(minuto)
    lo, lh, ll, lc = s.log_prezzi("R")
    _o, _h, _l, cP = s.prezzi("P")
    atr_pct = (100.0 * fe.atr_p(s, int(cfg.comune["input"]["fe"]["atr"])) / cP).astype(np.float32)
    a60 = C.atr60_pct(s, int(par["atr60"]["righe_finestra"]), int(par["atr60"]["finestre"]))
    k = np.flatnonzero(s.sessione >= np.datetime64(inizio, "D"))
    n = int(k.size)
    sl = slice(da_riga, da_riga + n)
    if not np.array_equal(s.ts[k], c.ts[sl]):
        raise ControlloFallito3(f"blocco da {inizio}: ts diverso da quello dello step 1 letto per i costi")
    cc = c.cc
    tab = pa.table({
        "ts": pa.array(s.ts[k], pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
        "sessione": pa.array(s.sessione[k], pa.date32()),
        "min_sessione": pa.array(minuto.column("min_sessione").to_numpy()[k], pa.int16()),
        "riempito": pa.array(s.riempito[k]), "roll": pa.array(s.roll[k]), "dopo_pausa": pa.array(s.dopo_pausa[k]),
        "contratto_ricerca": pa.array(s.contratto[k], pa.string()).dictionary_encode(),
        "lo": pa.array(lo[k], pa.float64()), "lh": pa.array(lh[k], pa.float64()), "ll": pa.array(ll[k], pa.float64()),
        "lc": pa.array(lc[k], pa.float64()),
        "atr_pct": pa.array(atr_pct[k], pa.float32()), "atr60_pct": pa.array(a60[k].astype(np.float32), pa.float32()),
        "contratto_negoziato": pa.array(c.negoziato[sl], pa.string()).dictionary_encode(),
        "contratto_quote": pa.array(c.codice_q[sl], pa.string()).dictionary_encode(),
        "quota_usabile": pa.array(cc["quota_usabile"][sl]),
        "motivo_senza_costo": pa.array(cc["motivo_senza_costo"][sl], pa.string()).dictionary_encode(),
        "mid": pa.array(cc["mid"][sl], pa.float64()), "spread": pa.array(cc["spread"][sl], pa.float64()),
        "tick": pa.array(np.full(n, tar.tick), pa.float64()),
        "moltiplicatore": pa.array(np.full(n, tar.moltiplicatore), pa.float64()),
        "tariffa_lato_usd": pa.array(np.full(n, tar.tariffa_lato_usd), pa.float64()),
        "costo_lato": pa.array(c.costo[sl], pa.float64()), "mezzo_spread": pa.array(cc["mezzo_spread"][sl], pa.float64()),
    })
    return tab, a60


@dataclass
class Calcolo3:
    """Costi già calcolati sulla finestra e il generatore dei blocchi di prep (si consuma una volta)."""

    costi: Costi
    controlli: list[dict]
    misure: dict
    blocchi: Iterator[pa.Table]


def calcola(cfg: Config, fonte: Fonte1, tar: K.Tariffa, cal: Calendario, d0: dt.date, d1: dt.date,
            taglio: int, oscura_dal_ns: int | None = None) -> Calcolo3:
    """Costi in un passaggio, poi le colonne di prep per blocco (generatore: i controlli dei blocchi e le loro misure
    si aggiungono a ``controlli`` e ``misure`` mentre si consuma). ``oscura_dal_ns``: l'istante da cui messaggi e
    statistiche dei costi non stampano prezzi (``conferma.oscura_prezzi_dal``; ``esegui`` lo passa sempre)."""
    t0 = time.time()
    controlli: list[dict] = []
    c = costi_finestra(cfg, fonte(COLONNE_COSTI, d0, d1), tar, cal, d0, d1, taglio, controlli, oscura_dal_ns)
    misure = misure_costi(c, oscura_dal_ns)
    pb = cfg.comune["input"]["blocchi"]
    elenco = S2.blocchi(d0, d1, int(pb["mesi"]), int(pb["riscaldamento_giorni"]))

    def genera() -> Iterator[pa.Table]:
        riga, per_blocco = 0, []
        for b in elenco:
            minuto = fonte(COLONNE_PREZZI, b.da, b.fine)
            if minuto.num_rows == 0:
                raise ConfigError(f"blocco {b.inizio} → {b.fine}: nessuna riga dello step 1")
            tab, a60 = tabella_blocco(cfg, minuto, b.inizio, c, riga, tar)
            if not per_blocco:
                misure["atr60_riscaldamento_righe"] = int(np.argmax(np.isfinite(a60))) if np.isfinite(a60).any() else None
            per_blocco.append({"inizio": str(b.inizio), "fine": str(b.fine), "dati_da": str(b.da),
                               "righe_calcolate": minuto.num_rows, "righe_scritte": tab.num_rows})
            riga += tab.num_rows
            T.verifica(tab.column("ts").cast(pa.int64()).to_numpy(), taglio, "uscita prep.parquet")
            yield tab
        _controllo(controlli, "ts uguale a quello dello step 1, blocco per blocco", riga == c.ts.size,
                   f"{riga} righe scritte in {len(per_blocco)} blocchi su {c.ts.size}")
        misure["blocchi"] = per_blocco
        misure["secondi"] = round(time.time() - t0, 2)
    return Calcolo3(costi=c, controlli=controlli, misure=misure, blocchi=genera())


@dataclass
class Scritto3:
    """Esito della scrittura a flusso di prep.parquet."""

    sha256: str
    byte: int
    righe: int
    schema: pa.Schema


def scrivi_a_flusso(parti: Iterator[pa.Table], percorso: Path | None) -> Scritto3:
    """Scrive (o, senza percorso, misura soltanto) prep.parquet a flusso, un row group per mese di sessione. Se un
    blocco fallisce, il file temporaneo si cancella: nessuna uscita parziale."""
    flusso = FlussoSha(percorso)
    try:
        scrittore, schema, righe = None, None, 0
        for tab in parti:
            if scrittore is None:
                schema = tab.schema
                scrittore = pq.ParquetWriter(flusso, schema, compression="snappy", use_dictionary=True,
                                             write_statistics=True)
            elif tab.schema != schema:
                raise ConfigError("blocchi con schema diverso")
            mesi = tab.column("sessione").cast(pa.int32()).to_numpy().astype("datetime64[D]").astype("datetime64[M]")
            tagli = np.flatnonzero(np.diff(mesi.astype(np.int64))) + 1
            for x, z in zip(np.r_[0, tagli], np.r_[tagli, tab.num_rows]):
                scrittore.write_table(tab.slice(int(x), int(z - x)), row_group_size=int(z - x))
            righe += tab.num_rows
        if scrittore is None:
            raise ConfigError("nessun blocco calcolato")
        scrittore.close()
        sha, n_byte = flusso.chiudi()
    except BaseException:
        flusso.scarta()
        raise
    return Scritto3(sha256=sha, byte=n_byte, righe=righe, schema=schema)


def calcola_da(ing: Ingressi3, oscura_dal_ns: int | None = None) -> Calcolo3:
    """``calcola`` sugli ingressi preparati, leggendo lo step 1 dal file."""
    return calcola(ing.cfg, fonte_da_file(ing.p_minuto), ing.tariffa, ing.cal, ing.d0, ing.d1, ing.taglio,
                   oscura_dal_ns)


def tabella_intera(calc: Calcolo3) -> pa.Table:
    """Tutti i blocchi in una tabella (solo per finestre corte: test dello spostamento)."""
    return pa.concat_tables(list(calc.blocchi))


def volume_al_roll(cfg: Config, contratti: list[dict], cal: Calendario, d0: dt.date, d1: dt.date,
                   taglio: int, fino_ns: int, letture: dict | None = None) -> list[dict]:
    """Richiesta di Dennis per la regola di roll (quadro_dati, 28/09): nel giorno di roll il contratto nuovo ha già più
    volume del vecchio? Si SEGNALA, non si sposta la regola. Volumi di sessione dai grezzi IBKR TRADES per contratto;
    IBKR non serve i contratti scaduti da più di un anno, quindi per i roll più vecchi la misura manca e lo si scrive.

    Si misurano solo i giorni di roll la cui sessione finisce prima di ``fino_ns`` (``prep.controlli_fino_a``): per gli
    altri la voce resta nell'elenco con i valori nulli e la nota, senza leggere un file né il calendario (nota di
    chiarimento 18/10/2026, B4). La sessione di un giorno di roll G finisce prima di G + 1 alle 00:00 UTC.

    I file IBKR del periodo chiuso non si leggono (Dennis, 31/10): ``_leggi_contratto`` non apre i file la cui finestra
    comincia dopo il taglio e si ferma alla prima riga ≥ taglio negli altri. Se ``letture`` è un dizionario, vi si
    registrano (senza duplicati) i file letti con sha256 dei byte letti, i file non aperti per nome e le righe escluse:
    il chiamante li scrive nelle fonti del manifest. Il valore restituito non cambia."""
    from pipeline.s01_dati.misura_volume import _leggi_contratto
    cartella_ibkr = Path(cfg.attivo["input"]["confronto_volume"]["cartella"])
    out = []
    for vecchio, nuovo in zip(contratti[:-1], contratti[1:]):
        g = dt.date.fromisoformat(vecchio["data_roll"])
        if not (d0 <= g <= d1):
            continue
        voce = {"giorno_di_roll": str(g), "vecchio": vecchio["contratto"], "nuovo": nuovo["contratto"]}
        if pd.Timestamp((g + dt.timedelta(days=1)).isoformat(), tz="UTC").value > fino_ns:
            out.append({**voce, "volume_vecchio": None, "volume_nuovo": None, "nuovo_ha_gia_piu_volume": None,
                        "nota": "la sessione del giorno di roll non finisce prima di prep.controlli_fino_a: misura non "
                                "calcolata (periodo di conferma chiuso)"})
            continue
        E, _lab, _att = cal.griglia(g, g)
        T.verifica(E, fino_ns, f"volume al roll del {g}")
        mancano = [voce[chi] for chi in ("vecchio", "nuovo") if not any(cartella_ibkr.glob(f"{voce[chi]}_*.csv"))]
        if mancano:
            out.append({**voce, "volume_vecchio": None, "volume_nuovo": None, "nuovo_ha_gia_piu_volume": None,
                        "nota": f"nessun file IBKR TRADES per {mancano}: misura non disponibile"})
            continue
        for chi in ("vecchio", "nuovo"):
            # le righe IBKR dal taglio dei controlli in poi si scartano alla lettura (il lettore le conta e le esclude)
            serie, letti, info = _leggi_contratto(cartella_ibkr, voce[chi], min(taglio, fino_ns))
            if letture is not None:
                _registra_letture(letture, letti, info)
            idx = serie.index.to_numpy()
            voce[f"volume_{chi}"] = float(serie.to_numpy()[(idx >= E[0]) & (idx <= E[-1])].sum())
        voce["nuovo_ha_gia_piu_volume"] = voce["volume_nuovo"] > voce["volume_vecchio"]
        out.append(voce)
    return out


def _registra_letture(letture: dict, letti: list[dict], info: dict) -> None:
    """Accumula in ``letture`` i file IBKR letti e non aperti di una chiamata a ``_leggi_contratto`` (senza duplicati)."""
    visti = letture.setdefault("file_letti", {})
    for v in letti:
        visti[v["file"]] = v
    non = letture.setdefault("file_non_aperti_per_nome", {})
    for v in info["file_non_aperti_per_nome"]:
        non[v["file"]] = v


def fonti_ibkr(letture: dict) -> tuple[list[dict], dict]:
    """(voci per le fonti del manifest, riepilogo per le misure): un file per voce, con lo sha256 dei byte letti, le
    righe lette e le righe escluse; più l'elenco dei file non aperti. Liste ordinate per percorso."""
    d_letti = letture["file_letti"] if "file_letti" in letture else {}
    d_non = letture["file_non_aperti_per_nome"] if "file_non_aperti_per_nome" in letture else {}
    letti = [d_letti[k] for k in sorted(d_letti)]
    non = [d_non[k] for k in sorted(d_non)]
    voci = [{"ruolo": f"IBKR TRADES {Path(v['file']).name}", "percorso": v["file"], "sha256": v["sha256"],
             "sha256_di": "byte letti" if not v["letto_per_intero"] else "file intero", "righe_lette": v["righe"],
             "righe_oltre_il_taglio_escluse": v["righe_oltre_il_taglio"]} for v in letti]
    riepilogo = {"file_letti": len(letti), "file_letti_per_intero": sum(1 for v in letti if v["letto_per_intero"]),
                 "file_letti_fino_al_taglio": sum(1 for v in letti if not v["letto_per_intero"]),
                 "righe_oltre_il_taglio_escluse": sum(v["righe_oltre_il_taglio"] for v in letti),
                 "file_non_aperti_per_nome": non,
                 "nota": "le righe dal taglio in poi dei file IBKR non si leggono (Dennis, 31/10): le righe escluse sono "
                         "al più una per file, quella che fa fermare la lettura"}
    return voci, riepilogo


# ------------------------------------------------------------------------------------------------ filtro dei controlli
def controlli_fino_a_ns(cfg: Config) -> int:
    """Istante (ns UTC) prima del quale stanno le sole righe ammesse nei calcoli che guardano avanti.

    Viene da ``comune.json → prep.controlli_fino_a``: istante ISO con fuso, chiave obbligatoria (una chiave assente
    ferma lo step, nessun default). Le righe con istante ≥ di questo non entrano nel bersaglio piantato, nella sua quota
    di uno, nei campioni casuali di c1 e c2, negli addestramenti e nelle AUC di c4 e c5, in c6, nel segno del lordo di c7
    né nella diagnostica del volume al roll (nota di chiarimento del 18/10/2026, B4). Se è ≥ della fine della finestra
    il filtro non toglie niente."""
    testo = cfg.comune["prep"]["controlli_fino_a"]
    if not isinstance(testo, str):
        raise ConfigError(f"comune.json: prep.controlli_fino_a deve essere un istante ISO con fuso, non {testo!r}")
    try:
        return T.taglio_ns(testo)
    except (ValueError, OverflowError, T.TaglioViolato) as e:      # OverflowError: oltre l'anno 2262, fuori dai ns
        raise ConfigError(f"comune.json: prep.controlli_fino_a «{testo}» non è un istante ISO con fuso ({e})") from e


def verifica_mese_dei_controlli(mese: str, fino_ns: int) -> None:
    """Errore duro se il mese dei controlli (AAAA-MM) non cade per intero prima di ``fino_ns``: il mese successivo
    deve cominciare, alle 00:00 UTC, non dopo ``prep.controlli_fino_a``. Una sessione di etichetta G finisce prima di
    G + 1 alle 00:00 UTC, quindi il mese chiuso così non ha nessuna riga dal taglio in poi."""
    if not isinstance(mese, str) or re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", mese) is None:
        raise ConfigError(f"mese dei controlli «{mese}» non valido: serve AAAA-MM")
    try:
        fine_ns = int((pd.Timestamp(mese + "-01", tz="UTC") + pd.DateOffset(months=1)).value)
    except (ValueError, OverflowError) as e:                       # anno fuori dai limiti dei ns (1678-2262)
        raise ConfigError(f"mese dei controlli «{mese}» non valido: fuori dai limiti degli istanti ({e})") from e
    if fine_ns > fino_ns:
        raise ConfigError(f"il mese dei controlli {mese} finisce il {pd.Timestamp(fine_ns, tz='UTC')}, dopo "
                          f"prep.controlli_fino_a ({pd.Timestamp(fino_ns, tz='UTC')}): il mese deve cadere per intero prima")


# ------------------------------------------------------------------------------------------------ controlli c1-c7
def leggi_prep(p: Path, fino_ns: int) -> pa.Table:
    """Le colonne di prep.parquet che servono ai controlli sul bersaglio piantato, SOLO le righe con ``ts`` <
    ``fino_ns`` (``prep.controlli_fino_a``): le altre non arrivano al chiamante. Non vuol dire che pyarrow non le
    decodifichi: salta, con le statistiche del piè di pagina, i row group tutti da ``fino_ns`` in poi, ma quello che
    contiene ``fino_ns`` lo decodifica per intero (un row group per mese) e ne scarta le righe da ``fino_ns`` in poi."""
    prima = pac.field("ts") < pa.scalar(int(fino_ns), pa.timestamp("ns", tz="UTC"))
    try:
        return pq.read_table(p, columns=COLONNE_CONTROLLI, filters=prima)
    except OSError as e:
        raise ConfigError(f"{p}: lettura fallita ({e})") from e


def controlli_piantati(cfg: Config, prep: pa.Table, p_input: Path, p_catalogo: Path, d0: dt.date, mese: str,
                       verifica_step2: Path) -> dict:
    """I sette controlli sul bersaglio piantato; test nel mese indicato, addestramento nei giorni prima (al più
    ``addestramento_giorni_massimi``, dopo il riscaldamento dall'inizio della finestra; purging in mezzo).

    Solo righe con istante < ``prep.controlli_fino_a``: ``prep`` si legge con ``leggi_prep`` e questa funzione si ferma
    (``TaglioViolato``) se ne trova una dal taglio in poi; il mese di test deve cadere per intero prima del taglio
    (``verifica_mese_dei_controlli``). Il bersaglio piantato, la quota di uno, i campioni casuali e gli addestramenti
    vedono quindi solo quelle righe, e le ultime ``h`` prima del taglio hanno etichetta NaN (la loro finestra uscirebbe)."""
    par = cfg.comune["prep"]
    pc = par["controlli"]
    bp = par["bersaglio_piantato"]
    fino = controlli_fino_a_ns(cfg)
    verifica_mese_dei_controlli(mese, fino)
    ts_prep = prep.column("ts").cast(pa.int64()).to_numpy()
    T.verifica(ts_prep, fino, "controlli sul bersaglio piantato (prep.controlli_fino_a)")
    fam = RendimentoH(h=int(bp["h_minuti"]))
    dichiarati = {"famiglia": bp["famiglia"], "h_minuti": int(bp["h_minuti"])}
    d = prep.column("contratto_ricerca").cast(pa.string()).combine_chunks().dictionary_encode()
    valori = np.array(d.dictionary.to_pylist(), dtype=object)
    rango = np.empty(valori.size, np.int64)
    rango[np.argsort(valori)] = np.arange(valori.size)      # come np.unique(…, return_inverse=True): codici in ordine
    contratto_int = rango[d.indices.to_numpy(zero_copy_only=False)]
    M = Prezzi(ts=ts_prep, contratto=contratto_int.astype(np.int64),
               roll=prep.column("roll").to_numpy(zero_copy_only=False),
               lo=prep.column("lo").to_numpy(), lh=prep.column("lh").to_numpy(), ll=prep.column("ll").to_numpy(),
               lc=prep.column("lc").to_numpy())
    y = fam.calcola(M)
    sess = prep.column("sessione").cast(pa.int32()).to_numpy()
    minuto = prep.column("min_sessione").to_numpy().astype(np.int64)
    giorni = sess.astype("datetime64[D]")
    m0 = np.datetime64(mese + "-01", "D")
    m1 = (m0.astype("datetime64[M]") + 1).astype("datetime64[D]")
    test = np.flatnonzero((giorni >= m0) & (giorni < m1))
    inizio_tr = max(np.datetime64(d0, "D") + int(pc["riscaldamento_addestramento_giorni"]),
                    m0 - int(pc["addestramento_giorni_massimi"]))
    fine_tr = m0 - int(pc["purging_giorni"])
    addestramento = np.flatnonzero((giorni >= inizio_tr) & (giorni < fine_tr))
    k = int(pc["addestramento_max"])
    if addestramento.size > k:
        addestramento = addestramento[np.linspace(0, addestramento.size - 1, k).round().astype(int)]
    if test.size == 0 or addestramento.size == 0:
        raise ConfigError(f"controlli: nessuna riga di test nel {mese} o nessuna di addestramento prima")
    # dagli input si leggono solo le righe dal primo giorno di addestramento alla fine del mese di test
    a, z = int(np.flatnonzero(giorni >= inizio_tr)[0]), int(test[-1]) + 1
    catalogo = json.loads(p_catalogo.read_text(encoding="utf-8"))
    tab = pq.read_table(p_input, filters=[("sessione", ">=", pd.Timestamp(giorni[a]).date()),
                                          ("sessione", "<=", pd.Timestamp(giorni[z - 1]).date())])
    if not tab.column("ts").equals(prep.column("ts").slice(a, z - a)):
        raise ConfigError("input.parquet e prep.parquet non hanno la stessa griglia")
    XA = np.column_stack([tab.column(c).to_numpy() for c in catalogo["colonne"]]).astype(np.float32)
    XC = np.column_stack([tab.column(c).to_numpy() for c in catalogo["gruppi"]["CLOCK"]]).astype(np.float32)
    del tab
    costo = (prep.column("costo_lato").to_numpy() + prep.column("mezzo_spread").to_numpy())
    riempito = prep.column("riempito").to_numpy(zero_copy_only=False)
    hgbp = pc["hgb"]
    ys, ms = y[a:z], minuto[a:z]
    ss = np.unique(sess[a:z], return_inverse=True)[1].astype(np.int64)   # sessioni numerate dentro il tratto letto
    tr_s, te_s = addestramento - a, test - a
    risultati = {
        "bersaglio": {**fam.parametri(), "righe_valide": int(np.isfinite(y).sum()), "quota_di_uno": float(np.nanmean(y)),
                      "mese_di_test": mese, "righe_test": int(test.size), "righe_addestramento": int(addestramento.size),
                      "addestramento": [str(giorni[addestramento[0]]), str(giorni[addestramento[-1]])],
                      "purging_giorni": int(pc["purging_giorni"])},
        "1_definizione_unica": Q.c1(fam, M, dichiarati, int(pc["righe_c1"]), int(pc["seme"])),
        "2_anticipo_e_purging": Q.c2(fam, M, y, int(pc["righe_c2_per_classe"]), int(pc["righe_extra_c2"]),
                                     float(pc["perturbazione_log"]), float(pc["purging_giorni"]) * 1440.0,
                                     int(pc["seme"])),
        "3_spostamento": controllo_spostamento(verifica_step2),
        "4_controllo_negativo": Q.c4(XA, XC, ys, ss, ms, tr_s, te_s, hgbp, pc),
        "5_controllo_positivo": Q.c5(XA, ys, ss, tr_s, te_s, hgbp, pc),
        "6_minuti_veri": Q.c6(fam, M, y, riempito, {"addestramento": addestramento, "test": test}),
        "7_ingresso_eseguibile": Q.c7(fam, M, y, costo),
    }
    risultati["non_verificabili"] = [k_ for k_, v in risultati.items() if isinstance(v, dict) and v.get("passa") is None
                                     and "passa" in v]
    risultati["passano_tutti"] = passano_tutti(risultati)
    return risultati


def controlli_dal_file(cfg: Config, p_prep: Path, p_input: Path, p_catalogo: Path, d0: dt.date, mese: str,
                       verifica_step2: Path) -> tuple[dict, int]:
    """I sette controlli calcolati da ``prep.parquet`` sulle sole righe con istante < ``prep.controlli_fino_a``.

    È la strada unica per cui l'esecuzione dello step 3 (``esegui``) e la sua verifica (``verifica3``) arrivano ai
    controlli: stessa chiave, stesso controllo del mese, stessa lettura filtrata, quindi lo stesso filtro. Restituisce i
    controlli e il numero di righe entrate (per il manifest). Il mese sbagliato o la chiave assente fermano il calcolo
    prima di leggere il file."""
    fino = controlli_fino_a_ns(cfg)
    verifica_mese_dei_controlli(mese, fino)
    prep = leggi_prep(p_prep, fino)
    return controlli_piantati(cfg, prep, p_input, p_catalogo, d0, mese, verifica_step2), prep.num_rows


def controllo_spostamento(verifica_step2: Path) -> dict:
    """Controllo 3: la verifica dello step 2 (spostamento dai grezzi). Sulle uscite di prova dello step 2 la verifica non
    c'è: il controllo non si può decidere (passa = None) e lo si scrive; le uscite ufficiali la pretendono sempre
    (``controlla_step2``)."""
    nota = "input: verifica dello step 2; colonne di prep: verifica dello step 3 (verifica-prep)"
    if not verifica_step2.exists():
        return {"passa": None, "dove": str(verifica_step2),
                "nota": "verifica dello step 2 assente (uscite di prova): non verificabile; " + nota}
    try:
        ver2 = json.loads(verifica_step2.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{verifica_step2}: verifica dello step 2 illeggibile ({e})") from e
    return {"passa": bool(ver2.get("passa")), "dove": str(verifica_step2), "nota": nota}


def passano_tutti(risultati: dict) -> bool:
    """Tutti i controlli decidibili passano (un controllo con passa = None non si conta, ma resta elencato)."""
    return all(v["passa"] for v in risultati.values()
               if isinstance(v, dict) and "passa" in v and v["passa"] is not None)


# ------------------------------------------------------------------------------------------------ uscite
def interfaccia(cfg: Config, contratti: list[dict], schema: pa.Schema, tar: K.Tariffa, sha_prep: str,
                fonti: list[dict], misure_1: dict) -> dict:
    """Il contratto con lo step dei bersagli (PIANO §6)."""
    anticipi = cfg.attivo["prep"]["anticipi"].dati
    return {
        "versione": 1, "asset": cfg.asset,
        "file": {"prep.parquet": sha_prep, **{f["ruolo"]: f.get("sha256") for f in fonti}},
        "griglia": "minuti di sessione con dati dello step 1 (barre vere e minuti riempiti): stessa colonna ts, al bit, in "
                   "prep.parquet e input.parquet",
        "tempi": {"decisione": "alla chiusura della riga t (ts + 1 minuto)",
                  "esecuzione": "all'open della riga t+1 (lo[t+1]); un'uscita a tempo può chiudere al close di una riga "
                                "decisa prima",
                  "costi_di_un_esecuzione": "quelli della riga della decisione: costo_lato[t] + mezzo_spread[t] per lato "
                                            "(ultima quota uscita entro la chiusura di t)",
                  "righe_riempite": "esistono solo alla chiusura del loro buco: non sono punti di decisione in tempo reale"},
        # I percorsi «pipeline/prep/…» nei testi qui sotto finiscono in interfaccia.json: restano quelli di prima dello spostamento
        # (passo 0.5, i file ora stanno in pipeline/s01_dati/prep/) perché l'uscita resti identica al bit.
        "finestra_valida": "le h righe dopo t: t + h dentro i dati, esattamente h minuti di orologio (nessun buco non "
                           "riempito, nessuna chiusura), stesso contratto di ricerca a t e t + h, nessun roll in t+1..t+h "
                           "(pipeline/prep/colonne.py: finestra_valida); altrimenti NaN",
        "anticipo_e_purging": {"regola": "il purging fra addestramento e test vale almeno l'anticipo massimo in minuti di "
                                         "calendario misurato sulla griglia (la coda attraversa le pause)",
                               "per_famiglia": anticipi,
                               "minuti_misurati_dallo_step_1": misure_1.get("anticipo_dei_bersagli_in_minuti")},
        "contratto_negoziato": {"voce": tar.voce, "regola": cfg.attivo["negoziato"]["contratto_negoziato"].dati,
                                "contratti_nella_finestra": contratti},
        "costi": {"COSTI_IBKR_sha256": tar.sha256_costi, "voce": tar.voce, "tick": tar.tick,
                  "moltiplicatore": tar.moltiplicatore, "tariffa_lato_usd": tar.tariffa_lato_usd,
                  "intervallo_atteso_bps_lato": list(tar.intervallo_atteso_bps_lato),
                  "costo_lato": "tariffa per lato in frazione del nozionale = costi_ibkr.costo_lato(voce, mid)",
                  "mezzo_spread": "max(ask − bid, 1 tick) / 2 / mid, dalle quote Databento bbo-1m del contratto negoziato",
                  "senza_costo": "costo NaN con il motivo nella colonna motivo_senza_costo; nessuna sostituzione",
                  "esiti_in_soldi": "un esito in soldi deciso alla riga t esiste solo se costo_lato e mezzo_spread sono "
                                    "finiti alla riga d'ingresso (t) e a quella d'uscita; altrimenti la riga esce dai "
                                    "test in soldi, non da quelli di classificazione (decisione di Dennis del "
                                    "12/10/2026, opzione a)",
                  "fonti_ammesse": "solo le quote Databento bbo-1m del contratto negoziato: il continuo v.0 e, nei "
                                   "giorni dei roll in cui il continuo sta su un altro contratto, le quote comprate per "
                                   "il simbolo del contratto negoziato (seconda fonte, colonna q_contratto dello step 1; "
                                   "decisione di Dennis del 12/10/2026 sera); IBKR non è una fonte ammessa (decisione "
                                   "di Dennis del 12/10/2026)"},
        "colonne": {c: str(t) for c, t in zip(schema.names, schema.types)},
        "controlli": "pipeline/prep/controlli.py: c1, c2, c4, c5, c6, c7 per una famiglia con parametri(), anticipo_righe, "
                     "calcola(M, righe), ingenua(M, i), esito_lordo(M, righe, lato); c3 nelle verifiche degli step 2 e 3",
    }


def esegui(asset: str, d0: dt.date, d1: dt.date, dati: str, input_: str, mese: str, prova: bool) -> Path:
    """Esegue lo step 3. Uscite ufficiali solo con albero pulito, step 1 e 2 ufficiali e verificati, cartella nuova.

    ``prep.controlli_fino_a`` assente, o un mese dei controlli che non cade per intero prima di quell'istante, ferma lo
    step prima di leggere un dato o di scrivere un file; lo stesso fa ``conferma.oscura_prezzi_dal`` assente (nessun
    default: un oscuramento dimenticato stamperebbe i prezzi del periodo chiuso)."""
    t0 = time.time()
    avvio = dt.datetime.now(dt.timezone.utc).isoformat()
    cfg0 = carica(asset)
    verifica_mese_dei_controlli(mese, controlli_fino_a_ns(cfg0))      # prima di leggere o scrivere qualcosa
    oscura = oscura_prezzi_dal_ns(cfg0)                                # idem
    codice = versione_codice()
    if not prova and not codice["albero_pulito"]:
        raise ConfigError("albero non pulito: committare codice e config prima delle uscite ufficiali "
                          f"(modifiche: {codice['modifiche']}); per una prova usare --prova")
    ing = prepara(asset, d0, d1, dati, input_, ufficiale=not prova)
    fino = controlli_fino_a_ns(ing.cfg)
    out = cartella(ing.cfg, asset, NOME_STEP, d0, d1, "prova" if prova else codice["commit"][:7])
    if out.exists() and not prova:
        raise ConfigError(f"{out} esiste già: le uscite ufficiali non si sovrascrivono")
    p_prep = out / "prep.parquet"
    try:
        calc = calcola_da(ing, oscura)
        w = scrivi_a_flusso(calc.blocchi, p_prep)
        tab_in = pq.read_table(ing.p_input, columns=["ts", "atr_pct"])
        tab_pr = pq.read_table(p_prep, columns=["ts", "atr_pct"])
        _controllo(calc.controlli, "ts di prep e input identici al bit", tab_in.column("ts").equals(tab_pr.column("ts")),
                   "stessa griglia")
        a_in = tab_in.column("atr_pct").combine_chunks().to_numpy(zero_copy_only=False).view(np.int32)
        a_pr = tab_pr.column("atr_pct").combine_chunks().to_numpy(zero_copy_only=False).view(np.int32)
        _controllo(calc.controlli, "atr_pct di prep e input identici al bit (NaN compresi)",
                   bool(np.array_equal(a_in, a_pr)), "una sola definizione (fe.atr_p), stessi blocchi dello step 2")
        del tab_in, tab_pr, a_in, a_pr
    except ControlloFallito3 as e:
        if p_prep.exists():
            p_prep.unlink()
        scrivi_json({"step": NOME_STEP, "asset": asset, "finestra": [str(d0), str(d1)], "esito": "fallito",
                     "errore": str(e), "codice": codice, "avviato_utc": avvio}, out / "FALLITO.json")
        raise
    letture_ibkr: dict = {}
    calc.misure["volume_al_roll"] = volume_al_roll(ing.cfg, calc.costi.contratti, ing.cal, d0, d1, ing.taglio, fino,
                                                   letture_ibkr)
    fonti_volume, calc.misure["volume_al_roll_letture_ibkr"] = fonti_ibkr(letture_ibkr)
    man1 = json.loads((ing.p_minuto.parent / "manifest.json").read_text(encoding="utf-8"))
    controlli, righe_controlli = controlli_dal_file(ing.cfg, p_prep, ing.p_input, ing.p_catalogo, d0, mese,
                                                    ing.p_input.parent / "verifica.json")
    scrivi_json(controlli, out / "controlli.json")
    scrivi_json(interfaccia(ing.cfg, calc.costi.contratti, w.schema, ing.tariffa, w.sha256, ing.fonti, man1["misure"]),
                out / "interfaccia.json")
    mid_mese = calc.misure["per_mese"]
    rif = ing.tariffa
    manifesto = {
        "step": NOME_STEP, "asset": asset, "finestra": {"da": str(d0), "a": str(d1), "nome": nome_finestra(d0, d1)},
        "esito": "passa" if controlli["passano_tutti"] else "fallito", "avviato_utc": avvio,
        "durata_s": round(time.time() - t0, 2),
        "picco_memoria_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "prova": prova, "dati_step_1": dati, "input_step_2": input_, "mese_dei_controlli": mese,
        "controlli_fino_a": {"istante": ing.cfg.comune["prep"]["controlli_fino_a"], "ns_utc": fino,
                             "righe_nei_controlli": righe_controlli},
        "codice": codice, "ambiente": ambiente(), "config": {k: str(p) for k, p in ing.cfg.file_letti.items()},
        "parametri": ing.cfg.comune["prep"].dati, "blocchi": ing.cfg.comune["input"]["blocchi"].dati,
        "negoziato": ing.cfg.attivo["negoziato"].dati,
        "costi_in_testa": {"COSTI_IBKR_sha256": rif.sha256_costi, "voce": rif.voce,
                           "giro_bps_mediano_per_mese": {m: v["giro_bps_mediana"] for m, v in mid_mese.items()}},
        "taglio_utc": ing.cfg.comune["taglio_utc"], "fonti": ing.fonti + fonti_volume,
        "uscite": {"prep.parquet": {"sha256": w.sha256, "byte": w.byte, "righe": w.righe,
                                    "colonne": {f.name: str(f.type) for f in w.schema}},
                   "controlli.json": {"passano_tutti": controlli["passano_tutti"]}},
        "misure": calc.misure, "controlli": calc.controlli,
    }
    scrivi_json(manifesto, out / "manifest.json")
    LOG.info("step 3 %s %s → %s: %d righe, controlli %s, %.1f s", asset, nome_finestra(d0, d1), out,
             w.righe, "passano" if controlli["passano_tutti"] else "NON passano", time.time() - t0)
    if not controlli["passano_tutti"]:
        raise ControlloFallito3("i sette controlli sul bersaglio piantato non passano tutti: vedi controlli.json")
    return out
