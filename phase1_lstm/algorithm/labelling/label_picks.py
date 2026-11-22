"""Mappa SSOT fra i parametri dello sweep label e le chiavi che il labeller legge.

PERCHE' ESISTE COME MODULO (2026-08-08). Questa mappa viveva dentro
`scripts/make_asset_run_config.py`. Uno script non e' importabile in modo pulito,
quindi chi doveva applicare gli stessi pick — in particolare il **valutatore
dello sweep** — se li riscriveva a mano. Le due scritture sono divergite, e la
divergenza e' costata un mese intero di label:

    lo sweep valutava con `strict_alternation` del config ROOT (spento)
    la produzione etichettava con quello del config del RUN (acceso)

Stessi parametri, stesso mese, due risultati: 248 pivot contro 196. Misurato per
isolamento su gold_mgc 202512 il 2026-08-08 (A→B −52, C→D +52, residuo 0), e
sistematico su tutti e 14 i mesi: la produzione consegnava fra il 5% e il 21%
dei pivot in meno di quanti lo sweep ne avesse contati, sempre nella stessa
direzione. Il cancello full-month non poteva vederlo, perche' misurava con lo
stesso config sbagliato.

REGOLA, da qui in avanti: chi valuta una configurazione di labelling e chi la
esegue devono costruire il config **con questa funzione, sopra la stessa base**.
Il config del RUN e' la base; niente `ConfigManager()` senza percorso, che
carica la SSOT condivisa di gold spot.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Tuple

ROOT = Path(__file__).resolve().parents[2]

# chiave dello sweep -> chiavi di config su cui va scritta.
# Le prime sono quelle LETTE dal labeller; le `multiscale.*` sono il record col
# nome originale dello sweep e restano per tracciabilita'.
PICK_MAP: Dict[str, Tuple[str, ...]] = {
    "atr_period":       ("labelling.atr_period",
                         "labelling.multiscale.atr_period"),
    # 2026-08-04 — `sensitivity` scriveva SOLO `min_swing_amplitude_atr`, che il
    # rilevatore `pivots_sg_atr` non legge mai (vive in labelling_manager come
    # `refinement_prominence_factor`): variarlo non toglieva un pivot. Il filtro per
    # ampiezza di gamba, in ATR, e' `min_pivot_strength_atr`, gia' implementato e
    # attivo. Ora la stessa scelta dello sweep atterra su entrambe, e soprattutto su
    # quella viva: cosi' cio' che lo sweep misura e cio' che la produzione esegue
    # coincidono. Senza questa riga lo stadio 2 sarebbe di nuovo cieco.
    "sensitivity":      ("labelling.min_pivot_strength_atr",
                         "labelling.min_swing_amplitude_atr",
                         "labelling.multiscale.sensitivity"),
    "min_bars_between": ("labelling.min_bars_between_pivots",
                         "labelling.multiscale.min_bars_between"),
    "min_diff_ratio":   ("labelling.min_diff_ratio",
                         "labelling.multiscale.min_diff_ratio"),
    "sg_window_small":  ("labelling.multiscale.sg_windows.small",),
    "sg_window_medium": ("labelling.multiscale.sg_windows.medium",),
    "sg_window_large":  ("labelling.multiscale.sg_windows.large",),
}

# Le tre finestre SG dello sweep compongono INSIEME la lista che il labeller
# legge: da sole, sotto multiscale, non le guardava nessuno.
WINDOW_KEYS = ("sg_window_small", "sg_window_medium", "sg_window_large")

# Le chiavi che uno sweep produce. Serve a chi deve estrarre un pick da una riga
# di risultati senza riscrivere l'elenco (ed e' l'elenco che `apply_picks` copre).
SWEEP_KEYS = tuple(PICK_MAP.keys())


def load_label_picks(asset: str) -> dict:
    """I pick del full sweep dell'asset, per train_id. Vuoto se il file non esiste."""
    p = ROOT / "config/assets/label_picks" / f"{asset}.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text())


def _set_flat(cfg: dict, flat_key: str, value: Any) -> None:
    parts = flat_key.split(".")
    cur = cfg
    for k in parts[:-1]:
        cur = cur.setdefault(k, {})
    cur[parts[-1]] = value


def apply_picks(cfg: dict, pick: dict) -> dict:
    """Scrive i pick nel config, in luogo. Ritorna la mappa chiave->valore applicati."""
    applied: dict = {}
    for pk, flats in PICK_MAP.items():
        if pk not in pick:
            continue
        for fk in flats:
            _set_flat(cfg, fk, pick[pk])
            applied[fk] = pick[pk]
    if all(k in pick for k in WINDOW_KEYS):
        wl = [int(pick[k]) for k in WINDOW_KEYS]
        _set_flat(cfg, "labelling.window_list", wl)
        _set_flat(cfg, "labelling.window_min", min(wl))
        _set_flat(cfg, "labelling.window_max", max(wl))
        applied["labelling.window_list"] = wl
    return applied
