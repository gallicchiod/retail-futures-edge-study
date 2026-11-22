"""ERRATA 60: ``pipeline/comune/thread.py`` porta ogni libreria nativa a un thread, davvero (OpenMP di scikit-learn compreso) e lo controlla a runtime. Test con risposta nota:
interpreti nuovi che misurano il numero di thread effettivo, il controllo che fallisce chiuso e la prima istruzione di ogni stadio che lo chiama."""
from __future__ import annotations

import ast
import inspect
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline.comune import thread as TH

RADICE = Path(__file__).resolve().parents[2]

FIT = ("import numpy as np\nfrom pipeline.s03_etichette.congelato import gbm as G\n"
       "G.addestra('classi', dict(G.BASE), np.random.default_rng(0).normal(size=(500, 5)).astype(np.float32), (np.arange(500) % 2))\n"
       "from threadpoolctl import threadpool_info\ni = threadpool_info()\nassert any(x['internal_api'] == 'openmp' for x in i), i\n"
       "assert all(x['num_threads'] == 1 for x in i), i\nprint('ok')")


def _interprete_nuovo(codice: str) -> subprocess.CompletedProcess:
    """Interprete nuovo SENZA le variabili che fissano i thread: un test della suite (o il lancio ufficiale) puo' averle messe nell'ambiente e allora il «prima» non e' piu' il difetto."""
    env = {k: v for k, v in os.environ.items() if k not in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_THREAD_LIMIT")}
    return subprocess.run([sys.executable, "-c", codice], capture_output=True, text=True, cwd=RADICE, env=env)


def test_senza_il_limite_un_fit_usa_piu_di_un_thread_e_con_l_helper_uno_solo():
    """Risposta nota del difetto: ``gbm.un_thread()`` da solo (prima dell'import di scikit-learn) lascia l'OpenMP a tutti i core; l'helper lo porta a uno."""
    vecchio = ("from pipeline.s03_etichette.congelato import gbm as G\nG.un_thread()\n" + FIT.replace("assert all(x['num_threads'] == 1 for x in i), i\n", "")
               + "\nprint([x['num_threads'] for x in i if x['internal_api'] == 'openmp'])")
    r = _interprete_nuovo(vecchio)
    assert r.returncode == 0, r.stderr[-500:]
    if len(os.sched_getaffinity(0)) > 1:
        assert any(int(n) > 1 for n in eval(r.stdout.strip().splitlines()[-1])), r.stdout
    nuovo = _interprete_nuovo("from pipeline.comune import thread as TH\nTH.un_thread()\n" + FIT)
    assert nuovo.returncode == 0 and nuovo.stdout.strip() == "ok", nuovo.stderr[-800:]


@pytest.mark.parametrize("modulo", ["pipeline.s03_etichette.misura", "pipeline.s04_quando.stadio", "pipeline.s04_quando.verifica", "pipeline.s04_quando.caso",
                                    "pipeline.s05_quanto_verso.stadio", "pipeline.s05_quanto_verso.verifica", "pipeline.s05_quanto_verso.calcolo"])
def test_ogni_stadio_usa_l_helper_e_non_gbm_un_thread(modulo):
    """Gli stadi 3, 4 e 5 chiamano ``TH.un_thread()`` (non ``G.un_thread()``) e importano l'helper di ``pipeline.comune``."""
    import importlib
    m = importlib.import_module(modulo)
    t = inspect.getsource(m)
    assert "TH.un_thread()" in t and "G.un_thread()" not in t and m.TH is TH


def test_il_modulo_importato_in_un_interprete_nuovo_porta_a_un_thread_dagli_stadi():
    """Dopo ``TH.un_thread()`` chiamato da qualunque stadio un fit e' a un thread (interprete nuovo per ogni stadio)."""
    for modulo in ("pipeline.s03_etichette.misura", "pipeline.s04_quando.stadio", "pipeline.s05_quanto_verso.calcolo"):
        r = _interprete_nuovo(f"import {modulo} as M\nM.TH.un_thread()\n" + FIT)
        assert r.returncode == 0 and r.stdout.strip() == "ok", (modulo, r.stderr[-800:])


def test_fallisce_chiuso_se_una_libreria_resta_a_piu_di_un_thread(monkeypatch):
    """Il controllo a runtime non e' un fallback: se ``threadpool_info()`` mostra un OpenMP a 4 thread, errore duro."""
    import threadpoolctl
    monkeypatch.setattr(threadpoolctl, "threadpool_limits", lambda *a, **k: None)
    monkeypatch.setattr(threadpoolctl, "threadpool_info", lambda: [dict(internal_api="openmp", filepath="/x/libgomp.so", num_threads=4)])
    with pytest.raises(TH.UnThreadNonEfficace, match="openmp"):
        TH.un_thread()
    monkeypatch.setattr(threadpoolctl, "threadpool_info", lambda: [dict(internal_api="openmp", filepath="/x/libgomp.so", num_threads=1)])
    TH.un_thread()


@pytest.mark.parametrize("modulo,funzioni", [("pipeline.s03_etichette.misura", ["misura_livello"]), ("pipeline.s04_quando.stadio", ["esegui"]),
                                             ("pipeline.s04_quando.verifica", ["verifica"]), ("pipeline.s04_quando.caso", ["repliche_caso"]),
                                             ("pipeline.s05_quanto_verso.stadio", ["esegui"]), ("pipeline.s05_quanto_verso.verifica", ["verifica", "rilancia_piega"]),
                                             ("pipeline.s05_quanto_verso.calcolo", ["lavora_piega"])])
def test_l_helper_e_la_prima_istruzione_che_non_sia_docstring_o_import(modulo, funzioni):
    import importlib
    m = importlib.import_module(modulo)
    for nome in funzioni:
        corpo = ast.parse(inspect.getsource(getattr(m, nome))).body[0].body
        i = next(k for k, n in enumerate(corpo) if "un_thread" in ast.unparse(n))
        assert all(isinstance(n, (ast.Import, ast.ImportFrom)) or (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)) for n in corpo[:i]), (modulo, nome)
