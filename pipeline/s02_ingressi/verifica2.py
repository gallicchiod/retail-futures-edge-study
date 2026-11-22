"""Verifiche dello step 2 dopo una corsa ufficiale: rilancio al bit, spostamento al bit dai grezzi, controllo negativo.

* Rilancio: si ricalcola dagli stessi file dello step 1, a blocchi come nella corsa, e si confronta lo sha di
  ``input.parquet`` calcolato a flusso, senza una seconda copia su disco.
* Spostamento: per ogni istante T si rifà lo step 1 dell'asset e di ogni mercato incrociato con i soli dati esistenti
  in T (barre chiuse entro T; un buco ancora aperto in T non ha minuti riempiti), poi lo step 2, con gli stessi blocchi,
  il COT pubblicato entro T e gli eventi programmati (noti in anticipo) più quelli avvenuti entro T. Le righe di questo
  calcolo devono coincidere al bit con le righe della corsa intera; le sole righe che possono mancare sono i minuti
  riempiti di un buco ancora aperto in T. Un taglio a T non tocca le righe prima di T: nessun input guarda avanti.
* Controllo negativo: una colonna piantata che guarda avanti di una riga deve far fallire il confronto; la stessa
  colonna col ritardo di una riga deve passare.

Tagli dichiarati e controllo negativo (nota di chiarimento del 18/10/2026, NOTA2 D6). Ai tagli di ``punti_di_taglio`` si
aggiungono quelli di ``comune.json → verifica.tagli_aggiuntivi`` (vedi ``pipeline/s01_dati/s1_3_controlli.py``), in coda e nell'ordine
della config. Il controllo negativo resta sul taglio sul quale stava prima, l'ultimo di ``punti_di_taglio``, che deve
cadere prima di ``comune.json → verifica.controllo_negativo_prima_di`` (chiave obbligatoria, istante ISO con fuso; con
i valori di oggi 2025-09-28T00:00:00+00:00): una colonna che guarda avanti di una riga, sulle righe del periodo nuovo,
sarebbe un rendimento in avanti, cioè un'apertura dei dati di conferma (B2). Se quel taglio cade dopo, o se il blocco su
cui gira contiene una riga dall'istante in poi, la verifica si ferma con un errore duro. Il controllo gira sul suo
taglio, a metà del ciclo, così in memoria stanno i troncati di un taglio solo anche con i tagli dichiarati in coda.

Calendario noto in T (NOTA4 G4). Per un calendario causale (D5: righe con ``noto_dal`` e ``valido_fino``) il calcolo
troncato a T riceve il calendario come lo conosceva T (``calendario_noto_in``): gli eventi senza ``noto_dal`` (tutti i file
2010-2025) sono sempre noti, come la regola di prima (programmati, o già avvenuti entro T); quelli con ``noto_dal`` ≤ T
ci sono, gli altri non esistono ancora; un evento con ``valido_fino`` > T vale come ancora aperto. Per i calendari senza i
due campi è la regola di prima, al bit.

Controllo negativo del calendario (NOTA4 G3): si pianta il CODICE, non il calendario. Per ogni evento programmato del
calendario macro causale con ``noto_dal`` il taglio T si sceglie dai soli tempi (G3.3) fra le chiusure di riga in
[ora dell'evento − tappo, ``noto_dal``) (il tappo di ``o_to_next_*``, 10 080 minuti: più lontano di così la distanza non
cambia): è l'ultima in cui, nella riga di T, il codice piantato dà distanze diverse col calendario intero e col
calendario noto in T («dove le due versioni della colonna differiscono»). Non è sempre l'ultima chiusura prima di
``noto_dal``: se fino a ``noto_dal`` un altro evento già noto sta prima della data nuova (la data originaria di un rinvio,
ancora valida fino al suo ritiro, come per l'NFP dell'11/02/2026 annunciato il 05/02 con la data del 06/02 ancora in
vigore), in nessun T le due versioni differiscono e la prova su quell'evento sarebbe cieca per costruzione. Un evento
senza nessuna riga in quell'intervallo, o senza nessun T dove le versioni differiscono, si salta col motivo scritto; se
nessun evento è provato la verifica si ferma (prova cieca). Per ogni T si calcola ``o_to_next_macro`` (solo orologio: istanti delle righe e del calendario, mai un prezzo) sulle righe
fino a T, una volta col calendario intero e una col calendario noto in T, con due codici: quello vero della pipeline, che
deve dare le stesse distanze al bit, e uno piantato che ignora ``noto_dal`` (``o_to_next_ignorando_noto_dal``), che deve
darle diverse in almeno una riga. Se il piantato non differisce la prova è cieca e la verifica non passa. Escono solo
booleani, conteggi e tempi. La chiave ``verifica.controllo_negativo_calendario`` (booleana, obbligatoria) lo accende; spento
il file lo dice, e la verifica non lo conta. Acceso, un calendario senza nessun ``noto_dal`` è un errore duro.

Conteggio di D5.5 (NOTA2 D5.5, NOTA4 G6): il numero di righe con chiusura dall'istante ``conferma.oscura_prezzi_dal`` in poi
in cui ``o_to_next_macro`` o ``o_since_last_macro`` differiscono fra la versione causale e quella a date effettive
(``esterni.date_effettive``). Lo ricalcola con un altro codice ``pipeline/tools/conferma/conteggio_d55.py``, da
lanciare prima della corsa; i due numeri si confrontano nel registro. Solo tempi. Il valore atteso scritto nel registro
prima della corsa sta in ``comune.json → verifica.conteggio_d55_atteso`` (chiave obbligatoria: un intero ≥ 0, oppure
``null`` per le sole finestre senza righe dall'istante); se il conteggio della pipeline è diverso la verifica non passa
(NOTA3 F4.3: «Differenza = STOP»), e un ``null`` su una finestra con righe di conferma ferma la verifica prima del
rilancio.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.s01_dati import s1_2_continui as S1
from pipeline.s02_ingressi import step2_input as S2
from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN
from pipeline.comune.config import Config, ConfigError, sha256_file
from pipeline.comune.manifesto import scrivi_json, sha256_bytes, versione_codice
from pipeline.s02_ingressi.input import esterni, orologio
from pipeline.s02_ingressi.input.serie import Serie, ritardo
from pipeline.s01_dati.s1_2_continui import oscura_prezzi_dal_ns
from pipeline.s01_dati.s1_3_controlli import istante_di_config, nodo_verifica, tagli_dichiarati, unisci_tagli

CALENDARIO = "macro"                     # il calendario del controllo negativo e del conteggio di D5.5


def _bit(col: pa.ChunkedArray) -> np.ndarray:
    a = col.combine_chunks()
    if pa.types.is_floating(a.type):
        return a.to_numpy(zero_copy_only=False).view(np.int32 if a.type == pa.float32() else np.int64)
    if pa.types.is_timestamp(a.type):
        return a.cast(pa.int64()).to_numpy(zero_copy_only=False)
    if pa.types.is_date32(a.type):
        return a.cast(pa.int32()).to_numpy(zero_copy_only=False).astype(np.int64)
    return a.to_numpy(zero_copy_only=False)


def _ts(tab: pa.Table) -> np.ndarray:
    return tab.column("ts").cast(pa.int64()).to_numpy()


def punti_di_taglio(ing: S2.Ingressi2) -> list[tuple[str, int]]:
    """Istanti T dove la causalità è più fragile, scelti dai dati della finestra (dopo 7 giorni di riscaldamento)."""
    fonte = S2.fonte_da_file(ing.percorsi)
    s = Serie.da_tabella(fonte(ing.cfg.asset, ing.d0, ing.d1))
    inizio = int(s.ts[0]) + 7 * 86_400 * 1_000_000_000
    dopo = s.ts >= inizio
    punti = []
    r = np.flatnonzero(s.roll & dopo)
    if r.size:
        punti += [("subito prima del roll dell'asset", int(s.ts[r[0]])),
                  ("subito dopo il roll dell'asset", int(s.ts[r[0]]) + NS_MIN)]
    rolls_inc = []
    for m in ing.cfg.attivo["input"]["incrociati"]:
        sm = Serie.da_tabella(fonte(m, ing.d0, ing.d1))
        rr = np.flatnonzero(sm.roll & (sm.ts >= inizio))
        if rr.size:
            rolls_inc.append((int(sm.ts[rr[0]]), m))
    if rolls_inc:
        t, m = min(rolls_inc)
        punti.append((f"subito dopo il roll di {m} (incrociato)", t + NS_MIN))
    if ing.cot is not None:
        c = ing.cot.disponibile[(ing.cot.disponibile >= inizio) & (ing.cot.disponibile <= s.ts[-1])]
        if c.size:
            punti.append(("all'uscita del COT (+ 1 minuto di latenza)", int(c[0])))
    for nome, (tempi, prog) in ing.eventi.items():
        e = tempi[prog & (tempi >= inizio) & (tempi <= s.ts[-1])]
        if e.size:
            punti.append((f"un minuto dopo l'evento {nome}", int(e[0]) + NS_MIN))
    locali = pd.DatetimeIndex(s.ts.astype("datetime64[ns]"), tz="UTC").tz_convert(ing.cfg.calendario["fuso"])
    scarto = np.array([x.utcoffset().total_seconds() for x in locali])
    cambio = np.flatnonzero(np.diff(scarto) != 0)
    if cambio.size:
        punti.append(("un'ora dopo la riapertura col nuovo orario", int(s.ts[cambio[0] + 1]) + 60 * NS_MIN))
    nuova = np.r_[True, s.sessione[1:] != s.sessione[:-1]]
    giorni = pd.DatetimeIndex(s.sessione.astype("datetime64[ns]")).dayofweek.to_numpy()
    fine_venerdi = np.flatnonzero(np.r_[nuova[1:], True] & (giorni == 4) & dopo)
    if fine_venerdi.size:
        k = fine_venerdi[0]
        punti.append(("chiusura del venerdì", int(s.ts[k]) + NS_MIN))
        if k + 1 < s.n:
            punti.append(("cinque minuti dopo la riapertura della domenica", int(s.ts[k + 1]) + 5 * NS_MIN))
    corsa = np.flatnonzero(s.riempito[:-1] & s.riempito[1:] & dopo[:-1])
    if corsa.size:
        punti.append(("dentro un buco corto ancora aperto", int(s.ts[corsa[0]]) + 2 * NS_MIN))
    punti.append(("metà della finestra", int(s.ts[s.n // 2]) + NS_MIN))
    return punti


def _etichetta(cal, fino: int) -> dt.date:
    return pd.Timestamp(cal.etichette(np.array([fino - NS_MIN]))[0]).date()


def _troncato(m: str, d0: dt.date, d1: dt.date, fino: int, da: dt.date, a: dt.date,
              schema: pa.Schema) -> pa.Table:
    """Step 1 del mercato con i soli dati esistenti in ``fino``, calcolato dall'inizio della sua finestra (le colonne
    cumulate partono da lì), poi ridotto alle sessioni [da, a] e alle colonne dello step 2; vuoto se il mercato in T
    non è ancora nato. Un mercato alla volta: il resto si libera prima del successivo (tetto di 3 GB)."""
    i1 = S1.prepara(m, *S2.finestra_step1(m, d0, d1))
    d1_m = min(_etichetta(i1.cal, fino), d1)
    if d1_m < i1.d0:
        return schema.empty_table().select(S2.COLONNE_STEP_1)
    tab = S1.calcola_da(dataclasses.replace(i1, d1=d1_m), fino_ns=fino).minuto.select(S2.COLONNE_STEP_1)
    g = tab.column("sessione").cast(pa.int32()).to_numpy()
    tieni = (g >= np.datetime64(da, "D").astype(np.int64)) & (g <= np.datetime64(a, "D").astype(np.int64))
    return tab.filter(pa.array(tieni))


def _blocco_di(cfg, d0: dt.date, d1: dt.date, giorno: dt.date) -> S2.Blocco:
    par = cfg.comune["input"]["blocchi"]
    for b in S2.blocchi(d0, d1, int(par["mesi"]), int(par["riscaldamento_giorni"])):
        if b.inizio <= giorno <= b.fine:
            return b
    raise ConfigError(f"nessun blocco contiene {giorno}")


def _blocco(cfg, fonte: S2.Fonte, b: S2.Blocco, a: dt.date, eventi: dict, cot, taglio: int,
            colonne_extra: dict | None = None, *, oscura_dal_ns: int) -> pa.Table:
    """Lo step 2 del solo blocco ``b``, coi dati fino alla sessione ``a``: come ``calcola_blocchi`` per quel blocco
    (stesso riscaldamento), righe dalle sessioni del blocco.

    ``oscura_dal_ns`` (``conferma.oscura_prezzi_dal``, obbligatorio): un controllo che fallisce sugli indicatori di
    prezzo (``plus_di``, ``minus_di``, ``adx`` fra 0 e 100) non stampa il massimo delle righe dall'istante in poi,
    come nella corsa (``S2.calcola``)."""
    if oscura_dal_ns is None:
        raise ConfigError("verifica2: lo step 2 di un blocco senza l'istante di oscuramento (conferma.oscura_prezzi_dal)")
    minuto = fonte(cfg.asset, b.da, a)
    inc = {m: (lambda m=m: fonte(m, b.da, a)) for m in cfg.attivo["input"]["incrociati"]}
    ris = S2.calcola(cfg, minuto, inc, eventi, cot, taglio, colonne_extra, oscura_dal_ns)
    g = ris.tabella.column("sessione").cast(pa.int32()).to_numpy()
    return ris.tabella.filter(pa.array(g >= np.datetime64(b.inizio, "D").astype(np.int64)))


def calendario_noto_in(tempi: np.ndarray, prog: np.ndarray, fino: int) -> tuple[np.ndarray, np.ndarray]:
    """Il calendario di un tipo di evento come lo conosce l'istante ``fino``: gli eventi programmati (noti in anticipo)
    più quelli avvenuti entro ``fino``.

    Con un calendario causale (``esterni.TempiCausali``, nota del 18/10/2026, D5) le righe annunciate dopo ``fino``
    (``noto_dal`` > ``fino``) non esistono ancora, e un ritiro (``valido_fino``) che avviene dopo ``fino`` non è ancora
    noto: la riga resta nel calendario come non-uscita, ritirata all'istante finto ``fino + 1``, che nessuna chiusura di
    barra fino a ``fino`` raggiunge. Così il calcolo troncato non vede nemmeno l'esistenza di un annuncio futuro.
    Con un array semplice (calendari senza i due campi) è la regola di sempre, al bit."""
    tieni = prog | (tempi <= fino)
    if not isinstance(tempi, esterni.TempiCausali):
        return tempi[tieni], prog[tieni]
    tieni &= tempi.noto_dal <= fino
    ritiro = tempi.valido_fino[tieni]
    futuro = (ritiro != esterni.SENZA_FINE) & (ritiro > fino)
    ritiro = np.where(futuro, fino + 1, ritiro)
    return esterni.TempiCausali(tempi.view(np.ndarray)[tieni], tempi.noto_dal[tieni], ritiro), prog[tieni]


def _noti_in(ing: S2.Ingressi2, fino: int) -> tuple[dict, object]:
    """Eventi noti in T (``calendario_noto_in``) e COT pubblicato entro T."""
    cot_t = None
    if ing.cot is not None:
        k = ing.cot.disponibile <= fino
        cot_t = esterni.Cot(disponibile=ing.cot.disponibile[k], netto=ing.cot.netto[k],
                            variazione=ing.cot.variazione[k], file=ing.cot.file)
    ev_t = {nome: calendario_noto_in(t, prog, fino) for nome, (t, prog) in ing.eventi.items()}
    return ev_t, cot_t


def _confronta(piena: pa.Table, parz: pa.Table, fino: int) -> dict:
    """Le righe del calcolo troncato contro le stesse righe della corsa intera, colonna per colonna, al bit."""
    ts_p, ts_t = _ts(piena), _ts(parz)
    n = ts_t.size
    diverse = []
    if n > ts_p.size or not np.array_equal(ts_p[:n], ts_t):
        diverse.append("ts")
    else:
        for nome in parz.column_names:
            a, b = _bit(piena.column(nome).slice(0, n)), _bit(parz.column(nome))
            if not np.array_equal(a, b):
                k = int(np.flatnonzero(a != b)[0])
                diverse.append(f"{nome} (prima riga diversa {pd.Timestamp(int(ts_t[k]), tz='UTC')})")
    mancanti = (np.arange(ts_p.size) >= n) & (ts_p < fino)
    return {"righe_confrontate": n, "colonne_diverse": diverse, "identiche_al_bit": not diverse,
            "righe_prima_di_T_assenti": int(mancanti.sum())}


def limite_controllo_negativo(cfg: Config) -> int:
    """Istante (ns UTC) di ``comune.json → verifica.controllo_negativo_prima_di``: il taglio del controllo negativo deve
    cadere prima. Chiave obbligatoria, istante ISO con fuso, nessun default."""
    return istante_di_config(nodo_verifica(cfg)["controllo_negativo_prima_di"],
                             "comune.json: verifica.controllo_negativo_prima_di")


def _ts_dell_asset(ing: S2.Ingressi2, da: dt.date, a: dt.date) -> np.ndarray:
    """Istanti (ns UTC) delle righe dello step 1 dell'asset con sessione in [da, a]: si legge la sola colonna ts."""
    percorso = ing.percorsi[ing.cfg.asset]
    try:
        tab = pq.read_table(percorso, columns=["ts"], filters=[("sessione", ">=", da), ("sessione", "<=", a)])
    except OSError as e:
        raise ConfigError(f"{percorso}: lettura fallita ({e})") from e
    return _ts(tab)


