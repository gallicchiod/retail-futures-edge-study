"""Test dello step 2 della pipeline pulita su dati sintetici (nessun dato vero, nessun file scritto)."""
from __future__ import annotations

import ast
import dataclasses
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa
import pytest

from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import CARTELLA_CONFIG, Config, Nodo, carica_json
from pipeline.comune.costi import Specifiche
from pipeline.comune.fonti import Barre, Continuo
from pipeline.s02_ingressi.input import esterni, fe, incrociati
from pipeline.s02_ingressi.input.serie import Serie
from pipeline.s01_dati.s1_2_continui import Eccezioni, Parametri
from pipeline.s01_dati.s1_2_continui import calcola as calcola1
from pipeline.s02_ingressi.step2_input import calcola as calcola2

CT = ZoneInfo("America/Chicago")
PAR1 = Parametri(buco_max_min=30, quote_eta_max_min=5, spread_max_tick=50, salto_k_atr=1e9, salto_barre_atr=60,
                 vuoto_estremo_min=10_000, tolleranza_griglia=1e-6)
SPEC = Specifiche(voce="X", tick=0.1, banda=(1.0, 1e9))
ECC = Eccezioni(frozenset(), frozenset(), {})
CAL = Calendario(fuso=CT, apertura=dt.time(17, 0), chiusura=dt.time(16, 0), giorni=frozenset(range(5)), speciali={},
                 pause=(), copertura=((dt.date(2017, 1, 1), dt.date(2025, 12, 31)),))
G0, G1 = dt.date(2024, 11, 11), dt.date(2024, 11, 22)


def utc_ns(locale: str) -> int:
    return int(pd.Timestamp(locale).tz_localize(CT).tz_convert("UTC").value)


def griglia(d0: dt.date, d1: dt.date) -> np.ndarray:
    return CAL.griglia(d0, d1)[0]


def barre(minuti: np.ndarray, seme: int, base: float = 2000.0, salti: dict | None = None) -> Barre:
    """Passeggiata casuale sulla griglia del tick 0,1; ``salti`` = {indice: salto in punti} (riaperture piantate)."""
    rng = np.random.default_rng(seme)
    passi = rng.choice([-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3], size=minuti.size)
    for i, x in (salti or {}).items():
        passi[i] += x
    close = np.round(base + np.cumsum(passi), 1)
    open_ = np.round(np.r_[base, close[:-1]], 1)
    for i, x in (salti or {}).items():
        open_[i] = np.round(open_[i] + x, 1)
    high = np.round(np.maximum(open_, close) + rng.choice([0.0, 0.1, 0.2], size=minuti.size), 1)
    low = np.round(np.minimum(open_, close) - rng.choice([0.0, 0.1, 0.2], size=minuti.size), 1)
    vol = rng.integers(1, 50, size=minuti.size)
    return Barre(ts=minuti.astype(np.int64), open=open_, high=high, low=low, close=close, volume=vol.astype(np.int64),
                 inst=np.full(minuti.size, 7, np.int64))


def minuto(b: Barre, fino: int | None = None, d1: dt.date = G1) -> pa.Table:
    k = Continuo(simbolo="X.v.0", inizio=np.array([np.datetime64("2024-01-01", "D")]),
                 fine=np.array([np.datetime64("2025-01-01", "D")]), inst=np.array([7], np.int64), sha256_dbn=("0" * 64,))
    if fino is not None:
        d1 = min(d1, pd.Timestamp(CAL.etichette(np.array([fino - NS_MIN]))[0]).date())
    return calcola1(b, None, CAL, G0, d1, k, None, {7: "XZ4"}, SPEC, None, ECC, PAR1, None, fino).minuto


def config(incrociati_: list[str], cot: bool) -> Config:
    comune = carica_json(CARTELLA_CONFIG / "comune.json")
    attivo = Nodo({"asset": "X", "input": {"incrociati": incrociati_, "eventi": ["macro"],
                                          "cot": {"file": "-", "categoria": "-", "colonna_disponibile": "-"} if cot else None}},
                  "X.json")
    return Config(asset="X", comune=comune, attivo=attivo, calendario=Nodo({}, "cal"), eccezioni=Nodo({}, "ecc"),
                  file_letti={})


def cot_sintetico(disponibili: list[str]) -> esterni.Cot:
    t = np.array([pd.Timestamp(x, tz="UTC").value for x in disponibili], np.int64)
    netto = np.linspace(0.1, 0.2, t.size)
    return esterni.Cot(disponibile=t, netto=netto, variazione=np.r_[np.nan, np.diff(netto)],
                       file=esterni.FileLetto("-", "-", t.size, 0, "-"))


def eventi_sintetici() -> dict:
    t = np.array([pd.Timestamp(x, tz="UTC").value for x in ("2024-11-13 13:30", "2024-11-15 15:00", "2024-11-20 19:00")])
    return {"macro": (t, np.array([True, False, True]))}


@pytest.fixture(scope="module")
def dati():
    m = griglia(G0, G1)
    togli = np.zeros(m.size, bool)
    togli[3000:3012] = True        # buco corto dell'asset: riempito
    a = barre(m[~togli], 1)
    m_x = m.copy()
    togli_x = np.zeros(m.size, bool)
    togli_x[5000:5019] = True      # buco corto del mercato incrociato, riempito alla sua chiusura
    togli_x[8000:8090] = True      # buco lungo del mercato incrociato (oltre la tolleranza)
    x = barre(m_x[~togli_x], 2, base=50.0)
    return a, x, m


