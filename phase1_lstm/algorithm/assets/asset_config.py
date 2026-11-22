"""Asset overlay loader + config injector for the unified multi-asset engine.

`asset='gold'` is an **identity no-op**: every value in `config/assets/gold.json`
equals what `config/global_config.json` already holds, so applying the gold overlay
must not change any engine input (verified by `scripts/parity_gold_oos.sh`). A
non-gold asset injects its own symbol / market-hours / bad-hours / cost.

Contract (`.claude/rules/conventions.md` — NIENTE FALLBACK SILENZIOSI): a missing
overlay, a missing required key, or a still-`null` derived field raises a hard error.
Never a silent fall-back to gold values.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ASSETS_DIR = _REPO_ROOT / "config" / "assets"

_REQUIRED_TOP_KEYS = ("asset", "instrument", "paths", "market_hours", "cost_model")
_LIVE_RUNS_ROOT = "storage/runs"

# Functional market-hours keys read by MarketHoursConfig.from_dict + the weekend
# filter. Only these are injected (comments/extras ignored).
_MH_KEYS = (
    "enabled", "timezone", "allow_night", "session_open", "session_close",
    "block_entries_when_closed", "preclose_buffer_minutes", "preclose_exit_profit_only",
    "trading_days",
)


class AssetConfigError(RuntimeError):
    """Raised on any asset-overlay problem — missing file, key, or un-derived field."""




def load_asset_config(asset: str = "gold", assets_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Load and validate the overlay for ``asset`` (``config/assets/<asset>.json``)."""
    base = Path(assets_dir) if assets_dir is not None else _ASSETS_DIR
    path = base / f"{asset}.json"
    if not path.is_file():
        available = sorted(p.stem for p in base.glob("*.json")) if base.is_dir() else []
        raise AssetConfigError(
            f"No asset overlay for '{asset}' at {path}. Available: {available or 'none'}."
        )
    try:
        cfg: Dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AssetConfigError(f"Cannot read asset overlay {path}: {exc}") from exc

    missing = [k for k in _REQUIRED_TOP_KEYS if k not in cfg]
    if missing:
        raise AssetConfigError(f"Asset overlay {path} missing required keys: {missing}")
    if cfg.get("asset") != asset:
        raise AssetConfigError(
            f"Asset overlay {path} declares asset='{cfg.get('asset')}', expected '{asset}'."
        )
    runs_root = str(((cfg.get("paths") or {}).get("runs_root") or "")).rstrip("/")
    if asset != "gold" and runs_root == _LIVE_RUNS_ROOT:
        raise AssetConfigError(
            f"Asset '{asset}' has runs_root='{_LIVE_RUNS_ROOT}' — the LIVE glob; would pollute the "
            f"gold SSOT (VINCOLO #2). Use e.g. storage/runs_{asset}."
        )
    return cfg


