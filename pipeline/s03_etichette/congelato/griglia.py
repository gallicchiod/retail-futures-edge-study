"""Sweep fine, sezione 2.2-2.3 del piano: le griglie dei tre livelli (rapido 39, completo 81, esteso 205), i nomi delle celle, la
decodifica nome -> parametri, la configurazione (oggetto congelato se il nome esiste nel catalogo, altrimenti ``Cfg`` costruita con
gli stessi campi) e i vicini di una cella. Nessuna misura."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from pipeline.s03_etichette.congelato import catalogo_b2 as BC
from pipeline.s03_etichette.congelato import famiglie as FA
from pipeline.s03_etichette.congelato.famiglie import Cfg

ETICHETTE = ("Q", "M", "V", "RVF", "TB")
RUOLO = {"Q": "quando", "M": "quanto", "V": "verso", "RVF": "verso", "TB": "verso"}
BLOCCO = {"Q": "B2", "M": "B2", "V": "B2", "RVF": "B1", "TB": "B1"}
TIPO = {"Q": "B", "V": "B", "M": "C", "RVF": "C", "TB": "O"}
ORIZZONTI = (15, 20, 30, 45, 60)
# assi in ordine di prodotto (esterno -> interno): (parametro, valori dell'esteso, ruolo dell'asse)
ASSI = {
    "Q": (("h", ORIZZONTI, "orizzonte"), ("k", (0.50, 0.60, 0.75, 0.90, 1.00), "soglia")),
    "M": (("h", ORIZZONTI, "orizzonte"),),
    "V": (("h", ORIZZONTI, "orizzonte"), ("k", (0.50, 0.75, 1.00, 1.25, 1.50), "soglia")),
    "RVF": (("h", ORIZZONTI, "orizzonte"),),
    "TB": (("u", (0.50, 0.75, 1.00, 1.25, 1.50), "soglia"), ("H", ORIZZONTI, "orizzonte")),
}
CENTRO_INDICI = {"Q": (2, 2), "M": (2,), "V": (2, 2), "RVF": (2,), "TB": (2, 2)}
# indici di asse ammessi per livello: (asse orizzonte, asse soglia)
_INDICI = {"rapido": {"orizzonte": (1, 2, 3), "soglia": (2,)}, "completo": {"orizzonte": (1, 2, 3), "soglia": (1, 2, 3)},
           "esteso": {"orizzonte": (0, 1, 2, 3, 4), "soglia": (0, 1, 2, 3, 4)}}
LIVELLI = ("rapido", "completo", "esteso")


@dataclass(frozen=True)
class Cella:
    """Una cella della griglia di un'etichetta: famiglia, nome, indici di asse, valori dei parametri."""

    fam: str
    nome: str
    idx: tuple
    par: dict

    @property
    def chiave_pareggio(self) -> tuple:
        """(orizzonte, soglia): a parita' di tutto il resto vince l'orizzonte piu' piccolo, poi la soglia piu' piccola (7.4)."""
        h = self.par.get("h", self.par.get("H"))
        s = self.par.get("k", self.par.get("u", 0.0))
        return (h, s)


def nome(fam: str, par: dict) -> str:
    """``Q_h30_k075``, ``V_h30_k100``, ``M_h30``, ``RVF_h30``, ``TB_u1_H30`` (u = 1,0 e' ``1``), ``TB_u075_H30``."""
    if fam in ("Q", "V"):
        return f"{fam}_h{int(par['h'])}_k{int(round(100 * par['k'])):03d}"
    if fam in ("M", "RVF"):
        return f"{fam}_h{int(par['h'])}"
    if fam == "TB":
        u = float(par["u"])
        us = "1" if u == 1.0 else f"{int(round(100 * u)):03d}"
        return f"TB_u{us}_H{int(par['H'])}"
    raise ValueError(fam)


def decodifica(n: str) -> tuple[str, dict]:
    """Nome -> (famiglia, parametri). ValueError se non si decodifica senza ambiguita'."""
    p = n.split("_")
    fam = p[0]
    try:
        if fam in ("Q", "V") and len(p) == 3 and p[1][0] == "h" and p[2][0] == "k":
            par = {"h": int(p[1][1:]), "k": int(p[2][1:]) / 100.0}
        elif fam in ("M", "RVF") and len(p) == 2 and p[1][0] == "h":
            par = {"h": int(p[1][1:])}
        elif fam == "TB" and len(p) == 3 and p[1][0] == "u" and p[2][0] == "H":
            par = {"u": 1.0 if p[1][1:] == "1" else int(p[1][1:]) / 100.0, "H": int(p[2][1:])}
        else:
            raise ValueError
    except (ValueError, IndexError):
        raise ValueError(f"nome di cella non decodificabile: {n}") from None
    if nome(fam, par) != n:
        raise ValueError(f"nome di cella non canonico: {n}")
    return fam, par


