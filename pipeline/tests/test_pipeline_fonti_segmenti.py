"""Sorgenti a segmenti di ``pipeline/comune/fonti.py`` su dati sintetici (nota di chiarimento del 18/10/2026, B5 a).

Nessun dato vero e nessun file fuori da tmp_path. I metadati dei file DBN si sostituiscono con un monkeypatch di
``databento.DBNStore.from_file``: il file DBN è un file qualunque di cui conta lo sha256, la mappa del continuo viene
dal registro del test. Il confronto di fondo: due segmenti danno le stesse righe, la stessa mappa del continuo, gli
stessi codici e le stesse finestre di una seconda fonte che un file unico con le stesse righe.
"""
from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import json
import types
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pipeline.comune import config as C
from pipeline.comune import fonti as F
from pipeline.comune import taglio as T

TAGLIO = T.taglio_ns("2025-09-28T00:00:00+00:00")
NS_MIN = 60 * 10**9
INIZIO, CONFINE, FINE = "2024-11-01", "2024-11-14", "2024-12-01"   # segmenti [INIZIO, CONFINE) e [CONFINE, FINE)
GIORNI = ("2024-11-12", "2024-11-13", "2024-11-14", "2024-11-15", "2024-11-16", "2024-11-17")
ORE = ("00:00", "00:01", "00:02", "12:00", "12:01")
CODICI_RICERCA = {9: "XZ4", 10: "XG5"}
CODICI_QUOTE = {19: "QZ4", 20: "QG5"}


def _ns(testo: str) -> int:
    """«AAAA-MM-GG[ HH:MM]» UTC → ns."""
    return int(pd.Timestamp(testo, tz="UTC").value)


T0 = _ns(GIORNI[0])
DA, A = _ns("2024-11-12"), _ns("2024-11-18")
FINE_NS = _ns(FINE)


def _ts(ts_ns: np.ndarray) -> pa.Array:
    return pa.array(ts_ns, pa.int64()).cast(pa.timestamp("ns", tz="UTC"))


def _istanti(da: str, a: str) -> np.ndarray:
    """Cinque istanti per giorno UTC, da 12/11 a 17/11, che cadono in [da, a)."""
    tutti = np.array([_ns(f"{g} {h}") for g in GIORNI for h in ORE], np.int64)
    return tutti[(tutti >= _ns(da)) & (tutti < _ns(a))]


