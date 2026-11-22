"""Verifiche dello step 3 dopo una corsa ufficiale: rilancio al bit, spostamento al bit dai grezzi, controlli ripetuti.

* Rilancio: ``prep.parquet`` ricalcolato dagli stessi file, per blocchi, e confrontato per sha (a flusso, senza copia
  su disco); i sette controlli sul bersaglio piantato ricalcolati e confrontati con ``controlli.json``. I controlli
  sono l'unico calcolo di questo modulo che guarda avanti: si rifanno con lo stesso filtro della corsa (solo righe con
  istante < ``comune.json → prep.controlli_fino_a``, nota di chiarimento del 18/10/2026, B4) e la verifica si ferma,
  prima di rifarli, se l'istante in config non è quello registrato nel manifesto. Il rilancio e lo spostamento
  ricalcolano solo le colonne di prep, che usano righe ≤ t.
* Spostamento: per ogni istante T lo step 1 dell'asset si rifà con i soli dati esistenti in T, poi le colonne di prep;
  le righe di questo calcolo devono coincidere al bit con quelle della corsa intera (mancano solo i minuti riempiti di
  un buco ancora aperto in T). I tagli cadono dove la causalità di prep è più fragile: il cambio del contratto
  negoziato, il cambio dell'instrument delle quote, il roll del contratto di ricerca, il cambio d'ora, un buco corto.

Tagli dichiarati e righe dei controlli (nota di chiarimento del 18/10/2026, NOTA2 D6, e rilievo della revisione). Ai
tagli di ``punti_di_taglio`` si aggiungono, in coda e nell'ordine della config, quelli di ``comune.json →
verifica.tagli_aggiuntivi`` (vedi ``pipeline/s01_dati/s1_3_controlli.py``). Il manifesto registra quante righe sono entrate nei
controlli (``controlli_fino_a.righe_nei_controlli``): la verifica le riconta nel ricalcolo dei controlli e le
confronta, e una differenza la fa fallire (voce ``righe_nei_controlli`` del file della verifica: manifesto,
ricalcolate, uguali).

Oscuramento (NOTA3 F14, NOTA2 D3.2). Ogni rilancio dello step 3 (quello intero e quelli troncati) riceve l'istante
``comune.json → conferma.oscura_prezzi_dal`` (``oscura_prezzi_dal_ns``, chiave obbligatoria): un controllo che fallisce non
stampa le tariffe minime e massime delle righe da quell'istante in poi, come nella corsa ufficiale. La chiave si legge
prima di ogni ricalcolo.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.s01_dati import s1_2_continui as S1
from pipeline.s02_ingressi import step2_input as S2
from pipeline.s01_dati import s1_4_prezzi_costi as S3
from pipeline.comune.calendario import NS_MIN
from pipeline.comune.config import Config, ConfigError, sha256_file
from pipeline.comune.manifesto import scrivi_json, versione_codice
from pipeline.s01_dati.s1_2_continui import oscura_prezzi_dal_ns
from pipeline.s01_dati.s1_3_controlli import tagli_dichiarati, unisci_tagli
from pipeline.s02_ingressi.verifica2 import _confronta, _etichetta, _ts


def punti_di_taglio(ing: S3.Ingressi3, prep: pa.Table, contratti: list[dict]) -> list[tuple[str, int]]:
    """Istanti T scelti dai dati e dal calendario del contratto negoziato."""
    ts = _ts(prep)
    punti = []
    uscite = [c for c in contratti if c["uscita_ns"] is not None and ts[0] < int(c["uscita_ns"]) <= ts[-1]]
    # la prima, quella centrale e l'ultima: sulla storia intera sono 44, e ogni taglio rifà lo step 1 fino a T
    scelte = [uscite[k] for k in sorted({0, len(uscite) // 2, len(uscite) - 1})] if uscite else []
    for c in scelte:
        u = int(c["uscita_ns"])
        punti += [(f"subito prima dell'uscita da {c['contratto']}", u), (f"subito dopo l'uscita da {c['contratto']}",
                                                                       u + 2 * NS_MIN)]
    q = prep.column("contratto_quote").cast(pa.string()).to_numpy(zero_copy_only=False)
    pieni = np.flatnonzero(q != "")
    cambi = pieni[1:][q[pieni[1:]] != q[pieni[:-1]]]
    if cambi.size:
        punti += [("al riconoscimento del nuovo contratto delle quote", int(ts[cambi[0]]) + NS_MIN),
                  ("dieci minuti dopo il riconoscimento del nuovo contratto delle quote", int(ts[cambi[0]]) + 10 * NS_MIN)]
    r = np.flatnonzero(prep.column("roll").to_numpy(zero_copy_only=False))
    if r.size:
        punti.append(("subito dopo il roll del contratto di ricerca", int(ts[r[0]]) + NS_MIN))
    locali = pd.DatetimeIndex(ts.astype("datetime64[ns]"), tz="UTC").tz_convert(ing.cfg.calendario["fuso"])
    scarto = np.array([x.utcoffset().total_seconds() for x in locali])
    cambio = np.flatnonzero(np.diff(scarto) != 0)
    if cambio.size:
        punti.append(("un'ora dopo la riapertura col nuovo orario", int(ts[cambio[0] + 1]) + 60 * NS_MIN))
    riemp = prep.column("riempito").to_numpy(zero_copy_only=False)
    corsa = np.flatnonzero(riemp[:-1] & riemp[1:] & (ts[:-1] >= ts[0] + 7 * 86_400 * 1_000_000_000))
    if corsa.size:
        punti.append(("dentro un buco corto ancora aperto", int(ts[corsa[0]]) + 2 * NS_MIN))
    punti.append(("metà della finestra", int(ts[ts.size // 2]) + NS_MIN))
    return punti


def stesso_filtro_della_corsa(man: dict, cfg: Config) -> None:
    """Errore duro se l'istante ``prep.controlli_fino_a`` della config non è quello con cui la corsa ha calcolato i
    controlli (manifesto, voce ``controlli_fino_a``). Senza questo arresto la verifica potrebbe rifare i controlli su
    righe che la corsa non ha usato: un calcolo che guarda avanti sul periodo chiuso, fatto prima di accorgersene. Un
    manifesto senza la voce viene da un codice precedente al filtro e non si verifica con questo."""
    try:
        registrato = int(man["controlli_fino_a"]["ns_utc"])
    except (KeyError, TypeError, ValueError) as e:
        raise ConfigError("il manifesto della corsa non registra controlli_fino_a: uscite di un codice precedente al "
                          "filtro dei controlli, da rifare con quello nuovo") from e
    attuale = S3.controlli_fino_a_ns(cfg)
    if registrato != attuale:
        raise ConfigError(f"prep.controlli_fino_a della config ({pd.Timestamp(attuale, tz='UTC')}) diverso da quello della "
                          f"corsa ({pd.Timestamp(registrato, tz='UTC')}): i controlli non si rifanno con un filtro diverso")


def righe_registrate(man: dict) -> int:
    """Righe entrate nei controlli secondo il manifesto della corsa (``controlli_fino_a.righe_nei_controlli``); errore
    duro se la voce manca o non è un intero non negativo (uscite di un codice precedente alla voce)."""
    try:
        righe = man["controlli_fino_a"]["righe_nei_controlli"]
    except (KeyError, TypeError) as e:
        raise ConfigError("il manifesto della corsa non registra controlli_fino_a.righe_nei_controlli: uscite di un "
                          "codice precedente alla voce, da rifare con quello nuovo") from e
    if isinstance(righe, bool) or not isinstance(righe, int) or righe < 0:
        raise ConfigError(f"controlli_fino_a.righe_nei_controlli del manifesto vale {righe!r}: serve un intero ≥ 0")
    return righe


def rifai_controlli_e_righe(ing: S3.Ingressi3, p_prep: Path, man: dict, cartella: Path) -> tuple[bool, int]:
    """I sette controlli ricalcolati dal file della corsa, con lo stesso filtro dell'esecuzione (``controlli_dal_file``),
    e confrontati con ``controlli.json`` della cartella; restituisce (controlli uguali, righe entrate nei controlli).
    Se il rilancio coincide al bit, è lo stesso contenuto; le righe vanno confrontate con quelle del manifesto
    (``righe_registrate``)."""
    stesso_filtro_della_corsa(man, ing.cfg)
    ctrl, righe = S3.controlli_dal_file(ing.cfg, p_prep, ing.p_input, ing.p_catalogo, ing.d0, man["mese_dei_controlli"],
                                        ing.p_input.parent / "verifica.json")
    salvati = json.loads((cartella / "controlli.json").read_text(encoding="utf-8"))
    return json.loads(json.dumps(ctrl, sort_keys=True, default=str)) == salvati, righe


def rifai_controlli(ing: S3.Ingressi3, p_prep: Path, man: dict, cartella: Path) -> bool:
    """Come ``rifai_controlli_e_righe``, ma solo l'esito del confronto dei controlli con ``controlli.json``."""
    return rifai_controlli_e_righe(ing, p_prep, man, cartella)[0]


