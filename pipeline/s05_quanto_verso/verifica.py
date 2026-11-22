"""Stadio 5v: verifica del quanto e del verso (come 4v per il quando). Scrive ``verifica.json`` accanto alle uscite dello Stadio 5.

1. **Schema e manifest**: colonne, tipi e chiave di ogni tabella; sha256 dei file uguale al manifest; livello, config dello stadio, dello Stadio 4 e dello Stadio 3 e versioni delle
   librerie uguali a quelli attuali; nessun istante dell'esame.
2. **Rilancio identico ristretto**: per ogni piega, OOF, finale, calibrazione, soglie, misure e tabelle della **cella scelta** (non l'intera griglia: la riproducibilità della griglia
   è provata dal punto 5; deviazione da 4v dichiarata per il costo: la griglia esteso di d2 vale ore per piega), stesso codice, un thread, uguali al bit alle uscite.
3. **Prova dello spostamento**: tagliando i minuti a un istante T (e i partner), le 32 colonne nuove della base e (MNQ, MGC) le 4 pivot dello zigzag delle righe prima di T sono uguali a
   quelle calcolate sull'intera serie (il futuro dopo T non entra). Le altre 27 colonne della base sono colonne dei file degli stadi 2 e 1.4, verificate dalle loro verifiche.
4. **Controllo negativo con una colonna con segno che guarda avanti** ``z = (lc[t+30] - lc[t]) / a1``: (a) la prova dei tagli DEVE scoprirla; (b) in d2 a cella A nella piega 3 (2021)
   l'AUC di P(sale | non niente) sulle righe di V DEVE salire di almeno la soglia e la stessa colonna mescolata fra le righe NON deve farla variare di metà soglia; (c) nel quanto a
   cella A, ``|z|`` DEVE alzare l'R2 di prova della soglia e mescolata no. Se la prova è cieca la verifica non passa.
5. **Al bit con lo sweep di ricerca** (``verifica5.ricerca`` in config) per il livello della corsa: tabelle al bit, selezione (tutte le metriche di validazione a 1e-12, cella, rango),
   soglie, calibratori e parametri, SHAP e misure entro la tolleranza relativa; ``RiferimentoMancante`` se la cartella dello sweep non c'è nelle uscite ufficiali.
6. **Sincronizzazione**: h = 30 per Q, V e M dalla config sigillata; righe di decisione e blocchi uguali a C1 (controllo duro già nella costruzione del mondo); colonna a1 = atr60_pct.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pyarrow.parquet as pq

from pipeline.comune.config import RADICE_REPO, ConfigError, sha256_file
from pipeline.comune.manifesto import scrivi_json
from pipeline.comune.riferimento import controlla_riferimento
from pipeline.comune.taglio import taglio_ns
from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.s01_dati.prep.piantato import Prezzi
from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s04_quando import verifica as V4
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import costanti as C4
from pipeline.comune import thread as TH
from pipeline.s05_quanto_verso import calcolo as CL
from pipeline.s05_quanto_verso import dati as DA
from pipeline.s05_quanto_verso import schema as SC
from pipeline.s05_quanto_verso import uscite as US
from pipeline.s05_quanto_verso.congelato import costanti as BC
from pipeline.s05_quanto_verso.congelato import ingressi as BI
from pipeline.s05_quanto_verso.congelato import quanto as BU
from pipeline.s05_quanto_verso.congelato import verso as BV
from pipeline.s05_quanto_verso.parametri import Parametri5, parametri
from pipeline.s05_quanto_verso.stadio import controlla_costi, versioni_modelli

NOME_Z = "z_con_segno_che_guarda_avanti"


class RiferimentoMancante(ConfigError):
    """Lo sweep di ricerca contro cui si verifica al bit manca (obbligatorio per i livelli ufficiali nelle uscite ufficiali)."""


# ------------------------------------------------------------------------------------------------ confronti
def uguali_json(a, b, tol: float | None = None) -> bool:
    """JSON uguali (dopo la conversione a Python puro); con ``tol`` i numeri si confrontano entro la tolleranza assoluta (1e-12 per gli scalari di selezione, 1e-9 per le misure)."""
    a, b = json.loads(json.dumps(US.nativo(a))), json.loads(json.dumps(US.nativo(b)))
    return _uguali(a, b, tol)


def _uguali(a, b, tol: float | None) -> bool:
    if tol is None:
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_uguali(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_uguali(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    return a == b


def _leggi(percorso: Path):
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{percorso}: file illeggibile ({e})") from e


# ------------------------------------------------------------------------------------------------ 3. prova dello spostamento
def tronca_contesto(ctx, n: int):
    """Il contesto dello zigzag con le sole prime ``n`` righe a minuto: il futuro dopo il taglio non esiste."""
    D, P = ctx.D, ctx.D.M
    P2 = Prezzi(*(getattr(P, k)[:n].copy() for k in ("ts", "contratto", "roll", "lo", "lh", "ll", "lc")))
    D2 = dataclasses.replace(D, M=P2, atr60=D.atr60[:n].copy(), atr1d=D.atr1d[:n].copy(), costo=D.costo[:n].copy(), sessione=D.sessione[:n].copy(), riempito=D.riempito[:n].copy())
    return SimpleNamespace(D=D2)


def segno_avanti(lc: np.ndarray, a1: np.ndarray, minuti: int = 30) -> np.ndarray:
    """Colonna con segno che guarda avanti: ``(lc[t + minuti] - lc[t]) / a1`` (NaN alla fine della serie e dove la scala non è positiva)."""
    out = np.full(lc.size, np.nan)
    out[:-minuti] = lc[minuti:] - lc[:-minuti]
    with np.errstate(all="ignore"):
        return np.where(a1 > 0, out / a1, np.nan)


def prova_spostamento_5v(c: DA.Costruito5, mercato: str, p5: Parametri5, tagli: list[str]) -> dict:
    """Le 32 colonne nuove della base e (MNQ, MGC) le 4 pivot calcolate sui minuti fino a T sono uguali, nelle righe prima di T, a quelle dell'intera serie; la colonna con segno che
    guarda avanti DEVE essere scoperta a ogni taglio."""
    t = p5.target()
    inp = c.inp
    out = {"base_32": V4.prova_spostamento(inp, mercato, t.h, t.k_q, tagli, c.nuove), "tagli": []}
    piena = segno_avanti(inp.lc_r, inp.atr60 / np.sqrt(60.0))
    righe = c.mondo.m.riga
    piv_pieno = BI.pivot_da_contesto(c.ctx, righe, t.zigzag_x) if p5.con_verso(mercato) else None
    for tg in tagli:
        n = int(np.searchsorted(inp.ts, taglio_ns(tg)))
        if not 0 < n < inp.ts.size:
            raise ConfigError(f"taglio {tg}: fuori dai minuti letti")
        rt = righe[righe < n]
        voce = {"taglio": tg, "righe_confrontate": int(rt.size)}
        if piv_pieno is not None:
            piv_t = BI.pivot_da_contesto(tronca_contesto(c.ctx, n), rt, t.zigzag_x)
            voce["pivot_uguali"] = bool(np.array_equal(piv_t, piv_pieno[:rt.size], equal_nan=True))
        corta = segno_avanti(inp.lc_r[:n], inp.atr60[:n] / np.sqrt(60.0))
        voce["colonna_con_segno_scoperta"] = bool(not np.array_equal(corta, piena[:n], equal_nan=True))
        out["tagli"].append(voce)
    out["passa"] = bool(out["base_32"]["passa"] and all(v.get("pivot_uguali", True) and v["colonna_con_segno_scoperta"] for v in out["tagli"]))
    return out


# ------------------------------------------------------------------------------------------------ 4. controllo negativo nei modelli
def con_colonna(m5: DA.Mondo5, z: np.ndarray) -> DA.Mondo5:
    """Il mondo con una colonna in più in ultima posizione."""
    m = dataclasses.replace(m5.m, X=np.ascontiguousarray(np.c_[m5.m.X, z.astype(np.float32)]).astype(np.float32), colonne=list(m5.m.colonne) + [NOME_Z])
    return dataclasses.replace(m5, m=m)


def auc_d2(m5: DA.Mondo5, f: int, cols: np.ndarray, livello: str = "rapido") -> float:
    """d2 a cella A: AUC di P(sale | non niente) sulle righe di V della prova."""
    mondo = m5.m
    y3 = BV.codifica3(m5.etichetta_d2())
    rp3 = CA.righe_piega(mondo, f, y3)
    cl = BV.classi(mondo, y3, rp3, cols, livello)
    yv = m5.etichetta()
    te = rp3.test[np.isfinite(yv[rp3.test])]
    return float(auc_w(yv[te], BV.p_sale_condizionata(cl["p_cal"])[te]))


def r2_quanto(m5: DA.Mondo5, f: int, extra: np.ndarray | None) -> float:
    """Quanto a cella A sulle 59 colonne (più una colonna ``extra``): R2 di prova rispetto alla media dell'allenamento."""
    m = m5.m
    n59 = BC.N_BASE_RICCA
    rpm = CA.righe_piega(m, f, m.ym)
    X = m.X[:, :n59] if extra is None else np.c_[m.X[:, :n59], extra.astype(np.float32)]
    mm = dataclasses.replace(m, X=np.ascontiguousarray(X).astype(np.float32), colonne=list(m.colonne[:n59]) + ([] if extra is None else [NOME_Z]))
    q = BU.quadratico(mm, m.ym, rpm, np.arange(X.shape[1]), "rapido", con_oof=False)
    return float(G.r2(m.ym[rpm.test], q["yhat"][rpm.test], q["ybar_train"]))


