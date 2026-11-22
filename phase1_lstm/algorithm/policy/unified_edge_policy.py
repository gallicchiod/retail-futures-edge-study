"""Unified edge policy — single source of truth shared by gold_train and gold_live.

This module encapsulates the production trading logic discovered and validated in
the 2026-06-05 edge-recovery work, as pure functions with no dependency on the
caller's class. Both the training pipeline (IS backtest / sweep) and the live /
OOS simulator import THIS module so the logic is byte-for-byte identical on both
sides — that is what makes the per-month results consistent and the freeze valid.

What it provides
----------------
1. FROZEN_PARAMS         — the robustness-validated global config
                           (+22.71% net, 10/10 months positive at MGC cost).
2. resolve_params(cfg)   — read params from a config dict, falling back to FROZEN.
3. apply_edge_filters(df, params)  — bad-hours + mean-reversion RSI gate.
4. resolve_cost_pct(cfg) — the MGC futures round-trip cost (not the spot default).

Key facts behind the logic (verified empirically):
- The LSTM probability does NOT predict trade outcome (WR ~19% at every prob
  level). Selection edge comes from structural filters, not prob thresholds.
- The system trades MGC Micro Gold futures (IBKR); real cost ≈ 0.0075%, not the
  0.0264% XAUUSD-spot default. Gross edge (+0.017%/trade) beats 0.0075% but not
  0.0264% — the cost correction is the single biggest lever.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd


# ── Frozen global config (robustness-validated 2026-06-05) ────────────────────
FROZEN_PARAMS: Dict[str, Any] = {
    "tp_atr_mult": 10.0,
    "sl_atr_mult": 0.8,   # updated 2026-06-21: 1.21 → 0.8 (validated, see comment below)
    "time_stop_bars": 360,
    "min_gap_bars_buy": 60,
    "min_gap_bars_sell": 30,
    # Trailing stop (chosen 2026-06-07 from the full 3-config comparison): trail=3 ATR,
    # armed after 2 ATR of profit. Best net↔WR point: +21.5% net at WR 29% (vs no-trail
    # +20.6% at WR 15%, trail4 +16.6%). Same return as no-trail but ~double the WR.
    "trail_atr_mult": 3.0,
    "trail_arm_atr": 2.0,
    # SL multiplier: 0.8×ATR validated 2026-06-21 in deterministic 11-month simulator.
    # Screen (2026-06-20): SL=0.8 improves net +6.97pp (+44.60%→+51.59%), PF 1.68→2.05,
    # 9/11 months positive (May26 regresses -0.87%, structural — sideways choppy).
    # SL=0.9 tested: strictly worse than 0.8 on all months. 0.8 is the optimal point.
    # Logic: tighter SL = smaller losses when wrong; winning trades exit via trail/TP
    # (unaffected by SL width). Trade counts identical = zero path-dependency confirmed.
    # Previously: 1.21×ATR (the IBKR MGC futures standard + some buffer for spread noise).
    # edge filters — FROZEN ABC (2026-06-09), validated in the DETERMINISTIC simulator.
    # bad_hours_utc: hours whose de-trended LSTM edge is negative (event-level analysis
    # 2026-06-09 on 182k events). Unblocks 00-01h (edge +0.020, was wrongly blocked) and
    # blocks 18-19h (edge -0.020, the worst hour, was wrongly allowed). The 8-11 EU-morning
    # and 20-21 transition stay blocked.
    # 04h added 2026-06-11: de-trended edge -0.008 (p=0.01) AND real-sim V2 test:
    # +28.11% vs +23.41%, improving ALL 10 months (the strongest robustness signature).
    # 06h CANDIDATE (2026-06-21, screen-only, NOT in frozen set): OOS-ledger screen on
    # 11 months showed WR=28.1% (-9.4pp), PF=1.42 for the hour (Tokyo open, thin Asia
    # liquidity). Screen gain: +0.02 PF, +0.7pp WR. Never simulator-validated; the
    # certified +51.28% reproduction (2026-06-23, bit-for-bit) ran WITHOUT it — the
    # config SSOT (edge_filters.bad_hours_utc) does not include 6 and overrides this
    # list at runtime anyway. Re-add only after real-simulator validation.
    "bad_hours_utc": [4, 8, 9, 10, 11, 18, 19, 20, 21],
    # weekend gate (2026-06-11): Sat+Sun entries are 59-60% SL-rate, -1.2% net
    # (thin liquidity). Real-sim: +1.03% net (-> +29.14%), 7/10 months improve.
    "bad_days_utc": [5, 6],
    "mean_reversion": True,
    "rsi_threshold": 55.0,
    # volatility gate: the de-trended 0.3-0.7 ATR-percentile band is the MOST profitable
    # (+0.0077%/event); the old 0.7 gate threw it away. 0.3 keeps it (real-sim +4.66%).
    "min_atr_percentile": 0.3,
    # confidence gate: block low-conviction entries. The direction-head edge rises
    # monotonically with |buy_prob - sell_prob|; on its own it over-cuts, but combined
    # with the bad_hours+vol levers it filters the extra candidates the wider vol gate
    # admits (real-sim: ABC together = +20.59% net deterministic, 8/10 months).
    "min_conf": 0.5,
    "min_adx": 0.0,  # trend gate OFF: tested, costs 2.8% net for only -16 trades/mo (not worth it)
    # Directional ADX gate for BUY (2026-06-21): in strong-trend regimes (ADX>30) BUY
    # signals consistently underperform — WR=34.2% (-3.2pp vs baseline), PF=1.40.
    # SELL in the same regime is ABOVE baseline (WR=40.1% +2.6pp, PF=2.10). The market
    # is directionally biased downward/bearish when ADX is high; fighting the trend with
    # BUY is low-edge. 0.0 = gate OFF (no-op). 30.0 = validated threshold.
    # Env-var override: GOLD_ADX_BUY_MAX (float, 0.0=off) for simulator testing.
    "adx_buy_max": 0.0,
    # Volatility regime gate (2026-06-21): vol_regime=1 (medium-low volatility) is the
    # "dead zone" — 32% of trades (523/1645) generating only 6% of net (+2.65/+44.60%).
    # PF in vol_regime=1 = 1.21 vs 1.90 in vol_regime=2. Skipping regime=1 improves
    # PF 1.76→1.91 at cost of -2.66% net (requires size-up x1.07 to recover).
    # Screen: 11/11 months remain positive. Needs simulator validation (path-dep possible).
    # 0 = gate OFF (no-op). 1 = skip vol_regime<=1. 2 = skip vol_regime<=2 (too aggressive).
    # Env-var override: GOLD_VOL_REGIME_MIN (int) for simulator testing without config edits.
    "vol_regime_min": 0,
    # P-ROLL score gate (2026-07-30, replay-validato su gold_mgc: −4,97 → +12,65 ·
    # 6/12 · peggiore −2,36, riferimenti in storage/research/signal_complete/gold_mgc/).
    # Soglia = quantile (1-keep) degli ultimi W `lstm_score` dei SEGNALI sopravvissuti
    # ai gate strutturali; finestra causale che ATTRAVERSA i mesi: lo stato al primo
    # segnale del frame è l'artefatto per-run calibration/proll_state.json (freeze:
    # scripts/freeze_proll_state.py; assente col gate attivo = ERRORE DURO, mai
    # fallback). keep=0.0 → gate OFF (gold invariato). SUPERSEDE il gate composito
    # causal_score_* (FASE A/B, mai attivato in produzione — RIMOSSO 2026-07-30).
    "score_roll_keep_frac": 0.0,
    "score_roll_w": 200,
    "score_roll_seed_scores": None,
    # MGC Micro Gold futures cost (IBKR, official). The cost is HOURLY: the spread is
    # tight in the liquid US/EU overlap and wide overnight. cost_per_trade_pct below
    # is the liquid-session value; use cost_for_hour() for a realistic per-trade cost.
    "cost_per_trade_pct": 0.0055,
    "slippage_pct": 0.0020,
}

# RIMOSSO 2026-07-29: SPOT_COST_PCT_LEGACY = 0.0264 era una costante senza consumatori,
# tenuta "per documentare cio' che era sbagliato". Un commento travestito da costante:
# il costo vive in algorithm/costs/cost_book.py, misurato dalle barre BID_ASK.

# Official IBKR MGC round-trip cost by UTC hour (commission ~0.0029% + real spread).
# Liquid US/EU overlap (13-20) → tight spread → 0.0075%. EU session (7-12, 21-23) →
# medium. Asia/overnight (0-6) → wide book → ~0.018%. Validated against the live TWS
# spread observed on the paper account (1.0pt overnight = 0.026%).
MGC_COST_BY_HOUR: Dict[int, float] = {
    **{h: 0.0180 for h in range(0, 7)},
    **{h: 0.0120 for h in range(7, 13)},
    **{h: 0.0075 for h in range(13, 21)},
    **{h: 0.0130 for h in range(21, 24)},
}


# Multi-asset cost context. GOLD leaves this None → cost_for_hour() returns the MGC
# curve byte-identically (the gold path never sets it). A non-gold asset pipeline calls
# set_active_asset_cost_model() at startup so the SAME cost_for_hour() used by
# canonical_replay / backtest_core prices trades with the asset's own curve — no
# call-site change. See config/assets/<asset>.json cost_model; gold parity is gated by
# the OOS parity harness (unset path is byte-identical, so gold cannot drift).
_ACTIVE_COST_BY_HOUR: Optional[Dict[int, float]] = None
_ACTIVE_COST_DEFAULT: Optional[float] = None


def set_active_asset_cost_model(by_hour_utc: Dict[int, float], default_pct: float) -> None:
    """Install a non-gold asset's per-UTC-hour cost curve for cost_for_hour().

    Fail-loud (NIENTE FALLBACK SILENZIOSI): both args required and validated, so a
    non-gold run can never silently fall back to the gold MGC curve.
    """
    if not isinstance(by_hour_utc, dict) or not by_hour_utc:
        raise ValueError("set_active_asset_cost_model: by_hour_utc must be a non-empty dict")
    if default_pct is None:
        raise ValueError("set_active_asset_cost_model: default_pct is required")
    global _ACTIVE_COST_BY_HOUR, _ACTIVE_COST_DEFAULT
    _ACTIVE_COST_BY_HOUR = {int(k): float(v) for k, v in by_hour_utc.items()}
    _ACTIVE_COST_DEFAULT = float(default_pct)


def clear_active_asset_cost_model() -> None:
    """Restore the gold MGC cost curve (tests / asset teardown)."""
    global _ACTIVE_COST_BY_HOUR, _ACTIVE_COST_DEFAULT
    _ACTIVE_COST_BY_HOUR = None
    _ACTIVE_COST_DEFAULT = None


def cost_for_hour(hour_utc: int) -> float:
    """Realistic round-trip cost % for a trade entered at the given UTC hour.

    Gold (default, active context unset): the MGC curve, unchanged. Non-gold: the
    curve installed via set_active_asset_cost_model().
    """
    try:
        if _ACTIVE_COST_BY_HOUR is not None:
            return float(_ACTIVE_COST_BY_HOUR.get(int(hour_utc), _ACTIVE_COST_DEFAULT))
        return float(MGC_COST_BY_HOUR.get(int(hour_utc), 0.0180))
    except Exception:
        return float(_ACTIVE_COST_DEFAULT) if _ACTIVE_COST_DEFAULT is not None else 0.0180


def resolve_params(config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge FROZEN_PARAMS with any overrides found in the config dict.

    Reads from config['optimal_execution'] (TP/SL/gap), config['edge_filters']
    (bad_hours/rsi) and config['live']['simulator'] (cost). Missing keys fall
    back to FROZEN_PARAMS so the system always has a complete, valid parameter set.
    """
    p = dict(FROZEN_PARAMS)
    if not isinstance(config, dict):
        return p
    oe = config.get("optimal_execution")
    if isinstance(oe, dict) and oe.get("enabled", False):
        for k in ("tp_atr_mult", "sl_atr_mult", "time_stop_bars",
                  "min_gap_bars_buy", "min_gap_bars_sell"):
            if oe.get(k) is not None:
                p[k] = oe[k]
    ef = config.get("edge_filters")
    if isinstance(ef, dict):
        for k in ("bad_hours_utc", "bad_days_utc", "mean_reversion", "rsi_threshold", "max_rsi_entry", "min_atr_percentile", "min_atr_rel_pct", "min_adx", "min_conf", "adx_buy_max", "vol_regime_min", "score_roll_keep_frac", "score_roll_w", "score_roll_seed_scores"):
            if ef.get(k) is not None:
                p[k] = ef[k]
    sim = ((config.get("live") or {}).get("simulator") or {})
    if sim.get("cost_per_trade_pct") is not None:
        p["cost_per_trade_pct"] = float(sim["cost_per_trade_pct"])
    if sim.get("slippage_pct") is not None:
        p["slippage_pct"] = float(sim["slippage_pct"])
    import os
    # Env-var overrides for the new directional/regime gates (2026-06-21).
    # Allow simulator testing without editing frozen run configs.
    _adx_buy = os.environ.get("GOLD_ADX_BUY_MAX")
    if _adx_buy not in (None, ""):
        try:
            p["adx_buy_max"] = float(_adx_buy)
        except ValueError:
            pass
    _vol_reg = os.environ.get("GOLD_VOL_REGIME_MIN")
    if _vol_reg not in (None, ""):
        try:
            p["vol_regime_min"] = int(_vol_reg)
        except ValueError:
            pass
    # Trail arm override: test trail_arm_atr without editing frozen configs.
    _trail_arm = os.environ.get("GOLD_TRAIL_ARM_ATR")
    if _trail_arm not in (None, ""):
        try:
            p["trail_arm_atr"] = float(_trail_arm)
        except ValueError:
            pass
    # SL multiplier override
    _sl_mult = os.environ.get("GOLD_SL_ATR")
    if _sl_mult not in (None, ""):
        try:
            p["sl_atr_mult"] = float(_sl_mult)
        except ValueError:
            pass
    return p


