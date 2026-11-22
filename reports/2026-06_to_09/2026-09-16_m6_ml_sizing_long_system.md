---
ledger_campaigns: ["gold_prediction registry · M6_ML_SIGNED_ORO_BTC"]
period: 2026-09-14..2026-09-16
instruments: [MGC, MBT]
verdict: FALSIFIED (both assets; registry status failed)
original_report: gold_prediction/docs/VERDETTO_SIZING_GBM_ML_SIGNED_20260916.md
original_verdict: gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md (private, not under version control)
sealed_plan: gold_prediction/research/proposals/20260915_m6_ml_signed_oro_btc.md, sha256 2772a47450ca5801f52b59a618f0d8a790ccff24cac68b8419561f46435a4af1 (gold_prediction/docs/prereg_seals/proposal__20260915_m6_ml_signed_oro_btc.sha256, sealed 2026-09-15T16:54:13 UTC)
---

# Machine-learning sizing on top of the long system (mandate 6, `ml_signed`)

## Question

The certified long-per-asset system (long, volatility-targeted exposure, monthly rebalance) was the only line with a
positive net result in the project. Mandate 6 asked whether a learned model (gradient boosting, random forest, ridge,
with a constant model as a no-information control) could improve on it by deciding **side and size** of the position
from bar features, first on the daily long system, then -- after the daily design failed its power check -- on 1-minute
data of micro gold (MGC) and micro bitcoin (MBT) futures, long and short.

## Pre-registration

- **First attempt (14/09), not sealed.** The proposer agent ran a structural power probe on the daily design (sizing
  multiplier on the long system, holdout from 2024-01-01) and found power 43-51 % against the literature effect, below
  the 60 % floor; the proposal was declared INVALID by construction and no p-value was spent
  (gold_prediction/research/proposals/20260914_m6_sizing_ml_INVALID_PER_POTENZA.md:1-8, :34).
- **Second design (15/09), sealed** after a new instruction from the author to use the 1-minute data already
  on disk, long and short (gold_prediction/docs/DELEGA_VERDETTO_SIZING_GBM_20260915.md:8-30).
  - Hypothesis: the 28 causal bar features contain information on the next-hour return beyond being in position
    with the same frequency, holding time, long/short mix and size distribution.
  - Model: nested causal selection inside each monthly cumulative refit among nine model cells and four declared
    feature subsets, embargo on the target; decision at bar close, fill at next bar open, exit after 4 bars
    (gold_prediction/research/proposals/20260915_m6_ml_signed_oro_btc.md:20, :72, :74).
  - Null: matched null with 2000 draws preserving trade count, holding, long/short mix and size distribution; only the
    timing and side are destroyed (gold_prediction/research/proposals/20260915_m6_ml_signed_oro_btc.md:100-106).
  - Primary cells: one per asset, 15-minute bars, both sides; FDR family of 2 p-values, BH q 0.10; 1-hour cells
    exploratory and per-side cells diagnostic, all outside the family (gold_prediction/research/proposals/20260915_m6_ml_signed_oro_btc.md:64, :108, :110).
  - Economic threshold: effect sought = 2x the measured round-trip cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]
    (gold_prediction/research/proposals/20260915_m6_ml_signed_oro_btc.md:66).
  - Declared power: 99.99 % at the effect sought for the weakest primary cell, MDE80 0.0111 % per trade
    (gold_prediction/research/proposals/20260915_m6_ml_signed_oro_btc.md:68-70).
  - Kills written in advance, including an economic kill (significant but below 2x cost = FALSIFIED), an exposure
    kill, a 40 % single-month concentration kill, a 70 % stability rule and "hypothesis closed per asset"
    (gold_prediction/research/proposals/20260915_m6_ml_signed_oro_btc.md:112-124).
  - Data windows: MGC 2024-06-01 to 2026-05-31 (24 months), MBT 2024-11-01 to 2026-05-31 (19 months); holdout from
    2026-06-01 masked by the certified loader (gold_prediction/research/proposals/20260915_m6_ml_signed_oro_btc.md:71, :76).

## What was run

