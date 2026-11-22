"""Test dello step 3 della pipeline pulita: contratto negoziato, quote, costi, colonne e i sette controlli (sintetici)."""
from __future__ import annotations

import ast
import builtins
import datetime as dt
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.comune import costi as K
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import CARTELLA_CONFIG, ConfigError, carica, carica_json
from pipeline.s01_dati.prep import colonne as C
from pipeline.s01_dati.prep import controlli as Q
from pipeline.s01_dati.prep import negoziato as N
from pipeline.s01_dati.prep.piantato import Prezzi, RendimentoH

RADICE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def metalli() -> Calendario:
    return Calendario.da_config(carica_json(CARTELLA_CONFIG / "calendario" / "cme.json"), "metalli")


@pytest.fixture(scope="module")
def cfg():
    return carica("GC")


# --------------------------------------------------------------------------------------------- contratto negoziato
def test_calendario_del_contratto_negoziato_novembre_2024(metalli, cfg):
    contr = N.calendario_negoziato(cfg.attivo["negoziato"]["contratto_negoziato"], "MGC", metalli,
                                   dt.date(2024, 9, 16), dt.date(2024, 11, 29))
    assert [c["contratto"] for c in contr] == ["MGCZ4", "MGCG5"]
    assert contr[0]["data_roll"] == "2024-11-26" and contr[0]["first_notice_day"] == "2024-11-29"
    # il mese del first notice day di MGCG5 (gennaio 2025) comincia dopo la finestra: uscita non calcolata
    assert contr[1]["data_roll"] is None and contr[1]["uscita_ns"] is None and "non calcolata" in contr[1]["nota"]
    ts = np.array([pd.Timestamp(x, tz="UTC").value for x in ("2024-11-25 23:59", "2024-11-26 00:00", "2024-11-28 12:00")])
    assert list(N.contratto_negoziato(ts, contr)) == ["MGCZ4", "MGCG5", "MGCG5"]


def test_l_ultimo_roll_dopo_il_taglio_non_chiede_il_calendario_oltre(metalli, cfg):
    """Fine della storia: il calendario finisce il 26/09/2025; MGCZ5 copre le ultime righe e il suo roll (fine
    novembre 2025) non si calcola: nessun giorno dopo il taglio entra nel calcolo (decisione di Dennis del 12/10)."""
    regola = cfg.attivo["negoziato"]["contratto_negoziato"]
    contr = N.calendario_negoziato(regola, "MGC", metalli, dt.date(2025, 8, 1), dt.date(2025, 9, 26))
    assert [c["contratto"] for c in contr] == ["MGCZ5"] and contr[0]["data_roll"] is None
    ts = np.array([pd.Timestamp(x, tz="UTC").value for x in ("2025-08-01 00:00", "2025-09-26 20:59")])
    assert list(N.contratto_negoziato(ts, contr)) == ["MGCZ5", "MGCZ5"]
    with pytest.raises(ConfigError):
        metalli.verifica_copertura(dt.date(2026, 11, 1), dt.date(2026, 11, 30))   # oltre il calendario esteso (EC)
    contr = N.calendario_negoziato(regola, "MGC", metalli, dt.date(2025, 6, 2), dt.date(2025, 9, 26))
    assert [c["contratto"] for c in contr] == ["MGCQ5", "MGCZ5"] and contr[0]["data_roll"] == "2025-07-29"
    with pytest.raises(ConfigError, match="solo l'ultimo"):
        N.contratto_negoziato(ts, [dict(contr[0], uscita_ns=None), contr[1]])


