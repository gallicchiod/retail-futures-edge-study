---
ledger_campaigns: ["gold_prediction registry · P3", "gold_prediction registry · P7", "gold_prediction registry · P3b", "gold_prediction registry · P3c"]
period: 2026-09-06..2026-09-10
instruments: [ES, NQ, RTY, GC, CL, 6E, SI]
verdict: "failed (all 10 registered variants: P3 3/3, P7 3/3, P3b 3/3, P3c 1/1); later re-read: P3b full-window variant exploratory/INCONCLUSIVE"
original_report: gold_prediction/docs/VERDETTO_P3_MOMENTUM_20260907.md · gold_prediction/docs/VERDETTO_P7_CARRY_20260907.md · gold_prediction/docs/VERDETTO_P3b_CROSS_SECTIONAL_20260907.md · gold_prediction/docs/VERDETTO_P3c_RELATIVE_VALUE_20260907.md
original_verdict: inside the report; re-read in gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md §6
sealed_plan: gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md (v3.1), sha256 cca52f922b193aed670077747a7f0efe121b7499daffde8f77b9fb7ceb88fc22 (gold_prediction/docs/prereg_seals/p3_basket__PREREG_P3.sha256)
---

# Daily futures basket: time-series momentum, carry, cross-sectional momentum, relative value

## Question
Do the slow, documented futures premia — time-series momentum (P3), carry (P7), cross-sectional momentum (P3b)
and pair relative value (P3c) — show up, net of measured micro-future costs, on a small basket of US index,
gold, crude and euro futures with monthly rebalancing? (gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md:14-21)

## Pre-registration
One sealed plan for the four tracks, written before the first number (v1 to v3.1, each version declared).
- Data: Databento GLBX daily continuous contracts; discovery 2011-07 to 2017-12 (6.5 years), out-of-sample
  (OOS) 2018-01 to 2026-05 (8.4 years) (gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md:48-51).
- Engine: decision at the month-end close, execution at the close of the first trading day of the next month;
  1/sigma weights scaled to 10 % ex-ante portfolio volatility; costs per rebalance and per roll
  (gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md:71-83).
- Null: 12-month block permutation of the monthly signal series, independent per instrument, 500 draws,
  re-selection per draw (gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md:88-90); joint permutation for the rank
  strategies so the null stays 2 long / 2 short (same file, §4-bis, lines 135-137).
- Families: 3 p per track, BH 10 % per track; P3c needs a stationarity gate before any p is read
  (gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md:94-99).
- Gates: discovery survivor = p_BH < 0.10 and net Sharpe > 0.3; OOS = net Sharpe > 0.3 with a block-bootstrap
  CI excluding zero, >= 70 % positive rolling 3-year windows, no 3-year window below -0.5, max drawdown <= 25 %,
  costs < 20 % of gross (gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md:107-114).
- Power, written in advance: with 6.5 years, a true Sharpe of 0.5 passes the discovery gate with probability
  about 50 %; a discovery kill is to be read "not distinguishable in this window", not "falsified"
  (gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md:54-62).

## What was run
Three time-series momentum look-backs (1, 3, 12 months), three carry strategies (time-series, cross-sectional,
combination with 12-month momentum), three cross-sectional ranks (1, 3, 12 months), three pairs (GC/SI, ES/NQ,
ES/RTY). Seed 42. Read in the declared order P3, P7, P3b, P3c.

## Result
> Note added on 25/12/2026 (erratum 101). The p-values of the 12-month signals below (P3: 0.393 and 0.519; P3b: 0.539 and
> 0.507) are not valid: the null contained part of the gain. The numbers are kept as reported. The 1 and 3-month versions
> and pure carry are not affected. For the combination of carry and 12-month momentum (P7) the p is not reliable, and the
> "no" stands on its out-of-sample interval, which includes zero. For P3, out of sample the rule does not beat holding long; for the 12-month rank of P3b the
> "no" stands on other evidence that does not use the null.

