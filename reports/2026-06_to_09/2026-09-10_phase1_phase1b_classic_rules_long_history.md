---
ledger_campaigns: ["gold_prediction registry · PHASE1", "gold_prediction registry · PHASE1B"]
period: 2026-09-08..2026-09-08
instruments: [GC, GLD, SI, SLV, BTC-USD, CL, USO, 6E, TLT, SPY, RTY, ES, NQ, plus 26 markets in 5 classes (PHASE1B) incl. EFA, EEM, EWJ, EWG, EWU, MDY, IWM]
verdict: "PHASE1: failed (trend gross-exposure test, mean reversion), exploratory / INCONCLUSIVE (net-exposure exploratory metric); PHASE1B: failed (cross-asset trend, currencies, equity mean reversion H3), exploratory / INCONCLUSIVE (discovery-to-OOS decay)"
original_report: gold_prediction/docs/audit/PHASE1_SCREENING_RISULTATI_20260908.md · gold_prediction/docs/audit/PHASE1B_RISULTATI_20260908.md
original_verdict: inside the report
sealed_plan: gold_prediction/docs/PREREG_PHASE1_SCREENING_20260908.md, sha256 44284f7cfd2ad39288965d635477d1cd364fe1bca283be7004f4224a06c1dcd6 (signed 2026-09-07T23:12:38Z) · gold_prediction/docs/PREREG_PHASE1B_TREND_UNIVERSO_LARGO_20260908.md, sha256 fe07a4491c160237b2e08d191964c3ba4565c4d1f5436910d874ac9236e6f10e (signed 2026-09-07T23:26:54Z) (gold_prediction/docs/prereg_seals/phase1_screening__PREREG.sha256, phase1b_trend__PREREG.sha256)
---

# PHASE 1 and 1B — Classic daily rules (trend, breakout, momentum, mean reversion) on long history

## Question
The intraday work had run on 9-13 months of one regime. On 12-33 years of daily bars, do five classic rule
families (moving-average trend, Donchian breakout, time-series momentum, volatility breakout, short-horizon mean
reversion) produce a premium net of retail costs (PHASE 1, gold/silver/bitcoin), and is the trend premium
cross-sectional across asset classes or a fact of a few markets (PHASE 1B)?
(gold_prediction/docs/PREREG_PHASE1_SCREENING_20260908.md:7-30; gold_prediction/docs/audit/PHASE1B_RISULTATI_20260908.md:1)

## Pre-registration
- PHASE 1: 5 primary tests (one per family, portfolio of its variants over the three economic assets), BH 10 % on
  n = 5; null = 21-day block permutation, independent per leg, 1 000 draws, re-selection per draw; 8 gates
  (A-H) including OOS 2018-2026 and a concentration gate F (best 5 % of trades <= 50 % of P&L)
  (gold_prediction/docs/audit/PHASE1_SCREENING_RISULTATI_20260908.md:32-37, :111-113).
- Power declared before the test: the design can falsify Sharpe >= 0.8, Sharpe 0.5 only at the border, and cannot
  falsify Sharpe 0.3; a negative result is to read "no edge >= 0.5 within this perimeter"
  (gold_prediction/docs/PREREG_PHASE1_SCREENING_20260908.md:228-243).
- PHASE 1B (sealed after PHASE 1, before any number on its universe): H1 cross-sectional trend premium; H2
  structure (commodities > 0 and equities <= 0, both with CIs not containing the opposite sign); H3 equity
  short-term mean reversion, tested only on equity indices *not* in the PHASE 1 controls because it was born from
  them; n = 5, BH 10 %; concentration gate re-specified as a null against random rules with the same number of
  trades (gold_prediction/docs/PREREG_PHASE1B_TREND_UNIVERSO_LARGO_20260908.md:38-52, :100-112, :120).

## What was run
PHASE 1: 13 daily series (two independent sources for gold and silver, bitcoin, 8 controls), 19 parameter
variants x 5 families x 13 series x 3 cost levels; a causality canary and an aggregation guard before the numbers
(PHASE1_SCREENING_RISULTATI_20260908.md:29-52). PHASE 1B: 26 admitted markets in 5 classes, up to 33 years
(PHASE1B_RISULTATI_20260908.md:13-15).

