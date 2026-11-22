"""Specifiche di contratto lette da COSTI_IBKR.json tramite il suo lettore ufficiale (REGOLA_COSTI.md, punto 6).

Il lettore ``quadro_ricerca/costi/costi_ibkr.py`` si carica da file, come in ``prod/long_asset/costs.py:60-66``, dopo
aver controllato che file dei costi e lettore coincidano coi sigilli (lo fa ``config.carica``). Lo step 1 legge SOLO
``tick`` e ``prezzo_plausibile``, per controllare prezzi e quote: nessuna tariffa, nessun costo (decisione D7 di
Dennis: costi lasciati vuoti; nessuna tariffa di un contratto diverso senza la sua autorizzazione scritta).
"""
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import ModuleType

import numpy as np
import pandas as pd

from pipeline.comune.config import ConfigError, Config, sha256_file

CAMPI_AMMESSI_STEP_1 = ("tick", "prezzo_plausibile")
CAMPI_AMMESSI_STEP_3 = ("tick", "prezzo_plausibile", "moltiplicatore", "intervallo_atteso_bps_lato", "tariffa_lato_usd",
                        "costo_lato")


@dataclass(frozen=True)
class Specifiche:
    """Tick e banda plausibile del prezzo di un contratto, da COSTI_IBKR.json."""

    voce: str
    tick: float
    banda: tuple[float, float]


