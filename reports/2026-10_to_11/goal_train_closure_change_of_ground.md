---
ledger_campaigns: []
period: 2026-11-13..2026-11-14
instruments: [MNQ, MES, MGC, "micro futures tradable from IB UK (table of alternatives)", "ES (paper-trading plan)"]
verdict: "goal_train: «Esito negativo» [negative outcome], intraday line closed by the author on 2026-11-13; alternatives table: revisore-critico: supports the author's choice only with mandatory corrections (pipeline_pulita/research/alternative_long_short/REVISIONE_REVISORE.md); no run, no seal"
original_report: pipeline_pulita/docs/RAPPORTO_FINALE_GOAL_TRAIN_20261113.md
original_verdict: "inside the report (revisore-critico on Fable 5.2: conforming with mandatory corrections O1-O7, applied); pipeline_pulita/research/alternative_long_short/REVISIONE_REVISORE.md for the table"
sealed_plan: "none (no run; the two plans of the change of ground are unsealed documents)"
---

# goal_train closure and change of ground (2026-11-13..14)

## Question

goal_train was the project's main line from 2026-10-25: a single script that builds an intraday trading system stage by
stage (data, inputs, labels, the "when" model, the "how much" and "direction" models, trade selection, entry and exit,
sizing, adaptivity, final judgement), without look-ahead, for micro futures MNQ, MES, MGC, with a net positive and stable
result after real costs on 10 000-15 000 CHF (`pipeline_pulita/docs/PIANO_PROGETTO.md:54-59`). After the options line
closed, the author's delegation of 2026-11-13 (`pipeline_pulita/docs/DELEGA_CHIUSURA_E_CAMBIO_TERRENO_20261113.md`)
asked for three things: a negative final report of goal_train (what was tried, what remains valid, what is not shown for
lack of power); a plan for paper trading the certified long-per-asset system on ES; and a research phase on direction at
1-60 days on micro futures, widened on 2026-11-14 to a table of at least 20 long/short or non-directional alternatives
from hours to months (`pipeline_pulita/docs/DELEGA_AGGIUNTA_RICERCA_LARGA_LONG_SHORT_20261114.md`). No run, no data,
no purchase.

## What was pre-registered

Nothing new: this is a closure document plus two unsealed plans. The final report only re-reads verdicts already given
by the validator; it recomputed no measure, only hashes, row counts and cumulative N of the ledger
(`RAPPORTO_FINALE_GOAL_TRAIN_20261113.md:7-8`).

## What was done

- **Final report**: written by the agente-archivio on Opus 5.5; reviewed by the revisore-critico on Fable 5.2, effort
  max, "conforming with mandatory corrections O1-O7", applied; none changes the outcome
  (`RAPPORTO_FINALE_GOAL_TRAIN_20261113.md:7-10`).
- **Table of alternatives**: proposer on Opus 5.5, effort high, online research with sources graded as read at source,
  second-hand, from memory, or in-house (`pipeline_pulita/research/alternative_long_short/A_TABELLA.md:3-9`);
  **27 candidates T01-T27** (`A_TABELLA.md:91`, 27 table rows); one pass of the revisore-critico (Fable 5.2, max)
  (`REVISIONE_REVISORE.md:1-4`).
- **Paper-trading plan for ES**: a document only, no code, no connection to the broker
  (`pipeline_pulita/research/paper_long_asset_es/A_PIANO_PAPER_ES.md:1-5`).

## Result

**goal_train** (`RAPPORTO_FINALE_GOAL_TRAIN_20261113.md`, section 1, lines 30-45):

- No intraday trading system was produced. The chain stopped at Stage 6 (trade selection), FALSIFIED on 2026-11-11;
  Stages 7-10 never started; money was never judged on the whole system (lines 30-32).
- goal_train never opened the 2024-2025 exam nor the confirmation files; **the exam is not virgin**: October campaigns
  before goal_train used 2020-01 → 2025-09 as their test (line 33-34; section 5, lines 206-212).
- The "when" C1 predicts a large move within 30 minutes with AUC 0.8642 (NQ), 0.8527 (ES), 0.8387 (GC), mean of the five
  folds 2019-2023, never tested on new data (line 79); beyond time of day it adds 5-13 % on the move of the chosen moments
  (lines 82-84).
- The 30-minute direction exists in the numbers (AUC 0.53-0.56); on the Nasdaq at C1's moments it earns about 0.015 a₁
  per trade (interval −0.12 to +0.15) against a cost of about 0.26 a₁ (a₁ = a volatility unit, atr60/√60) (lines 37-38).