def controllo_negativo_calendario_acceso(cfg: Config) -> bool:
    """``comune.json → verifica.controllo_negativo_calendario``: chiave booleana obbligatoria, nessun default."""
    valore = nodo_verifica(cfg)["controllo_negativo_calendario"]
    if not isinstance(valore, bool):
        raise ConfigError(f"comune.json: verifica.controllo_negativo_calendario deve essere true o false, non {valore!r}")
    return valore


def o_to_next_ignorando_noto_dal(chiusure_ns: np.ndarray, tempi: np.ndarray, prog: np.ndarray,
                                 tappo_min: float) -> np.ndarray:
    """Il CODICE piantato del controllo negativo del calendario (NOTA4 G3): come ``o_to_next_*`` della pipeline, ma ogni
    riga programmata è nota da sempre (``noto_dal`` ignorato; il ritiro ``valido_fino`` è rispettato). Serve solo a provare
    che il controllo ha i denti: con questo codice il calendario intero e quello noto in T devono dare distanze diverse."""
    if isinstance(tempi, esterni.TempiCausali):
        fine = tempi.valido_fino
    else:
        fine = np.full(tempi.shape, esterni.SENZA_FINE, dtype=np.int64)
    sempre = np.full(tempi.shape, esterni.SENZA_NOTO, dtype=np.int64)
    return esterni.distanze_causali(chiusure_ns, tempi, prog, sempre, fine, tappo_min)[0]


