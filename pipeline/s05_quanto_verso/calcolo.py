"""5.3 Calcolo dello Stadio 5 su un mondo: una piega alla volta, con le stesse funzioni congelate della ricerca (``congelato/``) e le stesse sequenze dell'unità ``d2`` e
``quanto`` dello sweep (``research/s05_quanto_verso/sw_lavori.py``): base-verso al livello di riferimento (completo), d2 al livello della corsa (OvR-isotonica o temperatura,
parametri del calibratore, soglie ``s``, SHAP per classe, misure di prova), quanto M59 con i tre quantili alla cella scelta.

Le funzioni qui sotto elencate per prime (``blocchi_mondo``, ``applica_nodi_classi``, ``nodi_calibratore_classi``, ``copertura_s20``, ``_riassunto_tempi``, ``_selezione``,
``misure_d2``, ``misure_quanto``) sono copiate byte per byte da ``sw_lavori.py`` (classe F, nessun file toccato; un test confronta i nodi AST con gli originali). Le funzioni
lavorano su array: nessuna lettura di file qui; la scrittura sta in ``uscite.py``. Ogni piega è indipendente e deterministica (``random_state`` 42, un thread): ``lavora_piega`` è la
funzione che gira nei processi di ``stadio.esegui``."""
from __future__ import annotations

import time
from types import SimpleNamespace

import numpy as np

from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.comune import thread as TH
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s05_quanto_verso.congelato import costanti as BC
from pipeline.s05_quanto_verso.congelato import griglia as SG
from pipeline.s05_quanto_verso.congelato import misure as MI
from pipeline.s05_quanto_verso.congelato import quanto as BU
from pipeline.s05_quanto_verso.congelato import tabelle as TB
from pipeline.s05_quanto_verso.congelato import verso as BV
from pipeline.s05_quanto_verso.uscite import NOME_BASE, NOME_D2, NOME_QUANTO


def blocchi_mondo(mondo: "CA.Mondo", rp_q: "CA.RighePiega") -> np.ndarray:
    """``blocco_interno`` come ``C1.parquet``: 1-5 sull'allenamento, 0 sulla prova, -1 altrove (i blocchi dipendono solo dalle sessioni dell'allenamento)."""
    blocco = np.full(mondo.n, -1, np.int8)
    for b, idx in enumerate(rp_q.blocchi):
        blocco[idx] = b + 1
    blocco[rp_q.test_tutte] = 0
    return blocco


def applica_nodi_classi(nodi: dict, S: np.ndarray) -> np.ndarray:
    """Le ``p_*`` di d2 dalle ``s_*`` e dai parametri del calibratore (OvR-isotonica: interpolazione lineare sui nodi + normalizzazione; temperatura: softmax di log(s)/T)."""
    if nodi["tipo"] == "ovr_isotonica":
        R = np.stack([np.interp(S[:, k], np.array(nodi["X_thresholds"][k]), np.array(nodi["y_thresholds"][k])) for k in range(3)], axis=1)
        s = R.sum(axis=1, keepdims=True)
        return np.where(s > 0, R / np.where(s > 0, s, 1.0), 1.0 / 3.0)
    if nodi["tipo"] == "temperatura":
        z = np.log(np.clip(S, 1e-12, 1.0)) / nodi["T"]
        z = z - z.max(axis=1, keepdims=True)
        e = np.exp(z)
        return e / e.sum(axis=1, keepdims=True)
    raise BC.Bloccata(f"calibratore a tre classi {nodi['tipo']}: i parametri non sono definiti per questa variante")


