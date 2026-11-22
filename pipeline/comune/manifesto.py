"""Manifesto di ogni step (delega, regola 8): fonti, versione del codice, ambiente, parametri, uscite, misure.

La versione del codice è il commit più lo sha di ogni file del pacchetto, con l'indicazione dell'albero pulito: le
uscite ufficiali si scrivono solo con l'albero pulito (``step1_dati`` lo pretende), così il manifesto descrive il codice
che le ha prodotte. Scrittura atomica: file temporaneo, fsync, rename.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

from pipeline.comune.config import RADICE_PIPELINE, RADICE_REPO, ConfigError, sha256_file

PACCHETTI = ("numpy", "pandas", "pyarrow", "databento", "tzdata", "pytz")


def _git(*argomenti: str) -> str:
    """Comando git in sola lettura nel repo della pipeline."""
    try:
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(RADICE_REPO), *argomenti],
                           capture_output=True, text=True, check=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        raise ConfigError(f"git non eseguibile ({e})") from e
    return r.stdout


def versione_codice() -> dict:
    """Commit, albero pulito (pacchetto, test e livelli) e sha di ogni file del pacchetto."""
    commit = _git("rev-parse", "HEAD").strip()
    sporchi = [r for r in _git("status", "--porcelain", "--", "pipeline", "tests", "config/layers.json").splitlines()
               if r.strip()]
    file = {str(p.relative_to(RADICE_REPO)): sha256_file(p)
            for p in sorted(RADICE_PIPELINE.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}
    return {"commit": commit, "albero_pulito": not sporchi, "modifiche": sporchi, "file": file}


def _versione_tz() -> str:
    """Versione del database dei fusi usato da zoneinfo (sistema o pacchetto tzdata)."""
    import zoneinfo

    for radice in zoneinfo.TZPATH:
        p = Path(radice) / "tzdata.zi"
        if p.exists():
            try:
                prima = p.read_text(encoding="utf-8").splitlines()[0]
            except (OSError, IndexError):
                continue
            return f"{prima.strip()} ({p})"
    try:
        return f"pacchetto tzdata {metadata.version('tzdata')}"
    except metadata.PackageNotFoundError:
        return "sconosciuta"


def ambiente() -> dict:
    """Interprete, pacchetti, database dei fusi e variabili che toccano il determinismo."""
    versioni = {}
    for nome in PACCHETTI:
        try:
            versioni[nome] = metadata.version(nome)
        except metadata.PackageNotFoundError:
            versioni[nome] = None
    return {"python": sys.version.split()[0], "piattaforma": platform.platform(), "pacchetti": versioni,
            "fusi": _versione_tz(),
            "variabili": {k: os.environ.get(k) for k in ("PYTHONHASHSEED", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                                                        "OPENBLAS_NUM_THREADS", "PYTHONDONTWRITEBYTECODE")}}


def sha256_bytes(dati: bytes) -> str:
    """sha256 di un contenuto in memoria."""
    return hashlib.sha256(dati).hexdigest()


def scrivi_json(obj: dict, percorso: Path) -> None:
    """Scrittura atomica di un JSON (tmp → fsync → rename)."""
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(percorso.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=1, ensure_ascii=False, sort_keys=True, default=str)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(percorso)
    except OSError as e:
        raise ConfigError(f"scrittura fallita: {percorso} ({e})") from e


def scrivi_bytes(dati: bytes, percorso: Path) -> None:
    """Scrittura atomica di un file binario (tmp → fsync → rename)."""
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_name(percorso.name + ".tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(dati)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(percorso)
    except OSError as e:
        raise ConfigError(f"scrittura fallita: {percorso} ({e})") from e


class FlussoSha:
    """Flusso in sola scrittura per il ParquetWriter: calcola lo sha256 di ciò che passa e, se c'è un percorso, lo
    scrive in un file temporaneo che ``chiudi`` rende definitivo (fsync → rename). Senza percorso misura e basta:
    è il rilancio «senza una seconda copia su disco» (allegato §5.8)."""

    def __init__(self, percorso: Path | None) -> None:
        self._h = hashlib.sha256()
        self._n = 0
        self.closed = False
        self._percorso = percorso
        self._tmp = None if percorso is None else percorso.with_name(percorso.name + ".tmp")
        self._f = None
        if self._tmp is not None:
            self._tmp.parent.mkdir(parents=True, exist_ok=True)
            try:
                self._f = open(self._tmp, "wb")
            except OSError as e:
                raise ConfigError(f"scrittura fallita: {self._tmp} ({e})") from e

    def write(self, dati) -> int:
        b = bytes(dati)
        self._h.update(b)
        self._n += len(b)
        if self._f is not None:
            self._f.write(b)
        return len(b)

    def tell(self) -> int:
        return self._n

    def flush(self) -> None:
        if self._f is not None:
            self._f.flush()

    def close(self) -> None:
        self.closed = True

    def writable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return False

    def readable(self) -> bool:
        return False

    def scarta(self) -> None:
        """Chiude e cancella il file temporaneo di una scrittura fallita (non è mai un'uscita)."""
        self.closed = True
        if self._f is not None:
            try:
                self._f.close()
                if self._tmp.exists():
                    self._tmp.unlink()
            except OSError as e:
                raise ConfigError(f"pulizia fallita: {self._tmp} ({e})") from e
            self._f = None

    def chiudi(self) -> tuple[str, int]:
        """Chiude il file (fsync, rename) e restituisce (sha256, byte)."""
        if self._f is not None:
            try:
                self._f.flush()
                os.fsync(self._f.fileno())
                self._f.close()
                self._tmp.replace(self._percorso)
            except OSError as e:
                raise ConfigError(f"scrittura fallita: {self._percorso} ({e})") from e
        return self._h.hexdigest(), self._n

