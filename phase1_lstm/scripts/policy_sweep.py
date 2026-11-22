#!/usr/bin/env python
"""POLICY SWEEP per-asset — deriva automaticamente i parametri della catena.

Cosa deriva (e cosa NO — vedi docs/SEGNALE_COMPLETO_MGC_20260730.md §10):
  * keep e W del gate P-ROLL: griglia keep × W al REPLAY canonico, walk-forward,
    con criteri PRE-REGISTRATI e rifiuto degli ottimi di bordo (regola 4);
  * K di X3: derivazione deterministica = mediana della durata degli SL del
    ledger baseline dell'asset (non è una griglia: è una misura);
  * --stage hours (FASE H, 2026-07-30): le ORE VIETATE, sopra la catena —
    replay dell'universo non filtrato con la catena accesa (chain_variant_eval),
    selezione WF pre-specificata (net<0 ∧ n≥30 ∧ neg≥60% cumulato) col null
    circolare (200 giri, adozione solo se obs > p95), più eventuali candidati
    di unban pre-registrati (--unban). Se nulla batte i criteri → le ore
    correnti restano FROZEN, scritto nel verdetto. Per un asset 24/7 senza
    ore ereditate il default è NESSUN divieto salvo WF+null.
  NON deriva (fissi per architettura, falsificati come leve di sweep):
  colonna score (lstm_score), quantile X3 (0,30), parametri d'esecuzione,
  iperparametri/seed del regime-GBM.

Criteri di adozione (identici a FASE R, scritti PRIMA di misurare):
  totale > baseline ∧ mesi positivi ≥ baseline ∧ peggiore ≥ baseline,
  e la cella vincente NON deve stare sul bordo della griglia (keep o W estremi):
  ottimo sul bordo = artefatto, si rifiuta e lo si scrive.

BOOTSTRAP CATENA PER UN ASSET NUOVO (l'ordine conta):
  1. questo sweep → keep/W adottabili (o verdetto negativo, che è un risultato);
  2. scripts/freeze_proll_state.py --asset A
  3. scripts/enable_signal_chain.py --asset A --keep <k> --w <w> --no-x3
  4. scripts/regenerate_chain_certificates.py --asset A   (ledger = selezione)
  5. per ogni run in ordine: scripts/freeze_x3_state.py --mode train
  6. scripts/enable_signal_chain.py --asset A --keep <k> --w <w> --x3-k <K>
  7. scripts/regenerate_chain_certificates.py --asset A   (ledger = catena)

GUARDIA ANTI-POST-HOC: se l'asset ha già la catena accesa nei config, questo
sweep sugli STESSI dati sarebbe una ri-taratura a posteriori del parametro
pre-registrato e validato — serve --force, e il motivo va scritto.

Runtime: ~(celle × mesi × 20-40s) + annotazione mesi. Default 9 celle ≈ 45-90'.
Output: storage/research/policy_sweep/<asset>/policy_sweep.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

KEEP_GRID = (0.5, 0.6, 0.7)
W_GRID = (150, 200, 300)
HOURS_WF_MIN_N = 30          # regola WF ore pre-specificata (lente B)
HOURS_WF_NEG_FRAC = 0.60
HOURS_NULL_ROUNDS = 200
HOURS_NULL_SEED = 42


def rolling_keep(scores: np.ndarray, w: int, keep: float) -> np.ndarray:
    out = np.ones(len(scores), dtype=bool)
    for i in range(w, len(scores)):
        thr = np.quantile(scores[i - w:i], 1.0 - keep)
        out[i] = scores[i] >= thr
    return out


def _hour_table(trades: list[dict]) -> pd.DataFrame:
    rows = [{"hour": pd.Timestamp(t["entry_time"]).hour,
             "month": str(t["entry_time"])[:7],
             "pnl": float(t.get("pnl_pct_net", 0.0))} for t in trades]
    return pd.DataFrame(rows)


def _wf_hour_bans(ledger: dict[str, list[dict]], months: list[str]) -> dict[str, set[int]]:
    """Selezione WF pre-specificata: vieta l'ora nel mese i se sul CUMULATO dei
    mesi precedenti net<0 ∧ n≥HOURS_WF_MIN_N ∧ quota di mesi negativi ≥60%."""
    bans: dict[str, set[int]] = {}
    hist: list[dict] = []
    for i, m in enumerate(months):
        H: set[int] = set()
        if hist:
            df = _hour_table(hist)
            by_hm = df.groupby(["hour", "month"]).pnl.sum().reset_index()
            for h, g in df.groupby("hour"):
                if len(g) < HOURS_WF_MIN_N or g.pnl.sum() >= 0:
                    continue
                mm = by_hm[by_hm.hour == h]
                if (mm.pnl < 0).mean() >= HOURS_WF_NEG_FRAC:
                    H.add(int(h))
        bans[m] = H
        hist.extend(ledger[m])
    return bans


def _ledger_estimate(ledger: dict[str, list[dict]], months: list[str],
                     bans: dict[str, set[int]]) -> float:
    tot = 0.0
    for m in months:
        H = bans.get(m, set())
        for t in ledger[m]:
            if pd.Timestamp(t["entry_time"]).hour not in H:
                tot += float(t.get("pnl_pct_net", 0.0))
    return tot


def exit_stage(args) -> int:
    """FASE EXIT — deriva (q, K) di X3 per-asset, una volta, poi FROZEN.

    Mandato utente 2026-07-30 notte: la coppia (quantile q, barre K) si
    deriva ad ogni asset col suo sweep e poi resta costante (per BTC/SP500
    può differire da gold). Griglia q {0,20→0,60} × K {K_med−2 → K_med+2}
    (centro = mediana durata SL del ledger, derivazione AUTO) a CATENA
    COMPLETA (procedura wf). Cancelli PRE-REGISTRATI, tutti richiesti:
      (a) batte il default pre-registrato (q=0,30, K=K_med) su 3 criteri;
      (b) cella INTERNA su entrambi gli assi;
      (c) NULL DI ASSEGNAZIONE sul vincitore (20 semi, stessa frazione,
          bersagli casuali): osservato > p95 — senza, è la ritaratura
          globale dell'exit mascherata (falsificata 3×);
      (d) conferma sul PRIMO mese OOS prima del freeze (scritto, manuale).
    """
    from chain_variant_eval import VariantHarness

    out_dir = ROOT / f"storage/research/policy_sweep/{args.asset}"
    out_dir.mkdir(parents=True, exist_ok=True)
    print("═" * 70)
    print(f"STAGE EXIT — {args.asset}: derivazione (q, K) di X3")
    print("═" * 70)
    h = VariantHarness(args.asset, out_dir, reuse=True)
    inherited = {m: h.inherited_hours for m in h.months}
    keep, w = args.keep_frozen, args.w_frozen

    # K centro: mediana durata SL del ledger certificato (derivazione AUTO)
    sl_durs = []
    for m in h.months:
        d = json.loads((h.run_by_month[m] / "oos" / "trades.json").read_text())
        tr = d.get("trades", d) if isinstance(d, dict) else d
        sl_durs += [int(t.get("duration_bars", 0)) for t in tr
                    if t.get("exit_reason") == "sl"]
    k_med = int(np.median(sl_durs)) if sl_durs else 5
    ks = [k for k in range(max(2, k_med - 2), k_med + 3)]
    qs = (0.20, 0.30, 0.40, 0.50, 0.60)
    print(f"K centro (mediana durata SL) = {k_med} → griglia K {ks} × q {qs}")

    base = h.eval_chain(inherited, x3="wf", keep=keep, w=w,
                        x3_q=0.30, k_bars=k_med)
    print(f"default (q=0,30, K={k_med}): {base['total']:+.3f} · "
          f"{base['pos']}/{len(h.months)} · {base['worst']:+.3f}", flush=True)

    grid, best = {}, None
    for q, k in itertools.product(qs, ks):
        v = base if (q, k) == (0.30, k_med) else h.eval_chain(
            inherited, x3="wf", keep=keep, w=w, x3_q=q, k_bars=k)
        interior = q not in (min(qs), max(qs)) and k not in (min(ks), max(ks))
        beats = (v["total"] > base["total"] and v["pos"] >= base["pos"]
                 and v["worst"] >= base["worst"])
        grid[f"q={q},K={k}"] = {"q": q, "k": k, "interior": interior,
                                "beats_default": beats,
                                **{kk: v[kk] for kk in ("total", "pos", "worst")}}
        print(f"  q={q} K={k}: {v['total']:+.3f} · {v['pos']}/12 · "
              f"{v['worst']:+.3f}{' · batte' if beats else ''}", flush=True)
        if interior and beats and (best is None or v["total"] > best[2]["total"]):
            best = (q, k, v)

    verdict: dict = {"adopt": None, "default": {"q": 0.30, "k": k_med}}
    if best is not None:
        q_b, k_b, v_b = best
        print(f"\nvincitore interno q={q_b} K={k_b} → null di assegnazione "
              f"(20 semi)…", flush=True)
        nulls = []
        for s in range(20):
            nv = h.eval_chain(inherited, x3="wf", keep=keep, w=w,
                              x3_q=q_b, k_bars=k_b, x3_null_seed=s + 1)
            nulls.append(nv["total"])
        p95 = float(np.quantile(np.asarray(nulls), 0.95))
        null_ok = bool(v_b["total"] > p95)
        print(f"null: mediana {float(np.median(nulls)):+.3f} · p95 {p95:+.3f} "
              f"→ {'BATTUTO' if null_ok else 'NON battuto'}")
        if null_ok:
            verdict = {"adopt": {"q": q_b, "k": k_b}, "total": v_b["total"],
                       "pos": v_b["pos"], "worst": v_b["worst"],
                       "null_p95": round(p95, 3),
                       "note": "conferma sul primo mese OOS PRIMA del freeze"}
            print(f"✅ CANDIDATO (q={q_b}, K={k_b}) — conferma OOS richiesta")
        else:
            print("❌ il vincitore non batte il null → default FROZEN")
    else:
        print("\n❌ nessuna cella interna batte il default → default FROZEN")

    (out_dir / "exit_stage.json").write_text(json.dumps(
        {"asset": args.asset, "k_median_sl": k_med,
         "default": {"q": 0.30, "k": k_med,
                     **{kk: base[kk] for kk in ("total", "pos", "worst")}},
         "grid": grid, "verdict": verdict}, indent=1))
    print(f"scritto: {(out_dir / 'exit_stage.json').relative_to(ROOT)}")
    return 0


def hours_stage(args) -> int:
    """FASE H — le ore, derivate SOPRA la catena (per-asset, null-gated)."""
    from chain_variant_eval import VariantHarness

    out_dir = ROOT / f"storage/research/policy_sweep/{args.asset}"
    out_dir.mkdir(parents=True, exist_ok=True)
    print("═" * 70)
    print(f"STAGE HOURS — {args.asset} (catena accesa, universo non filtrato)")
    print("═" * 70)
    h = VariantHarness(args.asset, out_dir, reuse=True)
    months = h.months
    inherited = h.inherited_hours
    keep, w = args.keep_frozen, args.w_frozen
    print(f"ore ereditate correnti: {sorted(inherited) or 'NESSUNA'} · "
          f"selezione frozen keep={keep} W={w}")

    # V0 — la catena senza gate orario (H.1: ledger per-ora onesto della catena)
    print("\n[V0] catena senza gate orario…", flush=True)
    v0 = h.eval_chain(None, x3="wf", keep=keep, w=w)
    all0 = [t for m in months for t in v0["trades"][m]]
    ht = _hour_table(all0)
    per_hour = {int(k): {"n": int(len(g)), "net": round(float(g.pnl.sum()), 3),
                         "neg_months": round(float(
                             (g.groupby("month").pnl.sum() < 0).mean()), 2)}
                for k, g in ht.groupby("hour")}
    print(f"  V0: {v0['total']:+.3f} · {v0['pos']}/{len(months)} · "
          f"peggiore {v0['worst']:+.3f} · {len(all0)} trade")

    # V1 — ore correnti (baseline del confronto, STESSA procedura wf)
    print("[V1] catena con le ore correnti…", flush=True)
    if inherited:
        v1 = h.eval_chain({m: inherited for m in months}, x3="wf", keep=keep, w=w)
    else:
        v1 = v0
    print(f"  V1: {v1['total']:+.3f} · {v1['pos']}/{len(months)} · "
          f"peggiore {v1['worst']:+.3f}")

    # V2 — selezione WF + null circolare (ledger-level, come lente B)
    print("[V2] selezione WF ore + null circolare…", flush=True)
    bans_wf = _wf_hour_bans(v0["trades"], months)
    obs_est = _ledger_estimate(v0["trades"], months, bans_wf)
    base_est = sum(float(t.get("pnl_pct_net", 0.0)) for t in all0)
    obs_delta = obs_est - base_est
    rng = np.random.default_rng(HOURS_NULL_SEED)
    null_deltas = []
    for _ in range(HOURS_NULL_ROUNDS):
        shuf = {}
        for m in months:
            tr = v0["trades"][m]
            pnls = np.asarray([float(t.get("pnl_pct_net", 0.0)) for t in tr])
            perm = rng.permutation(len(pnls))
            shuf[m] = [dict(t, pnl_pct_net=float(pnls[perm[k]]))
                       for k, t in enumerate(tr)]
        b = _wf_hour_bans(shuf, months)
        null_deltas.append(_ledger_estimate(shuf, months, b)
                           - sum(float(t["pnl_pct_net"])
                                 for m in months for t in shuf[m]))
    null_deltas = np.asarray(null_deltas)
    p95 = float(np.quantile(null_deltas, 0.95))
    null_beaten = bool(obs_delta > p95)
    print(f"  WF obs Δ(est) {obs_delta:+.3f} vs null p95 {p95:+.3f} "
          f"(mediana {float(np.median(null_deltas)):+.3f}) → "
          f"{'null BATTUTO' if null_beaten else 'null NON battuto'}")
    v2 = None
    if null_beaten:
        v2 = h.eval_chain(bans_wf, x3="wf", keep=keep, w=w)
        print(f"  V2 replay: {v2['total']:+.3f} · {v2['pos']}/{len(months)} · "
              f"{v2['worst']:+.3f}")

    # V3 — candidati di unban pre-registrati (es. {11,20} su gold_mgc)
    v3 = None
    unban: set[int] = set()
    if args.unban and inherited:
        unban = {int(x) for x in args.unban.split(",")}
        H3 = inherited - unban
        print(f"[V3] unban pre-registrato {sorted(unban)} → ore {sorted(H3)}…",
              flush=True)
        v3 = h.eval_chain({m: H3 for m in months}, x3="wf", keep=keep, w=w)
        print(f"  V3: {v3['total']:+.3f} · {v3['pos']}/{len(months)} · "
              f"{v3['worst']:+.3f}")

    # verdetto — criteri pre-registrati contro V1 (stessa procedura)
    def beats(v) -> bool:
        return (v is not None and v["total"] > v1["total"]
                and v["pos"] >= v1["pos"] and v["worst"] >= v1["worst"])

    candidates = {}
    if v2 is not None:
        candidates["wf_hours"] = (v2, beats(v2))
    if v3 is not None:
        candidates["unban"] = (v3, beats(v3))
    winners = {k: v for k, (v, ok) in candidates.items() if ok}
    if winners:
        wname, wv = max(winners.items(), key=lambda kv: kv[1]["total"])
        verdict = {"adopt": wname, "total": wv["total"], "pos": wv["pos"],
                   "worst": wv["worst"],
                   "note": "adozione FINALE solo dopo replay reale via config "
                           "(enable_signal_chain + regenerate_chain_certificates) "
                           "coi criteri contro il certificato corrente"}
        print(f"\n✅ CANDIDATO: {wname} ({wv['total']:+.3f}) — richiede il "
              f"replay reale via config prima dell'adozione")
    else:
        verdict = {"adopt": None,
                   "note": "nessuna variante batte le ore correnti coi criteri "
                           "pre-registrati → ore correnti FROZEN"}
        print("\n❌ nessuna variante batte le ore correnti → FROZEN (scritto)")

    payload = {
        "asset": args.asset, "months": months,
        "inherited_hours": sorted(inherited),
        "criteria": "total>V1 ∧ pos>=V1 ∧ worst>=V1 · V2 richiede null p95",
        "wf_rule": f"net<0 ∧ n>={HOURS_WF_MIN_N} ∧ neg>={HOURS_WF_NEG_FRAC:.0%}"
                   f" (cumulato) · null {HOURS_NULL_ROUNDS} giri seed "
                   f"{HOURS_NULL_SEED}",
        "V0_unfiltered_chain": {k: v0[k] for k in ("by_month", "total", "pos", "worst")},
        "V0_per_hour": per_hour,
        "V1_current_hours": {k: v1[k] for k in ("by_month", "total", "pos", "worst")},
        "V2_wf": None if v2 is None else
            {k: v2[k] for k in ("by_month", "total", "pos", "worst")},
        "V2_null": {"obs_delta_est": round(obs_delta, 3), "p95": round(p95, 3),
                    "median": round(float(np.median(null_deltas)), 3),
                    "beaten": null_beaten,
                    "bans_last_month": sorted(bans_wf[months[-1]])},
        "V3_unban": None if v3 is None else
            {"unbanned": sorted(unban),
             **{k: v3[k] for k in ("by_month", "total", "pos", "worst")}},
        "verdict": verdict,
    }
    (out_dir / "hours_stage.json").write_text(json.dumps(payload, indent=1))
    # ledger V0 per-ora = deliverable H.1 (ledger onesto della catena)
    (out_dir / "hours_unfiltered_chain_ledger.json").write_text(json.dumps(
        {m: v0["trades"][m] for m in months}, indent=1, default=str))
    print(f"scritto: {(out_dir / 'hours_stage.json').relative_to(ROOT)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--stage", choices=("proll", "hours", "exit"),
                    default="proll")
    ap.add_argument("--keeps", default=",".join(str(k) for k in KEEP_GRID))
    ap.add_argument("--ws", default=",".join(str(w) for w in W_GRID))
    ap.add_argument("--unban", default=None,
                    help="stage hours: candidati di unban pre-registrati "
                         "(es. '11,20' su gold_mgc)")
    ap.add_argument("--keep-frozen", type=float, default=0.6,
                    help="stage exit: keep P-ROLL già congelato dell'asset")
    ap.add_argument("--w-frozen", type=int, default=200,
                    help="stage exit: W P-ROLL già congelato dell'asset")
    ap.add_argument("--force", action="store_true",
                    help="consenti lo sweep anche con catena già accesa (post-hoc!)")
    args = ap.parse_args()
    keeps = [float(x) for x in args.keeps.split(",")]
    ws = [int(x) for x in args.ws.split(",")]

    from sweep_atr_params_mgc import MonthReplay, runs_root, net_of
    from algorithm.engine.canonical_replay import run_canonical_replay
    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))

    # stage HOURS/EXIT: si misurano SOPRA la catena accesa — niente guardia
    # post-hoc (derivano leve con null gate, non ritarano il validato).
    if args.stage == "hours":
        return hours_stage(args)
    if args.stage == "exit":
        return exit_stage(args)

    root = runs_root(args.asset)
    runs = sorted(d for d in root.glob("train_*")
                  if ((d / "oos" / "gold_data_oos_upto_now.csv").exists()
                      or (d / "oos" / "gold_data_oos_upto_now.zip").exists()))
    if len(runs) < 6:
        raise SystemExit(f"{args.asset}: servono ≥6 mesi di frame (trovati "
                         f"{len(runs)}) per uno sweep walk-forward sensato.")

    # guardia anti-post-hoc
    cfg0 = json.loads((runs[0] / "config" / "global_config.json").read_text())
    already = float(((cfg0.get("edge_filters") or {})
                     .get("score_roll_keep_frac") or 0.0))
    if 0.0 < already < 1.0 and not args.force:
        raise SystemExit(
            f"{args.asset}: catena già accesa (keep={already}) — questo sweep "
            f"sugli stessi dati sarebbe una ritaratura post-hoc del parametro "
            f"validato. Se è una decisione consapevole: --force e motivarla.")

    # annota una volta, rigioca per cella (pattern r_phase_replays, validato)
    out_dir = ROOT / f"storage/research/policy_sweep/{args.asset}"
    out_dir.mkdir(parents=True, exist_ok=True)
    months, sig_streams, sl_durs = [], [], []
    mrs: dict[str, MonthReplay] = {}
    baseline = {}
    for run in runs:
        t0 = time.time()
        mr = MonthReplay(args.asset, run)
        m = run.name[6:12]
        mrs[m] = mr
        months.append(m)
        baseline[m] = mr.baseline_net
        sig = mr.df_ann[mr.df_ann.get("signal", 0) != 0].copy()
        sig["_ts"] = pd.to_datetime(sig["timestamp"], utc=True,
                                    errors="coerce").dt.tz_localize(None)
        sig = sig.sort_values("_ts")
        sig_streams.append(sig[["_ts"]].assign(
            month=m, score=pd.to_numeric(sig["lstm_score"], errors="coerce")))
        sl_durs.extend(int(t.get("duration_bars", 0))
                       for t in mr.baseline_trades
                       if t.get("exit_reason") == "sl")
        print(f"{m}: annotato · base {mr.baseline_net:+.3f} · "
              f"{len(sig)} segnali · {time.time()-t0:.0f}s", flush=True)
    stream = pd.concat(sig_streams, ignore_index=True).sort_values("_ts")
    sc = stream.score.to_numpy(dtype=np.float64)
    if np.isnan(sc).any():
        raise SystemExit("lstm_score NaN nello stream segnali — stop.")
    b_tot = sum(baseline.values())
    b_pos = sum(v > 0 for v in baseline.values())
    b_worst = min(baseline.values())
    k_x3 = float(np.median(sl_durs)) if sl_durs else None
    print(f"\nbaseline: {b_tot:+.3f} · {b_pos}/{len(months)} · {b_worst:+.3f}"
          f" · K(X3, mediana durata SL) = {k_x3}")

    table = {}
    for keep, w in itertools.product(keeps, ws):
        km = rolling_keep(sc, w, keep)
        kept_by_m = {m: set(g._ts) for m, g in stream[km].groupby("month")}
        nets = {}
        for m in months:
            mr = mrs[m]
            sig = mr.df_ann[mr.df_ann.get("signal", 0) != 0].copy()
            sig["_ts"] = pd.to_datetime(sig["timestamp"], utc=True,
                                        errors="coerce").dt.tz_localize(None)
            sig_kept = sig[sig["_ts"].isin(kept_by_m.get(m, set()))]
            bt, st = run_canonical_replay(mr.df_ann, mr.buy_cfg, mr.sell_cfg,
                                          signals_df=sig_kept)
            nets[m] = net_of(list(bt) + list(st))
        tot = sum(nets.values())
        pos = sum(v > 0 for v in nets.values())
        worst = min(nets.values())
        # Cancello ASSOLUTO (aggiunto 2026-08-02 dopo SP500): «meno negativo
        # del baseline» NON è adottabile — una catena che perde non si mette
        # in produzione. Il criterio relativo da solo diceva «adottabile» a
        # una cella da −6,89.
        passes = ((tot > b_tot) and (pos >= b_pos) and (worst >= b_worst)
                  and tot > 0.0)
        table[f"keep={keep},W={w}"] = {
            "keep": keep, "w": w, "total": round(tot, 3), "pos": pos,
            "worst": round(worst, 3), "passes": bool(passes),
            "by_month": {m: round(v, 4) for m, v in nets.items()}}
        print(f"keep={keep} W={w}: {tot:+.3f} · {pos}/{len(months)} · "
              f"{worst:+.3f} · {'PASSA' if passes else 'bocciata'}", flush=True)

    ok = [c for c in table.values() if c["passes"]]
    verdict: dict = {"adoptable": False}
    if ok:
        best = max(ok, key=lambda c: c["total"])
        on_border = (best["keep"] in (min(keeps), max(keeps))
                     or best["w"] in (min(ws), max(ws)))
        # Regola di bordo DICHIARATA nell'overlay (2026-08-17): se l'asset
        # dichiara `policy_border` con un motivo (prereg braccio A §3-bis,
        # scritto PRIMA delle estrazioni: dopo l'estensione una tantum, un
        # secondo bordo è RISERVA a verbale, non nuova griglia), il vincitore
        # di bordo è adottabile e la riserva resta scritta nel verdetto.
        _ov_p = ROOT / "config" / "assets" / f"{args.asset}.json"
        _border = (json.loads(_ov_p.read_text()).get("policy_border")
                   if _ov_p.exists() else None) or {}
        _border_ok = bool(_border.get("adotta_con_riserva"))
        verdict = {"adoptable": (not on_border) or _border_ok,
                   "keep": best["keep"],
                   "w": best["w"], "total": best["total"],
                   "on_grid_border": bool(on_border)}
        if on_border and _border_ok:
            verdict["riserva_bordo"] = _border.get(
                "motivo", "adozione di bordo dichiarata nell'overlay")
            print(f"\n⚠️  cella migliore (keep={best['keep']} W={best['w']}) "
                  f"sul BORDO → adottata CON RISERVA dichiarata "
                  f"(overlay policy_border): {verdict['riserva_bordo']}")
        elif on_border:
            print(f"\n⚠️  la cella migliore (keep={best['keep']} W={best['w']}) "
                  f"è sul BORDO della griglia → NON adottabile (regola 4). "
                  f"Estendere la griglia consapevolmente e rilanciare.")
        else:
            print(f"\n✅ ADOTTABILE: keep={best['keep']} W={best['w']} "
                  f"({best['total']:+.3f}) → procedere col bootstrap (docstring).")
    else:
        print("\n❌ nessuna cella passa i criteri: la selezione P-ROLL non è "
              "adottabile su questo asset — anche questo è un risultato.")
    (out_dir / "policy_sweep.json").write_text(json.dumps(
        {"asset": args.asset,
         "criteria": "total>base ∧ pos>=base ∧ worst>=base, no ottimi di bordo",
         "baseline": {"total": round(b_tot, 3), "pos": b_pos,
                      "worst": round(b_worst, 3)},
         "k_x3_median_sl_duration": k_x3,
         "grid": table, "verdict": verdict}, indent=1))
    print(f"scritto: {out_dir.relative_to(ROOT)}/policy_sweep.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
