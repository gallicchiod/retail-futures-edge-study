"""Test del filtro sui controlli dello step 3 (``comune.json → prep.controlli_fino_a``), su dati SINTETICI.

Nota di chiarimento del 18/10/2026, B4: il bersaglio piantato close(t+15) > open(t+1), la sua quota di uno, i campioni
casuali di c1 e c2, gli addestramenti e le AUC di c4 e c5, il segno del lordo di c7 e la diagnostica del volume al roll
usano SOLO righe con istante < ``controlli_fino_a``. Nessun dato vero, nessun file fuori da tmp_path: i dati sono
passeggiate casuali con un seme, scritte in file temporanei; le config sono quelle vere (sigillate, mai toccate), con la
chiave aggiunta in memoria.

Le funzioni ``*_prima`` sono la COPIA CONGELATA del comportamento precedente al filtro (commit 849396fb, l'ultimo che ha
toccato ``pipeline/s01_dati/s1_4_prezzi_costi.py``: funzioni ``leggi_prep``, ``controlli_piantati`` e ``volume_al_roll``; il 993eecc2, più
recente, tocca ``pipeline/s01_dati/prep/negoziato.py`` e non questo file). Sono uguali al codice di quel commit salvo i nomi
qualificati col modulo (``S3.…``) e, in ``leggi_prep``, il ``try/except OSError`` che converte l'errore. Servono a provare
tre cose: che con la chiave oltre la fine della finestra il codice nuovo dà le stesse uscite al bit (compresi i campioni
casuali), che con la chiave dentro la finestra dà quelle di una finestra che finisce alla chiave, e che il codice di prima,
a differenza del nuovo, vede le righe dopo la chiave (controllo negativo).

Thread: i due test pesanti (gli addestramenti HGB con i parametri veri) girano con 4 thread di OpenMP, fissati dalla
fixture ``quattro_thread`` (come ``OMP_NUM_THREADS=4`` della riga di comando, ma senza dipendere da come si lancia).

Due livelli: le funzioni una per una (``leggi_prep``, ``controlli_piantati``, ``volume_al_roll``) e lo step intero
(``esegui`` su cartelle dello step 1 e 2 sintetiche, poi ``verifica3``).
"""
from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import json
import shutil
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pac
import pyarrow.dataset as ds
import pyarrow.parquet as pq
import pytest
import threadpoolctl

from pipeline.s01_dati import misura_volume
from pipeline.s02_ingressi import step2_input as S2
from pipeline.s01_dati import s1_4_prezzi_costi as S3
from pipeline.s01_dati import verifica3 as V3
from pipeline.comune import costi as K
from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import Config, ConfigError, Nodo, carica
from pipeline.comune.manifesto import scrivi_json
from pipeline.s01_dati.prep import controlli as Q
from pipeline.s01_dati.prep.piantato import Prezzi, RendimentoH

D0, D1 = dt.date(2024, 9, 2), dt.date(2024, 12, 31)
MESE = "2024-11"
RIGHE_SESSIONE = 240
FINE_FINESTRA = "2099-01-01T00:00:00+00:00"          # oltre la fine di ogni finestra sintetica: il filtro non toglie niente
TAGLIO_DENTRO = "2024-12-02T00:00:00+00:00"          # dentro la finestra: dicembre sta dopo, novembre per intero prima
TAGLIO_IN_SESSIONE = "2024-12-03T15:00:00+00:00"     # a metà della sessione del 3/12 (30 righe prima, 210 dopo)
DATI, INPUT = "1111111", "2222222"                   # nomi delle cartelle dello step 1 e 2 sintetici
ROLL_1, ROLL_2 = dt.date(2024, 9, 20), dt.date(2024, 12, 13)      # i due cambi del contratto di ricerca sintetico


def ns(testo: str) -> int:
    return int(pd.Timestamp(testo).value)


# ------------------------------------------------------------------------------------------------ config
ASSENTE = object()          # la chiave non c'è (diverso da «null» nel file)

# parametri ridotti: le stesse formule, meno ricampionamenti e meno iterazioni (tempo del test)
VELOCI = {"controlli.righe_c1": 600, "controlli.righe_c2_per_classe": 8, "controlli.bootstrap": 40,
          "controlli.hgb.max_iter": 12}


def _imposta(dati: dict, percorso: str, valore) -> None:
    *testa, ultima = percorso.split(".")
    nodo = dati
    for k in testa:
        nodo = nodo[k]
    nodo[ultima] = valore


def con_chiave(cfg: Config, fino, *, prep: dict | None = None, comune: dict | None = None,
               attivo: dict | None = None) -> Config:
    """La config vera con ``prep.controlli_fino_a`` aggiunta (o tolta, con ``ASSENTE``) in memoria. ``prep``, ``comune``
    e ``attivo`` = {«percorso.con.punti»: valore} da ritoccare dentro ``comune.json → prep``, ``comune.json`` e la config
    dell'asset (per rendere più corti i test e per puntare le uscite e i file IBKR a una cartella temporanea)."""
    dc, da = copy.deepcopy(cfg.comune.dati), copy.deepcopy(cfg.attivo.dati)
    # ``esegui`` pretende anche ``conferma.oscura_prezzi_dal`` (chiave obbligatoria dell'oscuramento dei prezzi, un altro
    # tema; la aggiunge la config della preparazione). Il comune.json della scoperta non l'ha: qui, in memoria, vale il taglio
    # stesso, come dice ``step1_dati.oscura_prezzi_dal_ns`` per la scoperta (nessuna riga sintetica sta da lì in poi).
    dc.setdefault("conferma", {"oscura_prezzi_dal": dc["taglio_utc"]})
    if fino is ASSENTE:
        dc["prep"].pop("controlli_fino_a", None)
    else:
        dc["prep"]["controlli_fino_a"] = fino
    for percorso, valore in (prep or {}).items():
        _imposta(dc["prep"], percorso, valore)
    for percorso, valore in (comune or {}).items():
        _imposta(dc, percorso, valore)
    for percorso, valore in (attivo or {}).items():
        _imposta(da, percorso, valore)
    return dataclasses.replace(cfg, comune=Nodo(dc, cfg.comune.percorso), attivo=Nodo(da, cfg.attivo.percorso))


@pytest.fixture(scope="module")
def cfg_es() -> Config:
    return carica("ES")


@pytest.fixture
def quattro_thread():
    """4 thread per OpenMP e BLAS dentro il test (``threadpoolctl.threadpool_limits(4)``), poi i limiti di prima: gli
    addestramenti HGB dei test pesanti non dipendono da come si lancia pytest né dai core della macchina."""
    with threadpoolctl.threadpool_limits(limits=4):
        yield


@pytest.mark.usefixtures("quattro_thread")
def test_la_fixture_dei_thread_limita_le_librerie_a_quattro():
    info = threadpoolctl.threadpool_info()
    assert info and all(lib["num_threads"] <= 4 for lib in info), [(lib["internal_api"], lib["num_threads"]) for lib in info]


# ------------------------------------------------------------------------------------------------ dati sintetici
@dataclasses.dataclass
class Scenario:
    """Tre file sintetici dello step 1, 2 e 3 sulle stesse righe, più la cartella che li contiene."""

    cartella: Path
    cfg: Config
    ing: S3.Ingressi3
    p_prep: Path
    ts: np.ndarray
    sessione: np.ndarray


def _sessioni(d0: dt.date, d1: dt.date) -> list[dt.date]:
    return [g.date() for g in pd.bdate_range(d0, d1)]