def controllo_negativo_modelli(m5: DA.Mondo5, z_righe: np.ndarray, f: int, soglia_auc: float, soglia_r2: float, seme: int) -> dict:
    """d2 a cella A (132 colonne + la colonna con segno, solo i mercati con verso): l'AUC DEVE salire di >= ``soglia_auc`` e, con la colonna mescolata fra le righe, variare di meno di
    metà soglia; quanto a cella A (59 colonne + ``|z|``): R2 di prova +>= ``soglia_r2`` e mescolata no (metà soglia)."""
    fin = np.isfinite(z_righe)
    mesc = z_righe.copy()
    mesc[fin] = np.random.default_rng(seme).permutation(z_righe[fin])
    out: dict = {"piega": BC.ANNO_FOLD[f]}
    ok = True
    if m5.yv is not None:
        cols = np.arange(BC.N_COLONNE + 1)
        base = auc_d2(m5, f, np.arange(BC.N_COLONNE))
        con = auc_d2(con_colonna(m5, z_righe), f, cols)
        mes = auc_d2(con_colonna(m5, mesc), f, cols)
        d2 = {"auc_base": base, "auc_con_colonna": con, "auc_mescolata": mes, "salita": con - base, "variazione_mescolata": mes - base, "soglia": soglia_auc,
              "passa": bool(con - base >= soglia_auc and abs(mes - base) < soglia_auc / 2)}
        out["d2"] = d2
        ok = ok and d2["passa"]
    rb, rc, rm = r2_quanto(m5, f, None), r2_quanto(m5, f, np.abs(z_righe)), r2_quanto(m5, f, np.abs(mesc))
    quanto = {"r2_base": rb, "r2_con_colonna": rc, "r2_mescolata": rm, "salita": rc - rb, "variazione_mescolata": rm - rb, "soglia": soglia_r2,
              "passa": bool(rc - rb >= soglia_r2 and abs(rm - rb) < soglia_r2 / 2)}
    out["quanto"] = quanto
    out["passa"] = bool(ok and quanto["passa"])
    return out