def _bit_uguali(a: np.ndarray, b: np.ndarray) -> bool:
    """Due vettori float64 uguali al bit (i NaN uguali fra loro)."""
    return a.shape == b.shape and bool(np.array_equal(a.view(np.int64), b.view(np.int64)))


def _tappo_ns(cfg: Config) -> tuple[float, int]:
    """Il tappo delle distanze dagli eventi (``comune.json → input.eventi.tappo_min``) in minuti e in nanosecondi."""
    tappo = float(cfg.comune["input"]["eventi"]["tappo_min"])
    return tappo, int(round(tappo * NS_MIN))


def _calendario(ing: S2.Ingressi2) -> tuple[np.ndarray, np.ndarray]:
    """Il calendario ``CALENDARIO`` dell'asset; errore duro se l'asset non lo usa."""
    if CALENDARIO not in ing.eventi:
        raise ConfigError(f"l'asset {ing.cfg.asset} non ha il calendario «{CALENDARIO}» fra gli eventi")
    return ing.eventi[CALENDARIO]


def _ts_ordinati(ts_righe: np.ndarray) -> None:
    if ts_righe.size > 1 and not bool(np.all(np.diff(ts_righe) > 0)):
        raise ConfigError("le righe dell'asset non sono ordinate e uniche: il taglio del controllo non è definito")