# --------------------------------------------------------------------------------------------- serie P e R
def test_alla_riapertura_il_true_range_e_high_meno_low_e_il_salto_resta_nei_rendimenti():
    m = griglia(G0, dt.date(2024, 11, 12))
    prima_dopo = int(np.searchsorted(m, utc_ns("2024-11-11 17:00")))
    b = barre(m, 3, salti={prima_dopo: 25.0})
    s = Serie.da_tabella(minuto(b, d1=dt.date(2024, 11, 12)))
    i = int(np.flatnonzero(s.dopo_pausa)[1])
    tr = fe.true_range_p(s)
    _o, h, l, _c = s.prezzi("P")
    assert tr[i] == pytest.approx(h[i] - l[i], rel=1e-12)
    _loR, _lhR, _llR, lcR = s.log_prezzi("R")
    _loP, _lhP, _llP, lcP = s.log_prezzi("P")
    assert abs(lcR[i] - lcR[i - 1]) > 0.01                       # il salto di 25 punti resta nella serie R
    assert lcP[i] - lcP[i - 1] == pytest.approx(np.log(s.c[i] / s.o[i]), abs=1e-12)


def test_di_e_adx_limitati_anche_su_dati_estremi():
    m = griglia(G0, dt.date(2024, 11, 13))
    rng = np.random.default_rng(5)
    salti = {int(i): float(x) for i, x in zip(rng.integers(100, m.size, 40), rng.choice([-80.0, 80.0], 40))}
    b = barre(m, 6, salti=salti)
    s = Serie.da_tabella(minuto(b, d1=dt.date(2024, 11, 13)))
    out = fe.calcola(s, carica_json(CARTELLA_CONFIG / "comune.json")["input"]["fe"], np.zeros(s.n))
    for nome in ("plus_di", "minus_di", "adx"):
        x = out[nome][np.isfinite(out[nome])]
        assert x.min() >= 0 and x.max() <= 100 + 1e-9, nome


def test_rango_mobile_come_fepy():
    x = np.r_[np.nan, np.nan, np.arange(10.0), 3.0, np.nan, 7.0]
    atteso = pd.Series(x).rolling(6, min_periods=3).apply(
        lambda w: float(np.sum(w[:-1] <= w[-1])) / max(len(w) - 1, 1), raw=True).to_numpy()
    assert np.array_equal(np.isnan(atteso), np.isnan(fe.rango_mobile(x, 6, 3)))
    assert np.allclose(atteso[~np.isnan(atteso)], fe.rango_mobile(x, 6, 3)[~np.isnan(atteso)], rtol=0, atol=0)


# --------------------------------------------------------------------------------------------- incrociati, COT, eventi
def test_il_minuto_riempito_di_un_buco_ancora_aperto_non_si_usa(dati):
    a, x, m = dati
    s_a = Serie.da_tabella(minuto(a))
    s_x = Serie.da_tabella(minuto(x))
    tab = incrociati.tabella(s_x, carica_json(CARTELLA_CONFIG / "comune.json")["input"]["incrociati"])
    out, mis, ok, jj = incrociati.allinea(s_a.ts, s_x, tab, 60, "Y")
    # dentro il buco corto del mercato incrociato (minuti 5000-5018 assenti, riempiti dallo step 1)
    dentro = int(np.searchsorted(s_a.ts, m[5010]))
    assert s_x.ts[jj[dentro]] == m[4999]              # l'ultima barra vera, non il minuto riempito delle 5010
    assert not s_x.riempito[jj[dentro]]
    dopo = int(np.searchsorted(s_a.ts, m[5019]))
    assert s_x.ts[jj[dopo]] == m[5019]
    # buco lungo: NaN oltre i 60 minuti di tolleranza
    lungo = int(np.searchsorted(s_a.ts, m[8075]))
    assert not ok[lungo] and np.isnan(out["x_r1_Y"][lungo])
    assert mis["righe_su_minuto_riempito"] == 0


def test_cot_con_un_minuto_di_latenza():
    cot = cot_sintetico(["2024-11-08 20:31", "2024-11-15 20:31"])
    chiusure = np.array([pd.Timestamp(x, tz="UTC").value for x in ("2024-11-15 20:30", "2024-11-15 20:31")])
    netto, var = esterni.allinea_cot(cot, chiusure)
    assert netto[0] == cot.netto[0] and netto[1] == cot.netto[1]
    assert np.isnan(esterni.allinea_cot(cot, np.array([pd.Timestamp("2024-11-08 20:30", tz="UTC").value]))[0][0])


def test_eventi_programmati_noti_in_anticipo_gli_altri_solo_dopo():
    t, prog = eventi_sintetici()["macro"]
    chiusura = np.array([pd.Timestamp("2024-11-15 14:00", tz="UTC").value])
    prossimo, ultimo = esterni.distanze_eventi(chiusura, t, prog, 10080.0)
    assert prossimo[0] == (t[2] - chiusura[0]) / 60e9      # salta l'evento non programmato del 15/11
    dopo = np.array([pd.Timestamp("2024-11-15 15:10", tz="UTC").value])
    assert esterni.distanze_eventi(dopo, t, prog, 10080.0)[1][0] == 10.0


# --------------------------------------------------------------------------------------------- spostamento al bit
def _passo2(a: pa.Table, x: pa.Table, fino: int | None, extra: dict | None = None) -> pa.Table:
    cot = cot_sintetico(["2024-11-01 20:31", "2024-11-08 20:31", "2024-11-15 20:31"])
    ev = eventi_sintetici()
    if fino is not None:
        k = cot.disponibile <= fino
        cot = esterni.Cot(cot.disponibile[k], cot.netto[k], cot.variazione[k], cot.file)
        ev = {n: (t[p | (t <= fino)], p[p | (t <= fino)]) for n, (t, p) in ev.items()}
    return calcola2(config(["Y"], True), a, {"Y": x}, ev, cot, 2**62, extra).tabella


