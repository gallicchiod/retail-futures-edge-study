"""4.2 Ingressi dello Stadio 4: dalle uscite di goal_train (stadi 1.2, 1.4, 2, 3) al mondo del quando, cioè le righe di decisione con le 59
colonne della base ricca e le due etichette (Q e M).

* **minuto.parquet / sessioni.parquet** (1.2) dell'asset e dei due partner, **prep.parquet** (1.4): serie P e R, sessione, scala atr60: le 32
  colonne nuove si calcolano con ``congelato/colonne_base.calcola32`` (le stesse funzioni della ricerca);
* **input.parquet** (2): le 23 colonne di volatilità e orologio della base di R3; le 3 di calendario noto in anticipo dal solo ``ts``;
* **etichette dello Stadio 3** (Q e M, ``riga`` e ``y``): le righe di decisione e le etichette.

Ogni lettura filtra ``ts < esame_dal`` in lettura (mai lettura intera e filtro dopo) e controlla il massimo letto: nessuna riga dell'esame
2024-2025 entra in memoria.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune.config import RADICE_REPO, ConfigError, carica, sha256_file
from pipeline.comune.taglio import taglio_ns
from pipeline.s01_dati.prep.piantato import Prezzi
from pipeline.s01_dati.s1_2_continui import nome_finestra
from pipeline.s03_etichette.congelato import ingressi_misura as RC
from pipeline.s03_etichette.dati import controlla_esame, leggi_prep_mascherato
from pipeline.s03_etichette.ingressi import colonne_base_23
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import colonne_base as BB
from pipeline.s04_quando.congelato import costanti as BC
from pipeline.s04_quando.parametri import Parametri4

COLONNE_MINUTO = ["ts", "open", "high", "low", "close", "agg_pausa", "sessione", "min_sessione"]
COLONNE_PREP = ["ts", "lo", "lh", "ll", "lc", "atr60_pct", "roll", "contratto_ricerca"]
PASSO_GRIGLIA_MINUTI = 15


@dataclass(frozen=True)
class Percorsi4:
    """I file che lo Stadio 4 legge per un mercato (asset). Tutti obbligatori: un file mancante è un errore duro."""

    minuto: Path
    sessioni: Path
    prep: Path
    input: Path
    etichetta_q: Path
    etichetta_m: Path
    partner_minuto: dict[str, Path]       # asset del partner (ES, NQ, GC) -> minuto.parquet
    calendario: Path

    def tutti(self) -> dict[str, Path]:
        """{nome: percorso} di ogni file letto (per gli sha256 del manifest)."""
        out = {"minuto": self.minuto, "sessioni": self.sessioni, "prep": self.prep, "input": self.input,
               "etichetta_q": self.etichetta_q, "etichetta_m": self.etichetta_m, "calendario": self.calendario}
        out.update({f"minuto_partner_{p}": f for p, f in self.partner_minuto.items()})
        return out


def percorsi_uscite(asset: str, d0, d1, etichette: dict[str, str], p4: Parametri4, partner_minuto: dict[str, Path] | None = None) -> Percorsi4:
    """Percorsi delle uscite di goal_train. ``etichette``: «dati» (1.2), «input» (2), «prep» (1.4), «s03» (3). I minuti dei partner
    sono quelli che passa goal_train (la finestra di ciascun partner); senza, si assume la stessa finestra dell'asset."""
    mercato = p4.mercato_di(asset)
    radice = RADICE_REPO / carica(asset).comune["radice_uscite"]
    fin = nome_finestra(d0, d1)
    t = p4.target()
    partner = {p: radice / p / "1_dati" / fin / etichette["dati"] / "minuto.parquet" for p in BC.PARTNER[mercato]}
    if partner_minuto is not None:
        if set(partner_minuto) != set(partner):
            raise ConfigError(f"{mercato}: partner {sorted(partner_minuto)} diversi da quelli attesi {sorted(partner)}")
        partner = dict(partner_minuto)
    s03 = radice / asset / "s03_etichette" / fin / etichette["s03"] / "etichette"
    return Percorsi4(minuto=radice / asset / "1_dati" / fin / etichette["dati"] / "minuto.parquet",
                     sessioni=radice / asset / "1_dati" / fin / etichette["dati"] / "sessioni.parquet",
                     prep=radice / asset / "3_prep" / fin / etichette["prep"] / "prep.parquet",
                     input=radice / asset / "2_input" / fin / etichette["input"] / "input.parquet",
                     etichetta_q=s03 / f"{t.nome}.parquet", etichetta_m=s03 / f"{t.nome_quanto}.parquet",
                     partner_minuto=partner, calendario=RADICE_REPO / p4.sezione("colonne")["calendario_cme"])


