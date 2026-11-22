"""5.2 Ingressi dello Stadio 5: dalle uscite di goal_train (stadi 1.2, 1.4, 2, 3, 4) al mondo del quanto e del verso, cioè le righe di decisione con le 59 colonne della base
ricca (tutti i mercati) o le 132 colonne (MNQ e MGC: 59 + 69 indicatori + 4 pivot dello zigzag) e le etichette Q, M e V.

* la base ricca di 59 si RICALCOLA con ``pipeline.s04_quando.dati.costruisci_mondo`` (lo stesso codice dello Stadio 4 definitivo; nessun codice nuovo per le colonne vecchie);
* i 69 indicatori sono le colonne di ``input.parquet`` (stadio 2) che non sono già nella base, i 4 pivot sono lo zigzag corretto ``pipeline.s03_etichette.ingressi.colonne_zigzag``;
* le etichette Q e M e le righe di decisione vengono dallo Stadio 3 (via lo Stadio 4); V è letta da ``etichette/V_h30_k100.parquet`` dello Stadio 3 (solo MNQ e MGC);
* le righe, i ts, ``is_test``, ``blocco_interno``, ``y_q``, ``y_m`` e le date dei blocchi devono coincidere al bit con ``C1.parquet`` e ``selezione.json`` dello Stadio 4 (errore
  duro); ``p_cal`` di C1 e la soglia ``q80`` servono alla copertura delle righe operative senza etichetta V.

Ogni lettura filtra ``ts < esame_dal`` in lettura (mai lettura intera e filtro dopo) e controlla il massimo letto: nessuna riga dell'esame 2024-2025 entra in memoria.
"""
from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from pipeline.comune.config import RADICE_REPO, ConfigError, carica, sha256_file
from pipeline.comune.taglio import taglio_ns
from pipeline.s01_dati.s1_2_continui import nome_finestra
from pipeline.s03_etichette.dati import carica_contesto
from pipeline.s04_quando import dati as DA
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s05_quanto_verso.congelato import ingressi as BI
from pipeline.s05_quanto_verso.parametri import Parametri5

ANNI_C1 = "uscite/F{anno}"


class IdentitaC1(ConfigError):
    """Le righe, i ts, i blocchi o le etichette del mondo non coincidono con quelli di ``C1.parquet`` / ``selezione.json`` dello Stadio 4 (KS2)."""


@dataclass(frozen=True)
class Percorsi5:
    """I file che lo Stadio 5 legge per un mercato (asset). Tutti obbligatori (salvo ``etichetta_v``, assente solo per i mercati senza verso): un file mancante è un errore duro."""

    p4: DA.Percorsi4                   # minuto, sessioni, prep, input, etichette Q e M, partner, calendario
    etichetta_v: Path | None           # etichette/V_h30_k100.parquet dello Stadio 3 (None per MES)
    catalogo: Path                     # catalogo.json dello stadio 2 (K7 sui 93 nomi)
    s04: Path                          # cartella di uscita dello Stadio 4 (uscite/F<anno>/C1.parquet, soglie.json, selezione.json)

    def c1(self, anno: int) -> Path:
        return self.s04 / "uscite" / f"F{anno}" / "C1.parquet"

    def soglie_c1(self, anno: int) -> Path:
        return self.s04 / "uscite" / f"F{anno}" / "soglie.json"

    def selezione_c1(self, anno: int) -> Path:
        return self.s04 / "uscite" / f"F{anno}" / "selezione.json"

    def tutti(self, anni: list[int] | None = None) -> dict[str, Path]:
        """{nome: percorso} di ogni file letto (per gli sha256 del manifest)."""
        out = dict(self.p4.tutti())
        out["catalogo"] = self.catalogo
        if self.etichetta_v is not None:
            out["etichetta_v"] = self.etichetta_v
        for a in anni or []:
            out[f"c1_F{a}"], out[f"soglie_c1_F{a}"], out[f"selezione_c1_F{a}"] = self.c1(a), self.soglie_c1(a), self.selezione_c1(a)
        return out


def percorsi_uscite(asset: str, d0, d1, etichette: dict[str, str], p5: Parametri5, partner_minuto: dict[str, Path] | None = None) -> Percorsi5:
    """Percorsi delle uscite di goal_train. ``etichette``: «dati» (1.2), «input» (2), «prep» (1.4), «s03» (3), «s04» (4)."""
    mercato = p5.mercato_di(asset)
    radice = RADICE_REPO / carica(asset).comune["radice_uscite"]
    fin = nome_finestra(d0, d1)
    p4 = DA.percorsi_uscite(asset, d0, d1, etichette, p5.p4, partner_minuto)
    s03 = radice / asset / "s03_etichette" / fin / etichette["s03"] / "etichette"
    return Percorsi5(p4=p4, etichetta_v=s03 / f"{p5.nome_etichetta_v()}.parquet" if p5.con_verso(mercato) else None,
                     catalogo=radice / asset / "2_input" / fin / etichette["input"] / "catalogo.json",
                     s04=radice / asset / "s04_quando" / fin / etichette["s04"])


