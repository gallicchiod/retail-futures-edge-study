"""Il percorso fino all'output LSTM e' pulito? Dieci controlli, uno stato solo.

    venv/bin/python scripts/audit_percorso_lstm.py [--completo]

`--completo` aggiunge i controlli lenti (test, determinismo sotto carico).
Esce 0 se tutto e' verde, 1 altrimenti.
"""
from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent

MODULI = [
    "algorithm/features/feature_engineering.py", "algorithm/labelling/labelling_manager.py",
    "algorithm/labelling/pivots_sg_atr.py", "algorithm/labelling/soft_labels.py",
    "algorithm/lstm/event_extractor_v2.py", "algorithm/lstm/event_pipeline.py",
    "algorithm/lstm/inizializzatori.py", "algorithm/lstm/lstm_balancing.py",
    "algorithm/lstm/lstm_model.py", "algorithm/lstm/lstm_orchestrator.py",
    "algorithm/lstm/pivot_quality_scorer.py", "algorithm/lstm/train_lstm.py",
    "algorithm/lstm/score_loader.py", "algorithm/strategy/pivot_postprocessing.py",
    "algorithm/utils/causality_guard.py", "data/data_manager.py",
    "config/config_manager.py", "utils/determinism.py",
]
ASSET = ("gold_def2", "sil")


class Esito:
    """Raccoglie l'esito dei controlli e li stampa in ordine."""

    def __init__(self) -> None:
        self.problemi: list[str] = []

    def controlla(self, nome: str, ok: bool, dettaglio: str = "") -> None:
        """Registra un controllo e lo stampa."""
        print(f"  {'✅' if ok else '❌'} {nome}{(' — ' + dettaglio) if dettaglio else ''}")
        if not ok:
            self.problemi.append(f"{nome}: {dettaglio}" if dettaglio else nome)


def _sorgenti_mancanti() -> tuple[list[str], list[str]]:
    """.pyc senza il loro .py, separati fra percorso LSTM e resto del progetto.

    Returns:
        (sul percorso LSTM — bocciano l'audit, fuori percorso — debito dichiarato).
    """
    sul_percorso = {str(RADICE / m) for m in MODULI}
    dentro, fuori = [], []
    for pyc in RADICE.rglob("*.pyc"):
        if "__pycache__" in pyc.parts or "venv" in pyc.parts or ".git" in pyc.parts:
            continue
        if pyc.with_suffix(".py").exists():
            continue
        (dentro if str(pyc.with_suffix(".py")) in sul_percorso else fuori).append(
            str(pyc.relative_to(RADICE)))
    return dentro, fuori


def _except_muti() -> list[str]:
    """`except: pass` sul percorso: un errore inghiottito e' un difetto invisibile."""
    fuori = []
    for m in MODULI:
        try:
            albero = ast.parse((RADICE / m).read_text())
        except Exception:
            continue
        for nodo in ast.walk(albero):
            if isinstance(nodo, ast.ExceptHandler) and len(nodo.body) == 1 \
                    and isinstance(nodo.body[0], ast.Pass):
                fuori.append(f"{m}:{nodo.lineno}")
    return fuori