def resolve_cost_pct(config: Optional[Dict[str, Any]]) -> float:
    """Round-trip cost % (MGC futures). Single source for train/live/sweep."""
    p = resolve_params(config)
    return float(p["cost_per_trade_pct"]) + float(p["slippage_pct"])


def edge_filter_enabled(config: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(config, dict):
        return False
    ef = config.get("edge_filters")
    return bool(isinstance(ef, dict) and ef.get("enabled", False))


def compute_block_mask(
    df: pd.DataFrame, params: Optional[Dict[str, Any]] = None
) -> pd.Series:
    """Return a boolean Series: True where the signal should be suppressed.

    Pure function — no logging, no side effects. Two structural gates:
      - bad-hour gate: block entries in low-WR UTC hours
      - mean-reversion gate: BUY only when RSI < thr, SELL only when RSI > 100-thr
    """
    p = params or FROZEN_PARAMS
    if df is None or len(df) == 0 or "signal" not in df.columns:
        return pd.Series(False, index=getattr(df, "index", None))
    sig = pd.to_numeric(df["signal"], errors="coerce").fillna(0).astype(int)
    mask = pd.Series(False, index=df.index)

    bad_hours = set(int(h) for h in (p.get("bad_hours_utc") or []))
    if bad_hours and "timestamp" in df.columns:
        hrs = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").dt.hour
        mask |= (sig != 0) & hrs.isin(bad_hours)

    # Weekend/day gate (L1, 2026-06-11): block entries on configured UTC weekdays
    # (0=Mon..6=Sun). Trade analysis over 10 OOS months: Sat+Sun entries are 51
    # trades with 59-60% SL-rate and -1.2% net — thin weekend liquidity. Empty
    # default keeps behaviour unchanged unless bad_days_utc is set in config.
    bad_days = set(int(d) for d in (p.get("bad_days_utc") or []))
    if bad_days and "timestamp" in df.columns:
        dows = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").dt.dayofweek
        mask |= (sig != 0) & dows.isin(bad_days)

    if bool(p.get("mean_reversion", True)) and "rsi" in df.columns:
        rsi = pd.to_numeric(df["rsi"], errors="coerce")
        thr = float(p.get("rsi_threshold", 50.0))
        mask |= (sig == 1) & (rsi >= thr)
        mask |= (sig == -1) & (rsi <= (100.0 - thr))

    # Overbought ceiling (2026-06-11): block ANY entry when RSI is extreme-high.
    # Trade analysis over 10 OOS months: the top RSI quintile (>62) has 59% SL-rate
    # and ~zero net (+0.54 over 280 trades) — mostly SELLs fighting the structural
    # upward drift. Cutting it removes ~165 SL for ~no net cost (a pure WR lever).
    # 0.0 disables it.
    _max_rsi = float(p.get("max_rsi_entry", 0.0) or 0.0)
    if _max_rsi > 0.0 and "rsi" in df.columns:
        _rsi2 = pd.to_numeric(df["rsi"], errors="coerce")
        mask |= (sig != 0) & _rsi2.notna() & (_rsi2 >= _max_rsi)

    # Volatility gate: trade only in higher-volatility regimes. Real-trade analysis
    # (2026-06-07) shows net/trade rises monotonically with the 52w ATR percentile
    # (low-vol quintile loses, high-vol quintile makes 7x). Filtering to atr_pctile
    # >= min_atr_percentile lifts net (+20.6%→+26.5%), halves trade count (~87/mo),
    # and turns 3 weak months toward break-even (DEC/JUL/MAY). 0.0 disables it.
    _min_atr_p = float(p.get("min_atr_percentile", 0.0) or 0.0)
    if _min_atr_p > 0.0 and "atr_percentile_52w" in df.columns:
        ap = pd.to_numeric(df["atr_percentile_52w"], errors="coerce")
        mask |= (sig != 0) & (ap < _min_atr_p)

    # Absolute-volatility floor (2026-06-11): block entries when ATR as a % of price
    # is below the floor. Rationale: the round-trip cost is a fixed % of price, so at
    # low ABSOLUTE volatility the move physically cannot outrun the cost. Trade-level
    # analysis over 10 OOS months: the top atr_rel quintile (>0.069%) carries +18.4 of
    # the +23 total net, while the bottom two quintiles (<0.035%) lose -1.03 over 560
    # trades. Complements the RELATIVE 52w-percentile gate. 0.0 disables it.
    _min_atr_rel = float(p.get("min_atr_rel_pct", 0.0) or 0.0)
    if _min_atr_rel > 0.0 and "atr" in df.columns and "close" in df.columns:
        _atr = pd.to_numeric(df["atr"], errors="coerce")
        _cl = pd.to_numeric(df["close"], errors="coerce")
        _rel = (_atr / _cl) * 100.0
        mask |= (sig != 0) & _rel.notna() & (_rel < _min_atr_rel)

    # Confidence gate: require a minimum directional confidence |buy_prob - sell_prob|.
    # De-trended event analysis (2026-06-07) shows the LSTM direction head edge rises
    # monotonically with |bp-sp|: the >=0.5 bucket makes +0.0065%/event (p<1e-3) vs
    # ~0 for the low-confidence bucket. Blocks low-conviction entries. 0.0 disables it.
    _min_conf = float(p.get("min_conf", 0.0) or 0.0)
    if _min_conf > 0.0:
        bp = _first_num_col(df, ("lstm_buy_prob", "buy_prob", "p_buy"))
        sp = _first_num_col(df, ("lstm_sell_prob", "sell_prob", "p_sell"))
        if bp is not None and sp is not None:
            conf = (bp - sp).abs()
            mask |= (sig != 0) & conf.notna() & (conf < _min_conf)

    # Trend gate: require a minimum ADX (trend strength). Real-trade analysis shows
    # the no-trend bucket (ADX<18) makes ~4x less per trade; gating it ~halves the
    # trade count (to ~2/day) at the same net. Fixed threshold generalizes better
    # than a per-month dynamic one (tested 2026-06-07). 0.0 disables it.
    _min_adx = float(p.get("min_adx", 0.0) or 0.0)
    if _min_adx > 0.0:
        adxv = pd.to_numeric(df["adx"], errors="coerce") if "adx" in df.columns else None
        # Recompute ADX(14) from OHLC when the column is missing or mostly NaN
        # (the DEC25 feature issue) so the trend gate is consistent across months.
        if adxv is None or float(adxv.notna().mean()) < 0.5:
            adxv = compute_adx(df, period=14)
        if adxv is not None:
            mask |= (sig != 0) & adxv.notna() & (adxv < _min_adx)

    # Directional ADX gate for BUY (2026-06-21): in strong-trend regimes (ADX > threshold)
    # BUY signals underperform — the trend is directionally bearish and fighting it with
    # BUY entries gives low edge. SELL in the same regime is ABOVE baseline.
    # adx_buy_max=0.0 → gate OFF (no-op). adx_buy_max=30.0 → validated threshold.
    # Screen (OOS ledger, 11 months): BUY ADX>30 WR=34.2% (-3.2pp), PF=1.40; 11/11 months+.
    _adx_buy_max = float(p.get("adx_buy_max", 0.0) or 0.0)
    if _adx_buy_max > 0.0 and "adx" in df.columns:
        _adxv = pd.to_numeric(df["adx"], errors="coerce")
        mask |= (sig == 1) & _adxv.notna() & (_adxv > _adx_buy_max)

    # Volatility regime gate (2026-06-21): vol_regime=1 is the "dead zone" — medium-low
    # volatility where the trailing stop rarely fires far enough to overcome transaction
    # costs. 32% of trades in regime=1 generate only 6% of net at PF=1.21 vs 1.90
    # in regime=2. vol_regime_min=0 → gate OFF (no-op). vol_regime_min=2 → keep only
    # regime>=2 (skip regime 0 and 1). Pending simulator validation (path-dep possible).
    _vol_reg_min = int(p.get("vol_regime_min", 0) or 0)
    if _vol_reg_min > 0 and "volatility_regime" in df.columns:
        _vreg = pd.to_numeric(df["volatility_regime"], errors="coerce")
        mask |= (sig != 0) & _vreg.notna() & (_vreg < _vol_reg_min)

    # P-ROLL score gate (2026-07-30) — ULTIMO per costruzione: il suo stream sono
    # i segnali sopravvissuti a TUTTI i gate strutturali qui sopra (è lo stream su
    # cui è stato replay-validato: il frame convergente persiste i segnali finali).
    _srb = _score_roll_block(df, sig, p, mask)
    if _srb is not None:
        mask |= _srb
    return mask


def _score_roll_block(
    df: pd.DataFrame, sig: pd.Series, p: Dict[str, Any], prior_mask: pd.Series
) -> "pd.Series | None":
    """P-ROLL — soglia rolling sui SEGNALI (replay-validata su gold_mgc 2026-07-30:
    +12,65 · 6/12 · peggiore −2,36 contro P-BASE +9,71).

    Per il segnale i (in ordine temporale, tra i sopravvissuti ai gate strutturali):
    soglia = quantile(1-keep) degli ultimi W `lstm_score` dello stream, dove lo
    stream = seed (stato di fine mese precedente, artefatto per-run) + segnali del
    frame. Blocca se score < soglia. I primi W segnali della storia passano (nessuno
    storico). Causale puro: la soglia usa solo segnali PRECEDENTI; identica in batch
    e bar-by-bar perché lo stream cresce solo in avanti.

    Fail-loud (conventions): gate attivo senza seed esplicito (lista, anche vuota
    per il primo run) o con lstm_score NaN = errore, mai filtro silenziosamente
    diverso da quello validato.
    """
    keep = float(p.get("score_roll_keep_frac", 0.0) or 0.0)
    if not (0.0 < keep < 1.0):
        return None
    w = int(p.get("score_roll_w", 200) or 200)
    seed = p.get("score_roll_seed_scores")
    if seed is None:
        raise ValueError(
            "score_roll gate attivo ma score_roll_seed_scores assente: serve lo stato "
            "della finestra (artefatto per-run calibration/proll_state.json, lista "
            "vuota per il primo run). Niente fallback silenzioso.")
    seed_arr = np.asarray([float(x) for x in seed], dtype=np.float64)
    rows = df.index[((sig != 0) & ~prior_mask).to_numpy()]
    if not len(rows):
        return None
    sub = df.loc[rows]
    if "timestamp" in sub.columns:
        _ord = pd.to_datetime(sub["timestamp"], utc=True, errors="coerce")
        sub = sub.loc[_ord.sort_values(kind="stable").index]
    scores = pd.to_numeric(sub.get("lstm_score"), errors="coerce")
    if scores is None or bool(scores.isna().any()):
        n_nan = int(scores.isna().sum()) if scores is not None else -1
        raise ValueError(
            f"score_roll: lstm_score assente o NaN su {n_nan} segnali — errore duro.")
    sc = scores.to_numpy(dtype=np.float64)
    stream = np.concatenate([seed_arr, sc])
    off = len(seed_arr)
    blocked = []
    for i, ix in enumerate(sub.index):
        j = off + i
        if j >= w:
            thr = float(np.quantile(stream[j - w:j], 1.0 - keep))
            if sc[i] < thr:
                blocked.append(ix)
    out = pd.Series(False, index=df.index)
    if blocked:
        out.loc[blocked] = True
    return out


def _first_num_col(df: pd.DataFrame, names) -> "pd.Series | None":
    """Return the first present column among `names` as numeric, else None."""
    for nm in names:
        if nm in df.columns:
            return pd.to_numeric(df[nm], errors="coerce")
    return None


def compute_adx(df: pd.DataFrame, period: int = 14) -> "pd.Series | None":
    """ADX(period) from OHLC — used to fill the trend gate when 'adx' is NaN."""
    try:
        h = pd.to_numeric(df["high"], errors="coerce")
        l = pd.to_numeric(df["low"], errors="coerce")
        c = pd.to_numeric(df["close"], errors="coerce")
    except Exception:
        return None
    up = h.diff()
    dn = -l.diff()
    plus_dm = ((up > dn) & (up > 0)) * up
    minus_dm = ((dn > up) & (dn > 0)) * dn
    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / period, adjust=False).mean()
    plus_di = 100 * plus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan)
    minus_di = 100 * minus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.ewm(alpha=1 / period, adjust=False).mean()


