#!/usr/bin/env python
"""Analisi E3 della matrice parametri di esecuzione — protocollo congelato.

Riferimento: docs/AUDIT_SWEEP_POLICY_20260812.md §6-quinquies (dichiarato
2026-08-13 sera, PRIMA della misura). Input: la matrice per-combo × per-mese
scritta da sweep_atr_params_mgc (--exec-sweep --wide --out …), formato
{train_id: {"(sl, tp, trail, ?, ?, gap)": [net, n_trade], …}, …}.

Procedura (tutta dichiarata):
  1. CANCELLO 0 — la colonna baseline (1.0,1.0,1.0,None,None,1.0) deve
     riprodurre i certificati correnti mese per mese (net entro 1e-6: la
     matrice arrotonda in stampa ma i valori sono float pieni).
  2. SELEZIONE WF — mesi 0..MIN_HISTORY-1 a baseline; dal mese i: la combo
     col miglior net CUMULATO sui mesi < i, applicata al mese i.
  3. NULL DI RICERCA — 20 semi: per mese si PERMUTANO i risultati fra le
     combo (colonna baseline esclusa e fissa), si riesegue l'intera
     selezione WF. p95 dei delta consegnati = l'asticella.
  4. VERDETTO — adottabile solo se: delta ≥ +5,0 ∧ delta > p95(null) ∧
     peggiore WF ≥ peggiore baseline − 1,0 ∧ IC95 block-bootstrap dei delta
     mensili (1000, seed 42) esclude 0.
  Descrittivo (NON selezione): top-3 combo fisse per totale 13 mesi.

Uso: venv/bin/python scripts/analyze_exec_matrix.py --asset btc
     [--matrix storage/research/exec_sweep/btc_matrix.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

MIN_HISTORY = 3
BASELINE_KEY_PARTS = ("1.0, 1.0, 1.0", "None, None, 1.0)")
PASS_MIN_DELTA = 5.0
WORST_TOL = 1.0
N_NULL = 20
BOOT_N, BOOT_SEED = 1000, 42
EPS_GATE0 = 1e-6


def load_matrix(p: Path) -> tuple[list[str], list[str], np.ndarray, np.ndarray]:
    j = json.loads(p.read_text())
    months = sorted(j)
    combos = sorted(j[months[0]])
    net = np.array([[float(j[m][c][0]) for c in combos] for m in months])
    ntr = np.array([[int(j[m][c][1]) for c in combos] for m in months])
    return months, combos, net, ntr


def cert_nets(asset: str, months: list[str]) -> list[float]:
    out = []
    for m in months:
        tp = ROOT / f"storage/runs_{asset}" / m / "oos" / "trades.json"
        d = json.loads(tp.read_text())
        tr = d.get("trades", d) if isinstance(d, dict) else d
        out.append(sum(float(t.get("pnl_pct_sized",
                       t.get("pnl_pct_net", t.get("pnl_pct", 0.0))))
                       for t in tr))
    return out


def wf_path(net: np.ndarray, b_idx: int) -> np.ndarray:
    """Net per mese della selezione WF (baseline nei primi MIN_HISTORY)."""
    n_m = net.shape[0]
    out = np.empty(n_m)
    csum = np.cumsum(net, axis=0)
    for i in range(n_m):
        if i < MIN_HISTORY:
            out[i] = net[i, b_idx]
        else:
            out[i] = net[i, int(np.argmax(csum[i - 1]))]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--matrix", default=None)
    args = ap.parse_args()
    mp = Path(args.matrix) if args.matrix else \
        ROOT / f"storage/research/exec_sweep/{args.asset}_matrix.json"
    months, combos, net, _ = load_matrix(mp)
    b_idx = next(i for i, c in enumerate(combos)
                 if all(p in c for p in BASELINE_KEY_PARTS))

    certs = cert_nets(args.asset, months)
    g0 = [f"{m}: Δ{net[i, b_idx] - certs[i]:+.2e}"
          for i, m in enumerate(months)
          if abs(net[i, b_idx] - certs[i]) > EPS_GATE0]
    if g0:
        print("CANCELLO 0 FALLITO — baseline ≠ certificati:", "; ".join(g0))
        return 1
    print(f"CANCELLO 0 ✅ baseline ≡ certificati su {len(months)} mesi "
          f"(Δ ≤ {EPS_GATE0:.0e})")

    base = net[:, b_idx]
    obs = wf_path(net, b_idx)
    delta = float(obs.sum() - base.sum())
    print(f"baseline: {base.sum():+.4f} · WF osservata: {obs.sum():+.4f} · "
          f"delta {delta:+.4f}")

    rng_master = np.random.default_rng(1)
    nb = np.delete(np.arange(net.shape[1]), b_idx)
    delivered = []
    for s in range(N_NULL):
        rng = np.random.default_rng(100003 * (s + 1))
        pn = net.copy()
        for i in range(net.shape[0]):
            pn[i, nb] = rng.permutation(net[i, nb])
        delivered.append(float(wf_path(pn, b_idx).sum() - base.sum()))
    p95 = float(np.quantile(delivered, 0.95))

    dm = obs - base
    rng = np.random.default_rng(BOOT_SEED)
    sums = [dm[rng.integers(0, len(dm), len(dm))].sum() for _ in range(BOOT_N)]
    ci = (float(np.quantile(sums, 0.025)), float(np.quantile(sums, 0.975)))

    crit = {"delta_ge_5": delta >= PASS_MIN_DELTA,
            "beats_null_p95": delta > p95,
            "worst_ok": float(obs.min()) >= float(base.min()) - WORST_TOL,
            "ci95_excludes_zero": ci[0] > 0.0}
    verdict = "ADOTTABILE" if all(crit.values()) else "KILL"

    top_fixed = sorted(((float(net[:, i].sum()), combos[i])
                        for i in range(net.shape[1])), reverse=True)[:3]
    out = {"asset": args.asset, "protocol": "AUDIT §6-quinquies E3",
           "baseline_total": round(float(base.sum()), 4),
           "wf_total": round(float(obs.sum()), 4),
           "delta": round(delta, 4),
           "null": {"seeds": N_NULL, "delivered": [round(d, 4) for d in delivered],
                    "p95": round(p95, 4)},
           "bootstrap_ci95": [round(c, 4) for c in ci],
           "criteria": crit, "verdict": verdict,
           "descrittivo_top3_combo_fisse_NON_selezione": [
               {"total": round(t, 4), "combo": c} for t, c in top_fixed]}
    op = mp.with_name(f"{args.asset}_verdict.json")
    tmp = op.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, indent=1))
    tmp.replace(op)
    print(f"null di ricerca: p95 {p95:+.4f} (mediana "
          f"{float(np.median(delivered)):+.4f}) · IC95 {ci}")
    print(f"VERDETTO: {verdict} → {op}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