def nodi_calibratore_classi(cl: dict, y3: np.ndarray, rp3: "CA.RighePiega") -> dict:
    """Parametri del calibratore a tre classi rifatti dalle stesse ``s_*`` OOF e dalle stesse etichette che ``calibra3`` ha visto (stesse righe e stessa regola): nodi dell'isotonica
    per classe o ``T``. Verifica che applicati alle ``s_*`` di tutte le righe diano le ``p_*`` salvate (``errore_max``)."""
    from sklearn.isotonic import IsotonicRegression
    tipo = cl["calibrazione"]["tipo"]
    P, y = cl["p_raw"][rp3.train], y3[rp3.train]
    ok = np.isfinite(P).all(axis=1) & np.isfinite(y)
    P, y = P[ok], y[ok].astype(int)
    if tipo == "ovr_isotonica":
        iso = [IsotonicRegression(out_of_bounds="clip").fit(P[:, k], (y == k).astype(float)) for k in range(3)]
        nodi = {"tipo": tipo, "X_thresholds": [[float(v) for v in m.X_thresholds_] for m in iso], "y_thresholds": [[float(v) for v in m.y_thresholds_] for m in iso]}
    elif tipo == "temperatura":
        nodi = {"tipo": tipo, "T": float(cl["calibrazione"]["parametri"]["T"])}
    else:
        raise BC.Bloccata(f"calibratore a tre classi {tipo}: nessun parametro")
    S, Pc = cl["p_raw"], cl["p_cal"]
    r = np.isfinite(S).all(axis=1) & np.isfinite(Pc).all(axis=1)
    err = float(np.max(np.abs(applica_nodi_classi(nodi, S[r]) - Pc[r]))) if r.any() else float("nan")
    return {**nodi, "righe_calibrazione": int(y.size), "errore_max_p": err}


def copertura_s20(mondo: "CA.Mondo", yv: np.ndarray, c1: dict, q80: float, rp: "CA.RighePiega") -> dict:
    """S20 = righe di prova con ``p_cal(Q)`` di C1 >= q80 (soglia della validazione interna, ``soglie.json``): quota senza etichetta V (avviso del piano B 9 corretto dalla decisione 50)."""
    te = rp.test_tutte
    p = c1["p_cal"][te]
    s20 = te[np.isfinite(p) & (p >= q80)]
    senza = int((~np.isfinite(yv[s20])).sum())
    return {"righe_S20": int(s20.size), "S20_senza_V": senza, "quota_S20_senza_V": float(senza / s20.size) if s20.size else float("nan"),
            "righe_prova": int(te.size), "righe_prova_con_V": int(np.isfinite(yv[te]).sum())}


def _riassunto_tempi(tempi: dict) -> dict:
    return {k: {"n": len(v), "somma_s": float(np.sum(v))} for k, v in tempi.items()}


def _selezione(sc: "CA.Scelta", livello: str) -> dict:
    """Cella scelta, rango, tutte le metriche di validazione nell'ordine della griglia (primo passo) e del passo 2 (celle e metriche)."""
    n1 = len(SG.celle(livello))
    return {"par": {k: (float(v) if isinstance(v, float) else v) for k, v in sc.par.items()}, "indice": int(sc.indice), "rango": int(sc.rango), "n_celle_passo1": n1,
            "n_celle_passo2": len(sc.celle) - n1, "valori_passo1": sc.valori[:n1], "celle_passo2": [{k: (float(v) if isinstance(v, float) else v) for k, v in c.items()} for c in sc.celle[n1:]],
            "valori_passo2": sc.valori[n1:], "celle_passo1": [SG.nome(c) for c in sc.celle[:n1]]}


