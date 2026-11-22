#!/usr/bin/env python
"""M4-bis.1b — is directional information EXTRACTABLE from the 34 features?

`direction_head_diagnosis.py` established that the LSTM direction head's call
carries no directional content out-of-sample (separation positive in only 2-4 of 8
months, and inverted at h=30). That leaves the decisive fork:

  * a linear model on the SAME features, SAME bars, SAME out-of-sample discipline
    DOES predict direction  -> the information is there and the head is broken;
    it is a training/target defect and M5 can fix it.
  * it does NOT                                   -> the features do not carry
    direction at this horizon, the reported 63.3% was an artifact of a different
    (easier) target, and M4-bis must redefine the target rather than repair a head.

The roadmap's 63.3% has no script in the repo and cannot be reproduced, so it is
treated as unverified, not as a reference.

Discipline, per project rules:
  * train strictly on the run's pre-OOS data, test on the OOS month — leakage is
    asserted against, not hoped for (hard error if the windows overlap);
  * independent sampling (1 bar every h) so overlapping forward windows cannot
    inflate significance;
  * a shuffled-target null for every cell — never compare against zero;
  * majority-class baseline reported alongside accuracy, because a 53/47 split
    makes 53% look like skill.

Usage::

    venv/bin/python scripts/direction_extractability.py --h 10
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from direction_head_diagnosis import (  # noqa: E402
    GOLD_RUNS, RUNS, ROOT, check_features, check_provenance,
)

LOG = logging.getLogger("dir_extract")
WHITELIST = ROOT / "config/lstm_feature_whitelist.json"
SEED = 20260726


def load_whitelist() -> list[str]:
    """The 34 curated features. A missing file is a hard error (34->86 drift)."""
    if not WHITELIST.exists():
        raise FileNotFoundError(f"missing {WHITELIST} — refusing to run with implicit features")
    raw = json.loads(WHITELIST.read_text())
    feats = raw if isinstance(raw, list) else raw.get("features") or raw.get("whitelist")
    if not feats:
        raise ValueError(f"no feature list in {WHITELIST}")
    return list(feats)


def _prep(df: pd.DataFrame, feats: list[str], h: int) -> tuple[np.ndarray, np.ndarray, pd.Series]:
    """Independent samples: X, y=sign(forward return at h), and their timestamps."""
    df = df.sort_values("timestamp").reset_index(drop=True)
    close = pd.to_numeric(df["close"], errors="coerce")
    fwd = close.shift(-h) / close - 1.0
    x = df[feats].to_numpy(dtype=np.float32)
    good = np.isfinite(x).all(axis=1) & fwd.notna().to_numpy() & (fwd != 0).to_numpy()
    idx = np.where(good)[0][::h]                      # 1 sample every h bars
    return x[idx], (fwd.to_numpy()[idx] > 0).astype(int), df["timestamp"].iloc[idx]


def _fit_eval(x_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray, y_te: np.ndarray,
              shuffle: bool = False) -> dict[str, Any]:
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    y = y_tr.copy()
    if shuffle:
        y = np.random.default_rng(SEED).permutation(y)
    pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000, class_weight="balanced", random_state=SEED),
    )
    pipe.fit(x_tr, y)
    p = pipe.predict_proba(x_te)[:, 1]
    acc = float(((p >= 0.5).astype(int) == y_te).mean())
    maj = float(max(y_te.mean(), 1 - y_te.mean()))
    auc = float(roc_auc_score(y_te, p)) if len(np.unique(y_te)) > 1 else float("nan")
    return {"n": int(len(y_te)), "accuracy": round(acc, 4), "majority": round(maj, 4),
            "lift": round(acc - maj, 4), "auc": round(auc, 4)}


def measure(train_id: str, feats: list[str], h: int) -> Optional[dict[str, Any]]:
    ok, why = check_provenance(train_id)
    if not ok:
        LOG.warning("REJECT %s — %s", train_id, why)
        return None

    run = RUNS / train_id
    want = set(feats) | {"timestamp", "close", "ma_20", "rsi", "macd", "atr", "bb_upper"}
    tr = pd.read_csv(run / "2_features.csv", usecols=lambda c: c in want)
    te = pd.read_csv(run / "oos/gold_data_oos_upto_now.csv", usecols=lambda c: c in want)

    ok, why = check_features(te)
    if not ok:
        LOG.warning("REJECT %s — %s", train_id, why)
        return None
    missing = [c for c in feats if c not in tr.columns or c not in te.columns]
    if missing:
        LOG.warning("REJECT %s — missing features %s", train_id, missing[:5])
        return None

    for d in (tr, te):
        d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True, errors="coerce")
    tr = tr.dropna(subset=["timestamp"])
    te = te.dropna(subset=["timestamp"])

    # Leakage guard: training must end strictly before the OOS window opens.
    if tr["timestamp"].max() >= te["timestamp"].min():
        raise RuntimeError(
            f"{train_id}: train ends {tr['timestamp'].max()} but OOS starts "
            f"{te['timestamp'].min()} — overlapping windows, refusing to measure")

    x_tr, y_tr, _ = _prep(tr, feats, h)
    x_te, y_te, ts_te = _prep(te, feats, h)
    if len(y_tr) < 500 or len(y_te) < 100:
        LOG.warning("REJECT %s — too few independent samples (train=%d test=%d)",
                    train_id, len(y_tr), len(y_te))
        return None

    return {
        "train_id": train_id,
        "h": h,
        "train_samples": int(len(y_tr)),
        "oos_window": [str(ts_te.iloc[0]), str(ts_te.iloc[-1])],
        "logistic": _fit_eval(x_tr, y_tr, x_te, y_te),
        "shuffled": _fit_eval(x_tr, y_tr, x_te, y_te, shuffle=True),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Is direction extractable from the 34 features? (M4-bis.1b)")
    ap.add_argument("--h", type=int, default=10)
    ap.add_argument("--runs", nargs="*", default=GOLD_RUNS)
    ap.add_argument("--out", default="storage/research/direction_head/extractability.json")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    feats = load_whitelist()
    LOG.info("whitelist: %d features, horizon h=%d", len(feats), args.h)

    res = []
    for t in args.runs:
        r = measure(t, feats, args.h)
        if r:
            lo, sh = r["logistic"], r["shuffled"]
            LOG.info("%s  logistic acc=%.4f (maj %.4f, lift %+0.4f, auc %.4f) | shuffled acc=%.4f auc=%.4f",
                     t, lo["accuracy"], lo["majority"], lo["lift"], lo["auc"], sh["accuracy"], sh["auc"])
            res.append(r)
    if not res:
        LOG.error("no run passed the gates — nothing measured")
        return 2

    print(f"\n=== directional extractability, h={args.h} bars, {len(res)}/{len(args.runs)} runs ===")
    print(f"{'run':<24} {'n_oos':>7} {'major':>7} {'logi_acc':>9} {'lift':>8} {'logi_auc':>9} {'null_auc':>9}")
    lifts, aucs, naucs = [], [], []
    for r in res:
        lo, sh = r["logistic"], r["shuffled"]
        print(f"{r['train_id']:<24} {lo['n']:>7} {lo['majority']:>7.4f} {lo['accuracy']:>9.4f} "
              f"{lo['lift']:>+8.4f} {lo['auc']:>9.4f} {sh['auc']:>9.4f}")
        lifts.append(lo["lift"]); aucs.append(lo["auc"]); naucs.append(sh["auc"])
    print(f"{'MEDIAN':<24} {'':>7} {'':>7} {'':>9} {np.median(lifts):>+8.4f} "
          f"{np.median(aucs):>9.4f} {np.median(naucs):>9.4f}")
    print(f"\n  AUC > 0.5 in {sum(1 for a in aucs if a > 0.5)}/{len(aucs)} months "
          f"(null: {sum(1 for a in naucs if a > 0.5)}/{len(naucs)})")
    print("  Reading: if the logistic AUC sits on top of the null, the 34 features do not")
    print("  carry direction at this horizon and the target must be redefined, not the head.")

    p = ROOT / args.out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(res, indent=2))
    LOG.info("written %s", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