# ------------------------------------------------------------------------------------------------ 2. rilancio identico ristretto
def rilancia_piega(args: dict) -> dict:
    """Una piega ricalcolata alla cella scelta (letta da ``selezione.json``), tabelle e JSON confrontati al bit con quelli scritti dallo stadio. Gira nei processi di ``rilancio_identico``."""
    TH.un_thread()
    m5, f, liv, lb, cart, c1 = args["mondo5"], args["f"], args["livello"], args["livello_base"], args["cartella"], args["c1"]
    mondo = m5.m
    anno = BC.ANNO_FOLD[f]
    sel = _leggi(cart / "selezione.json")
    misure_salvate = args["misure_salvate"]
    diverse: list[str] = []

    def tabella(nome: str, tab) -> None:
        d = V4.tabelle_uguali(tab, pq.read_table(cart / nome))
        if d:
            diverse.append(f"{nome}: {d}")

    def json_uguale(nome: str, atteso, chiave: str | None = None) -> None:
        salvato = _leggi(cart / nome)
        if not uguali_json(atteso, salvato if chiave is None else salvato[chiave]):
            diverse.append(nome)
    misure: dict = {}
    if m5.yv is not None:
        v = CL.calcola_verso(m5, f, liv, lb, par_d2=sel["V_d2"]["par"], par_base=sel["V_base"]["par"])
        v["cl"]["indice"], v["base"]["indice"] = sel["V_d2"]["indice"], sel["V_base"]["indice"]
        tabella("V_d2.parquet", US.tabella_v_d2(mondo, v["rp3"], v["y3"], m5.yv, v["cl"], v["blocco"], f))
        tabella("V_base.parquet", US.tabella_v_base(mondo, v["rp"], v["y"], v["base"], v["blocco"], f))
        json_uguale("soglie_s.json", {CL.NOME_D2: v["soglie"][CL.NOME_D2]})
        cal = _leggi(cart / "calibratori.json")
        for nome, atteso in ((CL.NOME_D2, {**v["cl"]["calibrazione"], "parametri": v["nodi"]}),
                             (CL.NOME_BASE, {**v["base"]["calibrazione"], "parametri": CA.parametri_calibratore(v["base"]["calibratore"])})):
            if not uguali_json(atteso, cal[nome]):
                diverse.append(f"calibratori.json: {nome}")
        misure[CL.NOME_D2] = CL.misure_d2(m5, v["rp3"], v["y3"], v["cl"], v["y"], v["base"])
        misure["S20"] = CL.copertura_s20(mondo, m5.yv, {"p_cal": c1["p_cal"]}, c1["q80"], v["rp_q"])
        del v
    quanto = CL.calcola_quanto(m5, f, liv, par=sel[CL.NOME_QUANTO]["par"])
    quanto["q"]["indice"] = sel[CL.NOME_QUANTO]["indice"]
    tabella("quanto.parquet", US.tabella_quanto(mondo, quanto["rpm"], quanto["q"], quanto["qq"], quanto["blocco"], f))
    misure[CL.NOME_QUANTO] = CL.misure_quanto(mondo, quanto["rpm"], quanto["q"], quanto["qq"])
    if not uguali_json(misure, misure_salvate):
        diverse.append("misure.json")
    return {"anno": anno, "diverse": diverse}


