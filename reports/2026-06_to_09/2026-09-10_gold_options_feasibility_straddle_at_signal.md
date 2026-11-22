---
ledger_campaigns: ["gold_prediction registry · OPZIONI_ORO"]
period: 2026-09-04..2026-09-05
instruments: [GC options (weekly and monthly OG), GC, MGC]
verdict: "failed / FALSIFIED (bought ATM straddle at the signal; incremental size information vs IV/ATR); exploratory, not executed (selling straddles at events)"
original_report: gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md
original_verdict: inside the report (FDR family file gold_prediction/storage/research/opzioni/fdr_famiglia_24.json (private, not under version control))
sealed_plan: gold_prediction/docs/DELEGA_OPZIONI_ORO_MILESTONE_20260905.md with addenda 1-3; first seal 75a82b6cf143a8ad6baca54eba8ccc6c42b8e8985ab0fba66d022bb5076e0815 (2026-09-05 12:32:57, before any option quote), last pre-result seal f77aa5db6d0a22d826b08a14a8de7dd04c85d0c2209404c4d484b474e510a3cf (addendum 3, before reading M2) (gold_prediction/docs/prereg_seals/opzioni__PREREG_OPZIONI.sha256)
---

# Options feasibility on gold: buying an ATM straddle when the LSTM signal fires

## Question
By early September the gold LSTM signal was known to carry information on *when* a move happens (timing AUC 0.85)
and roughly *how large* it is, but no usable direction (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:10-17).
Information of the form "it will move by X, direction unknown" is volatility information, and the natural vehicle
for it is a straddle. The design note of 2026-09-04 put the real question as: does the move the signal predicts
exceed what implied volatility (IV) is **already** pricing when the signal fires?
(gold_prediction/docs/DESIGN_FEASIBILITY_OPZIONI_ORO_20260904.md:8-21)

## Background: the preliminary test and the prior
Using ATR as a proxy for IV, the ratio of realised to expected move at the model's events was below the ratio on all
bars at every horizon (-8.9 % at 35 minutes, -31.6 % at about one day): the signal fires when volatility is high and
the subsequent move does not exceed what that volatility implies. The prior on options was declared LOW
(DESIGN_FEASIBILITY_OPZIONI_ORO_20260904.md:22-42). Two openings kept the screen alive: (S1) hold the straddle only
35-60 minutes, so theta is small; (S2) buy only where the model's size forecast exceeds what IV prices
(DESIGN_FEASIBILITY_OPZIONI_ORO_20260904.md:44-54; gold_prediction/docs/DELEGA_OPZIONI_ORO_MILESTONE_20260905.md:24-30).

## Pre-registration
Written and hashed before any option quote was downloaded; three addenda, each sealed before the numbers it
concerns (gold_prediction/docs/prereg_seals/opzioni__PREREG_OPZIONI.sha256).
- Events: the causal LSTM event bench, selection 202505-202605 = 2 465 events, holdout 202606-08 = 580 events
  sealed (gold_prediction/docs/DELEGA_OPZIONI_ORO_MILESTONE_20260905.md:39).
- Milestones with gates: M0 data and cost; M1 dataset fidelity (kill if coverage < 80 %); **M2 oracle-first**: the
  straddle at mid (zero spread) must have mean > 0 with a bootstrap CI excluding zero for at least one holding,
  otherwise S1 and S2 are both killed; M3 incremental information (model coefficient > 0 with CI excluding zero
  pooled and in >= 9/13 months, and it must beat the same regression with ATR) and the conditional strategy S2 at
  ask-to-bid prices; M4 optimisation and M5 paper trading only if M3 passes
  (gold_prediction/docs/DELEGA_OPZIONI_ORO_MILESTONE_20260905.md:89-168).
- Null: the same number of straddles at random timestamps matched by IV decile and hour of day, 500 draws,
  re-selection (gold_prediction/docs/DELEGA_OPZIONI_ORO_MILESTONE_20260905.md:80-84).
- FDR family declared up front: S1 x 3 holdings x 2 instruments = 6, S2 x 3 deltas x 3 holdings x 2 = 18, total 24 p,
  BH 10 % (gold_prediction/docs/DELEGA_OPZIONI_ORO_MILESTONE_20260905.md:85-87).
- Holdout to be opened only by a separate validation agent, once, if M3 passed (same file, :144-146).
- No power calculation in the plan.

## What was run
- M0: Databento GLBX.MDP3 option quotes (bbo-1s); Micro Gold options had no book and were excluded; total credits
  about 105 USD (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:23-24).
