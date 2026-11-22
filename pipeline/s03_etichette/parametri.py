"""3.1 Parametri dello Stadio 3: lettura sigillata di ``pipeline/config/s03_etichette.json``, griglie dei tre livelli
(rapido / completo / esteso, identiche a SWEEP_PIANO.md sezione 2.2), nomi delle celle e configurazioni (``Cfg``) delle
funzioni congelate della ricerca.

Nessun default: una chiave assente è un errore duro (``Nodo``), un asse la cui metà non coincide col valore scelto è un
errore duro, un livello sconosciuto è un errore duro. Il sigillo del file sta in ``pipeline/sigilli.json``.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pipeline.comune.config import CARTELLA_CONFIG, ConfigError, Nodo, carica_json, sha256_file, verifica_sigilli
from pipeline.s03_etichette.congelato import ingressi_misura as RC
from pipeline.s03_etichette.congelato import griglia as SG
from pipeline.s03_etichette.congelato import famiglie as FA
from pipeline.s03_etichette.congelato import modello as MO

FILE_CONFIG = CARTELLA_CONFIG / "s03_etichette.json"
LIVELLI = ("rapido", "completo", "esteso")
# ordine delle famiglie nella lista globale dell'esteso (sw_griglia.ETICHETTE): il campo ``c`` di una Cfg nuova è
# 1000 + la posizione qui; nessuna funzione congelata lo legge
FAMIGLIE = ("Q", "M", "V", "RVF", "TB")
TIPO = SG.TIPO          # tipi e blocchi delle famiglie: quelli della ricerca (sw_griglia), non una copia
BLOCCO = SG.BLOCCO


@dataclass(frozen=True)
class Cella:
    """Una cella della griglia di un'etichetta: famiglia, nome, indici di asse, valori dei parametri."""

    fam: str
    nome: str
    idx: tuple
    par: dict

    @property
    def chiave_pareggio(self) -> tuple:
        """(orizzonte, soglia): a parità di tutto il resto vince l'orizzonte più piccolo, poi la soglia più piccola."""
        h = self.par["h"] if "h" in self.par else self.par["H"]
        s = self.par["k"] if "k" in self.par else self.par.get("u", 0.0)
        return (h, s)


def nome_cella(fam: str, par: dict) -> str:
    """``Q_h30_k075``, ``V_h30_k100``, ``M_h30``, ``RVF_h30``, ``TB_u1_H30``, ``TB_u075_H30``: la funzione della ricerca."""
    try:
        return SG.nome(fam, par)
    except (ValueError, KeyError) as e:
        raise ConfigError(f"famiglia o parametri sconosciuti: {fam} {par}") from e


def decodifica_nome(n: str) -> tuple[str, dict]:
    """Nome -> (famiglia, parametri); errore duro se non si decodifica senza ambiguità o non è canonico."""
    try:
        return SG.decodifica(n)
    except (ValueError, KeyError, IndexError) as e:
        raise ConfigError(str(e) if str(e) else f"nome di cella non decodificabile: {n}") from e


