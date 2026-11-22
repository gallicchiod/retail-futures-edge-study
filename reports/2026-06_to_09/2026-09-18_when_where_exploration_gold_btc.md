---
ledger_campaigns: ["gold_prediction registry · STADIO_E_QUANDO_DOVE"]
period: 2026-09-16..2026-09-17
instruments: [MGC, MBT]
verdict: FALSIFIED (gold and bitcoin; registry status failed)
original_report: gold_prediction/docs/research_reports/ESPLORAZIONE_ORO_QUANDO_DOVE_20260916.md; gold_prediction/docs/research_reports/ESPLORAZIONE_BTC_QUANDO_DOVE_20260916.md
original_verdict: gold_prediction/docs/VERDETTO_ESPLORAZIONE_QUANDO_DOVE_ORO_20260916.md; gold_prediction/docs/VERDETTO_ESPLORAZIONE_QUANDO_DOVE_BITCOIN_20260917.md
sealed_plan: design files sealed by hash before measurement -- gold_prediction/research/proposals/esplorazione_oro_quando_dove_DISEGNO.json (sha256 16ce637bc68d82eacc8fdbd2a0ad614686fc7da4065880c36834a7832c7f9dee); gold_prediction/research/proposals/esplorazione_btc_quando_dove_DISEGNO.json (sha256 90ba13ca0139b1f1c8fe142113cb575930ac6a4bb7bedd7152e5b8862dbadc92). Full sha256 computed on the current files; the verdicts quote the prefixes 16ce637b / 90ba13ca.
---

# Exploration "when, where, how much" on gold and bitcoin (Stage E)

## Question

Can a system tell **when** a large move or a reversal will happen in the next 15-240 minutes, **in which direction**,
and **how large**, using the 28 price/volume bar features already on disk? Asked first on micro gold, then replicated
with the same protocol on micro bitcoin (gold_prediction/docs/VERDETTO_ESPLORAZIONE_QUANDO_DOVE_ORO_20260916.md:76-81;
gold_prediction/docs/VERDETTO_ESPLORAZIONE_QUANDO_DOVE_BITCOIN_20260917.md:1-4).

## Pre-registration

Not a sealed prereg of the three-agent system, but a design file with all cells declared and hashed before the first
number: 336 cells per asset (…ORO_20260916.md:4-5; …BITCOIN_20260917.md:5-6).

- E1 (when): gate = GBM on the 28 features must beat `atr_pct_14` by delta-AUC > 0.01 with block-bootstrap 90 % CI > 0.
- E2 (where): conditional direction must beat the cost-implied accuracy acc*(H) with 90 % CI excluding acc*, at least
  300 disjoint observations and at least 8/12 months (gold) or 7/10 months (bitcoin).
- E3 (how much): run only if E2 had candidates (…ORO_20260916.md:17-21; …BITCOIN_20260917.md:18-21).
- Discovery windows: gold 2024-06 to 2025-05 (353 236 one-minute bars), bitcoin 2024-11-01 to 2025-08-31 (292 647
  one-minute bars); out-of-sample and holdout never served (…ORO_20260916.md:5-6; …BITCOIN_20260917.md:6-8).

## What was run

One run per stage, then an adversarial validation by a second agent with its own code (gold: 84 cells x 3 sides
reproduced with 0 discrepancies, E1 GBM reproduced bit for bit in 24/24 pairs; bitcoin: E1 24/24, E2 252 sides with 0
discrepancies, 4 ablations, block null) (…ORO_20260916.md:7-9; …BITCOIN_20260917.md:9-11).

## Result

| stage | gold | bitcoin |
|---|---|---|
| E1 when | passes in letter: delta-AUC +0.05 to +0.09 (24/24); 85 % of it is better-measured volatility; residual beyond volatility +0.010 median at H <= 60 min, nil at 240 | passes in letter: delta-AUC +0.06 to +0.11 (23/24); normalised ATR alone explains 93/98/106/101 % of it; against it the GBM passes 2/24 |
| E2 where | 0 candidates out of 336 cells; 246 readings with n >= 300, 0 with lower CI above acc* | 0 candidates out of 336 cells; 220 readings with n >= 300, 0 with lower CI above acc* |
| E3 how much | not run | not run |

