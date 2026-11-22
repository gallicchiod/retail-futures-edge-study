"""Stadio 3v: verifica dell'etichettatura (come 2v per gli ingressi). Scrive ``verifica.json`` accanto alle uscite dello stadio 3.

1. **Schema e manifest**: colonne, tipi, chiave e valori di ogni file di etichette (``schema.controlla_file_etichette``); sha256 dei
   file uguale al manifest; livello e config uguali a quelli attuali.
2. **Rilancio identico**: le etichette di ogni cella ricalcolate dai prezzi sono uguali (12 colonne, al bit) ai file; Δ in r = 0
   ricalcolato uguale a ``misura.json``.
3. **Prova dello spostamento**: tagliando i prezzi a un istante T, le etichette delle righe la cui finestra finisce prima di T sono
   uguali a quelle calcolate sull'intera serie (il futuro dopo T non entra nelle etichette prima).
4. **Controllo negativo con una colonna che guarda avanti**: una colonna piantata (il rendimento assoluto a ``h`` minuti avanti) nel
   modello pieno DEVE far salire Δ della cella (lo scopre); la stessa colonna mescolata fra le righe NON deve farlo. Se la prova è
   cieca la verifica non passa.
5. **Al bit con la ricerca**: etichette (sha256 dei file), Δ in r = 0 (1e-9) e profili contro la corsa SWEEP di riferimento
   (``plateau.uscita_sweep``); obbligatoria per l'esteso nelle uscite ufficiali.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import numpy as np

from pipeline.comune.config import ConfigError, sha256_file
from pipeline.comune.manifesto import scrivi_json
from pipeline.s03_etichette import controlli as CT
from pipeline.s03_etichette import dati as DA
from pipeline.s03_etichette import etichette as ET
from pipeline.s03_etichette import ingressi as IN
from pipeline.s03_etichette import misura as MI
from pipeline.s03_etichette import riferimento as RF
from pipeline.s03_etichette import schema as SC
from pipeline.s03_etichette.parametri import BLOCCO, Parametri, parametri
from pipeline.s03_etichette.stadio import _nativo
from pipeline.s03_etichette.congelato import misura_pieghe as RM
from pipeline.s03_etichette.congelato.esiti import Esiti

COLONNE_ESITI = ("riga", "y", "ref", "vstat", "Lp", "Lm", "Up", "Um", "c_in", "c_p", "c_m", "c_mm")
SCARTI_DAL_MANIFEST = ("durata_s",)


def esiti_uguali(a: Esiti, b: Esiti) -> bool:
    """Le 12 colonne di due ``Esiti`` uguali al bit (NaN uguali fra loro)."""
    ta, tb = a.a_tabella(), b.a_tabella()
    for c in COLONNE_ESITI:
        x, y = ta.column(c).to_numpy(zero_copy_only=False), tb.column(c).to_numpy(zero_copy_only=False)
        if x.shape != y.shape or not np.array_equal(x, y, equal_nan=x.dtype.kind == "f"):
            return False
    return True


def fetta(ctx: DA.Contesto, n: int) -> DA.Contesto:
    """Il contesto con le sole prime ``n`` righe di prezzi (il futuro dopo il taglio non esiste)."""
    from pipeline.s01_dati.prep.piantato import Prezzi
    from pipeline.s03_etichette.congelato.barriere_dati import Dati
    m, D = ctx.D.M, ctx.D
    P = Prezzi(*(getattr(m, k)[:n].copy() for k in ("ts", "contratto", "roll", "lo", "lh", "ll", "lc")))
    Dn = Dati(M=P, atr60=D.atr60[:n].copy(), atr1d=D.atr1d[:n].copy(), costo=D.costo[:n].copy(), sessione=D.sessione[:n].copy(),
              riempito=D.riempito[:n].copy())
    return DA.Contesto(nome=ctx.nome, D=Dn, ts=P.ts, sessione=Dn.sessione, riempito=Dn.riempito,
                       riga=ctx.riga[ctx.riga < n], esame_ns=ctx.esame_ns)


def prova_spostamento(p: Parametri, ctx: DA.Contesto, finali: dict[str, str], tagli: list[str]) -> dict:
    """Per ogni taglio T e ogni etichetta finale: etichetta calcolata sui prezzi fino a T (esclusa) uguale, sulle righe la cui
    finestra (``riga + orizzonte``) cade prima di T, a quella calcolata sull'intera serie."""
    esiti = []
    for t in tagli:
        t_ns = DA.taglio_ns(t)
        n = int(np.searchsorted(ctx.ts, t_ns))
        piccolo = fetta(ctx, n)
        for fam, nome in finali.items():
            cella = next(c for c in p.celle_etichetta(fam, "esteso") if c.nome == nome)
            cfg = ET.cfg_cella(p, cella)
            h = CT.orizzonte(cella)
            intero, _ = ET.calcola_cella(ctx, cfg)
            corto, _ = ET.calcola_cella(piccolo, cfg)
            usa = np.flatnonzero(intero.riga + h + 1 < n)
            if not np.array_equal(intero.riga[usa], corto.riga[: usa.size]):
                raise CT.ControlloFallito(f"prova dello spostamento {t}: righe di decisione diverse")
            ok = all(np.array_equal(getattr(intero, c)[usa], getattr(corto, c)[: usa.size], equal_nan=True) for c in ("y", "Lp", "Lm"))
            esiti.append({"taglio": t, "etichetta": nome, "righe_confrontate": int(usa.size), "uguale": bool(ok)})
    return {"prove": esiti, "passa": bool(esiti) and all(e["uguale"] for e in esiti)}


