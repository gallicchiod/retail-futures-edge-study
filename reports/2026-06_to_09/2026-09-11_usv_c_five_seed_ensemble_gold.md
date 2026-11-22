---
ledger_campaigns: ["gold_prediction registry · USV_C_ENSEMBLE"]
period: 2026-09-11..2026-09-11
instruments: [MGC]
verdict: INVALID
original_report: gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/BLOCKED.md (private, not under version control)
original_verdict: gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md (private, not under version control)
sealed_plan: gold_prediction/research/proposals/20260911_c_ensemble_accordo_semi_oro.md, sha256 9a60ac6acd9f5c4f80922fa5fad16bc72df23b9daa381408489bba68d8bc2c5e (gold_prediction/docs/prereg_seals/proposal__20260911_c_ensemble_accordo_semi_oro.sha256)
---

# Block C: agreement among five LSTM seeds on micro gold as a confidence signal

## Question

The LSTM recipe of the (by then closed) gold chain had been trained five times with five seeds. Does the
average of the five seeds predict the 35-minute direction of MGC, and does the disagreement among seeds work
as a calibrated measure of uncertainty? This was the first block of "mandate 2" of the three-role system
(proposer / executor / validator), and it re-opened a registry entry (`usv_c_ensemble`) that had never been
executed (gold_prediction/research/proposals/20260911_c_ensemble_accordo_semi_oro.md:3).

## Pre-registration

Sealed on 2026-09-11 (seal file above). Four p-values in one family, `family_fdr_n` 4
(gold_prediction/research/proposals/20260911_c_ensemble_accordo_semi_oro.md:14):

- p1 (primary): AUC of the mean seed probability against the sign of the causal 35-minute return;
- p2: Spearman IC between seed agreement and correctness; p3: partial IC between dispersion and absolute
  35-minute return, net of ATR; p4: mean net P&L per trade of a 35-minute book (lines 43-46).
- Effect sought on the AUC 0.0273, minimum detectable effect at 80 % power 0.033017, power at that effect
  63.9 % (lines 17-19).
- Null: circular block shift of the model outputs within hour-of-day strata, 2 000 draws, exposure preserved
  (lines 35-40).
- Windows: discovery 2025-05-01 to 2025-12-31, OOS 2026-01-01 to 2026-05-31, holdout from 2026-06-01
  (lines 24-26).
- Declared caveat: the ensemble rows lie inside each seed's training window, so they are in-sample. A
  failure would be a full FALSIFIED (in-sample is an upper bound); a pass could at most be INCONCLUSIVE
  (line 49 and table at lines 99-103).
- Kill: a causal canary |z| >= 4 or a look-ahead z <= 3 means INVALID, no numbers (line 57).

## What was run

The executor built the event panel and ran the project's two-sided sensitivity canary on the real pipeline
(returns shifted by one event) before computing any p-value. The canary failed on its causal side and the run
stopped as BLOCKED.

## Result

No p-value was computed: zero of the four declared
(gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:10 (private, not under version control), :22).

- Causal canary z = +4.92401 against a threshold |z| < 4; sensitive (look-ahead) side +74.335 (gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:12).
- Events in the primary window: 9 474 (gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:12).
- Median gap between consecutive events 14.0 minutes against a 35-minute holding period; 77.3567 % of
  consecutive pairs had overlapping holding windows; correlation between the outcome of event i-1 and the
  gross P&L of event i +0.17524 (gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:14).
- On a sub-sample of 3 817 events spaced at least 35 minutes apart, the causal z fell from +4.92 to -0.15
  (gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:14).

## Verdict

INVALID, issued by the validator agent on 2026-09-11 (gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:3-4). The validator rebuilt the canary from the
raw panel with its own code and agreed the block was legitimate: with the event as the unit of observation, the
exit of trade i-1 falls after the entry of trade i, so "apply the sign of the previous return to the next event"
is not a causal shift (gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:14). The four hypotheses were neither confirmed nor falsified: they were not
measured (gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:22). Registry state `invalid`
(gold_prediction/config/strategies/registry.json#strategies.20260911_c_ensemble_accordo_semi_oro).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md (that register starts in October). Within the
validator's verdict: on the same day the shared canary was changed from two-sided to one-sided; the
validator states explicitly that this correction does not rescue this run, because here the z is on the
accusing side (positive) and is reached despite costs pushing it down (gold_prediction/storage/research/20260911_c_ensemble_accordo_semi_oro/VERDICT.md:16). The two-sided canary
defect itself is described in the summary of the M2 block H runs (same day).

## What it shows and what it does not

- It shows a real design defect in the pre-registration: overlapping event windows make a one-step shift a
  non-causal test. The canary caught it before any number was produced.
- It does not say anything about whether a five-seed ensemble on gold has directional skill: not measured.
- Lesson recorded: the unit of observation of a canary must have non-overlapping holding windows.
