"""Interruttore della catena LSTM (branch pulito, delega 13/09/2026).

Un solo SSOT: `config/system_mode.json`. Ogni entry point di PRODUZIONE della catena LSTM
(training, live, automate, pipeline completa, rigenerazione certificati) chiama
`assert_lstm_chain_enabled(<nome>)` come PRIMA istruzione del proprio `main()`: se la catena
è spenta il processo si ferma con un errore duro e un messaggio che dice dove si riaccende.
È un interruttore, non un'amputazione: il codice resta, e si riaccende solo per la ricerca.

FAIL CLOSED: config assente, malformata o senza il campo ⇒ la catena è considerata spenta.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_MODE = ROOT / "config" / "system_mode.json"


class LSTMChainDisabled(SystemExit):
    """La catena LSTM è disattivata in `config/system_mode.json`."""


def load_system_mode(path: Path = SYSTEM_MODE) -> dict:
    """Legge il file di stato; qualunque difetto ⇒ dict con la catena spenta (mai un default acceso)."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        return {"schema": "system_mode_v1", "lstm_chain": {"enabled": False, "reason": f"system_mode.json illeggibile: {exc}"},
                "active_system": "unknown"}
    if data.get("schema") != "system_mode_v1" or not isinstance(data.get("lstm_chain"), dict):
        data = dict(data); data["lstm_chain"] = {"enabled": False, "reason": "system_mode.json malformato (schema o lstm_chain)"}
    return data


def lstm_chain_enabled(path: Path = SYSTEM_MODE) -> bool:
    return load_system_mode(path).get("lstm_chain", {}).get("enabled") is True


def assert_lstm_chain_enabled(entry_point: str, path: Path = SYSTEM_MODE) -> None:
    """Errore duro se la catena LSTM è spenta. Da chiamare come prima istruzione di ogni main() di produzione."""
    mode = load_system_mode(path)
    chain = mode.get("lstm_chain", {})
    if chain.get("enabled") is True:
        return
    raise LSTMChainDisabled(
        f"[{entry_point}] catena LSTM DISATTIVATA ({path.relative_to(ROOT) if str(path).startswith(str(ROOT)) else path}): "
        f"{chain.get('reason', 'nessun motivo registrato')}. Sistema attivo: {mode.get('active_system')!r}. "
        f"Per la sola RICERCA impostare lstm_chain.enabled=true; il live resta negato dal registry."
    )