def controllo_negativo(p: Parametri, ctx: DA.Contesto, cella, soglia: float, seme: int) -> dict:
    """Colonna piantata che guarda avanti (|rendimento a h minuti avanti|) nel solo modello pieno: Δ deve salire di almeno
    ``soglia``; mescolata fra le righe no (|variazione| < soglia/2)."""
    cfg = ET.cfg_cella(p, cella)
    blocco = BLOCCO[cella.fam]
    E, _ = ET.calcola_cella(ctx, cfg)
    h = CT.orizzonte(cella)
    P = ctx.D.M
    r = ctx.riga
    futuro = np.full(r.size, np.nan)
    ok = r + h < P.ts.size
    futuro[ok] = np.abs(P.lc[r[ok] + h] - P.lc[r[ok]])
    X_pos = np.searchsorted(ctx.riga, E.riga)
    ts_righe = ctx.ts[E.riga]

    def delta(z: np.ndarray | None) -> float:
        recs = RM.esegui_pieghe(ctx.X, X_pos, ts_righe, E, cfg, blocco, z_pieno=z)
        v = [RM.valuta(blocco, cfg, E, rec) for rec in recs]
        d = np.array([x["delta"] for x in v], float)
        m = np.array([x["misurabile"] for x in v], bool)
        return float(RM.delta_cella(d, m))

    base = delta(None)
    rng = np.random.default_rng(seme)
    mescolata = futuro.copy()
    mescolata[ok] = rng.permutation(futuro[ok])
    piantato, controllo = delta(futuro), delta(mescolata)
    return {"cella": cella.nome, "delta_base": base, "delta_con_colonna_che_guarda_avanti": piantato,
            "delta_con_la_colonna_mescolata": controllo, "soglia": soglia,
            "scoperta": bool(piantato - base >= soglia), "mescolata_non_scoperta": bool(abs(controllo - base) < soglia / 2),
            "passa": bool(piantato - base >= soglia and abs(controllo - base) < soglia / 2)}


