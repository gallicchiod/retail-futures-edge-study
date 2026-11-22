"""4.1 Parametri dello Stadio 4: lettura sigillata di ``pipeline/config/s04_quando.json``, livelli dello sweep del modello (rapido 1 cella,
completo 16, esteso 86), target letto dalla config sigillata dello Stadio 3 (``etichette.Q`` / ``etichette.M``, ``valore_scelto``).

Nessun default: una chiave assente è un errore duro (``Nodo``), un livello sconosciuto è un errore duro, ogni valore che la config ripete
delle costanti congelate del codice (pieghe, blocchi, tolleranza di parità, partner) è confrontato con la costante. Il sigillo del file sta in
``pipeline/sigilli.json``.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pipeline.comune.config import CARTELLA_CONFIG, ConfigError, Nodo, carica_json, sha256_file, verifica_sigilli
from pipeline.s03_etichette import parametri as P3
from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import costanti as BC

FILE_CONFIG = CARTELLA_CONFIG / "s04_quando.json"
LIVELLI = ("rapido", "completo", "esteso")
CANDIDATO = "C1"


@dataclass(frozen=True)
class Target:
    """Il quando e il quanto dello Stadio 3 (valore scelto della config sigillata)."""

    h: int
    k: float
    h_quanto: int
    nome: str
    nome_quanto: str
    sha256_config_s03: str


class Parametri4:
    """Il file dei parametri letto e controllato; espone livelli, celle, target e costanti del modello."""

    def __init__(self, percorso: Path = FILE_CONFIG, verifica_sigillo: bool = True, p3: P3.Parametri | None = None,
                 controlla_costanti: bool = True) -> None:
        """``verifica_sigillo=False`` e ``controlla_costanti=False`` solo nei test (variante non sigillata)."""
        self.percorso = percorso
        self.p3 = p3 if p3 is not None else P3.parametri()
        if verifica_sigillo:
            verifica_sigilli({"s04_quando": percorso})
        self.sha256 = sha256_file(percorso)
        self.nodo = carica_json(percorso)
        self._controlla(controlla_costanti)

    @property
    def dati(self) -> dict:
        return self.nodo.dati

    def sezione(self, nome: str) -> Nodo:
        return self.nodo[nome]

    # -- mercati, esame, target (dalla config sigillata dello Stadio 3)
    def mercato_di(self, asset: str) -> str:
        return self.p3.mercato_di(asset)

    @property
    def esame_dal(self) -> str:
        return self.p3.esame_dal

    def id_mercato(self, mercato: str) -> int:
        return int(self.nodo["colonne"]["id_mercato"][mercato])

    def target(self) -> Target:
        q, m = self.p3.scelta("Q"), self.p3.scelta("M")
        h, k, hm = int(q.par["h"]), float(q.par["k"]), int(m.par["h"])
        return Target(h=h, k=k, h_quanto=hm, nome=BC.nome_quando(h, k), nome_quanto=m.nome, sha256_config_s03=self.p3.sha256)

    # -- livelli
    @property
    def livello_predefinito(self) -> str:
        liv = self.nodo["livelli"]["predefinito"]
        if liv not in LIVELLI:
            raise ConfigError(f"livelli.predefinito «{liv}» sconosciuto")
        return liv

    @property
    def livelli_ufficiali(self) -> tuple[str, ...]:
        return tuple(self.nodo["livelli"]["ufficiali"])

    def controlla_livello(self, livello: str, prova: bool) -> None:
        """Errore duro se il livello non esiste, o se non è ufficiale e la corsa non è una prova."""
        if livello not in LIVELLI:
            raise ConfigError(f"livello «{livello}» sconosciuto (livelli: {', '.join(LIVELLI)})")
        if not prova and livello not in self.livelli_ufficiali:
            raise ConfigError(f"livello {livello}: nelle uscite ufficiali dello Stadio 4 vanno {', '.join(self.livelli_ufficiali)} "
                              f"(predefinito {self.livello_predefinito}); gli altri servono solo alle prove (--prova)")

    def n_celle(self, livello: str) -> int:
        """Celle provate dal livello: la griglia del primo passo, più le 5 del secondo passo dell'esteso."""
        return len(CA.griglia_livello(livello)) + (5 if livello == "esteso" else 0)

    # -- pieghe e blocchi
    @property
    def anni(self) -> list[int]:
        return [int(a) for a in self.nodo["pieghe"]["anni_valutazione"]]

    def pieghe(self) -> list[tuple[int, int]]:
        """[(indice di piega, anno)] nell'ordine di ``costanti.FOLD``."""
        return [(f, BC.ANNO_FOLD[f]) for f in BC.FOLD]

    # -- controlli di coerenza del file
    def _controlla(self, costanti: bool) -> None:
        if int(self.nodo["versione"]) != 1:
            raise ConfigError("s04_quando.json: versione sconosciuta")
        if self.nodo["candidato"]["nome"] != CANDIDATO:
            raise ConfigError(f"candidato «{self.nodo['candidato']['nome']}»: lo Stadio 4 integra solo {CANDIDATO}")
        _ = self.livello_predefinito
        if self.livello_predefinito not in self.livelli_ufficiali or not set(self.livelli_ufficiali) <= set(LIVELLI) - {"rapido"}:
            raise ConfigError("livelli: il predefinito deve essere ufficiale e il rapido non può esserlo")
        if not costanti:
            return
        pg = self.nodo["pieghe"]
        if pg["blocchi_interni"] != BC.N_BLOCCHI:
            raise ConfigError("pieghe.blocchi_interni diverso dalla costante congelata")
        if self.anni != [BC.ANNO_FOLD[f] for f in BC.FOLD]:
            raise ConfigError(f"pieghe.anni_valutazione {self.anni} diverso dalle pieghe congelate")
        for chiave, atteso in (("embargo_giorni", BC.EMBARGO_GIORNI), ("minimo_righe_per_classe", BC.MIN_PER_CLASSE),
                               ("tolleranza_parita", BC.TOL_PARITA), ("massimo_righe_shap", BC.MAX_SHAP_RIGHE)):
            if pg[chiave] != atteso:
                raise ConfigError(f"pieghe.{chiave} {pg[chiave]} diverso dalla costante congelata {atteso}")
        col = self.nodo["colonne"]
        if int(col["n_base_r3"]) != BC.N_BASE_R3 or int(col["n_ricca"]) != BC.N_BASE_RICCA:
            raise ConfigError("colonne.n_base_r3 / n_ricca diversi dalle costanti congelate")
        if {m: tuple(p) for m, p in col["partner"].dati.items()} != BC.PARTNER:
            raise ConfigError("colonne.partner diversi dalla costante congelata")
        if dict(col["gruppo_calendario"].dati) != BC.GRUPPO_CALENDARIO:
            raise ConfigError("colonne.gruppo_calendario diverso dalla costante congelata")
        for m in BC.PARTNER:
            if m not in self.p3.dati["mercati"].values():
                raise ConfigError(f"mercato {m} non dichiarato in s03_etichette.json")
        for liv, n in self.nodo["livelli"]["celle"].dati.items():
            if liv not in LIVELLI or int(n) != self.n_celle(liv):
                raise ConfigError(f"livelli.celle.{liv} = {n}, la griglia del codice ne ha {self.n_celle(liv) if liv in LIVELLI else '?'}")
        if int(self.nodo["seme_gbm"]) != int(G.BASE["random_state"]):
            raise ConfigError("seme_gbm diverso da gbm.BASE['random_state']")
        cal = self.nodo["calibrazione"]
        if (int(cal["isotonica_minimo_righe"]), int(cal["isotonica_minimo_per_classe"]), int(cal["platt_minimo_per_classe"])) != (1000, 200, 50):
            raise ConfigError("calibrazione: soglie diverse dalla regola congelata (1000, 200, 50)")
        _ = self.target()             # il target e' quello della config sigillata dello Stadio 3, qualunque sia: deve almeno leggersi


@lru_cache(maxsize=1)
def parametri() -> Parametri4:
    """Il file dei parametri sigillato (letto una volta per processo)."""
    return Parametri4()
