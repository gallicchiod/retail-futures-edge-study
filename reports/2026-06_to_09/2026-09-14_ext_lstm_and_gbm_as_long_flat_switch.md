---
ledger_campaigns: ["gold_prediction registry · EXT_GBM_LONG_FLAT_CONTROLLER", "gold_prediction registry · EXT_LSTM_LONG_FLAT_SWITCH"]
period: 2026-09-14..2026-09-14
instruments: [MGC, MBT]
verdict: "EXT_LSTM_LONG_FLAT_SWITCH INCONCLUSIVE (exploratory; gold not detected, bitcoin reversed); EXT_GBM_LONG_FLAT_CONTROLLER FALSIFIED"
original_report: gold_prediction/docs/audit/RIVALUTAZIONE_LSTM_GBM_LOGICA_LONG_20260914.md
original_verdict: inside the report
sealed_plan: not pre-registered (12 cells declared in the report before measurement; no seal file)
---

# Is the LSTM (or a GBM) useful as a long/flat switch on the long position?

## Question

After the clean "long per asset" branch was set up, the author asked whether the LSTM outputs could still be
useful: as inputs to a GBM, or as an entry/exit switch on a long-only position
(gold_prediction/docs/audit/RIVALUTAZIONE_LSTM_GBM_LOGICA_LONG_20260914.md:3-5). The registry had never tested the
LSTM as a long/flat switch on the certified long, nor a GBM "controller" with and without the LSTM heads (lines 22-23).

## Pre-registration

Not sealed. The report declares the design before the results: long position at exposure 1; switch to flat for H
bars when the signal exceeds a causal rolling quantile q over 10 000 bars; signals `lstm_pivot_prob`, `lstm_dir_prob_2`
and `atr_pct` (the trivial comparison); q in {0.90, 0.95}, H in {60, 240}: 12 declared cells. Costs: two legs per
episode from the measured book at the fill hour. Null: weekly-block permutation of the gate with re-selection
(per signal over 4 cells and over the family of 12), 500 draws (lines 27-32). GBM controller: LightGBM, decisions
every 60 non-overlapping bars, target "the next 60 bars return less than minus cost", monthly walk-forward, three
models (34 features, 34 + 5 LSTM heads, heads only) (lines 33-36). Data: the LSTM hand-off files, DEV = 11 months
before 2026-06 (line 25).

## What was run

The audit engine of 2026-09-13 on the same hand-off files; DEV for selection, then the frozen cells on the block
2026-06 to 2026-08 (lines 25, 47).

## Result

All from gold_prediction/docs/audit/RIVALUTAZIONE_LSTM_GBM_LOGICA_LONG_20260914.md:

- Switch, DEV, gold (long +31.3 %): best `lstm_pivot_prob` cell +39.0 %, dSR +0.64, p = 0.12; family of 12 p = 0.27
  (lines 40-45). Bitcoin (long -32.4 %): best `lstm_dir_prob_2` dSR +0.57, p = 0.07; family p = 0.15 (lines 43-45).
  `atr_pct` as a switch is negative on both (line 44).
- Switch, 2026-06 to 2026-08 with frozen cells: gold best DEV cell +0.6 % against long -2.9 %; bitcoin all 12 cells
  negative, best DEV cell -6.0 % against long +6.7 % (lines 49-51).
- GBM controller, out-of-fold AUC: gold 0.497 (34 features), 0.495 (+5 LSTM heads), 0.483 (heads only); bitcoin
  0.515, 0.520, 0.503 (lines 57-59). Adding the LSTM heads does not change the AUC; threshold policies stay within
  noise of the long (lines 61-63).

## Verdict

Given by the session that ran the analysis (not the three-role validator), and written into the registry on
2026-09-14: `ext_lstm_long_flat_switch` INCONCLUSIVE (gold) / FALSIFIED (bitcoin), registry state `exploratory`;
`ext_gbm_long_flat_controller` FALSIFIED, state `failed` (line 107-108;
gold_prediction/config/strategies/registry.json#strategies.ext_lstm_long_flat_switch and #strategies.ext_gbm_long_flat_controller).
Decision: stay on the clean long-per-asset branch; the LSTM chain is switched off, not deleted (lines 90-96).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Caveat: the 2026-06 to 2026-08 block used here as a check
had already been inspected by the external analyses audited on 2026-09-13
(gold_prediction/docs/audit/AUDIT_AGENTI_ESTERNI_LSTM_POLICY_20260913.md:9-10), so it is not a virgin holdout.

## What it shows and what it does not

- Shows: on these 11 + 3 months, adding LSTM heads to a GBM did not change its ability to predict a costed fall
  (AUC about 0.5); an LSTM switch on gold had a positive sign in both blocks but was not distinguishable from chance;
  on bitcoin the sign reversed.
- Does not show: a test with a sealed plan, nor a verdict by the independent validator. On gold the result is "not
  detected", not negative. The report notes that what the LSTM "knows" (incoming volatility) the certified system
  already uses through monthly volatility sizing (lines 74-75).
