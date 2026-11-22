"""Le 132 colonne d'ingresso del verso (nomi e ordine), le famiglie per lo SHAP, il mondo di decisione dello Stadio 5, le etichette a tre classi e binarie, le 4
pivot e il confronto al bit delle etichette: funzioni pure di ``research/s05_quanto_verso/b_ingressi.py`` (estratte senza modifiche, SWEEP_PIANO.md 11.5,
classe E/F). Restano nella ricerca la lettura dei file della fase B, la cache del mondo e le colonne di prezzo per la lettura del margine."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from pipeline.s03_etichette.congelato import ingressi_misura as RC
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s05_quanto_verso.congelato import costanti as BC


PREZZO_41 = ("price_change_pct", "high_dist_pct", "low_dist_pct", "rsi", "adx", "plus_di", "minus_di", "stoch_k", "stoch_d", "cci", "williams_r", "roc",
             "bb_percent", "ma_5_dist_pct", "ma_10_dist_pct", "ma_20_dist_pct", "ma_50_dist_pct", "ma_200_dist_pct", "macd_norm", "macd_signal_norm",
             "macd_hist_norm", "vwap_dist_pct", "momentum_atr", "price_change_atr", "l1_r5", "l1_r15", "l1_r60", "l1_r240", "l1_r1380", "l1_clv", "l2_ema8",
             "l2_ema32", "l2_ema128", "l2_ema512", "l2_slope32", "m_dhi1380", "m_dlo1380", "m_dhi6900", "m_dlo6900", "c_r_session", "c_r_prevsession")

VOLUME_2 = ("volume_rel_log", "l1_volrel_mod")

COT_2 = ("e_cot_net", "e_cot_dnet")

PIVOT_4 = ("piv_tipo", "piv_dist", "piv_minuti", "piv_ritr")

ORIZZONTI_X = (1, 15, 60, 240)

ESCLUSA = "o_to_next_macro"

# famiglie per lo SHAP (sezione 2.2): volatilita' propria, partner, orologio e calendario, prezzo/verso, volume, COT, livello 1
FAMIGLIE_SHAP = ("volatilita", "partner", "orologio_calendario", "prezzo_verso", "volume", "cot", "livello1")


def colonne_69(mercato: str) -> list[str]:
    """Le 69 colonne dello step 2 nell'ordine del piano: 41 con segno o livello, volume (2), COT (2), rendimenti dei partner (24)."""
    ret = [f"x_r{h}_{p}" for p in RC.PARTNER_RV60[mercato] for h in ORIZZONTI_X]
    return list(PREZZO_41) + list(VOLUME_2) + list(COT_2) + ret


def nomi_132(mercato: str, h: int = 30) -> list[str]:
    """Le 132 colonne di X, nell'ordine di sezione 2.2 (K7 se diverso)."""
    from pipeline.s04_quando.congelato import colonne_base as BB
    return BB.nomi_base_ricca(mercato, h) + colonne_69(mercato) + list(PIVOT_4)


def controlla_nomi(mercato: str, colonne: list[str], nomi_catalogo: list[str] | None = None) -> None:
    """K7: nome, numero e ordine delle colonne; se e' dato il ``catalogo.json`` (93 nomi) le 69 sono esattamente il catalogo meno le 23 della base e
    ``o_to_next_macro``."""
    attese = nomi_132(mercato)
    if list(colonne) != attese or len(colonne) != BC.N_COLONNE or len(set(colonne)) != len(colonne):
        raise BC.Bloccata(f"K7: {mercato}: colonne di X diverse da quelle dichiarate (132 = 59 + 69 + 4)")
    if nomi_catalogo is not None:
        base23 = set(colonne[:BC.N_BASE_RICCA]) & set(nomi_catalogo)
        if len(nomi_catalogo) != 93 or len(base23) != 23:
            raise BC.Bloccata(f"K7: {mercato}: il catalogo ha {len(nomi_catalogo)} nomi e {len(base23)} comuni con la base (attesi 93 e 23)")
        resto = [c for c in nomi_catalogo if c not in base23 and c != ESCLUSA]
        if sorted(resto) != sorted(colonne_69(mercato)):
            raise BC.Bloccata(f"K7: {mercato}: le 69 colonne non sono il catalogo meno le 23 della base e {ESCLUSA}")


def famiglia_colonne(colonne: list[str], n_livello1: int = 0) -> list[str]:
    """Famiglia SHAP di ogni colonna. 0-58 come ``piega.famiglia_colonne`` (volatilita' propria 0-12, 26-50, 53-55; partner 13-18, 51-52; orologio e
    calendario 19-25, 47, 56-58); 59-99 e 128-131 prezzo/verso; volume e COT per nome; partner (rendimenti) per prefisso ``x_r``; livello 1 dopo le 132."""
    out = []
    for j, c in enumerate(colonne):
        if j >= BC.N_COLONNE:
            out.append("livello1")
        elif j in range(13, 19) or j in (51, 52) or c.startswith("x_r"):
            out.append("partner")
        elif j in range(19, 26) or j in (47, 56, 57, 58):
            out.append("orologio_calendario")
        elif j <= 12 or 26 <= j <= 50 or 53 <= j <= 55:
            out.append("volatilita")
        elif c in COT_2:
            out.append("cot")
        elif c in VOLUME_2:
            out.append("volume")
        else:
            out.append("prezzo_verso")
    return out


