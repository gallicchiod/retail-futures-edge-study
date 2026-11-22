---
ledger_campaigns: ["gold_prediction registry · P1"]
period: 2026-09-05..2026-09-10
instruments: [MGC, MES]
verdict: "failed / FALSIFIED (LSTM overlay); exploratory / INCONCLUSIVE (own edge of the six base strategies)"
original_report: gold_prediction/docs/VERDETTO_P1_TOURNAMENT_20260905.md
original_verdict: inside the report; re-read in gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md §8 and gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md (test T7)
sealed_plan: gold_prediction/docs/PREREG_P1_TOURNAMENT_20260905.md, sha256 29a6968089ff51d0c475f2ed907dbf93c8e492586a20f0068e2d70a29d1c47d8 (gold_prediction/docs/prereg_seals/p1_tournament__PREREG_P1.sha256)
---

# P1 — Edge-discovery tournament: the LSTM "when" score as a filter on six simple strategies

## Question
Does the LSTM timing head (`lstm_pivot_prob`) have value as a filter on strategies that do not use it to enter?
If an LSTM filter improves a base strategy more than a random filter with the same monthly skip frequency, the
model is a reusable regime detector; otherwise it is archived
(gold_prediction/docs/PREREG_P1_TOURNAMENT_20260905.md:6-11).

## Pre-registration
- Six fixed base strategies with no free parameters (opening-range breakout, VWAP mean reversion, overnight long,
  ATR breakout, intraday momentum, intraday long) on MGC and MES; two filters on MGC only: F_skip (skip the entry
  when the score is above the causal within-month 80th percentile) and F_only (enter only then)
  (gold_prediction/docs/PREREG_P1_TOURNAMENT_20260905.md:43-74).
- Matched null for family A: 500 draws, each removing at random, month by month, the same number of trades the
  filter removes; re-selection per draw (gold_prediction/docs/PREREG_P1_TOURNAMENT_20260905.md:82-85).
- Family A (overlay): 6 x 2 = 12 p, BH 10 %; survival needs p_BH < 0.10, delta Sharpe > 0 and delta P&L > 0.
  Family B (own edge of the bases): 6 x 2 instruments = 12 p, day-level sign-flip null, BH 10 %
  (gold_prediction/docs/PREREG_P1_TOURNAMENT_20260905.md:87-93).
- Kill: no family-A survivor, the LSTM is archived (gold_prediction/docs/PREREG_P1_TOURNAMENT_20260905.md:95-98). Holdout from
  2026-06 sealed.
- Power was not computed in the plan.

## What was run
Family A on MGC, 202505-202605 (279 trading days); family B on MGC and MES, 2024-04-15 to 2026-05-31
(26 months). Fill at the next bar's open; measured cost books (gold_prediction/docs/VERDETTO_P1_TOURNAMENT_20260905.md:18, :45).

## Result
- Family A: 0 of 12 pairs survived BH; the lowest p was 0.092 (intraday long, F_skip) against a BH threshold of
  0.0083 for the smallest p (gold_prediction/docs/VERDETTO_P1_TOURNAMENT_20260905.md:32-37).
- The F_skip rate was 62 % on the opening-range strategy and 46 % on the 09:30 ET entry instead of the expected
  20 %: the score is high mostly around the US open (gold_prediction/docs/VERDETTO_P1_TOURNAMENT_20260905.md:39-43).
- Family B: no base passed BH; the overnight long was the only positive arm on both instruments (MGC +48.62 %,
  p 0.044; MES +18.83 %, p 0.096); the two 1-minute strategies lost mostly to costs (cost share of the loss [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]) (gold_prediction/docs/VERDETTO_P1_TOURNAMENT_20260905.md:51, :57, :62-63). The report attributes the overnight
  gain to the drift of the underlying (MGC overnight takes 0.73 of the drift with 0.72 of the trading hours)
  (same file, :72-74).

## Verdict
The running session wrote KILL of the overlay and archived the LSTM "as engine and as overlay"
(gold_prediction/docs/VERDETTO_P1_TOURNAMENT_20260905.md:11-16, :93). The adversarial audit of 2026-09-08 confirmed **KILL on the
overlay** (max |z| over 12 cells 1.44) and called family B **INSUFFICIENT EVIDENCE** (blind below Sharpe 1.68 on
2.18 years); it also noted that P1 never tested the LSTM as an engine, and that the "score is the clock" claim was
asserted, not measured (measured R² of score on ET minute: 0.16)
(gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:39, :646-682). The LSTM re-validation of 2026-09-10 lists
the overlay as **FALSIFIED** (minimum p 0.0918 against BH 0.00833)
(gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:344). Registry: overlay `failed`, bases
`exploratory` (pipeline_pulita/research/ledger.csv:643-644).

## Errata affecting it
- The 12 family-A cells are 6 hypotheses: F_skip and F_only are the same partition read from two sides (exact
  identity checked on all six bases) (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:655-658).
- Lineage: the roadmap hash recorded with the P1 seal (`ff3d172c…`) no longer matches the file, modified two days
  after the run, so the kill rule stored there cannot be re-verified (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:207-213).
- Costs: 0.47 USD per side book; "unchanged by construction" in the cost recheck of 2026-10-09
  (quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:66).
- The LSTM entry-price look-ahead of 2026-08-31 concerns the LSTM chain's own trades, not this test, where the
  score is read at the close of bar j and the fill is at the next open (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:648-650).
- No entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns this campaign.

## What it shows and what it does not
It shows that the `lstm_pivot_prob` head, thresholded at a causal q80, did not improve any of six simple
strategies on MGC over 13 months beyond a random skip at the same frequency. It does not test the LSTM as a
trading engine (that was closed elsewhere: see the LSTM chain summary), other model heads, or other instruments.
Family B could only detect Sharpe above about 1.7; the VWAP mean-reversion and ATR breakout 1-minute strategies
are well-powered losers (CI of the total entirely below zero) (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:683-684).