def select_side_event_probs(df: pd.DataFrame):
    """Per-side event probability populations for threshold calibration (SSOT).

    Returns (buy_probs, sell_probs) — the BUY/SELL candidate probabilities that
    compute_side_thresholds quantiles over. Used by BOTH gold_train (IS sweep) and
    gold_live (OOS/live) so calibration keys off the SAME population in both paths.

    DETERMINISM: the population is derived ONLY from the immutable LSTM probability
    columns (lstm_pivot_prob / lstm_buy_prob / lstm_sell_prob), never from the
    ``signal`` column. ``signal`` is recomputed-and-rewritten into the stored OOS
    artifact every run, so keying off it makes calibration a run-to-run feedback
    loop (thresholds drift → trade count drifts → non-reproducible net). The probs
    are bit-identical across runs, so the event mask (pivot_prob > 0.5) and the side
    assignment (BUY where buy_prob > sell_prob, else SELL) are fully deterministic.
    """
    bp_all = pd.to_numeric(df.get("lstm_buy_prob"), errors="coerce")
    sp_all = pd.to_numeric(df.get("lstm_sell_prob"), errors="coerce")
    pivp = pd.to_numeric(df.get("lstm_pivot_prob"), errors="coerce") if "lstm_pivot_prob" in df.columns else None
    ev = (pivp > 0.5) if (pivp is not None and pivp.notna().any()) else None
    if ev is not None and bool(ev.any()):
        buy_side = ev & (bp_all > sp_all) & bp_all.notna()
        sell_side = ev & (sp_all >= bp_all) & sp_all.notna()
        return bp_all[buy_side], sp_all[sell_side]
    return bp_all.dropna(), sp_all.dropna()


