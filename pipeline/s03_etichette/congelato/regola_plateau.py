"""Sweep fine, sezione 7 del piano: la regola del plateau di Dennis in forma operativa. Funzioni pure su matrici gia' misurate.

Una ``cella`` e' un dict con: ``dpf`` (5,) incremento per piega in r = 0, ``mis`` (5,) bool pieghe misurabili, ``delta`` (media sulle pieghe
misurabili), ``sigma`` (deviazione standard del null), ``ok`` (misurabile: almeno 4 pieghe e null valido). Una griglia di un mercato
e' ``{idx: cella}`` con ``idx`` tupla di indici di asse; ``vic(idx)`` restituisce i vicini nel livello considerato."""
from __future__ import annotations

from typing import Callable

import numpy as np

TOLL = 3.0
MIN_FOLD = 4

PLATEAU, PENDIO, PICCO, NON_VALUTABILE = "PLATEAU", "PENDIO", "PICCO_ISOLATO", "NON_VALUTABILE"


def cella(dpf, mis, delta, sigma, ok=True) -> dict:
    dpf = np.asarray(dpf, float)
    mis = np.asarray(mis, bool)
    return {"dpf": dpf, "mis": mis, "delta": float(delta), "sigma": float(sigma),
            "ok": bool(ok and mis.sum() >= MIN_FOLD and np.isfinite(delta) and np.isfinite(sigma))}


def misurabile(c: dict | None) -> bool:
    return c is not None and bool(c["ok"])


def pieghe_vinte(a: dict, b: dict) -> tuple[int, int]:
    """(pieghe in cui a > b strettamente, pieghe comuni misurabili)."""
    comune = a["mis"] & b["mis"]
    return int(np.sum(a["dpf"][comune] > b["dpf"][comune])), int(comune.sum())


def batte(a: dict, b: dict) -> bool:
    """``a`` batte ``b``: entrambe misurabili, almeno 4 pieghe comuni, vinte almeno 4 e almeno (comuni - 1); il pareggio non conta."""
    if not (misurabile(a) and misurabile(b)):
        return False
    v, n = pieghe_vinte(a, b)
    return n >= MIN_FOLD and v >= MIN_FOLD and v >= n - 1


def tolleranza(a: dict, b: dict) -> float:
    return TOLL * max(a["sigma"], b["sigma"])


def simili(a: dict, b: dict) -> bool:
    """|Delta_a - Delta_b| <= 3 * max(sigma_a, sigma_b); celle non misurabili: mai simili."""
    return misurabile(a) and misurabile(b) and abs(a["delta"] - b["delta"]) <= tolleranza(a, b)


def profilo(g: dict, c0: tuple, vic: Callable[[tuple], list]) -> str:
    """NON_VALUTABILE, PICCO_ISOLATO, PLATEAU o PENDIO (7.3, in quest'ordine)."""
    N = vic(c0)
    centro = g.get(c0)
    if not misurabile(centro) or not N or any(not misurabile(g.get(n)) for n in N):
        return NON_VALUTABILE
    if all(batte(centro, g[n]) and centro["delta"] - g[n]["delta"] > tolleranza(centro, g[n]) for n in N):
        return PICCO
    if all(simili(centro, g[n]) for n in N):
        return PLATEAU
    return PENDIO


def plateau_largo(g: dict, c0: tuple, blocco: list[tuple]) -> bool:
    """Informazione (esteso): tutte le celle del blocco del completo sono simili al centro."""
    return bool(blocco) and all(simili(g[c0], g[b]) for b in blocco if b in g) and all(b in g for b in blocco)


def candidato(g: dict, c0: tuple, n: tuple, vic: Callable[[tuple], list]) -> tuple[bool, str]:
    """``n`` e' candidato: batte il centro, ha altri vicini, tutti misurabili e simili a lui. Ritorna (esito, motivo)."""
    if not batte(g[n], g[c0]):
        return False, "non batte il centro"
    altri = [x for x in vic(n) if x != c0]
    if not altri:
        return False, "non verificabile: nessun altro vicino"
    if any(not misurabile(g.get(x)) for x in altri):
        return False, "un altro vicino non misurabile"
    if not all(simili(g[n], g[x]) for x in altri):
        return False, "un altro vicino non simile"
    return True, "candidato"


def decisione(per_mercato: dict[str, dict], c0: tuple, vic: Callable[[tuple], list], chiave: Callable[[tuple], tuple],
              blocco_largo: Callable[[], list] | None = None) -> dict:
    """Decisione di un'etichetta (7.4-7.5). ``per_mercato``: {mercato: griglia}. Con un solo mercato (TB) il centro si tiene sempre.
    Restituisce {decisione, adotta, riserva, note, profili, candidati, battono_centro, pieghe_vinte}."""
    mercati = list(per_mercato)
    prof = {m: profilo(per_mercato[m], c0, vic) for m in mercati}
    N = vic(c0)
    cand: dict[str, list] = {m: [] for m in mercati}
    batt: dict[str, list] = {m: [] for m in mercati}
    motivi: dict[str, dict] = {m: {} for m in mercati}
    for m in mercati:
        g = per_mercato[m]
        if not misurabile(g.get(c0)):
            continue
        for n in N:
            if not misurabile(g.get(n)):
                motivi[m][n] = "non misurabile"
                continue
            if batte(g[n], g[c0]):
                batt[m].append(n)
            ok, mot = candidato(g, c0, n, vic)
            motivi[m][n] = mot
            if ok:
                cand[m].append(n)
    note = []
    if any(p == NON_VALUTABILE for p in prof.values()):
        note.append("non valutabile: " + ", ".join(m for m, p in prof.items() if p == NON_VALUTABILE))
    riserva = any(p == PICCO for p in prof.values())
    adotta = None
    comuni = [n for n in N if all(n in cand[m] for m in mercati)] if len(mercati) >= 2 else []
    vinte = {}
    if comuni:
        vinte = {n: int(sum(pieghe_vinte(per_mercato[m][n], per_mercato[m][c0])[0] for m in mercati)) for n in comuni}
        adotta = sorted(comuni, key=lambda n: (-vinte[n], chiave(n)))[0]
    if adotta is None:
        for n in N:
            if all(n in batt[m] for m in mercati) and len(mercati) >= 1:
                note.append(f"pendio verso {n}")
        if len(mercati) < 2:
            note.append("un solo mercato: la regola non decide (7.5)")
    return {"decisione": "ADOTTA" if adotta is not None else "MANTIENI", "adotta": adotta, "riserva": bool(riserva), "note": note,
            "profili": prof, "candidati": cand, "battono_centro": batt, "motivi": motivi, "pieghe_vinte_sui_mercati": vinte}


def griglia_da_matrici(idx_celle: list[tuple], dpf: np.ndarray, mis: np.ndarray, delta: np.ndarray, sigma: np.ndarray,
                       ok: np.ndarray) -> dict:
    """Griglia {idx: cella} da matrici allineate a ``idx_celle``."""
    return {idx: cella(dpf[i], mis[i], delta[i], sigma[i], ok[i]) for i, idx in enumerate(idx_celle)}