def _barre_su(ts: np.ndarray, cambio: str, ids=(9, 10), volume=pa.uint64()) -> pa.Table:
    """Barre sintetiche negli istanti dati: ogni valore dipende solo dall'istante, così uno stesso minuto ha lo stesso
    valore in qualunque file."""
    p = np.round(2000.0 + ((ts - T0) // NS_MIN) * 0.1, 1)
    inst = np.where(ts < _ns(cambio), ids[0], ids[1])
    return pa.table({"instrument_id": pa.array(inst, pa.uint32()), "open": p, "high": p + 0.2, "low": p - 0.1,
                     "close": p + 0.1, "volume": pa.array((ts - T0) // NS_MIN % 97 + 3, volume), "ts_event": _ts(ts)})


def _tabella_barre(da: str, a: str, cambio: str, ids=(9, 10), volume=pa.uint64()) -> pa.Table:
    """Le barre sintetiche degli istanti in [da, a)."""
    return _barre_su(_istanti(da, a), cambio, ids, volume)


def _quote_su(ts: np.ndarray, cambio: str, ids=(19, 20)) -> pa.Table:
    """Quote sintetiche negli istanti dati (come ``_barre_su``: ogni valore dipende solo dall'istante)."""
    p = np.round(2000.0 + ((ts - T0) // NS_MIN) * 0.1, 1)
    inst = np.where(ts < _ns(cambio), ids[0], ids[1])
    return pa.table({"bid": p - 0.1, "ask": p, "instrument_id": pa.array(inst, pa.uint32()), "ts_recv": _ts(ts)})


def _tabella_quote(da: str, a: str, cambio: str, ids=(19, 20)) -> pa.Table:
    """Le quote sintetiche degli istanti in [da, a)."""
    return _quote_su(_istanti(da, a), cambio, ids)


def _ritaglia(intervalli: list[tuple[str, str, int]], da: str, a: str) -> list[tuple[str, str, int]]:
    """Gli intervalli (inizio, fine, id) del continuo che Databento darebbe per una richiesta [da, a)."""
    return [(max(x, da), min(y, a), k) for x, y, k in intervalli if max(x, da) < min(y, a)]


def _continuo_ids(cambio: str, ids: tuple[int, int]) -> list[tuple[str, str, int]]:
    return [(INIZIO, cambio, ids[0]), (cambio, FINE, ids[1])]


class _FintoDbn:
    """Quanto ``continuo`` legge di un DBN: ``metadata.mappings``."""

    def __init__(self, mappings: dict) -> None:
        self.metadata = types.SimpleNamespace(mappings=mappings)


@pytest.fixture
def dbn(monkeypatch) -> dict[str, dict]:
    """Registro dei metadati DBN finti (percorso del file → ``mappings``); ``from_file`` li legge da qui."""
    import databento

    registro: dict[str, dict] = {}
    monkeypatch.setattr(databento.DBNStore, "from_file", staticmethod(lambda p: _FintoDbn(registro[str(p)])))
    return registro


def _mappe_dbn(simbolo: str, intervalli: list[tuple[str, str, int]]) -> dict:
    return {simbolo: [{"start_date": dt.date.fromisoformat(x), "end_date": dt.date.fromisoformat(y), "symbol": str(k)}
                      for x, y, k in intervalli]}


def _scrivi_fonte(dbn: dict, cartella: Path, nome_pq: str, tab: pa.Table, nome_dbn: str, manifest: str, chiave: str,
                  simbolo: str, intervalli: list[tuple[str, str, int]], righe_per_gruppo: int | None = None) -> None:
    """Parquet, file DBN finto e voce del manifesto (sha256 del parquet e del DBN), come in quadro_ricerca. Con
    ``righe_per_gruppo`` il parquet ha più row group da quel numero di righe (un solo row group se assente)."""
    cartella.mkdir(parents=True, exist_ok=True)
    pq.write_table(tab, cartella / nome_pq, row_group_size=righe_per_gruppo)
    (cartella / nome_dbn).write_bytes(f"dbn {cartella.name}/{nome_dbn}".encode())
    p = cartella / manifest
    dati = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"file": {}}
    dati["file"][chiave] = {"sha256_parquet": C.sha256_file(cartella / nome_pq),
                            "sha256_dbn": C.sha256_file(cartella / nome_dbn)}
    p.write_text(json.dumps(dati), encoding="utf-8")
    dbn[str(cartella / nome_dbn)] = _mappe_dbn(simbolo, intervalli)


def _scrivi_mappe(cartella: Path, nome: str, chiave: str, intervalli: list[tuple[str, str, int]],
                  codici: dict[int, str]) -> None:
    (cartella / nome).write_text(json.dumps({"mappe": {chiave: [[x, y, k, codici[k]] for x, y, k in intervalli]}}),
                                 encoding="utf-8")


def _scrivi_simbologia(cartella: Path, nome: str, intervalli: list[tuple[str, str, int]],
                       codici: dict[int, str]) -> dict:
    p = cartella / nome
    p.write_text(json.dumps({"intervalli_del_continuo": [{"d0": x, "d1": y, "instrument_id": k, "codice": codici[k]}
                                                         for x, y, k in intervalli]}), encoding="utf-8")
    return {"file": str(p), "sha256": C.sha256_file(p), "chiave": "intervalli_del_continuo"}


def _finestra_comprata(giorno: str, k: int) -> tuple[str, str, str, str, int, np.ndarray]:
    """Una finestra comprata di un giorno UTC per il contratto ``k``, con tre quote nei primi tre minuti."""
    successivo = str(np.datetime64(giorno) + 1)
    ts = np.array([_ns(f"{giorno} 00:00") + i * NS_MIN for i in range(3)], np.int64)
    return f"QG5_{giorno}", "QG5", giorno, successivo, k, ts


def _scrivi_roll(cartella: Path, finestre: list[tuple[str, str, str, str, int, np.ndarray]]) -> dict:
    """Un file per finestra comprata e il manifesto d'acquisto; restituisce il nodo di config (senza simbologia)."""
    cartella.mkdir(parents=True, exist_ok=True)
    voci = {}
    for nome, simbolo, inizio, fine, k, ts in finestre:
        tab = pa.table({"bid": np.full(ts.size, 1999.9), "ask": np.full(ts.size, 2000.0),
                        "instrument_id": pa.array(np.full(ts.size, k), pa.uint32()), "ts_recv": _ts(ts)})
        pq.write_table(tab, cartella / f"bbo_{nome}.parquet")
        voci[nome] = {"simbolo": simbolo, "inizio": inizio, "fine_esclusa": fine, "righe": int(ts.size),
                      "instrument_id": [k], "sha256_parquet": C.sha256_file(cartella / f"bbo_{nome}.parquet")}
    pm = cartella / "manifest_bbo_roll.json"
    pm.write_text(json.dumps({"schema": "bbo-1m", "file": voci}), encoding="utf-8")
    return {"cartella": str(cartella), "manifest": pm.name, "sha256_manifest": C.sha256_file(pm), "schema": "bbo-1m",
            "file": "bbo_{nome}.parquet", "campo_sha": "sha256_parquet"}


def risigilla_segmenti(attivo: dict) -> dict:
    """Una copia di ``attivo`` con ``sha256_manifest`` (barre, quote) e ``sha256`` (mappe dei codici) dei segmenti
    ricalcolati dai file di adesso, dove la chiave c'è e il file esiste."""
    attivo = copy.deepcopy(attivo)
    for dove, chiave_file, chiave_sha in ((("ricerca", "minuto"), "manifest", "sha256_manifest"),
                                          (("negoziato", "quote"), "manifest", "sha256_manifest"),
                                          (("ricerca", "simboli"), "file", "sha256")):
        nodo = attivo
        for k in dove:
            nodo = nodo.get(k) if isinstance(nodo, dict) else None
        if not isinstance(nodo, dict) or not isinstance(nodo.get("segmenti"), list):
            continue
        for seg in nodo["segmenti"]:
            if isinstance(seg, dict) and chiave_sha in seg and chiave_file in seg and "cartella" in seg:
                f = Path(seg["cartella"]) / seg[chiave_file]
                if f.is_file():
                    seg[chiave_sha] = C.sha256_file(f)
    return attivo


@dataclasses.dataclass
class Mondo:
    """Le stesse sorgenti sintetiche in due config: file unico e due segmenti [INIZIO, CONFINE) e [CONFINE, FINE)."""

    radice: Path
    cambio: str
    comune: dict
    attivo_unico: dict
    attivo_seg: dict

    def config(self, attivo: dict, risigilla: bool = True) -> C.Config:
        """Config con i nodi di ``comune`` e di ``attivo`` (le altre sezioni non servono a ``fonti``).

        Con ``risigilla`` (il modo di sempre dei test che riscrivono un file dopo ``costruisci``) gli sha sigillati dei
        segmenti, ``sha256_manifest`` dei manifesti e ``sha256`` delle mappe dei codici, si ricalcolano dai file di
        adesso, come farebbe chi sigilla la config dopo aver scritto i file; solo dove la chiave c'è. Senza, restano
        quelli scritti in ``costruisci``: i test dei sigilli."""
        if risigilla:
            attivo = risigilla_segmenti(attivo)
        return C.Config(asset="X", comune=C.Nodo(self.comune, "comune.json"), attivo=C.Nodo(attivo, "X.json"),
                        calendario=C.Nodo({}, "calendario"), eccezioni=C.Nodo({}, "eccezioni"), file_letti={})

    def unico(self) -> C.Config:
        """La config a file unico."""
        return self.config(self.attivo_unico)

    def segmenti(self) -> C.Config:
        """La config a due segmenti."""
        return self.config(self.attivo_seg)


def costruisci(radice: Path, dbn: dict, cambio: str = "2024-11-16", spill: bool = False) -> Mondo:
    """Scrive su disco le sorgenti sintetiche e le due config.

    ``cambio`` è la data in cui il continuo passa dal contratto 9 al 10 (19 e 20 per le quote): prima, dopo o sul
    confine dei segmenti. Con ``spill`` i metadati DBN e le simbologie del segmento B cominciano due giorni prima del
    suo ``da``, come una richiesta a Databento fatta con qualche giorno di anticipo."""
    inizio_b = "2024-11-12" if spill else CONFINE
    ric, quo = _continuo_ids(cambio, (9, 10)), _continuo_ids(cambio, (19, 20))
    u, a, b = radice / "unico", radice / "seg_a", radice / "seg_b"

    def barre(cart, nome_pq, nome_dbn, manifest, chiave, da, a_, query):
        _scrivi_fonte(dbn, cart, nome_pq, _tabella_barre(da, a_, cambio), nome_dbn, manifest, chiave, "X.v.0",
                      _ritaglia(ric, *query))
        _scrivi_mappe(cart, "mappe_X.json", "X.v.0", _ritaglia(ric, *query), CODICI_RICERCA)

    def quote(cart, nome_pq, nome_dbn, manifest, chiave, da, a_, query):
        _scrivi_fonte(dbn, cart, nome_pq, _tabella_quote(da, a_, cambio), nome_dbn, manifest, chiave, "Y.v.0",
                      _ritaglia(quo, *query))

    barre(u, "minuto_X.parquet", "minuto_X.dbn.zst", "manifest_minuto.json", "minuto_X", INIZIO, FINE, (INIZIO, FINE))
    barre(a, "minuto_X.parquet", "minuto_X.dbn.zst", "manifest_minuto.json", "minuto_X", INIZIO, CONFINE,
          (INIZIO, CONFINE))
    barre(b, "minuto_X_b.parquet", "minuto_X_b.dbn.zst", "manifest_b.json", "minuto_X_b", CONFINE, FINE,
          (inizio_b, FINE))
    quote(u, "bbo_Y.parquet", "bbo_Y.dbn.zst", "manifest_bbo.json", "Y", INIZIO, FINE, (INIZIO, FINE))
    quote(a, "bbo_Y.parquet", "bbo_Y.dbn.zst", "manifest_bbo.json", "Y", INIZIO, CONFINE, (INIZIO, CONFINE))
    quote(b, "bbo_Y_b.parquet", "bbo_Y_b.dbn.zst", "manifest_b_bbo.json", "Y_b", CONFINE, FINE, (inizio_b, FINE))

    sim_u = _scrivi_simbologia(u, "simbologia.json", _ritaglia(quo, INIZIO, FINE), CODICI_QUOTE)
    sim_a = _scrivi_simbologia(a, "simbologia.json", _ritaglia(quo, INIZIO, CONFINE), CODICI_QUOTE)
    sim_b = _scrivi_simbologia(b, "simbologia_b.json", _ritaglia(quo, inizio_b, FINE), CODICI_QUOTE)
    w1, w2 = _finestra_comprata("2024-11-12", 21), _finestra_comprata("2024-11-15", 22)
    roll_u = _scrivi_roll(radice / "roll_unico", [w1, w2])
    roll_a, roll_b = _scrivi_roll(radice / "roll_a", [w1]), _scrivi_roll(radice / "roll_b", [w2])

    def seg(nodo: dict, da: str, a_: str) -> dict:
        return {"da": da, "a": a_, **nodo}

    def fonte(cart: Path, manifest: str, nome_pq: str, chiave: str, nome_dbn: str, simbolo: str) -> dict:
        return {"cartella": str(cart), "manifest": manifest, "sha256_manifest": C.sha256_file(cart / manifest),
                "campo_sha": "sha256_parquet",
                "campo_sha_dbn": "sha256_dbn", "file": nome_pq, "chiave_manifest": chiave, "dbn": nome_dbn,
                "continuo": simbolo}

    comune = {"fonti": {"minuto": {"cartella": str(u), "manifest": "manifest_minuto.json",
                                   "campo_sha": "sha256_parquet", "campo_sha_dbn": "sha256_dbn"},
                        "quote": {"cartella": str(u), "manifest": "manifest_bbo.json",
                                  "campo_sha": "sha256_parquet", "campo_sha_dbn": "sha256_dbn"}}}
    attivo_unico = {
        "ricerca": {"minuto": {"file": "minuto_X.parquet", "chiave_manifest": "minuto_X", "dbn": "minuto_X.dbn.zst",
                               "continuo": "X.v.0"},
                    "simboli": {"file": "mappe_X.json", "chiave": "X.v.0"}},
        "negoziato": {"quote": {"file": "bbo_Y.parquet", "chiave_manifest": "Y", "dbn": "bbo_Y.dbn.zst",
                                "continuo": "Y.v.0"},
                      "quote_roll": {**roll_u, "simbologia_v0": sim_u}}}
    attivo_seg = {
        "ricerca": {"minuto": {"segmenti": [
            seg(fonte(a, "manifest_minuto.json", "minuto_X.parquet", "minuto_X", "minuto_X.dbn.zst", "X.v.0"),
                INIZIO, CONFINE),
            seg(fonte(b, "manifest_b.json", "minuto_X_b.parquet", "minuto_X_b", "minuto_X_b.dbn.zst", "X.v.0"),
                CONFINE, FINE)]},
            "simboli": {"segmenti": [
                seg({"cartella": str(a), "file": "mappe_X.json", "chiave": "X.v.0",
                     "sha256": C.sha256_file(a / "mappe_X.json")}, INIZIO, CONFINE),
                seg({"cartella": str(b), "file": "mappe_X.json", "chiave": "X.v.0",
                     "sha256": C.sha256_file(b / "mappe_X.json")}, CONFINE, FINE)]}},
        "negoziato": {
            "quote": {"segmenti": [
                seg(fonte(a, "manifest_bbo.json", "bbo_Y.parquet", "Y", "bbo_Y.dbn.zst", "Y.v.0"), INIZIO, CONFINE),
                seg(fonte(b, "manifest_b_bbo.json", "bbo_Y_b.parquet", "Y_b", "bbo_Y_b.dbn.zst", "Y.v.0"), CONFINE,
                    FINE)]},
            "quote_roll": {"segmenti": [seg(roll_a, INIZIO, CONFINE), seg(roll_b, CONFINE, FINE)],
                           "simbologia_v0": {"segmenti": [seg(sim_a, INIZIO, CONFINE), seg(sim_b, CONFINE, FINE)]}}}}
    return Mondo(radice=radice, cambio=cambio, comune=comune, attivo_unico=attivo_unico, attivo_seg=attivo_seg)


# ---------------------------------------------------------------------------------------------------- confronti
def _uguali(x, y, nome: str = "") -> None:
    """Due dataclass di array uguali campo per campo, stesso tipo compreso."""
    for c in dataclasses.fields(x):
        a, b = getattr(x, c.name), getattr(y, c.name)
        if isinstance(a, np.ndarray):
            assert a.dtype == b.dtype and np.array_equal(a, b), f"{nome} {c.name}"
        else:
            assert a == b, f"{nome} {c.name}"


def _uguali_continuo(x: F.Continuo, y: F.Continuo) -> None:
    for c in ("simbolo", "inizio", "fine", "inst"):
        a, b = getattr(x, c), getattr(y, c)
        assert (a == b) if isinstance(a, str) else (a.dtype == b.dtype and np.array_equal(a, b)), c


FINESTRE = {
    "tutta": (DA, A),
    "solo_a": (DA, _ns("2024-11-14")),
    "solo_b": (_ns("2024-11-14"), A),
    "a_cavallo": (_ns("2024-11-13 12:01"), _ns("2024-11-14 00:02")),
    "dentro_b": (_ns("2024-11-15"), _ns("2024-11-16")),
    "prima_del_primo_segmento": (_ns("2024-10-20"), A),
}
SEGMENTI_TOCCATI = {"tutta": 2, "solo_a": 1, "solo_b": 1, "a_cavallo": 2, "dentro_b": 1, "prima_del_primo_segmento": 2}
ETICHETTA_A, ETICHETTA_B = f"[{INIZIO}, {CONFINE})", f"[{CONFINE}, {FINE})"
CAMBI = ["2024-11-16", "2024-11-14", "2024-11-13"]   # dopo il confine, sul confine, prima del confine


# ---------------------------------------------------------------------------- due segmenti = un file unico
@pytest.mark.parametrize("cambio", CAMBI)
@pytest.mark.parametrize("finestra", list(FINESTRE))
def test_barre_e_quote_a_due_segmenti_come_un_file_unico(tmp_path, dbn, cambio, finestra):
    m = costruisci(tmp_path, dbn, cambio)
    da, a = FINESTRE[finestra]
    b_u, _ = F.leggi_barre(m.unico(), da, a, TAGLIO)
    b_s, voci = F.leggi_barre(m.segmenti(), da, a, TAGLIO)
    _uguali(b_u, b_s, "barre")
    assert b_s.ts.size > 0
    q_u, _ = F.leggi_quote(m.unico(), da, a, TAGLIO)
    q_s, voci_q = F.leggi_quote(m.segmenti(), da, a, TAGLIO)
    _uguali(q_u, q_s, "quote")
    assert len(voci) == len(voci_q) == 2 * SEGMENTI_TOCCATI[finestra]   # manifesto e parquet di ogni segmento letto


@pytest.mark.parametrize("spill", [False, True])
@pytest.mark.parametrize("cambio", CAMBI)
@pytest.mark.parametrize("finestra", ["tutta", "solo_a", "solo_b", "a_cavallo", "prima_del_primo_segmento"])
def test_la_mappa_del_continuo_e_la_concatenazione_delle_mappe_ristrette(tmp_path, dbn, cambio, spill, finestra):
    m = costruisci(tmp_path, dbn, cambio, spill)
    da, a = FINESTRE[finestra]
    for funzione in (F.continuo_ricerca, F.continuo_negoziato):
        c_u, _ = funzione(m.unico(), da, a)
        c_s, voci = funzione(m.segmenti(), da, a)
        if finestra in ("tutta", "a_cavallo", "prima_del_primo_segmento"):
            # l'intera mappa dei due segmenti è quella del file unico, anche se un DBN spunta oltre il suo intervallo
            _uguali_continuo(c_u, c_s)
            # gli sha dei due file DBN letti, in ordine, in una tupla (non una stringa con le virgole)
            assert len(voci) == 2 and c_s.sha256_dbn == tuple(C.sha256_file(Path(v["percorso"])) for v in voci)
            assert c_s.sha256_dbn == tuple(v["sha256"] for v in voci) and len(set(c_s.sha256_dbn)) == 2
            with pytest.raises(dataclasses.FrozenInstanceError):
                c_s.sha256_dbn = ()
        else:
            # un segmento solo: la sua mappa ristretta è la parte della mappa del file unico dentro il suo intervallo
            lo, hi = np.datetime64(INIZIO if finestra == "solo_a" else CONFINE), np.datetime64(
                CONFINE if finestra == "solo_a" else FINE)
            ini, fin = np.maximum(c_u.inizio, lo), np.minimum(c_u.fine, hi)
            dentro = ini < fin
            assert np.array_equal(c_s.inizio, ini[dentro]) and np.array_equal(c_s.fine, fin[dentro])
            assert np.array_equal(c_s.inst, c_u.inst[dentro]) and len(voci) == 1
            assert c_s.sha256_dbn == (voci[0]["sha256"],)          # un file solo: una tupla di un elemento


@pytest.mark.parametrize("cambio", CAMBI)
def test_il_confine_con_lo_stesso_contratto_ai_due_lati_non_e_un_cambio(tmp_path, dbn, cambio):
    m = costruisci(tmp_path, dbn, cambio, spill=True)
    c_s, _ = F.continuo_ricerca(m.segmenti(), DA, A)
    c_u, _ = F.continuo_ricerca(m.unico(), DA, A)
    assert [str(x) for x in c_s.inizio] == [str(x) for x in c_u.inizio]   # i «cambi» del manifesto dello step
    assert np.datetime64(CONFINE) not in c_s.inizio or cambio == CONFINE
    giorni = np.arange(np.datetime64("2024-11-01"), np.datetime64("2024-12-01"))
    assert np.array_equal(c_s.contratto_del_giorno(giorni), c_u.contratto_del_giorno(giorni))


@pytest.mark.parametrize("spill", [False, True])
@pytest.mark.parametrize("cambio", CAMBI)
@pytest.mark.parametrize("finestra", ["tutta", "solo_a", "solo_b", "a_cavallo", "dentro_b",
                                      "prima_del_primo_segmento"])
def test_i_codici_si_uniscono_come_in_un_file_unico(tmp_path, dbn, cambio, spill, finestra):
    m = costruisci(tmp_path, dbn, cambio, spill)
    da, a = FINESTRE[finestra]
    tutti = SEGMENTI_TOCCATI[finestra] == 2
    barre, _ = F.leggi_barre(m.segmenti(), da, a, TAGLIO)
    cod_s, cod_u = F.codici_ricerca(m.segmenti(), da, a)[0], F.codici_ricerca(m.unico(), da, a)[0]
    assert cod_s.items() <= cod_u.items() and {int(k) for k in np.unique(barre.inst)} <= set(cod_s)
    assert cod_s == cod_u or not tutti       # con un segmento solo, le mappe di quel file
    nodo_u, nodo_s = m.unico().attivo["negoziato"]["quote_roll"], m.segmenti().attivo["negoziato"]["quote_roll"]
    neg_u, _ = F.continuo_negoziato(m.unico(), da, a)
    neg_s, _ = F.continuo_negoziato(m.segmenti(), da, a)
    quote, _ = F.leggi_quote(m.segmenti(), da, a, TAGLIO)
    cod_v0_u, _ = F.codici_continuo(nodo_u["simbologia_v0"], neg_u, da, a)
    cod_v0_s, voci = F.codici_continuo(nodo_s["simbologia_v0"], neg_s, da, a)
    assert cod_v0_s.items() <= cod_v0_u.items() and {int(k) for k in np.unique(quote.inst)} <= set(cod_v0_s)
    assert cod_v0_s == cod_v0_u or not tutti
    assert len(voci) >= 1


@pytest.mark.parametrize("finestra", ["tutta", "solo_a", "solo_b", "a_cavallo", "dentro_b"])
def test_le_finestre_della_seconda_fonte_si_concatenano_in_ordine(tmp_path, dbn, finestra):
    m = costruisci(tmp_path, dbn)
    da, a = FINESTRE[finestra]
    f_u, _ = F.leggi_quote_roll(m.unico().attivo["negoziato"]["quote_roll"], da, a, TAGLIO)
    f_s, voci = F.leggi_quote_roll(m.segmenti().attivo["negoziato"]["quote_roll"], da, a, TAGLIO)
    assert [f.nome for f in f_s] == [f.nome for f in f_u]
    for x, y in zip(f_u, f_s):
        _uguali(x, y, x.nome)
    assert len(f_s) == {"tutta": 2, "solo_a": 1, "solo_b": 1, "a_cavallo": 0, "dentro_b": 1}[finestra]
    # per ogni segmento che tocca la finestra: il suo manifesto d'acquisto e i file delle finestre lette
    assert len(voci) == {"tutta": 4, "solo_a": 2, "solo_b": 2, "a_cavallo": 2, "dentro_b": 2}[finestra]
    toccati = {"tutta": (ETICHETTA_A, ETICHETTA_B), "solo_a": (ETICHETTA_A,), "solo_b": (ETICHETTA_B,),
               "a_cavallo": (ETICHETTA_A, ETICHETTA_B), "dentro_b": (ETICHETTA_B,)}[finestra]
    assert [v["ruolo"] for v in voci if v["ruolo"].startswith("quote_roll_manifesto")] == [
        f"quote_roll_manifesto {e}" for e in toccati]


# ------------------------------------------------------------------------ il manifesto dello step
def test_il_manifesto_elenca_ogni_file_letto_con_il_suo_sha(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    cfg = m.segmenti()
    nodo_roll = cfg.attivo["negoziato"]["quote_roll"]
    _, f_barre = F.leggi_barre(cfg, DA, A, TAGLIO)
    ricerca, f_ricerca = F.continuo_ricerca(cfg, DA, A)
    _, f_quote = F.leggi_quote(cfg, DA, A, TAGLIO)
    negoziato, f_neg = F.continuo_negoziato(cfg, DA, A)
    _, f_roll = F.leggi_quote_roll(nodo_roll, DA, A, TAGLIO)
    _, f_simb = F.codici_continuo(nodo_roll["simbologia_v0"], negoziato, DA, A)
    _, f_codici = F.codici_ricerca(cfg, DA, A)
    voci = [*f_barre, *f_ricerca, *f_quote, *f_neg, *f_roll, *f_simb, *f_codici]
    a, b = tmp_path / "seg_a", tmp_path / "seg_b"
    attesi = {a / "manifest_minuto.json", a / "minuto_X.parquet", b / "manifest_b.json", b / "minuto_X_b.parquet",
              a / "minuto_X.dbn.zst", b / "minuto_X_b.dbn.zst",
              a / "manifest_bbo.json", a / "bbo_Y.parquet", b / "manifest_b_bbo.json", b / "bbo_Y_b.parquet",
              a / "bbo_Y.dbn.zst", b / "bbo_Y_b.dbn.zst",
              tmp_path / "roll_a" / "manifest_bbo_roll.json", tmp_path / "roll_a" / "bbo_QG5_2024-11-12.parquet",
              tmp_path / "roll_b" / "manifest_bbo_roll.json", tmp_path / "roll_b" / "bbo_QG5_2024-11-15.parquet",
              a / "simbologia.json", b / "simbologia_b.json", a / "mappe_X.json", b / "mappe_X.json"}
    assert {Path(v["percorso"]) for v in voci} == attesi and len(voci) == len(attesi)
    for v in voci:
        assert v["sha256"] == C.sha256_file(Path(v["percorso"])), v["ruolo"]
        assert {v["segmento_da"], v["segmento_a"]} <= {INIZIO, CONFINE, FINE}
    # ogni parquet porta anche lo sha atteso dal manifesto, uguale a quello trovato
    assert all(v["sha256"] == v["sha256_atteso"] for v in [*f_barre, *f_quote] if "sha256_atteso" in v)
    assert [v["ruolo"] for v in f_barre] == [f"manifesto minuto_ricerca {ETICHETTA_A}", f"minuto_ricerca {ETICHETTA_A}",
                                             f"manifesto minuto_ricerca {ETICHETTA_B}", f"minuto_ricerca {ETICHETTA_B}"]


def test_si_leggono_solo_i_segmenti_che_toccano_la_finestra(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    cfg = m.segmenti()
    (tmp_path / "seg_a" / "minuto_X.parquet").write_bytes(b"non e piu quel file")
    (tmp_path / "seg_a" / "bbo_Y.dbn.zst").write_bytes(b"neanche questo")
    (tmp_path / "roll_a" / "manifest_bbo_roll.json").write_text("{}", encoding="utf-8")
    da, a = _ns("2024-11-14"), A
    barre, voci = F.leggi_barre(cfg, da, a, TAGLIO)
    assert barre.ts.min() >= da and {v["segmento_da"] for v in voci} == {CONFINE}
    assert F.continuo_negoziato(cfg, da, a)[1][0]["segmento_da"] == CONFINE
    assert [f.nome for f in F.leggi_quote_roll(cfg.attivo["negoziato"]["quote_roll"], da, a, TAGLIO)[0]] \
        == ["QG5_2024-11-15"]
    with pytest.raises(C.ConfigError, match="diverso dal manifesto"):
        F.leggi_barre(cfg, DA, A, TAGLIO)
    with pytest.raises(C.ConfigError, match="diverso dal manifesto"):
        F.continuo_negoziato(cfg, DA, A)
    with pytest.raises(C.ConfigError, match="diverso dal manifesto"):
        F.leggi_quote_roll(cfg.attivo["negoziato"]["quote_roll"], DA, A, TAGLIO)


# -------------------------------------------------------------------- la forma a file unico non cambia
def test_la_forma_a_file_unico_resta_quella_di_prima(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    cfg = m.unico()
    u = tmp_path / "unico"
    assert not F.a_segmenti(cfg.attivo["ricerca"]["minuto"], F.CHIAVI_FILE_UNICO_FONTE)
    assert not F.a_segmenti(cfg.attivo["ricerca"]["simboli"], F.CHIAVI_FILE_UNICO_SIMBOLI)
    assert not F.a_segmenti(cfg.attivo["negoziato"]["quote_roll"], F.CHIAVI_FILE_UNICO_QUOTE_ROLL)
    assert not F.a_segmenti(cfg.attivo["negoziato"]["quote_roll"]["simbologia_v0"], F.CHIAVI_FILE_UNICO_SIMBOLOGIA)
    barre, voci = F.leggi_barre(cfg, DA, A, TAGLIO)
    assert len(voci) == 1 and list(voci[0]) == [f.name for f in dataclasses.fields(F.Fonte)]
    assert voci[0]["ruolo"] == "minuto_ricerca" and voci[0]["percorso"] == str(u / "minuto_X.parquet")
    assert voci[0]["sha256"] == voci[0]["sha256_atteso"] == C.sha256_file(u / "minuto_X.parquet")
    assert voci[0]["righe_lette"] == barre.ts.size
    sha_dbn = C.sha256_file(u / "minuto_X.dbn.zst")
    cont, voci = F.continuo_ricerca(cfg, DA, A)
    assert voci == [{"ruolo": "continuo_ricerca", "percorso": str(u / "minuto_X.dbn.zst"), "sha256": sha_dbn,
                     "nota": "solo metadati di simbologia"}]
    assert list(voci[0]) == ["ruolo", "percorso", "sha256", "nota"]
    assert cont.sha256_dbn == (sha_dbn,)                   # anche per il file unico una tupla (di un elemento)
    cont, voci = F.continuo_negoziato(cfg, DA, A)
    assert voci == [{"ruolo": "continuo_negoziato", "percorso": str(u / "bbo_Y.dbn.zst"),
                     "sha256": C.sha256_file(u / "bbo_Y.dbn.zst"), "nota": "solo metadati di simbologia"}]
    quote, voci = F.leggi_quote(cfg, DA, A, TAGLIO)
    assert voci[0]["ruolo"] == "quote_negoziato" and len(voci) == 1 and "segmento_da" not in voci[0]
    codici, voci = F.codici_ricerca(cfg, DA, A)
    assert codici == CODICI_RICERCA
    assert voci == [{"ruolo": "codici_contratti", "percorso": str(u / "mappe_X.json"),
                     "sha256": C.sha256_file(u / "mappe_X.json")}]
    nodo_roll = cfg.attivo["negoziato"]["quote_roll"]
    _, voci = F.codici_continuo(nodo_roll["simbologia_v0"], cont, DA, A)
    assert voci == [{"ruolo": "quote_roll_simbologia_v0", "percorso": str(u / "simbologia.json"),
                     "sha256": C.sha256_file(u / "simbologia.json")}]
    finestre, voci = F.leggi_quote_roll(nodo_roll, DA, A, TAGLIO)
    assert [v["ruolo"] for v in voci] == ["quote_roll_manifesto", "quote_roll QG5_2024-11-12",
                                          "quote_roll QG5_2024-11-15"] and len(finestre) == 2


def test_ogni_sorgente_sceglie_la_propria_forma_e_i_segmenti_non_leggono_comune_json(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    misto = {"ricerca": m.attivo_seg["ricerca"], "negoziato": m.attivo_unico["negoziato"]}
    comune = {"fonti": {"quote": m.comune["fonti"]["quote"]}}    # senza ``fonti.minuto``: i segmenti non lo leggono
    cfg = C.Config(asset="X", comune=C.Nodo(comune, "comune.json"), attivo=C.Nodo(misto, "X.json"),
                   calendario=C.Nodo({}, "c"), eccezioni=C.Nodo({}, "e"), file_letti={})
    _uguali(F.leggi_barre(cfg, DA, A, TAGLIO)[0], F.leggi_barre(m.unico(), DA, A, TAGLIO)[0], "barre")
    _uguali(F.leggi_quote(cfg, DA, A, TAGLIO)[0], F.leggi_quote(m.unico(), DA, A, TAGLIO)[0], "quote")
    assert F.codici_ricerca(cfg, DA, A)[0] == F.codici_ricerca(m.unico(), DA, A)[0]
    assert len(F.continuo_ricerca(cfg, DA, A)[1]) == 2 and len(F.continuo_negoziato(cfg, DA, A)[1]) == 1
    senza_quote = C.Config(asset="X", comune=C.Nodo({"fonti": {}}, "comune.json"), attivo=C.Nodo(misto, "X.json"),
                           calendario=C.Nodo({}, "c"), eccezioni=C.Nodo({}, "e"), file_letti={})
    with pytest.raises(C.ConfigError, match="chiave «quote» assente"):     # il file unico, invece, ne ha bisogno
        F.leggi_quote(senza_quote, DA, A, TAGLIO)


def test_il_file_unico_non_controlla_l_intervallo_e_non_concatena(tmp_path, dbn):
    """Un file unico può avere righe in qualunque punto prima del taglio: nessun intervallo dichiarato."""
    m = costruisci(tmp_path, dbn)
    fonte, desc = m.comune["fonti"]["minuto"], m.attivo_unico["ricerca"]["minuto"]
    dati, info = F._leggi(C.Nodo(fonte, "f"), C.Nodo(desc, "d"), "ts_event", ["open"], DA, A, TAGLIO, "prova")
    assert info.righe_lette == dati["ts"].size == 30


# --------------------------------------------------------------------------------------------- errori
def _liste(attivo: dict) -> list[list[dict]]:
    """Le cinque liste di segmenti della config."""
    roll = attivo["negoziato"]["quote_roll"]
    return [attivo["ricerca"]["minuto"]["segmenti"], attivo["ricerca"]["simboli"]["segmenti"],
            attivo["negoziato"]["quote"]["segmenti"], roll["segmenti"], roll["simbologia_v0"]["segmenti"]]


def _chiamate(m: Mondo, attivo: dict, da: int = DA, a: int = A, taglio: int = TAGLIO) -> dict[str, Callable]:
    """Le sette funzioni di lettura sulla config data, ciascuna senza argomenti."""
    cfg = m.config(attivo)
    roll = cfg.attivo["negoziato"]["quote_roll"]
    return {"barre": lambda: F.leggi_barre(cfg, da, a, taglio), "quote": lambda: F.leggi_quote(cfg, da, a, taglio),
            "continuo_ricerca": lambda: F.continuo_ricerca(cfg, da, a),
            "continuo_negoziato": lambda: F.continuo_negoziato(cfg, da, a),
            "codici": lambda: F.codici_ricerca(cfg, da, a),
            "quote_roll": lambda: F.leggi_quote_roll(roll, da, a, taglio),
            # il continuo delle quote è quello delle sorgenti intatte della stessa finestra
            "simbologia": lambda: F.codici_continuo(roll["simbologia_v0"], F.continuo_negoziato(m.segmenti(), da, a)[0],
                                                    da, a)}


def test_la_config_di_prova_passa_su_tutte_e_sette_le_letture(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    for nome, chiamata in _chiamate(m, m.attivo_seg).items():
        chiamata()


def _rompi(m: Mondo, modifica: Callable[[list[dict]], None]) -> dict:
    attivo = copy.deepcopy(m.attivo_seg)
    for lista in _liste(attivo):
        modifica(lista)
    return attivo


@pytest.mark.parametrize("fonte", ["barre", "quote", "continuo_ricerca", "continuo_negoziato", "codici", "quote_roll",
                                   "simbologia"])
def test_segmenti_sovrapposti_fuori_ordine_o_con_un_buco_sono_un_errore(tmp_path, dbn, fonte):
    m = costruisci(tmp_path, dbn)

    def sovrapposti(lista):
        lista[1]["da"] = "2024-11-13"

    def buco(lista):
        lista[1]["da"] = "2024-11-15"

    def fuori_ordine(lista):
        lista.reverse()

    with pytest.raises(C.ConfigError, match="sovrapposti"):
        _chiamate(m, _rompi(m, sovrapposti))[fonte]()
    with pytest.raises(C.ConfigError, match="buco fra i segmenti"):
        _chiamate(m, _rompi(m, buco))[fonte]()
    with pytest.raises(C.ConfigError, match="sovrapposti o fuori ordine"):
        _chiamate(m, _rompi(m, fuori_ordine))[fonte]()


def test_il_messaggio_dice_quale_nodo_e_quali_segmenti(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    attivo = _rompi(m, lambda lista: lista[1].update(da="2024-11-15"))
    with pytest.raises(C.ConfigError, match=r"X\.json\.ricerca\.minuto: buco fra i segmenti \[2024-11-01, 2024-11-14\) "
                                            r"e \[2024-11-15, 2024-12-01\)"):
        F.leggi_barre(m.config(attivo), DA, A, TAGLIO)


@pytest.mark.parametrize("modifica, messaggio", [
    (lambda lista: lista.clear(), "lista non vuota"),
    (lambda lista: lista.__setitem__(0, "non un oggetto"), "serve un oggetto"),
    (lambda lista: lista[0].pop("da"), "chiave «da» assente"),
    (lambda lista: lista[0].pop("a"), "chiave «a» assente"),
    (lambda lista: lista[0].update(a=20241114), "serve un testo"),
    (lambda lista: lista[0].update(a="ieri"), "non leggibile"),
    (lambda lista: lista[0].update(a=""), "non leggibile"),
    (lambda lista: lista[0].update(a="2024-11-14T00:00:00"), "senza fuso"),
    (lambda lista: lista[0].update(a="2024-11-14T06:00:00+00:00"), "non è una mezzanotte UTC"),
    (lambda lista: lista[0].update(a="2024-11-14T00:00:00+01:00"), "non è una mezzanotte UTC"),
    (lambda lista: lista[0].update(da="2024-11-14"), "vuoto o rovesciato"),
    (lambda lista: lista[0].update(da="2024-11-20"), "vuoto o rovesciato"),
])
def test_confini_e_forma_dei_segmenti_non_validi_sono_un_errore(tmp_path, dbn, modifica, messaggio):
    m = costruisci(tmp_path, dbn)
    with pytest.raises(C.ConfigError, match=messaggio):
        F.leggi_barre(m.config(_rompi(m, modifica)), DA, A, TAGLIO)


def test_i_confini_si_scrivono_come_data_o_come_istante_con_fuso(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    atteso = F.leggi_barre(m.segmenti(), DA, A, TAGLIO)[0]
    for scritto in ("2024-11-14", "2024-11-14T00:00:00+00:00", "2024-11-14T00:00:00Z", "2024-11-14T01:00:00+01:00"):
        attivo = _rompi(m, lambda lista: (lista[0].update(a=scritto), lista[1].update(da=scritto)))
        _uguali(atteso, F.leggi_barre(m.config(attivo), DA, A, TAGLIO)[0], scritto)


@pytest.mark.parametrize("quale, chiave", [("ricerca.minuto", "file"), ("ricerca.minuto", "dbn"),
                                           ("ricerca.minuto", "continuo"), ("ricerca.minuto", "cartella"),
                                           ("ricerca.simboli", "file"), ("ricerca.simboli", "chiave"),
                                           ("negoziato.quote", "chiave_manifest"), ("negoziato.quote", "manifest"),
                                           ("negoziato.quote_roll", "sha256_manifest"),
                                           ("negoziato.quote_roll", "schema"),
                                           ("negoziato.quote_roll.simbologia_v0", "sha256")])
def test_segmenti_e_chiavi_del_file_unico_nello_stesso_nodo_sono_un_errore(tmp_path, dbn, quale, chiave):
    m = costruisci(tmp_path, dbn)
    attivo = copy.deepcopy(m.attivo_seg)
    nodo = attivo
    for pezzo in quale.split("."):
        nodo = nodo[pezzo]
    nodo[chiave] = "x"
    with pytest.raises(C.ConfigError, match="una forma sola"):
        _chiamate(m, attivo)[{"ricerca.minuto": "barre", "ricerca.simboli": "codici", "negoziato.quote": "quote",
                              "negoziato.quote_roll": "quote_roll",
                              "negoziato.quote_roll.simbologia_v0": "simbologia"}[quale]]()


def test_una_nota_accanto_ai_segmenti_non_e_un_errore(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    attivo = copy.deepcopy(m.attivo_seg)
    attivo["ricerca"]["minuto"]["nota"] = "due segmenti: 2010-2025 e conferma"
    _chiamate(m, attivo)["barre"]()


def test_una_riga_fuori_dall_intervallo_del_segmento_e_un_errore(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    a = tmp_path / "seg_a"

    def riscrivi_a(ts: np.ndarray) -> None:
        _scrivi_fonte(dbn, a, "minuto_X.parquet", _barre_su(ts, m.cambio), "minuto_X.dbn.zst", "manifest_minuto.json",
                      "minuto_X", "X.v.0", [(INIZIO, CONFINE, 9)])

    # una riga alla mezzanotte del confine: nel segmento A, che arriva a 2024-11-14 escluso
    riscrivi_a(np.r_[_istanti(INIZIO, CONFINE), _ns("2024-11-14 00:00")])
    with pytest.raises(C.ConfigError, match=r"fuori dall'intervallo dichiarato del segmento \[2024-11-01"):
        F.leggi_barre(m.segmenti(), DA, A, TAGLIO)
    with pytest.raises(C.ConfigError, match="fuori dall'intervallo dichiarato"):
        F.leggi_barre(m.segmenti(), DA, _ns("2024-11-13"), TAGLIO)   # nemmeno se la riga non è nella finestra
    # una riga un minuto prima del primo giorno del segmento A
    riscrivi_a(np.r_[_ns("2024-10-31 23:59"), _istanti(INIZIO, CONFINE)])
    with pytest.raises(C.ConfigError, match="fuori dall'intervallo dichiarato"):
        F.leggi_barre(m.segmenti(), DA, A, TAGLIO)
    # lo stesso file come file unico non ha un intervallo dichiarato e si legge
    fonte = C.Nodo({**m.comune["fonti"]["minuto"], "cartella": str(a)}, "fonte")
    dati, _ = F._leggi(fonte, C.Nodo(m.attivo_unico["ricerca"]["minuto"], "desc"), "ts_event", ["open"], DA, A, TAGLIO,
                       "prova")
    assert dati["ts"].size == 10
    # le quote: lo stesso controllo, sul loro segmento
    b = tmp_path / "seg_b"
    ts = np.r_[_istanti(CONFINE, FINE), _ns("2024-12-01 00:00")]
    tab = _tabella_quote(CONFINE, FINE, m.cambio)
    tab = pa.table({"bid": np.r_[tab.column("bid").to_numpy(), 1.0], "ask": np.r_[tab.column("ask").to_numpy(), 2.0],
                    "instrument_id": pa.array(np.r_[tab.column("instrument_id").to_numpy(), 20], pa.uint32()),
                    "ts_recv": _ts(ts)})
    _scrivi_fonte(dbn, b, "bbo_Y_b.parquet", tab, "bbo_Y_b.dbn.zst", "manifest_b_bbo.json", "Y_b", "Y.v.0",
                  [(CONFINE, FINE, 20)])
    with pytest.raises(C.ConfigError, match="fuori dall'intervallo dichiarato"):
        F.leggi_quote(m.segmenti(), DA, A, TAGLIO)


def test_la_riga_all_estremo_dell_intervallo_e_ammessa(tmp_path, dbn):
    """[da, a): la riga a ``da`` sta dentro, quella ad ``a`` fuori; a mezzanotte esatta va al segmento dopo."""
    m = costruisci(tmp_path, dbn)
    barre, _ = F.leggi_barre(m.segmenti(), _ns("2024-11-13 12:00"), _ns("2024-11-14 00:01"), TAGLIO)
    assert barre.ts.tolist() == [_ns("2024-11-13 12:00"), _ns("2024-11-13 12:01"), _ns("2024-11-14 00:00")]


# ------------------------------------------------------------------ parquet a più row group
# Parquet, DBN e voce di manifesto del segmento A di ciascuna sorgente: (parquet, DBN, manifesto, chiave, continuo, contratto)
SEGMENTO_A = {"barre": ("minuto_X.parquet", "minuto_X.dbn.zst", "manifest_minuto.json", "minuto_X", "X.v.0", 9),
              "quote": ("bbo_Y.parquet", "bbo_Y.dbn.zst", "manifest_bbo.json", "Y", "Y.v.0", 19)}
COLONNA_TS = {"barre": "ts_event", "quote": "ts_recv"}


def _riscrivi_segmento_a(m: Mondo, dbn: dict, quale: str, ts: np.ndarray, righe_per_gruppo: int) -> pq.ParquetFile:
    """Riscrive il parquet del segmento A (barre o quote) con le righe negli istanti dati, nell'ordine dato, a
    ``righe_per_gruppo`` righe per row group; il manifesto del segmento prende il nuovo sha."""
    nome_pq, nome_dbn, manifest, chiave, simbolo, k = SEGMENTO_A[quale]
    tab = _barre_su(ts, m.cambio) if quale == "barre" else _quote_su(ts, m.cambio)
    _scrivi_fonte(dbn, m.radice / "seg_a", nome_pq, tab, nome_dbn, manifest, chiave, simbolo, [(INIZIO, CONFINE, k)],
                  righe_per_gruppo)
    return pq.ParquetFile(m.radice / "seg_a" / nome_pq)


def _ns_utc(valore) -> int:
    """Una statistica del piè di pagina (con o senza fuso) in ns UTC."""
    t = pd.Timestamp(valore)
    return int((t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")).value)


def _min_max_per_gruppo(pf: pq.ParquetFile, colonna: str) -> list[tuple[int, int]]:
    """Minimo e massimo (ns UTC) di una colonna temporale in ciascun row group, dalle statistiche del piè di pagina."""
    md = pf.metadata
    j = [md.schema.column(i).path for i in range(md.num_columns)].index(colonna)
    statistiche = [md.row_group(g).column(j).statistics for g in range(md.num_row_groups)]
    return [(_ns_utc(st.min), _ns_utc(st.max)) for st in statistiche]


@pytest.mark.parametrize("quale", ["barre", "quote"])
def test_un_parquet_a_piu_row_group_si_legge_come_uno_a_un_row_group(tmp_path, dbn, quale):
    """Controllo di partenza dei test che seguono: lo stesso segmento in quattro row group dà le stesse righe."""
    m = costruisci(tmp_path, dbn)
    leggi = F.leggi_barre if quale == "barre" else F.leggi_quote
    atteso, _ = leggi(m.segmenti(), DA, A, TAGLIO)
    pf = _riscrivi_segmento_a(m, dbn, quale, _istanti(INIZIO, CONFINE), 3)           # 10 righe: 3 + 3 + 3 + 1
    assert pf.num_row_groups == 4
    letto, voci = leggi(m.segmenti(), DA, A, TAGLIO)
    _uguali(atteso, letto, quale)
    assert len(voci) == 4


@pytest.mark.parametrize("dove, outlier", [
    ("dopo", "2024-11-14 00:00"),      # la mezzanotte del confine: ad ``a`` escluso, quindi fuori dal segmento A
    ("dopo", "2024-11-20 12:00"),      # dentro il segmento B, ma nel file di A
    ("prima", "2024-10-31 23:59"),     # un minuto prima del segmento
    ("prima", "2023-01-01 00:00"),
])
@pytest.mark.parametrize("quale", ["barre", "quote"])
def test_una_riga_fuori_intervallo_in_un_row_group_intermedio_si_vede(tmp_path, dbn, quale, dove, outlier):
    """Il primo e l'ultimo row group stanno dentro l'intervallo, e così quasi tutto il secondo: la riga fuori sta solo nelle
    statistiche del secondo di quattro row group. Il controllo aggrega il minimo e il massimo di TUTTI i row group, anche
    quando la finestra richiesta non contiene la riga."""
    m = costruisci(tmp_path, dbn)
    ts = _istanti(INIZIO, CONFINE)
    pf = _riscrivi_segmento_a(m, dbn, quale, np.r_[ts[:4], _ns(outlier), ts[4:]], 3)    # 11 righe: 3 + 3 + 3 + 2
    assert pf.num_row_groups == 4
    gruppi = _min_max_per_gruppo(pf, COLONNA_TS[quale])
    dentro = [(lo, hi) for lo, hi in (gruppi[0], gruppi[2], gruppi[3]) if _ns(INIZIO) <= lo and hi < _ns(CONFINE)]
    assert len(dentro) == 3                                                         # solo il secondo row group è fuori
    assert gruppi[1][1 if dove == "dopo" else 0] == _ns(outlier)
    leggi = F.leggi_barre if quale == "barre" else F.leggi_quote
    for finestra in ((DA, A), (DA, _ns("2024-11-13")), (_ns("2024-11-13"), A)):
        with pytest.raises(C.ConfigError, match=r"fuori dall'intervallo dichiarato del segmento "
                                                r"\[2024-11-01 00:00:00\+00:00, 2024-11-14 00:00:00\+00:00\)"):
            leggi(m.segmenti(), *finestra, TAGLIO)
    # il segmento B, intatto, si legge da solo
    assert leggi(m.segmenti(), _ns("2024-11-14"), A, TAGLIO)[0].ts.size == 20


@pytest.mark.parametrize("quale", ["barre", "quote"])
def test_una_riga_oltre_il_taglio_in_un_row_group_intermedio_ferma_la_lettura(tmp_path, dbn, quale):
    """Lo stesso per il taglio: il massimo si cerca in tutti i row group, non solo nell'ultimo."""
    m = costruisci(tmp_path, dbn)
    ts = _istanti(INIZIO, CONFINE)
    pf = _riscrivi_segmento_a(m, dbn, quale, np.r_[ts[:4], TAGLIO + 7 * NS_MIN, ts[4:]], 3)
    assert pf.num_row_groups == 4 and _min_max_per_gruppo(pf, COLONNA_TS[quale])[3][1] < TAGLIO
    leggi = F.leggi_barre if quale == "barre" else F.leggi_quote
    with pytest.raises(T.TaglioViolato, match="oltre il taglio"):
        leggi(m.segmenti(), _ns("2024-11-12"), _ns("2024-11-13"), TAGLIO)


@pytest.mark.parametrize("nodo, chiave", [
    ("ricerca.minuto", "barre"), ("negoziato.quote", "quote"), ("ricerca.minuto", "continuo_ricerca"),
    ("negoziato.quote", "continuo_negoziato"), ("negoziato.quote_roll", "quote_roll"),
    ("negoziato.quote_roll.simbologia_v0", "simbologia")])
def test_lo_sha_sbagliato_del_secondo_segmento_ferma_la_lettura(tmp_path, dbn, nodo, chiave):
    m = costruisci(tmp_path, dbn)
    attivo = copy.deepcopy(m.attivo_seg)
    n = attivo
    for pezzo in nodo.split("."):
        n = n[pezzo]
    s = n["segmenti"][1]
    if chiave in ("barre", "quote"):          # lo sha del parquet nel manifesto del segmento
        p = Path(s["cartella"]) / s["manifest"]
        dati = json.loads(p.read_text(encoding="utf-8"))
        dati["file"][s["chiave_manifest"]]["sha256_parquet"] = "0" * 64
        p.write_text(json.dumps(dati), encoding="utf-8")
    elif chiave.startswith("continuo"):       # lo sha del DBN nel manifesto del segmento
        p = Path(s["cartella"]) / s["manifest"]
        dati = json.loads(p.read_text(encoding="utf-8"))
        dati["file"][s["chiave_manifest"]]["sha256_dbn"] = "0" * 64
        p.write_text(json.dumps(dati), encoding="utf-8")
    else:                                     # lo sha dichiarato in config
        s["sha256_manifest" if chiave == "quote_roll" else "sha256"] = "0" * 64
    chiamate = _chiamate(m, attivo)
    with pytest.raises(C.ConfigError, match="diverso dal manifesto"):
        chiamate[chiave]()
    _chiamate(m, attivo, DA, _ns("2024-11-14"))[chiave]()       # il primo segmento, intatto, si legge da solo


def test_sha_assente_nel_manifesto_del_segmento(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    s = m.attivo_seg["ricerca"]["minuto"]["segmenti"][1]
    p = Path(s["cartella"]) / s["manifest"]
    dati = json.loads(p.read_text(encoding="utf-8"))
    dati["file"][s["chiave_manifest"]].pop("sha256_parquet")
    p.write_text(json.dumps(dati), encoding="utf-8")
    with pytest.raises(C.ConfigError, match="sha assente nel manifesto"):
        F.leggi_barre(m.segmenti(), DA, A, TAGLIO)


def test_la_finestra_deve_stare_nei_segmenti_fino_al_taglio(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    fuori = _ns("2024-12-05")
    for nome in ("barre", "quote"):
        with pytest.raises(C.ConfigError, match="oltre l'ultimo segmento"):
            _chiamate(m, m.attivo_seg, DA, fuori)[nome]()
    assert _chiamate(m, m.attivo_seg, DA, FINE_NS)["barre"]()[0].ts.size == 30      # fino alla fine dei segmenti
    with pytest.raises(C.ConfigError, match="nessun segmento tocca la finestra"):
        _chiamate(m, m.attivo_seg, _ns("2024-10-01"), _ns("2024-10-20"))["barre"]()
    for nome in ("continuo_ricerca", "continuo_negoziato", "codici"):
        with pytest.raises(C.ConfigError, match="nessun segmento tocca la finestra"):
            _chiamate(m, m.attivo_seg, _ns("2024-10-01"), _ns("2024-10-20"))[nome]()


def test_oltre_il_taglio_la_finestra_si_ferma_al_taglio(tmp_path, dbn):
    """Lo step chiede le quote un minuto oltre la sua finestra, che finisce al più al taglio: non è un errore."""
    m = costruisci(tmp_path, dbn)
    taglio = FINE_NS
    for nome in ("barre", "quote", "continuo_ricerca", "continuo_negoziato", "quote_roll"):
        _chiamate(m, m.attivo_seg, DA, taglio + NS_MIN, taglio)[nome]()
    with pytest.raises(C.ConfigError, match="oltre l'ultimo segmento"):
        _chiamate(m, m.attivo_seg, DA, taglio + NS_MIN, taglio + NS_MIN)["barre"]()   # con il taglio più in là sì


def test_senza_segmento_che_tocca_la_finestra_la_seconda_fonte_e_vuota(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    finestre, voci = _chiamate(m, m.attivo_seg, _ns("2024-10-01"), _ns("2024-10-20"))["quote_roll"]()
    assert finestre == () and voci == []


def test_il_taglio_vale_per_ogni_segmento(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    taglio = _ns("2024-11-16")      # il file B arriva al 17/11: lo step non lo legge
    with pytest.raises(T.TaglioViolato, match="oltre il taglio"):
        _chiamate(m, m.attivo_seg, DA, _ns("2024-11-15"), taglio)["barre"]()
    _chiamate(m, m.attivo_seg, DA, _ns("2024-11-14"), taglio)["barre"]()   # il solo segmento A sta sotto il taglio


def test_tipi_diversi_fra_i_segmenti_sono_un_errore_non_una_promozione(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    b = tmp_path / "seg_b"
    _scrivi_fonte(dbn, b, "minuto_X_b.parquet", _tabella_barre(CONFINE, FINE, m.cambio, volume=pa.int64()),
                  "minuto_X_b.dbn.zst", "manifest_b.json", "minuto_X_b", "X.v.0", [(CONFINE, FINE, 10)])
    with pytest.raises(C.ConfigError, match="colonna «volume» con tipi diversi nei segmenti"):
        F.leggi_barre(m.segmenti(), DA, A, TAGLIO)
    F.leggi_barre(m.segmenti(), _ns("2024-11-14"), A, TAGLIO)   # un segmento solo non confronta niente


def test_il_simbolo_del_continuo_deve_essere_lo_stesso_in_ogni_segmento(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    b = tmp_path / "seg_b"
    dbn[str(b / "minuto_X_b.dbn.zst")] = _mappe_dbn("Z.v.0", [(CONFINE, FINE, 10)])
    attivo = copy.deepcopy(m.attivo_seg)
    attivo["ricerca"]["minuto"]["segmenti"][1]["continuo"] = "Z.v.0"
    with pytest.raises(C.ConfigError, match=r"simbolo del continuo diverso fra i segmenti \(X.v.0, Z.v.0\)"):
        F.continuo_ricerca(m.config(attivo), DA, A)


def test_segmento_con_dbn_che_non_copre_il_suo_intervallo(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    b = tmp_path / "seg_b"
    dbn[str(b / "minuto_X_b.dbn.zst")] = _mappe_dbn("X.v.0", [("2024-12-01", "2024-12-20", 10)])
    with pytest.raises(C.ConfigError, match="nessun intervallo del continuo X.v.0 dentro il segmento"):
        F.continuo_ricerca(m.segmenti(), DA, A)
    dbn[str(b / "minuto_X_b.dbn.zst")] = _mappe_dbn("W.v.0", [(CONFINE, FINE, 10)])
    with pytest.raises(C.ConfigError, match="nessuna mappa per X.v.0"):
        F.continuo_ricerca(m.segmenti(), DA, A)


@pytest.mark.parametrize("funzione, dbn_unico, dbn_b, simbolo, ids", [
    ("continuo_ricerca", "unico/minuto_X.dbn.zst", "seg_b/minuto_X_b.dbn.zst", "X.v.0", (9, 10)),
    ("continuo_negoziato", "unico/bbo_Y.dbn.zst", "seg_b/bbo_Y_b.dbn.zst", "Y.v.0", (19, 20)),
])
def test_stesso_contratto_ai_due_lati_ma_dbn_nuovo_che_parte_un_giorno_dopo_non_si_fonde(
        tmp_path, dbn, funzione, dbn_unico, dbn_b, simbolo, ids):
    """Il confine fra due segmenti non è un cambio di contratto solo se i due intervalli del contratto si toccano: se il
    DBN del segmento nuovo comincia un giorno dopo il confine, i due intervalli dello stesso contratto restano due e il
    giorno scoperto non ha contratto (−1), come in un DBN unico con lo stesso buco. A fermarlo è poi il controllo «contratto
    uguale al continuo del giorno UTC» dello step 1, se quel giorno ha barre: qui non si decide niente in silenzio."""
    m = costruisci(tmp_path, dbn, cambio="2024-11-16")           # il contratto k0 sta da una parte e dall'altra del confine
    k0, k1 = ids
    giorno_dopo = "2024-11-15"
    dbn[str(tmp_path / dbn_b)] = _mappe_dbn(simbolo, [(giorno_dopo, "2024-11-16", k0), ("2024-11-16", FINE, k1)])
    dbn[str(tmp_path / dbn_unico)] = _mappe_dbn(simbolo, [(INIZIO, CONFINE, k0), (giorno_dopo, "2024-11-16", k0),
                                                          ("2024-11-16", FINE, k1)])
    funz = getattr(F, funzione)
    c_s, voci = funz(m.segmenti(), DA, A)
    c_u, _ = funz(m.unico(), DA, A)
    _uguali_continuo(c_u, c_s)
    assert [str(x) for x in c_s.inizio] == [INIZIO, giorno_dopo, "2024-11-16"]       # tre intervalli: nessuna fusione
    assert [str(x) for x in c_s.fine] == [CONFINE, "2024-11-16", FINE] and c_s.inst.tolist() == [k0, k0, k1]
    giorni = np.array(["2024-11-13", CONFINE, giorno_dopo, "2024-11-16"], dtype="datetime64[D]")
    assert c_s.contratto_del_giorno(giorni).tolist() == [k0, -1, k0, k1]               # il 14/11 non ha nessun contratto
    assert len(voci) == 2 and len(c_s.sha256_dbn) == 2
    # se invece il DBN nuovo parte al confine, lo stesso contratto è un intervallo solo
    dbn[str(tmp_path / dbn_b)] = _mappe_dbn(simbolo, [(CONFINE, "2024-11-16", k0), ("2024-11-16", FINE, k1)])
    unito, _ = funz(m.segmenti(), DA, A)
    assert [str(x) for x in unito.inizio] == [INIZIO, "2024-11-16"] and unito.inst.tolist() == [k0, k1]
    assert unito.contratto_del_giorno(giorni).tolist() == [k0, k0, k0, k1]


def test_stesso_instrument_id_con_due_codici_nei_segmenti_e_un_errore(tmp_path, dbn):
    m = costruisci(tmp_path, dbn, cambio="2024-11-16")     # il contratto 9 sta in entrambe le mappe
    b = tmp_path / "seg_b"
    _scrivi_mappe(b, "mappe_X.json", "X.v.0", _ritaglia(_continuo_ids(m.cambio, (9, 10)), CONFINE, FINE),
                  {9: "ALTRO", 10: "XG5"})
    with pytest.raises(C.ConfigError, match=r"instrument_id 9 con due codici nei segmenti \(XZ4, ALTRO\)"):
        F.codici_ricerca(m.segmenti(), DA, A)
    assert F.codici_ricerca(m.segmenti(), _ns("2024-11-14"), A)[0] == {9: "ALTRO", 10: "XG5"}   # un segmento solo


def test_le_mappe_dei_codici_di_un_segmento_senza_la_chiave_sono_un_errore(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    (tmp_path / "seg_b" / "mappe_X.json").write_text(json.dumps({"mappe": {"altro": [[1, 2, 3, "x"]]}}))
    with pytest.raises(C.ConfigError, match="nessuna mappa per X.v.0"):
        F.codici_ricerca(m.segmenti(), DA, A)


def _riscrivi_simbologia(m: Mondo, segmento: int, righe: list[dict]) -> dict:
    """Riscrive la simbologia del segmento e restituisce la config con il suo nuovo sha."""
    attivo = copy.deepcopy(m.attivo_seg)
    s = attivo["negoziato"]["quote_roll"]["simbologia_v0"]["segmenti"][segmento]
    p = Path(s["file"])
    p.write_text(json.dumps({s["chiave"]: righe}), encoding="utf-8")
    s["sha256"] = C.sha256_file(p)
    return attivo


def test_la_simbologia_deve_abbinare_ogni_intervallo_del_continuo(tmp_path, dbn):
    m = costruisci(tmp_path, dbn, cambio="2024-11-16")

    def nodo(attivo: dict) -> C.Nodo:
        return C.Nodo(attivo, "X.json")["negoziato"]["quote_roll"]["simbologia_v0"]

    cont, _ = F.continuo_negoziato(m.segmenti(), DA, A)
    b = json.loads(Path(m.attivo_seg["negoziato"]["quote_roll"]["simbologia_v0"]["segmenti"][1]["file"]
                       ).read_text(encoding="utf-8"))["intervalli_del_continuo"]
    # il contratto 19 attraversa il confine: 11-01 → 11-14 nel segmento A, 11-14 → 11-16 nel B
    assert b[0] == {"d0": "2024-11-14", "d1": "2024-11-16", "instrument_id": 19, "codice": "QZ4"}
    # senza la riga che copre il resto dell'intervallo, l'intervallo del continuo non è coperto
    attivo = _riscrivi_simbologia(m, 1, b[1:])
    with pytest.raises(C.ConfigError,
                       match=r"nessun codice per l'intervallo 2024-11-01 → 2024-11-16 \(instrument_id 19\)"):
        F.codici_continuo(nodo(attivo), cont, DA, A)
    # un buco dentro l'intervallo: la riga del segmento B comincia un giorno dopo
    attivo = _riscrivi_simbologia(m, 1, [dict(b[0], d0="2024-11-15"), *b[1:]])
    with pytest.raises(C.ConfigError, match="nessun codice per l'intervallo"):
        F.codici_continuo(nodo(attivo), cont, DA, A)
    # due codici per lo stesso contratto ai due lati del confine
    attivo = _riscrivi_simbologia(m, 1, [dict(b[0], codice="ALTRO"), *b[1:]])
    with pytest.raises(C.ConfigError, match="instrument_id 19 con due codici"):
        F.codici_continuo(nodo(attivo), cont, DA, A)
    # due contratti con lo stesso codice
    attivo = _riscrivi_simbologia(m, 1, [b[0], dict(b[1], codice="QZ4")])
    with pytest.raises(C.ConfigError, match="due instrument_id con lo stesso codice"):
        F.codici_continuo(nodo(attivo), cont, DA, A)
    # un segmento senza intervalli, o una riga malformata
    with pytest.raises(C.ConfigError, match="nessun intervallo «intervalli_del_continuo»"):
        F.codici_continuo(nodo(_riscrivi_simbologia(m, 1, [])), cont, DA, A)
    with pytest.raises(C.ConfigError, match="intervallo della simbologia non valido"):
        F.codici_continuo(nodo(_riscrivi_simbologia(m, 1, [{"d0": "2024-11-14"}])), cont, DA, A)


def _simbologia_scritta(m: Mondo, segmento: int) -> list[dict]:
    """Le righe della simbologia del segmento come stanno su disco (da leggere prima di riscriverla)."""
    s = m.attivo_seg["negoziato"]["quote_roll"]["simbologia_v0"]["segmenti"][segmento]
    return json.loads(Path(s["file"]).read_text(encoding="utf-8"))[s["chiave"]]


def _nodo_simbologia(attivo: dict) -> C.Nodo:
    return C.Nodo(attivo, "X.json")["negoziato"]["quote_roll"]["simbologia_v0"]


@pytest.mark.parametrize("d1_oltre", ["2024-11-15", "2024-11-16", "2024-12-10"])
def test_le_righe_della_simbologia_si_ritagliano_anche_alla_fine_del_segmento(tmp_path, dbn, d1_oltre):
    """Una simbologia chiesta con la fine più in là del segmento ha righe che escono dal suo ``a``: si ritagliano ad ``a``
    (come quelle che cominciano prima di ``da``), altrimenti si sovrapporrebbero alla prima riga del segmento dopo e
    l'intervallo del continuo non avrebbe il suo codice. Una riga tutta oltre ``a`` sparisce."""
    m = costruisci(tmp_path, dbn, cambio="2024-11-16")
    a_scritta = _simbologia_scritta(m, 0)
    assert a_scritta == [{"d0": INIZIO, "d1": CONFINE, "instrument_id": 19, "codice": "QZ4"}]
    righe = [dict(a_scritta[0], d1=d1_oltre),                       # il contratto 19 oltre il confine: tocca la riga di B
             {"d0": "2024-11-16", "d1": FINE, "instrument_id": 20, "codice": "QG5"}]       # il 20 è del segmento B
    attivo = _riscrivi_simbologia(m, 0, righe)
    cont, _ = F.continuo_negoziato(m.segmenti(), DA, A)
    codici, voci = F.codici_continuo(_nodo_simbologia(attivo), cont, DA, A)
    cont_u, _ = F.continuo_negoziato(m.unico(), DA, A)
    atteso, _ = F.codici_continuo(m.unico().attivo["negoziato"]["quote_roll"]["simbologia_v0"], cont_u, DA, A)
    assert codici == atteso == CODICI_QUOTE
    assert [v["segmento_da"] for v in voci] == [INIZIO, CONFINE]


@pytest.mark.parametrize("segmento, modifica, messaggio", [
    # segmento A: l'intervallo del 19 comincia il 01/11, la sua prima riga il 03/11
    (0, lambda righe: [dict(righe[0], d0="2024-11-03")],
     r"nessun codice per l'intervallo 2024-11-01 → 2024-11-16 \(instrument_id 19\)"),
    # segmento B: l'intervallo del 20 comincia il 16/11, la sua prima riga il 17/11
    (1, lambda righe: [righe[0], dict(righe[1], d0="2024-11-17")],
     r"nessun codice per l'intervallo 2024-11-16 → 2024-12-01 \(instrument_id 20\)"),
    # una riga che comincia PRIMA dell'intervallo (15/11 invece di 16/11) non lo copre «esattamente»
    (1, lambda righe: [righe[0], dict(righe[1], d0="2024-11-15")],
     r"nessun codice per l'intervallo 2024-11-16 → 2024-12-01 \(instrument_id 20\)"),
])
def test_la_prima_riga_della_simbologia_deve_cominciare_dove_comincia_l_intervallo(tmp_path, dbn, segmento, modifica,
                                                                                  messaggio):
    """Le righe di un contratto coprono il suo intervallo del continuo dall'inizio alla fine, una dopo l'altra: una prima
    riga che comincia dopo (o prima) dell'inizio dell'intervallo è un errore, come un buco o una coda mancante."""
    m = costruisci(tmp_path, dbn, cambio="2024-11-16")
    cont, _ = F.continuo_negoziato(m.segmenti(), DA, A)
    attivo = _riscrivi_simbologia(m, segmento, modifica(_simbologia_scritta(m, segmento)))
    with pytest.raises(C.ConfigError, match=messaggio):
        F.codici_continuo(_nodo_simbologia(attivo), cont, DA, A)


def test_la_simbologia_dei_segmenti_non_toccati_non_si_legge(tmp_path, dbn):
    m = costruisci(tmp_path, dbn, cambio="2024-11-16")
    (tmp_path / "seg_a" / "simbologia.json").write_text("{}", encoding="utf-8")   # diverso dallo sha in config
    nodo = m.segmenti().attivo["negoziato"]["quote_roll"]["simbologia_v0"]
    da = _ns("2024-11-14")
    solo_b, _ = F.continuo_negoziato(m.segmenti(), da, A)
    codici, voci = F.codici_continuo(nodo, solo_b, da, A)
    assert codici == CODICI_QUOTE and [v["segmento_da"] for v in voci] == [CONFINE]
    assert F.codici_continuo(nodo, solo_b, _ns("2024-10-01"), _ns("2024-10-02")) == ({}, [])   # niente da abbinare
    tutto, _ = F.continuo_negoziato(m.segmenti(), DA, A)
    with pytest.raises(C.ConfigError, match="diverso dal manifesto"):
        F.codici_continuo(nodo, tutto, DA, A)


def test_una_finestra_comprata_non_puo_uscire_dal_suo_segmento(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    roll = tmp_path / "roll_b" / "manifest_bbo_roll.json"
    dati = json.loads(roll.read_text(encoding="utf-8"))
    dati["file"]["QG5_2024-11-15"]["inizio"] = "2024-11-13"     # comincia nel segmento A
    roll.write_text(json.dumps(dati), encoding="utf-8")
    attivo = copy.deepcopy(m.attivo_seg)
    attivo["negoziato"]["quote_roll"]["segmenti"][1]["sha256_manifest"] = C.sha256_file(roll)
    with pytest.raises(C.ConfigError, match=r"esce dall'intervallo del segmento \[2024-11-14, 2024-12-01\)"):
        _chiamate(m, attivo, _ns("2024-11-15"), A)["quote_roll"]()


def test_lo_schema_del_manifesto_d_acquisto_si_controlla_in_ogni_segmento(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    attivo = copy.deepcopy(m.attivo_seg)
    attivo["negoziato"]["quote_roll"]["segmenti"][1]["schema"] = "ohlcv-1m"
    with pytest.raises(C.ConfigError, match="schema bbo-1m, atteso ohlcv-1m"):
        _chiamate(m, attivo)["quote_roll"]()


def test_un_nodo_assente_e_un_errore():
    with pytest.raises(C.ConfigError, match="sorgente non dichiarata"):
        F.a_segmenti(None, F.CHIAVI_FILE_UNICO_FONTE)   # type: ignore[arg-type]


# ------------------------------------------------------------------------------- prepara dello step 1 (catena intera)
def _prepara_con(monkeypatch, cfg: C.Config, d: str):
    """``step1_dati.prepara`` su una config sintetica: la sola cosa sostituita sono le dipendenze che non c'entrano con le
    fonti (config sigillate, calendario, specifiche, eccezioni, parametri, calendario del contratto negoziato)."""
    from pipeline.s01_dati import s1_2_continui as S1

    E = np.array([_ns(f"{d} 00:00") + i * NS_MIN for i in range(3)], np.int64)
    finto_cal = types.SimpleNamespace(griglia=lambda d0, d1: (E, None, None))
    comune = {**cfg.comune.dati, "taglio_utc": FINE + "T00:00:00+00:00"}
    attivo = copy.deepcopy(cfg.attivo.dati)
    attivo["calendario"] = {"gruppo": "g"}
    attivo["bersagli_anticipo"] = {"pivot_righe": None}
    attivo["ricerca"]["voce_costi"] = "X"
    attivo["negoziato"].update({"voce_costi": "Y", "contratto_negoziato": "-", "radice": "Y"})
    cfg2 = dataclasses.replace(cfg, comune=C.Nodo(comune, "comune.json"), attivo=C.Nodo(attivo, "X.json"))
    monkeypatch.setattr(S1, "carica", lambda asset: cfg2)
    monkeypatch.setattr(S1.Parametri, "da_config", classmethod(lambda cls, c: None))
    monkeypatch.setattr(S1.Calendario, "da_config", classmethod(lambda cls, *a: finto_cal))
    monkeypatch.setattr(S1, "specifiche", lambda c, voce: types.SimpleNamespace(voce=voce))
    monkeypatch.setattr(S1.Eccezioni, "da_config", classmethod(lambda cls, n: None))
    monkeypatch.setattr(S1.N, "calendario_negoziato", lambda *a, **k: [])
    day = dt.date.fromisoformat(d)
    return S1.prepara("X", day, day)


@pytest.mark.parametrize("cambio", CAMBI)
def test_prepara_dello_step_1_con_i_segmenti_da_gli_stessi_ingressi_del_file_unico(tmp_path, dbn, monkeypatch, cambio):
    """Il file unico e i due segmenti, a cavallo del confine: barre, quote, mappe del continuo, codici, finestre della
    seconda fonte uguali; il manifesto elenca in più i file di ogni segmento (manifesto, file, DBN, mappa, simbologia)."""
    m = costruisci(tmp_path, dbn, cambio)
    u = _prepara_con(monkeypatch, m.unico(), "2024-11-14")
    s = _prepara_con(monkeypatch, m.segmenti(), "2024-11-14")
    _uguali(u.barre, s.barre, "barre")
    _uguali(u.quote, s.quote, "quote")
    _uguali_continuo(u.ricerca, s.ricerca)
    _uguali_continuo(u.negoziato, s.negoziato)
    assert u.codici == s.codici and u.seconda.codici_v0 == s.seconda.codici_v0
    assert [f.nome for f in u.seconda.finestre] == [f.nome for f in s.seconda.finestre]
    for fu, fs in zip(u.seconda.finestre, s.seconda.finestre):
        _uguali(fu, fs, "finestra")
    assert s.barre.ts.size > 0 and s.quote.ts.size > 0 and len(s.seconda.finestre) == 1     # la finestra comprata del 15/11
    ruoli_u = [f["ruolo"] for f in u.fonti]
    ruoli_s = [f["ruolo"] for f in s.fonti]
    assert len(ruoli_s) > len(ruoli_u)
    for etichetta in (ETICHETTA_A, ETICHETTA_B):
        assert any(r.endswith(etichetta) for r in ruoli_s), etichetta
    assert all(f.get("segmento_da") and f.get("segmento_a") for f in s.fonti if f["ruolo"].endswith(("]", ")")))
    assert all("segmento_da" not in f for f in u.fonti)


# ------------------------------------------------------------------ sigilli dei manifesti e delle mappe (revisione R3)
def _chiamate_sigillate(m: Mondo, attivo: dict, da: int = DA, a: int = A) -> dict[str, Callable]:
    """Le letture con gli sha scritti in config come sono (senza risigillare)."""
    cfg = m.config(attivo, risigilla=False)
    return {"barre": lambda: F.leggi_barre(cfg, da, a, TAGLIO), "quote": lambda: F.leggi_quote(cfg, da, a, TAGLIO),
            "continuo_ricerca": lambda: F.continuo_ricerca(cfg, da, a),
            "continuo_negoziato": lambda: F.continuo_negoziato(cfg, da, a),
            "codici": lambda: F.codici_ricerca(cfg, da, a)}


@pytest.mark.parametrize("nodo, chiave", [("ricerca.minuto", "barre"), ("negoziato.quote", "quote"),
                                          ("ricerca.minuto", "continuo_ricerca"),
                                          ("negoziato.quote", "continuo_negoziato")])
def test_un_manifesto_di_segmento_cambiato_dopo_il_sigillo_ferma_la_lettura(tmp_path, dbn, nodo, chiave):
    """Il manifesto di quadro_ricerca del secondo segmento riscritto dopo il sigillo, con voci coerenti coi file (un
    manifesto «rifatto»): lo sha del parquet e del DBN tornerebbero, ma lo sha del manifesto no."""
    m = costruisci(tmp_path, dbn)
    n = m.attivo_seg
    for pezzo in nodo.split("."):
        n = n[pezzo]
    s = n["segmenti"][1]
    p = Path(s["cartella"]) / s["manifest"]
    dati = json.loads(p.read_text(encoding="utf-8"))
    dati["nota"] = "riscritto dopo il sigillo"
    p.write_text(json.dumps(dati), encoding="utf-8")
    chiamate = _chiamate_sigillate(m, m.attivo_seg)
    with pytest.raises(C.ConfigError, match=r"manifesto .* del segmento \[2024-11-14, 2024-12-01\): sha256 .* diverso"):
        chiamate[chiave]()
    _chiamate_sigillate(m, m.attivo_seg, DA, _ns("2024-11-14"))[chiave]()     # il primo segmento, intatto, si legge
    _chiamate(m, m.attivo_seg)[chiave]()                                      # risigillato, si legge


def test_la_mappa_dei_codici_di_un_segmento_cambiata_dopo_il_sigillo_ferma_la_lettura(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    p = Path(m.attivo_seg["ricerca"]["simboli"]["segmenti"][1]["cartella"]) / "mappe_X.json"
    p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")       # stesso contenuto JSON, altri byte
    with pytest.raises(C.ConfigError, match=r"mappa dei codici mappe_X.json del segmento \[2024-11-14, 2024-12-01\)"):
        _chiamate_sigillate(m, m.attivo_seg)["codici"]()
    _chiamate_sigillate(m, m.attivo_seg, DA, _ns("2024-11-14"))["codici"]()
    assert _chiamate(m, m.attivo_seg)["codici"]()[0] == CODICI_RICERCA


@pytest.mark.parametrize("dove, chiave", [(("ricerca", "minuto"), "sha256_manifest"),
                                          (("negoziato", "quote"), "sha256_manifest"),
                                          (("ricerca", "simboli"), "sha256")])
def test_lo_sha_sigillato_e_obbligatorio_nella_forma_a_segmenti(tmp_path, dbn, dove, chiave):
    m = costruisci(tmp_path, dbn)
    lettura = {("ricerca", "minuto"): "barre", ("negoziato", "quote"): "quote", ("ricerca", "simboli"): "codici"}[dove]
    for valore, messaggio in ((None, f"«{chiave}» assente"), ("", "64 cifre esadecimali"), ("A" * 64, "64 cifre"),
                              (5, "64 cifre esadecimali")):
        attivo = copy.deepcopy(m.attivo_seg)
        s = attivo[dove[0]][dove[1]]["segmenti"][0]
        if valore is None:
            s.pop(chiave)
        else:
            s[chiave] = valore
        with pytest.raises(C.ConfigError, match=messaggio):
            _chiamate_sigillate(m, attivo)[lettura]()


def test_le_voci_del_manifesto_dello_step_portano_lo_sha_sigillato(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    _b, voci = F.leggi_barre(m.config(m.attivo_seg, risigilla=False), DA, A, TAGLIO)
    manifesti = [v for v in voci if v["ruolo"].startswith("manifesto ")]
    assert [v["sha256"] for v in manifesti] == [s["sha256_manifest"] for s in m.attivo_seg["ricerca"]["minuto"]["segmenti"]]
    _c, voci_c = F.codici_ricerca(m.config(m.attivo_seg, risigilla=False), DA, A)
    assert [v["sha256"] for v in voci_c] == [s["sha256"] for s in m.attivo_seg["ricerca"]["simboli"]["segmenti"]]


def test_la_forma_a_file_unico_non_vuole_le_chiavi_nuove(tmp_path, dbn):
    m = costruisci(tmp_path, dbn)
    assert "sha256_manifest" not in m.attivo_unico["ricerca"]["minuto"] and "sha256" not in m.attivo_unico["ricerca"]["simboli"]
    for nome, chiamata in _chiamate_sigillate(m, m.attivo_unico).items():
        chiamata()
