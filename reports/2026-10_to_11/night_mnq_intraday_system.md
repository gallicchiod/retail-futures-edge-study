---
ledger_campaigns: ["pipeline_pulita · notte sistema intraday MNQ 14/11 · PROVA UNICA (1 p) + descrittive"]
period: 2026-11-14..2026-11-14
instruments: [MNQ, MES, MGC]
verdict: "INCONCLUSIVE (validator); answer of the delegation: NO; phase D not run"
original_report: pipeline_pulita/research/notte_sistema_mnq/RAPPORTO_NOTTE.md
original_verdict: pipeline_pulita/research/notte_sistema_mnq/B_validator/VERDICT.md
sealed_plan: "pipeline_pulita/research/notte_sistema_mnq/A_PIANO.md v3, sha256 8b3330a381f32050bdf0dae8f5c66b55a0caed9d3a80752d5aad99fe7c9bbbd6 (seal file pipeline_pulita/docs/prereg_seals/notte_sistema_mnq__A_PIANO.sha256, sealed 2026-11-14T19:04:36Z on Fable 5.2); no amendment"
---

# One night, one test: a complete intraday system on MNQ, yes or no (2026-11-14..15)

## Question

After goal_train closed, the author asked for one more direct question to be answered in a single night
(`pipeline_pulita/docs/DELEGA_NOTTE_SISTEMA_INTRADAY_MNQ_20261114.md`): is there, on the Micro Nasdaq-100 future, an
automatic intraday long/short system that, out of sample 2020-01 → 2023-12, earns after costs, is stable across years
and beats chance? **One test, one p-value**; net after costs as the criterion; cumulative Holm reported as information
only (an explicit waiver by the author). The author wrote in advance that a NO closes, for this project, single-instrument
directional intraday trading on bar data.

## What was pre-registered

Plan v3 (`A_PIANO.md`, opening lines 56-72): drafted by the proposer on Opus 5.5, one pass of the revisore-critico
(Fable 5.2, max) with five mandatory corrections, v3 re-read and sealed by the proposer on Fable 5.2
(`RAPPORTO_NOTTE.md:23-25`, `:121-141`).

- **Basket**: 13 complete strategies (entry, side, exit) and 124 configurations — horizons 60', 120', 240', session close;
  the Stage 4 "when" gate at 20 % or 10 % of moments as a grid point — frozen in `A_STRATEGIE.json` (item 2). Families:
  continuation after a strong move, opening-range breakout, first-half-hour → last-half-hour, opening gap, lead from the
  partner market, session-extreme reversal, triple barrier, GBM, random forest, a small MLP, volatility regimes
  (`RAPPORTO_NOTTE.md:72-84`).
- **Adaptive layer** with no free parameter: at month end, on the previous 12 months, the best configuration of each
  strategy; hold at most the 3 best strategies with net > 0, one micro each; none → flat (item 3; section 3.5).
- **YES only if all four** (section 3.6): C-NETTO net 2020-2023 > 0; C-ANNI ≥ 3 positive years of 4; C-LUNGO beats
  "always long" on the same trades; C-CASO p < 0.05 for both the net S and the drift-free net T.
- **Null**: same moments, trades and durations; the side of each session flipped at random (same sign for every
  configuration in the session) with mirrored outcome; the adaptive layer redone in each replica; R = 49 999 (item 5;
  section 5).
- **Causality**: decision at the close of row t, entry at the next bar's open, stop before target within a bar, flat
  by the end of the continuous trading interval, no overnight position (item 6). The "when" is out of sample fold by fold,
  but its recipe was chosen on the same years: declared (item 7).
- **Costs**: taker, from the single cost file, quotes-based spread with a one-tick floor (item 9).
- **Power** (simulated before the numbers): **below 60 % in every scenario** — 54 % in the best (d = 0.10 in one dense
  strategy), 8 % against d = 0.05; false YES 2 %. The run went ahead by the author's explicit order; a NO is "not
  detected" statistically (item 11; `A0_POTENZA.json`, scenarios `A_fitta_d005` and `B_fitta_d010`, cited in
  `RAPPORTO_NOTTE.md:56-57`).
- **Phase D** written in advance: only after a written YES from the validator, one run on 2024-01 → 2025-09 (a period
  that is not virgin) (item 13).
- Everything else (strategies alone, without the "when", decomposition, MES and MGC replicas) is descriptive (item 10).

## What was run

Executor on Sonnet 5.5 (medium); MNQ 22.7 minutes of wall clock, then MES and MGC 9.6 minutes in parallel; 0 relaunches,
0 failed units (`RAPPORTO_NOTTE.md:32-33`). Cost per round trip measured on the trades [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]
(`B_validator/VERDICT.md`, cost header). No row from 2024-01-01 was read (`RAPPORTO_NOTTE.md:17`).

