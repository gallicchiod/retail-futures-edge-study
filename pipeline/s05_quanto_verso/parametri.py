"""5.1 Parametri dello Stadio 5: lettura sigillata di ``pipeline/config/s05_quanto_verso.json``, livelli dello sweep (rapido 1 cella, completo 16, esteso 86), mercati con
verso (MNQ, MGC) e senza (MES), nomi delle etichette Q, M e V letti dalla config sigillata dello Stadio 3.

Nessun default: una chiave assente è un errore duro (``Nodo``), un livello sconosciuto è un errore duro, ogni valore che la config ripete delle costanti congelate del codice
(pieghe, blocchi, tolleranza di parità, quantili, calibrazione) o della config dello Stadio 4 è confrontato. Il sigillo del file sta in ``pipeline/sigilli.json``.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pipeline.comune.config import CARTELLA_CONFIG, ConfigError, Nodo, carica_json, sha256_file, verifica_sigilli
from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.parametri import LIVELLI, Parametri4
from pipeline.s04_quando.parametri import parametri as parametri4
from pipeline.s05_quanto_verso.congelato import costanti as BC
from pipeline.s05_quanto_verso.congelato import quanto as BU

FILE_CONFIG = CARTELLA_CONFIG / "s05_quanto_verso.json"
CANDIDATO_VERSO = "V_d2"
CANDIDATO_BASE = "V_base"
CANDIDATO_QUANTO = "M59"


@dataclass(frozen=True)
class Target5:
    """Le tre etichette dello Stadio 5 (valore scelto della config sigillata dello Stadio 3) e le costanti di sincronizzazione."""

    h: int
    h_v: int
    k_q: float
    k_v: float
    h_quanto: int
    nome_q: str
    nome_v: str
    nome_m: str
    zigzag_x: float
    passo_tavola_minuti: int


class Parametri5:
    """Il file dei parametri letto e controllato; espone livelli, celle, mercati con e senza verso, target e costanti del modello."""

    def __init__(self, percorso: Path = FILE_CONFIG, verifica_sigillo: bool = True, p4: Parametri4 | None = None, controlla_costanti: bool = True) -> None:
        """``verifica_sigillo=False`` e ``controlla_costanti=False`` solo nei test (variante non sigillata)."""
        self.percorso = percorso
        self.p4 = p4 if p4 is not None else parametri4()
        self.p3 = self.p4.p3
        if verifica_sigillo:
            verifica_sigilli({"s05_quanto_verso": percorso})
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

    @property
    def mercati_con_verso(self) -> tuple[str, ...]:
        return tuple(self.nodo["verso"]["mercati"])

    def con_verso(self, mercato: str) -> bool:
        """Vero per i mercati del verso (MNQ, MGC); falso per quelli dichiarati senza verso (MES)."""
        if mercato in self.mercati_con_verso:
            return True
        if mercato in self.nodo["verso"]["senza_verso"].dati:
            return False
        raise ConfigError(f"mercato {mercato}: né con verso né dichiarato senza verso in s05_quanto_verso.json")

    def target(self) -> Target5:
        q, m, v = self.p3.scelta("Q"), self.p3.scelta("M"), self.p3.scelta("V")
        return Target5(h=int(q.par["h"]), h_v=int(v.par["h"]), k_q=float(q.par["k"]), k_v=float(v.par["k"]), h_quanto=int(m.par["h"]), nome_q=q.nome, nome_v=v.nome, nome_m=m.nome,
                       zigzag_x=float(self.p3.sezione("ingressi")["zigzag_x"]), passo_tavola_minuti=int(self.p3.sezione("decisione")["passo_tavola_minuti"]))

    def nome_etichetta_v(self) -> str:
        """Nome del file delle etichette del verso (V_h30_k100), uguale alla costante congelata."""
        n = self.target().nome_v
        if n != BC.ETICHETTA_FILE["V"]:
            raise ConfigError(f"l'etichetta V della config dello Stadio 3 è «{n}», lo Stadio 5 è congelato su «{BC.ETICHETTA_FILE['V']}»")
        return n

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
            raise ConfigError(f"livello {livello}: nelle uscite ufficiali dello Stadio 5 vanno {', '.join(self.livelli_ufficiali)} "
                              f"(predefinito {self.livello_predefinito}); gli altri servono solo alle prove (--prova)")

    def livello_base(self, livello: str) -> str:
        """Livello della base-verso (riferimento fisso): il completo in ogni livello ufficiale, la cella A nel rapido."""
        return "rapido" if livello == "rapido" else self.nodo["verso"]["riferimento"]["livello"]

    def n_celle(self, livello: str) -> int:
        """Celle provate dal livello: la griglia del primo passo, più le 5 del secondo passo dell'esteso."""
        return len(CA.griglia_livello(livello)) + (5 if livello == "esteso" else 0)

    @property
    def anni(self) -> list[int]:
        return [int(a) for a in self.nodo["pieghe"]["anni_valutazione"]]

    @property
    def pieghe_in_parallelo(self) -> int:
        return int(self.nodo["processi"]["pieghe_in_parallelo"])

    # -- controlli di coerenza del file
    def _controlla(self, costanti: bool) -> None:
        if int(self.nodo["versione"]) != 1:
            raise ConfigError("s05_quanto_verso.json: versione sconosciuta")
        n = self.nodo
        if n["verso"]["candidato"] != CANDIDATO_VERSO or n["verso"]["riferimento"]["nome"] != CANDIDATO_BASE or n["quanto"]["candidato"] != CANDIDATO_QUANTO:
            raise ConfigError(f"candidati: lo Stadio 5 integra solo {CANDIDATO_VERSO} (riferimento {CANDIDATO_BASE}) e {CANDIDATO_QUANTO}")
        _ = self.livello_predefinito
        if self.livello_predefinito not in self.livelli_ufficiali or not set(self.livelli_ufficiali) <= set(LIVELLI) - {"rapido"}:
            raise ConfigError("livelli: il predefinito deve essere ufficiale e il rapido non può esserlo")
        if self.nodo["repliche"]["ammesse"] is not False:
            raise ConfigError("repliche.ammesse: --repliche non esiste per lo Stadio 5 (errore duro dichiarato)")
        if not 1 <= self.pieghe_in_parallelo <= len(self.anni) or n["processi"]["metodo"] != "spawn" or int(n["processi"]["thread_per_processo"]) != 1:
            raise ConfigError("processi: da 1 a 5 processi, metodo spawn, un thread per processo")
        if not costanti:
            return
        con, senza = set(n["verso"]["mercati"]), set(n["verso"]["senza_verso"].dati)
        if con & senza or con | senza != set(BC.MERCATI) or tuple(n["quanto"]["mercati"]) != BC.MERCATI:
            raise ConfigError("verso.mercati e verso.senza_verso devono dividere esattamente i mercati dello stadio, e il quanto va su tutti (i nomi stanno nella config sigillata, non nel codice)")
        if int(n["verso"]["riferimento"]["colonne"]) != BC.N_BASE_RICCA or int(n["quanto"]["colonne"]) != BC.N_BASE_RICCA:
            raise ConfigError("base-verso e quanto usano le 59 colonne della base ricca")
        if n["verso"]["riferimento"]["livello"] != "completo":
            raise ConfigError("la base-verso è fissa alla griglia del completo (scala di Delta_v)")
        c = n["colonne"]
        if (int(c["n_ricca"]), int(c["n_pieno"]), int(c["n_indicatori"]), int(c["n_pivot"])) != (BC.N_BASE_RICCA, BC.N_COLONNE, 69, 4):
            raise ConfigError("colonne: 59 + 69 + 4 = 132 come le costanti congelate")
        if [float(q) for q in n["quanto"]["quantili"]] != list(BU.QUANTILI):
            raise ConfigError("quanto.quantili diversi dalle costanti congelate")
        pg, p4pg = n["pieghe"], self.p4.nodo["pieghe"]
        if pg["blocchi_interni"] != BC.N_BLOCCHI or self.anni != [BC.ANNO_FOLD[f] for f in BC.FOLD]:
            raise ConfigError("pieghe: blocchi o anni diversi dalle costanti congelate")
        for chiave, atteso in (("embargo_giorni", BC.EMBARGO_GIORNI), ("minimo_righe_per_classe", BC.MIN_PER_CLASSE), ("tolleranza_parita", BC.TOL_PARITA),
                               ("massimo_righe_shap", BC.MAX_SHAP_RIGHE)):
            if pg[chiave] != atteso or p4pg[chiave] != atteso:
                raise ConfigError(f"pieghe.{chiave} diverso dalla costante congelata {atteso} (o dalla config dello Stadio 4)")
        for liv, nc in n["livelli"]["celle"].dati.items():
            if liv not in LIVELLI or int(nc) != self.n_celle(liv):
                raise ConfigError(f"livelli.celle.{liv} = {nc}, la griglia del codice ne ha {self.n_celle(liv) if liv in LIVELLI else '?'}")
        if int(n["seme_gbm"]) != int(G.BASE["random_state"]) or int(self.p4.nodo["seme_gbm"]) != int(n["seme_gbm"]):
            raise ConfigError("seme_gbm diverso da gbm.BASE['random_state']")
        cal, cal4 = n["calibrazione"], self.p4.nodo["calibrazione"]
        if (int(cal["isotonica_minimo_righe"]), int(cal["isotonica_minimo_per_classe"]), int(cal["platt_minimo_per_classe"])) != (
                int(cal4["isotonica_minimo_righe"]), int(cal4["isotonica_minimo_per_classe"]), int(cal4["platt_minimo_per_classe"])):
            raise ConfigError("calibrazione binaria diversa da quella dello Stadio 4 (regola congelata 1000, 200, 50)")
        if (int(cal["tre_classi_minimo_per_classe_isotonica"]), int(cal["tre_classi_minimo_per_classe_temperatura"])) != (200, 50):
            raise ConfigError("calibrazione a tre classi: soglie diverse dalla regola congelata (200, 50)")
        if cal["forzata"]["binaria"] is not None or cal["forzata"]["classi"] is not None:
            raise ConfigError("calibrazione.forzata: nessuna variante forzata (la regola di default coincide con quella dei canarini della fase B)")
        t = self.target()
        if not (int(n["sincronizzazione"]["orizzonte_atteso"]) == t.h == t.h_v == t.h_quanto):
            raise ConfigError("sincronizzazione: gli orizzonti di Q, V e M devono essere uguali (30 minuti)")
        _ = self.nome_etichetta_v()


@lru_cache(maxsize=1)
def parametri() -> Parametri5:
    """Il file dei parametri sigillato (letto una volta per processo)."""
    return Parametri5()