def _prodotto(fam: str, livello: str) -> list[Cella]:
    ass = ASSI[fam]
    ammessi = [[i for i in _INDICI[livello][ruolo] if i < len(vals)] for (_p, vals, ruolo) in ass]
    out: list[Cella] = []

    def rec(k: int, idx: tuple) -> None:
        if k == len(ass):
            par = {ass[j][0]: ass[j][1][idx[j]] for j in range(len(ass))}
            out.append(Cella(fam, nome(fam, par), idx, par))
            return
        for i in ammessi[k]:
            rec(k + 1, idx + (i,))
    rec(0, ())
    return out


def celle_etichetta(fam: str, livello: str) -> list[Cella]:
    """Le celle di un'etichetta a un livello, in ordine di prodotto."""
    if livello not in LIVELLI:
        raise ValueError(livello)
    return _prodotto(fam, livello)


def livello(fam: str, liv: str) -> list[str]:
    """Nomi ordinati delle celle di un'etichetta a un livello."""
    return [c.nome for c in celle_etichetta(fam, liv)]


def centro(fam: str) -> Cella:
    for c in celle_etichetta(fam, "esteso"):
        if c.idx == CENTRO_INDICI[fam]:
            return c
    raise RuntimeError(fam)


def famiglie_mercato(mercato: str) -> tuple[str, ...]:
    return ETICHETTE if mercato == "MGC" else tuple(f for f in ETICHETTE if f != "TB")


def celle(liv: str, mercato: str) -> list[Cella]:
    """Tutte le celle di un livello per un mercato (TB solo MGC), nell'ordine Q, M, V, RVF, TB."""
    return [c for f in famiglie_mercato(mercato) for c in celle_etichetta(f, liv)]


@lru_cache(maxsize=None)
def _nomi_esteso_globali() -> tuple[str, ...]:
    return tuple(c.nome for f in ETICHETTE for c in celle_etichetta(f, "esteso"))


def nomi_esteso_globali() -> list[str]:
    """Lista globale dell'esteso (tutte le famiglie): il campo ``c`` di una ``Cfg`` nuova e' 1000 + la posizione qui."""
    return list(_nomi_esteso_globali())


def vicini(fam: str, idx: tuple, liv: str) -> list[tuple]:
    """Indici dei vicini di ``idx`` nella griglia del livello: differiscono in UN solo asse di UN passo."""
    ins = {c.idx for c in celle_etichetta(fam, liv)}
    out = []
    for a in range(len(idx)):
        for d in (-1, 1):
            n = idx[:a] + (idx[a] + d,) + idx[a + 1:]
            if n in ins:
                out.append(n)
    return out


@lru_cache(maxsize=None)
def _catalogo_congelato() -> dict[str, Cfg]:
    d = dict(FA.per_nome())
    d.update({c.nome: c for c in BC.configurazioni_b2()})
    return d


def cfg(n: str) -> Cfg:
    """Oggetto congelato se il nome esiste nel catalogo (14 nomi), altrimenti ``Cfg`` costruita con gli stessi campi."""
    fam, par = decodifica(n)
    cat = _catalogo_congelato()
    if n in cat and cat[n].fam == fam:
        return cat[n]
    pos = nomi_esteso_globali().index(n)
    return Cfg(n, 1000 + pos, fam, TIPO[fam], par, False, "modello")


def cfg_costruita(n: str) -> Cfg:
    """La ``Cfg`` costruita dai parametri decodificati anche per i nomi congelati (per il confronto del canarino 11)."""
    fam, par = decodifica(n)
    pos = nomi_esteso_globali().index(n)
    return Cfg(n, 1000 + pos, fam, TIPO[fam], par, False, "modello")


def nomi_congelati() -> list[str]:
    cat = _catalogo_congelato()
    return [n for n in nomi_esteso_globali() if n in cat]


CENTRI = tuple(centro(f).nome for f in ETICHETTE)         # Q_h30_k075, M_h30, V_h30_k100, RVF_h30, TB_u1_H30


def cella_per_nome(n: str) -> Cella:
    fam, _ = decodifica(n)
    for c in celle_etichetta(fam, "esteso"):
        if c.nome == n:
            return c
    raise KeyError(n)


def appartiene(n: str, liv: str) -> bool:
    fam, _ = decodifica(n)
    return n in set(livello(fam, liv))
