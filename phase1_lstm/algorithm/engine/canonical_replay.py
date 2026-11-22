"""Canonical trade replay engine.

Single source of truth for the TP/SL/time-stop simulation logic.

Used by:
  - scripts/rebuild_canonical_oos_ledger.py  (OOS ledger rebuild)
  - gold_live.py  run_simulator  (live OOS / historical simulation)

This guarantees 100% parity between the historical validated OOS ledger
and what the live system simulates. No kill-switch, no extra filters beyond
what DualEngine already applied when it emitted the signals.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import os

import pandas as pd

# ---------------------------------------------------------------------------
# Constants (must match rebuild_canonical_oos_ledger.py)
# ---------------------------------------------------------------------------
DELAY_WINDOW: int = 3    # max bars to wait for price confirmation after signal
TIME_STOP: int = 240     # default time_stop if not in config (configs override via time_stop_bars)

# PREZZO D'INGRESSO — modalità (31/08/2026; FAIL CLOSED dal 08/09/2026).
#
# 2026-09-08 — mandato PIPELINE REPAIR §1A: il DEFAULT È RIMOSSO. Un replay
# senza modalità d'ingresso dichiarata non è un replay: è un numero senza la
# sua ipotesi d'esecuzione. Il default storico `open_of_entry_bar` conteneva
# look-ahead di una barra su OGNI trade e ha prodotto certificati non
# ottenibili (+36,42 dichiarato contro −13,24 causale su gold_mgc). Chi
# replica DICHIARA; l'assenza è un errore duro, mai un ripiego.
#
#   "open_of_entry_bar" (storico) — `_find_delay_entry` sceglie la barra j
#       guardando il suo CLOSE, e si entra a `open[j]`: un prezzo formatosi 59
#       secondi PRIMA che quel close esista. È look-ahead di una barra, su OGNI
#       trade. Misurato sui 13 mesi certificati: +24,06 così, −21,84 entrando
#       alla barra dopo la conferma. L'intero vantaggio sta lì.
#   "limit_at_threshold" (causale ed ESEGUIBILE) — la soglia di conferma
#       (`close_segnale × (1 ∓ 0,0005)`) è nota NELL'ISTANTE del segnale: si
#       piazza un ordine limite a quel prezzo, valido la finestra. Se una barra
#       la attraversa (low ≤ soglia ≤ high) l'esecuzione avviene ESATTAMENTE
#       alla soglia; altrimenti si entra a mercato all'apertura della barra
#       successiva alla finestra. Nessuna informazione futura: il livello è
#       deciso prima, il mercato lo tocca o non lo tocca.
ENTRY_PRICE_MODE: str | None = None   # nessun default: si dichiara, sempre

_ENTRY_MODES = ("open_of_entry_bar", "limit_at_threshold")


class EntryModeUndeclared(RuntimeError):
    """Nessuna modalità d'ingresso dichiarata: errore duro, mai un ripiego."""


def declare_entry_price_mode(mode: str, *, source: str) -> str:
    """Dichiara la modalità d'ingresso per il processo corrente.

    ``source`` è la provenienza (overlay dell'asset, campo del certificato,
    argomento di riga di comando): entra nei messaggi d'errore perché una
    modalità senza provenienza è indistinguibile da un default.
    """
    if mode not in _ENTRY_MODES:
        raise ValueError(f"entry_mode={mode!r} da {source}: ammessi {_ENTRY_MODES}")
    os.environ["GOLD_ENTRY_PRICE_MODE"] = mode
    return mode


