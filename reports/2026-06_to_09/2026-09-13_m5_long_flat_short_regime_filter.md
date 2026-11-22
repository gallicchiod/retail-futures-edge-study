---
ledger_campaigns: ["gold_prediction registry · M5_REGIME_LUNGO_LONG_FLAT_SHORT"]
period: 2026-09-13..2026-09-13
instruments: [BTC (spot proxy, executed as MBT) primary; ES (as MES) and GC (as MGC) exploratory]
verdict: FALSIFIED
original_report: gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md (private, not under version control)
original_verdict: gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md
sealed_plan: gold_prediction/research/proposals/20260913_m5_regime_lungo_long_flat_short.md, sha256 e9040506892615e5a19021476ec48214be0816576348938a574e977b2be868e2 (gold_prediction/docs/prereg_seals/proposal__20260913_m5_regime_lungo_long_flat_short.sha256)
---

# Mandate 5: a three-state long/flat/short regime filter on the long-per-asset baseline

## Question

On top of the certified risk-controlled long baseline (registry entries `long_vol_target_es`, `_gc`, `_btc`), does
a monthly three-state regime filter (long if both 6- and 12-month returns are positive, short if both are
negative, flat if they disagree) improve the Sharpe ratio at identical exposure?

## Pre-registration

Sealed 2026-09-13. One p-value (`family_fdr_n` 1,
gold_prediction/research/proposals/20260913_m5_regime_lungo_long_flat_short.md:26), primary cell on bitcoin.
Statistic: Sharpe difference (dSR) against the certified long baseline (line 17). Effect sought 0.70, minimum
detectable effect 0.86, power 67.5 % (lines 29-31). Daily bars, state computed at the last close of the month and
active from the close of the first trading day of the next month (line 34). Stability blocks: first to 2018-12-31,
second 2019-01-01 to 2024-05-31; holdout from 2024-06-01 (lines 36-38). Null: block permutation of the regime
state, 2 000 draws (lines 59-61). FALSIFIED rule: dSR in the second block <= 0, or p above 0.5 (as applied in
gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md:12 (private, not under version control)).

## What was run

Executor run on daily series of the three assets, with the cost books of the baseline; eight exploratory cells
(per-asset filters on ES and GC, variants with sign of 252-day return, long/flat only, 63/252 consensus, short only).

## Result

All from gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md:

- Primary (BTC): p = 0.1539 (independent seeds 0.1594, 0.1509) (line 12); dSR -0.137 against the baseline
  (Sharpe 0.842 against 0.979) and -0.006 against a long at exposure 1 (line 12).
- Blocks: +0.613 and -0.782, the second block negative; positive two-year windows 0 % (line 12).
- Max drawdown -0.676 against -0.661 for the baseline (line 12).
- Attribution: 110 % of gross P&L from the long state and -10 % from the short state; constant mean exposure
  explains 45.7 % of gross (line 14). Positive months 45.3 % against 53.0 % for the baseline (line 14).
- Exploratory cells: all eight FALSIFIED, best variant long/flat dSR +0.135 with second block -0.343; a
  selection null on the maximum of the four variants gives p = 0.201 (line 16).
- Power recomputed on the actual series: 64.5 % (line 10).

## Verdict

FALSIFIED, by the validator agent on 2026-09-13 (gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md:3-4), after an independent recomputation of the
series with zero difference (gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md:10). The rule is profitable in absolute terms but does not beat its own
exposure benchmark: "no edge demonstrated" (gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md:14). Registry state `failed`
(gold_prediction/config/strategies/registry.json#strategies.20260913_m5_regime_lungo_long_flat_short).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. The validator listed defects that do not change the verdict
(gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md:18):

1. The measurement window included the 252-day warm-up, during which the rule is flat by construction; with the
   correct window the overall dSR falls to -0.304: the warm-up favoured the rule.
2. The MBT cost book applied to 2015-2017 spot prices makes commissions a large share of notional; declared in
   the plan and applied symmetrically.
3. The plan's canary did not exercise the monthly hold (an off-by-one in the monthly shift would have been
   invisible); causality of the monthly hold was verified by independent reconstruction.
4. Two attribution checks failed closed on malformed fields (gold_prediction/storage/research/20260913_m5_regime_lungo_long_flat_short/VERDICT.md:32-33).

Note: bitcoin was later withdrawn from the certified long system (2026-10-09, cost recomputation; see the
long-per-asset summary). This test used the cost books in force on 2026-09-13.

## What it shows and what it does not

- Shows: on daily bitcoin, 2014-2024, a 6/12-month consensus regime filter did not improve the risk-controlled
  long at equal exposure; the short state lost money.
- Does not show: anything about other regime definitions, intraday horizons, or the 2024-2026 holdout (never read).
