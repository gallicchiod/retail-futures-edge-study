#!/usr/bin/env python
"""Ricerca sistematica delle feature per il GBM di confidenza, con filtro anti-leakage.

Il GBM predice WIN/LOSS del trade e alimenta il sizing. Oggi usa sei feature scelte su
gold spot, e su MGC ha AUC 0,488 — sotto il caso. Qui si prova TUTTO quello che il frame
OOS contiene, ma non alla cieca.

⚠️ IL FILTRO E' LA PARTE IMPORTANTE
Il frame contiene colonne costruite col senno di poi: `next_pivot_pct_move`,
`pivot_direction_binary`, `label_hard`, `trend_direction`… sono etichette, non input.
Darle in pasto al modello produrrebbe un AUC spettacolare e falso: predirebbe l'esito
del trade sapendo gia' dove va il prezzo. Vengono escluse per prefisso E la lista degli
esclusi viene stampata, cosi' la scelta e' verificabile invece che implicita.

Restano ammesse le uscite dell'LSTM (`lstm_*`): sono prodotte dal modello al momento
della barra, non dal futuro.

Disciplina: walk-forward per mese (si allena sui precedenti, si misura sul corrente),
valutazione una feature alla volta sopra la base, poi selezione greedy in avanti.

Uso: venv/bin/python scripts/gbm_feature_search.py
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "storage/runs_gold_mgc"
COST_CHARGED = 0.0264

BASE = ["lstm_buy_prob", "lstm_sell_prob", "vwap_dist_pct",
        "atr_pct", "daily_range_pct", "macd_hist_atr"]

# Colonne che guardano il futuro o sono l'etichetta stessa: mai fra gli input.
LEAK_PATTERNS = (
    "label", "pivot_direction", "pivot_within", "pivot_quality", "pivot_time_bucket",
    "next_", "future", "target", "trend_direction", "peak_type", "sequence",
    "profit", "trade_gain", "reversal_strength", "swing", "monotonicity",
    "direction_class", "direction_buy", "direction_sell", "direction_mask",
    "pivot_strength", "pivot_confidence", "pivot_score", "confidence_score",
    "is_event", "event_type", "min_ref", "max_ref", "distance_last",
    # "signal" da solo escludeva macd_signal_norm, che e' la linea di segnale del MACD
    # — un indicatore causale, per giunta nella whitelist delle 34. Si escludono le
    # colonne di segnale OPERATIVO, non ogni nome che contiene la parola.
    "buy_signal", "sell_signal", "breakout_signal", "reversal_signal",
    "prev_signal", "signal_score", "bars_since_prev_signal",
    "minutes_since_prev_signal", "normalized_move_from_prev_signal",
    "price_at_prev_signal", "price_delta_from_prev_signal",
)
# `signal` esatta (la colonna della decisione) va comunque esclusa: sotto in DROP_EXACT.
# Colonne non-feature (identificatori, prezzi grezzi non normalizzati).
DROP_EXACT = {"timestamp", "open", "high", "low", "close", "contract", "expiry", "signal",
              "volume", "bar_count", "wap", "vwap", "volume_ma", "date", "bar_idx"}


def hourly_cost() -> dict[int, float]:
    cc = json.loads((ROOT / "storage/data/gold_ibkr/cost_curve.json").read_text())
    return {int(x["hour_utc"]): float(x["cost_pct_roundtrip_median"]) for x in cc["by_hour_utc"]}


def read_frame(run: Path):
    p = run / "oos" / "gold_data_oos_upto_now.csv"
    if p.exists():
        return pd.read_csv(p, low_memory=False)
    z = run / "oos" / "gold_data_oos_upto_now.zip"
    if z.exists():
        with zipfile.ZipFile(z) as zf:
            with zf.open(zf.namelist()[0]) as fh:
                return pd.read_csv(fh, low_memory=False)
    return None


def add_flow(out: pd.DataFrame, window: int = 240) -> pd.DataFrame:
    bc = pd.to_numeric(out.get("bar_count"), errors="coerce")
    vol = pd.to_numeric(out.get("volume"), errors="coerce")
    wap = pd.to_numeric(out.get("wap"), errors="coerce")
    close = pd.to_numeric(out.get("close"), errors="coerce")
    high = pd.to_numeric(out.get("high"), errors="coerce")
    low = pd.to_numeric(out.get("low"), errors="coerce")
    if bc is None or wap is None:
        return out
    rng = (high - low).replace(0, np.nan)
    out["bar_count_rel_log"] = np.log1p(bc / bc.rolling(window, min_periods=30).median().shift(1).replace(0, np.nan))
    ats = vol / bc.replace(0, np.nan)
    out["avg_trade_size_rel_log"] = np.log1p(ats / ats.rolling(window, min_periods=30).median().shift(1).replace(0, np.nan))
    out["close_wap_dist_pct"] = (close - wap) / close.replace(0, np.nan) * 100.0
    out["close_in_range"] = (close - low) / rng
    rng_pct = rng / close.replace(0, np.nan) * 100.0
    out["effort_vs_result"] = out.get("volume_rel_log") / rng_pct.replace(0, np.nan)
    atr = pd.to_numeric(out.get("atr"), errors="coerce")
    if atr is None or atr.isna().all():
        atr = pd.to_numeric(out.get("atr_pct"), errors="coerce") / 100.0 * close
    out["wap_dist_atr"] = (close - wap) / atr.replace(0, np.nan)
    return out


def is_leaky(c: str) -> bool:
    lc = c.lower()
    return any(p in lc for p in LEAK_PATTERNS)


def build():
    curve = hourly_cost()
    med = float(np.median(list(curve.values())))
    frames, excluded = [], set()
    for run in sorted(RUNS.glob("train_*")):
        tf = run / "oos" / "trades.json"
        if not tf.exists():
            continue
        d = json.loads(tf.read_text())
        trades = d if isinstance(d, list) else d.get("trades", [])
        fr = read_frame(run)
        if not trades or fr is None or "timestamp" not in fr.columns:
            continue
        fr = add_flow(fr)
        fr["timestamp"] = pd.to_datetime(fr["timestamp"], utc=True, errors="coerce")
        num = fr.select_dtypes(include=[np.number]).columns.tolist()
        cand = []
        for c in num:
            if c in DROP_EXACT:
                continue
            if is_leaky(c):
                excluded.add(c)
                continue
            cand.append(c)
        idx = fr.dropna(subset=["timestamp"]).set_index("timestamp")[cand]
        rows = []
        for x in trades:
            if not isinstance(x, dict):
                continue
            ts, pnl = x.get("entry_time"), x.get("pnl_pct")
            if ts is None or pnl is None:
                continue
            t = pd.to_datetime(ts, utc=True, errors="coerce")
            if pd.isna(t) or t not in idx.index:
                continue
            r = idx.loc[t]
            if isinstance(r, pd.DataFrame):
                r = r.iloc[0]
            real = float(pnl) + COST_CHARGED - curve.get(int(t.hour), med)
            rows.append({"run": run.name, "win": int(real > 0), **r.to_dict()})
        if rows:
            frames.append(pd.DataFrame(rows))
    return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()), sorted(excluded)


def main() -> int:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score

    df, excluded = build()
    if df.empty:
        print("nessun dato")
        return 1
    months = sorted(df["run"].unique())
    feats = [c for c in df.columns if c not in ("run", "win") and df[c].notna().any()]
    print(f"trade {len(df):,} · mesi {len(months)} · candidate ammesse {len(feats)}")
    print(f"ESCLUSE per look-ahead ({len(excluded)}): {excluded}\n")

    hyper = dict(max_iter=200, max_depth=4, learning_rate=0.05,
                 l2_regularization=1.0, random_state=42)

    def wf(cols):
        out = []
        for i, m in enumerate(months):
            if i < 2:
                continue
            tr, te = df[df["run"].isin(months[:i])], df[df["run"] == m]
            if len(tr) < 150 or len(te) < 30 or te["win"].nunique() < 2:
                continue
            md = HistGradientBoostingClassifier(**hyper)
            md.fit(tr[cols].to_numpy(float), tr["win"].to_numpy())
            out.append(roc_auc_score(te["win"], md.predict_proba(te[cols].to_numpy(float))[:, 1]))
        return out

    base_cols = [c for c in BASE if c in df.columns]
    base = wf(base_cols)
    bm = float(np.median(base))
    print(f"BASE (6 feature di gold): AUC mediana {bm:.4f} su {len(base)} mesi\n")

    scored = []
    for f in feats:
        if f in base_cols:
            continue
        a = wf(base_cols + [f])
        if not a:
            continue
        scored.append((float(np.median(a)) - bm, f,
                       sum(1 for x, y in zip(base, a) if y > x), len(a)))
    scored.sort(reverse=True)

    print("--- migliori 15 aggiunte singole sopra la base ---")
    for d, f, up, n in scored[:15]:
        print(f"   +{f:26} delta {d:+.4f}   meglio in {up}/{n}")

    print("\n--- selezione greedy in avanti (max 5 aggiunte) ---")
    cur, cur_score = list(base_cols), bm
    for _ in range(5):
        best = None
        for d, f, up, n in scored:
            if f in cur:
                continue
            a = wf(cur + [f])
            if not a:
                continue
            s = float(np.median(a))
            if best is None or s > best[0]:
                best = (s, f)
        if best is None or best[0] <= cur_score + 1e-6:
            print("   nessuna aggiunta migliora ancora: mi fermo")
            break
        cur_score, f = best[0], best[1]
        cur.append(f)
        print(f"   + {f:26} -> AUC {cur_score:.4f}")

    print(f"\nset finale ({len(cur)}): {cur}")
    print(f"AUC base {bm:.4f} -> {cur_score:.4f}  ({cur_score-bm:+.4f})")
    print("\n⚠️  con pochi mesi la selezione greedy sovradatta se stessa: va rifatta")
    print("    sui 13 mesi puliti, e il set va congelato PRIMA di misurarlo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
