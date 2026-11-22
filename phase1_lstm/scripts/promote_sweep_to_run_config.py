"""
PromoteSweepToRunConfig — write a run's buy_config.json/sell_config.json from an
elite_sweep_engine_v1.py winner (BEST_CONFIG.json), layered on the asset's base
dual-engine config.

Gold's policy is the frozen ABC SSOT (never written this way). This script exists
for non-gold assets, whose per-run policy IS the widened sweep's own winner —
see docs/MULTIASSET_ROADMAP.md Step B.

Usage:
    python scripts/promote_sweep_to_run_config.py --asset sp500 \
        --train-id train_20260601_000000 \
        --best-config storage/elite_sweep_v1_sp500/sweep_.../BEST_CONFIG.json
"""
import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(".")
sys.path.insert(0, str(ROOT))

from algorithm.engine.dual_engine_config import load_base_dual_engine_configs
from scripts.canonical_replay_engine import _runs_root


def promote(asset: str, train_id: str, best_config_path: Path) -> None:
    if asset == "gold":
        raise ValueError("Gold's policy is the frozen ABC SSOT — never promoted this way.")
    payload = json.loads(best_config_path.read_text())
    cfg = payload["config"]
    exec_over = cfg.get("execution", {})

    buy_cfg, sell_cfg = load_base_dual_engine_configs(asset)
    buy_cfg = replace(
        buy_cfg,
        conf_buy=float(cfg["buy_min_prob"]),
        forbidden_hours_utc=list(cfg.get("buy_forbidden_hours_extra", [])),
        version=f"elite_sweep_v1:{payload.get('config_id', '?')}",
        sweep_validated=True,
        validation_trades=int(payload["metrics"]["n_total"]),
        validation_pf=float(payload["metrics"]["overall_pf"]),
        validation_net_pct=float(payload["metrics"]["overall_net_pct"]),
        **{k: v for k, v in exec_over.items()},
    )
    sell_cfg = replace(
        sell_cfg,
        conf_sell=float(cfg["sell_min_prob"]),
        forbidden_hours_utc=list(cfg.get("sell_forbidden_hours_extra", [])),
        version=f"elite_sweep_v1:{payload.get('config_id', '?')}",
        sweep_validated=True,
        validation_trades=int(payload["metrics"]["n_total"]),
        validation_pf=float(payload["metrics"]["overall_pf"]),
        validation_net_pct=float(payload["metrics"]["overall_net_pct"]),
        **{k: v for k, v in exec_over.items()},
    )

    run_dir = _runs_root(asset) / train_id
    if not run_dir.is_dir():
        raise FileNotFoundError(f"Run dir not found: {run_dir}")
    buy_cfg.save(run_dir / "buy_config.json")
    sell_cfg.save(run_dir / "sell_config.json")
    print(f"Wrote {run_dir / 'buy_config.json'}")
    print(f"Wrote {run_dir / 'sell_config.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PromoteSweepToRunConfig")
    parser.add_argument("--asset", required=True)
    parser.add_argument("--train-id", required=True)
    parser.add_argument("--best-config", required=True, type=Path)
    args = parser.parse_args()
    promote(args.asset, args.train_id, args.best_config)