def _taglio_dove_le_versioni_differiscono(chiusure: np.ndarray, da: int, a: int, tempi: np.ndarray, prog: np.ndarray,
                                          tappo: float) -> int | None:
    """L'indice della chiusura T (NOTA4 G3.3: «T si sceglie dai soli tempi, dove le due versioni della colonna
    differiscono»): l'ultima chiusura fra ``chiusure[da:a]`` (quelle in [ora dell'evento − tappo, ``noto_dal``)) nella
    cui riga il codice piantato dà una distanza diversa col calendario intero e col calendario noto in T. ``None`` se
    non ce n'è nessuna: per esempio quando un altro evento programmato e già noto (la data originaria di un rinvio, un
    evento regolare) sta fra T e la data nuova in ogni T possibile.

    Solo tempi (istanti delle righe e del calendario). Si guarda la riga di T stessa: se lì le due versioni
    differiscono, differiscono anche nel confronto sulle righe fino a T. Con i calendari veri la differenza c'è quasi
    sempre all'ultima chiusura prima di ``noto_dal``, e la ricerca si ferma lì; altrimenti scorre all'indietro, una
    riga alla volta, fino all'inizio dell'intervallo."""
    x = chiusure[da:a]
    intero = o_to_next_ignorando_noto_dal(x, tempi, prog, tappo)
    for k in range(x.size - 1, -1, -1):
        fino = int(x[k])
        noto = o_to_next_ignorando_noto_dal(x[k:k + 1], *calendario_noto_in(tempi, prog, fino), tappo)
        if intero[k:k + 1].view(np.int64)[0] != noto.view(np.int64)[0]:
            return da + k
    return None


