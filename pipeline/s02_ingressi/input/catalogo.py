"""Catalogo degli input: per ogni colonna fonte, disponibilità, formula, finestra, serie, NaN dichiarati, gruppi e
versione rispetto a DEF. La regola dei NaN di ogni colonna è anche eseguibile: ``nan_attesi`` ricostruisce la maschera
attesa e lo step si ferma se un NaN non è dichiarato.

Versione «1» = stessa formula di DEF sulla stessa serie (le differenze vengono solo dalla griglia dello step 1);
versione «2» = formula o serie cambiate, con il motivo. L'equivalenza con DEF si misura a parte, colonna per colonna.
"""
from __future__ import annotations

import numpy as np

from pipeline.s02_ingressi.input.serie import s_

FEPY = "algorithm/features/feature_engineering.py (FEPY)"
DEFC = "DEF/common.py"
GRIGLIA = ("griglia dello step 1: niente minuti riempiti nei giorni speciali né attraverso una chiusura dichiarata, "
           "barre di bordo fuori sessione escluse")
P_TXT = "P (salto di roll e di riapertura tolti)"
R_TXT = "R (solo il salto di roll tolto)"
DISP = "chiusura della barra t (ts + 1 minuto); un minuto riempito esiste solo alla chiusura del suo buco"


def _v(versione: int, motivo: str = "") -> dict:
    return {"versione": versione, "rispetto_a_DEF": motivo or "stessa formula e stessa serie; " + GRIGLIA}


def _fe(nome: str, formula: str, finestra: str, serie: str, nan: dict, versione: dict, rif: str) -> dict:
    return {"famiglia": "fe", "fonte": "minuto dello step 1 dell'asset (Databento ohlcv-1m, contratto di ricerca)",
            "frequenza": "1 minuto", "disponibile": DISP, "formula": formula, "finestra": finestra, "serie": serie,
            "nan": nan, **versione, "riferimento": rif}