def _uguali(piena: pa.Table, parz: pa.Table) -> list[str]:
    n = parz.num_rows
    diverse = []
    for nome in parz.column_names:
        a = piena.column(nome).slice(0, n).combine_chunks()
        b = parz.column(nome).combine_chunks()
        if pa.types.is_floating(a.type):
            if not np.array_equal(a.to_numpy(zero_copy_only=False).view(np.int32), b.to_numpy(zero_copy_only=False).view(np.int32)):
                diverse.append(nome)
        elif not a.equals(b):
            diverse.append(nome)
    return diverse


@pytest.mark.parametrize("quale", ["prima del buco corto dell'asset", "dentro il buco corto dell'incrociato",
                                   "all'uscita del COT", "dopo l'evento non programmato", "fine settimana"])
def test_spostamento_al_bit_dai_grezzi(dati, quale):
    a, x, m = dati
    fino = {"prima del buco corto dell'asset": int(m[2999]) + NS_MIN,
            "dentro il buco corto dell'incrociato": int(m[5010]) + NS_MIN,
            "all'uscita del COT": pd.Timestamp("2024-11-15 20:31", tz="UTC").value,
            "dopo l'evento non programmato": pd.Timestamp("2024-11-15 15:01", tz="UTC").value,
            "fine settimana": utc_ns("2024-11-15 16:00")}[quale]
    piena = _passo2(minuto(a), minuto(x), None)
    parz = _passo2(minuto(a, fino), minuto(x, fino), fino)
    assert parz.num_rows > 1000
    assert _uguali(piena, parz) == []


def test_controllo_negativo_dello_spostamento(dati):
    a, x, m = dati
    fino = int(m[6000]) + NS_MIN
    extra = {"futuro": lambda s: np.r_[s.c[1:], np.nan]}
    piena = _passo2(minuto(a), minuto(x), None, extra)
    parz = _passo2(minuto(a, fino), minuto(x, fino), fino, extra)
    assert _uguali(piena, parz) == ["futuro"]


# --------------------------------------------------------------------------------------------- scansione del codice
VIETATI = ("bfill", "backfill")


def violazioni(sorgente: str) -> list[str]:
    """bfill/backfill, fillna(method=…), shift negativo, center=True, quantile/rank sull'intera serie."""
    out = []
    for n in ast.walk(ast.parse(sorgente)):
        if not isinstance(n, ast.Call):
            continue
        nome = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
        if nome in VIETATI:
            out.append(nome)
        for k in n.keywords:
            if k.arg == "center" and isinstance(k.value, ast.Constant) and k.value.value is True:
                out.append("center=True")
            if k.arg == "method" and nome == "fillna":
                out.append("fillna(method)")
        if nome == "shift":
            argomenti = list(n.args) + [k.value for k in n.keywords if k.arg == "periods"]
            for x in argomenti:
                if isinstance(x, ast.UnaryOp) and isinstance(x.op, ast.USub):
                    out.append("shift negativo")
                elif isinstance(x, ast.Constant) and isinstance(x.value, (int, float)) and x.value < 0:
                    out.append("shift negativo")
        if nome in ("quantile", "rank") and isinstance(n.func, ast.Attribute):
            catena = n.func.value
            if not (isinstance(catena, ast.Call) and isinstance(catena.func, ast.Attribute)
                    and catena.func.attr in ("rolling", "expanding")):
                out.append(f"{nome} sull'intera serie")
    return out


def test_scansione_del_codice_dello_step_2():
    radice = Path(__file__).resolve().parents[1]
    file = sorted((radice / "s02_ingressi" / "input").glob("*.py")) + [radice / "s02_ingressi" / "step2_input.py"]
    trovate = {p.name: violazioni(p.read_text(encoding="utf-8")) for p in file}
    assert not {k: v for k, v in trovate.items() if v}, trovate


def test_controllo_negativo_della_scansione():
    cattivo = ("x.bfill()\nx.fillna(method='bfill')\nx.shift(-1)\nx.shift(periods=-3)\nx.rolling(5, center=True)"
               ".mean()\nx.quantile(0.9)\nx.rank()\n")
    assert sorted(violazioni(cattivo)) == sorted(["bfill", "fillna(method)", "shift negativo", "shift negativo",
                                                  "center=True", "quantile sull'intera serie", "rank sull'intera serie"])
    assert violazioni("x.shift(1)\nx.rolling(5).quantile(0.9)\nx.expanding().rank()\n") == []


