---
ledger_campaigns: ["gold_prediction registry · M3_RITORNO_MEDIA_INTRADAY", "gold_prediction registry · M3_RANGE_CALENDARIO_ROLL", "gold_prediction registry · M3_LOTTO2_CANALE_MOMENTUM"]
period: 2026-09-12..2026-09-13
instruments: [MGC, SIL, MBT]
verdict: FALSIFIED (all three pre-registrations; 0 of 30 primary p-values survive BH)
original_report: gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md
original_verdict: gold_prediction/storage/research/20260912_m3_lotto1_ritorno_media_intraday/VERDICT.md (private, not under version control); gold_prediction/storage/research/20260912_m3_lotto1_range_calendario_roll/VERDICT.md (private, not under version control); gold_prediction/storage/research/20260913_m3_lotto2_c_canale_momentum/VERDICT.md (private, not under version control)
sealed_plan: gold_prediction/research/proposals/20260912_m3_lotto1_ritorno_media_intraday.md, sha256 1a876098bc634d48c2b7a0e31c1877093c6b72a67568beec1295296838673295; gold_prediction/research/proposals/20260912_m3_lotto1_range_calendario_roll.md, sha256 8757e940e53a2c91a4c7193c9bb63fd527cd01b2ef8347015c5a8d839a96be6c; gold_prediction/research/proposals/20260913_m3_lotto2_c_canale_momentum.md, sha256 b24c0eb0693a8f64b177ca25bb1978a0b088c9b5044358356051ded76cd64482 (seal files in gold_prediction/docs/prereg_seals/)
---

# The rule factory ("mandate 3"): many simple public trading rules on micro gold, silver and bitcoin

## Question

After the LSTM direction branch was closed, the author re-ordered the work: first clean datasets, then
many small, independent, public trading rules tested in parallel on the assets already in house, checking from
the start whether each one is cashable after costs (gold_prediction/docs/DELEGA_DATASET_E_FABBRICA_REGOLE_20260912.md:6-8).
The question per rule: with one parameter set fixed in advance from public convention, does the rule beat, after
measured costs, a random entry with the same frequency, holding period and long/short mix?

Gate 1 of the delegation: a first batch of 60 rules in the false-discovery family; zero survivors means a written
verdict and an assessment of "phase 2" (more markets), not more attempts on the same three assets
(gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:5-6).

## Pre-registration

Phase A first certified the datasets (silver: a 2024-10 to 2025-06 head of mostly zero-volume bars excluded;
bitcoin: only the pre-2026-06 five-day-week regime used for screening)
(gold_prediction/docs/DELEGA_DATASET_E_FABBRICA_REGOLE_20260912.md:13-17; gold_prediction/docs/DATASET_PULITI_CERTIFICATO.md:50-52, :93).
Three plans were sealed, each with "no discovery: no parameter chosen on data", the whole certified window as
test (MGC 2024-06-01 to 2026-05-31, SIL 2025-09-01 to 2026-05-31, MBT 2024-11-01 to 2026-05-31), holdout from
2026-06-01, decision at the close of bar t and fill at the open of bar t+1, time-stop exit, non-overlapping
trades, matched null with 2 000 draws (gold_prediction/research/proposals/20260912_m3_lotto1_ritorno_media_intraday.md:54-58, :90-92).
Only cells with power >= 60 % at the strictest threshold of the family entered the FDR family as primaries; the
rest were exploratory (gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:28-31).

| plan | rules | cells (primary / exploratory) | family_fdr_n | effect sought / MDE80 / power | source |
|---|---|---|---|---|---|
| A, intraday mean reversion | Bollinger 20/2 fade, return to volume-profile point of control, RSI 14 30/70 fade, session-VWAP 2-sigma fade; 5m-1h | 36 (16 / 20) | 16 | 0.00045 / 0.000449 / 80.2 % | proposal A lines 15, 46-51; gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:14 |
| B, range, calendar, roll | close position in 20-bar range (follow), Bollinger fade 4h/1d, POC at 1d, short front into roll, month-turn long; 5m-1w | 27 (3 / 24) | 3 | 0.00045 / 0.000375 / 94.0 % | proposal B lines 15, 48-53; gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:15 |
| C, intraday trend | Donchian 20 breakout, fixed-window momentum with vol-targeting; 5m-30m | 18 (11 / 7) | 11 | 0.00045 / 0.000494 / 70.09 % | proposal C lines 17, 50-55; gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:71 |

(proposal A/B/C = gold_prediction/research/proposals/20260912_m3_lotto1_ritorno_media_intraday.md,
20260912_m3_lotto1_range_calendario_roll.md, 20260913_m3_lotto2_c_canale_momentum.md)

## What was run