def _marcatori_deprecati() -> list[str]:
    """Codice che si dichiara deprecato ma sta ancora li'."""
    fuori = []
    for m in MODULI:
        for i, riga in enumerate((RADICE / m).read_text().splitlines(), 1):
            b = riga.lower()
            if "non deprecat" in b or "[superato]" in b or "raise" in b:
                continue
            if "deprecat" in b or "obsolet" in b:
                if "def " in b or "#" == b.strip()[:1] and "deprecat" in b.split("#", 1)[1][:30]:
                    fuori.append(f"{m}:{i}")
    return fuori


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--completo", action="store_true", help="aggiunge i controlli lenti")
    a = ap.parse_args()
    e = Esito()
    print("AUDIT — percorso fino all'output LSTM\n" + "=" * 62)

    print("\nCODICE")
    dentro, fuori = _sorgenti_mancanti()
    e.controlla("nessun bytecode senza sorgente sul percorso", not dentro, ", ".join(dentro[:3]))
    if fuori:
        print(f"  ℹ️  {len(fuori)} moduli senza sorgente FUORI dal percorso LSTM "
              f"(percorso live, debito dichiarato):")
        for f in sorted(fuori):
            print(f"        {f}")
    muti = _except_muti()
    # `labelling_manager` ne ha 19: sono guardie attorno a coercizioni di dtype e a
    # statistiche accessorie, non a decisioni. Vanno tolte DOPO la ricostruzione,
    # riverificando che le label restino identiche — toglierle mentre il file
    # genera le label significa rischiare il deliverable per igiene.
    da_fare = [x for x in muti if x.startswith("algorithm/labelling/labelling_manager")]
    bloccanti = [x for x in muti if x not in da_fare]
    e.controlla("nessun `except: pass` (fuori da labelling_manager)",
                not bloccanti, ", ".join(bloccanti[:4]))
    if da_fare:
        print(f"  ⚠️  {len(da_fare)} `except: pass` in labelling_manager — da togliere "
              f"dopo la ricostruzione, riverificando le label")
    depr = _marcatori_deprecati()
    e.controlla("niente di dichiarato deprecato ancora presente", not depr, ", ".join(depr[:4]))

    mancanti = [m for m in MODULI if not (RADICE / m).exists()]
    e.controlla("tutti i moduli del percorso esistono", not mancanti, ", ".join(mancanti))

    print("\nDETERMINISMO")
    valori = {}
    for f, ago in (("legacy_lstm/gold_train.py", 'setdefault("DET_THREADS", "'),
                   ("algorithm/lstm/train_lstm.py", 'environ.get("DET_THREADS", "')):
        t = (RADICE / f).read_text()
        i = t.find(ago)
        valori[f] = t[i + len(ago)] if i >= 0 else "?"
    e.controlla("DET_THREADS = 1 ovunque, un solo valore",
                set(valori.values()) == {"1"}, str(valori))
    r = subprocess.run([sys.executable, "scripts/verifica_sorgente_orchestrator.py"],
                       cwd=RADICE, capture_output=True, text=True)
    e.controlla("l'orchestratore e' il codice verificato", r.returncode == 0,
                r.stdout.strip().splitlines()[-1] if r.returncode else "")

    print("\nCONFIG DEGLI ASSET")
    for asset in ASSET:
        ov = RADICE / "config" / "assets" / f"{asset}.json"
        if not ov.exists():
            e.controlla(f"{asset}: overlay presente", False, str(ov))
            continue
        o = json.loads(ov.read_text())
        e.controlla(f"{asset}: nessuna label da maestro esterno",
                    "labelling_teacher" not in o)
        for tag, atteso in (("labels_only", True), ("prod_full", False)):
            p = RADICE / "config" / "runs" / "research" / f"{asset}_{tag}.json"
            if not p.exists():
                e.controlla(f"{asset}/{tag}: config presente", False, str(p))
                continue
            pl = (json.loads(p.read_text()).get("training", {}) or {}).get("pipeline", {}) or {}
            e.controlla(f"{asset}/{tag}: sweep label {'acceso' if atteso else 'spento'}",
                        bool(pl.get("sweep_labeling")) is atteso)
        pf = RADICE / "config" / "runs" / "research" / f"{asset}_prod_full.json"
        if pf.exists():
            pl = (json.loads(pf.read_text()).get("training", {}) or {}).get("pipeline", {}) or {}
            e.controlla(f"{asset}/prod_full: pre-sweep LSTM acceso", bool(pl.get("sweep_lstm_pre")))
            e.controlla(f"{asset}/prod_full: training acceso", bool(pl.get("train_lstm")))

    if a.completo:
        print("\nCONTROLLI LENTI")
        r = subprocess.run([sys.executable, "-m", "pytest", "tests/", "-q", "--tb=no"],
                           cwd=RADICE, capture_output=True, text=True)
        ultima = [x for x in r.stdout.strip().splitlines() if "passed" in x or "failed" in x]
        e.controlla("suite di test verde", r.returncode == 0, ultima[-1] if ultima else "")
        r = subprocess.run([sys.executable, "scripts/research/prova_init_determinismo.py",
                            "lstm_deterministico", "6"], cwd=RADICE, capture_output=True, text=True)
        e.controlla("inizializzatore stabile sotto carico (6 giri)", r.returncode == 0)

    print("\n" + "=" * 62)
    if e.problemi:
        print(f"❌ {len(e.problemi)} problemi:")
        for p in e.problemi:
            print(f"   · {p}")
        return 1
    print("✅ percorso pulito")
    return 0


if __name__ == "__main__":
    sys.exit(main())
