"""Stadio 3 in pipeline (3.1 parametri, 3.2 etichette, 3.3 controlli): risposte note su serie sintetiche (tendenza pura, gradini,
dente di sega, rumore), valori attesi calcolati a mano nei commenti. Nessun dato vero (quelli sono in
``test_pipeline_s03_etichette_reale.py``)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from pipeline.comune.config import ConfigError
from pipeline.s01_dati.prep.piantato import Prezzi
from pipeline.s03_etichette import controlli as CT
from pipeline.s03_etichette import dati as DA
from pipeline.s03_etichette import etichette as ET
from pipeline.s03_etichette.parametri import FAMIGLIE, Cella, Parametri, decodifica_nome, nome_cella
from pipeline.s03_etichette.congelato.barriere_dati import Dati

NS_MIN = 60_000_000_000
T0 = int(np.datetime64("2022-03-07T00:00", "ns").astype(np.int64))      # lunedì, minuto UTC multiplo di 15
GIORNO = np.datetime64("2022-03-07", "D")
U30 = 0.0035                          # unità di volatilità a 30 minuti: U_30 = atr60 * sqrt(30/60)
ATR60 = U30 * math.sqrt(2.0)          # atr60 che dà U_30 = 0,0035 (a1 = atr60/sqrt(60))
A1 = ATR60 / math.sqrt(60.0)


@pytest.fixture(scope="module")
def p() -> Parametri:
    return Parametri()


def contesto(prezzi: np.ndarray, atr60: float = ATR60, spesa_lato: float = 0.0, roll: np.ndarray | None = None,
             sessione: np.ndarray | None = None, contratto: np.ndarray | None = None, nome: str = "MGC") -> DA.Contesto:
    """Serie a un minuto da lunedì 00:00 UTC; open = high = low = close = prezzo (barre degeneri: le risposte si contano a mano).
    Tutto nella stessa sessione e nello stesso contratto, salvo indicazione."""
    n = prezzi.size
    ts = T0 + np.arange(n, dtype=np.int64) * NS_MIN
    P = Prezzi(ts=ts, contratto=np.zeros(n, np.int64) if contratto is None else contratto,
               roll=np.zeros(n, bool) if roll is None else roll, lo=prezzi.copy(), lh=prezzi.copy(), ll=prezzi.copy(),
               lc=prezzi.copy())
    sess = np.full(n, GIORNO) if sessione is None else sessione
    D = Dati(M=P, atr60=np.full(n, atr60), atr1d=np.full(n, np.nan), costo=np.full(n, spesa_lato), sessione=sess,
             riempito=np.zeros(n, bool))
    return DA.Contesto(nome=nome, D=D, ts=ts, sessione=sess, riempito=D.riempito,
                       riga=DA.righe_di_decisione(ts, D.riempito, 5), esame_ns=int(np.datetime64("2024-01-01", "ns").astype(np.int64)))


def etichetta(p: Parametri, ctx: DA.Contesto, nome: str) -> tuple[np.ndarray, np.ndarray]:
    """(riga, y) della cella ``nome``."""
    fam, par = decodifica_nome(nome)
    E, _ = ET.calcola_cella(ctx, ET.cfg_cella(p, Cella(fam, nome, (), par)))
    return E.riga, E.y


def y_alla(riga: np.ndarray, y: np.ndarray, r: int) -> float:
    return float(y[np.flatnonzero(riga == r)[0]])


# ------------------------------------------------------------------------------------------------ tendenza pura
def test_tendenza_pura_risposte_a_mano(p):
    # p[i] = 1e-4 * i. Riga r, ingresso e = p[r+1], finestra r+1..r+30: hi - e = 29e-4 = 0,0029, e - lo = 0.
    n = 300
    ctx = contesto(1e-4 * np.arange(n))
    ultima_valida = n - 31
    # Q: soglia k*U = 0,75*0,0035 = 0,002625 < 0,0029 -> 1; k = 1: 0,0035 > 0,0029 -> 0
    r, y = etichetta(p, ctx, "Q_h30_k075")
    ok = r <= ultima_valida
    assert (y[ok] == 1.0).all() and np.isnan(y[~ok]).all()
    _, y1 = etichetta(p, ctx, "Q_h30_k100")
    assert (y1[ok] == 0.0).all()
    # M: 0,0029 / a1
    _, m = etichetta(p, ctx, "M_h30")
    assert m[ok] == pytest.approx(29e-4 / A1, rel=1e-12)
    # V: k = 0,75 -> barriera a e + 0,002625: (k-1)*1e-4 >= 0,002625 -> k = 28 <= 30: sale (+1); k = 1,0 -> 36 > 30: nessuna barriera, NaN
    _, v75 = etichetta(p, ctx, "V_h30_k075")
    assert (v75[ok] == 1.0).all()
    _, v100 = etichetta(p, ctx, "V_h30_k100")
    assert np.isnan(v100).all()
    # RVF: (p[r+30] - e) / sqrt(somma dei 29 quadrati di 1e-4) = 29e-4 / (sqrt(29) * 1e-4) = sqrt(29)
    _, rvf = etichetta(p, ctx, "RVF_h30")
    assert rvf[ok] == pytest.approx(math.sqrt(29.0), rel=1e-12)
    # TB: costo 0, barriera a e +- u*atr60 = 0,004950 (u = 1): (k-1)*1e-4 >= 0,00495 -> k = 51 > 30: 0; u = 0,5: 0,002475 -> k = 26: +1
    _, tb1 = etichetta(p, ctx, "TB_u1_H30")
    assert (tb1[ok] == 0.0).all()
    _, tb05 = etichetta(p, ctx, "TB_u050_H30")
    assert (tb05[ok] == 1.0).all()


# ------------------------------------------------------------------------------------------------ gradini
def test_gradino_risposte_a_mano(p):
    # prezzo 0 fino al minuto 99, 0,01 dal minuto 100: un solo salto fra le righe 99 e 100
    pr = np.where(np.arange(400) >= 100, 0.01, 0.0)
    ctx = contesto(pr)
    r, q = etichetta(p, ctx, "Q_h30_k075")
    _, m = etichetta(p, ctx, "M_h30")
    _, v = etichetta(p, ctx, "V_h30_k100")
    _, rvf = etichetta(p, ctx, "RVF_h30")
    # r = 60 (finestra 61..90): niente salto -> Q 0, M 0, V NaN, RVF: sig = 0 -> 0
    assert (y_alla(r, q, 60), y_alla(r, m, 60), y_alla(r, rvf, 60)) == (0.0, 0.0, 0.0) and math.isnan(y_alla(r, v, 60))
    # r = 75 (finestra 76..105): e = 0, hi = 0,01 >= 0,002625 -> Q 1; M = 0,01 / a1; V: barriera su a 0,0035 toccata alla riga 100 (k = 25): +1;
    # RVF: (0,01 - 0) / sqrt(0,01^2) = 1
    assert y_alla(r, q, 75) == 1.0 and y_alla(r, m, 75) == pytest.approx(0.01 / A1, rel=1e-12)
    assert y_alla(r, v, 75) == 1.0 and y_alla(r, rvf, 75) == pytest.approx(1.0, rel=1e-12)
    # r = 90 (finestra 91..120) contiene ancora il salto
    assert y_alla(r, q, 90) == 1.0 and y_alla(r, v, 90) == 1.0
    # r = 105 (finestra 106..135): e = 0,01, tutto fermo
    assert y_alla(r, q, 105) == 0.0 and y_alla(r, m, 105) == 0.0 and math.isnan(y_alla(r, v, 105))


# ------------------------------------------------------------------------------------------------ dente di sega
def test_dente_di_sega_risposte_a_mano(p):
    # onda triangolare di periodo 40 minuti e pendenza 1e-3: sale 0 -> 0,02 nei minuti 0..20, scende a 0 nei minuti 20..40
    i = np.arange(600)
    pr = 1e-3 * np.where(i % 40 <= 20, i % 40, 40 - i % 40)
    ctx = contesto(pr)
    r, q = etichetta(p, ctx, "Q_h30_k075")
    _, m = etichetta(p, ctx, "M_h30")
    _, v = etichetta(p, ctx, "V_h30_k100")
    _, rvf = etichetta(p, ctx, "RVF_h30")
    # r = 0: e = p[1] = 0,001; finestra 1..30: massimo p[20] = 0,02, minimo p[1] -> max(0,019; 0) = 0,019
    assert y_alla(r, q, 0) == 1.0
    assert y_alla(r, m, 0) == pytest.approx(0.019 / A1, rel=1e-9)
    # V: barriera su a e + 0,0035 = 0,0045, prima p >= 0,0045 a p[5] = 0,005 (k = 5); barriera giù e - 0,0035 < 0 mai -> +1
    assert y_alla(r, v, 0) == 1.0
    # RVF: (p[30] - p[1]) = 0,009; 29 passi da 0,001 in valore assoluto -> 0,009 / (sqrt(29) * 0,001) = 9 / sqrt(29)
    assert y_alla(r, rvf, 0) == pytest.approx(9.0 / math.sqrt(29.0), rel=1e-9)
    # r = 30 (fase di discesa): e = p[31] = 0,009; finestra 31..60 scende a p[40] = 0 e risale a p[60] = 0,02:
    # hi - e = 0,011, e - lo = 0,009 -> M = 0,011 / a1; V: barriera giù (e - 0,0035 = 0,0055) toccata a p[35] = 0,005 (k = 5),
    # barriera su (0,0125) toccata a p[53] (k = 23) -> la giù viene prima: -1
    assert y_alla(r, m, 30) == pytest.approx(0.011 / A1, rel=1e-9)
    assert y_alla(r, v, 30) == -1.0


# ------------------------------------------------------------------------------------------------ rumore: confronto con una versione ingenua
def _ingenue(ctx: DA.Contesto, r: int, fam: str, par: dict) -> float:
    """Definizione scritta riga per riga, indipendente dal codice vettoriale: stessa definizione dello schema."""
    P = ctx.D.M
    h = par["h"] if "h" in par else par["H"]
    a = ctx.D.atr60[r]
    if r + h >= P.ts.size or not np.isfinite(a) or a <= 0:
        return float("nan")
    e = P.lo[r + 1]
    u = a / math.sqrt(60.0) * math.sqrt(h)
    hi = max(P.lh[r + k] for k in range(1, h + 1))
    lo = min(P.ll[r + k] for k in range(1, h + 1))
    if fam == "Q":
        return float(max(hi - e, e - lo) >= par["k"] * u)
    if fam == "M":
        return max(hi - e, e - lo) / (a / math.sqrt(60.0))
    if fam == "V":
        for k in range(1, h + 1):
            su, giu = P.lh[r + k] >= e + par["k"] * u, P.ll[r + k] <= e - par["k"] * u
            if su and giu:
                return float("nan")
            if su:
                return 1.0
            if giu:
                return -1.0
        return float("nan")
    if fam == "RVF":
        s2 = (P.lc[r + 1] - e) ** 2 + sum((P.lc[r + k] - P.lc[r + k - 1]) ** 2 for k in range(2, h + 1))
        return 0.0 if s2 == 0 else (P.lc[r + h] - e) / math.sqrt(s2)
    if fam == "TB":
        d = par["u"] * a + 2.0 * ctx.D.costo[r]
        for k in range(1, h + 1):
            su, giu = P.lh[r + k] >= e + d, P.ll[r + k] <= e - d
            if su and giu:
                return 0.0
            if su:
                return 1.0
            if giu:
                return -1.0
        return 0.0
    raise ValueError(fam)


@pytest.mark.parametrize("nome", ["Q_h30_k075", "Q_h20_k050", "M_h45", "V_h30_k100", "V_h15_k075", "RVF_h30", "RVF_h60",
                                  "TB_u1_H30", "TB_u075_H20"])
def test_rumore_uguale_alla_definizione_ingenua(p, nome):
    rng = np.random.default_rng(11)
    n = 5000
    close = np.cumsum(rng.normal(0, 3e-4, n))
    apri = np.r_[close[0], close[:-1]]
    # barre vere: open = close precedente, high/low che le contengono
    alto = np.maximum(apri, close) + np.abs(rng.normal(0, 1e-4, n))
    basso = np.minimum(apri, close) - np.abs(rng.normal(0, 1e-4, n))
    ctx = contesto(close, atr60=3e-3, spesa_lato=5e-5)
    P = ctx.D.M
    ctx.D = Dati(M=Prezzi(ts=P.ts, contratto=P.contratto, roll=P.roll, lo=apri, lh=alto, ll=basso, lc=close), atr60=ctx.D.atr60,
                 atr1d=ctx.D.atr1d, costo=ctx.D.costo, sessione=ctx.D.sessione, riempito=ctx.D.riempito)
    fam, par = decodifica_nome(nome)
    r, y = etichetta(p, ctx, nome)
    att = np.array([_ingenue(ctx, int(x), fam, par) for x in r])
    assert np.array_equal(np.isnan(att), np.isnan(y))
    assert y[np.isfinite(y)] == pytest.approx(att[np.isfinite(att)], abs=1e-12)
    assert np.isfinite(y).sum() > 50


# ------------------------------------------------------------------------------------------------ 3.3 controlli
def _controlla(p, ctx, nome, finale=False, E=None):
    fam, par = decodifica_nome(nome)
    cella = Cella(fam, nome, (), par)
    cfg = ET.cfg_cella(p, cella)
    if E is None:
        E, _ = ET.calcola_cella(ctx, cfg)
    return CT.controlla_cella(p, ctx, cella, cfg, E, finale)


def test_controlli_passano_su_serie_pulita(p):
    rng = np.random.default_rng(3)
    ctx = contesto(np.cumsum(rng.normal(0, 3e-4, 4000)), atr60=3e-3)
    for nome in ("Q_h30_k075", "M_h30", "V_h30_k100", "RVF_h30", "TB_u1_H30"):
        rapporto = _controlla(p, ctx, nome)
        assert rapporto["passa"] and rapporto["nan_senza_regola"] == 0


def test_etichetta_che_attraversa_un_roll_o_esce_dalla_sessione_ferma_lo_stadio(p):
    rng = np.random.default_rng(4)
    pr = np.cumsum(rng.normal(0, 3e-4, 4000))
    # roll alla riga 1000: la funzione congelata mette NaN sulle finestre che lo attraversano; le finestre dopo sono valide
    roll = np.zeros(4000, bool)
    roll[1000] = True
    ctx = contesto(pr, atr60=3e-3, roll=roll)
    assert _controlla(p, ctx, "Q_h30_k075")["nan_senza_regola"] == 0
    # una etichetta finita su una finestra che attraversa il roll (la forzo) è un errore duro
    fam, par = decodifica_nome("Q_h30_k075")
    E, _ = ET.calcola_cella(ctx, ET.cfg_cella(p, Cella(fam, "Q_h30_k075", (), par)))
    j = int(np.flatnonzero(E.riga == 990)[0])
    assert np.isnan(E.y[j])
    E.y[j] = 1.0
    with pytest.raises(CT.ControlloFallito, match="finestra non valida"):
        _controlla(p, ctx, "Q_h30_k075", E=E)
    # sessione che cambia a metà serie senza buco di tempo: la funzione congelata non la vede, il controllo sì (3.3)
    sess = np.where(np.arange(4000) < 2000, GIORNO, GIORNO + 1)
    ctx2 = contesto(pr, atr60=3e-3, sessione=sess)
    with pytest.raises(CT.ControlloFallito, match="finestra non valida"):
        _controlla(p, ctx2, "Q_h30_k075")


def test_nan_senza_regola_e_valori_fuori_insieme_sono_errori(p):
    rng = np.random.default_rng(5)
    ctx = contesto(np.cumsum(rng.normal(0, 3e-4, 4000)), atr60=3e-3)
    fam, par = decodifica_nome("Q_h30_k075")
    cfg = ET.cfg_cella(p, Cella(fam, "Q_h30_k075", (), par))
    E, _ = ET.calcola_cella(ctx, cfg)
    E.y[10] = np.nan                       # NaN dove la finestra è valida
    with pytest.raises(CT.ControlloFallito, match="differisce"):
        _controlla(p, ctx, "Q_h30_k075", E=E)
    E, _ = ET.calcola_cella(ctx, cfg)
    E.y[10] = 0.5                          # fuori da {0, 1}
    with pytest.raises(CT.ControlloFallito, match="valori fuori"):
        _controlla(p, ctx, "Q_h30_k075", E=E)
    E, _ = ET.calcola_cella(ctx, cfg)
    E.y[10] = np.inf
    with pytest.raises(CT.ControlloFallito, match="infinite"):
        _controlla(p, ctx, "Q_h30_k075", E=E)


def test_copertura_bassa_ferma_le_finali_non_le_altre(p):
    # atr60 non valido (zero) su tutta la serie: nessuna etichetta, copertura 0
    rng = np.random.default_rng(6)
    ctx = contesto(np.cumsum(rng.normal(0, 3e-4, 4000)), atr60=0.0)
    assert _controlla(p, ctx, "Q_h30_k075", finale=False)["copertura"] == 0.0
    with pytest.raises(CT.ControlloFallito, match="copertura"):
        _controlla(p, ctx, "Q_h30_k075", finale=True)


def test_orizzonte_della_cella(p):
    assert CT.orizzonte(Cella("TB", "TB_u1_H30", (), {"u": 1.0, "H": 45})) == 45
    assert CT.orizzonte(Cella("Q", "Q_h30_k075", (), {"h": 60, "k": 0.75})) == 60


def test_nomi(p):
    assert nome_cella("Q", {"h": 30, "k": 0.75}) == "Q_h30_k075"
    assert nome_cella("TB", {"u": 1.0, "H": 30}) == "TB_u1_H30" and nome_cella("TB", {"u": 0.75, "H": 15}) == "TB_u075_H15"
    for n in ("Q_h30_k075", "V_h60_k150", "M_h15", "RVF_h45", "TB_u1_H30", "TB_u050_H60"):
        fam, par = decodifica_nome(n)
        assert nome_cella(fam, par) == n
    for brutto in ("Q_h30", "X_h30", "Q_h30_k75", "TB_u1.0_H30", "M_h030"):
        with pytest.raises(ConfigError):
            decodifica_nome(brutto)
    assert FAMIGLIE == ("Q", "M", "V", "RVF", "TB")


# ------------------------------------------------------------------------------------------------ audit di causalità sull'esecuzione
def _rumore_con_barre(n: int, seme: int) -> DA.Contesto:
    rng = np.random.default_rng(seme)
    close = np.cumsum(rng.normal(0, 3e-4, n))
    apri = np.r_[close[0], close[:-1]]
    ctx = contesto(close, atr60=3e-3, spesa_lato=5e-5)
    P = ctx.D.M
    ctx.D = Dati(M=Prezzi(ts=P.ts, contratto=P.contratto, roll=P.roll, lo=apri, lh=np.maximum(apri, close) + 1e-4,
                          ll=np.minimum(apri, close) - 1e-4, lc=close), atr60=ctx.D.atr60, atr1d=ctx.D.atr1d, costo=ctx.D.costo,
                 sessione=ctx.D.sessione, riempito=ctx.D.riempito)
    return ctx


def _con_prezzi_alterati(ctx: DA.Contesto, righe: np.ndarray, campi: tuple[str, ...]) -> DA.Contesto:
    P = ctx.D.M
    nuovi = {c: getattr(P, c).copy() for c in ("lo", "lh", "ll", "lc")}
    for c in campi:
        nuovi[c][righe] += 0.5            # un salto enorme rispetto alla scala (3e-4)
    D = Dati(M=Prezzi(ts=P.ts, contratto=P.contratto, roll=P.roll, **nuovi), atr60=ctx.D.atr60, atr1d=ctx.D.atr1d, costo=ctx.D.costo,
             sessione=ctx.D.sessione, riempito=ctx.D.riempito)
    return DA.Contesto(nome=ctx.nome, D=D, ts=ctx.ts, sessione=ctx.sessione, riempito=ctx.riempito, riga=ctx.riga, esame_ns=ctx.esame_ns)


@pytest.mark.parametrize("nome", ["Q_h30_k075", "M_h30", "V_h30_k100", "RVF_h30", "TB_u1_H30"])
def test_audit_causale_l_ingresso_e_open_della_riga_dopo_e_nessuna_etichetta_legge_la_barra_della_decisione(p, nome):
    """Canarino a due lati sull'esecuzione, una riga di decisione ``t`` per volta. Lato 1 (non deve cambiare): l'open, il high e il low
    della barra di decisione (di cui si conosce solo il close) non entrano nell'etichetta di ``t``. Lato 2 (deve cambiare): l'open della
    riga ``t+1`` è il prezzo d'ingresso, e alterarlo cambia l'etichetta."""
    ctx = _rumore_con_barre(3000, 13)
    r, y = etichetta(p, ctx, nome)
    scelte = r[np.isfinite(y)][::8][:12]
    assert scelte.size >= 10
    cambiate = 0
    for r0 in scelte:
        j = int(np.flatnonzero(r == r0)[0])
        _, y1 = etichetta(p, _con_prezzi_alterati(ctx, np.array([r0]), ("lo", "lh", "ll")), nome)
        assert (y1[j] == y[j]) or (np.isnan(y1[j]) and np.isnan(y[j])), f"{nome}: l'etichetta di {r0} legge la barra di decisione"
        _, y2 = etichetta(p, _con_prezzi_alterati(ctx, np.array([r0 + 1]), ("lo",)), nome)
        cambiate += int(not ((y2[j] == y[j]) or (np.isnan(y2[j]) and np.isnan(y[j]))))
    assert cambiate >= 1, f"{nome}: l'ingresso a lo[t+1] non conta (canarino cieco)"