def misure_d2(m5: "BI.Mondo5", rp3: "CA.RighePiega", y3: np.ndarray, cl: dict, y_v_bin: np.ndarray, base: dict) -> dict:
    """Misure di prova di una piega: AUC di ``p_up_cond`` (e sulle ``s_*`` grezze) sulle righe di V, ``Delta_v`` contro la base-verso, log-loss di prova, ECE e pendenza di ``p_sale``
    contro ``1{V = +1 e Q = 1}``, ECE per classe, copertura di d2."""
    mondo = m5.m
    p, s = cl["p_cal"], cl["p_raw"]
    te = rp3.test[np.isfinite(y_v_bin[rp3.test])]
    pc, sc_ = BV.p_sale_condizionata(p), BV.p_sale_condizionata(s)
    ok = te[np.isfinite(pc[te])]
    out = {"righe_V_prova": int(te.size), "righe_V_valide": int(ok.size), "righe_prova_con_y3": int(rp3.test.size), "righe_prova_tutte": int(rp3.test_tutte.size),
           "copertura_d2": float(np.isfinite(y3[rp3.test_tutte]).mean())}
    if ok.size > 30 and np.unique(y_v_bin[ok]).size == 2:
        out["auc_p_up_cond"] = float(auc_w(y_v_bin[ok], pc[ok]))
        out["auc_s_up_cond_grezze"] = float(auc_w(y_v_bin[ok], sc_[ok])) if np.isfinite(sc_[ok]).all() else float("nan")
        out["auc_base"] = float(auc_w(y_v_bin[ok], base["score"][ok]))
        out["delta_v"] = out["auc_p_up_cond"] - out["auc_base"]
    from sklearn.metrics import log_loss
    t = rp3.test[np.isfinite(p[rp3.test]).all(axis=1)]
    out["logloss_prova"] = float(log_loss(y3[t].astype(int), p[t], labels=[0, 1, 2])) if t.size else float("nan")
    out["logloss_prova_grezze"] = float(log_loss(y3[t].astype(int), s[t], labels=[0, 1, 2])) if t.size and np.isfinite(s[t]).all() else float("nan")
    r = rp3.test_tutte[np.isfinite(y3[rp3.test_tutte])]
    out["ece_classi"] = MI.ece_classi(np.stack([p[r, 0], p[r, 1], p[r, 2]], axis=1), y3[r])
    righe_q = rp3.test_tutte[np.isfinite(mondo.yq[rp3.test_tutte])]
    sale_molto = np.where(np.isfinite(mondo.yq[righe_q]), ((m5.yv[righe_q] == 1) & (mondo.yq[righe_q] == 1)).astype(float), np.nan)
    oks = np.isfinite(p[righe_q, 2]) & np.isfinite(sale_molto)
    out["sale_contro_sale_molto"] = MI.calibrazione(p[righe_q, 2][oks], sale_molto[oks])
    return out


def misure_quanto(mondo: "CA.Mondo", rpm: "CA.RighePiega", q: dict, qq: dict) -> dict:
    """R2 di prova (rispetto alla media dell'allenamento), Spearman, Mincer-Zarnowitz con IC a blocchi, pinball 0,5, copertura di [q10, q90] e quantili incrociati."""
    te = rpm.test
    y = mondo.ym[te]
    out = MI.misure_quanto(y, q["yhat"][te], q["ybar_train"], MI.giorni_di(mondo.ts[te]))
    pos = np.searchsorted(rpm.test_tutte, te)
    qv = qq["q"][pos]
    out["pinball_050"] = MI.pinball(y, qv[:, 1], 0.5)
    out["copertura_q10_q90"] = float(np.mean((y >= qv[:, 0]) & (y <= qv[:, 2])))
    out["righe_incrociate_quantili"] = int(qq["righe_incrociate"])
    return out


# ------------------------------------------------------------------------------------------------ nuovo codice dell'integrazione
COLS59 = np.arange(BC.N_BASE_RICCA)
COLS132 = np.arange(BC.N_COLONNE)


def picco_mb() -> float:
    """Picco di memoria residente del processo (MB), da ``VmHWM`` di ``/proc/self/status``: ``ru_maxrss`` di un processo avviato da un altro eredita il picco del padre (misurato
    l'08/11/2026: cinque lavori davano tutti il picco del processo principale), ``VmHWM`` riparte da zero a ogni ``exec``. Errore duro se il file non c'e' (solo Linux)."""
    try:
        with open("/proc/self/status", encoding="utf-8") as f:
            riga = next(r for r in f if r.startswith("VmHWM:"))
    except (OSError, StopIteration) as e:
        raise BC.Bloccata(f"picco di memoria non leggibile da /proc/self/status ({e})") from e
    return int(riga.split()[1]) / 1024.0


class PiegaNonMisurabile(BC.Bloccata):
    """K5: una classe con meno di 30 righe nell'allenamento o nella prova, o una sola classe (verso a tre classi, base-verso)."""