@lru_cache(maxsize=2)
def _lettore(percorso: str) -> ModuleType:
    """Carica costi_ibkr.py da file senza scrivere bytecode nella cartella di quadro_ricerca."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("costi_ibkr_pipeline", percorso)
    if spec is None or spec.loader is None:
        raise ConfigError(f"lettore dei costi non caricabile: {percorso}")
    modulo = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(modulo)
    except Exception as e:  # il modulo è esterno: qualunque errore d'import ferma lo step
        raise ConfigError(f"lettore dei costi non eseguibile: {percorso} ({e})") from e
    return modulo


def _lettore_verificato(cfg: Config, campo_ammessi: str, ammessi: tuple[str, ...]) -> ModuleType:
    """Il lettore ufficiale, dopo il controllo dei campi dichiarati e dello sha del file dei costi."""
    fonti = cfg.comune["fonti"]["costi"]
    if list(fonti[campo_ammessi]) != list(ammessi):
        raise ConfigError(f"comune.json: {campo_ammessi} deve essere {list(ammessi)}")
    lettore = _lettore(str(Path(fonti["lettore"])))
    if str(lettore.FILE) != str(Path(fonti["file"])):
        raise ConfigError(f"il lettore legge {lettore.FILE}, la config dichiara {fonti['file']}")
    if lettore.sha256() != sha256_file(Path(fonti["file"])):
        raise ConfigError("COSTI_IBKR.json cambiato durante la lettura")
    return lettore


@dataclass(frozen=True)
class Tariffa:
    """Specifiche e tariffa per lato del contratto negoziato, dal lettore ufficiale (REGOLA_COSTI, punti 1-3 e 6)."""

    voce: str
    tick: float
    banda: tuple[float, float]
    moltiplicatore: float
    tariffa_lato_usd: float
    intervallo_atteso_bps_lato: tuple[float, float]
    sha256_costi: str


def tariffa(cfg: Config, voce: str) -> Tariffa:
    """Tick, banda, moltiplicatore e tariffa per lato (commissione IBKR + fee) della voce: tutto o errore."""
    lettore = _lettore_verificato(cfg, "campi_letti_nello_step_3", CAMPI_AMMESSI_STEP_3)
    try:
        v = lettore.voce(voce)
        t = float(lettore.tariffa_lato_usd(voce))
    except Exception as e:  # CostoNonValido del lettore: voce assente, non utilizzabile o senza tariffa
        raise ConfigError(f"COSTI_IBKR.json, voce {voce}: {e}") from e
    tick, banda, molt = v.get("tick"), v.get("prezzo_plausibile"), v.get("moltiplicatore")
    atteso = v.get("intervallo_atteso_bps_lato")
    if tick is None or banda is None or len(banda) != 2 or molt is None or atteso is None or len(atteso) != 2:
        raise ConfigError(f"COSTI_IBKR.json, voce {voce}: tick, prezzo_plausibile, moltiplicatore o intervallo atteso "
                          "assenti")
    return Tariffa(voce=voce, tick=float(tick), banda=(float(banda[0]), float(banda[1])), moltiplicatore=float(molt),
                   tariffa_lato_usd=t, intervallo_atteso_bps_lato=(float(atteso[0]), float(atteso[1])),
                   sha256_costi=lettore.sha256())


def _istante_della_riga(ts_ns: np.ndarray | None, prezzi: np.ndarray, prezzo: float) -> str:
    """L'istante (UTC) della prima riga che ha il prezzo dato, per un messaggio d'errore: il messaggio dice dove, mai il
    prezzo (regola di stampa NOTA3 F14 / NOTA2 D3.2: da ``conferma.oscura_prezzi_dal`` in poi un prezzo non si stampa)."""
    if ts_ns is None:
        return "istante non fornito dal chiamante"
    righe = np.flatnonzero(prezzi == prezzo)
    return f"alla riga delle {pd.Timestamp(int(ts_ns[righe[0]]), tz='UTC')}"


def costo_lato(cfg: Config, voce: str, prezzi: np.ndarray, ts_ns: np.ndarray | None = None) -> np.ndarray:
    """Tariffa per lato in frazione del nozionale per ogni prezzo, SOLO con ``costi_ibkr.costo_lato`` (che rifiuta un
    prezzo fuori dalla banda del contratto): una chiamata per prezzo distinto, poi ricopiata sulle righe; NaN dove il
    prezzo è NaN.

    Il ``ConfigError`` per un prezzo fuori banda dice lo strumento, l'istante della riga (``ts_ns``, gli istanti ns UTC
    delle righe di ``prezzi``, se il chiamante li dà) e il fatto, mai il prezzo né la banda: l'errore del lettore ufficiale
    li contiene e non viene né ripetuto né concatenato (``from None``), perché anche una traceback stamperebbe il prezzo di
    una riga del periodo chiuso."""
    lettore = _lettore_verificato(cfg, "campi_letti_nello_step_3", CAMPI_AMMESSI_STEP_3)
    if ts_ns is not None and ts_ns.shape != prezzi.shape:
        raise ConfigError(f"costo_lato({voce}): ts_ns ha forma {ts_ns.shape}, prezzi {prezzi.shape}")
    out = np.full(prezzi.shape, np.nan)
    ok = np.isfinite(prezzi)
    distinti, inv = np.unique(prezzi[ok], return_inverse=True)
    valori = np.empty(distinti.size)
    for j, p in enumerate(distinti):
        try:
            valori[j] = lettore.costo_lato(voce, float(p))
        except Exception as e:  # prezzo fuori banda o voce non valida: errore duro, senza il testo del lettore
            dove = _istante_della_riga(ts_ns, prezzi, p)
            try:
                lo, hi = lettore.voce(voce)["prezzo_plausibile"]
                fuori_banda = not (float(lo) <= float(p) <= float(hi))
            except Exception:  # voce assente o senza banda: non è il caso del prezzo, il testo del lettore non lo contiene
                fuori_banda = False
            if fuori_banda:
                raise ConfigError(f"costo_lato({voce}): un prezzo cade fuori dalla banda plausibile del contratto "
                                  f"{dove} (prezzo non stampato)") from None
            testo = str(e)
            if repr(float(p)) in testo or str(p) in testo:      # difesa: nessun testo del lettore con il prezzo dentro
                testo = "(testo del lettore omesso: conteneva il prezzo)"
            raise ConfigError(f"costo_lato({voce}) {dove}: {type(e).__name__}: {testo}") from None
    out[ok] = valori[inv]
    return out


def giro_bps(cfg: Config, voce: str, prezzo: float) -> float:
    """Commissione + fee per giro in punti base al prezzo dato (REGOLA_COSTI, punto 8)."""
    lettore = _lettore_verificato(cfg, "campi_letti_nello_step_3", CAMPI_AMMESSI_STEP_3)
    return float(lettore.giro_bps(voce, prezzo))


def specifiche(cfg: Config, voce: str) -> Specifiche:
    """Tick e banda della voce ``voce`` (lettore ufficiale, sha verificati); errore se mancano o non utilizzabile."""
    fonti = cfg.comune["fonti"]["costi"]
    if list(fonti["campi_letti_nello_step_1"]) != list(CAMPI_AMMESSI_STEP_1):
        raise ConfigError("comune.json: i campi dei costi letti nello step 1 devono essere solo tick e prezzo_plausibile")
    lettore = _lettore(str(Path(fonti["lettore"])))
    if str(lettore.FILE) != str(Path(fonti["file"])):
        raise ConfigError(f"il lettore legge {lettore.FILE}, la config dichiara {fonti['file']}")
    if lettore.sha256() != sha256_file(Path(fonti["file"])):
        raise ConfigError("COSTI_IBKR.json cambiato durante la lettura")
    try:
        v = lettore.voce(voce)
    except Exception as e:  # CostoNonValido del lettore: voce assente o non utilizzabile
        raise ConfigError(f"COSTI_IBKR.json, voce {voce}: {e}") from e
    tick, banda = v.get("tick"), v.get("prezzo_plausibile")
    if tick is None or banda is None or len(banda) != 2:
        raise ConfigError(f"COSTI_IBKR.json, voce {voce}: tick o prezzo_plausibile assenti")
    return Specifiche(voce=voce, tick=float(tick), banda=(float(banda[0]), float(banda[1])))