def controllo_negativo_calendario(ing: S2.Ingressi2, ts_righe: np.ndarray) -> dict:
    """Il controllo negativo del calendario causale (NOTA4 G3, vedi la docstring del modulo), sulle righe ``ts_righe``
    (istanti ns UTC di apertura delle barre dell'asset, ordinati). Solo orologio: nessun prezzo."""
    tempi, prog = _calendario(ing)
    if not isinstance(tempi, esterni.TempiCausali):
        raise ConfigError(f"il calendario «{CALENDARIO}» non ha nessuna riga con noto_dal o valido_fino: il controllo "
                          "negativo del calendario sarebbe cieco (verifica.controllo_negativo_calendario)")
    _ts_ordinati(ts_righe)
    tappo, tappo_ns = _tappo_ns(ing.cfg)
    chiusure = ts_righe + NS_MIN
    nome = f"o_to_next_{CALENDARIO}"
    voci, provati, saltati, veri_ok, piantate_ok = [], 0, 0, True, True
    for i in np.flatnonzero(prog & (tempi.noto_dal != esterni.SENZA_NOTO)):
        ora, noto = int(tempi[i]), int(tempi.noto_dal[i])
        voce = {"evento_utc": str(pd.Timestamp(ora, tz="UTC")), "noto_dal_utc": str(pd.Timestamp(noto, tz="UTC"))}
        da = int(np.searchsorted(chiusure, ora - tappo_ns, side="left"))      # prima chiusura ≥ ora − tappo
        a = int(np.searchsorted(chiusure, noto, side="left"))                  # le chiusure < noto_dal sono [:a]
        if a <= da:
            saltati += 1
            voci.append({**voce, "saltato": "nessuna riga con chiusura in [ora dell'evento − tappo, noto_dal)"})
            continue
        j = _taglio_dove_le_versioni_differiscono(chiusure, da, a, tempi, prog, tappo)
        if j is None:
            saltati += 1
            voci.append({**voce, "saltato": "nessun T dove le versioni differiscono: in ogni chiusura di "
                                            "[ora dell'evento − tappo, noto_dal) la piantata col calendario intero e "
                                            "quella col calendario noto in T danno la stessa distanza"})
            continue
        a = j + 1                                                              # le righe fino a T compreso
        fino = int(chiusure[j])
        ts_x, x = ts_righe[:a], chiusure[:a]
        noti = calendario_noto_in(tempi, prog, fino)
        vera = [orologio.eventi(ts_x, CALENDARIO, t, p, tappo) for t, p in ((tempi, prog), noti)]
        piantata = [o_to_next_ignorando_noto_dal(x, t, p, tappo) for t, p in ((tempi, prog), noti)]
        vera_ok = all(_bit_uguali(vera[0][k], vera[1][k]) for k in (nome, f"o_since_last_{CALENDARIO}"))
        differenti = int((piantata[0].view(np.int64) != piantata[1].view(np.int64)).sum())
        provati += 1
        veri_ok &= vera_ok
        piantate_ok &= differenti > 0
        voci.append({**voce, "T_utc": str(pd.Timestamp(fino, tz="UTC")), "righe_confrontate": int(a),
                     "versione_vera_identica_al_bit": vera_ok, "versione_piantata_differisce": differenti > 0,
                     "righe_dove_la_piantata_differisce": differenti})
    if not provati:
        raise ConfigError(f"controllo negativo del calendario «{CALENDARIO}»: nessun evento programmato con noto_dal ha una "
                          f"riga con chiusura in [ora − {tappo:g} min, noto_dal) in cui la versione piantata col "
                          f"calendario intero e quella col calendario noto in T differiscono ({saltati} saltati): "
                          "prova cieca, la verifica si ferma")
    return {"eseguito": True, "calendario": CALENDARIO, "tappo_min": tappo, "eventi_con_noto_dal": provati + saltati,
            "eventi_provati": provati, "eventi_saltati": saltati, "tutte_le_versioni_vere_identiche_al_bit": veri_ok,
            "tutte_le_versioni_piantate_differiscono": piantate_ok, "passa": veri_ok and piantate_ok, "eventi": voci}