@dataclass
class Mondo5:
    """Il mondo di decisione di un mercato per lo Stadio 5: ``m`` (``CA.Mondo`` con 59 o 132 colonne, ``yq``, ``ym``) e V_h30_k100 (+1 / -1 / NaN; ``None`` senza verso)."""

    m: "CA.Mondo"
    yv: np.ndarray | None

    @property
    def nome(self) -> str:
        return self.m.nome

    def etichetta(self) -> np.ndarray:
        """Etichetta binaria di V: 1 = su, 0 = giù, NaN = non definita."""
        if self.yv is None:
            raise ConfigError(f"{self.nome}: nessun verso (mercato senza V)")
        return BI.etichetta_binaria("V", self.yv, None, None)

    def etichetta_d2(self) -> np.ndarray:
        """Tre classi d2: +1/-1 = V_h30_k100, 0 = Q = 0, NaN = Q = 1 con V non definita (fuori dall'allenamento)."""
        if self.yv is None:
            raise ConfigError(f"{self.nome}: nessun verso (mercato senza V)")
        return BI.tre_classi(self.yv, self.m.yq)


@dataclass
class Costruito5:
    """Il mondo di un mercato, ciò che serve di C1 per fotografare le righe operative, e (per le verifiche) le serie a minuto e il contesto dello zigzag."""

    mondo: Mondo5
    c1: dict[int, dict]                # anno -> {"p_cal": vettore lungo n (NaN fuori da C1), "q80": float}
    info: dict
    inp: object = None                 # IngressiMinuto (solo con ``tieni_serie``)
    nuove: dict | None = None
    ctx: object = None                 # Contesto dello zigzag (solo con ``tieni_serie`` e verso)
    extra: dict = field(default_factory=dict)


def leggi_etichetta_v(percorso: Path, riga: np.ndarray) -> np.ndarray:
    """``y`` di V_h30_k100 dal file dello Stadio 3, allineata alle righe di decisione (errore duro se le righe non coincidono)."""
    try:
        t = pq.read_table(percorso, columns=["riga", "y"])
    except OSError as e:
        raise ConfigError(f"{percorso}: etichette del verso non leggibili ({e})") from e
    r = t.column("riga").to_numpy(zero_copy_only=False)
    if not np.array_equal(r, riga):
        raise ConfigError(f"{percorso.name}: le righe del file non coincidono con quelle di decisione (Q/M)")
    return t.column("y").to_numpy(zero_copy_only=False).astype(np.float64)


def identita_c1(mondo: CA.Mondo, perc: Percorsi5, anni: list[int], fold: dict[int, int]) -> dict[int, dict]:
    """Righe, ts, ``is_test``, ``blocco_interno``, ``y_q``, ``y_m`` e date dei blocchi del mondo uguali a ``C1.parquet`` e ``selezione.json`` dello Stadio 4, per piega;
    restituisce ``p_cal`` (vettore lungo n) e ``q80`` di C1. Errore duro (``IdentitaC1``) se qualcosa non torna."""
    from pipeline.s05_quanto_verso.calcolo import blocchi_mondo
    chiavi = ("blocco", "righe", "sessioni", "primo_ts", "ultimo_ts", "primo", "ultimo", "embargo_da", "embargo_a")
    out: dict[int, dict] = {}
    for f, anno in fold.items():
        t = pq.read_table(perc.c1(anno))
        riga = t.column("riga").to_numpy()
        pos = np.searchsorted(mondo.riga, riga)
        if riga.size == 0 or pos.max() >= mondo.n or not np.array_equal(mondo.riga[pos], riga) or not np.array_equal(mondo.ts[pos], t.column("ts").to_numpy()):
            raise IdentitaC1(f"F{anno}: righe o ts di C1.parquet non coincidono con quelli del mondo")
        if not (np.array_equal(t.column("y_q").to_numpy(zero_copy_only=False), mondo.yq[pos], equal_nan=True)
                and np.array_equal(t.column("y_m").to_numpy(zero_copy_only=False), mondo.ym[pos], equal_nan=True)):
            raise IdentitaC1(f"F{anno}: y_q o y_m di C1.parquet diverse dalle etichette del mondo")
        rp = CA.righe_piega(mondo, f, mondo.yq)
        blocco = blocchi_mondo(mondo, rp)
        is_test = np.zeros(mondo.n, bool)
        is_test[pos] = t.column("is_test").to_numpy(zero_copy_only=False)
        presente = np.zeros(mondo.n, bool)
        presente[pos] = True
        if not (np.array_equal(blocco[pos], t.column("blocco_interno").to_numpy()) and np.array_equal(is_test[pos], blocco[pos] == 0)
                and np.array_equal(presente, blocco >= 0)):
            raise IdentitaC1(f"F{anno}: blocco_interno o is_test di C1.parquet diversi da quelli del mondo")
        sel = json.loads(perc.selezione_c1(anno).read_text(encoding="utf-8"))["C1"]["blocchi"]
        mine = CA.date_blocchi(mondo, rp)
        if len(mine) != len(sel) or not all({k: a[k] for k in chiavi} == {k: b[k] for k in chiavi} for a, b in zip(mine, sel)):
            raise IdentitaC1(f"F{anno}: le date dei blocchi interni non sono quelle di selezione.json dello Stadio 4")
        p_cal = np.full(mondo.n, np.nan)
        p_cal[pos] = t.column("p_cal").to_numpy(zero_copy_only=False)
        q80 = float(json.loads(perc.soglie_c1(anno).read_text(encoding="utf-8"))["C1"]["q80"])
        out[anno] = {"p_cal": p_cal, "q80": q80, "righe_c1": int(pos.size)}
    return out


