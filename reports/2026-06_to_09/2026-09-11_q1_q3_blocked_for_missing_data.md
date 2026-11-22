---
ledger_campaigns: ["gold_prediction registry · Q1_MOMENTUM_CS_USEQ", "gold_prediction registry · Q2_MULTIFACTOR_USEQ", "gold_prediction registry · Q3_FUTURES_CLASS_RANK"]
period: 2026-09-11..2026-09-11
instruments: [US common stocks (Q1, Q2), 28-32 futures roots in 5 classes plus 4 equity indices (Q3)]
verdict: research (BLOCKED, never executed; no validator verdict)
original_report: gold_prediction/storage/research/20260911_q1_momentum_cs_us_equities/BLOCKED.md (private, not under version control); gold_prediction/storage/research/20260911_q2_multifactor_us_equities/BLOCKED.md (private, not under version control); gold_prediction/storage/research/20260911_q3_futures_class_rank/BLOCKED.md (private, not under version control)
original_verdict: inside the report (BLOCKED.md of each run)
sealed_plan: gold_prediction/research/proposals/20260911_q1_momentum_cs_us_equities.md, sha256 04474bb1cbb04eafba3f2f8a42005519f25ac9041ee08f63e497be56da84877f; gold_prediction/research/proposals/20260911_q2_multifactor_us_equities.md, sha256 582eacbbd92217326a2562ef97eb31c6653f4c410b10e938ae5a60988874e3e0; gold_prediction/research/proposals/20260911_q3_futures_class_rank.md, sha256 fb2de327b5583f5a79848fa2426479e76bf592a974c0567e36b547e2ac413cf0 (seal files in gold_prediction/docs/prereg_seals/)
---

# Q1-Q3: three classic risk-premium books that never ran for lack of data

## Question

"Mandate 1" of the three-role system asked whether well-documented premia could be harvested by a retail
account: (Q1) 12-1 cross-sectional momentum on US stocks, decile long-short; (Q2) a composite of value,
profitability, 12-1 momentum and low beta on US stocks; (Q3) 12-1 momentum and slope carry ranked within
asset class on a broad futures universe.

## Pre-registration

All three sealed on 2026-09-11 (seal files above), monthly rebalancing with execution at the close of the first
trading day of the next month, null by random-key ranks within date (within class and date for Q3), 2 000 draws:

| plan | family_fdr_n | primary statistic | effect sought / MDE80 / power | windows | source |
|---|---|---|---|---|---|
| Q1 | 2 | net annualised Sharpe of equal-weight decile 10 minus decile 1 | 0.50 / 0.498 / 80.3 % | discovery 1999-02 to 2010-12, OOS 2011-01 to 2023-12, holdout from 2024-01-01 | gold_prediction/research/proposals/20260911_q1_momentum_cs_us_equities.md:14-26, :35-37, :43 |
| Q2 | 3 | net Sharpe of the four-factor composite long-short, equal weight | 0.60 / 0.536 / 87.7 % | same as Q1 | gold_prediction/research/proposals/20260911_q2_multifactor_us_equities.md:14-26, :35-37, :43 |
| Q3 | 4 | net Sharpe of within-class momentum (32 roots) and of within-class carry (28 roots), two primaries | 0.50 / 0.496 / 80.6 % | discovery 1992-02 to 2012-12, OOS 2013-01 to 2023-12, holdout from 2024-01-01 | gold_prediction/research/proposals/20260911_q3_futures_class_rank.md:14-26, :36-38, :44-45 |

Costs were "declared" retail books (`us_equities_retail_declared`, `futures_25_30_retail_declared`), not
measured ones, with a fail-closed policy (Q1 proposal line 32; Q3 proposal line 33).

## What was run

Nothing. Each executor run stopped at its first action.

## Result

No number was produced.

- Q1: the survivorship-free daily US equities dataset was not in house and the cost book was not measured;
  fail closed (gold_prediction/storage/research/20260911_q1_momentum_cs_us_equities/BLOCKED.md:4 (private, not under version control)).
- Q2: same missing dataset and cost book; in addition the plan's own kill prevented Q2 from starting while
  Q1 was blocked for data (gold_prediction/storage/research/20260911_q2_multifactor_us_equities/BLOCKED.md:4 (private, not under version control)).
- Q3: individual front/next futures contracts with open interest per contract, 25-30 roots, were not in house
  and the cost book was not measured (gold_prediction/storage/research/20260911_q3_futures_class_rank/BLOCKED.md:4 (private, not under version control), :12).

Each BLOCKED file lists candidate commercial data vendors with a cost estimate and leaves the purchase decision
to the author (Q1 BLOCKED.md:50). No purchase followed in the registry: all three remain
`status: research`, `pipeline_state: blocked`, verdict null
(gold_prediction/config/strategies/registry.json#strategies.20260911_q1_momentum_cs_us_equities, and the Q2/Q3 entries).

## Verdict

No verdict: the validator had nothing to validate. The ledger rows record the registry state
(pipeline_pulita/research/ledger.csv, campaigns above, column `metrica`).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. One inconsistency noted while summarising: the Q3 BLOCKED
file says the history needed starts in 2000-01 with "discovery 2000-2012" (Q3 BLOCKED.md:12), while the sealed
plan declares discovery from 1992-02 (Q3 proposal line 24). Not resolved in the sources.

## What it shows and what it does not

- It shows the fail-closed rule working: no proxy data and no hand-written costs were substituted.
- It says nothing about these premia: they were not tested in this project.