def voci_fe(p) -> dict[str, dict]:
    """Catalogo delle 31 colonne FE; ``p`` = comune.json → input → fe."""
    atr, nb = int(p["atr"]), int(p["bb"])
    v: dict[str, dict] = {}
    v["price_change_pct"] = _fe("price_change_pct", "100·(close_P[t]/close_P[t−1] − 1)", "1 riga", P_TXT,
                                {"tipo": "riscaldamento", "righe": 1},
                                _v(2, "serie P: alla riapertura vale 100·(close/open − 1); in DEF 0 dopo un buco > 60 "
                                      "minuti e il salto intero dopo un buco di 30-60"), f"{FEPY}:541-554")
    for nome, formula in (("daily_range_pct", "100·(high − low)/close della sola barra"),
                          ("high_dist_pct", "100·(high − close)/close"), ("low_dist_pct", "100·(close − low)/close")):
        v[nome] = _fe(nome, formula, "1 riga", "grezzi (dentro una barra il fattore si cancella)",
                      {"tipo": "riscaldamento", "righe": 0}, _v(1), f"{FEPY}:557-559, 953-966")
    v["rsi"] = _fe("rsi", f"100 − 100/(1 + EMA(guadagni)/EMA(perdite)) degli incrementi di 1 minuto, EMA span "
                          f"{int(p['rsi_span'])} (alfa 2/15, non Wilder), adjust False; 100/0/50 nei casi limite",
                   "memoria infinita", P_TXT, {"tipo": "riscaldamento", "righe": 0},
                   _v(2, "incrementi della serie P (in DEF della serie R, salto di riapertura compreso); niente bfill "
                         "(in DEF non scattava: la prima riga valeva già 50)"), f"{FEPY}:347-390")
    adx_v = _v(2, "serie P; DM azzerato alla riapertura e al roll; DI = Wilder(DM)/Wilder(TR), quindi ≤ 100 (in DEF "
                  "Wilder(DM)/media semplice del TR, senza limite: oltre 10 000 in DEF); NaN alla prima riga "
                  "(in DEF 0)")
    v["adx"] = _fe("adx", "Wilder(DX), DX = 100·|DI+ − DI−|/(DI+ + DI−), 0 se la somma è 0", f"alfa 1/{int(p['adx'])}",
                   P_TXT, {"tipo": "riscaldamento", "righe": 1}, adx_v, f"{FEPY}:616-689")
    for nome, segno in (("plus_di", "+"), ("minus_di", "−")):
        v[nome] = _fe(nome, f"100·Wilder({segno}DM)/Wilder(TR); 0 se Wilder(TR) = 0", f"alfa 1/{int(p['adx'])}", P_TXT,
                      {"tipo": "riscaldamento", "righe": 1}, adx_v, f"{FEPY}:637-673")
    piatta = ("finestra piatta: 50 invece di 100 (FEPY moltiplicava per 100 il default 50, poi clip); decisione di "
              "Dennis del 12/10/2026")
    v["stoch_k"] = _fe("stoch_k", f"100·(close − min{int(p['stoch_k'])} low)/(max high − min low), clip 0-100; "
                                  "50 su finestra piatta", f"{int(p['stoch_k'])} righe, parziale all'inizio", R_TXT,
                       {"tipo": "riscaldamento", "righe": 0}, _v(2, piatta), f"{FEPY}:104-133")
    v["stoch_d"] = _fe("stoch_d", f"media semplice di stoch_k su {int(p['stoch_d'])} righe", f"{int(p['stoch_d'])} righe",
                       R_TXT, {"tipo": "riscaldamento", "righe": 0}, _v(2, "da stoch_k versione 2 (" + piatta + ")"),
                       f"{FEPY}:126-128")
    v["cci"] = _fe("cci", f"(TP − media TP)/({p['cci_costante']}·deviazione media), TP = (H+L+C)/3; 0 se la "
                          "deviazione è 0", f"{int(p['cci'])} righe, parziale all'inizio", R_TXT,
                   {"tipo": "riscaldamento", "righe": 0}, _v(1), f"{FEPY}:135-164")
    v["williams_r"] = _fe("williams_r", f"−100·(max{int(p['williams'])} high − close)/(max high − min low), clip "
                                        "−100..0; −50 su finestra piatta", f"{int(p['williams'])} righe, parziale "
                                        "all'inizio", R_TXT, {"tipo": "riscaldamento", "righe": 0},
                          _v(2, "finestra piatta: −50 invece di 0, coerente con stoch_k; decisione di Dennis del "
                                "12/10/2026"), f"{FEPY}:166-189")
    v["roc"] = _fe("roc", f"100·(close/close di {int(p['roc'])} righe prima − 1)", f"{int(p['roc'])} righe", R_TXT,
                   {"tipo": "riscaldamento", "righe": int(p["roc"])},
                   _v(2, "niente bfill/ffill (D3, punto 1): NaN nelle prime righe invece di valori futuri"),
                   f"{FEPY}:191-212")
    v["bb_percent"] = _fe("bb_percent", f"(close − (media{nb} − {p['bb_std']}σ))/(2·{p['bb_std']}σ), σ con ddof 1; "
                                        "0,5 se l'ampiezza è 0", f"{nb} righe", R_TXT,
                          {"tipo": "riscaldamento", "righe": nb - 1}, _v(1), f"{FEPY}:392-444")
    v["bb_width_pct"] = _fe("bb_width_pct", f"100·2·{p['bb_std']}·σ{nb}(close)/close", f"{nb} righe", P_TXT,
                            {"tipo": "riscaldamento", "righe": nb - 1},
                            _v(2, "serie P (ampiezza delle bande = misura di volatilità)"), f"{FEPY}:907-915")
    for n in p["ma"]:
        n = int(n)
        v[f"ma_{n}_dist_pct"] = _fe(f"ma_{n}_dist_pct", f"100·(close − media{n}(close))/close", f"{n} righe", R_TXT,
                                    {"tipo": "riscaldamento", "righe": n - 1}, _v(1), f"{FEPY}:317-345, 896-905")
    f_, l_, g_ = (int(x) for x in p["macd"])
    macd_v = _v(2, "rapporti adimensionali: (MACD_R/close_R)/(ATR_P/close_P); in DEF MACD/ATR in prezzo, con l'ATR "
                   "della serie R")
    v["macd_norm"] = _fe("macd_norm", f"(EMA{f_} − EMA{l_} del close, adjust True)/close_R ÷ (ATR{atr}/close_P); 0 se "
                                      "ATR = 0", "memoria infinita / ATR 14", f"{R_TXT} e {P_TXT} per la scala",
                         {"tipo": "riscaldamento", "righe": atr - 1}, macd_v, f"{FEPY}:446-485, 919-932")
    v["macd_signal_norm"] = _fe("macd_signal_norm", f"EMA{g_} del MACD, normalizzata come macd_norm",
                                "memoria infinita / ATR 14", f"{R_TXT} e {P_TXT} per la scala",
                                {"tipo": "riscaldamento", "righe": atr - 1}, macd_v, f"{FEPY}:475, 919-932")
    v["macd_hist_norm"] = _fe("macd_hist_norm", "(MACD − segnale), normalizzato come macd_norm",
                              "memoria infinita / ATR 14", f"{R_TXT} e {P_TXT} per la scala",
                              {"tipo": "riscaldamento", "righe": atr - 1}, macd_v, f"{FEPY}:478, 919-932")
    v["vwap_dist_pct"] = _fe("vwap_dist_pct", "100·(close − VWAP)/close, VWAP = Σ TP·volume / Σ volume dalla prima "
                                              "riga della sessione (etichetta dello step 1); minuti riempiti con peso 0",
                             "cumulata di sessione", R_TXT, {"tipo": "riscaldamento", "righe": 0},
                             _v(2, "la VWAP riparte a ogni sessione del calendario (in DEF dopo ogni buco > 60 minuti "
                                   "nei dati); niente bfill/ffill"), f"{FEPY}:276-315, 946-951")
    v["atr_pct"] = _fe("atr_pct", f"100·media{atr}(TR)/close, TR = max(H − L, |H − C_prec|, |L − C_prec|)",
                       f"{atr} righe", P_TXT, {"tipo": "riscaldamento", "righe": atr - 1},
                       _v(2, "serie P: alla riapertura TR = H − L dopo ogni buco non riempito (in DEF solo dopo un buco "
                             "> 60 minuti)"), f"{FEPY}:568-614")
    v["atr_percentile_52w"] = _fe("atr_percentile_52w", "quota dei valori precedenti di atr_pct nella finestra ≤ valore "
                                                        "attuale (NaN della finestra contati nel denominatore, come FEPY)",
                                  f"{int(p['atr_percentile_righe'])} righe fisse, almeno {int(p['atr_percentile_min'])} "
                                  "valori", P_TXT,
                                  {"tipo": "riscaldamento", "righe": atr - 1 + int(p["atr_percentile_min"]) - 1},
                                  _v(2, "finestra fissa di 6 240 righe (in FEPY ridotta alla lunghezza del frame, D3 "
                                        "punto 4) e rango di atr_pct invece dell'ATR in prezzo"), f"{FEPY}:968-976")
    v["volatility"] = _fe("volatility", f"σ{int(p['volatilita'])} del log-rendimento di 1 minuto × √"
                                        f"{int(p['volatilita_annua'])}", f"{int(p['volatilita'])} righe", P_TXT,
                          {"tipo": "riscaldamento", "righe": int(p["volatilita"])},
                          _v(2, "serie P (in DEF non mascherata alle pause)"), f"{FEPY}:487-519")
    v["volatility_shift"] = _fe("volatility_shift", f"atr_pct / media{int(p['volatility_shift'])}(atr_pct); 1 se la "
                                                    "media è 0", f"{int(p['volatility_shift'])} righe", P_TXT,
                                {"tipo": "riscaldamento", "righe": atr - 1 + int(p["volatility_shift"]) - 1},
                                _v(2, "da atr_pct versione 2"), f"{FEPY}:718-730")
    v["momentum_atr"] = _fe("momentum_atr", f"((close − close di {int(p['momentum'])} righe prima)/close_R) ÷ "
                                            "(ATR/close_P); 0 se ATR = 0", f"{int(p['momentum'])} righe / ATR 14",
                            f"{R_TXT} e {P_TXT} per la scala",
                            {"tipo": "riscaldamento", "righe": max(atr - 1, int(p["momentum"]))},
                            _v(2, "niente bfill (D3, punto 1); scala ATR della serie P in rapporti adimensionali"),
                            f"{FEPY}:214-232, 934-943")
    v["price_change_atr"] = _fe("price_change_atr", "(close_P − close_P precedente)/ATR_P; 0 se ATR = 0",
                                "1 riga / ATR 14", P_TXT, {"tipo": "riscaldamento", "righe": atr - 1},
                                _v(2, "serie P (in DEF 0 dopo un buco > 60 minuti, salto intero dopo 30-60)"),
                                f"{FEPY}:541-554, 934-943")
    v["volume_rel_log"] = _fe("volume_rel_log", f"log1p(clip(volume/mediana dei volumi > 0 delle ultime "
                                                f"{int(p['volume_mediana_righe'])} righe, 0, {p['volume_clip']}))",
                              f"{int(p['volume_mediana_righe'])} righe, almeno {int(p['volume_mediana_min'])} volumi > 0",
                              "volume del contratto di ricerca (0 sui minuti riempiti)",
                              {"tipo": "volume_mediana", "righe": int(p["volume_mediana_righe"]),
                               "minimo": int(p["volume_mediana_min"])},
                              _v(2, "nessun ramo deciso sull'intero campione (FEPY:984 contava i volumi di tutto il "
                                    "frame): NaN solo dove la finestra ha meno di 20 volumi > 0"), f"{FEPY}:978-1003")
    return v