def verifica(asset: str, d0: dt.date, d1: dt.date, etichetta_input: str, etichetta_prep: str, cartella: Path, livello: str,
             prova: bool, p: Parametri | None = None, sweep: Path | None = None, tagli: list[str] | None = None,
             percorso_input: Path | None = None) -> dict:
    """Verifica un'uscita dello stadio 3 (``cartella``) e scrive ``verifica.json`` accanto. ``passa`` solo se tutte le sezioni passano;
    la sezione «con la ricerca» è obbligatoria per l'esteso nelle uscite ufficiali (``RiferimentoMancante`` se la corsa SWEEP manca)."""
    t0 = time.time()
    p = p if p is not None else parametri()
    mercato = p.mercato_di(asset)
    try:
        man = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{cartella}: manifest dello stadio 3 illeggibile ({e})") from e
    errori: list[str] = []
    if man.get("esito") != "passa" or man.get("livello") != livello or man["ingressi"]["config"]["sha256"] != p.sha256:
        errori.append("manifest: esito, livello o sha256 della config diversi da quelli attuali")
    # 1. schema, sha256 delle uscite
    schema = SC.carica_schema()
    for c in p.celle(livello, mercato):
        SC.controlla_file_etichette(cartella / "etichette" / f"{c.nome}.parquet", c.fam, schema)
    sha_diversi = sorted(n for n, v in man["uscite"].items() if sha256_file(cartella / n) != v["sha256"])
    if sha_diversi:
        errori.append(f"file d'uscita diversi dal manifest: {sha_diversi}")
    # ingressi (stessi del manifest: ricaricati dai percorsi che il manifest dichiara)
    prep = Path(man["ingressi"]["prep"]["percorso"])
    inp = percorso_input if percorso_input is not None else Path(man["ingressi"]["input"]["percorso"])
    ctx = DA.carica_contesto(mercato, prep, p.esame_dal, int(p.sezione("decisione")["passo_tavola_minuti"]))
    # 2. rilancio identico: etichette e Δ in r = 0
    diverse = []
    for c in p.celle(livello, mercato):
        E, _ = ET.calcola_cella(ctx, ET.cfg_cella(p, c))
        if not esiti_uguali(E, Esiti.carica(cartella / "etichette" / f"{c.nome}.parquet")):
            diverse.append(c.nome)
        del E
    IN.carica_X(p, ctx, inp)
    nuove, _ = MI.misura_livello(p, ctx, livello, cartella / "etichette")
    salvate = json.loads((cartella / "misura.json").read_text(encoding="utf-8"))["celle"]
    nuove_j = _nativo(nuove)
    delta_diversi = [n for n in nuove_j if {k: v for k, v in nuove_j[n].items() if k not in SCARTI_DAL_MANIFEST}
                     != {k: v for k, v in salvate[n].items() if k not in SCARTI_DAL_MANIFEST}]
    rilancio = {"etichette_diverse": diverse, "delta_diversi": delta_diversi, "passa": not diverse and not delta_diversi}
    # 3. spostamento e 4. controllo negativo
    v3 = p.sezione("verifica3")
    finali = {f: p.scelta(f).nome for f in p.famiglie_mercato(mercato)}
    spostamento = prova_spostamento(p, ctx, finali, list(tagli if tagli is not None else v3["tagli_spostamento"]))
    primo = p.scelta(p.famiglie_mercato(mercato)[0])
    negativo = controllo_negativo(p, ctx, primo, float(v3["soglia_controllo_negativo"]), int(v3["seme"]))
    # 5. con la ricerca
    rif = sweep if sweep is not None else RF.uscita_sweep(p, obbligatoria=(livello == "esteso" and not prova))
    if rif is None:
        con_ricerca = {"eseguito": False, "motivo": "plateau.uscita_sweep non dichiarato (ammesso solo per prove e livelli diversi dall'esteso)",
                       "passa": True}
    else:
        plateau = json.loads((cartella / "plateau.json").read_text(encoding="utf-8"))
        con_ricerca = {"eseguito": True, "uscita_sweep": str(rif), "etichette": RF.confronta_etichette(p, cartella, rif, mercato, livello),
                       "delta_r0": RF.confronta_delta(p, salvate, rif, mercato, livello)}
        if plateau.get("applicata"):
            con_ricerca["profili"] = RF.confronta_profili(plateau, rif, mercato, livello)
        con_ricerca["passa"] = all(v["passa"] for v in con_ricerca.values() if isinstance(v, dict))
    esito = {"asset": asset, "mercato": mercato, "livello": livello, "prova": prova, "errori": errori, "rilancio_identico": rilancio,
             "prova_dello_spostamento": spostamento, "controllo_negativo": negativo, "con_la_ricerca": con_ricerca,
             "durata_s": round(time.time() - t0, 1)}
    esito["passa"] = bool(not errori and rilancio["passa"] and spostamento["passa"] and negativo["passa"] and con_ricerca["passa"])
    scrivi_json(_nativo(esito), cartella / "verifica.json")
    return esito