def entry_mode_for_asset(asset: str, root: Path | None = None) -> str:
    """Modalità dichiarata nell'overlay dell'asset. Assente = errore duro."""
    base = root or Path(__file__).resolve().parents[2]
    ov = base / "config" / "assets" / f"{asset}.json"
    if not ov.exists():
        raise EntryModeUndeclared(
            f"{asset}: overlay {ov} assente — impossibile dichiarare entry_mode")
    import json as _json
    mode = ((_json.loads(ov.read_text()).get("execution") or {}).get("entry_mode"))
    if not mode:
        raise EntryModeUndeclared(
            f"{asset}: `execution.entry_mode` assente in {ov.name}. FAIL CLOSED "
            f"(mandato 08/09/2026 §1A): nessun default viene assunto. "
            f"Dichiarare {_ENTRY_MODES} nell'overlay.")
    return declare_entry_price_mode(mode, source=f"overlay {ov.name}")


def resolve_entry_price_mode() -> str:
    """Modalita' del prezzo d'ingresso — input DICHIARATO del processo (D0, 04/09/2026).

    Ordine di risoluzione: variabile d'ambiente ``GOLD_ENTRY_PRICE_MODE``
    (dichiarata dal chiamante: regenerate_chain_certificates via --entry-mode,
    run_full_pipeline dal campo ``execution.entry_mode`` dell'overlay asset,
    verify_fixed_point dal campo ``entry_mode`` del certificato) →
    ``ENTRY_PRICE_MODE`` se dichiarato dal chiamante → **errore duro**. Un valore sconosciuto e' un errore duro, mai un
    ripiego silenzioso. Il certificato STAMPA la modalita' usata: un numero
    senza la sua modalita' d'ingresso non e' un certificato (CLAUDE.md
    §CAUSALITA', regola 5).
    """
    mode = os.environ.get("GOLD_ENTRY_PRICE_MODE") or ENTRY_PRICE_MODE
    if not mode:
        raise EntryModeUndeclared(
            "nessuna modalita' d'ingresso dichiarata. FAIL CLOSED (mandato "
            "08/09/2026 §1A): il default storico `open_of_entry_bar` e' stato "
            "RIMOSSO perche' conteneva look-ahead su ogni trade. Dichiarare "
            "`execution.entry_mode` nell'overlay dell'asset, oppure "
            "GOLD_ENTRY_PRICE_MODE, oppure chiamare declare_entry_price_mode().")
    if mode not in _ENTRY_MODES:
        raise ValueError(
            f"GOLD_ENTRY_PRICE_MODE={mode!r} non valido: ammessi {_ENTRY_MODES}")
    return mode


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _find_delay_entry(cl: np.ndarray, n: int, signal_bar: int, side: str) -> int:
    """Return the first bar after signal_bar where price confirms the trade direction."""
    sig_close = cl[signal_bar]
    if side == "BUY":
        threshold = sig_close * 0.9995
        for j in range(signal_bar + 1, min(signal_bar + DELAY_WINDOW + 1, n)):
            if cl[j] > threshold:
                return j
    else:
        threshold = sig_close * 1.0005
        for j in range(signal_bar + 1, min(signal_bar + DELAY_WINDOW + 1, n)):
            if cl[j] < threshold:
                return j
    return min(signal_bar + DELAY_WINDOW + 1, n - 1)


def _build_ts_index(bars: pd.DataFrame) -> dict[str, int]:
    """Build dual-format timestamp→index map (handles numpy/pandas string representations)."""
    ts_pd = pd.to_datetime(bars["timestamp"])
    idx: dict[str, int] = {}
    for i, t in enumerate(ts_pd):
        idx[str(t)] = i
        idx[str(bars["timestamp"].iloc[i])] = i
    return idx


# ---------------------------------------------------------------------------
# Core replay function
# ---------------------------------------------------------------------------