def costruisci_mondo5(asset: str, perc: Percorsi5, p5: Parametri5, tieni_serie: bool = False) -> Costruito5:
    """Righe di decisione (quelle dello Stadio 3), 59 colonne (tutti i mercati) o 132 (MNQ, MGC) ed etichette di un asset. Errore duro se le righe, i ts, i nomi delle colonne
    o le identità con C1 non tornano; il massimo ts letto è sotto ``esame_dal``."""
    mercato = p5.mercato_di(asset)
    p4 = p5.p4
    esame_ns = taglio_ns(p5.esame_dal)
    c4 = DA.costruisci_mondo(asset, perc.p4, p4, tieni_serie=tieni_serie)
    mondo = c4.mondo
    info = {"mercato": mercato, "asset": asset, "base_ricca": c4.info, "con_verso": p5.con_verso(mercato)}
    ctx = None
    yv = None
    if p5.con_verso(mercato):
        t = p5.target()
        riga = mondo.riga
        cols = BI.colonne_69(mercato)
        cat = json.loads(perc.catalogo.read_text(encoding="utf-8"))["colonne"]
        X69 = BI.carica_69(asset, perc.p4.input, riga, mondo.ts, esame_ns, cols)
        ctx = carica_contesto(mercato, perc.p4.prep, p5.esame_dal, t.passo_tavola_minuti)
        if int(ctx.D.M.ts.max()) >= esame_ns:
            raise ConfigError(f"{mercato}: riga con istante >= esame_dal in memoria (contesto dello zigzag)")
        piv = BI.pivot_da_contesto(ctx, riga, t.zigzag_x)
        X = np.ascontiguousarray(np.c_[mondo.X, X69, piv]).astype(np.float32)
        colonne = list(mondo.colonne) + cols + list(BI.PIVOT_4)
        BI.controlla_nomi(mercato, colonne, cat)
        yv = leggi_etichetta_v(perc.etichetta_v, riga)
        mondo = dataclasses.replace(mondo, X=X, colonne=colonne)
        info["sha256_etichetta_v"] = sha256_file(perc.etichetta_v)
        if not tieni_serie:
            ctx = None
    if int(mondo.ts.max()) >= esame_ns:
        raise ConfigError(f"{mercato}: riga con istante >= esame_dal in memoria")
    from pipeline.s04_quando.congelato import costanti as C4
    c1 = identita_c1(mondo, perc, p5.anni, C4.ANNO_FOLD)
    info.update(righe=int(mondo.n), colonne=len(mondo.colonne), ts_massimo=int(mondo.ts.max()),
                copertura_V=None if yv is None else float(np.isfinite(yv).mean()), righe_c1={str(a): v["righe_c1"] for a, v in c1.items()},
                sha256={n: sha256_file(f) for n, f in perc.tutti(p5.anni).items()})
    return Costruito5(mondo=Mondo5(m=mondo, yv=yv), c1={a: {"p_cal": v["p_cal"], "q80": v["q80"]} for a, v in c1.items()}, info=info,
                      inp=c4.inp, nuove=c4.nuove, ctx=ctx)