One execution by the executor agent, independent recomputation by the validator agent with its own code (bars rebuilt
from the certified files, per-trade P&L re-derived from bars and cost books, matched null resampled with the same and
with an independent seed, two-sided causal canary). Holdout read once afterwards with the model frozen at the last
development refit (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:54-61 (private, not under version control);
gold_prediction/docs/VERDETTO_SIZING_GBM_ML_SIGNED_20260916.md:36-44).

## Result

Primary cells (development window):

| asset | trades | p (matched null) | net mean per trade | MDE80 per trade | power at declared effect |
|---|---|---|---|---|---|
| MGC | 8 217 | 0.811 | -0.0064 % | 0.0089 % | 99.996 % |
| MBT | 6 204 | 0.930 | -0.0267 % | 0.0160 % | 100 % |

Source: gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:16-17, :25, :29.

- Gross mean per trade: gold +0.0003 %, bitcoin -0.0072 %; mean cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:16-17).
- In both assets the model's net mean is *below* the null mean (values omitted: with the gross above they give the cost
  [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]) (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:19).
- Nested selection chose the no-information `constant` model in 8 of 22 gold refits and 5 of 17 bitcoin refits; the
  plain GBM requested by the delegation was never chosen at 15 minutes (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:47, :49, :52).
- Static exposure explains 2.1 % (gold) and 0.1 % (bitcoin) of gross P&L (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:19).
- Exploratory gold 1-hour cell: net +0.0167 % per trade, p 0.099, stability 63.6 % (< 70 %), power 35.6 % -- at most
  INCONCLUSIVE by the plan, not promotable (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:28, :38).
- Diagnostic bitcoin short side: p 0.0215 but net mean negative (-0.0031 %), outside the family (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:31, :40).
- Independent recomputation: 0 differences beyond tolerance; same-seed null p-values bit-identical; independent seed
  gold 0.805 vs 0.811, bitcoin 0.926 vs 0.930 (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:59, :96).
- Causal canary: gold z -3.61 (causal side) / +25.68 (artificial look-ahead); bitcoin -3.83 / +24.87 (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:60).
- Global BH over 36 p-values of the system: 0 survivors (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:105-117).
- Holdout, read once: gold (frozen model = `constant`, i.e. always long size 1) net mean -0.0108 % per trade over
  1 031 trades; bitcoin (ridge) -0.0158 % over 1 593 trades (gold_prediction/docs/VERDETTO_SIZING_GBM_ML_SIGNED_20260916.md:40-41).
  A first holdout launch aborted on a time-zone error before producing any number; it was fixed and run once (same file, :43-44).

## Verdict

FALSIFIED on both assets, issued by the validator agent on 2026-09-16 (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:3-4, :10), kill 12 "hypothesis
closed per asset" applied: no second round on these assets with these features. Mechanical checks that failed are
`fdr_locale` (0/2 survive) and `attribuzione_concentrazione` (75.9 % of absolute P&L between the two primaries, read by
the validator as not affecting per-asset verdicts) (gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:63-66, :100-101). Registry: `failed`
(gold_prediction/config/strategies/registry.json, strategy `20260915_m6_ml_signed_oro_btc`).

## Errata affecting it

None found in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Within the run: the holdout time-zone abort above, and a
cosmetic aggregation in `results.json` (power of the weakest cell next to MDE80 of the other) noted by the validator
(gold_prediction/storage/research/20260915_m6_ml_signed_oro_btc/VERDICT.md:67).

## What it shows and what it does not

- Shows: with these 28 price/volume bar features, at 15 minutes and 1 hour, on MGC and MBT over 19-24 months, a
  learned side-and-size model does not beat entries at random with the same exposure, and the design could detect an
  effect smaller than the round-trip cost itself (MDE80 0.0089 % on gold, about the cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]) -- so this is a measured
  absence at this size, not a power failure (gold_prediction/docs/VERDETTO_SIZING_GBM_ML_SIGNED_20260916.md:16-19).
- Shows: the daily version of the question (ML multiplier on the long system) was never tested; it was stopped before
  sealing for lack of power (43-51 %).
- Does not show: anything about information outside these features (order book, positioning, external data), longer
  horizons, other assets, or the live behaviour of the long system (gold_prediction/docs/VERDETTO_SIZING_GBM_ML_SIGNED_20260916.md:53-56).
- The single positive cell (gold 1-hour) is profitable in sample but does not beat its own null; it is not evidence.
