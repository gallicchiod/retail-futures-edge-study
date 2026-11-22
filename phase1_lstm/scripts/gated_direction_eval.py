#!/usr/bin/env python
"""M4-bis — la direzione funziona se la CANCELLA il timing?

Lo sweep dei target (`target_sweep_mgc.py`) ha mostrato che nessuna formulazione della
direzione regge se letta su OGNI barra: 4 varianti su 4, separazione mediana negativa.
Ma sul sottoinsieme dei pivot veri la stessa informazione vale AUC 0,738.

Quindi la domanda non e' "quale target", e' "dove si legge". Questo script misura la
combinazione che il sistema userebbe davvero:

  1. modello TIMING (pivot_within_N) allenato sul run, letto su tutto il mese OOS;
  2. si tengono solo le barre con probabilita' di pivot nel top-K% del mese;
  3. su QUELLE barre si legge il modello di direzione (buy/sell allenato sui pivot);
  4. separazione = ritorno forward medio BUY meno SELL, sulle sole barre selezionate.

K e' pre-registrato su una griglia (2, 5, 10, 20, 100%). K=100 e' il caso senza gate,
cioe' il fallimento gia' noto: serve da controllo interno.

Se la separazione diventa positiva e stabile al restringersi di K, il progetto non ha
bisogno di un target nuovo: ha bisogno che la policy consumi la direzione solo dove il
timing parla. Ed e' una modifica di policy, non di modello.

Uso: venv/bin/python scripts/gated_direction_eval.py
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from target_extractability_mgc import (  # noqa: E402
    RUNS, RUN_SEQUENCE, SEED, load_whitelist,
)
from target_sweep_mgc import _load  # noqa: E402

LOG = logging.getLogger("gated_dir")
ROOT = Path(__file__).resolve().parents[1]
H_EVAL = 10
TOP_K = (2, 5, 10, 20, 100)


def _fit_pair(df: pd.DataFrame, feats: list[str]):
    """Allena i due modelli: timing su tutte le barre, direzione sui soli pivot."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    x = df[feats].to_numpy(dtype=np.float32)
    finite = np.isfinite(x).all(axis=1)

    y_t = pd.to_numeric(df["pivot_within_N_binary"], errors="coerce").fillna(0).to_numpy() > 0.5
    keep = finite & (np.arange(len(df)) % 3 == 0)
    if keep.sum() < 500 or len(np.unique(y_t[keep])) < 2:
        return None, None
    timing = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000, class_weight="balanced", random_state=SEED))
    timing.fit(x[keep], y_t[keep].astype(int))

    m = pd.to_numeric(df["direction_mask"], errors="coerce").fillna(0).to_numpy() > 0.5
    buy = pd.to_numeric(df["direction_buy"], errors="coerce").fillna(0).to_numpy() > 0.5
    sell = pd.to_numeric(df["direction_sell"], errors="coerce").fillna(0).to_numpy() > 0.5
    good = finite & m & (buy ^ sell)
    if good.sum() < 200 or len(np.unique(buy[good])) < 2:
        return timing, None
    side = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000, class_weight="balanced", random_state=SEED))
    side.fit(x[good], buy[good].astype(int))
    return timing, side


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    feats = load_whitelist()
    rows: list[dict] = []

    for run_tr, run_te in zip(RUN_SEQUENCE, RUN_SEQUENCE[1:]):
        try:
            tr = _load(run_tr, feats, False)
            te_all = _load(run_te, feats, False)
        except FileNotFoundError as e:
            LOG.warning("SCARTO %s — %s", run_tr, e)
            continue
        stamp = run_tr.split("_")[1]
        o0 = pd.Timestamp(f"{stamp[:4]}-{stamp[4:6]}-01", tz="UTC")
        te = te_all[(te_all["timestamp"] >= o0)
                    & (te_all["timestamp"] < o0 + pd.offsets.MonthBegin(1))]
        if te.empty:
            continue
        if tr["timestamp"].max() >= te["timestamp"].min():
            raise RuntimeError(f"{run_tr}: finestre sovrapposte")
        te = te.reset_index(drop=True)

        timing, side = _fit_pair(tr, feats)
        if timing is None or side is None:
            continue

        x = te[feats].to_numpy(dtype=np.float32)
        finite = np.isfinite(x).all(axis=1)
        close = pd.to_numeric(te["close"], errors="coerce")
        fwd = ((close.shift(-H_EVAL) / close - 1.0) * 100.0).to_numpy()
        on_pivot = pd.to_numeric(te["direction_mask"], errors="coerce").fillna(0).to_numpy() > 0.5

        p_t = np.full(len(te), np.nan)
        p_s = np.full(len(te), np.nan)
        idx = np.where(finite)[0]
        p_t[idx] = timing.predict_proba(x[finite])[:, 1]
        p_s[idx] = side.predict_proba(x[finite])[:, 1]

        cell = {"oos_month": str(o0.date())[:7], "bars": int(len(te)), "by_k": {}}
        usable = finite & np.isfinite(fwd)
        for k in TOP_K:
            if k >= 100:
                sel = usable
            else:
                thr = np.nanpercentile(p_t[usable], 100 - k)
                sel = usable & (p_t >= thr)
            b = sel & (p_s >= 0.5)
            s = sel & (p_s < 0.5)
            if b.sum() < 15 or s.sum() < 15:
                cell["by_k"][str(k)] = None
                continue
            cell["by_k"][str(k)] = {
                "separation_pct": round(float(np.mean(fwd[b]) - np.mean(fwd[s])), 6),
                "n_buy": int(b.sum()), "n_sell": int(s.sum()),
                "hit_pivot_pct": round(float(100.0 * (sel & on_pivot).sum()
                                             / max(sel.sum(), 1)), 2),
            }
        rows.append(cell)
        LOG.info("%s  " + "  ".join(
            f"K{k}={cell['by_k'][str(k)]['separation_pct']:+.4f}"
            if cell["by_k"].get(str(k)) else f"K{k}=—" for k in TOP_K), cell["oos_month"])

    if not rows:
        LOG.error("nessuna finestra misurabile")
        return 1

    print()
    print("=" * 78)
    print(f"DIREZIONE CANCELLATA DAL TIMING — separazione a h={H_EVAL} (%)")
    print("=" * 78)
    print(f"{'top-K% pivot':>14}{'sep mediana':>16}{'mesi +':>10}{'su pivot':>12}")
    print("-" * 78)
    for k in TOP_K:
        vals = [r["by_k"][str(k)]["separation_pct"] for r in rows if r["by_k"].get(str(k))]
        hits = [r["by_k"][str(k)]["hit_pivot_pct"] for r in rows if r["by_k"].get(str(k))]
        if not vals:
            continue
        tag = "  (senza gate)" if k >= 100 else ""
        print(f"{k:>13}%{float(np.median(vals)):>+15.5f}%"
              f"{sum(1 for v in vals if v > 0):>7}/{len(vals):<3}"
              f"{float(np.median(hits)):>10.1f}%{tag}")
    print("-" * 78)
    print("K=100 e' il controllo: nessun gate, il fallimento gia' misurato.")

    out = ROOT / "storage/research/m4bis/gated_direction.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2))
    print(f"\nscritto: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
