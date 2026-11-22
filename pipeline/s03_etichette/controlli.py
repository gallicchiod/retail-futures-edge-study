"""3.3 Controllo e post-filtro delle etichette (errore duro se violato, verifica sui dati).

Per ogni cella calcolata:

1. **righe**: le righe di ``Esiti`` sono quelle a griglia (``famiglie.righe_griglia``), ordinate, tutte prima di ``esame_dal``;
2. **finestra**: ogni etichetta finita ha la finestra in avanti (``orizzonte`` minuti dopo la riga) esattamente di quei minuti,
   dello stesso contratto di ricerca, senza roll, **nella stessa sessione** (ricalcolo indipendente dai prezzi, non dalla
   funzione congelata): nessuna etichetta esce dalla sessione né attraversa un roll senza regola;
3. **NaN**: Q, M, RVF, TB sono NaN se e solo se la finestra non è valida o ``atr60`` non è finito > 0 (TB anche se il costo manca);
   V è finita solo se la finestra è valida e solo se una barriera è toccata; mai ±inf; valori nell'insieme dichiarato;
4. **copertura** (quota di righe di decisione con etichetta finita, per anno): errore duro per le etichette finali sotto la soglia
   della config, informazione per le altre celle;
5. **pieghe** (5 pieghe 2019-2023 della ricerca): classi della proiezione congelata in allenamento e prova, pieghe misurabili
   (almeno ``minimo_righe_per_classe`` righe per classe in prova); le finali devono avere ``minimo_pieghe_misurabili`` pieghe;
6. **embargo**: nessuna finestra di etichetta dell'allenamento arriva nella prova e la distanza tra l'inizio della prova e la
   fine dell'allenamento è quella dichiarata (``embargo_giorni``).

Il post-filtro non toglie righe: le righe senza etichetta valida restano NaN e gli stadi dopo usano ``isfinite``.
"""
from __future__ import annotations

import numpy as np

from pipeline.comune.config import ConfigError
from pipeline.s03_etichette.dati import NS_MIN, Contesto
from pipeline.s03_etichette.parametri import BLOCCO, Cella, Parametri
from pipeline.s03_etichette.congelato import misura_pieghe as RM
from pipeline.s03_etichette.congelato import famiglie as FA
from pipeline.s03_etichette.congelato import modello as MO
from pipeline.s03_etichette.congelato.esiti import Esiti
from pipeline.s03_etichette.congelato.famiglie import Cfg

NS_GIORNO = 86_400 * 10**9
INSIEMI = {"Q": (0.0, 1.0), "V": (-1.0, 1.0), "TB": (-1.0, 0.0, 1.0)}


class ControlloFallito(RuntimeError):
    """Una violazione dei controlli 3.3: lo stadio si ferma."""


def orizzonte(cella: Cella) -> int:
    """Minuti della finestra in avanti di una cella (``h`` oppure ``H``)."""
    return int(cella.par["h"] if "h" in cella.par else cella.par["H"])


def finestra_indipendente(ctx: Contesto, r: np.ndarray, h: int) -> np.ndarray:
    """True se le ``h`` righe dopo ``r`` coprono esattamente ``h`` minuti, stesso contratto, nessun roll in (r, r+h] e
    stessa sessione. Calcolo dai prezzi e dai tempi, senza le funzioni della ricerca."""
    P = ctx.D.M
    n = P.ts.size
    ok = (r >= 0) & (r + h < n)
    e = np.where(ok, r + h, 0)
    s = np.where(ok, r, 0)
    ok &= (P.ts[e] - P.ts[s]) == h * NS_MIN
    ok &= P.contratto[e] == P.contratto[s]
    cr = np.r_[0, np.cumsum(P.roll.astype(np.int64))]
    ok &= (cr[e + 1] - cr[s + 1]) == 0
    sess = ctx.sessione.astype("datetime64[D]").astype(np.int64)
    cambi = np.r_[0, np.cumsum(sess[1:] != sess[:-1])]
    ok &= cambi[e] == cambi[s]
    return ok


def _atr_valida(ctx: Contesto, r: np.ndarray) -> np.ndarray:
    a = ctx.D.atr60[r]
    return np.isfinite(a) & (a > 0)


