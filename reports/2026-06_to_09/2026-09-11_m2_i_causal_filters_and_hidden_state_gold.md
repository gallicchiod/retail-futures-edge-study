---
ledger_campaigns: ["gold_prediction registry · M2_RAPPRESENTAZIONE_INGRESSO_E_STATO"]
period: 2026-09-11..2026-09-11
instruments: [MGC]
verdict: INVALID
original_report: gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/BLOCKED.md (private, not under version control)
original_verdict: gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md (private, not under version control)
sealed_plan: gold_prediction/research/proposals/20260911_m2_i_filtri_causali_a4_stato_nascosto.md, sha256 ae61aae140432b76240be35c951ec5ad59c141d277d600c99c91e93440da7d74 (gold_prediction/docs/prereg_seals/proposal__20260911_m2_i_filtri_causali_a4_stato_nascosto.sha256)
---

# Blocks I and A4: causal low-pass filters on the LSTM inputs, and a probe on its hidden state (micro gold)

## Question

Two questions in one plan, both on the frozen LSTM recipe of the gold chain at 1 minute:
(I) if the continuous input features are smoothed with five causal low-pass filters (EMA 0.30, EMA 0.50, scalar
Kalman, causal a-trous Haar wavelet, trailing 5-bar mean) and the model is retrained, do the direction, amplitude
and timing heads improve against the unfiltered control? (A4) does a causal linear probe on the 48-unit hidden
state of the control model carry information on the three targets?

## Pre-registration

Sealed 2026-09-11. 18 p-values in one family (`family_fdr_n` 18,
gold_prediction/research/proposals/20260911_m2_i_filtri_causali_a4_stato_nascosto.md:16): for each of the five
filters a paired difference on the direction head (primary), on an "amplitude head" and on the time head
(lines 45-59); plus three hidden-state probes (lines 60-62). Effect sought 0.0349 on the primary, minimum
detectable effect 0.01189, power 61.1 % at that effect (lines 19-21). Null: paired block sign-flip for I, block
permutation for A4, 2 000 draws (lines 38-40). Discovery 2024-05-01 to 2025-04-30, OOS 2025-05-01 to 2026-05-31,
holdout from 2026-06-01 (lines 26-28). Cost book `gold_def2` (line 35).

## What was run

The executor checked the model interface and the declared columns before training anything, and stopped.

## Result

No p-value computed, zero of 18 (gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:10 (private, not under version control)).
The validator recomputed the reasons with its own code (gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:12-16):

- the column named as the amplitude prediction equals `2 x atr_pct` exactly: Pearson and Spearman 1.000000 on
  30 090 rows out of 30 090 (gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:13);
- on 859 non-overlapping 35-bar windows the IC of that column and the IC of `atr_pct` against |r35| are
  identical (0.2163967422), difference 0.0; the declared effect and kill ("beat `atr_pct`") are unsatisfiable by
  the monotone invariance of Spearman's rho (gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:14);
- the saved weights of the frozen model have four outputs and no amplitude head (gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:15);
- so the five amplitude cells would compare filtered `atr_pct` against unfiltered `atr_pct`, and the family of
  exactly 18 p-values could not be produced without changing the statistic after the seal (gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:16).

## Verdict

INVALID, by the validator agent on 2026-09-11 (gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:3-4); "largely not measurable as specified"
(gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:22). Seal intact, holdout never served (gold_prediction/storage/research/20260911_m2_i_filtri_causali_a4_stato_nascosto/VERDICT.md:18). Registry state `invalid`
(gold_prediction/config/strategies/registry.json#strategies.20260911_m2_i_filtri_causali_a4_stato_nascosto).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Design defect in the plan: the same non-existent amplitude
head as blocks B2 and H.

## What it shows and what it does not

- It shows the value of checking the model interface on the saved weights, not on the source code or the plan.
- It does not measure whether causal filtering of inputs, or the hidden state, helps the LSTM on gold: the
  13 cells that were well specified (direction, timing, probes) were never run because the plan forbade a
  partial family (not measured).