def _num(tab: pa.Table, c: str, tipo=np.float64) -> np.ndarray:
    return tab.column(c).to_numpy(zero_copy_only=False).astype(tipo)


def carica_ingressi_minuto(mercato: str, perc: Percorsi4, esame_ns: int) -> BB.IngressiMinuto:
    """Serie a minuto di un mercato: le stesse letture e conversioni di ``research.s04_quando.b_base.carica_ingressi`` (test di identità al
    bit su dati veri), con i percorsi delle uscite di goal_train e la maschera dell'esame."""
    t_min = leggi_prep_mascherato(perc.minuto, esame_ns, COLONNE_MINUTO)
    t_prep = leggi_prep_mascherato(perc.prep, esame_ns, COLONNE_PREP)
    ts = t_min.column("ts").cast(pa.int64()).to_numpy()
    if not np.array_equal(ts, t_prep.column("ts").cast(pa.int64()).to_numpy()):
        raise ConfigError(f"{mercato}: i ts di minuto.parquet e prep.parquet sono diversi")
    agg = _num(t_min, "agg_pausa")
    o, h, l, c = (np.log(_num(t_min, k)) + agg for k in ("open", "high", "low", "close"))
    contr = t_prep.column("contratto_ricerca").combine_chunks()
    codice = contr.indices.to_numpy(zero_copy_only=False).astype(np.int32)
    atr = _num(t_prep, "atr60_pct") / 100.0
    prezzi = Prezzi(ts=ts, contratto=codice, roll=_num(t_prep, "roll", bool), lo=_num(t_prep, "lo"), lh=_num(t_prep, "lh"),
                    ll=_num(t_prep, "ll"), lc=_num(t_prep, "lc"))
    sess = t_min.column("sessione").cast(pa.int32()).to_numpy().astype(np.int64)
    cal = json.loads(perc.calendario.read_text(encoding="utf-8"))
    t_s = pq.read_table(perc.sessioni, columns=["sessione", "giorno_speciale"])
    chiavi = t_s.column("sessione").cast(pa.int32()).to_numpy().astype(np.int64)
    presenti = np.isin(chiavi, np.unique(sess))                    # solo le sessioni dei minuti letti (maschera dell'esame)
    spec = dict(zip(chiavi[presenti], t_s.column("giorno_speciale").to_numpy(zero_copy_only=False)[presenti]))
    partner = {}
    for p in BC.PARTNER[mercato]:
        tp = leggi_prep_mascherato(perc.partner_minuto[p], esame_ns, ["ts", "close", "agg_pausa"])
        partner[p] = (tp.column("ts").cast(pa.int64()).to_numpy(), np.log(_num(tp, "close")) + _num(tp, "agg_pausa"))
    return BB.IngressiMinuto(ts=ts, o=o, h=h, l=l, c=c, lo_r=prezzi.lo, lc_r=prezzi.lc, sess=sess, min_sess=_num(t_min, "min_sessione"),
                             atr60=atr, prezzi=prezzi, partner=partner, cal=cal, gruppo=BC.GRUPPO_CALENDARIO[mercato],
                             speciale={int(k): bool(v) for k, v in spec.items()})