def replay_signals(
    bars: pd.DataFrame,
    signals_df: pd.DataFrame,
    cfg: Any,
    side: str = "BUY",
) -> list[dict[str, Any]]:
    """Simulate trades from a signal DataFrame for BUY or SELL side.

    For BUY  (side="BUY"):  signal==+1, long entry, TP above / SL below.
    For SELL (side="SELL"): signal==-1, short entry, TP below / SL above.

    Args:
        bars:       Full OHLCV bar DataFrame with 'use_atr' and 'timestamp'.
        signals_df: DataFrame with 'signal', 'timestamp', and optional prob/score cols.
                    May be the same object as bars when signals are embedded in it.
        cfg:        BuyProductionConfig or SellProductionConfig (provides
                    tp_atr_mult, sl_atr_mult, min_gap_bars, time_stop_bars, cost_pct).
        side:       "BUY" or "SELL".

    Returns:
        List of trade dicts with entry/exit metadata.
    """
    _entry_mode = resolve_entry_price_mode()
    cost       = cfg.cost_pct / 100.0   # ripiego: usato solo senza libro dei costi
    # SORGENTE UNICA DEL COSTO (2026-07-29): `algorithm.costs.cost_book`.
    # Sostituisce il piatto `cfg.cost_pct` E la curva `cost_for_hour` che era accesa
    # solo nel backtest IS (gold_train.py:1285), cosi' che IS e OOS dello stesso run
    # prezzavano in due modi diversi. Il costo si calcola PER GAMBA:
    #     gamba = mezzo_spread(ora) + 100 * commissione_lato / (prezzo * moltiplicatore)
    # perche' la commissione e' in dollari su un nozionale che dipende dal prezzo, e
    # ingresso e uscita cadono quasi sempre in ore diverse.
    # Lo spread viene dal MINUTO esatto quando lo si conosce (copertura 98,7% sul
    # certificato); il libro orario e' il ripiego.
    _book = None
    _minute_spread = None
    try:
        from algorithm.costs import load_cost_book
        from algorithm.storage.artifact_resolver import active_runs_root
        _rr = Path(str(active_runs_root())).name
        _asset = "gold_mgc" if _rr == "runs" else _rr.replace("runs_", "")
        _book = load_cost_book(_asset)
        if _book.minute_spread_path:
            _p = Path(_book.source_path).resolve().parents[2] / _book.minute_spread_path
            if _p.exists():
                _minute_spread = pd.read_parquet(_p)["spread_pct"]
    except Exception as _cb_exc:  # noqa: BLE001
        # ERRORE DURO dal 2026-07-29. Prima qui c'era un `warning` e si ricadeva sul
        # piatto `cfg.cost_pct` (default 0,0264). Ma questa e' l'UNICA riga del sistema
        # che sottrae davvero il costo dal lordo (`net_pnl = gross_pnl - _trade_cost`,
        # piu' sotto): un ripiego qui non e' un dettaglio di logging, e' un P&L calcolato
        # con un costo inventato. Misurato: senza libro, BTC pagherebbe quello dell'oro
        # (0,0088% contro 0,0387% misurati su MBT, 4,4x) — esattamente il difetto che la
        # campagna dei costi esisteva per chiudere, e nulla lo avrebbe segnalato.
        # `.claude/rules/conventions.md`: niente fallback silenziosi, il rollback e' git.
        # Per procedere serve un libro MISURATO: `core/scripts/build_cost_book.py --asset <a>`.
        raise RuntimeError(
            f"replay canonico senza libro dei costi per '{_asset}': {_cb_exc}. "
            f"Il P&L verrebbe calcolato con un costo inventato ({cfg.cost_pct:.4f}%), "
            f"e nessun cancello se ne accorgerebbe. Costruire il libro con "
            f"`venv/bin/python core/scripts/build_cost_book.py --asset {_asset}`."
        ) from _cb_exc
    # Trailing stop: trail_atr = distance from best price; trail_arm = profit (in ATR)
    # needed to arm trailing. None disables it (back to fixed TP/SL).
    _trail_atr = getattr(cfg, "trail_atr_mult", None)
    _trail_atr = float(_trail_atr) if _trail_atr not in (None, 0, 0.0) else None
    _trail_arm = float(getattr(cfg, "trail_arm_atr", 1.0) or 1.0)
    # Dynamic TP support: read the 52-week ATR percentile column if present.
    _dynamic_tp = bool(getattr(cfg, "dynamic_tp", False))
    _atr_pctile = None
    if _dynamic_tp and "atr_percentile_52w" in bars.columns:
        import pandas as _pd
        _atr_pctile = _pd.to_numeric(bars["atr_percentile_52w"], errors="coerce").to_numpy()
    elif _dynamic_tp:
        _dynamic_tp = False
    tp_atr     = cfg.tp_atr_mult
    sl_atr     = cfg.sl_atr_mult
    min_gap    = cfg.min_gap_bars
    time_stop  = getattr(cfg, "time_stop_bars", TIME_STOP)
    min_dur    = getattr(cfg, "min_duration_bars", 0)  # minimum hold: delay SL/TS for first N bars

    n   = len(bars)
    op  = bars["open"].values.astype(float)
    hi  = bars["high"].values.astype(float)
    lo  = bars["low"].values.astype(float)
    cl  = bars["close"].values.astype(float)
    atr = bars["use_atr"].values.astype(float)
    ts  = bars["timestamp"].values

    # Session-only assets (cfg.force_close_eod): map each bar to the LAST bar of its
    # trading session so open positions are flat before the overnight gap. A new
    # session starts when the inter-bar gap exceeds 60 minutes (robust to DST shifts
    # and half-days without needing exchange-calendar config). Gold never sets the
    # flag → this block is skipped entirely (byte-identical).
    _force_eod = bool(getattr(cfg, "force_close_eod", False))
    session_last_bar: np.ndarray | None = None
    if _force_eod and n > 0:
        ts_pd = pd.to_datetime(bars["timestamp"], utc=True)
        gaps = ts_pd.diff().dt.total_seconds().fillna(0.0).to_numpy()
        session_id = np.cumsum(gaps > 3600.0)
        session_last_bar = np.empty(n, dtype=np.int64)
        last_idx = n - 1
        for k in range(n - 1, -1, -1):
            session_last_bar[k] = last_idx
            if k > 0 and session_id[k - 1] != session_id[k]:
                last_idx = k - 1

    ts_to_idx = _build_ts_index(bars)

    sig_value    = 1 if side == "BUY" else -1
    side_signals = signals_df[signals_df["signal"] == sig_value].copy()

    trades: list[dict[str, Any]] = []
    last_signal_bar = -9999

    for _, row in side_signals.iterrows():
        sig_ts = str(row.get("timestamp", ""))
        i = ts_to_idx.get(sig_ts)
        if i is None or i >= n - 1:
            continue
        if (i - last_signal_bar) < min_gap:
            continue

        last_signal_bar = i
        entry_bar = _find_delay_entry(cl, n, i, side)
        if entry_bar >= n:
            continue

        if _entry_mode == "limit_at_threshold":
            # Ordine limite alla soglia decisa AL SEGNALE (nessun dato futuro).
            # Eseguito alla soglia dalla prima barra della finestra che la
            # attraversa; se nessuna la tocca, ingresso a mercato all'apertura
            # della barra dopo la finestra (stesso ripiego della regola).
            _thr = cl[i] * (0.9995 if side == "BUY" else 1.0005)
            entry_price = None
            for _j in range(i + 1, min(i + DELAY_WINDOW + 1, n)):
                if lo[_j] <= _thr <= hi[_j]:
                    entry_bar, entry_price = _j, _thr
                    break
            if entry_price is None:
                entry_bar = min(i + DELAY_WINDOW + 1, n - 1)
                entry_price = op[entry_bar]
        else:
            entry_price = op[entry_bar]
        entry_atr   = atr[i]

        # Time-stop per-trade (2026-07-30): colonna opzionale `time_stop_override`
        # sui segnali, scritta dal layer policy (regola X3: time-stop difensivo sui
        # segnali a p_bigwin bassa, replay-validata su gold_mgc). Colonna assente o
        # NaN = comportamento bit-identico al time_stop del config. Valore non
        # positivo = errore duro (mai un default silenzioso).
        _ts_eff = time_stop
        if "time_stop_override" in side_signals.columns:
            _tso = row.get("time_stop_override")
            if _tso is not None and _tso == _tso:
                _ts_eff = int(_tso)
                if _ts_eff <= 0:
                    raise ValueError(f"time_stop_override non valido: {_tso!r}")

        # Stop e trailing per-trade (2026-08-02): stesso contratto additivo del
        # time-stop qui sopra — colonna assente o NaN = comportamento bit-identico
        # al config, quindi gold e ogni percorso che non le scrive sono un no-op
        # per costruzione. Servono a misurare le varianti "stop condizionato dal
        # GBM" (delega §2.2) e "trailing condizionato" (§3.3) sulla macchina di
        # produzione invece che su un valutatore parallelo. Valore non positivo =
        # errore duro: mai un default silenzioso su una leva di rischio.
        _sl_eff = sl_atr
        if "sl_atr_override" in side_signals.columns:
            _slo = row.get("sl_atr_override")
            if _slo is not None and _slo == _slo:
                _sl_eff = float(_slo)
                if _sl_eff <= 0:
                    raise ValueError(f"sl_atr_override non valido: {_slo!r}")
        _trail_eff = _trail_atr
        if "trail_atr_override" in side_signals.columns:
            _tro = row.get("trail_atr_override")
            if _tro is not None and _tro == _tro:
                _trail_eff = float(_tro)
                if _trail_eff <= 0:
                    raise ValueError(f"trail_atr_override non valido: {_tro!r}")


        # Dynamic TP: scale the take-profit with the recent volatility regime so
        # trend months (high ATR percentile) let winners run and range months
        # (low percentile) take profit sooner. Causal — uses the 52w ATR percentile
        # known at the signal bar. Enabled via cfg.dynamic_tp.
        tp_eff = tp_atr
        if _dynamic_tp and _atr_pctile is not None:
            try:
                _p = float(_atr_pctile[i])
                if _p == _p:  # not NaN
                    # pctile 0→×0.6, 0.5→×1.0, 1.0→×1.4
                    tp_eff = tp_atr * (0.6 + 0.8 * _p)
            except Exception:
                tp_eff = tp_atr

        if side == "BUY":
            tp_price = entry_price + tp_eff * entry_atr
            sl_price = entry_price - _sl_eff * entry_atr
        else:
            tp_price = entry_price - tp_eff * entry_atr
            sl_price = entry_price + _sl_eff * entry_atr

        exit_bar = exit_price = exit_reason = None
        # Session-only assets: never hold through the overnight gap — the scan (and the
        # time_stop fallback below) are bounded at the last bar of the entry's session.
        _last_scan = min(entry_bar + _ts_eff, n)
        _eod_bar = None
        if session_last_bar is not None:
            _eod_bar = int(session_last_bar[entry_bar])
            _last_scan = min(_last_scan, _eod_bar + 1)
        # ── Riempimento realistico (2026-07-29) ────────────────────────────────────────
        # REGOLA: un fill non puo' MAI essere migliore del prezzo di mercato nell'istante
        # in cui l'ordine diventa eseguibile. Prima il motore registrava sempre il livello
        # di trigger secco, anche quando la barra apriva gia' oltre.
        #
        # Perche' pesava tanto: `min_duration_bars = 5` sospende stop e trailing per le
        # prime 5 barre (`allow_sl_ts`), quindi le uscite avverse si CONCENTRANO sulla
        # barra di riaggancio — e li' meta' delle volte il mercato era gia' passato oltre
        # il livello. Il motore incassava cosi' il beneficio di due mondi incompatibili:
        # teneva vivi i trade che affondavano e risalivano dentro le 5 barre, E registrava
        # al livello intatto quelli che non risalivano. Misurato sui 12 mesi certificati:
        # −60,0 punti su gold e −44,2 su MGC, con circa meta' delle uscite in stop colpite.
        #
        # La correzione e' SIMMETRICA: si applica anche al take-profit, dove il gap e'
        # favorevole e la vecchia convenzione penalizzava il motore (misurato: 1 uscita su
        # 55, +0,000 punti — quindi non e' un contentino, e' coerenza).
        def _fill(level: float, favourable: bool, j: int) -> float:
            """Prezzo effettivo di un'uscita a livello `level` sulla barra `j`.

            `favourable=True` per il take-profit (il gap gioca a favore), False per stop e
            trailing (gioca contro). In entrambi i casi si prende il prezzo di mercato
            all'apertura quando questo ha gia' superato il livello.
            """
            o = op[j]
            if side == "BUY":
                return max(level, o) if favourable else min(level, o)
            return min(level, o) if favourable else max(level, o)

        # Trailing stop state: best favorable price reached + whether trailing is armed.
        best_px = entry_price
        trail_armed = False
        for j in range(entry_bar, _last_scan):
            h, l = hi[j], lo[j]
            # Minimum hold: delay SL/TS for first min_dur bars; TP always allowed.
            allow_sl_ts = (j >= entry_bar + min_dur)

            # ── Trailing stop (your idea: let it run, lock profit on pullback) ──
            if _trail_eff is not None:
                if side == "BUY":
                    if h > best_px:
                        best_px = h
                    # arm once profit exceeds the activation threshold
                    if not trail_armed and (best_px - entry_price) >= _trail_arm * entry_atr:
                        trail_armed = True
                    if trail_armed:
                        trail_px = best_px - _trail_eff * entry_atr
                        if allow_sl_ts and l <= trail_px and trail_px > sl_price:
                            exit_price, exit_reason, exit_bar = _fill(trail_px, False, j), "trail", j; break
                else:
                    if l < best_px:
                        best_px = l
                    if not trail_armed and (entry_price - best_px) >= _trail_arm * entry_atr:
                        trail_armed = True
                    if trail_armed:
                        trail_px = best_px + _trail_eff * entry_atr
                        if allow_sl_ts and h >= trail_px and trail_px < sl_price:
                            exit_price, exit_reason, exit_bar = _fill(trail_px, False, j), "trail", j; break

            if side == "BUY":
                if h >= tp_price and l <= sl_price:
                    exit_price, exit_reason, exit_bar = _fill(tp_price, True, j), "tp_gap", j; break
                elif h >= tp_price:
                    exit_price, exit_reason, exit_bar = _fill(tp_price, True, j), "tp",     j; break
                elif allow_sl_ts and l <= sl_price:
                    exit_price, exit_reason, exit_bar = _fill(sl_price, False, j), "sl",     j; break
            else:
                if l <= tp_price and h >= sl_price:
                    exit_price, exit_reason, exit_bar = _fill(tp_price, True, j), "tp_gap", j; break
                elif l <= tp_price:
                    exit_price, exit_reason, exit_bar = _fill(tp_price, True, j), "tp",     j; break
                elif allow_sl_ts and h >= sl_price:
                    exit_price, exit_reason, exit_bar = _fill(sl_price, False, j), "sl",     j; break

        if exit_bar is None:
            exit_bar = min(entry_bar + _ts_eff - 1, n - 1)
            exit_reason = "time_stop"
            if _eod_bar is not None and _eod_bar < exit_bar:
                exit_bar = _eod_bar
                exit_reason = "eod"
            exit_price = cl[exit_bar]

        if side == "BUY":
            gross_pnl = (exit_price - entry_price) / entry_price
        else:
            gross_pnl = (entry_price - exit_price) / entry_price

        _trade_cost = cost
        if _book is not None:
            from algorithm.costs import trade_cost_pct as _tcp
            _te = pd.Timestamp(ts[entry_bar]); _tx = pd.Timestamp(ts[exit_bar])
            _hse = _hsx = None
            if _minute_spread is not None:
                _se = _minute_spread.get(_te.floor("min"))
                _sx = _minute_spread.get(_tx.floor("min"))
                # meta' spread per gamba: il minuto ne da' uno intero
                _hse = None if _se is None or _se != _se else float(_se) / 2.0
                _hsx = None if _sx is None or _sx != _sx else float(_sx) / 2.0
            _trade_cost = _tcp(_book,
                               entry_hour_utc=_te.hour, entry_price=float(entry_price),
                               exit_hour_utc=_tx.hour, exit_price=float(exit_price),
                               entry_half_spread_pct=_hse,
                               exit_half_spread_pct=_hsx) / 100.0
        net_pnl = gross_pnl - _trade_cost

        # Optional probability / score columns (for record-keeping only).
        prob_col     = "buy_prob"     if side == "BUY" else "sell_prob"
        lstm_prob_col = "lstm_buy_prob" if side == "BUY" else "lstm_sell_prob"
        prob_val  = float(row.get(prob_col, row.get(lstm_prob_col, 0.0)) or 0.0)
        score_val = float(row.get("signal_score", row.get("lstm_score", 0.0)) or 0.0)

        # L4 (2026-06-11): persist the causal ENTRY context for live auditability
        # and loser analysis (was always null in trades.json). Purely additive —
        # no effect on the replay results.
        def _emf(col):
            try:
                v = row.get(col)
                return float(v) if v is not None and v == v else None
            except Exception:
                return None
        _entry_metrics = {
            "rsi": _emf("rsi"),
            "atr_percentile_52w": _emf("atr_percentile_52w"),
            "atr": _emf("atr"),
            "lstm_pivot_prob": _emf("lstm_pivot_prob"),
            "conf_abs": (abs((_emf("lstm_buy_prob") or 0.0) - (_emf("lstm_sell_prob") or 0.0))
                         if _emf("lstm_buy_prob") is not None and _emf("lstm_sell_prob") is not None else None),
            "cost_pct_applied": float(_trade_cost * 100.0),
        }

        trades.append({
            "side":          side,
            "entry_bar":     int(entry_bar),
            "exit_bar":      int(exit_bar),
            "entry_time":    str(ts[entry_bar]),
            "exit_time":     str(ts[exit_bar]),
            "entry_price":   float(entry_price),
            "exit_price":    float(exit_price),
            "gross_pnl":     float(gross_pnl),
            "net_pnl":       float(net_pnl),
            "pnl_pct_net":   float(net_pnl * 100.0),     # percentage form
            "exit_reason":   exit_reason,
            "duration_bars": int(exit_bar - entry_bar),
            "signal_bar":    int(i),
            "buy_prob":      prob_val if side == "BUY"  else 0.0,
            "sell_prob":     prob_val if side == "SELL" else 0.0,
            "lstm_score":    score_val,
            "entry_metrics": _entry_metrics,
        })

    return trades