# --------------------------------------------------------------------------------------------- catalogo
def test_catalogo_completo_e_gruppi_di_def(dati):
    a, x, _m = dati
    ris = calcola2(config(["Y"], True), minuto(a), {"Y": minuto(x)}, eventi_sintetici(),
                   cot_sintetico(["2024-11-01 20:31", "2024-11-08 20:31"]), 2**62)
    cat = ris.catalogo
    campi = {"famiglia", "fonte", "frequenza", "disponibile", "formula", "finestra", "serie", "nan", "versione",
             "rispetto_a_DEF", "riferimento", "gruppi"}
    for c in cat["colonne"]:
        assert campi <= set(cat["voci"][c]), (c, campi - set(cat["voci"][c]))
        assert cat["voci"][c]["versione"] in (1, 2)
    g = cat["gruppi"]
    assert set(g["VOL"]) == {"atr_pct", "daily_range_pct", "atr_percentile_52w", "volatility", "volatility_shift",
                             "bb_width_pct", "v_rv30", "v_rv120", "v_rv1380", "v_rv6900", "v_range60", "v_range240",
                             "v_compr", "x_rv60_Y"}
    assert g["CLOCK"] == ["o_mod_et", "o_dow_et", "o_min_since_open", "o_to_next_macro", "o_since_last_macro"]
    assert g["BASE"] == ["atr_pct"] + g["CLOCK"]
    assert len(g["X"]) + len(g["VOL"]) + len(g["CLOCK"]) == len(cat["colonne"])
    assert ris.tabella.column_names[:2] == ["ts", "disponibile"]
    disp = ris.tabella.column("disponibile").cast(pa.int64()).to_numpy()
    ts = ris.tabella.column("ts").cast(pa.int64()).to_numpy()
    assert np.all(disp >= ts + NS_MIN)


# --------------------------------------------------------------------------------------------- decisioni del 12/10
def test_finestra_piatta_stocastico_50_williams_meno_50():
    m = griglia(G0, dt.date(2024, 11, 12))
    b = barre(m, 8)
    piatta = slice(1000, 1020)
    for x in (b.open, b.high, b.low, b.close):
        x[piatta] = 2000.0
    s = Serie.da_tabella(minuto(b, d1=dt.date(2024, 11, 12)))
    i = int(np.searchsorted(s.ts, m[1019]))
    out = fe.calcola(s, carica_json(CARTELLA_CONFIG / "comune.json")["input"]["fe"], np.zeros(s.n))
    assert out["stoch_k"][i] == 50.0 and out["williams_r"][i] == -50.0
    assert out["stoch_d"][i] == 50.0


# --------------------------------------------------------------------------------------------- blocchi e scrittura
def _config_blocchi(mesi: int, giorni: int) -> Config:
    c = config(["Y"], True)
    dati = json.loads(json.dumps(c.comune.dati))
    dati["input"]["blocchi"] = {"mesi": mesi, "riscaldamento_giorni": giorni, "nota": "test"}
    return dataclasses.replace(c, comune=Nodo(dati, "comune.json"))


@pytest.fixture(scope="module")
def tre_mesi():
    d0, d1 = dt.date(2024, 8, 1), dt.date(2024, 10, 31)
    m = CAL.griglia(d0, d1)[0]
    k = Continuo(simbolo="X.v.0", inizio=np.array([np.datetime64("2024-01-01", "D")]),
                 fine=np.array([np.datetime64("2025-01-01", "D")]), inst=np.array([7], np.int64), sha256_dbn=("0" * 64,))
    tab = {}
    for nome, seme, base in (("X", 11, 2000.0), ("Y", 12, 50.0)):
        tab[nome] = calcola1(barre(m, seme, base=base), None, CAL, d0, d1, k, None, {7: "XZ4"}, SPEC, None, ECC, PAR1,
                             None).minuto
    return d0, d1, tab


def _blocchi(cfg: Config, d0, d1, tab, percorso=None):
    from pipeline.s02_ingressi.step2_input import calcola_blocchi, fonte_da_tabelle, scrivi_a_flusso
    cot = cot_sintetico(["2024-08-02 20:31", "2024-08-09 20:31", "2024-09-06 20:31", "2024-10-04 20:31"])
    parti = calcola_blocchi(cfg, d0, d1, fonte_da_tabelle(tab), eventi_sintetici(), cot, 2**62)
    return scrivi_a_flusso(parti, percorso)


def test_blocchi_mensili_come_un_blocco_solo(tre_mesi, tmp_path):
    import pyarrow.parquet as pq
    d0, d1, tab = tre_mesi
    uno = _blocchi(_config_blocchi(12, 45), d0, d1, tab, tmp_path / "uno.parquet")
    mesi = _blocchi(_config_blocchi(1, 45), d0, d1, tab, tmp_path / "mesi.parquet")
    a, b = pq.read_table(tmp_path / "uno.parquet"), pq.read_table(tmp_path / "mesi.parquet")
    assert a.num_rows == b.num_rows and a.column_names == b.column_names
    assert [x["inizio"] for x in mesi.misure["blocchi"]] == ["2024-08-01", "2024-09-01", "2024-10-01"]
    assert [x["dati_da"] for x in mesi.misure["blocchi"]] == ["2024-08-01", "2024-08-01", "2024-08-17"]
    peggiori = {}
    for c in a.column_names[3:]:
        x, y = a.column(c).to_numpy().astype(np.float64), b.column(c).to_numpy().astype(np.float64)
        assert np.array_equal(np.isnan(x), np.isnan(y)), c
        ok = np.isfinite(x)
        rel = np.abs(x[ok] - y[ok]) / np.maximum(1.0, np.abs(x[ok]))
        peggiori[c] = float(rel.max()) if rel.size else 0.0
    assert max(peggiori.values()) <= 1e-5, sorted(peggiori.items(), key=lambda kv: -kv[1])[:5]
    assert pq.ParquetFile(tmp_path / "mesi.parquet").metadata.num_row_groups == 3


def test_scrittura_a_flusso_e_rilancio_senza_copia(tre_mesi, tmp_path):
    from pipeline.comune.config import sha256_file
    d0, d1, tab = tre_mesi
    w = _blocchi(_config_blocchi(1, 45), d0, d1, tab, tmp_path / "x.parquet")
    assert w.sha256 == sha256_file(tmp_path / "x.parquet")
    assert _blocchi(_config_blocchi(1, 45), d0, d1, tab, None).sha256 == w.sha256
    assert not (tmp_path / "x.parquet.tmp").exists()