def rilancio_identico(c: DA.Costruito5, cartella: Path, livello: str, p5: Parametri5, processi: int) -> dict:
    """Ricalcola le 5 pieghe alla cella scelta e confronta con i file della cartella (tabelle al bit, JSON uguali, misure uguali)."""
    salvate = _leggi(cartella / "misure.json")["pieghe"]
    lavori = [{"mondo5": c.mondo, "c1": c.c1[C4.ANNO_FOLD[f]], "f": f, "livello": livello, "livello_base": p5.livello_base(livello),
               "cartella": US.cartella_piega(cartella, C4.ANNO_FOLD[f]), "misure_salvate": salvate[str(C4.ANNO_FOLD[f])]} for f in C4.FOLD]
    ris = CL.esegui_in_processi(rilancia_piega, lavori, processi)
    diverse = {str(r["anno"]): r["diverse"] for r in ris if r["diverse"]}
    return {"diverse": diverse, "passa": not diverse, "restritto_alla_cella_scelta": True}


# ------------------------------------------------------------------------------------------------ 5. al bit con lo sweep
def confronta_con_sweep(cartella: Path, ricerca: Path, livello: str, mercato: str, p5: Parametri5) -> dict:
    """Per ogni piega: tabelle al bit con quelle dello sweep (livello della corsa), selezione (cella, rango, tutte le metriche di validazione a 1e-12), soglie, calibratori e parametri,
    SHAP e misure (1e-9) uguali; la quota S20 senza V uguale a quella dell'unità ``base``."""
    tol_s, tol_r = float(p5.sezione("verifica5")["ricerca"]["tolleranza_scalari"]), float(p5.sezione("verifica5")["ricerca"]["tolleranza_relativa"])
    con_verso = p5.con_verso(mercato)
    voci: dict[str, dict] = {}
    nomi = ["quanto.parquet", "quanto_selezione.json", "quanto_shap_top.json", "quanto_misure.json"] + (
        ["V_d2.parquet", "V_base.parquet", "soglie_s.json", "calibratori.json", "selezione.json", "shap_top.json", "misure.json"] if con_verso else [])
    letti = ([f"base/{mercato}.json"] if con_verso else []) + [f"uscite/{mercato}/F{anno}/{livello}/{n}" for anno in p5.anni for n in nomi]
    for rel in letti:
        if not (ricerca / rel).is_file():
            raise RiferimentoMancante(f"{ricerca / rel}: file dello sweep di ricerca mancante")
    riferimento = controlla_riferimento(ricerca, letti, "file")                      # D7: nessun confronto con file alterati (RiferimentoAlterato, fail closed)
    base = _leggi(ricerca / "base" / f"{mercato}.json") if con_verso else None
    for anno in p5.anni:
        cp = US.cartella_piega(cartella, anno)
        rd = ricerca / "uscite" / mercato / f"F{anno}" / livello
        mia_sel, mio_cal, mio_shap = _leggi(cp / "selezione.json"), _leggi(cp / "calibratori.json"), _leggi(cp / "shap_top.json")
        mie_misure = _leggi(cartella / "misure.json")["pieghe"][str(anno)]
        v: dict = {"tabelle": {}, "json": {}}
        tabelle = [("quanto.parquet", "quanto.parquet")] + ([("V_d2.parquet", "V_d2.parquet"), ("V_base.parquet", "V_base.parquet")] if con_verso else [])
        for mio, suo in tabelle:
            v["tabelle"][mio] = V4.tabelle_uguali(pq.read_table(cp / mio), pq.read_table(rd / suo))
        v["json"][CL.NOME_QUANTO + ".selezione"] = uguali_json(mia_sel[CL.NOME_QUANTO], _leggi(rd / "quanto_selezione.json")[CL.NOME_QUANTO], tol_s)
        v["json"][CL.NOME_QUANTO + ".shap"] = uguali_json(mio_shap[CL.NOME_QUANTO], _leggi(rd / "quanto_shap_top.json")[CL.NOME_QUANTO], tol_r)
        v["json"][CL.NOME_QUANTO + ".misure"] = uguali_json(mie_misure[CL.NOME_QUANTO], _leggi(rd / "quanto_misure.json"), tol_r)
        if con_verso:
            sel_s, cal_s, shap_s = _leggi(rd / "selezione.json"), _leggi(rd / "calibratori.json"), _leggi(rd / "shap_top.json")
            for k in (CL.NOME_D2, CL.NOME_BASE):
                v["json"][k + ".selezione"] = uguali_json(mia_sel[k], sel_s[k], tol_s)
                v["json"][k + ".calibratore"] = uguali_json({a: b for a, b in mio_cal[k].items() if a != "parametri"}, {a: b for a, b in cal_s[k].items() if a != "parametri"}) \
                    and uguali_json(mio_cal[k]["parametri"], cal_s[k + "_parametri"])
            v["json"]["soglie_s"] = uguali_json({CL.NOME_D2: _leggi(cp / "soglie_s.json")[CL.NOME_D2]}, _leggi(rd / "soglie_s.json"))
            v["json"][CL.NOME_D2 + ".shap"] = uguali_json(mio_shap[CL.NOME_D2], shap_s[CL.NOME_D2], tol_r)
            v["json"][CL.NOME_D2 + ".misure"] = uguali_json(mie_misure[CL.NOME_D2], _leggi(rd / "misure.json"), tol_r)
            v["json"]["S20"] = uguali_json(mie_misure["S20"], base["pieghe"][str(anno)]["S20"])
        v["passa"] = bool(all(not d for d in v["tabelle"].values()) and all(v["json"].values()))
        v["byte_uguali"] = {mio: {"sha256_stadio": sha256_file(cp / mio), "sha256_sweep": sha256_file(rd / mio), "uguali": sha256_file(cp / mio) == sha256_file(rd / mio)}      # D6: uguaglianza in byte, registrata
                            for mio in [t[0] for t in tabelle] + (["soglie_s.json"] if con_verso else [])}
        voci[str(anno)] = v
    return {"eseguito": True, "ricerca": str(ricerca), "livello": livello, "riferimento": {k: riferimento[k] for k in ("manifest", "manifest_sha256", "file_verificati")},
            "pieghe": voci, "passa": all(v["passa"] for v in voci.values())}