# ---------------------------------------------------------------------------
# Public convenience function
# ---------------------------------------------------------------------------

def run_canonical_replay(
    bars: pd.DataFrame,
    buy_cfg: Any,
    sell_cfg: Any,
    signals_df: pd.DataFrame | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run the canonical TP/SL/time-stop replay for BUY and SELL sides.

    Args:
        bars:       Full OHLCV + feature DataFrame (with 'timestamp', OHLC, ATR).
                    When signals_df is None, bars must also contain a 'signal' column.
        buy_cfg:    BuyProductionConfig (provides tp/sl/gap/time_stop/cost).
        sell_cfg:   SellProductionConfig (same fields).
        signals_df: Optional separate DataFrame with signal annotations.
                    Defaults to bars itself when signals are embedded there.

    Returns:
        (buy_trades, sell_trades) — two lists of trade dicts.
        Each trade dict contains entry/exit bar indices, prices, net_pnl (fraction),
        pnl_pct_net (percentage), and metadata.
    """
    # Ensure use_atr column exists.
    if "use_atr" not in bars.columns:
        bars = bars.copy()
        if "atr_pct" in bars.columns and "close" in bars.columns:
            bars["use_atr"] = (
                pd.to_numeric(bars["atr_pct"], errors="coerce").fillna(0.0) / 100.0
                * pd.to_numeric(bars["close"],  errors="coerce").fillna(0.0)
            )
        elif "atr" in bars.columns:
            bars["use_atr"] = pd.to_numeric(bars["atr"], errors="coerce").fillna(0.0)
        else:
            raise ValueError(
                "bars must have 'use_atr', 'atr_pct' (+ 'close'), or 'atr' column"
            )

    if signals_df is None:
        signals_df = bars

    # Filter to pivot events only — exactly what ablation_replay did.
    # The candidates CSV contains ALL bars with a signal column; only rows
    # where is_event=True or lstm_is_event=True are genuine pivot events that
    # should trigger a trade. Without this filter, every bar with a non-zero
    # signal becomes a trade candidate, producing 30–60× too many trades.
    for _ecol in ("is_event", "lstm_is_event"):
        if _ecol in signals_df.columns:
            _mask = signals_df[_ecol].astype(str).str.lower().isin({"true", "1", "yes"})
            if _mask.any():
                signals_df = signals_df[_mask].copy()
                break

    buy_trades  = replay_signals(bars, signals_df, buy_cfg,  side="BUY")
    sell_trades = replay_signals(bars, signals_df, sell_cfg, side="SELL")
    return buy_trades, sell_trades


def compute_summary(
    buy_trades: list[dict[str, Any]],
    sell_trades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute aggregate performance metrics from canonical trades.

    Returns a dict compatible with the keys read from bt_results in run_simulator.
    net_pnl and total_pnl are in PERCENT (same as run_backtest_with_costs).
    """
    all_trades = buy_trades + sell_trades

    def _pf(tlist: list[dict]) -> float:
        wins   = sum(t["gross_pnl"] for t in tlist if t["gross_pnl"] > 0)
        losses = abs(sum(t["gross_pnl"] for t in tlist if t["gross_pnl"] < 0))
        return round(wins / losses, 4) if losses > 0 else float("inf")

    def _net_pf(tlist: list[dict]) -> float:
        wins   = sum(t["net_pnl"] for t in tlist if t["net_pnl"] > 0)
        losses = abs(sum(t["net_pnl"] for t in tlist if t["net_pnl"] < 0))
        return round(wins / losses, 4) if losses > 0 else float("inf")

    n_total   = len(all_trades)
    n_wins    = sum(1 for t in all_trades if t["net_pnl"] > 0)
    wr        = round(n_wins / n_total * 100, 2) if n_total > 0 else 0.0
    gross_pct = round(sum(t["gross_pnl"] * 100 for t in all_trades), 4)
    net_pct   = round(sum(t["net_pnl"]   * 100 for t in all_trades), 4)

    n_long  = len(buy_trades)
    n_short = len(sell_trades)
    long_wins  = sum(1 for t in buy_trades  if t["net_pnl"] > 0)
    short_wins = sum(1 for t in sell_trades if t["net_pnl"] > 0)

    return {
        "trades":       n_total,
        "pf":           _pf(all_trades),
        "net_pf":       _net_pf(all_trades),
        "wr":           wr,
        "net_wr":       wr,
        "total_pnl":    gross_pct,
        "net_pnl":      net_pct,
        "long_trades":  n_long,
        "long_wins":    long_wins,
        "long_pf":      _net_pf(buy_trades),
        "long_pnl":     round(sum(t["net_pnl"] * 100 for t in buy_trades), 4),
        "short_trades": n_short,
        "short_wins":   short_wins,
        "short_pf":     _net_pf(sell_trades),
        "short_pnl":    round(sum(t["net_pnl"] * 100 for t in sell_trades), 4),
    }