def compute_side_thresholds(
    buy_probs: "pd.Series | np.ndarray",
    sell_probs: "pd.Series | np.ndarray",
    quantile: float = 0.02,
    target_per_side: Optional[int] = None,
) -> Dict[str, float]:
    """Per-model BUY/SELL confidence thresholds for the dual-engine orchestrator.

    The orchestrator ships frozen MAY26 gates (BUY 0.62 / SELL 0.92). Applied to
    per-month models with different prob scales they over-block — and, critically,
    on a side with few events the frozen gate would block that side entirely
    (the MAR/APR/SEP "5-9 trades" bug). Rule (single source of truth, used by both
    gold_train sweep and gold_live):

      - side with >20 events → quantile (or target-count) threshold
      - side with 1..20 events → permissive floor 0.02 (trust events; gate via
        edge_filters + gap, never leave it frozen)
      - side with 0 events → 2.0 sentinel (genuinely absent → stays empty)

    Returns {'buy_conf': float, 'sell_conf': float}.
    """
    def _side(vals) -> float:
        v = pd.Series(pd.to_numeric(pd.Series(vals), errors="coerce")).dropna()
        v = v[v > 0.01]
        n = len(v)
        if n == 0:
            return 2.0
        if n > 20:
            if target_per_side and int(target_per_side) > 0:
                t = int(target_per_side)
                thr = float(v.min()) if n <= t else float(v.nlargest(t).min())
            else:
                thr = float(v.quantile(quantile))
            return float(min(max(thr, 0.02), 0.97))
        return 0.02
    return {"buy_conf": _side(buy_probs), "sell_conf": _side(sell_probs)}


