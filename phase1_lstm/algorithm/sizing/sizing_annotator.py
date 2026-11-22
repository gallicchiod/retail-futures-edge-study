"""
sizing_annotator.py — Annotazione sizing S1d sui trade canonici (shadow/attivo).
================================================================================
Runtime del net-GBM sizing (docs/SIZING_STUDY_VERDICT.md, 2026-07-15) per il
motore canonico. Puramente ADDITIVO: annota i trade dict prodotti da
``run_canonical_replay`` con ``sizing_pred`` / ``sizing_mult`` senza toccare
entry/exit/pnl. L'applicazione del moltiplicatore alla size reale avviene solo
a valle (``size_fraction``) quando ``sizing.enabled=true``.

Regole di determinismo/causalità:
  • il modello per il mese M è fit SOLO sui mesi scorati < M del dataset
    (walk-forward; cache per cutoff — un replay OOS di marzo usa il pool < marzo);
  • mapping auto-calibrante entro il mese (quantili espandenti dei pred del mese
    stesso, warmup a 1.0×) — immune allo shift tra generazioni di modello;
  • seed fisso 42; stesso frame → stessa annotazione, bit-identica a ogni ciclo.

Failure policy (niente fallback silenziosi):
  • shadow (enabled=false): errore → log ERROR + trade senza campi sizing;
  • enabled=true: errore → eccezione dura (il sizing influenza gli ordini).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from algorithm.sizing.gbm_net_sizing import (
    NATIVE_FEATURES,
    NetSizingModel,
    fit_net_gbm,
    selfcal_multipliers,
)

log = logging.getLogger('sizing_annotator')

DEFAULT_DATASET = 'storage/research/gbm_dynamic/sizing_dataset_native.csv'
MIN_POOL_TRADES = 300


class InsufficientPoolError(ValueError):
    """Pool walk-forward < MIN_POOL_TRADES per il mese richiesto (caso atteso
    per i primissimi mesi storici: si replica senza sizing, come da studio)."""


class SizingAnnotator:
    """Annota trade canonici con pred net-GBM e moltiplicatore S1d.

    Args:
        dataset_path: CSV prodotto da ``scripts/build_sizing_dataset.py``.
        scheme:       schema quintile→moltiplicatore ('mild'|'med'|'aggr').
        warmup:       n. trade iniziali del mese a 1.0× (auto-calibrazione).
        quant:        passo di quantizzazione del moltiplicatore (0.5 = contratti
                      interi su base 2 MGC). None/0 = continuo.
        enabled:      True = il moltiplicatore verrà applicato alla size reale
                      (failure → eccezione); False = shadow (solo logging).
    """

    def __init__(self, dataset_path: str = DEFAULT_DATASET, scheme: str = 'med',
                 warmup: int = 25, quant: Optional[float] = 0.5,
                 enabled: bool = False):
        self.scheme = scheme
        self.warmup = int(warmup)
        self.quant = float(quant) if quant else None
        self.enabled = bool(enabled)
        path = Path(dataset_path)
        if not path.exists():
            raise FileNotFoundError(
                f'sizing dataset assente: {path} — eseguire '
                f'scripts/build_sizing_dataset.py')
        self._ds = pd.read_csv(path)
        missing = [c for c in NATIVE_FEATURES if c not in self._ds.columns]
        if missing:
            raise ValueError(f'sizing dataset senza feature native: {missing}')
        self._models: dict[str, NetSizingModel] = {}   # cutoff month -> model

    # ------------------------------------------------------------------ model
    def _model_for(self, month: str) -> NetSizingModel:
        """Net-GBM walk-forward per il mese dato: fit sul pool dei mesi < month."""
        if month not in self._models:
            pool = self._ds[self._ds.mo < month]
            if len(pool) < MIN_POOL_TRADES:
                raise InsufficientPoolError(
                    f'pool sizing insufficiente per {month}: {len(pool)} trade '
                    f'(< {MIN_POOL_TRADES})')
            self._models[month] = fit_net_gbm(pool, NATIVE_FEATURES)
            log.info('sizing: net-GBM fit per %s su %d trade (mesi < %s)',
                     month, len(pool), month)
        return self._models[month]

    # --------------------------------------------------------------- annotate
    def annotate(self, buy_trades: list[dict[str, Any]],
                 sell_trades: list[dict[str, Any]],
                 bars: pd.DataFrame) -> None:
        """Annota (in place) i trade canonici di un replay.

        Per ogni trade: pred dal bar di ENTRY (protocollo validato nello studio)
        + pred dal bar di SEGNALE (candidato per l'attivazione real-time, il bar
        di entry non è ancora chiuso quando si piazza l'ordine) + moltiplicatore
        S1d auto-calibrante sui pred entry-bar in ordine cronologico per mese.

        Args:
            buy_trades / sell_trades: output di ``run_canonical_replay``.
            bars: il frame usato per il replay (stesso indexing posizionale di
                  ``entry_bar`` / ``signal_bar``).
        """
        trades = sorted(buy_trades + sell_trades, key=lambda t: int(t['entry_bar']))
        if not trades:
            return
        feats = bars.reindex(columns=NATIVE_FEATURES)
        months = pd.to_datetime(bars['timestamp']).dt.strftime('%Y-%m').values

        entry_rows = feats.iloc[[int(t['entry_bar']) for t in trades]]
        signal_rows = feats.iloc[[int(t['signal_bar']) for t in trades]]
        trade_month = [str(months[int(t['entry_bar'])]) for t in trades]

        preds = np.full(len(trades), np.nan)
        preds_sig = np.full(len(trades), np.nan)
        mults = np.ones(len(trades))
        annotated = np.zeros(len(trades), dtype=bool)
        for m in sorted(set(trade_month)):
            idx = [k for k, tm in enumerate(trade_month) if tm == m]
            try:
                model = self._model_for(m)
            except InsufficientPoolError as e:
                # Il pool di un mese sono TUTTI i trade certificati dei mesi
                # precedenti: se è sotto il minimo è perché la storia è ancora
                # corta, e il passato non cresce. È un fatto DI QUEL MESE, non
                # un guasto — quel mese resta senza sizing (moltiplicatore
                # implicito 1,0) e gli altri vengono annotati normalmente.
                # Vale anche a sizing acceso: far fallire l'intero replay per un
                # mese di warmup toglierebbe il sizing pure ai mesi che ce l'hanno.
                log.warning('sizing: %s in warmup, nessun moltiplicatore (%s)', m, e)
                continue
            preds[idx] = model.predict_net(entry_rows.iloc[idx])
            preds_sig[idx] = model.predict_net(signal_rows.iloc[idx])
            mults[idx] = selfcal_multipliers(
                preds[idx], scheme=self.scheme, warmup=self.warmup,
                quant=self.quant)
            annotated[idx] = True

        for k, t in enumerate(trades):
            if not annotated[k]:
                continue
            t['sizing_pred'] = round(float(preds[k]), 6)
            t['sizing_pred_signal_bar'] = round(float(preds_sig[k]), 6)
            t['sizing_mult'] = round(float(mults[k]), 4)
            t['sizing_scheme'] = self.scheme
            t['sizing_applied'] = bool(self.enabled)

    def annotate_safe(self, buy_trades: list[dict[str, Any]],
                      sell_trades: list[dict[str, Any]],
                      bars: pd.DataFrame) -> None:
        """Wrapper con failure-policy: shadow → log ERROR e prosegue senza campi;
        enabled → rilancia (il sizing influenza gli ordini, non si degrada)."""
        try:
            self.annotate(buy_trades, sell_trades, bars)
        except InsufficientPoolError as e:
            # Il warmup è già gestito per-mese dentro annotate(): se arriva
            # fin qui il pool è insufficiente per una ragione diversa (dataset
            # assente, certificati spariti) e a sizing acceso è un errore duro —
            # il moltiplicatore governa gli ordini, non si degrada in silenzio.
            if self.enabled:
                raise
            log.error('sizing shadow: pool insufficiente (%s) — trade senza '
                      'campi sizing', e)
        except Exception:
            if self.enabled:
                raise
            log.exception('sizing shadow: annotazione fallita (trade senza campi sizing)')


def from_config(cfg: dict[str, Any]) -> Optional[SizingAnnotator]:
    """Costruisce l'annotator dal blocco ``sizing`` del global_config del run.

    Blocco assente o ``sizing.shadow=false`` con ``sizing.enabled=false`` →
    ``None`` (nessuna annotazione). Default con blocco presente: shadow attivo.
    """
    block = cfg.get('sizing') or {}
    enabled = bool(block.get('enabled', False))
    shadow = bool(block.get('shadow', True))
    if not (enabled or shadow):
        return None
    # Il dataset è PER ASSET. Ometterlo faceva cadere qualunque asset sul file di
    # gold (net-GBM allenato su XAU/USD spot): è il difetto del 2026-08-02, e la
    # metà lettrice va chiusa qui, non solo nel builder. Fuori dal namespace gold
    # l'omissione è un errore duro — il moltiplicatore governa la size.
    ds = block.get('dataset')
    if not ds:
        from algorithm.storage.artifact_resolver import active_runs_root
        root = active_runs_root()
        if root != 'storage/runs':
            raise ValueError(
                f"sizing: manca 'sizing.dataset' nel config e il namespace attivo "
                f"e' {root}. Senza dichiararlo si userebbe il dataset di gold "
                f"(altro strumento). Rigenerarlo con "
                f"scripts/build_sizing_dataset.py --asset <asset> e scrivere il "
                f"percorso in sizing.dataset.")
        ds = DEFAULT_DATASET
    return SizingAnnotator(
        dataset_path=str(ds),
        scheme=str(block.get('scheme', 'med')),
        warmup=int(block.get('warmup', 25)),
        quant=block.get('quant', 0.5),
        enabled=enabled,
    )