def cartella_ricerca(p5: Parametri5) -> Path:
    return RADICE_REPO / p5.sezione("verifica5")["ricerca"]["cartella"]


# ------------------------------------------------------------------------------------------------ 1. schema e manifest
def verifica_manifest(cartella: Path, livello: str, p5: Parametri5, mercato: str) -> tuple[dict, list[str]]:
    """Sezione 1: schema, manifest, sha256 dei file, livello, config e versioni delle librerie."""
    errori: list[str] = []
    man = _leggi(cartella / "manifest.json")
    if man.get("esito") != "passa" or man.get("livello") != livello:
        errori.append("manifest: esito o livello diversi da quelli attuali")
    ing = man["ingressi"]
    if ing["config"]["sha256"] != p5.sha256 or ing["config_s04"]["sha256"] != p5.p4.sha256 or ing["config_s03"]["sha256"] != p5.p3.sha256:
        errori.append("manifest: sha256 della config dello stadio, dello Stadio 4 o dello Stadio 3 diversi da quelli attuali")
    if man["ambiente"]["modelli"] != versioni_modelli():
        errori.append(f"manifest: versioni delle librerie {man['ambiente']['modelli']} diverse da quelle correnti {versioni_modelli()}")
    sha_diversi = sorted(n for n, v in man["uscite"].items() if sha256_file(cartella / n) != v["sha256"])
    if sha_diversi:
        errori.append(f"file d'uscita diversi dal manifest: {sha_diversi}")
    con_verso = p5.con_verso(mercato)
    if sorted(man["uscite"]) != sorted(US.uscite_attese(p5.anni, con_verso)):
        errori.append("file d'uscita del manifest diversi da quelli attesi")
    verso = _leggi(cartella / "verso.json")
    if bool(verso.get("presente")) != con_verso:
        errori.append("verso.json: `presente` diverso da quello della config per questo mercato")
    esame_ns = taglio_ns(p5.esame_dal)
    schema = SC.carica_schema()
    for a in p5.anni:
        SC.controlla_piega(US.cartella_piega(cartella, a), con_verso, esame_ns, schema)
    return man, errori