def controlla_cella(p: Parametri, ctx: Contesto, cella: Cella, cfg: Cfg, E: Esiti, finale: bool) -> dict:
    """Esegue i controlli su una cella. Errore duro (``ControlloFallito``) per righe, finestra, NaN, valori ed embargo; per le
    etichette finali anche copertura e pieghe. Restituisce il rapporto della cella."""
    cn = p.sezione("controlli")
    pg = p.sezione("pieghe")
    errori: list[str] = []
    h = orizzonte(cella)
    r, y = E.riga, E.y
    # 1. righe
    attese = FA.righe_griglia(ctx)
    if not np.array_equal(r, attese):
        errori.append("righe di Esiti diverse da famiglie.righe_griglia")
    if r.size and int(ctx.ts[r].max()) >= ctx.esame_ns:
        errori.append("righe con istante >= esame_dal")
    # 2. finestra indipendente
    fin = np.isfinite(y)
    valida = finestra_indipendente(ctx, r, h)
    fuori = int((fin & ~valida).sum())
    if fuori:
        errori.append(f"{fuori} etichette finite con finestra non valida (esce dalla sessione, attraversa un roll o ha buchi)")
    # 3. NaN e valori
    atr_ok = _atr_valida(ctx, r)
    attesa = valida & atr_ok
    if cella.fam == "TB":
        attesa &= np.isfinite(ctx.D.costo[r])
    if cella.fam == "V":
        nan_senza_regola = 0
        if int((fin & ~attesa).sum()):
            errori.append("V: etichette finite dove la finestra o la scala non sono valide")
    else:
        nan_senza_regola = int((fin != attesa).sum())
        if nan_senza_regola:
            errori.append(f"{nan_senza_regola} righe dove 'etichetta finita' differisce da 'finestra valida e scala valida'")
    if np.isinf(y).any():
        errori.append("etichette infinite")
    if cella.fam in INSIEMI:
        ammessi = np.array(INSIEMI[cella.fam])
        if not np.isin(y[fin], ammessi).all():
            errori.append(f"valori fuori da {INSIEMI[cella.fam]}")
    else:
        if fin.any() and float(np.abs(y[fin]).max()) > float(cn["massimo_assoluto_continue"]):
            errori.append("valori continui oltre il massimo assoluto della config")
        if cella.fam == "M" and fin.any() and float(y[fin].min()) < 0:
            errori.append("M negativa")
    # 4. copertura
    anni = (ctx.ts[r].astype("datetime64[ns]").astype("datetime64[Y]").astype(int) + 1970)
    per_anno = {int(a): round(float(fin[anni == a].mean()), 4) for a in np.unique(anni)}
    copertura = float(fin.mean()) if fin.size else 0.0
    soglia = float(cn["copertura_minima"][cella.fam])
    if finale and copertura < soglia:
        errori.append(f"copertura {copertura:.4f} sotto la soglia {soglia} (etichetta finale)")
    # 5. pieghe e classi
    blocco = BLOCCO[cella.fam]
    ts_r = ctx.ts[r]
    pieghe, misurabili = [], 0
    embargo_ns = int(pg["embargo_giorni"]) * NS_GIORNO
    minimo = int(pg["minimo_righe_per_classe"])
    for f, anno in enumerate(pg["anni_valutazione"], start=1):
        t0, t1, s0, s1 = MO.limiti(f)
        if s0 - t1 != embargo_ns:
            errori.append(f"piega {anno}: distanza allenamento-prova {(s0 - t1) / NS_GIORNO} giorni, dichiarati "
                          f"{pg['embargo_giorni']}")
        itr = np.flatnonzero((ts_r >= t0) & (ts_r < t1) & fin)
        ite = np.flatnonzero((ts_r >= s0) & (ts_r < s1))
        # 6. embargo: nessuna finestra d'allenamento arriva nella prova
        if itr.size:
            fine_finestra = ctx.ts[np.minimum(r[itr] + h, ctx.D.n - 1)]
            distanza = s0 - int(fine_finestra.max())
            if distanza < embargo_ns - h * NS_MIN:
                errori.append(f"piega {anno}: la finestra di un'etichetta d'allenamento finisce {distanza / NS_GIORNO:.3f} "
                              "giorni prima della prova (embargo non rispettato)")
        med = float(np.median(y[itr])) if itr.size else float("nan")
        p_zero = np.zeros((ite.size, 3)) if cfg.tipo == "O" else np.zeros(ite.size)
        sel, lab, sc = RM.proiezione(blocco, cfg, y[ite], p_zero, med)
        ok = sel & np.isfinite(sc)
        n1, n0 = int((lab[ok] == 1).sum()), int((lab[ok] == 0).sum())
        mis = bool(itr.size >= 10 and n1 >= minimo and n0 >= minimo and ite.size >= int(cn["righe_minime_per_piega"]))
        misurabili += int(mis)
        pieghe.append({"piega": int(anno), "n_allenamento": int(itr.size), "n_prova": int(ite.size), "classe1_prova": n1,
                       "classe0_prova": n0, "quota_classe1_prova": round(n1 / (n1 + n0), 4) if n1 + n0 else None,
                       "misurabile": mis})
    minimo_pieghe = int(pg["minimo_pieghe_misurabili"])
    if finale and misurabili < minimo_pieghe:
        errori.append(f"{misurabili} pieghe misurabili su {len(pieghe)}, servono {minimo_pieghe} (etichetta finale)")
    if errori:
        raise ControlloFallito(f"{ctx.nome} {cella.nome}: " + "; ".join(errori))
    return {"cella": cella.nome, "finale": bool(finale), "righe": int(r.size), "righe_valide": int(fin.sum()),
            "copertura": round(copertura, 4), "copertura_per_anno": per_anno, "nan_senza_regola": nan_senza_regola,
            "pieghe": pieghe, "pieghe_misurabili": misurabili, "orizzonte_minuti": h, "passa": True}