Sources: gold_prediction/docs/VERDETTO_ESPLORAZIONE_QUANDO_DOVE_ORO_20260916.md:19-21;
gold_prediction/docs/VERDETTO_ESPLORAZIONE_QUANDO_DOVE_BITCOIN_20260917.md:19-21.

- Gold acc* on the gated population: 0.536 / 0.526 / 0.519 / 0.512 at 15/30/60/240 min (…ORO_20260916.md:25-27).
- Gold best reading: 30-minute reversal, hit 0.550 with 90 % CI [0.522; 0.573] against acc* 0.526 -- CI includes acc*
  (…ORO_20260916.md:33). A real 15-minute microstructure reversal (hit 0.523, p 0.017) sits 1.3 points below acc*
  (…ORO_20260916.md:35).
- Gold MDE80 on the most powerful cell: hit >= 0.558; at 240 min no cell reaches 300 observations (max 136): direction
  there is **not measured**, not absent (…ORO_20260916.md:47-51).
- Bitcoin round-trip cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]; acc* 0.546 / 0.533 / 0.524 / 0.513; power at the Stage C effect 99 % /
  65 % / 28 % / 9 % at 15/30/60/240 min (…BITCOIN_20260917.md:25-28).
- Bitcoin: one reading with positive direct net per trade (60-minute reversal) against about 11 expected under H0,
  42 % of the net from one month, power 28 % -- declared "not evidence" (…BITCOIN_20260917.md:35).
- The LSTM probability output, checked descriptively, sat below normalised volatility in 6/6 (gold, 15 and 30 min)
  and 23/24 (bitcoin) comparisons; the validation vetoed any future prereg built on it (…ORO_20260916.md:42-43;
  …BITCOIN_20260917.md:42-43).
- Project count after both assets: 672 E2 cells, 0 candidates (as a count, not a joint inference) (…BITCOIN_20260917.md:51-52).

## Verdict

Discovery spent on both assets; the follow-up Stage C (mandate 7) does not start. Verdict written by the session
coordinator and confirmed by the adversarial validation agent; registry status `failed`, verdict FALSIFIED for
`esplorazione_oro_quando_dove_20260916` and `esplorazione_btc_quando_dove_20260916`
(gold_prediction/config/strategies/registry.json; ledger rows dated 2026-09-18).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Defects listed in the verdicts themselves:
- acc* was first computed on all bars instead of the gated population; corrected in validation, outcome unchanged
  (…ORO_20260916.md:25-27, :70-71).
- A cosmetic overwrite of a count field in `stage_e2.py`; E2 null i.i.d. rather than block (minor) (…ORO_20260916.md:72-73).
- **Roll junctions**: the continuous bitcoin series cancelled the move over roll weekends (10 junctions in the
  discovery; served levels a multiplicative factor away from the front contract; round-trip cost underestimated by
  2.3 % on average). Effect on Stage E: at most 10 observations per horizon, ablation without effect; the defect
  constrains any later measure holding across rolls, and the 5 gold junctions had not been examined
  (…BITCOIN_20260917.md:62-66).
- Degenerate permutation null (p = 1) on one-sided cells; report count corrected from 33 to 31 (…BITCOIN_20260917.md:69-71).

## What it shows and what it does not

- Shows: on MGC and MBT, with 28 bar features and an energy gate, conditional direction at 15-60 minutes (bitcoin:
  15-30 minutes with full power) was not detected above the measured execution cost; the "when" is volatility (and
  largely the clock), the "how much" is sigma.
- Does not show: direction at 240 minutes (not measured), at 60 minutes on bitcoin (power 28 %), information outside
  the 28 features, or other instruments (…ORO_20260916.md:62-66; …BITCOIN_20260917.md:55-58).