- **P3 momentum.** No variant survived discovery; 12-month momentum had net Sharpe +0.704 in discovery
  (CI [-0.131, 1.422], p 0.393) and +0.363 OOS (CI [-0.23, 0.726], p 0.519)
  (gold_prediction/docs/VERDETTO_P3_MOMENTUM_20260907.md:28, :42). The 10 best OOS months were 188 % of the
  OOS net P&L (gold_prediction/docs/VERDETTO_P3_MOMENTUM_20260907.md:72). Per asset, 12-month momentum was positive in both windows on
  4 of 6 markets (gold_prediction/docs/VERDETTO_P3_MOMENTUM_20260907.md:49).
- **P7 carry.** Discovery Sharpe +0.674 (TS), +0.953 (CS), +0.836 (combo), falling OOS to +0.063, +0.171, +0.330
  (gold_prediction/docs/VERDETTO_P7_CARRY_20260907.md:26-28, :40-42). The report reads the discovery carry on
  ES/NQ as structural long-equity exposure (long in 0.95 and 0.77 of the months) (gold_prediction/docs/VERDETTO_P7_CARRY_20260907.md:32-34).
- **P3b cross-sectional.** 12-month rank Sharpe +0.936 in discovery and +0.531 OOS; it missed only the CI gate
  OOS (lower bound -0.086), while the joint null had mean +0.97 and +0.53 (p 0.539 and 0.507)
  (gold_prediction/docs/VERDETTO_P3b_CROSS_SECTIONAL_20260907.md:24, :36, :10-14).
- **P3c relative value.** All three pairs failed the stationarity gate (ADF t -2.298, -0.856, -1.563 against
  -2.86); no P&L was read (gold_prediction/docs/VERDETTO_P3c_RELATIVE_VALUE_20260907.md:11, :16-20).

## Verdict
The running session wrote FAIL for every variant (P3, P7, P3b) and FAIL at the gate (P3c), with an independent
re-read of the numbers by a second session; registry state `failed` for the ten variants
(pipeline_pulita/research/ledger.csv:615-624). An adversarial read-only audit of 2026-09-08 re-read the
programme and concluded **INSUFFICIENT EVIDENCE** for P3 and P7, "perimeter does not contain the hypothesis"
for P3b, and **NOT EXECUTED** for P3c (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:41, :564-571).
Its main points: the null preserves the realised share of long months per instrument (an "oracle" of the
static book) (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:426-439); the OOS test had 17.8 % power at the observed Sharpe and a
minimum detectable Sharpe of 0.951 (:458-462); on the full 15.4-year window, which the plan reported only as
descriptive, P3_TS_L12 and P3b_CS_L12 pass all six pre-registered OOS gates (:491-493). This produced a
separate registry entry, `p3_p3b_finestra_intera_non_esclusi`, state exploratory / INCONCLUSIVE
(pipeline_pulita/research/ledger.csv:690).

## Errata affecting it
- Costs: the plan used measured micro books plus 0.47 USD per side (gold_prediction/docs/PREREG_P3_MOMENTUM_PANIERE_20260906.md:80-82),
  i.e. not the official IBKR schedule; the cost recheck of 2026-10-09 classes the August-September studies
  using the 0.47 USD book as "unchanged by construction" (higher official cost can only worsen a non-pass)
  (quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:66). The audit adds that the 2024-2026 books were applied
  from 2011, when the micros did not exist, so historical costs are understated (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:554-562).
- Erratum 69 (2026-11-15) concerns the ledger row `p3_p3b_finestra_intera_non_esclusi`
  (pipeline_pulita/research/ledger.csv:690): its multi-instrument `strumento` field was counted in the NQ perimeter of
  a later plan's cumulative N but not by the ledger builder; no effect on this programme's numbers
  (pipeline_pulita/docs/pipeline_pulita/ERRATA.md:1112-1118). Erratum 101 (25/12/2026) concerns the p-values of the 12-month signals (note under "Result").

## What it shows and what it does not
It shows that on 5-6 futures, 2011-2026, none of the four premia met the sealed gates, and that the gates
themselves were not satisfiable at the effect size the plan expected (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:469-482).
It does not show that momentum or carry are absent: the result is "not detected" under low power, and two
candidates (12-month TS momentum and 12-month cross-sectional rank) were not excluded on the full window.
P3c was never tested economically. The cross-sectional rank on 5-6 instruments of different asset classes is
not the setting of the literature (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:538-552).