def etichette_stadio3(perc: Percorsi4, esame_ns: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(riga, y_q, y_m) dai file dello Stadio 3: le due liste di righe devono coincidere."""
    tq = leggi_prep_mascherato_riga(perc.etichetta_q)
    tm = leggi_prep_mascherato_riga(perc.etichetta_m)
    rq, rm = tq.column("riga").to_numpy(), tm.column("riga").to_numpy()
    if not np.array_equal(rq, rm):
        raise ConfigError(f"le righe delle etichette Q e M dello Stadio 3 non coincidono ({perc.etichetta_q.name}, {perc.etichetta_m.name})")
    if rq.size == 0 or not np.all(np.diff(rq) > 0):
        raise ConfigError(f"{perc.etichetta_q.name}: la chiave «riga» è vuota o non strettamente crescente")
    return rq.astype(np.int64), tq.column("y").to_numpy(zero_copy_only=False).astype(np.float64), \
        tm.column("y").to_numpy(zero_copy_only=False).astype(np.float64)


def leggi_prep_mascherato_riga(percorso: Path) -> pa.Table:
    """Colonne ``riga`` e ``y`` di un file di etichette (chiave ``riga`` unica, nessun istante: la maschera dell'esame è già nella
    lista delle righe, che nasce da prep.parquet mascherato)."""
    try:
        return pq.read_table(percorso, columns=["riga", "y"])
    except OSError as e:
        raise ConfigError(f"{percorso}: etichette dello Stadio 3 non leggibili ({e})") from e


def base_r3(p4: Parametri4, mercato: str, perc: Percorsi4, ts_minuto: np.ndarray, riga: np.ndarray, esame_ns: int) -> np.ndarray:
    """Le 26 colonne della base di R3 (float32): le 23 di volatilità e orologio da ``input.parquet`` e le 3 di calendario noto in anticipo
    dal solo ``ts`` (le stesse di ``pipeline.s03_etichette.ingressi.carica_X``, che sono le prime 26 colonne di X di R3)."""
    p3 = p4.p3
    base = colonne_base_23(p3, mercato)
    cal = list(p3.sezione("ingressi")["calendario"])
    atteso = list(RC.colonne_base_attese(mercato))
    if base + cal != atteso:
        raise ConfigError(f"{mercato}: le 26 colonne della config ({base + cal}) non sono quelle della base di R3 ({atteso})")
    tab = leggi_prep_mascherato(perc.input, esame_ns, base)
    ts_in = tab.column("ts").cast("int64").to_numpy()
    if ts_in.size != ts_minuto.size or not np.array_equal(ts_in, ts_minuto):
        raise ConfigError(f"{mercato}: la griglia di input.parquet non coincide con quella di prep.parquet")
    controlla_esame(ts_in, esame_ns, f"{mercato} input")
    X = np.full((riga.size, len(atteso)), np.nan, np.float32)
    for j, c in enumerate(base):
        X[:, j] = tab.column(c).to_numpy(zero_copy_only=False)[riga]
    del tab
    cal_vals = RC.colonne_calendario(ts_minuto[riga])
    for k in range(len(cal)):
        X[:, len(base) + k] = cal_vals[:, k]
    return X


@dataclass
class Costruito:
    """Il mondo di un mercato e, per le verifiche, le serie a minuto e le 32 colonne nuove (pesanti: si lasciano cadere dopo l'uso)."""

    mondo: CA.Mondo
    inp: BB.IngressiMinuto | None
    nuove: dict | None
    info: dict


def costruisci_mondo(asset: str, perc: Percorsi4, p4: Parametri4, tieni_serie: bool = False) -> Costruito:
    """Righe di decisione (quelle dello Stadio 3), 59 colonne e due etichette di un asset. Errore duro se le righe, i ts o le colonne non
    tornano; il massimo ts letto è sotto ``esame_dal``."""
    mercato = p4.mercato_di(asset)
    esame_ns = taglio_ns(p4.esame_dal)
    t = p4.target()
    inp = carica_ingressi_minuto(mercato, perc, esame_ns)
    controlla_esame(inp.ts, esame_ns, f"{mercato} minuti")
    riga, yq, ym = etichette_stadio3(perc, esame_ns)
    if int(riga.max()) >= inp.ts.size:
        raise ConfigError(f"{mercato}: righe delle etichette oltre la fine dei minuti letti ({int(riga.max())} >= {inp.ts.size})")
    if not np.all(((inp.ts[riga] // BC.NS_MIN) % 60) % PASSO_GRIGLIA_MINUTI == 0):
        raise ConfigError(f"{mercato}: righe di decisione fuori dalla griglia di {PASSO_GRIGLIA_MINUTI} minuti")
    nuove = BB.calcola32(inp, mercato, t.h, t.k)
    colonne = BB.nomi_base_ricca(mercato, t.h)
    b26 = base_r3(p4, mercato, perc, inp.ts, riga, esame_ns)
    X = BB.compone_base(b26, inp.atr60, nuove, riga, colonne)
    mondo = CA.Mondo(nome=mercato, id=p4.id_mercato(mercato), ts=inp.ts[riga], riga=riga, sessione=inp.sess[riga].astype("datetime64[D]"),
                     X=X, colonne=colonne, yq=yq, ym=ym, h=t.h, k=t.k, min_sess=inp.min_sess[riga])
    info = {"mercato": mercato, "righe_minuto": int(inp.ts.size), "righe_decisione": int(riga.size), "colonne": len(colonne),
            "ts_massimo": int(inp.ts.max()), "yq_valide": int(np.isfinite(yq).sum()), "ym_valide": int(np.isfinite(ym).sum()),
            "sha256": {n: sha256_file(f) for n, f in perc.tutti().items()}}
    return Costruito(mondo=mondo, inp=inp if tieni_serie else None, nuove=nuove if tieni_serie else None, info=info)