def controllo_negativo_calendario_spento() -> dict:
    """La voce del file della verifica quando la config spegne il controllo: lo dice, e non conta nel ``passa``."""
    return {"eseguito": False, "passa": True,
            "motivo": "spento in config (verifica.controllo_negativo_calendario = false)"}


def conteggio_d55(ing: S2.Ingressi2, ts_righe: np.ndarray) -> dict:
    """Righe con chiusura ≥ ``conferma.oscura_prezzi_dal`` in cui ``o_to_next_macro`` o ``o_since_last_macro`` differiscono
    fra la versione causale e quella a date effettive (NOTA2 D5.5). Solo tempi: due vettori di distanze in minuti, confrontati
    senza stamparli. Lo stesso numero lo ricalcola ``pipeline/tools/conferma/conteggio_d55.py``."""
    dal = oscura_prezzi_dal_ns(ing.cfg)
    tempi, prog = _calendario(ing)
    tappo, _ = _tappo_ns(ing.cfg)
    ts = ts_righe[ts_righe + NS_MIN >= dal]
    causale = orologio.eventi(ts, CALENDARIO, tempi, prog, tappo)
    effettiva = orologio.eventi(ts, CALENDARIO, *esterni.date_effettive(tempi, prog), tappo)
    diverse = {k: causale[k].view(np.int64) != effettiva[k].view(np.int64) for k in causale}
    return {"calendario": CALENDARIO, "dal_utc": str(pd.Timestamp(dal, tz="UTC")), "righe_dal_istante": int(ts.size),
            "righe_che_differiscono": int(np.any(list(diverse.values()), axis=0).sum()),
            **{f"{k}_differisce": int(v.sum()) for k, v in sorted(diverse.items())}}


def conteggio_d55_atteso(cfg: Config) -> int | None:
    """``comune.json → verifica.conteggio_d55_atteso``: il valore atteso del conteggio di D5.5 (NOTA3 F4.3, NOTA4 G6),
    scritto nel registro prima della corsa e qui copiato. Chiave obbligatoria, nessun default: un intero ≥ 0, oppure
    ``null`` per le sole finestre senza righe di conferma (``confronta_d55`` lo controlla). Un booleano, un decimale o un
    testo sono un errore duro."""
    valore = nodo_verifica(cfg)["conteggio_d55_atteso"]
    if valore is None:
        return None
    if isinstance(valore, bool) or not isinstance(valore, int) or valore < 0:
        raise ConfigError("comune.json: verifica.conteggio_d55_atteso deve essere un intero ≥ 0 (o null per una finestra "
                          f"senza righe di conferma), non {valore!r}")
    return valore