def sincronizzazione_5v(c: DA.Costruito5, p5: Parametri5, mercato: str, man: dict) -> dict:
    """Sezione 6: orizzonti uguali (30) per Q, V e M dalla config sigillata, righe di decisione uguali a C1 (già controllate nella costruzione: errore duro), colonna a1 = atr60_pct
    (uguale a quella dei prezzi dello step 1.4 entro float32), tabella del manifest uguale a quella della config."""
    t = p5.target()
    m = c.mondo.m
    j = m.colonne.index("atr60_pct")
    a1_ok = bool(np.allclose(m.X[:, j], (c.inp.atr60[m.riga] * 100.0).astype(np.float32), rtol=1e-6, equal_nan=True))
    out = {"orizzonti": {"Q": t.h, "V": t.h_v, "M": t.h_quanto}, "orizzonti_uguali": bool(t.h == t.h_v == t.h_quanto == int(p5.sezione("sincronizzazione")["orizzonte_atteso"])),
           "righe_uguali_a_c1": True, "righe_c1": {a: v for a, v in c.info["righe_c1"].items()}, "colonna_a1": "atr60_pct", "colonna_a1_uguale_ai_prezzi": a1_ok,
           "tabella_nel_manifest": bool(uguali_json(man["sincronizzazione"], {**p5.sezione("sincronizzazione").dati, "orizzonti": {"Q": t.h, "V": t.h_v, "M": t.h_quanto},
                                                                              "soglie": {"Q": t.k_q, "V": t.k_v}}))}
    out["passa"] = bool(out["orizzonti_uguali"] and out["colonna_a1_uguale_ai_prezzi"] and out["tabella_nel_manifest"])
    return out