def test_un_blocco_che_fallisce_non_lascia_file(tre_mesi, tmp_path):
    from pipeline.s02_ingressi.step2_input import calcola_blocchi, fonte_da_tabelle, scrivi_a_flusso
    d0, d1, tab = tre_mesi
    cfg = _config_blocchi(1, 45)
    cot = cot_sintetico(["2024-08-02 20:31"])

    def parti():
        for i, x in enumerate(calcola_blocchi(cfg, d0, d1, fonte_da_tabelle(tab), eventi_sintetici(), cot, 2**62)):
            if i == 1:
                raise RuntimeError("blocco fallito")
            yield x
    with pytest.raises(RuntimeError, match="blocco fallito"):
        scrivi_a_flusso(parti(), tmp_path / "y.parquet")
    assert not (tmp_path / "y.parquet").exists() and not (tmp_path / "y.parquet.tmp").exists()


def test_i_moduli_usano_solo_nomi_esistenti_degli_step():
    """Un nome tolto da uno step e ancora usato da un altro modulo (misura_volume usava leggi_step1 dopo la
    riscrittura a blocchi: ERRATA voce 7) deve far fallire i test, non la corsa."""
    import importlib
    radice = Path(__file__).resolve().parents[1]
    mancanti = []
    for p in radice.rglob("*.py"):
        if p.relative_to(radice).parts[0] in ("tests", "examples", "tools"):
            continue        # public release: tests, example and tools live under pipeline/ but are not stage code
        albero = ast.parse(p.read_text(encoding="utf-8"))
        alias = {}
        for n in ast.walk(albero):
            if isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] == "pipeline":
                for a in n.names:   # «from pipeline.s01_dati import s1_2_continui as S1»: il nome è un modulo
                    cand = radice.parent.joinpath(*f"{n.module}.{a.name}".split("."))
                    if cand.with_suffix(".py").is_file() or (cand / "__init__.py").is_file():
                        alias[a.asname or a.name] = f"{n.module}.{a.name}"
        for n in ast.walk(albero):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in alias:
                mod = importlib.import_module(alias[n.value.id])
                if not hasattr(mod, n.attr):
                    mancanti.append((p.name, n.value.id, n.attr))
    assert not mancanti, mancanti


def test_ogni_mercato_ha_la_finestra_del_suo_calendario():
    """Un mercato incrociato nato dopo l'asset (BTC il 18/12/2017) ha lo step 1 nella sua finestra (voce 16 di ERRATA)."""
    import datetime as dt

    from pipeline.s02_ingressi import step2_input as S2
    from pipeline.comune.config import ConfigError
    d0, d1 = dt.date(2017, 1, 1), dt.date(2025, 9, 26)
    assert S2.finestra_step1("BTC", d0, d1) == (dt.date(2017, 12, 18), d1)
    assert S2.finestra_step1("GC", d0, d1) == (d0, d1)
    assert S2.finestra_step1("BTC", dt.date(2024, 9, 16), dt.date(2024, 11, 29)) == (dt.date(2024, 9, 16),
                                                                                     dt.date(2024, 11, 29))
    with pytest.raises(ConfigError, match="dopo la fine della finestra"):
        S2.finestra_step1("BTC", d0, dt.date(2017, 6, 30))


# --------------------------------------------------------------------------------------------- oscuramento dei prezzi
# Nota di chiarimento del 18/10/2026 (B2-B3, NOTA2 D3 punto 2): le colonne si calcolano su tutte le righe, ma da
# ``conferma.oscura_prezzi_dal`` manifesto e messaggi non stampano prezzi né rendimenti. Nello step 2 l'unico numero che li
# riassume è il massimo degli indicatori DI e ADX nel dettaglio dei loro controlli.
CONTROLLI_DI = ("plus_di fra 0 e 100", "minus_di fra 0 e 100", "adx fra 0 e 100")
VALORE_PIANTATO = 1234.5678          # fuori da 0-100: fa fallire il controllo; non compare mai in un dato vero


def _cot_dati() -> esterni.Cot:
    return cot_sintetico(["2024-11-01 20:31", "2024-11-08 20:31", "2024-11-15 20:31"])


def _corsa(dati, oscura: int | None, extra: dict | None = None):
    """``calcola`` dello step 2 sui dati sintetici, con l'istante di oscuramento."""
    a, x, _m = dati
    return calcola2(config(["Y"], True), minuto(a), {"Y": minuto(x)}, eventi_sintetici(), _cot_dati(), 2**62, extra,
                    oscura)


def _pianta_indicatori(monkeypatch, oscura: int) -> list[int]:
    """Dopo ``oscura``, nella prima riga di ogni tratto calcolato che ne ha, i tre indicatori valgono VALORE_PIANTATO (le
    righe prima dell'istante non cambiano). Restituisce la lista degli istanti piantati."""
    originale, piantati = fe.calcola, []

    def piantato(s, par, chiave):
        out = originale(s, par, chiave)
        dopo = np.flatnonzero((s.ts >= oscura) & np.isfinite(out["adx"]) & np.isfinite(out["plus_di"])
                              & np.isfinite(out["minus_di"]))
        if dopo.size:
            out = dict(out)
            for nome in ("plus_di", "minus_di", "adx"):
                out[nome] = out[nome].copy()
                out[nome][dopo[0]] = VALORE_PIANTATO
            piantati.append(int(s.ts[dopo[0]]))
        return out
    monkeypatch.setattr(fe, "calcola", piantato)
    return piantati


