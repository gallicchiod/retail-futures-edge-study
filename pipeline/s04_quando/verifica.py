"""Stadio 4v: verifica del modello del quando (come 3v per le etichette). Scrive ``verifica.json`` accanto alle uscite dello Stadio 4.

1. **Schema e manifest**: colonne, tipi e chiave di ogni ``C1.parquet``; sha256 dei file uguale al manifest; livello, config dello stadio e
   config dello Stadio 3 uguali a quelli attuali; nessun istante dell'esame.
2. **Rilancio identico**: le 5 pieghe ricalcolate dagli ingressi (stesso codice, un thread) danno le stesse uscite al bit: tabelle, soglie,
   calibratori, selezione, SHAP, misure.
3. **Prova dello spostamento**: tagliando i minuti a un istante T (e i partner), le 32 colonne nuove delle righe prima di T sono uguali a quelle
   calcolate sull'intera serie (il futuro dopo T non entra nelle colonne prima).
4. **Controllo negativo con una colonna che guarda avanti**: (a) una colonna piantata (il movimento assoluto a ``h`` minuti avanti) DEVE far
   scoprire la differenza alla prova dei tagli; (b) nel modello, la stessa colonna piantata DEVE far salire l'AUC di prova di almeno la soglia, e
   mescolata fra le righe NON deve farlo. Se la prova è cieca la verifica non passa.
5. **Al bit con la ricerca**: punteggi, ``p_cal``, AUC di prova, cella scelta, AUC di validazione di tutte le celle, soglie q80/q90, calibratore
   e SHAP contro la corsa B3 (``verifica4.ricerca`` in config), per il livello della ricerca (completo); obbligatoria nelle uscite ufficiali.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import time
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune.config import RADICE_REPO, ConfigError, sha256_file
from pipeline.comune.manifesto import scrivi_json
from pipeline.comune.riferimento import controlla_riferimento
from pipeline.comune.taglio import taglio_ns
from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.s01_dati.prep.piantato import Prezzi
from pipeline.s04_quando import calcolo as CL
from pipeline.s04_quando import dati as DA
from pipeline.s04_quando import schema as SC
from pipeline.s04_quando import uscite as US
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import colonne_base as BB
from pipeline.s04_quando.congelato import costanti as BC
from pipeline.s04_quando.parametri import CANDIDATO, Parametri4, parametri
from pipeline.comune import thread as TH
from pipeline.s03_etichette.congelato import gbm as G

SCARTI = ("tempi", "durata_s")


class RiferimentoMancante(ConfigError):
    """La corsa di ricerca contro cui si verifica al bit manca (obbligatoria per il livello della ricerca nelle uscite ufficiali)."""


# ------------------------------------------------------------------------------------------------ 3. prova dello spostamento
def fetta_ingressi(inp: BB.IngressiMinuto, n: int) -> BB.IngressiMinuto:
    """Le sole prime ``n`` righe a minuto (e i partner fino all'ultimo minuto tenuto): il futuro dopo il taglio non esiste."""
    P = inp.prezzi
    prezzi = Prezzi(*(getattr(P, k)[:n].copy() for k in ("ts", "contratto", "roll", "lo", "lh", "ll", "lc")))
    ultimo = int(inp.ts[n - 1])
    partner = {}
    for p, (tsp, cp) in inp.partner.items():
        k = int(np.searchsorted(tsp, ultimo, side="right"))
        partner[p] = (tsp[:k].copy(), cp[:k].copy())
    return dataclasses.replace(inp, ts=inp.ts[:n].copy(), o=inp.o[:n].copy(), h=inp.h[:n].copy(), l=inp.l[:n].copy(), c=inp.c[:n].copy(),
                               lo_r=prezzi.lo, lc_r=prezzi.lc, sess=inp.sess[:n].copy(), min_sess=inp.min_sess[:n].copy(),
                               atr60=inp.atr60[:n].copy(), prezzi=prezzi, partner=partner)


def colonne_diverse(a: dict[str, np.ndarray], b: dict[str, np.ndarray], n: int) -> list[str]:
    """Nomi delle colonne che differiscono (al bit, NaN uguali) nelle prime ``n`` righe."""
    return [c for c in a if not np.array_equal(a[c][:n], b[c][:n], equal_nan=True)]


def prova_spostamento(inp: BB.IngressiMinuto, mercato: str, h: int, k: float, tagli: list[str],
                      nuove: dict[str, np.ndarray] | None = None) -> dict:
    """Per ogni taglio T: le colonne calcolate sui minuti fino a T (escluso) sono uguali, nelle righe prima di T, a quelle dell'intera serie."""
    nuove = nuove if nuove is not None else BB.calcola32(inp, mercato, h, k)
    prove = []
    for t in tagli:
        n = int(np.searchsorted(inp.ts, taglio_ns(t)))
        if not 0 < n < inp.ts.size:
            raise ConfigError(f"taglio {t}: fuori dai minuti letti")
        corte = BB.calcola32(fetta_ingressi(inp, n), mercato, h, k)
        diverse = colonne_diverse(nuove, corte, n)
        prove.append({"taglio": t, "righe_confrontate": n, "colonne": len(nuove), "colonne_diverse": diverse, "uguale": not diverse})
    return {"prove": prove, "passa": bool(prove) and all(p["uguale"] for p in prove)}


def colonna_che_guarda_avanti(inp: BB.IngressiMinuto, minuti: int) -> dict[str, np.ndarray]:
    """Una colonna piantata che guarda avanti: il movimento assoluto del close R a ``minuti`` minuti avanti (NaN alla fine della serie)."""
    lc = inp.lc_r
    futuro = np.full(lc.size, np.nan)
    futuro[:-minuti] = np.abs(lc[minuti:] - lc[:-minuti])
    return {"futuro": futuro}


def controllo_negativo_colonne(inp: BB.IngressiMinuto, minuti: int, tagli: list[str]) -> dict:
    """La stessa prova dei tagli applicata alla colonna che guarda avanti DEVE scoprire una differenza prima di ogni taglio."""
    piena = colonna_che_guarda_avanti(inp, minuti)
    esiti = []
    for t in tagli:
        n = int(np.searchsorted(inp.ts, taglio_ns(t)))
        corta = colonna_che_guarda_avanti(fetta_ingressi(inp, n), minuti)
        diverse = colonne_diverse(piena, corta, n)
        esiti.append({"taglio": t, "scoperta": bool(diverse)})
    return {"colonna": f"|lc[t+{minuti}] - lc[t]|", "prove": esiti, "passa": bool(esiti) and all(e["scoperta"] for e in esiti)}


# ------------------------------------------------------------------------------------------------ 4. controllo negativo nel modello
def controllo_negativo_modello(mondo: CA.Mondo, futuro_righe: np.ndarray, f: int, soglia: float, seme: int) -> dict:
    """Colonna che guarda avanti nel modello (cella A, una piega): l'AUC di prova deve salire di almeno ``soglia``; la stessa colonna
    mescolata fra le righe non deve farla variare di ``soglia / 2``. ``futuro_righe`` ha una riga per riga del mondo (NaN dove manca)."""
    y = mondo.yq
    rp = CA.righe_piega(mondo, f, y)
    cols = mondo.cols_c1

    def auc(extra: np.ndarray | None) -> float:
        X = mondo.X[:, cols] if extra is None else np.c_[mondo.X[:, cols], extra.astype(np.float32)]
        m = CA.adatta_clf(dict(G.BASE), np.ascontiguousarray(X[rp.train]), y[rp.train])
        s = CA.punteggio_clf(m, np.ascontiguousarray(X[rp.test]))
        return float(auc_w(y[rp.test], s))

    base = auc(None)
    rng = np.random.default_rng(seme)
    mescolata = futuro_righe.copy()
    ok = np.isfinite(mescolata)
    mescolata[ok] = rng.permutation(mescolata[ok])
    piantato, controllo = auc(futuro_righe), auc(mescolata)
    return {"piega": BC.ANNO_FOLD[f], "auc_base": base, "auc_con_colonna_che_guarda_avanti": piantato, "auc_con_la_colonna_mescolata": controllo,
            "soglia": soglia, "scoperta": bool(piantato - base >= soglia), "mescolata_non_scoperta": bool(abs(controllo - base) < soglia / 2),
            "passa": bool(piantato - base >= soglia and abs(controllo - base) < soglia / 2)}


# ------------------------------------------------------------------------------------------------ 2. rilancio identico
def tabelle_uguali(a: pa.Table, b: pa.Table) -> list[str]:
    """Colonne che differiscono (al bit, NaN uguali) fra due tabelle parquet; nomi o numero di righe diversi sono una differenza."""
    if a.column_names != b.column_names or a.num_rows != b.num_rows:
        return ["<schema o righe>"]
    diverse = []
    for c in a.column_names:
        x, y = a.column(c).to_numpy(zero_copy_only=False), b.column(c).to_numpy(zero_copy_only=False)
        ok = np.array_equal(x, y, equal_nan=True) if x.dtype.kind == "f" else np.array_equal(x, y)
        if not ok:
            diverse.append(c)
    return diverse


def senza_scarti(o):
    """Un JSON senza le chiavi di tempo (durate), per il confronto fra due lanci."""
    if isinstance(o, dict):
        return {k: senza_scarti(v) for k, v in o.items() if k not in SCARTI}
    if isinstance(o, list):
        return [senza_scarti(v) for v in o]
    return o


def rilancio_identico(mondo: CA.Mondo, cartella: Path, livello: str, p4: Parametri4, risultati: dict[int, dict] | None = None) -> dict:
    """Ricalcola le 5 pieghe e confronta con i file della cartella (tabelle al bit, JSON uguali al netto dei tempi)."""
    diverse: dict[str, list[str]] = {}
    misure_salvate = json.loads((cartella / "misure.json").read_text(encoding="utf-8"))["pieghe"]
    for f in BC.FOLD:
        anno = BC.ANNO_FOLD[f]
        ris = risultati[f] if risultati is not None else CL.calcola_piega(mondo, f, livello)
        cp = US.cartella_piega(cartella, anno)
        d = tabelle_uguali(US.tabella_uscite(mondo, ris), pq.read_table(cp / "C1.parquet"))
        nuovi = {"soglie.json": {CANDIDATO: ris["soglie"]}, "shap_top.json": {"quando": ris["shap"]},
                 "calibratori.json": {CANDIDATO: {**ris["cand"]["calibrazione"], "parametri": CA.parametri_calibratore(ris["cand"]["calibratore"])}},
                 "selezione.json": {CANDIDATO: {**ris["selezione"], "auc_val_interna": ris["auc_val_interna"], "auc_prova": ris["auc_test"],
                                                "righe": ris["righe"], "misurabilita": ris["misurabilita"], "blocchi": ris["blocchi"]}}}
        for nome, atteso in nuovi.items():
            salvato = json.loads((cp / nome).read_text(encoding="utf-8"))
            if senza_scarti(US.nativo(atteso)) != senza_scarti(salvato):
                d.append(nome)
        if US.nativo(ris["misure"]) != misure_salvate.get(str(anno)):
            d.append("misure.json")
        if d:
            diverse[str(anno)] = d
    return {"diverse": diverse, "passa": not diverse}


# ------------------------------------------------------------------------------------------------ 5. al bit con la ricerca
def confronta_con_ricerca(mondo: CA.Mondo, cartella: Path, ricerca: Path, p4: Parametri4) -> dict:
    """C1 della corsa B3: punteggi, p_cal e le altre colonne di ``C1.parquet`` uguali al bit; AUC di prova, cella scelta, AUC di validazione
    delle celle, soglie q80/q90, calibratore e prime colonne SHAP uguali. ``ricerca`` è la cartella della corsa."""
    tol = float(p4.sezione("verifica4")["ricerca"]["tolleranza"])
    mercato = mondo.nome
    voci: dict[str, dict] = {}
    letti = [f"{d}/{mercato}/F{BC.ANNO_FOLD[f]}/{n}" for f in BC.FOLD
             for d, n in (("uscite", "C1.parquet"), ("uscite", "soglie.json"), ("uscite", "calibratori.json"), ("gara", "r0.json"), ("gara", "risultato.json"), ("uscite", "shap_top.json"))]
    for rel in letti:
        if not (ricerca / rel).is_file():
            raise RiferimentoMancante(f"{ricerca / rel}: file della corsa di ricerca mancante")
    riferimento = controlla_riferimento(ricerca, letti, "sha256_file_uscite")           # D7: nessun confronto con file alterati (RiferimentoAlterato, fail closed)
    for f in BC.FOLD:
        a = str(BC.ANNO_FOLD[f])
        cp = US.cartella_piega(cartella, BC.ANNO_FOLD[f])
        ur = ricerca / "uscite" / mercato / f"F{a}"
        gr = ricerca / "gara" / mercato / f"F{a}"
        mio, suo = pq.read_table(cp / "C1.parquet"), pq.read_table(ur / "C1.parquet")
        diverse = tabelle_uguali(mio, suo)
        sel = json.loads((cp / "selezione.json").read_text(encoding="utf-8"))[CANDIDATO]
        r0 = json.loads((gr / "r0.json").read_text(encoding="utf-8"))
        ris = json.loads((gr / "risultato.json").read_text(encoding="utf-8"))
        soglie = json.loads((cp / "soglie.json").read_text(encoding="utf-8"))[CANDIDATO]
        soglie_r = json.loads((ur / "soglie.json").read_text(encoding="utf-8"))[CANDIDATO]
        cal = json.loads((cp / "calibratori.json").read_text(encoding="utf-8"))[CANDIDATO]
        cal_r = json.loads((ur / "calibratori.json").read_text(encoding="utf-8"))[CANDIDATO]
        shap = json.loads((cp / "shap_top.json").read_text(encoding="utf-8"))["quando"][CANDIDATO]
        shap_r = json.loads((ur / "shap_top.json").read_text(encoding="utf-8"))["quando"][CANDIDATO]
        voci[a] = {
            "tabella_uguale_al_bit": not diverse, "colonne_diverse": diverse,
            "cella_scelta_uguale": sel["par"] == r0["celle_scelte"][CANDIDATO] and sel["indice"] == ris["selezione"][CANDIDATO]["indice"],
            "auc_validazione_celle_uguali": all(abs(x - y) <= tol for x, y in zip(sel["auc_val"], ris["selezione"][CANDIDATO]["auc_val"]))
            and len(sel["auc_val"]) == len(ris["selezione"][CANDIDATO]["auc_val"]),
            "auc_prova_uguale": abs(sel["auc_prova"] - r0["auc_test"][CANDIDATO]) <= tol,
            "soglie_q80_q90_uguali": soglie == soglie_r,
            "calibratore_uguale": {k: v for k, v in cal.items()} == {k: v for k, v in cal_r.items()},
            "shap_uguale": shap == shap_r}
        voci[a]["passa"] = all(v for k, v in voci[a].items() if k not in ("colonne_diverse", "passa"))
    return {"eseguito": True, "ricerca": str(ricerca), "riferimento": {k: riferimento[k] for k in ("manifest", "manifest_sha256", "file_verificati")},
            "pieghe": voci, "passa": all(v["passa"] for v in voci.values())}


def cartella_ricerca(p4: Parametri4) -> Path:
    return RADICE_REPO / p4.sezione("verifica4")["ricerca"]["cartella"]


# ------------------------------------------------------------------------------------------------ la verifica
def verifica_manifest(cartella: Path, livello: str, repliche: bool, p4: Parametri4) -> tuple[dict, list[str]]:
    """Sezione 1: schema, manifest e sha256 dei file."""
    errori: list[str] = []
    try:
        man = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{cartella}: manifest dello stadio 4 illeggibile ({e})") from e
    if man.get("esito") != "passa" or man.get("livello") != livello or man.get("repliche") != repliche:
        errori.append("manifest: esito, livello o repliche diversi da quelli attuali")
    if man["ingressi"]["config"]["sha256"] != p4.sha256 or man["ingressi"]["config_s03"]["sha256"] != p4.p3.sha256:
        errori.append("manifest: sha256 della config dello stadio o dello Stadio 3 diversi da quelli attuali")
    sha_diversi = sorted(n for n, v in man["uscite"].items() if sha256_file(cartella / n) != v["sha256"])
    if sha_diversi:
        errori.append(f"file d'uscita diversi dal manifest: {sha_diversi}")
    attese = US.uscite_attese(p4, livello, repliche)
    if sorted(man["uscite"]) != sorted(attese):
        errori.append("file d'uscita del manifest diversi da quelli attesi")
    schema = SC.carica_schema()
    esame_ns = taglio_ns(p4.esame_dal)
    for f in BC.FOLD:
        SC.controlla_file_uscite(US.cartella_piega(cartella, BC.ANNO_FOLD[f]) / "C1.parquet", esame_ns, schema)
    if repliche:
        errori += controlla_caso(cartella, p4)
    return man, errori


def controlla_caso(cartella: Path, p4: Parametri4) -> list[str]:
    """``caso.json`` (solo con ``--repliche``): seme della config, 5 pieghe, matrice delle AUC del caso coerente con il numero di repliche, AUC
    osservata uguale a quella di ``selezione.json``, nessun valore fuori da [0, 1]."""
    errori: list[str] = []
    if not (cartella / "caso.json").is_file():
        return ["caso.json assente (repliche dichiarate)"]
    caso = json.loads((cartella / "caso.json").read_text(encoding="utf-8"))
    if int(caso["seme"]) != int(p4.sezione("repliche")["seme"]) or len(caso["matrice_auc"]) != int(caso["repliche"]):
        errori.append("caso.json: seme o numero di repliche diversi dalla config")
    if sorted(caso["pieghe"]) != [str(a) for a in p4.anni]:
        errori.append("caso.json: pieghe diverse da quelle dichiarate")
        return errori
    for anno, v in caso["pieghe"].items():
        sel = json.loads((US.cartella_piega(cartella, int(anno)) / "selezione.json").read_text(encoding="utf-8"))[CANDIDATO]
        if v["auc_osservata"] != sel["auc_prova"] or not 0 < v["p"] <= 1 or not 0 <= v["media_caso"] <= 1:
            errori.append(f"caso.json {anno}: AUC osservata diversa da selezione.json o valori fuori scala")
    return errori


def verifica(asset: str, d0: dt.date, d1: dt.date, etichette: dict[str, str], cartella: Path, livello: str, prova: bool, repliche: bool = False,
             p4: Parametri4 | None = None, percorsi: DA.Percorsi4 | None = None, partner_minuto: dict[str, Path] | None = None,
             ricerca: Path | None = None, tagli: list[str] | None = None, costruito: DA.Costruito | None = None,
             risultati: dict[int, dict] | None = None) -> dict:
    """Verifica un'uscita dello Stadio 4 (``cartella``) e scrive ``verifica.json`` accanto. ``passa`` solo se tutte le sezioni passano;
    la sezione «con la ricerca» è obbligatoria per il livello della ricerca nelle uscite ufficiali (``RiferimentoMancante`` se manca).
    ``costruito`` e ``risultati`` (mondo e pieghe già calcolati) servono ai test e a chi ha appena calcolato."""
    TH.un_thread()                                       # lo stesso un thread dello stadio, davvero e controllato (ERRATA 60)
    t0 = time.time()
    p4 = p4 if p4 is not None else parametri()
    mercato = p4.mercato_di(asset)
    man, errori = verifica_manifest(cartella, livello, repliche, p4)
    perc = percorsi if percorsi is not None else DA.percorsi_uscite(asset, d0, d1, etichette, p4, partner_minuto)
    c = costruito if costruito is not None else DA.costruisci_mondo(asset, perc, p4, tieni_serie=True)
    mondo = c.mondo
    if c.info["sha256"] != man["ingressi"]["dati"]["sha256"]:
        errori.append("ingressi: sha256 dei file letti diversi da quelli del manifest")
    rilancio = rilancio_identico(mondo, cartella, livello, p4, risultati)
    v4 = p4.sezione("verifica4")
    tg = list(tagli if tagli is not None else v4["tagli_spostamento"])
    cn = v4["controllo_negativo"]
    if c.inp is not None:
        spostamento = prova_spostamento(c.inp, mercato, mondo.h, mondo.k, tg, c.nuove)
        negativo_colonne = controllo_negativo_colonne(c.inp, int(cn["orizzonte_minuti"]), tg)
        fut = colonna_che_guarda_avanti(c.inp, int(cn["orizzonte_minuti"]))["futuro"]
        scala = np.where(c.inp.atr60 > 0, c.inp.atr60 / np.sqrt(60.0), np.nan)
        negativo_modello = controllo_negativo_modello(mondo, (fut / scala)[mondo.riga], int(cn["piega"]), float(cn["soglia_auc"]), int(cn["seme"]))
    else:
        raise ConfigError("verifica: servono le serie a minuto per la prova dello spostamento (tieni_serie)")
    # 5. con la ricerca: obbligatoria per il livello della ricerca nelle uscite ufficiali
    r = v4["ricerca"]
    rif = ricerca if ricerca is not None else cartella_ricerca(p4)
    if livello == r["livello"] and (rif.is_dir() or not prova):
        if not rif.is_dir():
            raise RiferimentoMancante(f"{rif}: la corsa di ricerca B3 deve restare su disco per verificare lo Stadio 4 ufficiale al livello {livello}")
        con_ricerca = confronta_con_ricerca(mondo, cartella, rif, p4)
    else:
        con_ricerca = {"eseguito": False, "passa": True,
                       "motivo": f"nessuna corsa di ricerca per il livello {livello} (la corsa B3 è al livello {r['livello']}) o cartella assente in una prova"}
    esito = {"asset": asset, "mercato": mercato, "livello": livello, "prova": prova, "repliche": repliche, "errori": errori,
             "rilancio_identico": rilancio, "prova_dello_spostamento": spostamento,
             "controllo_negativo": {"colonne": negativo_colonne, "modello": negativo_modello,
                                    "passa": bool(negativo_colonne["passa"] and negativo_modello["passa"])},
             "con_la_ricerca": con_ricerca, "durata_s": round(time.time() - t0, 1)}
    esito["passa"] = bool(not errori and rilancio["passa"] and spostamento["passa"] and esito["controllo_negativo"]["passa"] and con_ricerca["passa"])
    scrivi_json(US.nativo(esito), cartella / "verifica.json")
    return esito
