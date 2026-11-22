#!/usr/bin/env python
"""Pre-analisi: il volume aiuta il GBM di confidenza su MGC?

Il GBM di confidenza (`algorithm/confidence/gbm_confidence.py`) predice WIN/LOSS del
trade e alimenta il sizing. Usa SEI feature, nessuna di volume:

    lstm_buy_prob, lstm_sell_prob, vwap_dist_pct, atr_pct, daily_range_pct, macd_hist_atr

Su gold spot il volume era 0,0000 esatto (OTC senza registro scambi), quindi non poteva
esserci. Su MGC esiste davvero. Questa e' l'unica famiglia di target su cui il flusso
ordini non e' ancora stato provato — sugli altri quattro non aggiungeva nulla.

Disciplina:
  * walk-forward per mese: si allena sui mesi precedenti, si misura sul mese corrente;
  * il pnl e' corretto al COSTO REALE prima di definire WIN/LOSS — sui trade a costo
    gonfiato il modello imparerebbe a evitare perdite che non esistono;
  * confronto appaiato: stesse righe, stessi mesi, cambiano solo le colonne;
  * importanza via SHAP sul modello completo.

Uso: venv/bin/python scripts/gbm_volume_preanalysis.py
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

BASE_FEATURES = ["lstm_buy_prob", "lstm_sell_prob", "vwap_dist_pct",
                 "atr_pct", "daily_range_pct", "macd_hist_atr"]
# Tutte derivate da volume / bar_count / wap — le tre colonne che solo IBKR fornisce.
# Non sono scale della stessa grandezza: partecipazione, frammentazione, posizione del
# prezzo medio scambiato, sforzo contro risultato.
FLOW_FEATURES = [
    "volume_rel_log",           # partecipazione contro la sua mediana recente
    "bar_count_rel_log",        # numero di transazioni (frammentazione)
    "avg_trade_size_rel_log",   # taglio medio per transazione: retail o istituzionale
    "close_wap_dist_pct",       # dove chiude rispetto al prezzo medio scambiato
    "wap_in_range",             # dove sta il prezzo medio dentro il range della barra
    "close_in_range",           # dove chiude dentro il range (pressione di fine barra)
    "effort_vs_result",         # volume relativo diviso movimento: sforzo senza risultato
    "volume_accel",             # variazione della partecipazione (accelerazione)
    "wap_dist_atr",             # close-wap normalizzato per volatilita' invece che prezzo
]


def hourly_cost() -> dict[int, float]:
    cc = json.loads((ROOT / "storage/data/gold_ibkr/cost_curve.json").read_text())
    return {int(x["hour_utc"]): float(x["cost_pct_roundtrip_median"]) for x in cc["by_hour_utc"]}


def read_frame(run: Path) -> pd.DataFrame | None:
    for p in (run / "oos" / "gold_data_oos_upto_now.csv",):
        if p.exists():
            return pd.read_csv(p, low_memory=False)
    z = run / "oos" / "gold_data_oos_upto_now.zip"
    if z.exists():
        with zipfile.ZipFile(z) as zf:
            with zf.open(zf.namelist()[0]) as fh:
                return pd.read_csv(fh, low_memory=False)
    return None


def add_flow(df: pd.DataFrame, window: int = 240) -> pd.DataFrame:
    out = df
    bc = pd.to_numeric(out.get("bar_count"), errors="coerce")
    vol = pd.to_numeric(out.get("volume"), errors="coerce")
    wap = pd.to_numeric(out.get("wap"), errors="coerce")
    close = pd.to_numeric(out.get("close"), errors="coerce")
    if bc is None or wap is None:
        return out
    high = pd.to_numeric(out.get("high"), errors="coerce")
    low = pd.to_numeric(out.get("low"), errors="coerce")
    rng = (high - low).replace(0, np.nan)

    ref = bc.rolling(window, min_periods=30).median().shift(1)
    out["bar_count_rel_log"] = np.log1p(bc / ref.replace(0, np.nan))

    if "volume_rel_log" not in out.columns:
        vref = vol.rolling(window, min_periods=30).median().shift(1)
        out["volume_rel_log"] = np.log1p(vol / vref.replace(0, np.nan))

    ats = vol / bc.replace(0, np.nan)
    aref = ats.rolling(window, min_periods=30).median().shift(1)
    out["avg_trade_size_rel_log"] = np.log1p(ats / aref.replace(0, np.nan))

    out["close_wap_dist_pct"] = (close - wap) / close.replace(0, np.nan) * 100.0
    out["wap_in_range"] = (wap - low) / rng
    out["close_in_range"] = (close - low) / rng

    rng_pct = rng / close.replace(0, np.nan) * 100.0
    out["effort_vs_result"] = out["volume_rel_log"] / rng_pct.replace(0, np.nan)
    out["volume_accel"] = out["volume_rel_log"].diff()

    atr = pd.to_numeric(out.get("atr"), errors="coerce")
    if atr is None or atr.isna().all():
        atr_pct = pd.to_numeric(out.get("atr_pct"), errors="coerce")
        atr = atr_pct / 100.0 * close
    out["wap_dist_atr"] = (close - wap) / atr.replace(0, np.nan)
    return out


def build() -> pd.DataFrame:
    curve = hourly_cost()
    med = float(np.median(list(curve.values())))
    rows = []
    for run in sorted(RUNS.glob("train_*")):
        tf = run / "oos" / "trades.json"
        if not tf.exists():
            continue
        d = json.loads(tf.read_text())
        trades = d if isinstance(d, list) else d.get("trades", [])
        if not trades:
            continue
        frame = read_frame(run)
        if frame is None or "timestamp" not in frame.columns:
            continue
        frame = add_flow(frame)
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
        keep = [c for c in (BASE_FEATURES + FLOW_FEATURES) if c in frame.columns]
        if not set(BASE_FEATURES).issubset(frame.columns):
            continue
        fidx = frame.dropna(subset=["timestamp"]).set_index("timestamp")[keep]

        for x in trades:
            if not isinstance(x, dict):
                continue
            ts = x.get("entry_time")
            pnl = x.get("pnl_pct")
            if ts is None or pnl is None:
                continue
            t = pd.to_datetime(ts, utc=True, errors="coerce")
            if pd.isna(t) or t not in fidx.index:
                continue
            r = fidx.loc[t]
            if isinstance(r, pd.DataFrame):
                r = r.iloc[0]
            real = float(pnl) + COST_CHARGED - curve.get(int(t.hour), med)
            rows.append({"run": run.name, "ts": t, "win": int(real > 0),
                         **{c: r.get(c) for c in keep}})
    return pd.DataFrame(rows)


def main() -> int:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score

    df = build()
    if df.empty:
        print("nessun trade congiunto alle feature — i frame OOS potrebbero essere zippati "
              "senza le colonne di probabilita'")
        return 1
    months = sorted(df["run"].unique())
    have_flow = [c for c in FLOW_FEATURES if c in df.columns and df[c].notna().any()]
    print(f"trade con feature: {len(df):,} su {len(months)} mesi")
    print(f"win rate (costo reale): {df['win'].mean()*100:.1f}%")
    print(f"flusso ordini disponibile: {have_flow or 'NESSUNA'}\n")

    if len(months) < 3:
        print("servono almeno 3 mesi per il walk-forward")
        return 1

    hyper = dict(max_iter=200, max_depth=4, learning_rate=0.05,
                 l2_regularization=1.0, random_state=42)
    print(f"{'mese':16}{'n':>6}{'AUC base':>11}{'AUC +flusso':>13}{'delta':>9}")
    print("-" * 56)
    a_all, b_all = [], []
    for i, m in enumerate(months):
        if i < 2:
            continue
        tr = df[df["run"].isin(months[:i])]
        te = df[df["run"] == m]
        if len(tr) < 150 or len(te) < 30 or te["win"].nunique() < 2:
            continue
        res = {}
        for tag, cols in (("base", BASE_FEATURES), ("flow", BASE_FEATURES + have_flow)):
            cols = [c for c in cols if c in df.columns]
            mdl = HistGradientBoostingClassifier(**hyper)
            mdl.fit(tr[cols].to_numpy(dtype=float), tr["win"].to_numpy())
            p = mdl.predict_proba(te[cols].to_numpy(dtype=float))[:, 1]
            res[tag] = float(roc_auc_score(te["win"], p))
        a_all.append(res["base"]); b_all.append(res["flow"])
        print(f"{m[:14]:16}{len(te):>6}{res['base']:>11.4f}{res['flow']:>13.4f}"
              f"{res['flow']-res['base']:>+9.4f}")
    print("-" * 56)
    if a_all:
        up = sum(1 for a, b in zip(a_all, b_all) if b > a)
        print(f"{'mediana':16}{'':>6}{np.median(a_all):>11.4f}{np.median(b_all):>13.4f}"
              f"{np.median(b_all)-np.median(a_all):>+9.4f}")
        print(f"\nil flusso ordini migliora in {up}/{len(a_all)} mesi")

    # ── SHAP sul modello completo ──
    cols = [c for c in BASE_FEATURES + have_flow if c in df.columns]
    mdl = HistGradientBoostingClassifier(**hyper)
    mdl.fit(df[cols].to_numpy(dtype=float), df["win"].to_numpy())
    try:
        import shap
        expl = shap.TreeExplainer(mdl)
        sv = expl.shap_values(df[cols].to_numpy(dtype=float))
        if isinstance(sv, list):
            sv = sv[1]
        imp = np.abs(sv).mean(axis=0)
        print("\n--- importanza SHAP (|valore| medio) ---")
        for c, v in sorted(zip(cols, imp), key=lambda t: -t[1]):
            tag = "  <-- flusso ordini" if c in FLOW_FEATURES else ""
            print(f"   {c:24}{v:>10.5f}{tag}")
    except Exception as e:
        print(f"\nSHAP non disponibile: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
