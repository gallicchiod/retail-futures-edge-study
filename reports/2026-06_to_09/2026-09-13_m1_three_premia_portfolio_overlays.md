---
ledger_campaigns: ["gold_prediction registry · M1_PORTAFOGLIO_PREMI_RISCHIO_CONTROLLATO"]
period: 2026-09-13..2026-09-13
instruments: [ES (executed as MES), GC (executed as MGC), BTC spot daily (executed as MBT)]
verdict: INCONCLUSIVE (T2 exploratory for power, T3, T4)
original_report: gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md (private, not under version control)
original_verdict: gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md
sealed_plan: gold_prediction/research/proposals/20260913_m1_portafoglio_premi_vol_target_btc_trend.md, sha256 979589eb46a8773d12ff39da75d36b5a795b5601691ed719fe8320ae47ff8965 (gold_prediction/docs/prereg_seals/proposal__20260913_m1_portafoglio_premi_vol_target_btc_trend.sha256)
---

# Mandate 1: a three-premia long portfolio (equities, gold, bitcoin) and three overlays

## Question

Starting from an equal-risk portfolio of three long premia, each executable on one CME/COMEX micro future, do
three declared overlays raise the Sharpe ratio? (T2) a 10 % portfolio volatility target with a 1.5 cap; (T3) a
long/flat trend overlay on the bitcoin leg only, ensemble of 7 declared signals; (T4) the same overlay on bitcoin
alone against bitcoin long (gold_prediction/research/proposals/20260913_m1_portafoglio_premi_vol_target_btc_trend.md:18).

## Pre-registration

Sealed 2026-09-13. Three p-values (`family_fdr_n` 3, proposal line 28). Statistic: Sharpe difference against the
portfolio without the overlay. Effect sought 0.20, minimum detectable effect 0.24, power 65.0 % (lines 31-33).
Daily bars, monthly rebalancing of weights and weekly rebalancing of the overlay, one-day execution delay (line 18).
No parameter chosen on data; first block 2010-06-07 to 2017-12-31 (bitcoin from 2014-09-17), second block
2018-01-01 to 2026-05-31, stability requiring the same sign in both blocks and in at least 60 % of disjoint
two-year windows; holdout from 2026-06-01 (lines 38-40). Null: block permutation of the signal plus paired block
bootstrap, 2 000 draws (lines 71-73). Cost book field `sp500` (line 62); the run used three measured books, MES, MGC and MBT
(gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md:16 (private, not under version control)).

## What was run

Executor run on the daily series; the validator re-implemented the series from raw data with its own code.

## Result

All from gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md:

| test | dSR | p | BH threshold | blocks (first / second) | positive two-year windows | source |
|---|---|---|---|---|---|---|
| T2 vol target | -0.097 | 0.7666 | 0.1000 | +0.057 / -0.203 | 3/6 = 50 % | line 26 |
| T3 trend on BTC leg | +0.081 | 0.1489 | 0.0667 | -0.009 / +0.103 | 3/6 = 50 % | line 27 |
| T4 trend on BTC alone | +0.164 | 0.0190 | 0.0333 | +0.013 / +0.194 | 3/6 = 50 % (< 60 %) | line 28 |

- T2: power recomputed on the real series 41.8 % (52.7 % on the declared 16-year window), below 60 %, so the test
  becomes exploratory; the 90 % bootstrap interval [-0.262; +0.109] excludes the sought +0.20 (line 30).
- T4: Sharpe 0.99 against 0.83 for bitcoin long, drawdown roughly halved (-0.392 against -0.661), but the advantage
  fails in half of the disjoint windows; without a commission artefact the first-block dSR becomes -0.014 (lines 28, 32).
- Local FDR (family of 3, BH 10 %): only T4 survives (line 34).
- Reproduction: six net series within 1.4e-17, 204 numeric leaves within 4.4e-16 (line 20).

## Verdict

INCONCLUSIVE for all three, by the validator agent on 2026-09-13 (gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md:3-4, :10). T4 is described as "a
profitable strategy ... candidate under observation, not a demonstrated edge" (gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md:32). Registry state
`exploratory` (gold_prediction/config/strategies/registry.json#strategies.20260913_m1_portafoglio_premi_vol_target_btc_trend).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Points recorded by the validator:

1. Plan, seal, run mirror and registry edit were not yet committed at validation time (gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md:14).
2. The canary's sensitive side used a daily oracle; a one-bar look-ahead inside the weekly pipeline would have
   given z = +1.45, not visible at threshold 3. Causality of the two-bar shift was verified by the independent
   reconstruction (gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md:38).
3. Attribution and exposure fields in results.json were malformed and recomputed by the validator (gold_prediction/storage/research/20260913_m1_portafoglio_premi_vol_target_btc_trend/VERDICT.md:40).

Bitcoin was later withdrawn from the certified long system (2026-10-09, official IBKR costs); this test predates it.

## What it shows and what it does not

- Shows: on 2010-2026 daily data, a portfolio volatility target did not improve the Sharpe ratio (the interval
  excludes the sought effect, but with power below 60 %); a trend overlay on bitcoin improved Sharpe and drawdown in
  aggregate but not consistently across two-year windows.
- Does not show: a confirmed edge for any overlay. "Not detected" is the correct reading for T3 and T4.