def voci_proprie(p) -> dict[str, dict]:
    """Catalogo delle 25 colonne proprie; ``p`` = comune.json → input → propri."""
    v: dict[str, dict] = {}
    base = {"famiglia": "propri", "fonte": "minuto dello step 1 dell'asset", "frequenza": "1 minuto", "disponibile": DISP}
    for n in p["rv"]:
        n = int(n)
        v[f"v_rv{n}"] = {**base, "formula": "σ (ddof 1) del log-rendimento di 1 minuto", "finestra":
                         f"{n} righe, almeno {n // 2}", "serie": P_TXT, "nan": {"tipo": "riscaldamento", "righe": n // 2},
                         **_v(2, "serie P: salto di riapertura tolto come al roll (in DEF solo al roll)"),
                         "riferimento": f"{DEFC}:295-302"}
    for n in p["range"]:
        n = int(n)
        v[f"v_range{n}"] = {**base, "formula": "max log high − min log low", "finestra": f"{n} righe, almeno {n // 2}",
                            "serie": P_TXT, "nan": {"tipo": "riscaldamento", "righe": n // 2 - 1},
                            **_v(2, "serie P (in DEF attraversava il salto di riapertura)"),
                            "riferimento": f"{DEFC}:303-304"}
    a, b = (int(x) for x in p["compressione"])
    v["v_compr"] = {**base, "formula": f"v_rv{a}/v_rv{b}; NaN se v_rv{b} = 0", "finestra": f"{a} e {b} righe",
                    "serie": P_TXT, "nan": {"tipo": "rapporto", "num": f"v_rv{a}", "den": f"v_rv{b}"},
                    **_v(2, "da v_rv versione 2"), "riferimento": f"{DEFC}:305"}
    for n in p["rendimenti"]:
        n = int(n)
        v[f"l1_r{n}"] = {**base, "formula": f"log close − log close di {n} righe prima", "finestra": f"{n} righe",
                         "serie": R_TXT, "nan": {"tipo": "riscaldamento", "righe": n}, **_v(1),
                         "riferimento": f"{DEFC}:306-307"}
    v["l1_clv"] = {**base, "formula": "(close − low)/(high − low); 0,5 se high = low", "finestra": "1 riga",
                   "serie": "grezzi", "nan": {"tipo": "riscaldamento", "righe": 0}, **_v(1),
                   "riferimento": f"{DEFC}:308-309"}
    v["l1_volrel_mod"] = {**base, "formula": f"log1p(volume) − media dei log1p(volume) dello stesso minuto ET nelle "
                                             f"{int(p['volrel_occorrenze'])} occorrenze precedenti",
                          "finestra": f"{int(p['volrel_occorrenze'])} occorrenze, almeno {int(p['volrel_min'])}",
                          "serie": "volume del contratto di ricerca; chiave o_mod_et",
                          "nan": {"tipo": "occorrenze", "minimo": int(p["volrel_min"])}, **_v(1),
                          "riferimento": f"{DEFC}:310-313"}
    for hl in p["ema_emivite"]:
        hl = int(hl)
        v[f"l2_ema{hl}"] = {**base, "formula": f"log close − EMA(emivita {hl} righe, adjust False) del log close",
                            "finestra": "memoria infinita", "serie": R_TXT, "nan": {"tipo": "riscaldamento", "righe": 0},
                            **_v(1), "riferimento": f"{DEFC}:314-315"}
    e, k = int(p["pendenza_emivita"]), int(p["pendenza_righe"])
    v[f"l2_slope{e}"] = {**base, "formula": f"EMA{e}[t] − EMA{e}[t − {k}]", "finestra": f"emivita {e} + {k} righe",
                         "serie": R_TXT, "nan": {"tipo": "riscaldamento", "righe": k}, **_v(1),
                         "riferimento": f"{DEFC}:316-317"}
    for n in p["estremi"]:
        n = int(n)
        for nome, f in ((f"m_dhi{n}", "log close − max log high"), (f"m_dlo{n}", "log close − min log low")):
            v[nome] = {**base, "formula": f, "finestra": f"{n} righe, almeno {n // 2}", "serie": R_TXT,
                       "nan": {"tipo": "riscaldamento", "righe": n // 2 - 1}, **_v(1), "riferimento": f"{DEFC}:318-320"}
    sess = ("sessione = etichetta dello step 1 (data di negoziazione sul calendario locale della borsa; in DEF "
            "et_clock, common.py:212, che nelle domeniche di marzo dava un'etichetta dopo il lunedì)")
    v["c_r_session"] = {**base, "formula": "log close − log close della prima riga della sessione",
                        "finestra": "dall'inizio della sessione", "serie": R_TXT,
                        "nan": {"tipo": "riscaldamento", "righe": 0}, **_v(2, sess), "riferimento": f"{DEFC}:321-323"}
    v["c_r_prevsession"] = {**base, "formula": "ultimo − primo log close della sessione precedente",
                            "finestra": "sessione precedente", "serie": R_TXT,
                            "disponibile": "fine della sessione precedente: costante dentro la sessione",
                            "nan": {"tipo": "prima_sessione"}, **_v(2, sess + ": corregge il dato futuro della corsa "
                                                                           "definitiva"),
                            "riferimento": f"{DEFC}:324-327"}
    return v


def voci_orologio_eventi(eventi: list[str]) -> dict[str, dict]:
    """Orologio (3) e distanze dagli eventi (2 per calendario)."""
    v: dict[str, dict] = {}
    base = {"famiglia": "orologio", "fonte": "istante della barra", "frequenza": "1 minuto",
            "disponibile": "noto in anticipo: etichetta l'APERTURA della barra", "serie": "orologio ET",
            "nan": {"tipo": "riscaldamento", "righe": 0}, **_v(1), "finestra": "-"}
    v["o_mod_et"] = {**base, "formula": "ora ET·60 + minuto (0-1439)", "riferimento": f"{DEFC}:206-213"}
    v["o_dow_et"] = {**base, "formula": "giorno della settimana ET (0 = lunedì, 6 = domenica sera)",
                     "riferimento": f"{DEFC}:210"}
    v["o_min_since_open"] = {**base, "formula": "minuti dalle 18:00 ET (apertura Globex)", "riferimento": f"{DEFC}:211"}
    for nome in eventi:
        base_e = {"famiglia": "eventi", "fonte": f"calendari di quadro_ricerca ({nome}), sha dal manifesto",
                  "frequenza": "evento", "serie": "calendario", "finestra": "tappo 10 080 minuti",
                  "nan": {"tipo": "riscaldamento", "righe": 0},
                  **_v(1, "stessa formula; le righe senza ora si tolgono e si contano (in DEF finivano in coda "
                          "all'ordinamento, senza effetto)"), "riferimento": f"{DEFC}:216-247"}
        v[f"o_to_next_{nome}"] = {**base_e, "formula": "minuti dalla chiusura della barra al prossimo evento "
                                                       "PROGRAMMATO (> chiusura)",
                                  "disponibile": "orari programmati noti in anticipo; il calendario è ricostruito "
                                                 "dopo i fatti: gli eventi annullati mancano (limite dichiarato)"}
        v[f"o_since_last_{nome}"] = {**base_e, "formula": "minuti dall'ultimo evento (programmato o no) con ora ≤ "
                                                          "chiusura della barra", "disponibile": DISP}
    return v


def voci_cot() -> dict[str, dict]:
    """COT netto/OI e variazione."""
    base = {"famiglia": "cot", "fonte": "CFTC futures-only (quadro_ricerca/dati_famiglie/cot), sha dal manifesto",
            "frequenza": "settimanale (posizioni del martedì)",
            "disponibile": "max(rilascio, disponibile_dal) + 1 minuto, entro la chiusura della barra",
            "finestra": "ultimo rapporto disponibile", "serie": "COT",
            **_v(2, "latenza di 1 minuto dopo la pubblicazione (D3, punto 5); ordinamento stabile per data del "
                    "rapporto"), "riferimento": f"{DEFC}:250-272"}
    return {"e_cot_net": {**base, "formula": "(long − short)/OI della categoria",
                          "nan": {"tipo": "prima_del_cot", "rapporti": 1}},
            "e_cot_dnet": {**base, "formula": "differenza fra due rapporti consecutivi in ordine di pubblicazione",
                           "nan": {"tipo": "prima_del_cot", "rapporti": 2}}}


def voci_incrociati(mercati: list[str], p) -> dict[str, dict]:
    """5 colonne per mercato incrociato."""
    v: dict[str, dict] = {}
    allineamento = ("ultima riga del mercato già esistente alla chiusura di t (barra vera: alla sua chiusura; minuto "
                    f"riempito: alla chiusura del suo buco), NaN se più vecchia di {int(p['tolleranza_min'])} minuti")
    for m in mercati:
        base = {"famiglia": "incrociati", "fonte": f"minuto dello step 1 di {m} (stessa finestra)",
                "frequenza": "1 minuto", "disponibile": allineamento, "riferimento": f"{DEFC}:331-356"}
        for n in p["rendimenti"]:
            n = int(n)
            v[f"x_r{n}_{m}"] = {**base, "formula": f"log close − log close di {n} righe prima, sulla griglia di {m}",
                                "finestra": f"{n} righe di {m}", "serie": R_TXT,
                                "nan": {"tipo": "incrociato", "mercato": m, "riscaldamento_del_mercato": n},
                                **_v(2, "allineamento sulla disponibilità: in DEF anche minuti riempiti di un buco "
                                        "ancora aperto (dato futuro del mercato incrociato)")}
        v[f"x_rv{int(p['rv_righe'])}_{m}"] = {
            **base, "formula": f"σ del log-rendimento di 1 minuto di {m}",
            "finestra": f"{int(p['rv_righe'])} righe, almeno {int(p['rv_min'])}", "serie": P_TXT,
            "nan": {"tipo": "incrociato", "mercato": m, "riscaldamento_del_mercato": int(p["rv_min"])},
            **_v(2, "serie P e allineamento sulla disponibilità")}
    return v


def gruppi(colonne: list[str], g) -> dict[str, list[str]]:
    """Gruppi di DEF (common.py:454-459) dalle liste della config: VOL, CLOCK, X, BASE, VO."""
    def membri(nodo) -> list[str]:
        nomi, pref = list(nodo["nomi"]), list(nodo["prefissi"])
        return [c for c in colonne if c in nomi or any(c.startswith(x) for x in pref)]
    vol, clock = membri(g["VOL"]), membri(g["CLOCK"])
    base = [c for c in colonne if c in list(g["BASE"]["nomi"])] + clock
    vo = vol + clock
    x = [c for c in colonne if c not in vol and c not in clock]
    return {"VOL": vol, "CLOCK": clock, "X": x, "BASE": base, "VO": vo}


# ------------------------------------------------------------------------------------------ NaN dichiarati
def nan_attesi(nome: str, voce: dict, valori: dict[str, np.ndarray], contesto: dict) -> np.ndarray:
    """Maschera dei NaN che la regola dichiarata della colonna prevede."""
    n = contesto["n"]
    regola = voce["nan"]
    tipo = regola["tipo"]
    if tipo == "riscaldamento":
        m = np.zeros(n, bool)
        m[:min(int(regola["righe"]), n)] = True
        return m
    if tipo == "rapporto":
        num, den = valori[regola["num"]], valori[regola["den"]]
        return np.isnan(num) | np.isnan(den) | (den == 0)
    if tipo == "volume_mediana":
        conto = s_((contesto["volume"] > 0).astype(np.float64)).rolling(int(regola["righe"]), min_periods=1).sum()
        return conto.to_numpy() < int(regola["minimo"])
    if tipo == "occorrenze":
        k = s_(np.ones(n)).groupby(contesto["chiave_orologio"]).cumsum().to_numpy() - 1   # occorrenze precedenti
        return k < int(regola["minimo"])
    if tipo == "prima_sessione":
        return contesto["sessione"] == contesto["sessione"][0]
    if tipo == "prima_del_cot":
        disp = contesto["cot_disponibile"]
        k = int(regola["rapporti"])
        if disp.size < k:
            return np.ones(n, bool)
        return contesto["chiusura"] < disp[k - 1]
    if tipo == "incrociato":
        ok, jj = contesto["incrociati"][regola["mercato"]]
        return ~ok | (jj < int(regola["riscaldamento_del_mercato"]))
    raise ValueError(f"{nome}: regola dei NaN sconosciuta {tipo}")