def _quote_sintetiche():
    n = 400
    close = 2700.0 + np.cumsum(np.tile([0.1, -0.1, 0.2, -0.2], n // 4))
    ricerca = np.array(["GCZ4"] * 250 + ["GCG5"] * 150, dtype=object)
    inst = np.array([7] * 200 + [9] * 200)                # le quote cambiano prima della ricerca
    mid = close.copy()
    mid[200:250] += 25.0                                   # 9 è il contratto di febbraio, la ricerca è ancora su dicembre
    valida = np.ones(n, bool)
    return inst, valida, mid, close, ricerca


def test_riconoscimento_delle_quote_causale():
    inst, valida, mid, close, ricerca = _quote_sintetiche()
    par = {"tolleranza_tick": 3, "righe_finestra": 30, "righe_minime": 10}
    cod = N.riconosci_quote(inst, valida, mid, close, ricerca, "GC", "MGC", 0.1, par)
    assert set(cod[:9]) == {""} and set(cod[9:200]) == {"MGCZ4"}
    assert set(cod[200:259]) == {""}                       # 250 tick di distanza: non si riconosce sulla ricerca di dicembre
    assert set(cod[259:]) == {"MGCG5"}                     # riconosciuto dopo 10 righe con la ricerca di febbraio
    # causalità: troncare non cambia le righe prima del taglio
    for t in (5, 150, 230, 300):
        assert list(N.riconosci_quote(inst[:t], valida[:t], mid[:t], close[:t], ricerca[:t], "GC", "MGC", 0.1, par)) == \
            list(cod[:t])


def test_costi_per_riga_motivi_e_pavimento_di_un_tick():
    contratto = np.array(["MGCZ4"] * 4 + ["MGCG5"] * 2, dtype=object)
    quote = np.array(["MGCZ4", "MGCZ4", "", "MGCZ4", "MGCZ4", "MGCG5"], dtype=object)
    ha = np.array([True, False, True, True, True, True])
    ok = np.array([True, False, True, False, True, True])
    bid = np.array([2700.0, np.nan, 2700.0, 2700.0, 2700.0, 2700.0])
    ask = np.array([2700.0, np.nan, 2700.2, 2700.2, 2700.2, 2700.2])   # la prima riga ha spread zero: pavimento 1 tick
    cc = N.costi_per_riga(contratto, quote, ha, ok, bid, ask, 0.1)
    assert list(cc["motivo_senza_costo"]) == ["", "quota_assente", "codice_quota_non_ancora_riconosciuto",
                                              "quota_non_valida", "quota_su_un_altro_contratto", ""]
    assert cc["mezzo_spread"][0] == pytest.approx(0.1 / 2 / 2700.0, rel=0, abs=1e-18)
    assert cc["mezzo_spread"][5] == pytest.approx(0.2 / 2 / 2700.1, rel=1e-12)
    assert np.isnan(cc["mid"][4]) and cc["quota_usabile"].tolist() == [True, False, False, False, False, True]


def test_codice_noto_dal_simbolo_e_coerenza_col_riconoscimento():
    """Seconda fonte ai roll: il codice noto dal simbolo vale nelle sue righe (anche senza quota), il riconoscimento
    per prezzo nelle altre; un riconoscimento che contraddice un simbolo ferma lo step."""
    noto = np.array(["", "", "", "MGCG5", "MGCG5", ""], dtype=object)
    inst = np.array([7, 7, 7, 9, -1, 9])
    ric = np.array(["", "MGCZ4", "MGCZ4", "", "", "MGCG5"], dtype=object)
    assert list(N.con_codici_noti(ric, noto, inst)) == ["", "MGCZ4", "MGCZ4", "MGCG5", "MGCG5", "MGCG5"]
    with pytest.raises(ConfigError, match="riconosciuto dal prezzo come MGCJ5"):
        N.con_codici_noti(np.array(["", "", "", "", "", "MGCJ5"], dtype=object), noto, inst)
    with pytest.raises(ConfigError, match="sull'instrument 7"):
        N.con_codici_noti(np.array(["", "MGCG5", "", "", "", ""], dtype=object), noto, inst)
    with pytest.raises(ConfigError, match="due simboli"):
        N.con_codici_noti(np.full(3, "", dtype=object), np.array(["MGCG5", "MGCJ5", ""], dtype=object),
                          np.array([9, 9, 7]))


# --------------------------------------------------------------------------------------------- costi: punti ciechi
def test_tariffa_e_costo_dal_lettore_ufficiale(cfg):
    t = K.tariffa(cfg, "MGC")
    assert t.tick == 0.1 and t.moltiplicatore == 10.0 and t.tariffa_lato_usd > 0
    c = K.costo_lato(cfg, "MGC", np.array([2700.0, np.nan, 2700.0, 2650.5]))
    assert np.isnan(c[1]) and c[0] == c[2] == pytest.approx(t.tariffa_lato_usd / (2700.0 * 10.0), rel=1e-15)
    with pytest.raises(ConfigError, match="fuori"):
        K.costo_lato(cfg, "MGC", np.array([346.75]))       # un prezzo di ETF cade fuori dalla banda del future


def test_tariffa_assente_e_errore(cfg, monkeypatch):
    vero = K._lettore(str(Path(cfg.comune["fonti"]["costi"]["lettore"])))
    finto = types.SimpleNamespace(FILE=vero.FILE, sha256=vero.sha256, voce=vero.voce, costo_lato=vero.costo_lato,
                                  giro_bps=vero.giro_bps,
                                  tariffa_lato_usd=lambda v: (_ for _ in ()).throw(RuntimeError("tariffa assente")))
    monkeypatch.setattr(K, "_lettore", lambda percorso: finto)
    with pytest.raises(ConfigError, match="tariffa assente"):
        K.tariffa(cfg, "MGC")


def test_i_costi_si_leggono_solo_da_costi_ibkr(cfg, monkeypatch):
    aperti = []
    originale = builtins.open

    def spia(f, *a, **k):
        aperti.append(str(f))
        return originale(f, *a, **k)
    monkeypatch.setattr(builtins, "open", spia)
    K.tariffa(cfg, "MGC")
    K.costo_lato(cfg, "MGC", np.array([2700.0]))
    ammessi = {str(Path(cfg.comune["fonti"]["costi"]["file"])), str(Path(cfg.comune["fonti"]["costi"]["lettore"]))}
    assert aperti and set(aperti) <= ammessi, set(aperti) - ammessi


PAROLE_DI_COSTO = ("tariffa", "commission", "fee", "costo", "spread", "giro")


def costi_scritti_a_mano(sorgente: str) -> list[str]:
    """Assegnazioni o voci di dizionario con un nome di costo e un numero letterale (punto cieco di controllo_costi:
    trova solo «nome_costo = numero» nei file di prod)."""
    out = []
    for n in ast.walk(ast.parse(sorgente)):
        coppie = []
        if isinstance(n, ast.Assign):
            coppie = [(t.id, n.value) for t in n.targets if isinstance(t, ast.Name)]
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.value is not None:
            coppie = [(n.target.id, n.value)]
        elif isinstance(n, ast.Dict):
            coppie = [(k.value, v) for k, v in zip(n.keys, n.values) if isinstance(k, ast.Constant) and isinstance(k.value, str)]
        elif isinstance(n, ast.keyword) and n.arg:
            coppie = [(n.arg, n.value)]
        for nome, val in coppie:
            if any(p in nome.lower() for p in PAROLE_DI_COSTO) and isinstance(val, ast.Constant) \
                    and isinstance(val.value, (int, float)) and not isinstance(val.value, bool) and val.value not in (0, 1):
                out.append(f"{nome} = {val.value}")
    return out


def get_con_default(sorgente: str) -> list[str]:
    """``.get(chiave, valore)`` nelle funzioni dei costi: un ripiego silenzioso (punto cieco di controllo_costi)."""
    return [ast.unparse(n) for n in ast.walk(ast.parse(sorgente))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get"
            and len(n.args) + len(n.keywords) >= 2]


def test_nessun_costo_scritto_a_mano_e_nessun_ripiego():
    trovati = {}
    for p in RADICE.rglob("*.py"):
        if p.relative_to(RADICE).parts[0] in ("tests", "examples", "tools"):
            continue        # public release: tests, example and tools live under pipeline/ but are not stage code
        t = p.read_text(encoding="utf-8")
        if costi_scritti_a_mano(t):
            trovati[p.name] = costi_scritti_a_mano(t)
    assert not trovati, trovati
    for nome in ("comune/costi.py", "s01_dati/prep/negoziato.py", "s01_dati/s1_4_prezzi_costi.py"):
        assert not get_con_default((RADICE / nome).read_text(encoding="utf-8")), nome
    # controllo negativo: lo scanner vede ciò che deve vedere. L'esempio si compone a pezzi perché il controllo
    # ufficiale (controllo_costi.py) legge il testo dei sorgenti e prenderebbe un esempio scritto per un costo vero
    t_, f_, c_ = "tar" + "iffa", "fe" + "e_borsa", "cos" + "to_lato"
    esempio = f"{t_} = 0.96\nx = {{'{f_}': 0.7}}\nf({c_}=2.5)\n"
    assert costi_scritti_a_mano(esempio) == [f"{t_} = 0.96", f"{f_} = 0.7", f"{c_} = 2.5"]
    assert get_con_default("v.get('commissione', 0.47)\nv.get('tick')\n") == ["v.get('commissione', 0.47)"]


# --------------------------------------------------------------------------------------------- colonne e controlli
def _prezzi(n: int = 3000, seme: int = 3) -> Prezzi:
    rng = np.random.default_rng(seme)
    lc = np.cumsum(rng.normal(0, 2e-4, n))
    lo = np.r_[0.0, lc[:-1]] + rng.normal(0, 5e-5, n)
    ts = np.arange(n, dtype=np.int64) * NS_MIN
    ts[1500:] += 120 * NS_MIN                              # una pausa di due ore
    roll = np.zeros(n, bool)
    roll[2200] = True
    contr = np.where(np.arange(n) >= 2200, 2, 1)
    return Prezzi(ts=ts, contratto=contr.astype(np.int64), roll=roll, lo=lo, lh=np.maximum(lo, lc) + 1e-4,
                  ll=np.minimum(lo, lc) - 1e-4, lc=lc)


def test_finestra_valida_buchi_roll_e_fine_dati():
    M = _prezzi()
    h = 15
    ok = C.finestra_valida(M.ts, M.contratto, M.roll, np.arange(M.ts.size), h)
    assert not ok[1490] and ok[1500] and not ok[2190] and ok[2200] and not ok[-h]
    assert ok[1484] and not ok[1485]                       # 1485 + 15 = 1500 attraversa la pausa


def test_i_controlli_vedono_cio_che_devono_vedere():
    M = _prezzi()
    fam = RendimentoH(h=15)
    y = fam.calcola(M)
    assert Q.c1(fam, M, {"famiglia": "rendimento_h", "h_minuti": 15}, 1500, 1)["passa"]
    assert not Q.c1(fam, M, {"famiglia": "rendimento_h", "h_minuti": 16}, 1500, 1)["passa"]   # parametri diversi
    r2 = Q.c2(fam, M, y, 10, 5, 0.05, 1440.0, 2)
    assert r2["passa"] and r2["anticipo_misurato_righe"] == 15

    class GuardaUnaRigaInPiu(RendimentoH):
        def calcola(self, M, righe=None):           # usa il close di t + h + 1: anticipo vero h + 1
            righe = np.arange(M.ts.size) if righe is None else np.asarray(righe)
            y = super().calcola(M, righe)
            ok = np.isfinite(y) & (righe + self.h + 1 < M.ts.size)
            y[ok] = (M.lc[righe[ok] + self.h + 1] > M.lo[righe[ok] + 1]).astype(float)
            return y
    furba = GuardaUnaRigaInPiu(h=15)
    r2b = Q.c2(furba, M, furba.calcola(M), 10, 5, 0.05, 1440.0, 2)
    assert not r2b["passa"] and r2b["anticipo_misurato_righe"] == 16
    assert not Q.c1(furba, M, {"famiglia": "rendimento_h", "h_minuti": 15}, 1500, 1)["passa"]   # vettoriale ≠ ingenua
    assert Q.c6(fam, M, y, np.zeros(M.ts.size, bool), {"tutto": np.arange(M.ts.size)})["passa"]
    r7 = Q.c7(fam, M, y, np.full(M.ts.size, 1e-5))
    assert r7["passa"], r7


def test_atr60_come_definizione():
    from pipeline.s02_ingressi.input.serie import Serie
    import pyarrow as pa
    n = 2000
    rng = np.random.default_rng(4)
    c = 2000 + np.cumsum(rng.normal(0, 0.2, n))
    tab = pa.table({"ts": pa.array(np.arange(n, dtype=np.int64) * NS_MIN).cast(pa.timestamp("ns", tz="UTC")),
                    "open": c, "high": c + 0.3, "low": c - 0.3, "close": c, "volume": np.ones(n),
                    "riempito": np.zeros(n, bool), "roll": np.zeros(n, bool), "dopo_pausa": np.r_[True, np.zeros(n - 1, bool)],
                    "agg_roll": np.zeros(n), "agg_pausa": np.zeros(n),
                    "sessione": pa.array(np.full(n, np.datetime64("2024-11-12", "D")), pa.date32()),
                    "contratto": pa.array(["XZ4"] * n).dictionary_encode()})
    s = Serie.da_tabella(tab)
    a = C.atr60_pct(s, 60, 14)
    assert np.isnan(a[838]) and np.isfinite(a[839])
    lh, ll = np.log(c + 0.3), np.log(c - 0.3)
    t = 1500
    atteso = 100 * np.mean([lh[t - 60 * k - 59:t - 60 * k + 1].max() - ll[t - 60 * k - 59:t - 60 * k + 1].min()
                            for k in range(14)])
    assert a[t] == pytest.approx(atteso, rel=1e-12)


# --------------------------------------------------------------------------------------------- blocchi e scrittura
def _tabella_mesi(giorni: list[str], extra: float = 0.0) -> "pa.Table":
    import pyarrow as pa
    g = np.array([np.datetime64(x, "D") for x in giorni])
    return pa.table({"ts": pa.array(np.arange(len(giorni), dtype=np.int64)), "sessione": pa.array(g, pa.date32()),
                     "x": pa.array(np.arange(len(giorni), dtype=np.float64) + extra)})


def test_fonte_da_tabella_filtra_per_sessione_e_colonne():
    from pipeline.s01_dati import s1_4_prezzi_costi as S3
    tab = _tabella_mesi(["2024-09-30", "2024-10-01", "2024-10-31", "2024-11-01"])
    leggi = S3.fonte_da_tabella(tab)
    t = leggi(["ts", "sessione"], dt.date(2024, 10, 1), dt.date(2024, 10, 31))
    assert t.column_names == ["ts", "sessione"] and t.column("ts").to_pylist() == [1, 2]


def test_scrittura_a_flusso_un_row_group_per_mese_e_nessun_file_se_un_blocco_fallisce(tmp_path: Path):
    import pyarrow.parquet as pq
    from pipeline.s01_dati import s1_4_prezzi_costi as S3
    a = _tabella_mesi(["2024-09-30", "2024-10-01", "2024-10-02"])
    b = _tabella_mesi(["2024-10-03", "2024-11-01"], extra=10.0)
    w = S3.scrivi_a_flusso(iter([a, b]), tmp_path / "prep.parquet")
    f = pq.ParquetFile(tmp_path / "prep.parquet")
    assert w.righe == 5 and [f.metadata.row_group(i).num_rows for i in range(f.num_row_groups)] == [1, 2, 1, 1]
    assert S3.scrivi_a_flusso(iter([a, b]), None).sha256 == w.sha256

    def guasto():
        yield a
        raise S3.ControlloFallito3("blocco guasto")
    with pytest.raises(S3.ControlloFallito3):
        S3.scrivi_a_flusso(guasto(), tmp_path / "rotto.parquet")
    assert not any(p.name.startswith("rotto") for p in tmp_path.iterdir())
    with pytest.raises(ConfigError, match="schema"):
        S3.scrivi_a_flusso(iter([a, b.drop(["x"])]), tmp_path / "schema.parquet")


def test_controllo_3_non_verificabile_sulle_uscite_di_prova_e_conto_dei_controlli(tmp_path: Path):
    import json as _json
    from pipeline.s01_dati import s1_4_prezzi_costi as S3
    assente = S3.controllo_spostamento(tmp_path / "verifica.json")
    assert assente["passa"] is None and "non verificabile" in assente["nota"]
    (tmp_path / "verifica.json").write_text(_json.dumps({"passa": False}), encoding="utf-8")
    assert S3.controllo_spostamento(tmp_path / "verifica.json")["passa"] is False
    (tmp_path / "verifica.json").write_text(_json.dumps({"passa": True}), encoding="utf-8")
    assert S3.controllo_spostamento(tmp_path / "verifica.json")["passa"] is True
    assert S3.passano_tutti({"a": {"passa": True}, "b": {"passa": None}, "c": {"x": 1}})
    assert not S3.passano_tutti({"a": {"passa": True}, "b": {"passa": False}})


def test_regola_segue_il_contratto_di_ricerca():
    """Delega mappa dei margini (16/10/2026): il micro segue il contratto di ricerca, cambio nello stesso istante."""
    import numpy as np
    import pandas as pd

    from pipeline.s01_dati.prep import negoziato as N

    ts = np.array([pd.Timestamp(x, tz="UTC").value for x in ("2024-09-10 00:00", "2024-09-10 00:01", "2024-09-13 00:00", "2024-09-13 00:05", "2024-12-13 00:00")], dtype=np.int64)
    codici = np.array(["ESU4", "ESU4", "ESZ4", "ESZ4", "ESH5"], dtype=object)
    contr = N.calendario_negoziato({"regola": "segue_il_contratto_di_ricerca"}, "MES", None, None, None, ricerca=("ES", codici, ts))
    assert [c["contratto"] for c in contr] == ["MESU4", "MESZ4", "MESH5"]
    assert [c["consegna"] for c in contr] == ["2024-09", "2024-12", "2025-03"]
    assert contr[0]["uscita_ns"] == int(ts[2]) and contr[0]["data_roll"] == "2024-09-13" and contr[-1]["uscita_ns"] is None
    assert list(N.contratto_negoziato(ts, contr)) == ["MESU4", "MESU4", "MESZ4", "MESZ4", "MESH5"]
    try:
        N.calendario_negoziato({"regola": "segue_il_contratto_di_ricerca"}, "MES", None, None, None)
        raise AssertionError("senza i codici di ricerca deve fermarsi")
    except N.ConfigError:
        pass


def test_riconoscimento_quote_non_riassegna_un_codice_gia_dato():
    """Indici azionari: vicino alla scadenza il contratto successivo delle quote sta entro la tolleranza del contratto di
    ricerca; il suo codice si assegna solo quando il contratto di ricerca cambia (delega mappa dei margini, 16/10/2026)."""
    import numpy as np

    from pipeline.s01_dati.prep import negoziato as N

    n = 400
    close = np.full(n, 4000.0)
    ric = np.array(["ESM2"] * 300 + ["ESU2"] * 100, dtype=object)
    q_inst = np.array([1] * 200 + [2] * 200)                   # instrument 2 appare mentre la ricerca è ancora ESM2
    mid = np.where(q_inst == 1, 4000.0, 4000.5)                  # 2 tick di scarto: dentro la tolleranza
    par = {"tolleranza_tick": 10, "righe_finestra": 30, "righe_minime": 10}
    cod = N.riconosci_quote(q_inst, np.ones(n, bool), mid, close, ric, "ES", "MES", 0.25, par)
    assert set(cod[:200]) <= {"", "MESM2"} and "MESM2" in set(cod[:200])
    assert "MESM2" not in set(cod[200:300])                      # non riassegnato all'instrument 2
    assert set(cod[300:]) <= {"", "MESU2"} and "MESU2" in set(cod[300:])