def test_il_dettaglio_del_massimo_senza_righe_da_oscurare_e_quello_di_sempre():
    from pipeline.s02_ingressi.step2_input import _dettaglio_massimo
    x, ts = np.array([np.nan, 10.0, 99.5, 50.0]), np.arange(4, dtype=np.int64) * NS_MIN
    sempre = f"max {np.nanmax(x):.6g}"
    assert sempre == "max 99.5"
    assert _dettaglio_massimo(x, ts, None) == sempre
    assert _dettaglio_massimo(x, ts, int(ts[-1]) + 1) == sempre            # l'istante sta dopo l'ultima riga
    assert _dettaglio_massimo(x, ts, 2**62) == sempre


def test_il_dettaglio_del_massimo_dall_istante_dice_solo_quante_righe_e_quante_fuori_intervallo():
    from pipeline.s02_ingressi.step2_input import _dettaglio_massimo
    x, ts = np.array([np.nan, 10.0, 99.5, 777.25, 50.0, -3.5]), np.arange(6, dtype=np.int64) * NS_MIN
    t = _dettaglio_massimo(x, ts, int(ts[3]))                              # righe 3, 4 e 5 oscurate
    assert t.startswith("max 99.5 sulle righe prima di 1970-01-01 00:03:00+00:00;")
    assert "dal 1970-01-01 00:03:00+00:00: 3 righe, 2 fuori intervallo (massimo non stampato)" in t
    assert "777" not in t and "3.5" not in t and "50" not in t.replace("1970-01-01 00:03:00+00:00", "")
    # la riga sull'istante è oscurata, quella un ns prima no
    assert "99.5" in _dettaglio_massimo(x, ts, int(ts[3]))
    assert "777.25" in _dettaglio_massimo(x, ts, int(ts[3]) + 1)
    assert "dal 1970-01-01 00:03:00.000000001+00:00: 2 righe, 1 fuori" in _dettaglio_massimo(x, ts, int(ts[3]) + 1)
    # nessuna riga prima: niente massimo, e nessuna eccezione sull'insieme vuoto
    assert _dettaglio_massimo(x, ts, int(ts[0])).startswith("nessuna riga prima di 1970-01-01 00:00:00+00:00; dal ")


def test_le_colonne_non_cambiano_e_dei_controlli_cambiano_solo_i_tre_dettagli_dei_massimi(dati):
    a, _x, m = dati
    piena = _corsa(dati, None)
    nel_mezzo = int(m[6000])
    fuori = _corsa(dati, 2**62)
    mezzo = _corsa(dati, nel_mezzo)
    assert _uguali(piena.tabella, mezzo.tabella) == [] and _uguali(piena.tabella, fuori.tabella) == []   # le colonne
    assert piena.tabella.num_rows == mezzo.tabella.num_rows                                              # si calcolano comunque
    assert piena.catalogo == mezzo.catalogo
    assert fuori.controlli == piena.controlli and fuori.misure == piena.misure | {"secondi": fuori.misure["secondi"]}
    assert len(mezzo.controlli) == len(piena.controlli)
    diversi = [c["controllo"] for c, p in zip(mezzo.controlli, piena.controlli) if c != p]
    assert diversi == list(CONTROLLI_DI)
    ts = piena.tabella.column("ts").cast(pa.int64()).to_numpy()
    dopo = int(np.count_nonzero(ts >= nel_mezzo))
    for c in mezzo.controlli:
        if c["controllo"] in CONTROLLI_DI:
            assert c["esito"] == "passa" and "sulle righe prima di" in c["dettaglio"]
            assert f"{dopo} righe, 0 fuori intervallo (massimo non stampato)" in c["dettaglio"]
    # i valori prima dell'istante sono quelli veri: il massimo stampato è quello delle righe prima
    adx = piena.tabella.column("adx").to_numpy()
    stampato = float(next(c["dettaglio"] for c in mezzo.controlli if c["controllo"] == "adx fra 0 e 100").split()[1])
    assert abs(stampato - float(np.nanmax(adx[ts < nel_mezzo]))) <= 1e-4
    assert 0 < dopo < ts.size


def test_un_indicatore_fuori_intervallo_dopo_l_istante_ferma_lo_step_ma_il_messaggio_non_ha_il_valore(dati, monkeypatch):
    from pipeline.s02_ingressi.step2_input import ControlloFallito2
    a, _x, m = dati
    oscura = int(m[6000])
    piantati = _pianta_indicatori(monkeypatch, oscura)
    # come oggi (nessun oscuramento): il massimo si stampa, e il controllo ferma lo step
    with pytest.raises(ControlloFallito2, match="plus_di fra 0 e 100") as vecchio:
        _corsa(dati, None)
    assert "max 1234.57" in str(vecchio.value) and piantati
    # l'istante sta dopo la riga piantata: la riga è visibile come prima
    with pytest.raises(ControlloFallito2) as dopo:
        _corsa(dati, 2**62)
    assert str(dopo.value) == str(vecchio.value)
    # l'istante sta sulla riga piantata, o prima: il controllo ferma lo step lo stesso, ma il valore non si stampa
    for quando in (oscura, piantati[0], piantati[0] - NS_MIN):
        with pytest.raises(ControlloFallito2, match="plus_di fra 0 e 100") as nuovo:
            _corsa(dati, quando)
        messaggio = str(nuovo.value)
        assert "1234" not in messaggio and "(massimo non stampato)" in messaggio and "1 fuori intervallo" in messaggio, messaggio
    # un ns dopo la riga piantata la riga è prima dell'istante: visibile
    with pytest.raises(ControlloFallito2) as visibile:
        _corsa(dati, piantati[0] + 1)
    assert "max 1234.57 sulle righe prima di" in str(visibile.value)