def confronta_d55(d55: dict, atteso: int | None) -> dict:
    """Il conteggio di D5.5 con l'atteso del registro (F4.3: «il conteggio prodotto dalla pipeline deve coincidere.
    Differenza = STOP»): restituisce il conteggio con ``atteso`` e ``uguale_all_atteso``; una differenza fa «non passa»
    la verifica. ``null`` è ammesso solo se la finestra non ha righe dall'istante: altrimenti l'atteso non è stato scritto,
    ed è un errore duro prima del rilancio."""
    if atteso is None:
        if d55["righe_dal_istante"]:
            raise ConfigError(f"verifica.conteggio_d55_atteso è null ma la finestra ha {d55['righe_dal_istante']} righe con "
                              f"chiusura dal {d55['dal_utc']}: serve il valore atteso scritto nel registro prima della "
                              "corsa (NOTA3 F4.3)")
        return {**d55, "atteso": None, "uguale_all_atteso": d55["righe_che_differiscono"] == 0}
    return {**d55, "atteso": atteso, "uguale_all_atteso": d55["righe_che_differiscono"] == atteso}


def _controllo_negativo(ing: S2.Ingressi2, descr: str, fino: int, b: S2.Blocco, d1_t: dt.date,
                        tr: dict[str, pa.Table], limite: int) -> dict:
    """Controllo negativo sul taglio ``fino``, i cui troncati sono ``tr``: una colonna piantata che guarda avanti di una
    riga (close[t+1]) deve far fallire il confronto col calcolo troncato; la stessa colonna col ritardo di una riga deve
    passare. Prima di piantarla si controlla che le righe dell'asset lette per il blocco stiano tutte prima di
    ``limite`` (``TaglioViolato`` altrimenti): sulle righe del periodo nuovo sarebbe un rendimento in avanti."""
    T.verifica(_ts_dell_asset(ing, b.da, d1_t), limite, "controllo negativo (close[t+1] piantato): righe dell'asset")
    ev_t, cot_t = _noti_in(ing, fino)
    esiti = {}
    for nome, f in (("futuro", lambda s: np.r_[s.c[1:], np.nan]), ("passato", lambda s: ritardo(s.c, 1))):
        extra = {f"controllo_negativo_close_{nome}": f}
        piena = _blocco(ing.cfg, S2.fonte_da_file(ing.percorsi), b, d1_t, ing.eventi, ing.cot, ing.taglio, extra,
                        oscura_dal_ns=ing.oscura_dal_ns)
        esiti[nome] = _confronta(piena, _blocco(ing.cfg, S2.fonte_da_tabelle(tr), b, d1_t, ev_t, cot_t, ing.taglio,
                                                extra, oscura_dal_ns=ing.oscura_dal_ns), fino)
    return {"punto": descr, "colonna_che_guarda_avanti_scoperta": not esiti["futuro"]["identiche_al_bit"],
            "colonne_diverse": esiti["futuro"]["colonne_diverse"],
            "stessa_colonna_col_ritardo_passa": esiti["passato"]["identiche_al_bit"]}