# ------------------------------------------------------------------------------------------------ la verifica
def verifica(asset: str, d0: dt.date, d1: dt.date, etichette: dict[str, str], cartella: Path, livello: str, prova: bool, p5: Parametri5 | None = None,
             percorsi: DA.Percorsi5 | None = None, partner_minuto: dict[str, Path] | None = None, ricerca: Path | None = None, tagli: list[str] | None = None,
             costruito: DA.Costruito5 | None = None, processi: int | None = None) -> dict:
    """Verifica un'uscita dello Stadio 5 (``cartella``) e scrive ``verifica.json`` accanto. ``passa`` solo se tutte le sezioni passano; la sezione «con lo sweep» è obbligatoria per i
    livelli ufficiali nelle uscite ufficiali (``RiferimentoMancante`` se manca). ``costruito`` (mondo già costruito, con le serie a minuto) serve ai test e a chi ha appena calcolato."""
    TH.un_thread()                                       # ogni libreria nativa a un thread, davvero e controllato (ERRATA 60)
    t0 = time.time()
    p5 = p5 if p5 is not None else parametri()
    mercato = p5.mercato_di(asset)
    n_proc = processi if processi is not None else p5.pieghe_in_parallelo
    controlla_costi()
    man, errori = verifica_manifest(cartella, livello, p5, mercato)
    perc = percorsi if percorsi is not None else DA.percorsi_uscite(asset, d0, d1, etichette, p5, partner_minuto)
    c = costruito if costruito is not None else DA.costruisci_mondo5(asset, perc, p5, tieni_serie=True)
    if c.inp is None or c.nuove is None or (p5.con_verso(mercato) and c.ctx is None):
        raise ConfigError("verifica: servono le serie a minuto e il contesto dello zigzag per la prova dello spostamento (tieni_serie)")
    if c.info["sha256"] != man["ingressi"]["dati"]["sha256"]:
        errori.append("ingressi: sha256 dei file letti diversi da quelli del manifest")
    rilancio = rilancio_identico(c, cartella, livello, p5, n_proc)
    v5 = p5.sezione("verifica5")
    tg = list(tagli if tagli is not None else v5["tagli_spostamento"])
    cn = v5["controllo_negativo"]
    spostamento = prova_spostamento_5v(c, mercato, p5, tg)
    z = segno_avanti(c.inp.lc_r, c.inp.atr60 / np.sqrt(60.0), int(cn["orizzonte_minuti"]))[c.mondo.m.riga]
    negativo = controllo_negativo_modelli(c.mondo, z, int(cn["piega"]), float(cn["soglia_auc"]), float(cn["soglia_r2"]), int(cn["seme"]))
    rif = ricerca if ricerca is not None else cartella_ricerca(p5)
    if livello != "rapido" and (rif.is_dir() or not prova):
        if not rif.is_dir():
            raise RiferimentoMancante(f"{rif}: lo sweep di ricerca deve restare su disco per verificare lo Stadio 5 ufficiale al livello {livello}")
        con_sweep = confronta_con_sweep(cartella, rif, livello, mercato, p5)
    else:
        con_sweep = {"eseguito": False, "passa": True, "motivo": f"livello {livello} senza sweep di ricerca, o cartella assente in una prova"}
    sinc = sincronizzazione_5v(c, p5, mercato, man)
    esito = {"asset": asset, "mercato": mercato, "livello": livello, "prova": prova, "errori": errori, "rilancio_identico": rilancio, "prova_dello_spostamento": spostamento,
             "controllo_negativo": {"colonna": f"(lc[t+{cn['orizzonte_minuti']}] - lc[t]) / a1", "modelli": negativo, "passa": bool(spostamento["passa"] and negativo["passa"])},
             "con_lo_sweep": con_sweep, "sincronizzazione": sinc, "durata_s": round(time.time() - t0, 1)}
    esito["passa"] = bool(not errori and rilancio["passa"] and spostamento["passa"] and negativo["passa"] and con_sweep["passa"] and sinc["passa"])
    scrivi_json(US.nativo(esito), cartella / "verifica.json")
    return esito
