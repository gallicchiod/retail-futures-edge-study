"""Controllo dell'integrita' di una cartella di riferimento (sweep o corsa di ricerca) prima di un confronto al bit (revisore pre-integrazione dello Stadio 5, D7).

Una verifica che confronta le uscite con quelle di una corsa di ricerca presuppone che quei file siano ancora quelli della corsa: ogni file letto si confronta con lo sha256 del
``manifest.json`` della corsa, e un file alterato (o assente dal manifest) e' un errore duro, non un confronto."""
from __future__ import annotations

import json
from pathlib import Path

from pipeline.comune.config import ConfigError, sha256_file


class RiferimentoAlterato(ConfigError):
    """Un file della cartella di riferimento ha uno sha256 diverso da quello del suo manifest (o non e' nel manifest)."""


def controlla_riferimento(cartella: Path, relativi: list[str], chiave: str) -> dict:
    """Ogni ``relativi`` (percorso dentro ``cartella``) deve stare in ``cartella/manifest.json[chiave]`` con lo stesso sha256 del file su disco. Restituisce {manifest, manifest_sha256,
    file_verificati, sha256: {relativo: sha}}. ``RiferimentoAlterato`` se uno non torna; ``ConfigError`` se il manifest manca o non e' leggibile."""
    mp = cartella / "manifest.json"
    try:
        voci = json.loads(mp.read_text(encoding="utf-8"))[chiave]
    except (OSError, ValueError, KeyError) as e:
        raise ConfigError(f"{mp}: manifest del riferimento assente o senza «{chiave}» ({e})") from e
    visti: dict[str, str] = {}
    for rel in sorted(set(relativi)):
        if rel not in voci:
            raise RiferimentoAlterato(f"{cartella / rel}: non e' nel manifest del riferimento ({mp})")
        s = sha256_file(cartella / rel)
        if s != voci[rel]:
            raise RiferimentoAlterato(f"{cartella / rel}: sha256 {s[:12]}… diverso dal manifest del riferimento {voci[rel][:12]}…")
        visti[rel] = s
    return {"manifest": str(mp), "manifest_sha256": sha256_file(mp), "file_verificati": len(visti), "sha256": visti}