def calcola_verso(m5, f: int, livello: str, livello_base: str, par_d2: dict | None = None, par_base: dict | None = None) -> dict:
    """Base-verso (riferimento fisso, ``livello_base``) e d2 (``livello``) per una piega, con la sequenza di ``sw_lavori.lavoro_d2``. ``par_d2`` e ``par_base`` fissano la cella
    (rilancio ristretto di 5v: nessuna ricerca nella griglia, ``selezione`` None). ``m5``: ``dati.Mondo5`` con le 132 colonne."""
    mondo = m5.m
    if mondo.X.shape[1] != BC.N_COLONNE:
        raise BC.Bloccata(f"{mondo.nome}: il mondo del verso ha {mondo.X.shape[1]} colonne, attese {BC.N_COLONNE}")
    anno = BC.ANNO_FOLD[f]
    tempi: dict = {}
    rp_q = CA.righe_piega(mondo, f, mondo.yq)
    blocco = blocchi_mondo(mondo, rp_q)
    y = m5.etichetta()
    rp = CA.righe_piega(mondo, f, y)
    mis = CA.misurabilita(y, rp)
    y3 = BV.codifica3(m5.etichetta_d2())
    rp3 = CA.righe_piega(mondo, f, y3)
    m3 = CA.misurabilita(np.where(np.isfinite(y3), (y3 == 2).astype(float), np.nan), rp3)
    if not (mis["misurabile"] and m3["misurabile"]):
        raise PiegaNonMisurabile(f"{mondo.nome} piega {anno}: K5, una classe sotto 30 righe o una sola classe (V {mis}, d2 {m3})")
    base = BV.binario(mondo, y, rp, COLS59, livello_base, par=par_base, tempi=tempi, chiave="fit_base")
    cl = BV.classi(mondo, y3, rp3, COLS132, livello, par=par_d2, tempi=tempi)
    nodi = nodi_calibratore_classi(cl, y3, rp3)
    soglie = {NOME_D2: TB.soglie_s(SimpleNamespace(f=f, rp=rp_q), mondo, cl["p_cal"], d2=True)}
    sel = None
    if par_d2 is None and par_base is None:
        sel = {NOME_D2: {**_selezione(cl["sc"], livello), "righe_allenamento": int(rp3.train.size), "misurabilita": m3,
                         "righe_escluse_q1_v_nan": int(((mondo.yq == 1) & ~np.isfinite(m5.yv))[rp3.tutte_train].sum()), "blocchi": CA.date_blocchi(mondo, rp3)},
               NOME_BASE: {"par": base["par"], "indice": base["indice"], "rango": base["rango"], "auc_val_celle": base["valori"], "misurabilita": mis}}
    return {"anno": anno, "f": f, "y": y, "y3": y3, "rp": rp, "rp3": rp3, "rp_q": rp_q, "blocco": blocco, "base": base, "cl": cl, "nodi": nodi, "soglie": soglie, "selezione": sel,
            "tempi": tempi, "misurabilita": {"V": mis, "d2": m3}}


def calcola_quanto(m5, f: int, livello: str, par: dict | None = None) -> dict:
    """Quanto M59 per una piega, con la sequenza di ``sw_lavori.lavoro_quanto``: quadratico alla griglia del livello (salvo ``par``) sulle 59 colonne, tre quantili alla cella."""
    mondo = m5.m
    anno = BC.ANNO_FOLD[f]
    tempi: dict = {}
    rp_q = CA.righe_piega(mondo, f, mondo.yq)
    blocco = blocchi_mondo(mondo, rp_q)
    rpm = CA.righe_piega(mondo, f, mondo.ym)
    q = BU.quadratico(mondo, mondo.ym, rpm, COLS59, livello, par=par, tempi=tempi)
    qq = BU.quantili(mondo, mondo.ym, rpm, COLS59, q["par"], tempi)
    return {"anno": anno, "f": f, "rpm": rpm, "blocco": blocco, "q": q, "qq": qq, "tempi": tempi}