def apply_asset_overlay(config: Dict[str, Any], asset_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Inject the asset overlay into a loaded global config dict (in place, returned).

    For gold every injected value equals the existing config value → identity no-op.
    Injects: data.symbol/interval, live.market_hours (functional keys),
    edge_filters.bad_hours_utc/bad_days_utc. Cost is installed separately (Stage B).
    """
    if not isinstance(config, dict):
        raise AssetConfigError("apply_asset_overlay: config must be a dict")
    inst = asset_cfg.get("instrument") or {}
    data = config.setdefault("data", {})
    if inst.get("symbol"):
        data["symbol"] = inst["symbol"]
        # GoldDataManager.__init__ reads the LIVE-FETCH symbol from
        # data_manager.symbol — NOT data.symbol.
        # Without this, any live fetch (get_raw_data/get_raw_data_range) for a
        # non-gold asset silently pulls GOLD bars under the asset's name (confirmed
        # 2026-07-21: contaminated the first sp500 train run). Gold's own overlay
        # symbol is "XAU/USD" too → identity no-op for gold.
        config.setdefault("data_manager", {})["symbol"] = inst["symbol"]
    if inst.get("interval"):
        data["interval"] = inst["interval"]
        # Same mismatch: GoldDataManager reads api.interval, not data.interval.
        config.setdefault("api", {})["interval"] = inst["interval"]

    # Per-asset raw CSV source. Gold keeps its default ('gold_data.csv') → not injected
    # (identity). A non-gold asset reads its own fetched file (storage/data/<asset>/...).
    if asset_cfg.get("asset") != "gold":
        _dcsv = (asset_cfg.get("paths") or {}).get("data_csv")
        if _dcsv:
            data["csv_file"] = _dcsv
            config.setdefault("data_manager", {})["csv_file"] = _dcsv
            # Sorgente STORICA del fetch di training. Senza questa chiave
            # get_raw_data_range ricade su data_source_config.historical_path, che
            # è unico per il repo e punta alla serie MGC: ogni asset non-gold
            # fetcherebbe barre di oro sotto il proprio nome. Gold non la riceve
            # (identità); per gold_mgc coincide con historical_path.
            config["data_manager"]["historical_csv"] = _dcsv
        # CRITICAL SAFETY: a non-gold run must NEVER touch the gold legacy pointers
        # (root gold_data.csv, storage/latest). Force 'never' so promotion of a new asset
        # cannot clobber the live gold SSOT. Gold keeps its default (promote_only) → identity.
        _pl = config.setdefault("training", {}).setdefault("pipeline", {})
        _pl["legacy_pointers_mode"] = "never"
        # A new asset has NO frozen production policy (gold uses rf012-frozen), so it must
        # sweep its OWN buy/sell policy during training. Gold keeps sweep_signals as-is.
        #
        # Ma solo come DEFAULT: se il run config lo dichiara esplicitamente, quel valore
        # vince. Sovrascrivere una scelta dichiarata è un override silenzioso — e serve
        # per davvero: un run di soli step 1-3 (fetch→features→labels) non ha output LSTM
        # su cui sweepare, quindi forzarlo a True lo farebbe fallire dopo aver già scritto
        # gli artefatti.
        if "sweep_signals" not in _pl:
            _pl["sweep_signals"] = True

    # (Qui viveva la risoluzione della chiave API dedicata ai non-gold. Rimossa il
    # 2026-07-26 con la sorgente remota: lo storico è un file locale IBKR, nessuna
    # chiave serve più. Recuperabile dalla storia git.)

    mh_src = asset_cfg.get("market_hours") or {}
    mh_dst = config.setdefault("live", {}).setdefault("market_hours", {})
    for k in _MH_KEYS:
        if k in mh_src:
            mh_dst[k] = mh_src[k]

    ef = config.setdefault("edge_filters", {})
    if asset_cfg.get("bad_hours_utc") is not None:
        ef["bad_hours_utc"] = asset_cfg["bad_hours_utc"]
    if asset_cfg.get("bad_days_utc") is not None:
        ef["bad_days_utc"] = asset_cfg["bad_days_utc"]

    # Cost curve travels WITH the (run-scoped) config so both the train-time backtest
    # and the sim/live process install it — no per-process wiring to forget. GOLD is
    # deliberately NOT injected: with no config['cost_model'], cost_for_hour() stays on
    # the MGC curve (unset context) → byte-identical (proven by the parity harness).
    if asset_cfg.get("asset") != "gold":
        cm = asset_cfg.get("cost_model") or {}
        if cm.get("by_hour_utc") is not None:
            config["cost_model"] = {
                "by_hour_utc": cm["by_hour_utc"],
                "default_pct": cm.get("default_pct"),
                "slippage_pct": cm.get("slippage_pct"),
            }

    # data_trading_hours travels WITH the (run-scoped) config too — same "no per-process
    # wiring to forget" reasoning as cost_model. gold_train.py reads this straight off
    # self.asset_cfg (loaded separately) for its own _filter_trading_session; gold_live.py
    # has no equivalent asset_cfg attribute, so its OOS/live bar-extension fetch
    # (_ensure_local_market_csv_upto) needs it here instead — see filter_trading_session()
    # below. GOLD is deliberately NOT injected (config/assets/gold.json has no
    # data_trading_hours key) → identity no-op.
    if asset_cfg.get("asset") != "gold":
        dth = asset_cfg.get("data_trading_hours")
        if dth:
            config["data_trading_hours"] = dth
    return config


def filter_trading_session(df: Any, config: Dict[str, Any]) -> Any:
    """Keep only real trading-session bars for an asset that trades a window.

    Reads config['data_trading_hours'] (injected by apply_asset_overlay for non-gold
    assets): drops bars outside [session_open,session_close) EXCHANGE-LOCAL time and
    outside trading_days. This strips the gap-filled synthetic 24/7 bars legacy source
    returns for a session-only asset (e.g. SPY RTH) so live/OOS bar extension never
    persists them (mirrors gold_train.py's _filter_trading_session, applied at training
    time on the same raw fetch). Gold has no data_trading_hours → identity no-op
    (byte-identical, returns df unchanged).

    DST-aware (fixed 2026-07-23): the session window is defined in the exchange's own
    local time (config['timezone'], e.g. "America/New_York") and converted per-bar via
    zoneinfo, not a fixed UTC offset — a fixed UTC window is only correct for one half
    of the year (e.g. SPY's 13:30-20:00 UTC only matches real RTH during EDT; during EST
    it silently drops the entire last hour of real trading, 20:00-21:00 UTC).
    """
    th = config.get("data_trading_hours") if isinstance(config, dict) else None
    if not th or "timestamp" not in getattr(df, "columns", []):
        return df
    # NIENTE FALLBACK SILENZIOSI: a legacy fixed-UTC block ({start_h,end_h,...}) has
    # none of the new keys — the permissive defaults below would silently disable the
    # filter (00:00-24:00 = no-op) and let gap-filled 24/7 bars through. Hard error.
    if "start_h" in th or "session_open" not in th:
        raise AssetConfigError(
            "data_trading_hours uses the LEGACY fixed-UTC schema (start_h/end_h) or is "
            "missing session_open. Migrate to the DST-aware schema: "
            '{"timezone": "America/New_York", "session_open": "09:30", '
            '"session_close": "16:00", "trading_days": [...]} '
            "(config/assets/<asset>.json + any run-scoped config snapshots)."
        )
    import pandas as pd
    from zoneinfo import ZoneInfo
    tz_name = th.get("timezone", "UTC")
    ts_utc = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    ts_local = ts_utc.dt.tz_convert(ZoneInfo(tz_name)) if tz_name != "UTC" else ts_utc
    minutes = ts_local.dt.hour * 60 + ts_local.dt.minute
    start_h, start_m = (int(x) for x in str(th.get("session_open", "00:00")).split(":"))
    end_h, end_m = (int(x) for x in str(th.get("session_close", "24:00")).split(":"))
    start = start_h * 60 + start_m
    end = end_h * 60 + end_m
    days = th.get("trading_days", [0, 1, 2, 3, 4])
    keep = ts_local.dt.dayofweek.isin(days) & (minutes >= start) & (minutes < end)
    return df.loc[keep.fillna(False)].reset_index(drop=True)


def install_asset_cost_from_config(config: Dict[str, Any]) -> None:
    """Install the active asset's per-hour cost curve if the config carries one.

    No-op for gold (no ``config['cost_model']``) → ``cost_for_hour()`` stays on the MGC
    curve. Called by every entry point that runs the replay (train backtest, sim, live)
    so the cost is set in whichever process executes — never a silent gold fallback.
    """
    if not isinstance(config, dict):
        return
    cm = config.get("cost_model")
    if not isinstance(cm, dict):
        return
    by_hour, default = cm.get("by_hour_utc"), cm.get("default_pct")
    if by_hour and default is not None:
        from algorithm.policy.unified_edge_policy import set_active_asset_cost_model
        set_active_asset_cost_model(by_hour, default)


def require_derived(cfg: Dict[str, Any]) -> None:
    """Assert the overlay is fully derived (safe for a real label/train run).

    Raises if a scaffold still has un-derived fields (symbol, bad_hours, cost).
    Gold passes trivially.
    """
    missing = []
    if (cfg.get("instrument") or {}).get("symbol") in (None, ""):
        missing.append("instrument.symbol")
    if cfg.get("bad_hours_utc") is None:
        missing.append("bad_hours_utc")
    cm = cfg.get("cost_model") or {}
    if cm.get("by_hour_utc") is None and cm.get("default_pct") is None:
        missing.append("cost_model")
    if missing:
        raise AssetConfigError(
            f"Asset '{cfg.get('asset')}' is still a scaffold ({cfg.get('_status')}); "
            f"un-derived fields: {missing}. Run the night derivation first."
        )