class Parametri:
    """Il file dei parametri letto e controllato; espone etichette finali, griglie e celle."""

    def __init__(self, percorso: Path = FILE_CONFIG, verifica_sigillo: bool = True,
                 controlla_costanti_ricerca: bool = True) -> None:
        """``verifica_sigillo=False`` e ``controlla_costanti_ricerca=False`` solo nei test (variante non sigillata, soglie
        rilassate su serie sintetiche piccole)."""
        self.controlla_costanti_ricerca = controlla_costanti_ricerca
        self.percorso = percorso
        if verifica_sigillo:
            verifica_sigilli({"s03_etichette": percorso})
        self.sha256 = sha256_file(percorso)
        self.nodo = carica_json(percorso)
        self._controlla()

    # -- sezioni
    @property
    def dati(self) -> dict:
        return self.nodo.dati

    def sezione(self, nome: str) -> Nodo:
        return self.nodo[nome]

    @property
    def livello_predefinito(self) -> str:
        liv = self.nodo["livello_predefinito"]
        if liv not in LIVELLI:
            raise ConfigError(f"livello_predefinito «{liv}» sconosciuto")
        return liv

    def mercato_di(self, asset: str) -> str:
        return self.nodo["mercati"][asset]

    @property
    def esame_dal(self) -> str:
        return self.nodo["esame_dal"]

    # -- griglie
    def _asse(self, fam: str, k: int, livello: str) -> list:
        parametro, ruolo = self.nodo["etichette"][fam]["assi"][k]
        return list(self.nodo["griglie"][ruolo][livello])

    def valori_scelti(self, fam: str) -> dict:
        """Il valore scelto di un'etichetta: un puntatore DENTRO la griglia dichiarata (che non cambia)."""
        return dict(self.nodo["etichette"][fam]["valore_scelto"].dati)

    def famiglie_mercato(self, mercato: str) -> tuple[str, ...]:
        return tuple(f for f in FAMIGLIE if mercato in self.nodo["etichette"][f]["mercati"])

    def centro(self, fam: str) -> Cella:
        """Il centro della griglia FISSA (elemento di mezzo di ogni asse dell'esteso): dove la regola del plateau si applica,
        come nello sweep. Non dipende dal valore scelto."""
        assi = self.nodo["etichette"][fam]["assi"]
        par = {a[0]: self._asse(fam, k, "esteso")[2] for k, a in enumerate(assi)}
        return Cella(fam, nome_cella(fam, par), tuple(2 for _ in assi), par)

    def scelta(self, fam: str) -> Cella:
        """La cella del valore scelto (l'etichetta finale), con i suoi indici nella griglia fissa."""
        assi = self.nodo["etichette"][fam]["assi"]
        par = self.valori_scelti(fam)
        idx = tuple(self._asse(fam, k, "esteso").index(par[a[0]]) for k, a in enumerate(assi))
        return Cella(fam, nome_cella(fam, par), idx, par)

    def celle_etichetta(self, fam: str, livello: str) -> list[Cella]:
        """Le celle di un'etichetta a un livello, nell'ordine del prodotto (asse esterno prima)."""
        if livello not in LIVELLI:
            raise ConfigError(f"livello «{livello}» sconosciuto (livelli: {', '.join(LIVELLI)})")
        assi = self.nodo["etichette"][fam]["assi"]
        nomi = [a[0] for a in assi]
        valori = [self._asse(fam, k, livello) for k in range(len(assi))]
        # indice di asse nell'esteso (per i vicini): la griglia è fissa, il centro è l'elemento di mezzo di ogni asse
        esteso = [self._asse(fam, k, "esteso") for k in range(len(assi))]
        out: list[Cella] = []

        def rec(k: int, par: dict, idx: tuple) -> None:
            if k == len(nomi):
                out.append(Cella(fam, nome_cella(fam, par), idx, dict(par)))
                return
            for v in valori[k]:
                rec(k + 1, {**par, nomi[k]: v}, idx + (esteso[k].index(v),))
        rec(0, {}, ())
        return out

    def livello(self, fam: str, livello: str) -> list[str]:
        return [c.nome for c in self.celle_etichetta(fam, livello)]

    def celle(self, livello: str, mercato: str) -> list[Cella]:
        """Tutte le celle di un livello per un mercato, nell'ordine Q, M, V, RVF, TB (TB solo dove dichiarato)."""
        return [c for f in self.famiglie_mercato(mercato) for c in self.celle_etichetta(f, livello)]

    def vicini(self, fam: str, idx: tuple, livello: str) -> list[tuple]:
        """Indici dei vicini di ``idx`` nella griglia del livello: differiscono in UN asse di UN passo."""
        ins = {c.idx for c in self.celle_etichetta(fam, livello)}
        out = []
        for a in range(len(idx)):
            for d in (-1, 1):
                n = idx[:a] + (idx[a] + d,) + idx[a + 1:]
                if n in ins:
                    out.append(n)
        return out

    def nomi_esteso_globali(self) -> list[str]:
        return [c.nome for f in FAMIGLIE for c in self.celle_etichetta(f, "esteso")]

    # -- controlli di coerenza del file
    def _controlla(self) -> None:
        if int(self.nodo["versione"]) != 1:
            raise ConfigError("s03_etichette.json: versione sconosciuta")
        _ = self.livello_predefinito
        for fam in FAMIGLIE:
            nodo = self.nodo["etichette"][fam]
            if nodo["blocco"] != BLOCCO[fam]:
                raise ConfigError(f"{fam}: blocco {nodo['blocco']} diverso da quello delle funzioni congelate ({BLOCCO[fam]})")
            scelto = nodo["valore_scelto"].dati
            assi = nodo["assi"]
            if [a[0] for a in assi] != list(scelto):
                raise ConfigError(f"{fam}: gli assi {[a[0] for a in assi]} non coincidono coi parametri {list(scelto)}")
            for k, (parametro, ruolo) in enumerate(assi):
                esteso = self._asse(fam, k, "esteso")
                if len(esteso) != 5 or esteso != sorted(set(esteso)):
                    raise ConfigError(f"{fam}.{parametro}: l'asse esteso {esteso} deve avere 5 valori distinti e crescenti")
                if scelto[parametro] not in esteso:
                    raise ConfigError(f"{fam}.{parametro}: il valore scelto {scelto[parametro]} non sta nella griglia dichiarata {esteso}")
                attesi = {"rapido": 3 if ruolo == "orizzonte" else 1, "completo": 3}
                for liv, n in attesi.items():
                    asse = self._asse(fam, k, liv)
                    if len(asse) != n or not set(asse) <= set(esteso) or esteso[2] not in asse:
                        raise ConfigError(f"{fam}.{parametro}: l'asse {liv} {asse} deve avere {n} valori dell'esteso, centro della "
                                          "griglia compreso")
        for f in FAMIGLIE:
            for c in self.celle_etichetta(f, "esteso"):
                fam, par = decodifica_nome(c.nome)
                if fam != f or par != {k: v for k, v in c.par.items()}:
                    raise ConfigError(f"{c.nome}: il nome non si decodifica nei parametri dichiarati")
        for f in FAMIGLIE:
            r, c, e = (set(self.livello(f, liv)) for liv in LIVELLI)
            if not (r <= c <= e) or self.centro(f).nome not in r:
                raise ConfigError(f"{f}: i livelli non sono inclusi l'uno nell'altro o non hanno lo stesso centro")
        if self.controlla_costanti_ricerca:
            self._controlla_costanti()

    def _controlla_costanti(self) -> None:
        """I parametri di facciata (pieghe, righe per classe, passo della griglia) devono essere quelli congelati della ricerca."""
        pg = self.nodo["pieghe"]
        ns = MO.ns
        anni = [MO.PIEGHE[f][1] for f in range(1, len(MO.PIEGHE))]
        if list(pg["anni_valutazione"]) != anni:
            raise ConfigError(f"pieghe.anni_valutazione {list(pg['anni_valutazione'])} diverso dalle pieghe congelate {anni}")
        for f, anno in enumerate(anni, start=1):
            t0, t1, s0, s1 = MO.limiti(f)
            if t0 != ns(str(pg["inizio_allenamento"])):
                raise ConfigError(f"pieghe.inizio_allenamento {pg['inizio_allenamento']} diverso da quello congelato (2017-01-01)")
            if t1 != ns(f"{anno - 1}-{pg['fine_allenamento_mese_giorno']}"):
                raise ConfigError(f"pieghe.fine_allenamento_mese_giorno {pg['fine_allenamento_mese_giorno']} diverso da quello congelato")
            if s0 - t1 != int(pg["embargo_giorni"]) * 86_400 * 10**9:
                raise ConfigError(f"pieghe.embargo_giorni {pg['embargo_giorni']} diverso da quello congelato (7)")
        if int(pg["minimo_righe_per_classe"]) != RC.MIN_PER_CLASSE:
            raise ConfigError(f"pieghe.minimo_righe_per_classe {pg['minimo_righe_per_classe']} diverso da quello congelato ({RC.MIN_PER_CLASSE})")
        if int(pg["minimo_pieghe_misurabili"]) != RC.MIN_FOLD:
            raise ConfigError(f"pieghe.minimo_pieghe_misurabili {pg['minimo_pieghe_misurabili']} diverso da quello congelato ({RC.MIN_FOLD})")
        dec = self.nodo["decisione"]
        if int(dec["passo_griglia_minuti"]) != FA.PASSO_GRIGLIA:
            raise ConfigError("decisione.passo_griglia_minuti diverso dal PASSO_GRIGLIA congelato della ricerca")


@lru_cache(maxsize=1)
def parametri() -> Parametri:
    """Il file dei parametri sigillato (letto una volta per processo)."""
    return Parametri()
