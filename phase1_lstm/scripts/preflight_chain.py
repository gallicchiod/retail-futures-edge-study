#!/usr/bin/env python
"""PRE-FLIGHT della catena per-asset (P-ROLL + X3) — FASE V.5.

Gemello per-asset di `preflight_definitivo.py` (che resta il gate del retrain
GOLD): verifica che la catena di un asset portato sia accesa, coerente e
completa PRIMA di ogni promozione mensile, replay di certificazione o freeze.

Check (tutti devono essere PASS):
  [1] config: flag catena presenti e IDENTICI su tutti i run + sorgenti;
  [2] run live (ultimo): artefatti presenti, w coerente, soglia non-null
      quando attesa, modelli+feature_order se p_pending;
  [3] libro dei costi dell'asset presente (errore duro senza);
  [4] certificati = motore della catena su ogni run con frame;
  [5] coerenza profonda artefatti (verify_chain_artifacts, subprocess);
  [6] --full: parità scoring X3 batch-vs-live + test causalità pytest.

Uso:
    venv/bin/python scripts/preflight_chain.py --asset gold_mgc [--full]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))
    print(f"  {'✅' if ok else '❌'} {name}" + (f" — {detail}" if detail else ""))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--full", action="store_true",
                    help="aggiunge parità scoring X3 e test causalità (lenti)")
    args = ap.parse_args()

    if args.asset == "gold":
        raise SystemExit("gold usa preflight_definitivo.py — questo è il gemello "
                         "per gli asset della catena (gold_mgc, btc, …)")
    from algorithm.assets.asset_config import load_asset_config
    from algorithm.storage.artifact_resolver import set_active_runs_root
    acfg = load_asset_config(args.asset)
    set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    from sweep_atr_params_mgc import runs_root

    root = runs_root(args.asset)
    runs = sorted(d for d in root.glob("train_*") if (d / "config").is_dir())
    print("=" * 70)
    print(f"PRE-FLIGHT CATENA — {args.asset} ({len(runs)} run)")
    print("=" * 70)

    # ── [1] config: flag catena identici ovunque ─────────────────────────
    print("\n[1] CONFIG CATENA")
    variants: dict[tuple, list[str]] = {}
    for run in runs:
        c = json.loads((run / "config" / "global_config.json").read_text())
        ef, xr = c.get("edge_filters") or {}, c.get("exit_rules") or {}
        # `x3_tiers` è la chiave che il motore legge davvero; `x3_timestop_bars`
        # è il livello singolo legacy e non esiste più in nessun config, quindi
        # da sola rendeva questo confronto cieco sugli scaglioni reali.
        tiers = xr.get("x3_tiers")
        key = (ef.get("enabled"), ef.get("score_roll_keep_frac"),
               ef.get("score_roll_w"), xr.get("x3_enabled"),
               tuple((float(q), int(k)) for q, k in tiers) if tiers else None,
               xr.get("x3_timestop_bars"))
        variants.setdefault(key, []).append(run.name)
    check(f"flag catena IDENTICI sui {len(runs)} run", len(variants) == 1,
          f"{len(variants)} varianti" if len(variants) != 1 else str(list(variants)[0]))
    x3_on = True
    if len(variants) == 1:
        k = list(variants)[0]
        check("edge_filters.enabled=true", k[0] is True)
        check("score_roll attivo (keep in (0,1))",
              isinstance(k[1], (int, float)) and 0.0 < float(k[1]) < 1.0,
              f"keep={k[1]} w={k[2]}")
        x3_on = k[3] is True
        if x3_on:
            check("exit_rules.x3_enabled=true", True,
                  f"tiers={[list(t) for t in k[4]]}" if k[4]
                  else f"livello singolo k_bars={k[5]}")
        else:
            # X3 non adottata è uno stato LEGITTIMO se la decisione è scritta.
            # Due sorgenti ammesse, in ordine: il verdetto canonico di
            # validate_gbm_uses (<runs_root>/gbm_validation.json, stadio 10 —
            # la SSOT dei verdetti GBM), oppure l'artefatto storico del null
            # di assegnazione (es. BTC 2026-07-31).
            ok_dec = False
            detail = ("artefatto di decisione ASSENTE — X3 spenta senza "
                      "motivo scritto")
            # POLITICA DICHIARATA (2026-08-19): se l'overlay dell'asset
            # dichiara `exit_policy.x3 = "disabled"` con verbale, QUELLA è la
            # decisione scritta — l'X3 non è spenta da un verdetto per-run ma
            # da una regola permanente (docs/VERBALE_TIMESTOP_20260819.md:
            # il valore dell'X3 era il time-stop, il ranking una monetina).
            _ovp = ROOT / "config" / "assets" / f"{args.asset}.json"
            if _ovp.exists():
                _ep = (json.loads(_ovp.read_text()).get("exit_policy") or {})
                if (str(_ep.get("x3", "")).lower() == "disabled"
                        and _ep.get("_verbale")):
                    ok_dec = True
                    detail = (f"politica dichiarata nell'overlay: "
                              f"{_ep.get('kind')} (time_stop="
                              f"{_ep.get('time_stop_bars')}) — "
                              f"{_ep.get('_verbale')}")
            gbmv = root / "gbm_validation.json"
            if gbmv.exists():
                ex = (json.loads(gbmv.read_text()).get("exit_escalation")
                      or {})
                if ex.get("adopt") is False and "null_p95" in ex:
                    ok_dec = True
                    _tot = (ex.get("with_exit") or {}).get("total")
                    detail = (f"{gbmv.relative_to(ROOT)} — adopt=false "
                              f"(with_exit {_tot} vs null p95 "
                              f"{ex.get('null_p95')})")
            if not ok_dec:
                dec = ROOT / f"storage/research/policy_sweep/{args.asset}" / \
                    "x3_default_null.json"
                if dec.exists() and not json.loads(dec.read_text()).get(
                        "beaten", True):
                    ok_dec = True
                    detail = str(dec.relative_to(ROOT))
            if not ok_dec:
                # Il null di RICERCA (ri-selezione completa per giro, AUDIT
                # §6-ter: l'unico pattern valido) è una decisione scritta a
                # pieno titolo: `battuto=false` = candidato respinto, X3 OFF
                # motivata. Su gold_mgc è QUESTO l'artefatto (13/08), non
                # x3_default_null.json (2026-08-14).
                dec2 = ROOT / f"storage/research/policy_sweep/{args.asset}" / \
                    "exit_stage_null_ricerca.json"
                if dec2.exists() and json.loads(dec2.read_text()).get(
                        "battuto") is False:
                    ok_dec = True
                    detail = str(dec2.relative_to(ROOT))
            check("X3 OFF con decisione scritta (null non battuto)", ok_dec,
                  detail)

    # ── [2] run live (ultimo): artefatti della catena ────────────────────
    print("\n[2] RUN LIVE (ultimo)")
    live_run = runs[-1]
    pst_p = live_run / "calibration" / "proll_state.json"
    xst_p = live_run / "calibration" / "x3_state.json"
    check(f"{live_run.name}: proll_state.json presente", pst_p.exists())
    # L'artefatto X3 si pretende solo se l'uscita graduata è ADOTTATA: con X3
    # spenta e decisione scritta (controllo [1]) sarebbe stato morto, e questo
    # gate già salta per lo stesso motivo la parità di scoring in [6]. Chiederlo
    # comunque faceva fallire il preflight di btc 2026-08-13 su un artefatto che
    # nessuna decisione consuma (2026-08-13).
    if x3_on:
        check(f"{live_run.name}: x3_state.json presente", xst_p.exists())
    else:
        # Non basta «non richiesto»: con X3 OFF l'artefatto NON deve esistere.
        # Se c'è, è stato dormiente che un domani qualcuno consumerebbe stantio
        # accendendo x3_enabled. Lo stadio 11 lo rimuove; qui si verifica.
        _resid = [r.name for r in runs
                  if (r / "calibration" / "x3_state.json").exists()]
        check(f"{live_run.name}: x3_state.json ASSENTE (X3 OFF dichiarata)",
              not _resid,
              "nessun residuo" if not _resid else
              f"{len(_resid)} run con artefatto X3 dormiente: {_resid[:3]} — "
              f"rigenerare con run_full_pipeline (stadio 11 li rimuove)")
    if pst_p.exists() and len(variants) == 1:
        pst = json.loads(pst_p.read_text())
        w_cfg = int(list(variants)[0][2] or 200)
        check("proll w == config score_roll_w", int(pst.get("w", -1)) == w_cfg,
              f"{pst.get('w')} vs {w_cfg}")
    if xst_p.exists():
        xst = json.loads(xst_p.read_text())
        n_prior_cert = sum(1 for r in runs[:-1]
                           if (r / "oos" / "trades.json").exists())
        thr = xst.get("threshold_q30")
        check("soglia X3 non-null quando attesa (≥3 mesi di ledger)",
              (thr is not None) if n_prior_cert >= 3 else (thr is None),
              f"thr={thr} · mesi prior con certificato={n_prior_cert}")
        if bool(xst.get("p_pending_regeneration", False)):
            mdir = live_run / "calibration" / "x3_models"
            mfiles = sorted(mdir.glob("seed_*.txt")) if mdir.is_dir() else []
            n_seeds = len(xst.get("seeds", []))
            check("p_pending → modelli frozen presenti",
                  len(mfiles) == n_seeds and n_seeds > 0,
                  f"{len(mfiles)}/{n_seeds} in x3_models/")
            check("p_pending → feature_order presente",
                  bool(xst.get("feature_order")))

    # ── [2-bis] dimensionamento non adottato → nessuna chiave residua ────
    # Gemello del controllo su x3_state: se il verdetto è NO, il certificato non
    # deve portare NESSUNA chiave del dimensionamento — né i moltiplicatori né
    # le PREDIZIONI della passata in ombra. «Nel certificato solo ciò che serve
    # a leggere la politica adottata e i suoi effetti» (2026-08-13).
    _gv_p = root / "gbm_validation.json"
    if _gv_p.exists():
        _size_adopt = bool((json.loads(_gv_p.read_text()).get("sizing")
                            or {}).get("adopt"))
        if not _size_adopt:
            _SZK = ("pnl_pct_sized", "sizing_mult", "sizing_applied",
                    "sizing_scheme", "sizing_quintile", "sizing_pred",
                    "sizing_pred_signal_bar")
            _dirty: dict[str, int] = {}
            for _tp in sorted(root.glob("train_*/oos/trades.json")):
                _d = json.loads(_tp.read_text())
                _tr = _d.get("trades", _d) if isinstance(_d, dict) else _d
                _n = sum(1 for _t in _tr if any(_k in _t for _k in _SZK))
                if _n:
                    _dirty[_tp.parents[1].name] = _n
            check("dimensionamento NO → nessuna chiave sizing nei certificati",
                  not _dirty,
                  "nessun residuo" if not _dirty else
                  f"{sum(_dirty.values())} trade in {len(_dirty)} run "
                  f"(es. {list(_dirty)[:2]}) — lo stadio 12 le rimuove")

    # ── [3] libro dei costi ──────────────────────────────────────────────
    print("\n[3] COSTI")
    cost_book = ROOT / "config/costs" / f"cost_book_{args.asset}.json"
    check(f"cost_book_{args.asset}.json presente", cost_book.exists(),
          str(cost_book.relative_to(ROOT)))

    # ── [4] certificati = motore della catena ────────────────────────────
    print("\n[4] CERTIFICATI")
    bad_engine = []
    n_frames = 0
    for run in runs:
        tr_p = run / "oos" / "trades.json"
        has_frame = ((run / "oos" / "gold_data_oos_upto_now.csv").exists()
                     or (run / "oos" / "gold_data_oos_upto_now.zip").exists())
        if not has_frame:
            continue
        n_frames += 1
        if not tr_p.exists():
            bad_engine.append(f"{run.name}: certificato ASSENTE")
            continue
        d = json.loads(tr_p.read_text())
        eng = str(d.get("engine", "")) if isinstance(d, dict) else "legacy-list"
        if "chain" not in eng:
            bad_engine.append(f"{run.name}: engine={eng!r}")
    check(f"certificati della catena su {n_frames} run con frame",
          not bad_engine, "; ".join(bad_engine[:3]))

    # ── [4-bis] stop catastrofico: artefatto + INVARIANTE storico ────────
    print("\n[4-bis] STOP CATASTROFICO")
    cs = None
    from sweep_atr_params_mgc import runs_root as _rr2
    cs_path = _rr2(args.asset) / "catastrophe_stop.json"
    check("catastrophe_stop.json presente", cs_path.exists(),
          str(cs_path))
    if cs_path.exists():
        r = subprocess.run(
            [str(ROOT / "venv/bin/python"),
             str(ROOT / "scripts/freeze_catastrophe_stop.py"),
             "--asset", args.asset, "--verify-only"],
            capture_output=True, text=True)
        tail = (r.stdout or "").strip().splitlines()[-1:] or ["(nessun output)"]
        check("INVARIANTE: nessun trade storico oltre il livello",
              r.returncode == 0, tail[0])

    # ── [5] coerenza profonda (verify_chain_artifacts) ───────────────────
    print("\n[5] COERENZA ARTEFATTI (verify_chain_artifacts)")
    r = subprocess.run(
        [str(ROOT / "venv/bin/python"), str(ROOT / "scripts/verify_chain_artifacts.py"),
         "--asset", args.asset], capture_output=True, text=True)
    tail = (r.stdout or "").strip().splitlines()[-1:] or ["(nessun output)"]
    check("verify_chain_artifacts PASS", r.returncode == 0, tail[0])

    # ── [6] full: parità scoring + causalità ─────────────────────────────
    if args.full:
        print("\n[6] FULL — PARITÀ SCORING X3 + CAUSALITÀ")
        if x3_on:
            r = subprocess.run(
                [str(ROOT / "venv/bin/python"),
                 str(ROOT / "scripts/verify_x3_scoring_parity.py"),
                 "--asset", args.asset], capture_output=True, text=True)
            tail = (r.stdout or "").strip().splitlines()[-1:] or ["(nessun output)"]
            check("parità scoring X3 batch-vs-live", r.returncode == 0, tail[0])
        else:
            check("parità scoring X3 — saltata (X3 OFF, decisione scritta)", True)
        # L'asset va DICHIARATO al test: senza, girava sempre su gold_mgc e il
        # preflight di un altro asset validava la catena di gold (2026-08-13).
        r = subprocess.run(
            [str(ROOT / "venv/bin/python"), "-m", "pytest",
             str(ROOT / "tests/test_causality_chain_gates.py"), "-x", "-q"],
            capture_output=True, text=True,
            env={**os.environ, "CHAIN_GATES_ASSET": args.asset})
        tail = (r.stdout or "").strip().splitlines()[-1:] or ["(nessun output)"]
        check("test causalità gate catena", r.returncode == 0, tail[0])

    n_ok = sum(1 for _, ok, _ in RESULTS if ok)
    print("\n" + "=" * 70)
    print(f"{'✅ PASS' if n_ok == len(RESULTS) else '❌ FAIL'} — "
          f"{n_ok}/{len(RESULTS)} check")
    print("=" * 70)
    return 0 if n_ok == len(RESULTS) else 2


if __name__ == "__main__":
    sys.exit(main())
