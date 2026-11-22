---
ledger_campaigns: ["gold_prediction registry · M2_GRANULARITA_B2"]
period: 2026-09-11..2026-09-11
instruments: [MGC]
verdict: INVALID
original_report: gold_prediction/storage/research/20260911_m2_b2_granularita/BLOCKED.md (private, not under version control)
original_verdict: gold_prediction/storage/research/20260911_m2_b2_granularita/VERDICT.md (private, not under version control)
sealed_plan: gold_prediction/research/proposals/20260911_m2_b2_granularita.md, sha256 aacbc1b391cc278512a969191f7b0a3fd6a70fc81da972dd01c6eb2691b58794 (gold_prediction/docs/prereg_seals/proposal__20260911_m2_b2_granularita.sha256)
---

# Block B2: the frozen LSTM recipe retrained on coarser bars of micro gold

## Question

Does the frozen LSTM recipe of the gold chain, retrained on bars of 5 minutes, 15 minutes, 1 hour, 4 hours and
1 day (labels at 12 bars of the new granularity), predict direction and amplitude better than at 1 minute?
Part of "mandate 2" (residual questions on gold) of the three-role system.

## Pre-registration

Sealed 2026-09-11 (seal file above). 15 declared cells, of which 5 with power >= 60 % entered as p-values and
10 as signed metrics with intervals (gold_prediction/research/proposals/20260911_m2_b2_granularita.md:13);
`family_fdr_n` 5 (line 17). Primary p-value: AUC of the direction head at 5 minutes; the other four: Spearman
IC of an "amplitude head" against |r| at 12 bars, at 5', 15', 1 h and 4 h (lines 46-50). Effect sought 0.02,
minimum detectable effect 0.0211, power at that effect 61.3 % (lines 20-22). Null: block permutation per
granularity, 2 000 draws (lines 39-41). Discovery 2024-05-01 to 2025-04-30, OOS 2025-05-01 to 2026-05-31,
holdout from 2026-06-01 (lines 27-29). Cost book `gold_def2` (line 36). The plan said that if even one
granularity could not be trained with the frozen recipe the whole run would be BLOCKED, without adapting
code or shrinking the grid (quoted in gold_prediction/storage/research/20260911_m2_b2_granularita/BLOCKED.md:12 (private, not under version control)).

## What was run

The executor built a causal aggregation of the 1-minute bars (roll-straddling blocks dropped, holdout masked)
and started the canonical training pipeline per granularity. It stopped before any p-value.

## Result

No p-value was computed, zero of five (gold_prediction/storage/research/20260911_m2_b2_granularita/VERDICT.md:10 (private, not under version control)).
Three gates fired before any number (BLOCKED.md:4):

1. The daily cell cannot be labelled with the frozen recipe: 255 daily bars in the training window gave
   25 pivots, below the fatal threshold of 50, pivot density 9.804 % against a required band of 0.65-1.2 %
   (BLOCKED.md:7-8); the canonical fetch path also rejects any aggregated series because it requires a
   1-minute median interval (gold_prediction/storage/research/20260911_m2_b2_granularita/VERDICT.md:16).
2. Four of the five p-values target an amplitude head that does not exist: the frozen model has four
   outputs (quality tier, time bucket, direction, pivot-within-N) and no regression output (BLOCKED.md:13-14).
3. The only prediction-side column named like that amplitude is exactly `2 x atr_pct`: Pearson and
   Spearman 1.000000 against `atr_pct` (BLOCKED.md:16-17), so it could never beat its own declared benchmark.

The validator recomputed the column identity and the gate arithmetic with its own code and found the same
numbers (gold_prediction/storage/research/20260911_m2_b2_granularita/VERDICT.md:14-18).

## Verdict

INVALID, by the validator agent on 2026-09-11 (gold_prediction/storage/research/20260911_m2_b2_granularita/VERDICT.md:3-4): "not measurable as specified", not "measured and
nothing found" (gold_prediction/storage/research/20260911_m2_b2_granularita/VERDICT.md:26). Registry state `invalid`
(gold_prediction/config/strategies/registry.json#strategies.20260911_m2_b2_granularita).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. The plan itself was defective: it assumed an amplitude
head that the frozen model never had. The same defect stopped blocks H and I the same day (see the companion
summaries).

## What it shows and what it does not

- It shows that the proposer wrote plans against a model interface it had not verified on the saved weights;
  the executor's stop-before-numbers rule caught it.
- It does not measure whether coarser bars help the LSTM: the question remains open (not measured).