def minuto_sintetico(seme: int = 11) -> pa.Table:
    """Un «minuto dello step 1» minimo ma con tutte le colonne che lo step 3 legge: sessioni di 240 minuti contigui
    (14:30 UTC), passeggiata casuale sulla griglia di 0,25, roll del contratto di ricerca a metà settembre e a metà
    dicembre (dopo il taglio di prova), quote di 1 tick con la consegna del contratto di ricerca."""
    rng = np.random.default_rng(seme)
    giorni = _sessioni(D0, D1)
    ts = np.concatenate([(pd.Timestamp(g, tz="UTC") + pd.Timedelta(hours=14, minutes=30)).value
                         + np.arange(RIGHE_SESSIONE, dtype=np.int64) * NS_MIN for g in giorni])
    sess = np.repeat(np.array(giorni, dtype="datetime64[D]"), RIGHE_SESSIONE)
    n = ts.size
    passi = rng.choice([-0.5, -0.25, 0.0, 0.25, 0.5], size=n)
    close = np.round((5500.0 + np.cumsum(passi)) * 4) / 4
    open_ = np.round(np.r_[5500.0, close[:-1]] * 4) / 4
    high = np.maximum(open_, close) + rng.choice([0.0, 0.25], size=n)
    low = np.minimum(open_, close) - rng.choice([0.0, 0.25], size=n)
    primo = np.zeros(n, bool)
    primo[::RIGHE_SESSIONE] = True
    codici = np.where(ts >= ns(f"{ROLL_2}T00:00:00+00:00"), "ESH5",
                      np.where(ts >= ns(f"{ROLL_1}T00:00:00+00:00"), "ESZ4", "ESU4"))
    roll = np.r_[False, codici[1:] != codici[:-1]]
    riempito = np.zeros(n, bool)
    riempito[rng.choice(n, 200, replace=False)] = True
    riempito[primo] = False
    ok = np.ones(n, bool)
    return pa.table({
        "ts": pa.array(ts, pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
        "open": open_, "high": high, "low": low, "close": close, "volume": rng.integers(1, 90, n).astype(np.float64),
        "riempito": riempito, "roll": roll, "dopo_pausa": primo, "agg_roll": np.zeros(n), "agg_pausa": np.zeros(n),
        "sessione": pa.array(sess, pa.date32()),
        "min_sessione": pa.array(np.tile(np.arange(RIGHE_SESSIONE), len(giorni)), pa.int16()),
        "contratto": pa.array(codici, pa.string()).dictionary_encode(),
        "q_bid": close - 0.25, "q_ask": close, "q_instrument_id": np.full(n, 9, np.int64),
        "q_ok_ordine": ok, "q_ok_griglia": ok, "q_ok_banda": ok, "q_ok_spread": ok, "q_ok_eta": ok,
        "q_contratto": pa.array([""] * n, pa.string()).dictionary_encode(), "q_eta_s": np.zeros(n),
    })


def costruisci_scenario(cartella: Path, cfg: Config) -> Scenario:
    """Scrive minuto.parquet (step 1), prep.parquet (step 3, senza i controlli) e input.parquet con il suo catalogo
    (step 2) di un mercato sintetico con la config di ES (contratto negoziato = segue il contratto di ricerca)."""
    cartella.mkdir(parents=True, exist_ok=True)
    minuto = minuto_sintetico()
    p_minuto = cartella / "minuto.parquet"
    pq.write_table(minuto, p_minuto, row_group_size=20_000)
    ing = S3.Ingressi3(cfg=cfg, d0=D0, d1=D1, taglio=T.taglio_ns(cfg.comune["taglio_utc"]),
                       cal=Calendario.da_config(cfg.calendario, cfg.attivo["calendario"]["gruppo"]),
                       tariffa=K.tariffa(cfg, cfg.attivo["negoziato"]["voce_costi"]), p_minuto=p_minuto,
                       p_input=cartella / "input.parquet", p_catalogo=cartella / "catalogo.json", fonti=[])
    p_prep = cartella / "prep.parquet"
    S3.scrivi_a_flusso(S3.calcola_da(ing).blocchi, p_prep)
    prep = pq.read_table(p_prep, columns=["ts", "sessione", "min_sessione", "atr_pct"])
    n = prep.num_rows
    rng = np.random.default_rng(5)
    colonne = {"ts": prep.column("ts"), "sessione": prep.column("sessione"), "atr_pct": prep.column("atr_pct")}
    for k in range(5):
        colonne[f"f{k}"] = rng.normal(0, 1, n).astype(np.float32)
    colonne["o_mod_et"] = (prep.column("min_sessione").to_numpy() % 1440).astype(np.float32)
    colonne["o_dow_et"] = rng.integers(0, 5, n).astype(np.float32)
    pq.write_table(pa.table(colonne), cartella / "input.parquet", row_group_size=20_000)
    catalogo = {"colonne": ["atr_pct", "f0", "f1", "f2", "f3", "f4", "o_mod_et", "o_dow_et"],
                "gruppi": {"CLOCK": ["o_mod_et", "o_dow_et"]}}
    (cartella / "catalogo.json").write_text(json.dumps(catalogo), encoding="utf-8")
    t = prep.column("ts").cast(pa.int64()).to_numpy()
    return Scenario(cartella=cartella, cfg=cfg, ing=ing, p_prep=p_prep, ts=t,
                    sessione=prep.column("sessione").cast(pa.int32()).to_numpy().astype("datetime64[D]"))


@pytest.fixture(scope="module")
def scenario(tmp_path_factory, cfg_es) -> Scenario:
    return costruisci_scenario(tmp_path_factory.mktemp("filtro_step3"), con_chiave(cfg_es, FINE_FINESTRA))


# ------------------------------------------------------------------------------------------------ copia congelata del prima
def leggi_prep_prima(p: Path) -> pa.Table:
    """``leggi_prep`` di prima del filtro: tutte le righe."""
    return pq.read_table(p, columns=S3.COLONNE_CONTROLLI)


def controlli_piantati_prima(cfg: Config, prep: pa.Table, p_input: Path, p_catalogo: Path, d0: dt.date, mese: str,
                             verifica_step2: Path) -> dict:
    """``controlli_piantati`` di prima del filtro, copiata dal codice del commit 849396fb: tutte le righe di ``prep``."""
    par = cfg.comune["prep"]
    pc = par["controlli"]
    bp = par["bersaglio_piantato"]
    fam = RendimentoH(h=int(bp["h_minuti"]))
    dichiarati = {"famiglia": bp["famiglia"], "h_minuti": int(bp["h_minuti"])}
    d = prep.column("contratto_ricerca").cast(pa.string()).combine_chunks().dictionary_encode()
    valori = np.array(d.dictionary.to_pylist(), dtype=object)
    rango = np.empty(valori.size, np.int64)
    rango[np.argsort(valori)] = np.arange(valori.size)      # come np.unique(…, return_inverse=True): codici in ordine
    contratto_int = rango[d.indices.to_numpy(zero_copy_only=False)]
    M = Prezzi(ts=prep.column("ts").cast(pa.int64()).to_numpy(), contratto=contratto_int.astype(np.int64),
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
        "3_spostamento": S3.controllo_spostamento(verifica_step2),
        "4_controllo_negativo": Q.c4(XA, XC, ys, ss, ms, tr_s, te_s, hgbp, pc),
        "5_controllo_positivo": Q.c5(XA, ys, ss, tr_s, te_s, hgbp, pc),
        "6_minuti_veri": Q.c6(fam, M, y, riempito, {"addestramento": addestramento, "test": test}),
        "7_ingresso_eseguibile": Q.c7(fam, M, y, costo),
    }
    risultati["non_verificabili"] = [k_ for k_, v in risultati.items() if isinstance(v, dict) and v.get("passa") is None
                                     and "passa" in v]
    risultati["passano_tutti"] = S3.passano_tutti(risultati)
    return risultati


def volume_al_roll_prima(cfg: Config, contratti: list[dict], cal: Calendario, d0: dt.date, d1: dt.date,
                         taglio: int) -> list[dict]:
    """``volume_al_roll`` di prima del filtro, copiata dal codice del commit 849396fb."""
    from pipeline.s01_dati.misura_volume import _leggi_contratto
    cartella_ibkr = Path(cfg.attivo["input"]["confronto_volume"]["cartella"])
    out = []
    for vecchio, nuovo in zip(contratti[:-1], contratti[1:]):
        g = dt.date.fromisoformat(vecchio["data_roll"])
        if not (d0 <= g <= d1):
            continue
        E, _lab, _att = cal.griglia(g, g)
        voce = {"giorno_di_roll": str(g), "vecchio": vecchio["contratto"], "nuovo": nuovo["contratto"]}
        mancano = [voce[chi] for chi in ("vecchio", "nuovo") if not any(cartella_ibkr.glob(f"{voce[chi]}_*.csv"))]
        if mancano:
            out.append({**voce, "volume_vecchio": None, "volume_nuovo": None, "nuovo_ha_gia_piu_volume": None,
                        "nota": f"nessun file IBKR TRADES per {mancano}: misura non disponibile"})
            continue
        for chi in ("vecchio", "nuovo"):
            serie, _letti, _info = _leggi_contratto(cartella_ibkr, voce[chi], taglio)
            idx = serie.index.to_numpy()
            voce[f"volume_{chi}"] = float(serie.to_numpy()[(idx >= E[0]) & (idx <= E[-1])].sum())
        voce["nuovo_ha_gia_piu_volume"] = voce["volume_nuovo"] > voce["volume_vecchio"]
        out.append(voce)
    return out


# ------------------------------------------------------------------------------------------------ strumenti dei test
def uguali_al_bit(a: pa.Table, b: pa.Table) -> bool:
    """Stesse colonne, stessi tipi, stessi valori al bit (i NaN uguali fra loro; ``Table.equals`` li dà diversi)."""
    if a.column_names != b.column_names or a.num_rows != b.num_rows:
        return False
    for nome in a.column_names:
        x, y = a.column(nome), b.column(nome)
        if pa.types.is_dictionary(x.type):
            x, y = x.cast(pa.string()), y.cast(pa.string())
        if x.type != y.type:
            return False
        if pa.types.is_floating(x.type):
            xn, yn = x.to_numpy(), y.to_numpy()
            if not np.array_equal(xn.view(f"i{xn.itemsize}"), yn.view(f"i{yn.itemsize}")):
                return False
        elif not x.equals(y):
            return False
    return True


def come_json(x) -> str:
    """Il dizionario com'è nel file (chiavi ordinate, stessa conversione di ``scrivi_json``): confronto al byte."""
    return json.dumps(x, indent=1, ensure_ascii=False, sort_keys=True, default=str)


def tronca_file(origine: Path, fino: int, dest: Path) -> Path:
    """Copia di un parquet con le sole righe con ``ts`` < ``fino``: una finestra che finisce al taglio."""
    t = pq.read_table(origine)
    ts = t.column("ts").cast(pa.int64()).to_numpy()
    pq.write_table(t.filter(pa.array(ts < fino)), dest, row_group_size=20_000)
    return dest


def prezzi_da_file(p: Path) -> Prezzi:
    """``Prezzi`` di un prep.parquet, come in ``controlli_piantati`` (solo per i conti di controllo dei test)."""
    t = pq.read_table(p, columns=S3.COLONNE_CONTROLLI)
    codici = np.unique(np.array(t.column("contratto_ricerca").cast(pa.string()).to_pylist(), dtype=object),
                       return_inverse=True)[1]
    return Prezzi(ts=t.column("ts").cast(pa.int64()).to_numpy(), contratto=codici.astype(np.int64),
                  roll=t.column("roll").to_numpy(zero_copy_only=False), lo=t.column("lo").to_numpy(),
                  lh=t.column("lh").to_numpy(), ll=t.column("ll").to_numpy(), lc=t.column("lc").to_numpy())


def rovina_dal_taglio(origine: Path, fino: int, dest: Path, seme: int) -> Path:
    """Copia di un parquet in cui le righe con ``ts`` ≥ ``fino`` hanno numeri, flag e codici a caso in ogni colonna
    (restano ts, sessione e min_sessione: la griglia).

    Nota per l'input: la prova che questa copia dà sul prep e quella che dà sull'input non sono la stessa. Il filtro
    nuovo (``leggi_prep``) riguarda solo il prep, e lì la rovina ha i denti: il codice di prima, che legge tutte le righe, ne
    cambia. L'input invece ``controlli_piantati`` lo legge già (anche prima del filtro) solo fino all'ultima sessione del mese
    di test, e ``verifica_mese_dei_controlli`` obbliga quel mese a finire prima del taglio: le sue righe dal taglio in poi non
    vengono lette in nessun caso. Rovinarle prova che nessun'altra strada le legge, non che il filtro le scarta; e il
    controllo negativo sul codice di prima, per l'input, non può cambiare."""
    t = pq.read_table(origine)
    k = int((t.column("ts").cast(pa.int64()).to_numpy() < fino).sum())
    rng = np.random.default_rng(seme)
    colonne = {}
    for nome in t.column_names:
        col, tipo = t.column(nome), t.column(nome).type
        if nome in ("ts", "sessione", "min_sessione"):
            colonne[nome] = col
        elif pa.types.is_dictionary(tipo) or pa.types.is_string(tipo):
            v = np.array(col.cast(pa.string()).to_pylist(), dtype=object)
            v[k:] = rng.choice(["XXA", "XXB", "XXC"], v.size - k)
            colonne[nome] = pa.array(v, pa.string())
        elif pa.types.is_boolean(tipo):
            v = col.to_numpy(zero_copy_only=False).copy()
            v[k:] = rng.random(v.size - k) < 0.5
            colonne[nome] = pa.array(v)
        else:
            v = col.to_numpy(zero_copy_only=False).copy()
            v[k:] = rng.normal(0, 10, v.size - k)
            colonne[nome] = pa.array(v, tipo)
    pq.write_table(pa.table(colonne), dest, row_group_size=20_000)
    return dest


# ------------------------------------------------------------------------------------------------ chiave e mese
def test_la_chiave_e_obbligatoria_e_vuole_un_istante_con_fuso(cfg_es):
    with pytest.raises(ConfigError, match=r"«controlli_fino_a» assente \(nessun default\)"):
        S3.controlli_fino_a_ns(con_chiave(cfg_es, ASSENTE))
    assert S3.controlli_fino_a_ns(con_chiave(cfg_es, "2025-09-28T00:00:00+00:00")) == ns("2025-09-28T00:00:00+00:00")
    assert S3.controlli_fino_a_ns(con_chiave(cfg_es, "2025-09-28T02:00:00+02:00")) == ns("2025-09-28T00:00:00+00:00")
    for sbagliato in ("2025-09-28", "2025-09-28T00:00:00", "ieri", "", "3000-01-01T00:00:00+00:00", 20250928, None,
                      ["2025-09-28T00:00:00+00:00"], {}):
        with pytest.raises(ConfigError, match="controlli_fino_a"):
            S3.controlli_fino_a_ns(con_chiave(cfg_es, sbagliato))


@pytest.mark.parametrize("mese, fino, cade_prima", [
    ("2024-11", "2024-12-01T00:00:00+00:00", True),        # il mese successivo comincia esattamente al taglio
    ("2024-11", "2024-11-30T23:59:00+00:00", False),       # un minuto prima: l'ultima sessione di novembre potrebbe uscirne
    ("2024-11", "2025-09-28T00:00:00+00:00", True),        # il caso della preparazione
    ("2025-08", "2025-09-28T00:00:00+00:00", True),        # l'ultimo mese intero prima del taglio della preparazione
    ("2025-09", "2025-09-28T00:00:00+00:00", False),       # il mese che contiene il taglio
    ("2025-10", "2025-09-28T00:00:00+00:00", False),       # un mese dopo
    ("2024-12", "2025-01-01T00:00:00+00:00", True),        # dicembre: il mese dopo è gennaio dell'anno dopo
    ("2024-12", "2024-12-31T00:00:00+00:00", False),
])
def test_il_mese_dei_controlli_deve_cadere_per_intero_prima_del_taglio(mese, fino, cade_prima):
    if cade_prima:
        S3.verifica_mese_dei_controlli(mese, ns(fino))
    else:
        with pytest.raises(ConfigError, match="deve cadere per intero prima"):
            S3.verifica_mese_dei_controlli(mese, ns(fino))


@pytest.mark.parametrize("mese", ["2024-13", "2024-00", "2024-1", "24-11", "2024-11-05", "novembre", "", None, 202411,
                                  "9999-12", "1000-01"])
def test_un_mese_scritto_male_e_un_errore(mese):
    with pytest.raises(ConfigError, match="non valido"):
        S3.verifica_mese_dei_controlli(mese, ns(FINE_FINESTRA))


# ------------------------------------------------------------------------------------------------ lettura filtrata
def test_leggi_prep_non_restituisce_le_righe_dal_taglio_in_poi(scenario):
    """``leggi_prep`` non restituisce nessuna riga dal taglio in poi. Non vuol dire che pyarrow non le decodifichi: i row
    group tutti dal taglio in poi li salta con le statistiche del piè di pagina (qui, sul frammento del dataset, i
    candidati sono solo quelli con almeno una riga prima del taglio), ma quello che contiene il taglio lo decodifica per
    intero (il prep ha un row group per mese) e ne scarta le righe dal taglio in poi prima di restituire la tabella."""
    ts, k = scenario.ts, 7000
    pf = pq.ParquetFile(scenario.p_prep)
    assert pf.num_row_groups >= 3
    primo_ts = [int(pf.read_row_group(g, columns=["ts"]).column("ts").cast(pa.int64()).to_numpy().min())
                for g in range(pf.num_row_groups)]
    ultimo_gruppo = max(g for g, t in enumerate(primo_ts) if t < int(ts[k]))
    assert 0 < ultimo_gruppo < pf.num_row_groups - 1                    # il taglio sta in un row group in mezzo
    filtro = pac.field("ts") < pa.scalar(int(ts[k]), pa.timestamp("ns", tz="UTC"))
    frammento = next(iter(ds.dataset(scenario.p_prep).get_fragments()))
    candidati = [r.id for parte in frammento.split_by_row_group(filter=filtro) for r in parte.row_groups]
    assert candidati == list(range(ultimo_gruppo + 1))                  # quelli dopo il taglio non si leggono
    for fino, attese in ((int(ts[k]), k), (int(ts[k]) + 1, k + 1), (int(ts[0]), 0), (int(ts[-1]) + 1, ts.size)):
        t = S3.leggi_prep(scenario.p_prep, fino)
        assert t.column_names == S3.COLONNE_CONTROLLI and t.num_rows == attese
        assert attese == 0 or int(t.column("ts").cast(pa.int64()).to_numpy().max()) < fino      # il taglio è escluso
    assert uguali_al_bit(S3.leggi_prep(scenario.p_prep, ns(FINE_FINESTRA)), leggi_prep_prima(scenario.p_prep))


# ------------------------------------------------------------------------------------------------ identità al bit
@pytest.mark.usefixtures("quattro_thread")           # test pesante (HGB con i parametri veri): 4 thread, sempre
@pytest.mark.parametrize("ritocchi", [{}, VELOCI], ids=["parametri_veri", "parametri_ridotti"])
def test_con_la_chiave_oltre_la_fine_i_controlli_sono_identici_al_bit_a_prima(scenario, cfg_es, tmp_path, ritocchi):
    """Stessi semi, stessa popolazione: c1 e c2 estraggono le stesse righe, gli addestramenti vedono gli stessi dati."""
    cfg = con_chiave(cfg_es, FINE_FINESTRA, prep=ritocchi)
    ing = scenario.ing
    prima = controlli_piantati_prima(cfg, leggi_prep_prima(scenario.p_prep), ing.p_input, ing.p_catalogo, D0, MESE,
                                     tmp_path / "verifica.json")
    dopo = S3.controlli_piantati(cfg, S3.leggi_prep(scenario.p_prep, S3.controlli_fino_a_ns(cfg)), ing.p_input,
                                 ing.p_catalogo, D0, MESE, tmp_path / "verifica.json")
    assert come_json(dopo) == come_json(prima)
    assert dopo["passano_tutti"] and dopo["bersaglio"]["righe_valide"] > 10_000 and dopo["4_controllo_negativo"]["passa"]
    # la strada unica dell'esecuzione e della verifica dà lo stesso, e dice quante righe sono entrate
    via_file, righe = S3.controlli_dal_file(cfg, scenario.p_prep, ing.p_input, ing.p_catalogo, D0, MESE,
                                            tmp_path / "verifica.json")
    assert come_json(via_file) == come_json(prima) and righe == scenario.ts.size


def test_con_la_chiave_oltre_la_fine_i_campioni_di_c1_e_c2_hanno_la_popolazione_di_prima(monkeypatch, scenario, cfg_es,
                                                                                         tmp_path):
    """c1 estrae gli indici da [0, N) e c2 dalle righe con etichetta 1 e 0 di N righe: con la chiave oltre la fine N è il
    numero di righe dell'intera finestra, come prima del filtro, quindi (stesso seme) sono gli stessi campioni."""
    cfg = con_chiave(cfg_es, FINE_FINESTRA, prep=VELOCI)
    vista: dict[str, list] = {}
    installa_spie(monkeypatch, vista)
    S3.controlli_dal_file(cfg, scenario.p_prep, scenario.ing.p_input, scenario.ing.p_catalogo, D0, MESE,
                          tmp_path / "v.json")
    n = scenario.ts.size
    assert [(righe, righe_y) for _massimo, righe, righe_y in vista["c1"]] == [(n, None)]
    assert [(righe, righe_y) for _massimo, righe, righe_y in vista["c2"]] == [(n, n)]


@pytest.mark.usefixtures("quattro_thread")           # test pesante (HGB con i parametri veri): 4 thread, sempre
@pytest.mark.parametrize("fino", [TAGLIO_DENTRO, TAGLIO_IN_SESSIONE], ids=["fra_due_sessioni", "a_meta_sessione"])
def test_con_la_chiave_dentro_la_finestra_i_controlli_sono_quelli_di_una_finestra_che_finisce_alla_chiave(
        scenario, cfg_es, tmp_path, fino):
    cfg = con_chiave(cfg_es, fino)
    taglio = S3.controlli_fino_a_ns(cfg)
    ing = scenario.ing
    p_prep = tronca_file(scenario.p_prep, taglio, tmp_path / "prep_tronco.parquet")
    p_input = tronca_file(ing.p_input, taglio, tmp_path / "input_tronco.parquet")
    atteso = controlli_piantati_prima(cfg, leggi_prep_prima(p_prep), p_input, ing.p_catalogo, D0, MESE,
                                      tmp_path / "verifica.json")
    dopo = S3.controlli_piantati(cfg, S3.leggi_prep(scenario.p_prep, taglio), ing.p_input, ing.p_catalogo, D0, MESE,
                                 tmp_path / "verifica.json")
    assert come_json(dopo) == come_json(atteso)
    intero = controlli_piantati_prima(cfg, leggi_prep_prima(scenario.p_prep), ing.p_input, ing.p_catalogo, D0, MESE,
                                      tmp_path / "verifica.json")
    # il filtro toglie davvero delle righe: la quota di uno e le righe valide non sono più quelle dell'intera finestra
    assert dopo["bersaglio"]["righe_valide"] < intero["bersaglio"]["righe_valide"]
    assert dopo["bersaglio"]["quota_di_uno"] != intero["bersaglio"]["quota_di_uno"]
    assert dopo["7_ingresso_eseguibile"]["righe_valide"] == dopo["bersaglio"]["righe_valide"]
    if fino == TAGLIO_IN_SESSIONE:        # le ultime h = 15 righe prima del taglio non hanno più la finestra: NaN
        assert dopo["bersaglio"]["righe_valide"] == int(np.isfinite(
            RendimentoH(h=15).calcola(prezzi_da_file(p_prep))).sum())


def test_le_righe_dal_taglio_in_poi_non_cambiano_nessun_controllo(scenario, cfg_es, tmp_path):
    """Si buttano numeri a caso in tutte le colonne delle righe dal taglio in poi (prezzi, costi, flag, contratto del
    prep; caratteristiche dell'input): con il filtro l'uscita non cambia di un bit. Il controllo negativo: il codice di
    prima, che le legge, cambia (per il prep; per l'input la prova è di un'altra natura, vedi la nota di
    ``rovina_dal_taglio``)."""
    cfg = con_chiave(cfg_es, TAGLIO_IN_SESSIONE, prep=VELOCI)
    taglio = S3.controlli_fino_a_ns(cfg)
    ing = scenario.ing
    p_prep_x = rovina_dal_taglio(scenario.p_prep, taglio, tmp_path / "prep_x.parquet", seme=1)
    p_input_x = rovina_dal_taglio(ing.p_input, taglio, tmp_path / "input_x.parquet", seme=2)
    pulito = S3.controlli_piantati(cfg, S3.leggi_prep(scenario.p_prep, taglio), ing.p_input, ing.p_catalogo, D0, MESE,
                                   tmp_path / "v.json")
    rovinato = S3.controlli_piantati(cfg, S3.leggi_prep(p_prep_x, taglio), p_input_x, ing.p_catalogo, D0, MESE,
                                     tmp_path / "v.json")
    assert come_json(rovinato) == come_json(pulito)
    prima_pulito = controlli_piantati_prima(cfg, leggi_prep_prima(scenario.p_prep), ing.p_input, ing.p_catalogo, D0,
                                            MESE, tmp_path / "v.json")
    prima_rovinato = controlli_piantati_prima(cfg, leggi_prep_prima(p_prep_x), p_input_x, ing.p_catalogo, D0, MESE,
                                              tmp_path / "v.json")
    assert come_json(prima_rovinato) != come_json(prima_pulito)
    assert prima_rovinato["bersaglio"]["quota_di_uno"] != prima_pulito["bersaglio"]["quota_di_uno"]


# ------------------------------------------------------------------------------------------------ cosa vedono i calcoli
def installa_spie(mp: pytest.MonkeyPatch, vista: dict[str, list]) -> None:
    """Registra in ``vista`` fino a quale istante e su quante righe lavorano il bersaglio piantato e i controlli c1, c2, c6
    e c7, quali contratti e quali giorni di roll toccano la diagnostica del volume (file IBKR letti e calendari chiesti)
    e quali file parquet si aprono."""
    def registra(nome: str, M: Prezzi, y: np.ndarray | None) -> None:
        vista.setdefault(nome, []).append((int(M.ts.max()), int(M.ts.size), None if y is None else int(y.size)))

    calcola_vero = RendimentoH.calcola

    def calcola_spia(self, M, righe=None):
        registra("calcola", M, None)
        return calcola_vero(self, M, righe)
    mp.setattr(RendimentoH, "calcola", calcola_spia)

    for nome, con_y in (("c1", False), ("c2", True), ("c6", True), ("c7", True)):
        def spia(fam, M, *a, _vero=getattr(Q, nome), _nome=nome, _con_y=con_y, **k):
            registra(_nome, M, a[0] if _con_y else None)
            return _vero(fam, M, *a, **k)
        mp.setattr(Q, nome, spia)

    read_vero = pq.read_table

    def read_spia(origine, *a, **k):
        vista.setdefault("parquet", []).append((str(origine), k.get("filters")))
        return read_vero(origine, *a, **k)
    mp.setattr(pq, "read_table", read_spia)

    leggi_vero = misura_volume._leggi_contratto

    def leggi_contratto_spia(cartella, codice, taglio):
        vista.setdefault("ibkr", []).append((codice, int(taglio)))
        return leggi_vero(cartella, codice, taglio)
    mp.setattr(misura_volume, "_leggi_contratto", leggi_contratto_spia)

    griglia_vera = Calendario.griglia

    def griglia_spia(self, d0, d1, *a, **k):
        vista.setdefault("griglia", []).append((d0, d1))
        return griglia_vera(self, d0, d1, *a, **k)
    mp.setattr(Calendario, "griglia", griglia_spia)


def test_nessun_calcolo_che_guarda_avanti_vede_righe_dal_taglio(monkeypatch, scenario, cfg_es, tmp_path):
    cfg = con_chiave(cfg_es, TAGLIO_IN_SESSIONE, prep=VELOCI)
    taglio = S3.controlli_fino_a_ns(cfg)
    n_taglio = int((scenario.ts < taglio).sum())
    vista: dict[str, list] = {}
    installa_spie(monkeypatch, vista)

    controlli, righe = S3.controlli_dal_file(cfg, scenario.p_prep, scenario.ing.p_input, scenario.ing.p_catalogo, D0, MESE,
                                             tmp_path / "v.json")
    assert righe == n_taglio and controlli["bersaglio"]["righe_valide"] < n_taglio
    assert {"calcola", "c1", "c2", "c6", "c7"} <= set(vista)
    for nome in ("calcola", "c1", "c2", "c6", "c7"):
        for massimo, n_righe, righe_y in vista[nome]:
            assert massimo < taglio, (nome, massimo)
            # c7 prova anche su una serie sintetica di 600 righe (non è il prep)
            assert n_righe in (n_taglio, 600) if nome in ("calcola", "c7") else n_righe == n_taglio, (nome, n_righe)
            assert righe_y in (None, n_taglio), nome
    letture = [f for percorso, f in vista["parquet"] if percorso.endswith("input.parquet")]
    assert len(letture) == 1 and letture[0][1] == ("sessione", "<=", dt.date(2024, 11, 29))    # fine del mese di test


def test_controlli_piantati_si_ferma_se_riceve_righe_dal_taglio_in_poi(scenario, cfg_es, tmp_path):
    cfg = con_chiave(cfg_es, TAGLIO_DENTRO, prep=VELOCI)
    ing = scenario.ing
    with pytest.raises(T.TaglioViolato, match="controlli sul bersaglio piantato.*oltre il taglio"):
        S3.controlli_piantati(cfg, leggi_prep_prima(scenario.p_prep), ing.p_input, ing.p_catalogo, D0, MESE,
                              tmp_path / "v.json")


def test_senza_chiave_o_con_un_mese_dopo_il_taglio_ogni_strada_e_un_errore_duro(scenario, cfg_es, tmp_path):
    ing = scenario.ing
    prep = S3.leggi_prep(scenario.p_prep, ns(FINE_FINESTRA))
    senza = con_chiave(cfg_es, ASSENTE, prep=VELOCI)
    with pytest.raises(ConfigError, match="nessun default"):
        S3.controlli_piantati(senza, prep, ing.p_input, ing.p_catalogo, D0, MESE, tmp_path / "v.json")
    with pytest.raises(ConfigError, match="nessun default"):
        S3.controlli_dal_file(senza, scenario.p_prep, ing.p_input, ing.p_catalogo, D0, MESE, tmp_path / "v.json")
    for fino, mese in ((TAGLIO_DENTRO, "2024-12"), ("2024-11-15T00:00:00+00:00", MESE), (TAGLIO_DENTRO, "2025-01")):
        cfg = con_chiave(cfg_es, fino, prep=VELOCI)
        with pytest.raises(ConfigError, match="deve cadere per intero prima"):
            S3.controlli_piantati(cfg, S3.leggi_prep(scenario.p_prep, S3.controlli_fino_a_ns(cfg)), ing.p_input,
                                  ing.p_catalogo, D0, mese, tmp_path / "v.json")
        with pytest.raises(ConfigError, match="deve cadere per intero prima"):
            S3.controlli_dal_file(cfg, scenario.p_prep, ing.p_input, ing.p_catalogo, D0, mese, tmp_path / "v.json")


# ------------------------------------------------------------------------------------------------ volume al roll
@pytest.fixture(scope="module")
def ibkr(tmp_path_factory, scenario) -> tuple[Path, dict[tuple[str, dt.date], float]]:
    """File IBKR TRADES sintetici dei contratti negoziati (MESU4, MESZ4, MESH5): un volume costante al minuto, per
    contratto e giorno di roll, su tutti i minuti della sessione del giorno di roll. Restituisce la cartella e i volumi
    di sessione attesi."""
    cartella = tmp_path_factory.mktemp("ibkr_sintetico")
    per_minuto = {("MESU4", ROLL_1): 3.0, ("MESZ4", ROLL_1): 5.0, ("MESZ4", ROLL_2): 7.0, ("MESH5", ROLL_2): 2.0}
    righe: dict[str, list[pd.DataFrame]] = {}
    attesi: dict[tuple[str, dt.date], float] = {}
    for (contratto, giorno), v in per_minuto.items():
        E, _lab, _att = scenario.ing.cal.griglia(giorno, giorno)
        ora = pd.to_datetime(E, utc=True).strftime("%Y-%m-%dT%H:%M:%S+00:00")
        righe.setdefault(contratto, []).append(pd.DataFrame({"timestamp": ora, "volume": v, "contract": contratto}))
        attesi[(contratto, giorno)] = v * len(E)
    for contratto, parti in righe.items():
        pd.concat(parti).to_csv(cartella / f"{contratto}_sintetico.csv", index=False)
    return cartella, attesi


@pytest.fixture(scope="module")
def contratti_negoziati(scenario) -> list[dict]:
    """Calendario dei contratti negoziati del mercato sintetico (due cambi: ROLL_1 e ROLL_2)."""
    contratti = S3.calcola_da(scenario.ing).costi.contratti
    assert [c["data_roll"] for c in contratti[:-1]] == [str(ROLL_1), str(ROLL_2)]
    return contratti


def test_il_volume_al_roll_con_la_chiave_oltre_la_fine_e_identico_a_prima(scenario, cfg_es, ibkr, contratti_negoziati):
    cartella, attesi = ibkr
    cfg = con_chiave(cfg_es, FINE_FINESTRA, attivo={"input.confronto_volume.cartella": str(cartella)})
    ing = scenario.ing
    prima = volume_al_roll_prima(cfg, contratti_negoziati, ing.cal, D0, D1, ing.taglio)
    dopo = S3.volume_al_roll(cfg, contratti_negoziati, ing.cal, D0, D1, ing.taglio, S3.controlli_fino_a_ns(cfg))
    assert dopo == prima
    assert [(v["vecchio"], v["nuovo"]) for v in dopo] == [("MESU4", "MESZ4"), ("MESZ4", "MESH5")]
    assert [v["volume_vecchio"] for v in dopo] == [attesi[("MESU4", ROLL_1)], attesi[("MESZ4", ROLL_2)]]
    assert [v["volume_nuovo"] for v in dopo] == [attesi[("MESZ4", ROLL_1)], attesi[("MESH5", ROLL_2)]]
    assert [v["nuovo_ha_gia_piu_volume"] for v in dopo] == [True, False]


@pytest.mark.parametrize("fino, misurato_il_secondo", [
    (TAGLIO_IN_SESSIONE, False),                # il secondo roll (13/12) sta dopo il taglio
    ("2024-12-13T15:00:00+00:00", False),       # il taglio cade dentro la sessione del giorno di roll: non si misura
    ("2024-12-13T23:59:00+00:00", False),       # un minuto prima della fine del giorno: la sessione potrebbe uscirne
    ("2024-12-14T00:00:00+00:00", True),        # la sessione di un giorno di roll finisce prima di G + 1 alle 00:00 UTC
])
def test_il_volume_al_roll_non_misura_i_roll_la_cui_sessione_non_finisce_prima_del_taglio(
        monkeypatch, scenario, cfg_es, ibkr, contratti_negoziati, fino, misurato_il_secondo):
    cartella, _attesi = ibkr
    cfg = con_chiave(cfg_es, fino, attivo={"input.confronto_volume.cartella": str(cartella)})
    ing = scenario.ing
    prima = volume_al_roll_prima(cfg, contratti_negoziati, ing.cal, D0, D1, ing.taglio)
    vista: dict[str, list] = {}
    installa_spie(monkeypatch, vista)
    dopo = S3.volume_al_roll(cfg, contratti_negoziati, ing.cal, D0, D1, ing.taglio, S3.controlli_fino_a_ns(cfg))
    assert dopo[0] == prima[0] and dopo[0]["volume_vecchio"] is not None          # il roll di settembre resta misurato
    assert [d for d, _ in vista["griglia"] if d == ROLL_2] == ([ROLL_2] if misurato_il_secondo else [])
    letti = sorted({c for c, _ in vista["ibkr"]})
    if misurato_il_secondo:
        assert dopo == prima and letti == ["MESH5", "MESU4", "MESZ4"]
    else:
        assert {k: v for k, v in dopo[1].items() if k != "nota"} == {
            "giorno_di_roll": str(ROLL_2), "vecchio": "MESZ4", "nuovo": "MESH5", "volume_vecchio": None,
            "volume_nuovo": None, "nuovo_ha_gia_piu_volume": None}
        assert "prep.controlli_fino_a" in dopo[1]["nota"]
        assert letti == ["MESU4", "MESZ4"]                                    # il file di MESH5 non si apre nemmeno
    # le righe IBKR dal taglio in poi si scartano alla lettura
    assert {t for _, t in vista["ibkr"]} == {min(ing.taglio, S3.controlli_fino_a_ns(cfg))}


# ------------------------------------------------------------------------------------------------ lo step intero
@dataclasses.dataclass
class Corsa:
    """Una corsa di prova di ``esegui`` su cartelle sintetiche dello step 1 e 2."""

    out: Path
    cfg: Config
    ing: S3.Ingressi3
    manifesto: dict
    controlli: dict
    vista: dict


def scrivi_layout(cfg: Config, base: Scenario) -> None:
    """Le cartelle dello step 1 e dello step 2 dove le cerca ``S3.prepara`` (sotto ``radice_uscite`` della config), con
    i file e i manifesti minimi che servono a una corsa di prova."""
    c1 = S3.cartella(cfg, "ES", S3.STEP_1, D0, D1, DATI)
    c2 = S3.cartella(cfg, "ES", S2.NOME_STEP, D0, D1, INPUT)
    for c in (c1, c2):
        c.mkdir(parents=True)
    shutil.copy2(base.ing.p_minuto, c1 / "minuto.parquet")
    shutil.copy2(base.ing.p_input, c2 / "input.parquet")
    shutil.copy2(base.ing.p_catalogo, c2 / "catalogo.json")
    scrivi_json({"esito": "passa", "codice": {"commit": "0" * 40}, "misure": {},
                 "uscite": {"minuto.parquet": {"sha256": S3.sha256_file(c1 / "minuto.parquet"),
                                               "righe": pq.read_metadata(c1 / "minuto.parquet").num_rows}}},
                c1 / "manifest.json")
    scrivi_json({"esito": "passa", "codice": {"commit": "0" * 40}, "dati_step_1": DATI,
                 "uscite": {"input.parquet": {"sha256": S3.sha256_file(c2 / "input.parquet")}}}, c2 / "manifest.json")


def fai_corsa(radice: Path, base: Scenario, cfg_es: Config, cartella_ibkr: Path, fino, *, con_spie: bool = False) -> Corsa:
    """``S3.esegui`` (prova) sugli ingressi sintetici, con la config vera più la chiave, le uscite sotto ``radice`` e i
    file IBKR sintetici. Con ``con_spie`` registra che cosa vedono i calcoli che guardano avanti."""
    cfg = con_chiave(cfg_es, fino, prep=VELOCI, comune={"radice_uscite": str(radice)},
                     attivo={"input.confronto_volume.cartella": str(cartella_ibkr)})
    scrivi_layout(cfg, base)
    vista: dict[str, list] = {}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(S3, "carica", lambda asset: cfg)
        ing = S3.prepara("ES", D0, D1, DATI, INPUT, ufficiale=False)
        if con_spie:
            installa_spie(mp, vista)
        out = S3.esegui("ES", D0, D1, DATI, INPUT, MESE, True)
    return Corsa(out=out, cfg=cfg, ing=ing, manifesto=json.loads((out / "manifest.json").read_text(encoding="utf-8")),
                 controlli=json.loads((out / "controlli.json").read_text(encoding="utf-8")), vista=vista)


@pytest.fixture(scope="module")
def corsa_oltre(tmp_path_factory, scenario, cfg_es, ibkr, commit_git) -> Corsa:
    """La corsa con la chiave oltre la fine della finestra: il filtro non toglie niente."""
    return fai_corsa(tmp_path_factory.mktemp("corsa_oltre"), scenario, cfg_es, ibkr[0], FINE_FINESTRA)


@pytest.fixture(scope="module")
def corsa_dentro(tmp_path_factory, scenario, cfg_es, ibkr, commit_git) -> Corsa:
    """La corsa con la chiave dentro la finestra, a metà sessione, con le spie accese."""
    return fai_corsa(tmp_path_factory.mktemp("corsa_dentro"), scenario, cfg_es, ibkr[0], TAGLIO_IN_SESSIONE,
                     con_spie=True)


def test_step_intero_con_la_chiave_oltre_la_fine_ogni_uscita_e_identica_a_prima(tmp_path, scenario, corsa_oltre,
                                                                                 contratti_negoziati):
    c, ing = corsa_oltre, corsa_oltre.ing
    m = c.manifesto
    assert m["esito"] == "passa" and m["prova"] is True and m["mese_dei_controlli"] == MESE
    prep_prima = leggi_prep_prima(c.out / "prep.parquet")
    # controlli.json: gli stessi byte del codice di prima sullo stesso prep (stessi campioni casuali, stessi addestramenti)
    atteso = controlli_piantati_prima(c.cfg, prep_prima, ing.p_input, ing.p_catalogo, D0, MESE,
                                      ing.p_input.parent / "verifica.json")
    scrivi_json(atteso, tmp_path / "controlli_prima.json")
    assert (c.out / "controlli.json").read_bytes() == (tmp_path / "controlli_prima.json").read_bytes()
    # il volume al roll del manifest è quello di prima, per entrambi i roll
    prima = volume_al_roll_prima(c.cfg, contratti_negoziati, ing.cal, D0, D1, ing.taglio)
    assert m["misure"]["volume_al_roll"] == prima and all(v["volume_nuovo"] is not None for v in prima)
    # prep.parquet: lo stesso file che si rifà dagli stessi ingressi (il rilancio della verifica), tutte le righe
    assert S3.scrivi_a_flusso(S3.calcola_da(ing).blocchi, None).sha256 == m["uscite"]["prep.parquet"]["sha256"]
    assert m["uscite"]["prep.parquet"]["righe"] == prep_prima.num_rows == scenario.ts.size
    # l'unica voce nuova del manifest dice quale istante e quante righe
    assert m["controlli_fino_a"] == {"istante": FINE_FINESTRA, "ns_utc": ns(FINE_FINESTRA),
                                     "righe_nei_controlli": scenario.ts.size}
    assert m["parametri"]["controlli_fino_a"] == FINE_FINESTRA
    # la verifica ricalcola i controlli con lo stesso filtro e li ritrova uguali
    assert V3.rifai_controlli(ing, c.out / "prep.parquet", m, c.out) is True


def test_step_intero_il_filtro_non_tocca_le_colonne_del_prep_ne_i_controlli_d_integrita(corsa_oltre, corsa_dentro):
    """Le colonne di prep, l'interfaccia, i controlli d'integrità e le statistiche dei costi non dipendono dalla chiave:
    restano calcolati su tutte le righe, anche con la chiave dentro la finestra."""
    a, b = corsa_oltre, corsa_dentro
    for nome in ("prep.parquet", "interfaccia.json"):
        assert (a.out / nome).read_bytes() == (b.out / nome).read_bytes(), nome
    ma, mb = a.manifesto, b.manifesto
    assert ma["uscite"]["prep.parquet"] == mb["uscite"]["prep.parquet"]
    assert ma["controlli"] == mb["controlli"]
    # le letture dei file IBKR (quali, quante righe) dipendono dalla chiave come il volume al roll stesso
    escluse = ("volume_al_roll", "volume_al_roll_letture_ibkr", "secondi")
    assert {k: v for k, v in ma["misure"].items() if k not in escluse} == \
        {k: v for k, v in mb["misure"].items() if k not in escluse}
    assert ma["costi_in_testa"] == mb["costi_in_testa"]
    # ciò che cambia: le righe dei controlli, l'etichetta e il volume al roll dopo il taglio
    assert mb["controlli_fino_a"]["righe_nei_controlli"] < ma["controlli_fino_a"]["righe_nei_controlli"]
    assert b.controlli["bersaglio"]["righe_valide"] < a.controlli["bersaglio"]["righe_valide"]
    assert b.controlli["bersaglio"]["quota_di_uno"] != a.controlli["bersaglio"]["quota_di_uno"]
    assert mb["misure"]["volume_al_roll"][0] == ma["misure"]["volume_al_roll"][0]
    assert mb["misure"]["volume_al_roll"][1]["volume_vecchio"] is None


def test_step_intero_con_la_chiave_dentro_la_finestra_i_controlli_sono_quelli_di_una_finestra_che_finisce_alla_chiave(
        tmp_path, corsa_dentro):
    c, ing = corsa_dentro, corsa_dentro.ing
    taglio = ns(TAGLIO_IN_SESSIONE)
    p_prep = tronca_file(c.out / "prep.parquet", taglio, tmp_path / "prep_tronco.parquet")
    p_input = tronca_file(ing.p_input, taglio, tmp_path / "input_tronco.parquet")
    atteso = controlli_piantati_prima(c.cfg, leggi_prep_prima(p_prep), p_input, ing.p_catalogo, D0, MESE,
                                      ing.p_input.parent / "verifica.json")
    assert come_json(c.controlli) == come_json(json.loads(json.dumps(atteso, default=str)))
    assert c.manifesto["controlli_fino_a"]["righe_nei_controlli"] == pq.read_metadata(p_prep).num_rows
    assert V3.rifai_controlli(ing, c.out / "prep.parquet", c.manifesto, c.out) is True


def test_step_intero_nessun_calcolo_che_guarda_avanti_vede_righe_dal_taglio(corsa_dentro):
    """Dentro ``esegui`` (spie accese durante la corsa): il bersaglio piantato e i controlli lavorano solo su righe prima
    del taglio, e del giorno di roll dopo il taglio non si chiede nemmeno il calendario né si apre il file IBKR."""
    v, taglio = corsa_dentro.vista, ns(TAGLIO_IN_SESSIONE)
    n_taglio = corsa_dentro.manifesto["controlli_fino_a"]["righe_nei_controlli"]
    assert {"calcola", "c1", "c2", "c6", "c7"} <= set(v)
    for nome in ("calcola", "c1", "c2", "c6", "c7"):
        for massimo, righe, righe_y in v[nome]:
            assert massimo < taglio, (nome, massimo)
            assert righe in (n_taglio, 600) if nome in ("calcola", "c7") else righe == n_taglio, (nome, righe)
            assert righe_y in (None, n_taglio), nome
    assert [d for d, _ in v["griglia"] if d == ROLL_2] == [] and [d for d, _ in v["griglia"] if d == ROLL_1] == [ROLL_1]
    assert sorted({c for c, _ in v["ibkr"]}) == ["MESU4", "MESZ4"]
    letture_prep = [f for percorso, f in v["parquet"] if percorso.endswith("prep.parquet")]
    assert any(f is not None for f in letture_prep)           # la lettura per i controlli è filtrata


def test_step_intero_senza_chiave_o_con_un_mese_dopo_il_taglio_si_ferma_prima_di_leggere_un_dato(
        monkeypatch, tmp_path, scenario, cfg_es, ibkr):
    letti = []
    monkeypatch.setattr(S3, "prepara", lambda *a, **k: letti.append("prepara") or pytest.fail("ha letto un dato"))
    monkeypatch.setattr(S3, "versione_codice", lambda: letti.append("codice") or pytest.fail("è partito"))
    casi = [(ASSENTE, MESE, "nessun default"), (TAGLIO_DENTRO, "2024-12", "deve cadere per intero prima"),
            ("2024-11-15T00:00:00+00:00", MESE, "deve cadere per intero prima")]
    for fino, mese, messaggio in casi:
        cfg = con_chiave(cfg_es, fino, comune={"radice_uscite": str(tmp_path)})
        monkeypatch.setattr(S3, "carica", lambda asset, cfg=cfg: cfg)
        with pytest.raises(ConfigError, match=messaggio):
            S3.esegui("ES", D0, D1, DATI, INPUT, mese, True)
    assert letti == [] and list(tmp_path.iterdir()) == []         # nessun dato letto, nessun file scritto


# ------------------------------------------------------------------------------------------------ verifica dello step 3
def test_la_verifica_si_ferma_se_il_filtro_non_e_quello_della_corsa(corsa_oltre, cfg_es):
    man = corsa_oltre.manifesto
    V3.stesso_filtro_della_corsa(man, corsa_oltre.cfg)                                  # lo stesso: passa
    altro = con_chiave(cfg_es, "2099-06-01T00:00:00+00:00")
    with pytest.raises(ConfigError, match="diverso da quello della corsa"):
        V3.stesso_filtro_della_corsa(man, altro)
    with pytest.raises(ConfigError, match="nessun default"):
        V3.stesso_filtro_della_corsa(man, con_chiave(cfg_es, ASSENTE))
    for guasto in ({k: v for k, v in man.items() if k != "controlli_fino_a"}, {**man, "controlli_fino_a": None},
                   {**man, "controlli_fino_a": {"istante": "x", "ns_utc": "non un numero"}}):
        with pytest.raises(ConfigError, match="non registra controlli_fino_a"):
            V3.stesso_filtro_della_corsa(guasto, corsa_oltre.cfg)


def test_la_verifica_non_parte_con_un_filtro_diverso_dalla_corsa(monkeypatch, corsa_oltre, cfg_es):
    """``verifica3.verifica`` controlla il filtro prima di ogni ricalcolo: né il rilancio né i controlli partono."""
    altro = con_chiave(cfg_es, "2099-06-01T00:00:00+00:00")
    monkeypatch.setattr(S3, "prepara", lambda *a, **k: types.SimpleNamespace(cfg=altro))
    monkeypatch.setattr(S3, "calcola_da", lambda *a, **k: pytest.fail("il rilancio è partito"))
    monkeypatch.setattr(V3, "rifai_controlli", lambda *a, **k: pytest.fail("i controlli sono ripartiti"))
    with pytest.raises(ConfigError, match="diverso da quello della corsa"):
        V3.verifica("ES", D0, D1, DATI, INPUT, corsa_oltre.out)
    assert not (corsa_oltre.out / "verifica.json").exists()


def test_la_verifica_dei_controlli_vede_una_differenza(tmp_path, corsa_dentro):
    """Il confronto con controlli.json ha i denti: un numero cambiato nel file della corsa lo fa fallire."""
    copia = tmp_path / "corsa"
    shutil.copytree(corsa_dentro.out, copia)
    controlli = json.loads((copia / "controlli.json").read_text(encoding="utf-8"))
    controlli["bersaglio"]["quota_di_uno"] += 1e-9
    scrivi_json(controlli, copia / "controlli.json")
    assert V3.rifai_controlli(corsa_dentro.ing, copia / "prep.parquet", corsa_dentro.manifesto, copia) is False