def verifica(asset: str, d0: dt.date, d1: dt.date, dati: str, cartella: Path) -> dict:
    """Rilancio, spostamento e controllo negativo; scrive ``verifica.json`` accanto alle uscite ufficiali.

    Sotto il tetto di 3 GB anche sulla storia intera: lo step 1 si ricalcola un mercato alla volta e, a ogni taglio T,
    lo step 2 si rifà solo sul blocco che contiene T (col suo riscaldamento, come nella corsa): i blocchi sono
    indipendenti, quindi il confronto è lo stesso che sulla finestra intera.

    I tagli sono quelli di ``punti_di_taglio`` più i dichiarati in config (``tagli_dichiarati``, in coda). Il controllo
    negativo gira sull'ultimo taglio di ``punti_di_taglio``, come prima, che deve cadere prima di
    ``verifica.controllo_negativo_prima_di``. Le chiavi mancanti o malformate, i tagli dichiarati fuori dai dati e il
    taglio del controllo negativo oltre il limite fermano la verifica prima del rilancio, e con loro un controllo negativo
    del calendario cieco; un blocco con righe oltre il limite la ferma prima di piantare la colonna. Il file porta anche
    il controllo negativo del calendario e il conteggio di D5.5 (vedi la docstring del modulo)."""
    man = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
    if man.get("esito") != "passa":
        raise ConfigError(f"{cartella}: la corsa ufficiale non è passata")
    p_in = cartella / "input.parquet"
    if sha256_file(p_in) != man["uscite"]["input.parquet"]["sha256"]:
        raise ConfigError("input.parquet diverso dal suo manifesto")
    ing = S2.prepara(asset, d0, d1, dati, ufficiale=not man.get("prova"))
    if ing.oscura_dal_ns is None or ing.oscura_dal_ns != oscura_prezzi_dal_ns(ing.cfg):
        raise ConfigError("verifica2: l'istante di oscuramento degli ingressi dello step 2 non è conferma.oscura_prezzi_dal "
                          "della config: i messaggi dei controlli rifatti stamperebbero prezzi del periodo nuovo")
    dichiarati = tagli_dichiarati(ing.cfg)
    limite = limite_controllo_negativo(ing.cfg)
    calendario_acceso = controllo_negativo_calendario_acceso(ing.cfg)
    d55_atteso = conteggio_d55_atteso(ing.cfg)
    automatici = punti_di_taglio(ing)
    ospite = len(automatici) - 1                     # il taglio che ospita il controllo negativo: l'ultimo di oggi
    if automatici[ospite][1] >= limite:
        raise ConfigError(f"il taglio del controllo negativo «{automatici[ospite][0]}» "
                          f"({pd.Timestamp(automatici[ospite][1], tz='UTC')}) non cade prima di "
                          f"verifica.controllo_negativo_prima_di ({pd.Timestamp(limite, tz='UTC')}): una colonna che "
                          "guarda avanti di una riga, sul periodo nuovo, sarebbe un'apertura dei dati di conferma")
    ts_asset = _ts_dell_asset(ing, d0, d1)
    punti = unisci_tagli(automatici, dichiarati, lambda: ts_asset)
    # i due calcoli sui soli tempi sono rapidi: prima del rilancio, così una prova cieca ferma la verifica subito
    cal_negativo = controllo_negativo_calendario(ing, ts_asset) if calendario_acceso else controllo_negativo_calendario_spento()
    d55 = confronta_d55(conteggio_d55(ing, ts_asset), d55_atteso)
    w = S2.scrivi_a_flusso(S2.calcola_da(ing), None)
    rilancio = {"sha256": w.sha256, "uguale_al_manifesto": w.sha256 == man["uscite"]["input.parquet"]["sha256"]}
    mercati = [asset] + list(ing.cfg.attivo["input"]["incrociati"])
    # i file dello step 1 letti dallo step 2 devono essere quelli che lo step 1 ricalcola oggi (un mercato alla volta)
    for m in mercati:
        i1 = S1.prepara(m, *S2.finestra_step1(m, d0, d1))
        if sha256_bytes(S1.a_parquet(S1.calcola_da(i1).minuto)) != sha256_file(ing.percorsi[m]):
            raise ConfigError(f"step 1 di {m}: il file letto non coincide col ricalcolo di oggi")
        del i1
    schemi = {m: pq.read_schema(ing.percorsi[m]) for m in mercati}
    cal_asset = S1.prepara(asset, *S2.finestra_step1(asset, d0, d1)).cal
    tagli, negativo = [], None
    for k, (descr, fino) in enumerate(punti):
        d1_t = min(_etichetta(cal_asset, fino), d1)
        b = _blocco_di(ing.cfg, d0, d1, d1_t)
        tr = {}
        for m in mercati:
            tr[m] = _troncato(m, d0, d1, fino, b.da, d1_t, schemi[m])
        ev_t, cot_t = _noti_in(ing, fino)
        parz = _blocco(ing.cfg, S2.fonte_da_tabelle(tr), b, d1_t, ev_t, cot_t, ing.taglio,
                       oscura_dal_ns=ing.oscura_dal_ns)
        piena = pq.read_table(p_in, filters=[("sessione", ">=", b.inizio), ("sessione", "<=", d1_t)])
        esito = _confronta(piena, parz, fino)
        riempito = S2.fonte_da_file(ing.percorsi)(asset, b.inizio, d1_t).column("riempito").to_numpy(
            zero_copy_only=False)
        ts_p = _ts(piena)
        assenti = (ts_p < fino) & (np.arange(ts_p.size) >= esito["righe_confrontate"])
        esito["di_cui_minuti_riempiti_di_un_buco_aperto"] = int((assenti & riempito[:ts_p.size]).sum())
        esito["blocco"] = [str(b.inizio), str(b.fine)]
        tagli.append({"punto": descr, "T_utc": str(pd.Timestamp(fino, tz="UTC")), **esito})
        del piena, parz
        if k == ospite:
            # controllo negativo: una colonna che guarda avanti di una riga deve essere scoperta (sul suo taglio, finché
            # ne sono vivi i troncati: i tagli dichiarati in coda ne ricalcolano altri)
            negativo = _controllo_negativo(ing, descr, fino, b, d1_t, tr, limite)
        del tr
    codice = versione_codice()
    esito = {"step": S2.NOME_STEP, "asset": asset, "finestra": [str(d0), str(d1)], "cartella": str(cartella),
             "commit_delle_uscite": man["codice"]["commit"], "commit_della_verifica": codice["commit"],
             "albero_pulito_alla_verifica": codice["albero_pulito"], "rilancio": rilancio, "spostamento": tagli,
             "controllo_negativo": negativo, "controllo_negativo_calendario": cal_negativo, "conteggio_d55": d55,
             "passa": rilancio["uguale_al_manifesto"] and cal_negativo["passa"] and d55["uguale_all_atteso"]
             and all(t["identiche_al_bit"] and t["righe_prima_di_T_assenti"] == t["di_cui_minuti_riempiti_di_un_buco_aperto"]
                     for t in tagli)
             and negativo["colonna_che_guarda_avanti_scoperta"] and negativo["stessa_colonna_col_ritardo_passa"]}
    scrivi_json(esito, cartella / "verifica.json")
    return esito