- M1: 2 465 events and 1 500 matched null instants; 94 466 quotes checked causal (timestamp at or after the
  requested instant) with 0 violations; ATM entry coverage 94.5 %; 152 of 4 387 rows excluded by declared rules
  (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:15-21).
- A defect found by a partial fidelity check before any P&L: the ATM strike had been chosen on the price of the
  project's own futures contract, while weekly GC options often reference the next contract; 425 events and 241 null
  instants were purged and re-downloaded (gold_prediction/docs/DELEGA_OPZIONI_ORO_MILESTONE_20260905.md:236-247).
- M2 and, for completeness, M3. M4 and M5 not run. The holdout was never downloaded
  (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:5-7).

## Result
- Context (T1, n = 2 244): the straddle premium and the entry bid-ask spread were measured on the vendor's option
  quotes (Databento) and are not republished here (the spread, as a share of the premium, was wider at night than in
  US hours); the underlying's median realised move in 35 minutes is 0.148 %, while the
  straddle at mid moves by a median of 1.0 USD/oz, and only 5.6 % of events have an oracle gain above the spread
  (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:26-30).
- **M2 oracle at mid**: no cell with mean > 0 and CI excluding zero; the oracle ranges from -4.08 to +0.43 USD/oz
  across the six cells, and at real ask-to-bid prices every cell loses between -1 155 and -1 577 USD per contract
  (100 oz) (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:34-43). Events minus matched null at 35 minutes: -1.31 USD/oz
  [-3.60, +0.10], i.e. at the signal the straddle earns, if anything, less than at a random time with the same IV
  (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:44-48).
- **M3 incremental information**: the model's size forecast adds information beyond IV (standardised coefficient
  +0.071 [+0.040, +0.101], positive in 10/10 months at 35 minutes) but the ATR comparator gives +0.096: FAIL under
  the pre-registered rule (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:52-58).
- **M3 conditional strategy**: all 18 S2 cells lose (-1 000 to -1 700 USD per contract), selected events do worse
  than the null (z from -0.9 to -3.5); the 6 S1 cells have p = 1.000 and 0/13 positive months; FDR BH 10 % on 24:
  zero survivors, minimum p 0.81 against a threshold of 0.004 (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:60-65).
- Mechanism stated by the report: the value a 1-2 day ATM straddle gains from the signal's move against the cost of
  crossing bid/ask is in ratio 1 : 4 in the best hours; no downstream selection can reverse a vehicle that loses four times
  its gross gain (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:67-74).

## Verdict
KILL of S1 and S2 at the M2 oracle gate, confirmed by M3 with zero FDR survivors on 24 p
(gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:3-7). Written by the research session that ran the milestones; the seal history
shows the verdict hashed at 2026-09-05 19:40:51 after the M2/M3 results (opzioni__PREREG_OPZIONI.sha256). Registry:
straddle bought at the signal `failed`, incremental size vs ATR `failed`, selling straddles at events
`exploratory` (not pre-registered, not read as a result) (pipeline_pulita/research/ledger.csv:671-673;
VERDETTO_OPZIONI_ORO_20260905.md:78-80). The family was not re-read by the 2026-09-08 adversarial audit; the selling
side was taken up the same night in P0 ("last attempts").

## Errata affecting it
- The strike-selection defect above was found and fixed before any P&L was read (gold_prediction/docs/DELEGA_OPZIONI_ORO_MILESTONE_20260905.md:236-247).
- The events come from the causal event bench rebuilt after the LSTM entry-price look-ahead of 2026-08-31 (see the
  LSTM chain summary); option quotes were verified causal per row (gold_prediction/docs/VERDETTO_OPZIONI_ORO_20260905.md:18).
- Option-leg costs are the measured bid/ask, not a cost table; COSTI_IBKR.json did not exist yet, and the cost
  recheck of 2026-10-09 does not list this study.
- No entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns this campaign.

## What it shows and what it does not
On 13 months of the gold LSTM's events (one high-volatility regime), buying a short-dated ATM GC straddle at the
signal does not pay even at zero spread, and loses at real quotes in every cell: the options market already prices
the move the model sees, and at the model's events prices it slightly more. It does not test selling volatility
(see P0), Micro Gold options (no book), strangles or longer holdings (outside the mandate), nor any model other than
this one. A later delegation (2026-09-14) re-examined the magnitude outputs against the straddle cost on the same
option data; it is summarised separately under "gold_prediction registry · EXT_OPZIONI_MAGNITUDO".