Each plan was executed by the executor agent and judged by the validator agent in a fresh context, with its own
re-implementation of signals, execution, costs, null and canary (no import of the project's rule engine).
Batch 1 (A and B) on 2026-09-12, batch 2 (C) on 2026-09-13.

## Result

- A: none of the 16 primary p-values passes local BH at q = 0.10 (rank-1 threshold 0.00625; minimum observed p
  0.070, median 0.80); all 16 primaries have negative mean net return per trade, from -0.0075 % to -0.0478 %;
  5 of 16 have positive gross mean, all below the round-trip cost; stability (share of positive disjoint 7-day
  windows) 6 % to 46 % against a 70 % criterion (gold_prediction/storage/research/20260912_m3_lotto1_ritorno_media_intraday/VERDICT.md:10 (private, not under version control)).
- B: p-values of the 3 primaries 0.757 (gold), 0.1435 (silver), 0.622 (bitcoin) against a rank-1 threshold of
  0.0333; mean net per trade -0.0099 %, -0.0086 %, -0.0332 %; stability 27 % / 38 % / 22 %
  (gold_prediction/storage/research/20260912_m3_lotto1_range_calendario_roll/VERDICT.md:10 (private, not under version control)).
- C: 0 of 11 primaries survive local BH; kill no. 8 of the plan fires: intraday trend on MGC, SIL and MBT at
  5/15/30 minutes closed on this perimeter (gold_prediction/storage/research/20260913_m3_lotto2_c_canale_momentum/VERDICT.md:10-11 (private, not under version control);
  gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:79-81). For vol-targeted momentum, seven of nine cells have
  positive gross and eight of nine negative net: cumulative cost is 1.0 to 3.3 times cumulative gross
  (gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:85-90).
- Across the mandate: 30 primary p-values cumulated, zero survivors (gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:79, :167).
- Reproduction: 34 of 36 cells of A bit-identical, the two others are one-ulp ties on a Bollinger band
  (gold_prediction/storage/research/20260912_m3_lotto1_ritorno_media_intraday/VERDICT.md:16-18); 25 of 27 for B, the two others are the weekly cells (gold_prediction/storage/research/20260912_m3_lotto1_range_calendario_roll/VERDICT.md:16-18); 18 of 18 for C,
  maximum aggregate gap 2.22e-12 (gold_prediction/storage/research/20260913_m3_lotto2_c_canale_momentum/VERDICT.md:24-33).
- The one exploratory cell that met the declared economics, `rng_follow_gold_1h` (power 24 % at sealing):
  989 disjoint trades, net +0.035 % per trade, p 0.011 on the matched null, stability 57 % < 70 %; about 3 230
  disjoint trades, roughly 78 months of 1-hour gold, would be needed against 24 served
  (gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:34-38). It stayed a "candidate under observation", never
  promoted (gold_prediction/docs/DELEGA_FABBRICA_REGOLE_LOTTO2_20260912.md:21, :30).

## Verdict

FALSIFIED for all three, issued by the validator agent (A and B on 2026-09-12, C on 2026-09-13)
(gold_prediction/storage/research/20260912_m3_lotto1_ritorno_media_intraday/VERDICT.md:3-4; gold_prediction/storage/research/20260912_m3_lotto1_range_calendario_roll/VERDICT.md:3-4; gold_prediction/storage/research/20260913_m3_lotto2_c_canale_momentum/VERDICT.md:3-4). Registry state `failed` for every primary
(gold_prediction/config/strategies/registry.json#strategies.20260912_m3_lotto1_ritorno_media_intraday and the
two other entries). Gate 1 was never applied at 60: plan D (30 primaries) was validated but not sealed because the
weekly budget of 30 p-values was used up, plan E was queued and plan F (macro events) could not be sealed because
no cell reached 60 % power (gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:103-107, :141-153, :166-168). No run
of D, E or F exists in the registry.

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Defects found by the validator and recorded in the sources:

1. Daily bars were UTC bins anchored at 22:00, but Globex opens at 17:00 Chicago time; every summer Sunday
   produced a one-minute "daily" bar (69 of 584 daily gold bars, 11.8 %); pandas ignored the offset on weekly
   bins. Not look-ahead; the 15 daily/weekly cells (all exploratory) did not measure sessions. Fixed in the bar
   builder; batch-1 runs were not re-run and remain the record (gold_prediction/storage/research/20260912_m3_lotto1_range_calendario_roll/VERDICT.md, "Fedeltà delle barre";
   gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:40-46).
2. The run-level attribution check passed "on empty": the runner wrote an empty attribution, and the per-cell
   denominator made the 25 % cap unreachable. Recomputed correctly, two silver primaries of A exceeded 25 %
   (gold_prediction/storage/research/20260912_m3_lotto1_ritorno_media_intraday/VERDICT.md, "Attribuzione"); in C one primary did (35.01 %), and the validation script was made to fail
   closed on an empty field (gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:92-101).
3. In A, one primary had real power 56 % at the plan's declared alpha and was re-classed exploratory; BH unchanged
   (0 of 15) (gold_prediction/storage/research/20260912_m3_lotto1_ritorno_media_intraday/VERDICT.md, "Potenza").
4. The bitcoin roll cell of B was INVALID under its own kill (roll windows anchored outside the served series) and
   its p does not measure the declared hypothesis (gold_prediction/storage/research/20260912_m3_lotto1_range_calendario_roll/VERDICT.md, "Finestre di roll").
5. The manifest's git head did not identify the code that ran (uncommitted working tree); results were still
   reproduced from the plan alone (A and gold_prediction/storage/research/20260912_m3_lotto1_range_calendario_roll/VERDICT.md, "Seed e versioni").

## What it shows and what it does not

- Shows: on MGC, SIL and MBT, over the certified 2024-2026 windows, with one public parameter set each and IBKR
  measured costs, none of 30 powered mean-reversion, range and intraday-trend rules beat a random entry; where a
  gross premium existed (vol-targeted momentum) rebalancing costs consumed it.
- Does not show: anything about other parameterisations, other markets, or longer histories; the daily and weekly
  cells were exploratory and partly mis-built; plans D, E, F were never run. Silver had only 9 months (declared
  reduced power).
- Method value: in three batches the separate validator role found three checks that "passed on empty"
  (gold_prediction/docs/VERDETTO_FABBRICA_REGOLE.md:100-101).