## Result
- PHASE 1, primary (excess over buy-and-hold at equal **gross** exposure): the four trend families earn
  (Sharpe 0.53-0.68) but less than staying long; 1/8 gates each; mean reversion 0/8
  (PHASE1_SCREENING_RISULTATI_20260908.md:60-78).
- PHASE 1, exploratory (equal **net** exposure; the plan was ambiguous on gross vs net): trend families +2.56 to
  +3.19 %/year, 7/8 gates, failing only concentration (PHASE1_SCREENING_RISULTATI_20260908.md:91-112); bitcoin is
  about three quarters of the excess (:136-153); on the 8 controls the same families average -0.92 %/year, 2 of 8
  positive (:170-172).
- PHASE 1B: only crypto has a trend excess with CI excluding zero (+6.65 %/year [+3.05, +10.53]); currencies are
  significantly negative (-3.84 %/year [-5.91, -1.68]); H2 not confirmed (commodities -0.25 %)
  (PHASE1B_RISULTATI_20260908.md:23-33). F1 and F2 pass 8/9 gates but the excess decays from +3.23 to +0.45 and from
  +2.71 to +0.48 %/year between discovery and OOS (:45-57). H3 on fresh equity indices: +0.05 %/year
  [-1.80, +1.66] (:97). The re-specified concentration gate passes every family (:74-85).

## Verdict
Written by the research session that ran the screens (no validator agent): PHASE 1 "no family passes all
pre-registered gates", mean reversion KILL within the perimeter (PHASE1_SCREENING_RISULTATI_20260908.md:13-23,
:205-211); PHASE 1B "it is a fact of crypto": no monetisable cross-asset trend premium on these 26 markets
(PHASE1B_RISULTATI_20260908.md:113-130). Registry states: pipeline_pulita/research/ledger.csv:661-667.

## Errata affecting it
- PHASE 1 found its own first round of p-values meaningless (observed and null weighted differently) and did not
  use it (PHASE1_SCREENING_RISULTATI_20260908.md:47-52).
- An independent audit of the screening engine found: costs **copied by hand** into the module, ignoring the
  project's measured cost books, with the commission folded into notional so it does not scale with price (serious;
  results to be re-run); a trade count of 4 112 where the true trades were 51 (descriptive only); a declared bitcoin
  OOS split never read (PHASE1_SCREENING_RISULTATI_20260908.md:255-272). PHASE 1B uses "estimated retail costs"
  (PHASE1B_RISULTATI_20260908.md:109-111). Hand-written costs are what the later cost rule forbids
  (gold_prediction/REGOLA_COSTI.md, point 6); no re-run with COSTI_IBKR.json is recorded for these screens in the
  cost recheck table (quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:56-66).
- The concentration gate of PHASE 1 was mis-specified (absolute threshold for a convex family); the result was left
  as "does not pass" rather than changing the threshold after seeing it (PHASE1_SCREENING_RISULTATI_20260908.md:111-131).
- Erratum 69 (2026-11-15) concerns this campaign's ledger row `phase1_trend_net_exposure_esplorativo`
  (pipeline_pulita/research/ledger.csv:662): its multi-instrument `strumento` field was counted in the NQ perimeter
  of a later plan's cumulative N but not by the ledger builder (1 111 vs 1 109); no effect on this screen's numbers
  (pipeline_pulita/docs/pipeline_pulita/ERRATA.md:1112-1118).
- No other entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns these screens.

## What it shows and what it does not
On daily bars, 1993-2026, the classic trend rules beat their own directional tilt mainly on bitcoin, did not beat a
passive long at equal gross exposure on gold/silver/bitcoin, and did not form a cross-asset premium on 26 markets;
short-term mean reversion lost on gold, silver and bitcoin and did not replicate on fresh equity indices. It does not
show that trend following is absent on wider universes or longer commodity histories; Sharpe ratios of 0.4-0.5 sit
in the zone the plan declared unresolvable, and the costs were not the official IBKR schedule.