def lavora_piega(args: dict) -> dict:
    """Una piega intera di un mercato, scritta in ``args['cartella']``: verso (se il mercato lo ha) e quanto, con le tabelle e i JSON dello schema. Gira in un processo a un
    thread (``comune.thread.un_thread``); restituisce solo un riassunto piccolo (celle, misure, tempi) perché i modelli restano nel processo. ``args``: ``mondo5``, ``c1``, ``f``, ``livello``,
    ``livello_base``, ``cartella``."""
    from pipeline.s05_quanto_verso import uscite as US
    TH.un_thread()
    t0, c0 = time.perf_counter(), time.process_time()
    m5, f, liv, liv_base, cart = args["mondo5"], args["f"], args["livello"], args["livello_base"], args["cartella"]
    mondo = m5.m
    anno = BC.ANNO_FOLD[f]
    ris: dict = {"anno": anno, "f": f}
    selezione: dict = {}
    shap: dict = {}
    calibratori: dict = {}
    misure: dict = {}
    tempi: dict = {}
    if m5.yv is not None:
        v = calcola_verso(m5, f, liv, liv_base)
        US.scrivi_tabella(US.tabella_v_d2(mondo, v["rp3"], v["y3"], m5.yv, v["cl"], v["blocco"], f), cart / "V_d2.parquet")
        US.scrivi_tabella(US.tabella_v_base(mondo, v["rp"], v["y"], v["base"], v["blocco"], f), cart / "V_base.parquet")
        US.scrivi_json_nativo({NOME_D2: v["soglie"][NOME_D2]}, cart / "soglie_s.json")
        calibratori[NOME_D2] = {**v["cl"]["calibrazione"], "parametri": v["nodi"]}
        calibratori[NOME_BASE] = {**v["base"]["calibrazione"], "parametri": CA.parametri_calibratore(v["base"]["calibratore"])}
        selezione.update(v["selezione"])
        shap[NOME_D2] = BV.shap_controllo(mondo, v["rp3"], v["cl"]["modello"], COLS132, v["tempi"], chiave=f"shap_{liv}")
        misure[NOME_D2] = misure_d2(m5, v["rp3"], v["y3"], v["cl"], v["y"], v["base"])
        c1 = args["c1"]
        misure["S20"] = copertura_s20(mondo, m5.yv, {"p_cal": c1["p_cal"]}, c1["q80"], v["rp_q"])
        ris.update(cella_d2=v["cl"]["indice"], rango_d2=v["cl"]["rango"], par_d2=v["cl"]["par"], calibratore_d2=v["cl"]["calibrazione"]["tipo"], cella_base=v["base"]["indice"],
                   calibratore_base=v["base"]["calibrazione"]["tipo"], errore_max_nodi=v["nodi"]["errore_max_p"], righe_allenamento_d2=int(v["rp3"].train.size))
        tempi.update(v["tempi"])
        del v
    quanto = calcola_quanto(m5, f, liv)
    q, qq, rpm = quanto["q"], quanto["qq"], quanto["rpm"]
    US.scrivi_tabella(US.tabella_quanto(mondo, rpm, q, qq, quanto["blocco"], f), cart / "quanto.parquet")
    calibratori[NOME_QUANTO] = {"tipo": "nessuno"}
    selezione[NOME_QUANTO] = {**_selezione(q["sc"], liv), "ybar_train": q["ybar_train"], "righe_allenamento": int(rpm.train.size)}
    shap[NOME_QUANTO] = BV.shap_controllo(mondo, rpm, q["modello"], COLS59, quanto["tempi"], chiave=f"shap_m_{liv}")
    misure[NOME_QUANTO] = misure_quanto(mondo, rpm, q, qq)
    ris.update(cella_quanto=q["indice"], rango_quanto=q["rango"], par_quanto=q["par"], righe_incrociate_quantili=int(qq["righe_incrociate"]))
    for k, w in quanto["tempi"].items():
        tempi.setdefault(k, []).extend(w)
    US.scrivi_json_nativo(calibratori, cart / "calibratori.json")
    US.scrivi_json_nativo(selezione, cart / "selezione.json")
    US.scrivi_json_nativo(shap, cart / "shap_top.json")
    ris.update(misure=misure, tempi=_riassunto_tempi(tempi), durata_s=round(time.perf_counter() - t0, 1), cpu_s=round(time.process_time() - c0, 1),
               picco_mb=round(picco_mb()))
    return ris


def esegui_in_processi(funzione, lavori: list[dict], processi: int) -> list:
    """I ``lavori`` (uno per piega) in ``processi`` processi ``spawn`` a un thread, risultati nell'ordine dei lavori; con un solo processo (o un solo lavoro) in questo processo. Ogni piega
    è indipendente e deterministica: il risultato non dipende dal numero di processi. Un errore in un lavoro è un errore dell'insieme (nessun ripiego)."""
    if processi <= 1 or len(lavori) <= 1:
        return [funzione(lav) for lav in lavori]
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=min(processi, len(lavori)), mp_context=mp.get_context("spawn")) as ex:
        return list(ex.map(funzione, lavori))