def apply_edge_filters(
    df: pd.DataFrame, params: Optional[Dict[str, Any]] = None
):
    """Apply edge filters to a signals frame. Returns (df, n_blocked).

    Zeroes 'signal' (and sets operational_signal=HOLD if present) on blocked rows.
    Identical logic for IS (train) and OOS/live.

    P-ROLL (2026-07-30): quando il gate rolling è attivo, i segnali che blocca
    vengono ANNOTATI in `score_roll_blocked` prima dell'azzeramento. Lo stream
    della finestra è definito sui sopravvissuti ai gate STRUTTURALI (pre-roll):
    un frame persistito dopo questo filtro perderebbe i bloccati dalla colonna
    `signal` e censurerebbe lo stream dei freeze script (seed dei run futuri
    errati — misurato in FASE V.1b: 416 persistiti contro 621 nello stream).
    La colonna appare SOLO col gate attivo: gold resta byte-identico.
    """
    p = params or FROZEN_PARAMS
    mask = compute_block_mask(df, p)
    n_blocked = int(mask.sum()) if mask is not None and len(mask) else 0
    keep = float(p.get("score_roll_keep_frac", 0.0) or 0.0)
    roll_active = 0.0 < keep < 1.0
    if n_blocked > 0 or roll_active:
        df = df.copy()
    if roll_active:
        p_noroll = dict(p)
        p_noroll["score_roll_keep_frac"] = 0.0
        structural = compute_block_mask(df, p_noroll)
        df["score_roll_blocked"] = (mask & ~structural).astype(int)
    if n_blocked > 0:
        df.loc[mask, "signal"] = 0
        if "operational_signal" in df.columns:
            df.loc[mask, "operational_signal"] = "HOLD"
    return df, n_blocked