def verifica(asset: str, d0: dt.date, d1: dt.date, dati: str, input_: str, cartella: Path) -> dict:
    """Rilancio, controlli ripetuti e spostamento; scrive ``verifica.json`` accanto alle uscite ufficiali.

    I tagli sono quelli di ``punti_di_taglio`` più i dichiarati in config (``tagli_dichiarati``, in coda). Il filtro
    dei controlli, le righe registrate nel manifesto, l'istante di oscuramento e i tagli dichiarati si controllano prima
    di ogni ricalcolo; il numero di righe entrate nei controlli ricalcolati deve essere quello del manifesto."""
    man = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
    if man.get("esito") != "passa":
        raise ConfigError(f"{cartella}: la corsa ufficiale non è passata")
    p_prep = cartella / "prep.parquet"
    if sha256_file(p_prep) != man["uscite"]["prep.parquet"]["sha256"]:
        raise ConfigError("prep.parquet diverso dal suo manifesto")
    ing = S3.prepara(asset, d0, d1, dati, input_, ufficiale=not man.get("prova"))
    stesso_filtro_della_corsa(man, ing.cfg)       # prima di ogni ricalcolo: il rilancio dura minuti
    registrate = righe_registrate(man)
    oscura = oscura_prezzi_dal_ns(ing.cfg)
    dichiarati = tagli_dichiarati(ing.cfg)
    unisci_tagli([], dichiarati, lambda: _ts(pq.read_table(p_prep, columns=["ts"])))     # fuori dai dati: subito
    calc = S3.calcola_da(ing, oscura)
    rifatto = S3.scrivi_a_flusso(calc.blocchi, None)
    contratti = calc.costi.contratti
    del calc
    rilancio = {"sha256": rifatto.sha256, "uguale_al_manifesto": rifatto.sha256 == man["uscite"]["prep.parquet"]["sha256"]}
    # i controlli si ricalcolano sul file ufficiale, con il filtro della corsa; le righe che vi entrano, come registrate
    controlli_uguali, ricalcolate = rifai_controlli_e_righe(ing, p_prep, man, cartella)
    righe = {"manifesto": registrate, "ricalcolate": ricalcolate, "uguali": ricalcolate == registrate}
    # spostamento sotto il tetto di 3 GB: lo step 1 si rifà fino a T (le colonne cumulate partono dall'inizio), i
    # costi si rifanno su tutta la finestra fino a T (il riconoscimento delle quote ha memoria), e si confrontano le
    # righe del solo blocco che contiene T con quelle ufficiali dello stesso blocco
    prep = pq.read_table(p_prep, columns=["ts", "contratto_quote", "roll", "riempito"])
    punti = unisci_tagli(punti_di_taglio(ing, prep, contratti), dichiarati, lambda: _ts(prep))
    del prep
    pb = ing.cfg.comune["input"]["blocchi"]
    tagli = []
    for descr, fino in punti:
        # lo step 1 troncato si scrive in un file temporaneo e lo step 3 lo rilegge a blocchi, come nella corsa: in
        # memoria non stanno insieme gli ingressi dello step 1, la sua tabella e il calcolo dei costi (tetto 3 GB)
        i1 = S1.prepara(asset, d0, d1)
        d1_t = min(_etichetta(i1.cal, fino), d1)
        minuto = S1.calcola_da(dataclasses.replace(i1, d1=d1_t), fino_ns=fino).minuto.select(S3.COLONNE_1)
        del i1
        with tempfile.TemporaryDirectory() as tmp:
            p_tr = Path(tmp) / "minuto_troncato.parquet"
            p_tr.write_bytes(S1.a_parquet(minuto))
            del minuto
            calc_t = S3.calcola(ing.cfg, S3.fonte_da_file(p_tr), ing.tariffa, ing.cal, d0, d1_t, ing.taglio,
                                oscura)
            parz = None
            for parz in calc_t.blocchi:      # si consuma tutto (i controlli finali del calcolo), si tiene l'ultimo
                pass
            del calc_t
        b = S2.blocchi(d0, d1_t, int(pb["mesi"]), int(pb["riscaldamento_giorni"]))[-1]
        piena = pq.read_table(p_prep, filters=[("sessione", ">=", b.inizio), ("sessione", "<=", d1_t)])
        esito = _confronta(piena, parz, fino)
        ts_p = _ts(piena)
        assenti = (ts_p < fino) & (np.arange(ts_p.size) >= esito["righe_confrontate"])
        riemp = piena.column("riempito").to_numpy(zero_copy_only=False)
        esito["di_cui_minuti_riempiti_di_un_buco_aperto"] = int((assenti & riemp).sum())
        esito["blocco"] = [str(b.inizio), str(b.fine)]
        tagli.append({"punto": descr, "T_utc": str(pd.Timestamp(fino, tz="UTC")), **esito})
        del piena, parz
    codice = versione_codice()
    esito = {"step": S3.NOME_STEP, "asset": asset, "finestra": [str(d0), str(d1)], "cartella": str(cartella),
             "commit_delle_uscite": man["codice"]["commit"], "commit_della_verifica": codice["commit"],
             "albero_pulito_alla_verifica": codice["albero_pulito"], "rilancio": rilancio,
             "controlli_fino_a": man["controlli_fino_a"],
             "controlli_ricalcolati_uguali": controlli_uguali, "righe_nei_controlli": righe, "spostamento": tagli,
             "passa": rilancio["uguale_al_manifesto"] and controlli_uguali and righe["uguali"]
             and all(t["identiche_al_bit"] and t["righe_prima_di_T_assenti"] == t["di_cui_minuti_riempiti_di_un_buco_aperto"]
                     for t in tagli)}
    scrivi_json(esito, cartella / "verifica.json")
    return esito