- Four "no"s have enough power: indicators in the "when", trade selection, VIX, and the RVF and V directions on MES; none
  means zero. The rest are "not detected" or "never tried" (lines 43-44; section 4).
- Still valid: the "when" C1, the chain up to Stage 5 reproducible bit for bit, the trial ledger, the infrastructure
  (line 42). Bit-identity is reproducibility, not a margin (line 105).
- The per-stage verdicts (Stage 0 to the options phase) are tabulated with their verdict files in section 2 (lines 51-67).

**Alternatives table** (`A_TABELLA.md`, "In testa", lines 15-31):

- T01, trend on a portfolio of micro futures: **no design reaches 80 % power today**: 81 % only with correlation 0.1,
  about 68 % with 0.2, 59 % with 0.3, 35 % or less if the Sharpe ratio is 0.15 (line 17); at contract-size granularity an
  existing in-house computation gives 2-4 instruments in 2 asset classes at 10 000 USD, and 3 classes only from 50 000 USD
  (line 18).
- T13, Treasury auctions on micro rate futures: new, power 71 % if the per-auction effect is 0.1 standard deviations,
  95 % at 0.15, **effects assumed by the proposer, not from the source**; with the perimeter Holm (N = 125) power 12 %
  (line 19).
- Per the house rules none of the third to fifth ideas can reach a sealed plan (power ≥ 60 % at the family threshold,
  costs from the cost file) (line 20); "do nothing" is the outcome the house rules give by themselves (line 30).
- Crypto discarded (not available to IB UK retail); intraday from prices and options with the "when" closed by the
  author's decision; neither is shown absent (line 23).
- Exam: 1990-2025 is consumed for every underlying of the micros; 2024-2025 intraday on GC, ES, NQ was used as test by
  the October campaigns (line 27).
- The proposer read by mistake a metric of T01's family and some states and metrics of decision rows; this must be
  declared in any plan (line 31).

**Paper-trading plan on ES** (`A_PIANO_PAPER_ES.md:9-20`): run the certified system unchanged in an IBKR paper account
for 6 months; with 10 000-15 000 CHF the system holds **0 MES contracts** almost always, and when it holds one the
exposure exceeds the certified cap, so the plan proposes a virtual capital of 50 000 USD — a test of the machinery, not of
the account. Six months have no power on profitability: about 230 months would be needed (`A_PIANO_PAPER_ES.md:362-366`).
`deployable` stays false.

## Verdict and by whom

- goal_train: **negative outcome**; the intraday line (direction from prices and options) closed and Stages 6-10 closed
  without execution by the author on 2026-11-13 (`RAPPORTO_FINALE_GOAL_TRAIN_20261113.md:45`).
- Alternatives table: revisore-critico on Fable 5.2: "the table supports the author's choice only with mandatory
  corrections" — the catalogue holds (27 rows, 12 required families), the head did not (ranking built on unsupported
  power, in-house documents ignored, three ideas presented as plannable that the house rules do not allow)
  (`REVISIONE_REVISORE.md:6`); corrections applied (`A_TABELLA.md:31`).
- No plan was sealed; the author's later choices are in the micro-portfolio trend gate and order-flow pilot summaries.

## Errata affecting it

- **ERRATA 68** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md:1095-1110`): three transcription errors found while
  writing the final report — the Stage 4 AUCs of GC and NQ swapped in one phase-0 file (correct: NQ 0.8642, GC 0.8387);
  "12 centres" instead of 5 for the Stage 3 sweep in a README; a power figure attributed to the wrong milestone row.
  No effect on numbers or verdicts.
- The final report lists ERRATA 58-67 with their effect on numbers (`RAPPORTO_FINALE_GOAL_TRAIN_20261113.md:238-249`),
  model fallbacks (lines 253-262) and a sealed test that now fails by construction after the ledger grew (lines 264-265).
- The alternatives table used the cost file's reference price (a vendor price after 2024-01-01) to compute costs in bps,
  without printing it; declared as an exception to be ratified (`A_TABELLA.md:10-11`).

## What it does and does not show

- It shows that, within the perimeter tested (MNQ, MES, MGC bars 2019-2023, IB UK retail costs, the GBM-based stages
  built), goal_train did not produce an intraday system, and where it stopped.
- It does not show that intraday trading on these instruments cannot work: several components were not detected for lack
  of power, trade-level order flow was not measured, Stages 7-10 never ran, and money was never judged on a whole system.
- The table of alternatives is a literature and feasibility screen, mostly with assumed effect sizes; it is not evidence
  for or against any of the 27 ideas.
- The 2024-2025 exam period is not virgin and cannot serve as an untouched hold-out for these instruments.