@dataclass
class Mondo5:
    """Il mondo di decisione di un mercato per lo Stadio 5: ``m`` (CA.Mondo con 132 colonne, ``yq``, ``ym``), le etichette grezze dei candidati, le
    colonne di prezzo (controlli e margine, NaN nei canarini) e l'impronta di cio' che e' stato letto."""

    m: "CA.Mondo"
    yv: np.ndarray                                   # V_h30_k100: +1 / -1 / NaN
    yrvf: np.ndarray                                 # RVF_h30 continua (NaN dove non definita)
    ytb: np.ndarray | None                           # TB_u1_H30: +1 / -1 / 0 / NaN (solo MGC)
    yv075: np.ndarray                                # V con k = 0,75 (tre classi d1): +1 / -1 / NaN
    px: dict = field(default_factory=dict)           # a1, e (lo[t+1]), c30 (lc[t+30]), lc_t, lc_m30, mid, mult, costo_lato, mezzo_spread, quota, finestra
    info: dict = field(default_factory=dict)

    @property
    def nome(self) -> str:
        return self.m.nome

    def candidati(self) -> tuple[str, ...]:
        return BC.CANDIDATI_DI[self.m.nome]

    def etichetta(self, cand: str) -> np.ndarray:
        """Etichetta binaria del candidato: 1 = su, 0 = giu', NaN = non definita (V: +1/-1; RVF: segno di y, NaN se y = 0; TB: +1/-1, NaN se 0)."""
        return etichetta_binaria(cand, self.yv, self.yrvf, self.ytb)

    def etichetta_d2(self) -> np.ndarray:
        """Tre classi d2: +1/-1 = V_h30_k100, 0 = Q = 0, NaN = Q = 1 con V non definita (fuori dall'allenamento)."""
        return tre_classi(self.yv, self.m.yq)

    def etichetta_d1(self) -> np.ndarray:
        """Tre classi d1 (informazione): +1/-1 = V con k = 0,75; 0 = Q = 0; NaN dove Q = 1 e V non definita."""
        return tre_classi(self.yv075, self.m.yq)


def etichetta_binaria(cand: str, yv: np.ndarray, yrvf: np.ndarray, ytb: np.ndarray | None) -> np.ndarray:
    if cand == "V":
        return np.where(np.isfinite(yv), (yv > 0).astype(float), np.nan)
    if cand == "RVF":
        return np.where(np.isfinite(yrvf) & (yrvf != 0), (yrvf > 0).astype(float), np.nan)
    if cand == "TB":
        if ytb is None:
            raise BC.Bloccata("TB solo su MGC")
        return np.where(np.isfinite(ytb) & (ytb != 0), (ytb > 0).astype(float), np.nan)
    raise ValueError(cand)


def tre_classi(yv: np.ndarray, yq: np.ndarray) -> np.ndarray:
    """+1/-1 dove ``yv`` e' definita, 0 dove ``yq`` = 0, NaN altrove (Q = 1 con V non definita, o Q non definita)."""
    return np.where(np.isfinite(yv), yv, np.where(yq == 0, 0.0, np.nan))


def carica_69(asset: str, perc_input: Path, riga: np.ndarray, ts_riga: np.ndarray, esame_ns: int, colonne: list[str]) -> np.ndarray:
    """Le colonne di ``input.parquet`` (stadio 2) alle righe di decisione, float32, con filtro di lettura ``ts < esame_dal`` (K7 sui nomi)."""
    from pipeline.s03_etichette.dati import controlla_esame, leggi_prep_mascherato
    tab = leggi_prep_mascherato(perc_input, esame_ns, list(colonne))
    ts_in = tab.column("ts").cast("int64").to_numpy()
    controlla_esame(ts_in, esame_ns, f"{asset} input")
    if not np.array_equal(ts_in[riga], ts_riga):
        raise BC.Bloccata(f"K7: {asset}: la griglia di input.parquet non coincide con quella dei prezzi alle righe di decisione")
    out = np.empty((riga.size, len(colonne)), np.float32)
    for j, c in enumerate(colonne):
        out[:, j] = tab.column(c).to_numpy(zero_copy_only=False)[riga]
    return out


def pivot_da_contesto(ctx, riga: np.ndarray, x: float) -> np.ndarray:
    """Le 4 colonne dello zigzag corretto alle righe di decisione: ``pipeline.s03_etichette.ingressi.colonne_zigzag`` (funzioni congelate)."""
    from pipeline.s03_etichette.ingressi import colonne_zigzag
    pf = colonne_zigzag(ctx.D, riga, x)
    return np.stack([pf[c] for c in PIVOT_4], axis=1).astype(np.float32)


def confronta_bit(riga: np.ndarray, y: np.ndarray, percorso: Path) -> dict:
    """K8: le etichette ricalcolate coincidono al bit con il file (``riga``, ``y``) sulle righe comuni."""
    t = pq.read_table(percorso, columns=["riga", "y"])
    r, yr = t.column("riga").to_numpy(zero_copy_only=False), t.column("y").to_numpy(zero_copy_only=False)
    pos = np.searchsorted(r, riga)
    comuni = (pos < r.size) & (r[np.minimum(pos, r.size - 1)] == riga)
    uguali = bool(np.array_equal(y[comuni], yr[pos[comuni]], equal_nan=True))
    return {"file": str(percorso), "righe_comuni": int(comuni.sum()), "righe_file": int(r.size), "identiche_al_bit": uguali}