def test_il_controllo_negativo_dell_oscuramento_un_massimo_sempre_stampato_si_vede(dati, monkeypatch):
    """Il controllo del controllo: se ``_dettaglio_massimo`` stampasse sempre il massimo, il messaggio tradirebbe il valore."""
    import pipeline.s02_ingressi.step2_input as S2
    a, _x, m = dati
    _pianta_indicatori(monkeypatch, int(m[6000]))
    monkeypatch.setattr(S2, "_dettaglio_massimo", lambda x, ts, oscura: f"max {np.nanmax(x):.6g}")
    with pytest.raises(S2.ControlloFallito2) as e:
        _corsa(dati, int(m[6000]))
    assert "1234.57" in str(e.value)


def _senza_tempi(misure: dict) -> dict:
    """Le misure senza la voce ``oscuramento`` e senza i secondi di calcolo dei blocchi (cambiano a ogni corsa)."""
    return {k: ([{h: w for h, w in b.items() if h != "secondi"} for b in v] if k == "blocchi" else v)
            for k, v in misure.items() if k != "oscuramento"}


def _blocchi_oscurati(cfg: Config, d0, d1, tab, percorso, oscura):
    from pipeline.s02_ingressi.step2_input import calcola_blocchi, fonte_da_tabelle, scrivi_a_flusso
    cot = cot_sintetico(["2024-08-02 20:31", "2024-08-09 20:31", "2024-09-06 20:31", "2024-10-04 20:31"])
    parti = calcola_blocchi(cfg, d0, d1, fonte_da_tabelle(tab), eventi_sintetici(), cot, 2**62, None, oscura)
    return scrivi_a_flusso(parti, percorso, oscura)


def test_scrittura_a_flusso_con_l_istante_stessa_uscita_e_una_voce_di_misure_con_soli_tempi_e_conteggi(tre_mesi, tmp_path):
    import pyarrow.parquet as pq
    d0, d1, tab = tre_mesi
    cfg = _config_blocchi(1, 45)
    oscura = utc_ns_utc("2024-10-15T00:00:00+00:00")
    senza = _blocchi_oscurati(cfg, d0, d1, tab, tmp_path / "senza.parquet", None)
    con = _blocchi_oscurati(cfg, d0, d1, tab, tmp_path / "con.parquet", oscura)
    assert con.sha256 == senza.sha256 and con.byte == senza.byte and con.catalogo == senza.catalogo   # l'uscita non cambia
    assert "oscuramento" not in senza.misure
    ts = pq.read_table(tmp_path / "con.parquet", columns=["ts"]).column("ts").cast(pa.int64()).to_numpy()
    assert con.misure["oscuramento"] == {"dal_utc": "2024-10-15 00:00:00+00:00", "dal_ns": oscura,
                                         "righe_dal_istante": int(np.count_nonzero(ts >= oscura))}
    assert 0 < con.misure["oscuramento"]["righe_dal_istante"] < ts.size
    assert _senza_tempi(con.misure) == _senza_tempi(senza.misure)         # a parte la voce nuova e i secondi di calcolo
    assert [c for c in con.controlli if c["controllo"] not in CONTROLLI_DI] == \
           [c for c in senza.controlli if c["controllo"] not in CONTROLLI_DI]


def test_i_blocchi_passano_l_istante_a_ogni_calcolo(tre_mesi, monkeypatch):
    import pipeline.s02_ingressi.step2_input as S2
    d0, d1, tab = tre_mesi
    visti, originale = [], S2.calcola

    def spia(*a, **k):
        visti.append(a[7] if len(a) > 7 else k.get("oscura_dal_ns", "mancante"))
        return originale(*a, **k)
    monkeypatch.setattr(S2, "calcola", spia)
    oscura = utc_ns_utc("2024-10-15T00:00:00+00:00")
    list(S2.calcola_blocchi(_config_blocchi(1, 45), d0, d1, S2.fonte_da_tabelle(tab), eventi_sintetici(),
                            cot_sintetico(["2024-08-02 20:31"]), 2**62, None, oscura))
    assert visti == [oscura, oscura, oscura]


def _ingressi(tmp_path: Path, tre_mesi, oscura: int | None):
    import pyarrow.parquet as pq

    from pipeline.s02_ingressi.step2_input import Ingressi2
    d0, d1, tab = tre_mesi
    percorsi = {}
    tmp_path.mkdir(parents=True, exist_ok=True)
    for nome, t in tab.items():
        percorsi[nome] = tmp_path / f"{nome}.parquet"
        pq.write_table(t, percorsi[nome])
    cot = cot_sintetico(["2024-08-02 20:31", "2024-08-09 20:31", "2024-09-06 20:31", "2024-10-04 20:31"])
    return Ingressi2(cfg=_config_blocchi(1, 45), d0=d0, d1=d1, taglio=2**62, percorsi=percorsi,
                     eventi=eventi_sintetici(), cot=cot, fonti=[], oscura_dal_ns=oscura)