def proll_stream_mask(df: pd.DataFrame) -> pd.Series:
    """Righe di un frame persistito che appartengono allo stream P-ROLL (SSOT).

    Lo stream su cui il gate è stato replay-validato = segnali sopravvissuti ai
    gate STRUTTURALI (pre-roll). Un frame annotato con la catena accesa persiste
    `signal` già censurato dal roll gate; la colonna marker `score_roll_blocked`
    (scritta da apply_edge_filters) conserva le righe censurate. I frame annotati
    prima della catena (o col gate spento) non hanno la colonna e il loro
    `signal` È l'insieme dei sopravvissuti strutturali.

    Consumatori: scripts/freeze_proll_state.py, scripts/verify_chain_artifacts.py.
    """
    sig = pd.to_numeric(df.get("signal"), errors="coerce").fillna(0) != 0
    if "score_roll_blocked" in df.columns:
        sig |= pd.to_numeric(df["score_roll_blocked"], errors="coerce").fillna(0) != 0
    return sig


__all__ = [
    "FROZEN_PARAMS",
    "resolve_params",
    "resolve_cost_pct",
    "edge_filter_enabled",
    "compute_block_mask",
    "compute_side_thresholds",
    "select_side_event_probs",
    "apply_edge_filters",
    "proll_stream_mask",
    "MGC_COST_BY_HOUR",
    "cost_for_hour",
    "set_active_asset_cost_model",
    "clear_active_asset_cost_model",
]
