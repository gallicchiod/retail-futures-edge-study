---
ledger_campaigns: ["gold_prediction registry · P2"]
period: 2026-09-05..2026-09-08
instruments: [MGC, MES, MNQ, GLD, SPY]
verdict: "failed (overnight drift MES/MGC; gap continuation MGC, FALSIFIED after retest); exploratory (MNQ leg blocked by data)"
original_report: gold_prediction/docs/VERDETTO_P2_OVERNIGHT_GAP_20260905.md
original_verdict: inside the report; re-read in gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md §7; retest in gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md §3.1-3.2
sealed_plan: gold_prediction/docs/PREREG_P2_OVERNIGHT_GAP_20260905.md, sha256 7832553c684a04f7c17033edca3161dbded50ead5ad4f9e4211af8a70b1da810 (gold_prediction/docs/prereg_seals/p2_overnight__PREREG_P2.sha256)
---

# P2 — Overnight return and opening-gap rules on micro futures

## Question
Is there an overnight or opening-gap edge on MES, MGC (and MNQ) that exceeds the drift of the underlying and
survives a 12-month out-of-sample read? One trade per day, so costs are small
(gold_prediction/docs/PREREG_P2_OVERNIGHT_GAP_20260905.md:9-13).

## Pre-registration
- Data and execution as in the P1 tournament: stitched IBKR 1-minute series, New York clock, decision at the
  close of bar j and fill at the open of the next traded bar, measured per-side cost books
  (gold_prediction/docs/PREREG_P2_OVERNIGHT_GAP_20260905.md:15-19).
- Windows: discovery 2024-04-15 to 2025-05-31, OOS 2025-06-01 to 2026-05-31, holdout from 2026-06-01 sealed;
  limited power declared (~285 discovery days) (gold_prediction/docs/PREREG_P2_OVERNIGHT_GAP_20260905.md:21-28).
- Six fixed rules (C0 overnight excess over the drift share, C1-C2 conditional overnight, C3 gap continuation
  with two one-sided p, C4-C5 conditional continuation), sign-flip or random-day nulls with 500 draws
  (gold_prediction/docs/PREREG_P2_OVERNIGHT_GAP_20260905.md:40-50).
- Family: 7 p per instrument x 3 = 21; interim BH 10 % on 14 (MES + MGC)
  (gold_prediction/docs/PREREG_P2_OVERNIGHT_GAP_20260905.md:51-53).
- Kill: a discovery survivor must be confirmed OOS with net P&L > 0 and p < 0.10; "OOS <= null" kills it
  (gold_prediction/docs/PREREG_P2_OVERNIGHT_GAP_20260905.md:57-62).

## What was run
Discovery on MGC and MES (14 p), one OOS read for the single survivor. The MNQ leg could not be run as
registered: IBKR no longer served definitions of contracts expired more than about a year earlier, so the MNQ
discovery window was empty; MNQ was read only as an exploratory pass without p in the family
(gold_prediction/docs/VERDETTO_P2_OVERNIGHT_GAP_20260905.md:63-94).

## Result
- Discovery: only MGC C3 (gap continuation) passed BH: +26.97 % over 272 days, p 0.004
  (gold_prediction/docs/VERDETTO_P2_OVERNIGHT_GAP_20260905.md:23). No overnight excess over the drift on either instrument
  (MGC C0 p 0.279; MES C0 p 0.595) (same file, :20, :27).
- OOS: MGC C3 +14.73 % over 248 days, p 0.148 against the 0.10 threshold: not confirmed
  (gold_prediction/docs/VERDETTO_P2_OVERNIGHT_GAP_20260905.md:44).
- Retest on long session-aligned history (2026-09-08), rules, nulls and BH unchanged, ETF used as the series on
  the same underlying (declared deviation): on GLD over 21.8 years gap continuation gave -32.90, p 0.7226; gap fill
  on SPY over 33.6 years had p 0.0020 (the only BH survivor) but lost money after a 0.02 % round-trip cost (net
  -89.09) (gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:164-190). A first retest attempt on
  Databento daily GLBX bars was discarded by its author because those bars are UTC days, not sessions, so the
  overnight/intraday split is not expressible on them (PIPELINE_AND_W_AUDIT.md:150-162).

## Verdict
The running session wrote KILL on MES and MGC (gold_prediction/docs/VERDETTO_P2_OVERNIGHT_GAP_20260905.md:10-14). The adversarial
audit of 2026-09-08 re-read it as **RETEST** for MGC gap continuation: the OOS replication had about 55 % power
at the pooled estimate, and the pooled Sharpe 1.71 (CI [+0.34, +3.08], p 0.00709) would have passed the same BH
threshold (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:592, :601-611, :630-636). The retest then gave
**FALSIFIED**: the discovery finding reverses on 21.8 years (PIPELINE_AND_W_AUDIT.md:616). Registry: overnight
drift `failed`, gap continuation `failed`, MNQ leg `exploratory` (not executed)
(pipeline_pulita/research/ledger.csv:645-647).

## Errata affecting it
- Null construction: the sign-flip also flips the cost, so the null "earns" the spread; corrected, the OOS p
  moves from 0.1477 to 0.1182 — conservative, in favour of the hypothesis (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:617-620).
- The MNQ OOS window was later "burnt" by an exploratory post-verdict read, not declared as a constraint
  (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:622-624).
- Costs: the 0.47 USD per side book, not the official IBKR schedule; reclassified "unchanged by construction"
  by the cost recheck of 2026-10-09 (quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:66).
- No entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns this campaign.

## What it shows and what it does not
On MGC and MES, 2024-2026, no overnight excess over the drift and no conditional gap rule was confirmed; the one
discovery survivor reversed sign on 21.8 years of GLD. It shows that two-year windows gave the gates 4-7 % power
(PIPELINE_AND_W_AUDIT.md:209-224). It does not test the exact futures session on long history (the retest used
ETFs on the same underlying), and MNQ was never tested to a verdict. The SPY gap fill is a real effect worth
less than its cost in that retest, not a strategy.