def test_esegui_scrive_il_manifest_con_l_istante_e_senza_il_valore_dei_controlli_oscurati(tre_mesi, tmp_path, monkeypatch, commit_git):
    """La corsa intera (prova): ``prepara`` e la cartella delle uscite sono sostituite, il resto è vero."""
    import pipeline.s02_ingressi.step2_input as S2
    d0, d1, _tab = tre_mesi
    oscura = utc_ns_utc("2024-10-15T00:00:00+00:00")
    uscite = {}
    for nome, quando in (("senza", None), ("con", oscura)):
        ing = _ingressi(tmp_path / nome, tre_mesi, quando)
        monkeypatch.setattr(S2, "prepara", lambda *a, _i=ing, **k: _i)
        monkeypatch.setattr(S2, "cartella_uscite", lambda *a, _n=nome, **k: tmp_path / "uscite" / _n)
        uscite[nome] = S2.esegui("X", d0, d1, "dati", True)
    man = {n: json.loads((c / "manifest.json").read_text(encoding="utf-8")) for n, c in uscite.items()}
    assert man["con"]["uscite"]["input.parquet"]["sha256"] == man["senza"]["uscite"]["input.parquet"]["sha256"]
    assert (uscite["con"] / "catalogo.json").read_bytes() == (uscite["senza"] / "catalogo.json").read_bytes()
    assert "oscuramento" not in man["senza"]["misure"]
    assert man["con"]["misure"]["oscuramento"]["dal_ns"] == oscura
    dettagli = {c["dettaglio"] for c in man["con"]["controlli"] if c["controllo"] in CONTROLLI_DI}
    assert dettagli and all("(massimo non stampato)" in d for d in dettagli if "2024-10-15" in d)
    # i blocchi di agosto e settembre stanno prima dell'istante: il loro massimo si stampa come sempre
    prima = [c for c in man["con"]["controlli"] if c["controllo"] == "adx fra 0 e 100" and c["blocco"] < "2024-10-01"]
    assert len(prima) == 2 and all(c["dettaglio"].startswith("max ") and "sulle righe" not in c["dettaglio"] for c in prima)
    assert [c for c in man["con"]["controlli"] if c["controllo"] not in CONTROLLI_DI] == \
           [c for c in man["senza"]["controlli"] if c["controllo"] not in CONTROLLI_DI]


def test_esegui_con_un_indicatore_fuori_intervallo_scrive_un_fallito_senza_il_valore(tre_mesi, tmp_path, monkeypatch, commit_git):
    import pipeline.s02_ingressi.step2_input as S2
    d0, d1, _tab = tre_mesi
    oscura = utc_ns_utc("2024-10-15T00:00:00+00:00")
    piantati = _pianta_indicatori(monkeypatch, oscura)
    monkeypatch.setattr(S2, "prepara", lambda *a, **k: _ingressi(tmp_path / "in", tre_mesi, oscura))
    monkeypatch.setattr(S2, "cartella_uscite", lambda *a, **k: tmp_path / "uscite")
    with pytest.raises(S2.ControlloFallito2):
        S2.esegui("X", d0, d1, "dati", True)
    assert piantati
    testo = (tmp_path / "uscite" / "FALLITO.json").read_text(encoding="utf-8")
    assert "1234" not in testo and "(massimo non stampato)" in testo and "1 fuori intervallo" in testo
    assert not (tmp_path / "uscite" / "input.parquet").exists()


def test_prepara_pretende_la_chiave_prima_di_leggere_un_dato_e_porta_l_istante_negli_ingressi(tmp_path, monkeypatch):
    import pipeline.s02_ingressi.step2_input as S2
    from pipeline.comune.config import ConfigError
    comune = json.loads(json.dumps(carica_json(CARTELLA_CONFIG / "comune.json").dati))
    comune.pop("conferma", None)
    attivo = Nodo({"asset": "X", "input": {"incrociati": [], "eventi": [], "cot": None}}, "X.json")

    def cfg(conferma) -> Config:
        c = dict(comune)
        if conferma is not None:
            c["conferma"] = conferma
        return Config(asset="X", comune=Nodo(c, "comune.json"), attivo=attivo, calendario=Nodo({}, "cal"),
                      eccezioni=Nodo({}, "ecc"), file_letti={})
    letti = []
    monkeypatch.setattr(S2, "cartella_step1", lambda *a: tmp_path)
    monkeypatch.setattr(S2, "controlla_step1", lambda c, u: letti.append("step 1") or
                        {"percorso": str(tmp_path / "x.parquet"), "sha256": "-", "righe": 0, "commit_step_1": "-",
                         "verifica_step_1_passata": None})
    monkeypatch.setattr(S2, "carica", lambda asset: cfg(None))
    with pytest.raises(ConfigError, match="conferma"):
        S2.prepara("X", G0, G1, "dati", False)
    assert letti == []                                           # nessun dato letto, nessun default
    monkeypatch.setattr(S2, "carica", lambda asset: cfg({"oscura_prezzi_dal": "2024-11-20T00:00:00+00:00"}))
    ing = S2.prepara("X", G0, G1, "dati", False)
    assert letti == ["step 1"] and ing.oscura_dal_ns == utc_ns_utc("2024-11-20T00:00:00+00:00")
    monkeypatch.setattr(S2, "carica", lambda asset: cfg({"oscura_prezzi_dal": "2024-11-20"}))        # senza fuso
    with pytest.raises(ConfigError, match="oscura_prezzi_dal"):
        S2.prepara("X", G0, G1, "dati", False)


def utc_ns_utc(testo: str) -> int:
    return int(pd.Timestamp(testo).value)


def test_gli_ingressi_a_mano_non_oscurano():
    from pipeline.s02_ingressi.step2_input import Ingressi2
    ing = Ingressi2(cfg=None, d0=G0, d1=G1, taglio=1, percorsi={}, eventi={}, cot=None, fonti=[])
    assert ing.oscura_dal_ns is None