## Result

All four conditions are false (`B_validator/VERDICT.md`, header table, recomputed by the validator):

| condition | value | source |
|---|---|---|
| C-NETTO | S = −28 028.55 USD over four years, one micro per active strategy | `B_validator/VERDICT.md`, header table |
| C-ANNI | 1 positive year of 4 (2020 −7 697; 2021 +3 144; 2022 −13 410; 2023 −10 066 USD) | same |
| C-LUNGO | −28 028.55 vs. always-long on the same trades S_L = +3 674.76 USD | same |
| C-CASO | p_S = 0.80794, p_T = 0.72582 (R = 49 999) | same |

- 5 183 trades; share of correct sides 50.13 %, below break-even [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (`RAPPORTO_NOTTE.md:43`).
- Maximum drawdown 29 137 USD for one micro per strategy, larger than the whole 10 000-15 000 CHF capital
  (`RAPPORTO_NOTTE.md:50`, from `N_RISULTATI/nsm_aggrega_MNQ/rischio.json`).
- **Descriptive decomposition** (R = 999, read after the numbers): holding the end-2019 choice fixed for 48 months would
  have given +17 785 USD, so the adaptivity costs the most; then the direction (same trades always long +3 675) and the
  "when" (basket without the C1 gate +2 329 USD); the exit weighs little (`RAPPORTO_NOTTE.md:46-47`). Every month the
  three chosen strategies had 12 past months in profit; the next month, on average, they lost (`RAPPORTO_NOTTE.md:45`).
- **Strategies alone** (13 readings, no p, not corrected): the highest net is S06 "strong move in the direction of the
  day's trend", +7 215 USD with 3 positive years of 4; it is **not a candidate** (one row of 13, read after the numbers;
  without the "when" the same strategy loses 14 067 USD) (`RAPPORTO_NOTTE.md:172-176`).
- **Replicas** (descriptive, R = 999): MES −17 859 USD, MGC −11 293 USD; neither is a YES (`RAPPORTO_NOTTE.md:116-117`).
- **Cumulative N for NQ** after the night: 1 334 by the ledger builder's perimeter; the plan, the verdict and the code use
  a perimeter with two more multi-instrument rows and write 1 336 (`RAPPORTO_NOTTE.md:199-201`). The single p
  (0.80794) is far from any Holm threshold either way.

## Verdict and by whom

Validator on **Fable 5.2** (effort high), virgin context, own code: every deciding number reproduced bit for bit
(`B_validator/VERDICT.md`, section 2). Status **INCONCLUSIVE**, not FALSIFIED: FALSIFIED requires sufficient power and the
declared power was 8 % against the target effect; not INVALID: seal, code, costs, canaries, exam and recomputation are in
order, and the sub-60 % power was a written order of the author declared before the numbers (`B_validator/VERDICT.md`,
section 1). Answer of the delegation: **NO**. The validator's sentence: "strategy not profitable in sample, no edge
demonstrated" (`B_validator/VERDICT.md`, header). **Phase D did not run**: the 2024-01 → 2025-09 period stayed closed.
The validator's recomputation chain was redone on 2026-11-15 after touching two lines of its own scripts for the cost
check: outputs byte-identical, verdict unchanged (`RAPPORTO_NOTTE.md:16`).

## Errata affecting it

**ERRATA 69** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md:1112-1130`), three deviations without effect on the test:
(a) NQ cumulative N written with two perimeters (1 336 hand-written in the code vs. 1 334 from the ledger builder);
(b) the "signals without quote" count for S02 and S09 taken after barrier outcomes had already dropped rows (309 446
written vs. 357 093 by the plan; same trades); (c) the run started one commit after the seal commit; that commit only
renamed a tolerance script, wrongly committed by the supervisor, that tripped the cost check; no sealed file changed.
Also recorded: the cumulative-Holm script stops with a TypeError when two rows share the same adjusted p (not used as a
gate); the computer rebooted during the validator's recomputation, possibly because a first version of its script used
25 GB of memory; the validator fixed it and redid the whole recomputation (`RAPPORTO_NOTTE.md:147-168`).

## What it does and does not show

- It shows, as a fact, that this frozen adaptive system on MNQ bars 2020-2023 with IB UK retail costs lost money, had one
  positive year in four and did worse than always-long on the same trades; MES and MGC replicas also lost.
- Statistically it is **not detected**, not disproved: with 8 % power the test cannot exclude a small edge in some
  strategy of the basket (`B_validator/VERDICT.md`, section 1).
- It does not test other instruments, order-flow or tick data, multi-day holding, or the 2024-2025 period.
- By the author's prior written decision, this NO closed single-instrument directional intraday trading on bar data for
  the project; that is a decision, not a statistical result.
