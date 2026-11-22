"""NULL CORRETTO PER LA RICERCA — stadio exit (q, K) di X3.

Il null in `policy_sweep.exit_stage` fissa la cella VINCENTE e varia solo il seme
dei bersagli: risponde a «questa cella batte il caso?». Ma la cella non è data,
è stata SCELTA come massimo di 25 celle. La domanda giusta è:

    «il migliore di 25 celle batte il migliore di 25 celle sotto il caso?»

Con celle correlate il massimo sotto il null sta sistematicamente sopra il p95 di
una cella singola: usare quest'ultimo gonfia l'evidenza tanto quanto la griglia è
larga. È la stessa classe d'errore del GBM-regime «DYNAMIC 12/12» (hindsight
intra-mese) e del +34,3048 «sola selezione» — meccaniche diverse, stesso esito:
numeri ritirati.

Procedura, identica a quella osservata (stessa griglia, stessa regola di scelta):
per ogni seme si valuta l'INTERA griglia con bersagli casuali, si applica la
STESSA selezione (cella interna ∧ batte il default su total/pos/worst, massimo
per total) e si registra ciò che la procedura consegnerebbe — il vincitore se
esiste, altrimenti il default. Il p95 di quella distribuzione è la soglia.

Uso:
    venv/bin/python scripts/null_ricerca_exit_stage.py --asset gold_mgc --seeds 20
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--seeds", type=int, default=20,
                    help="ripetizioni della RICERCA COMPLETA sotto il null")
    ap.add_argument("--keep-frozen", type=float, default=0.6)
    ap.add_argument("--w-frozen", type=int, default=200)
    args = ap.parse_args()

    from algorithm.assets.asset_config import load_asset_config
    from algorithm.storage.artifact_resolver import set_active_runs_root
    acfg = load_asset_config(args.asset)
    set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    from chain_variant_eval import VariantHarness

    out_dir = ROOT / f"storage/research/policy_sweep/{args.asset}"
    stage_p = out_dir / "exit_stage.json"
    if not stage_p.exists():
        raise SystemExit(f"manca {stage_p}: prima lo stadio exit osservato")
    stage = json.loads(stage_p.read_text())
    osservato = stage.get("verdict") or {}
    if not osservato.get("adopt"):
        print("lo stadio exit non ha un candidato: niente da falsificare")
        return 0

    h = VariantHarness(args.asset, out_dir, reuse=True)
    inherited = {m: h.inherited_hours for m in h.months}
    keep, w = args.keep_frozen, args.w_frozen

    # Griglia IDENTICA a exit_stage (nessun allargamento).
    sl_durs = []
    for m in h.months:
        d = json.loads((h.run_by_month[m] / "oos" / "trades.json").read_text())
        tr = d.get("trades", d) if isinstance(d, dict) else d
        sl_durs += [int(t.get("duration_bars", 0)) for t in tr
                    if t.get("exit_reason") == "sl"]
    k_med = int(np.median(sl_durs)) if sl_durs else 5
    ks = list(range(max(2, k_med - 2), k_med + 3))
    qs = (0.20, 0.30, 0.40, 0.50, 0.60)
    celle = list(itertools.product(qs, ks))

    obs_total = float(osservato["total"])
    print("═" * 70)
    print(f"NULL DI RICERCA — {args.asset}: {len(celle)} celle × {args.seeds} semi "
          f"= {len(celle) * args.seeds} valutazioni")
    print(f"osservato da battere: {obs_total:+.4f} "
          f"(q={osservato['adopt']['q']} K={osservato['adopt']['k']})")
    print(f"null della cella sola (per confronto): p95 {osservato.get('null_p95')}")
    print("═" * 70, flush=True)

    consegnati = []
    for s in range(1, args.seeds + 1):
        base_s = h.eval_chain(inherited, x3="wf", keep=keep, w=w,
                              x3_q=0.30, k_bars=k_med, x3_null_seed=s)
        best = None
        for q, k in celle:
            v = (base_s if (q, k) == (0.30, k_med) else
                 h.eval_chain(inherited, x3="wf", keep=keep, w=w,
                              x3_q=q, k_bars=k, x3_null_seed=s))
            interior = q not in (min(qs), max(qs)) and k not in (min(ks), max(ks))
            beats = (v["total"] > base_s["total"] and v["pos"] >= base_s["pos"]
                     and v["worst"] >= base_s["worst"])
            if interior and beats and (best is None or v["total"] > best["total"]):
                best = v
        # Ciò che la procedura consegnerebbe: il vincitore, o il default se la
        # ricerca non produce nessun candidato ammissibile.
        consegnato = float((best or base_s)["total"])
        consegnati.append(consegnato)
        print(f"  seme {s:>3}: consegna {consegnato:+8.4f}"
              f"{'  (nessun candidato → default)' if best is None else ''}",
              flush=True)

    arr = np.asarray(consegnati)
    p95 = float(np.quantile(arr, 0.95))
    mediana = float(np.quantile(arr, 0.50))
    battuto = bool(obs_total > p95)
    print("─" * 70)
    print(f"null di RICERCA ({args.seeds} giri): mediana {mediana:+.4f} · "
          f"p95 {p95:+.4f} · max {float(arr.max()):+.4f}")
    print(f"osservato {obs_total:+.4f} → {'BATTUTO' if battuto else 'NON BATTUTO'}")
    if not battuto:
        print("\n❌ il candidato NON sopravvive al null corretto per la ricerca:")
        print("   il suo vantaggio è compatibile con la fortuna di aver cercato")
        print(f"   su {len(celle)} celle. Nessuna adozione.")

    out = out_dir / "exit_stage_null_ricerca.json"
    out.write_text(json.dumps({
        "asset": args.asset, "celle": len(celle), "semi": args.seeds,
        "osservato": obs_total, "adopt": osservato["adopt"],
        "null_cella_sola_p95": osservato.get("null_p95"),
        "null_ricerca": {"mediana": round(mediana, 4), "p95": round(p95, 4),
                         "max": round(float(arr.max()), 4),
                         "consegnati": [round(x, 4) for x in consegnati]},
        "battuto": battuto,
    }, indent=2))
    print(f"\nscritto: {out.relative_to(ROOT)}")
    return 0 if battuto else 1


if __name__ == "__main__":
    sys.exit(main())
