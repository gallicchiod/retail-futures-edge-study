---
ledger_campaigns: ["pipeline_pulita · alta frequenza (ALTA_FREQUENZA, 96 prove)"]
period: 2026-10-15..2026-10-15
instruments: [GC, MGC]
verdict: "0 prove su 96" (0 of 96 trials find a margin); phase 3 not opened
original_report: pipeline_pulita/docs/pipeline_pulita/alta_frequenza/ALTA_FREQUENZA.md
original_verdict: inside the report (also pipeline_pulita/docs/pipeline_pulita/alta_frequenza/RAPPORTO_H1.md, RAPPORTO_H2.md)
sealed_plan: pipeline_pulita/docs/pipeline_pulita/alta_frequenza/PIANO_H.md (commit 2673492f) and prove.json, sha256 381a0fc99a8d654ae5963daaaaa652bc9e0a4da4693e8d21c04d48b71732d86f (pipeline_pulita/research/ledger_riconciliazione.md:456)
---

# High-frequency direction on gold: a 96-trial programme (15 October 2026)

## Question

Can any of four families (convolutional networks, candle patterns, GBM and linear models, microstructure on the free
MGC quotes) bring intraday gold direction above the break-even accuracy after correction for multiple testing, at
what trade frequency and with what power
(`pipeline_pulita/docs/pipeline_pulita/alta_frequenza/ALTA_FREQUENZA.md:3-7`)?

## What was pre-registered

- **N = 96** trials in a single Holm family at alpha 0.05, listed in `prove.json` and verified by the runner at every run
  (`pipeline_pulita/docs/pipeline_pulita/alta_frequenza/PIANO_H.md:15`): B CNN 24, C patterns 20, D GBM and linear 40,
  A microstructure 12; a family E (events in seconds) declared as not executable with 1-minute bars
  (`ALTA_FREQUENZA.md:20-21`).
- Measure: p* = 0.5 + round trip / (2·X_t) with X_t from the detector's predicted median range; label = first barrier
  touched at ±X_t (f = 0.5 and 1); official round trip per signal (`ALTA_FREQUENZA.md:35-37`).
- Criterion "margin found": lower 95 % CI of (accuracy − p*) > 0, Holm, at least 1 signal per day, margin > 0 in both
  halves 2020-22 and 2023-25 (`ALTA_FREQUENZA.md:22-24`); the best trial needs p < 0.0005 after Holm.
- Power declared beforehand: with about 24 000 signals the standard error of accuracy is about 0.35 points
  (`PIANO_H.md:65`). Cells with fewer than 30 assessed signals count as "senza potenza" (without power)
  (`PIANO_H.md:77`).
- Test 2020-01 to 2025-09 (69 months); MGC costs from the official cost file (`ALTA_FREQUENZA.md:13-16`).

## What was run

All 96 trials ran on 15/10 (`ALTA_FREQUENZA.md:21`). The ledger has 96 rows, all with a raw p-value; the Holm-adjusted
p is in `metrics.holm` (`pipeline_pulita/research/ledger_riconciliazione.md:138`). No purchase; only free quotes
already on disk and price quotes for possible future data (`ALTA_FREQUENZA.md:13-16`).

## Result

- **0 trials of 96** find a margin; the smallest p is 0.13 raw, 1.0 after Holm (`ALTA_FREQUENZA.md:3`).
- Obtained direction 48.5-52.5 % against required 51.6-56.1 % (61-73 % at 1-5 minutes); mean margin about −4 points for
  CNN, patterns and GBM, −13 for quotes; lower CI below zero in 95 of 96 trials (`ALTA_FREQUENZA.md:3`).
- Per family (`ALTA_FREQUENZA.md:28-33`): B mean margin −4.3, C −4.0, D −4.0, A −12.8 points; median minimum detectable
  margin 1.1, 1.1, 1.0, 0.8 points.
- The only trial positive on average (GBM on 5-minute candle patterns, 240 minutes, f = 1: 52.5 % against 51.6 %,
  +0.9 [−0.7; 2.5]) is positive in the first half and negative in the second (`ALTA_FREQUENZA.md:3`).
- The CNNs (1D on 60/120 bars, 2D on images, 5 seeds) learn nothing: validation log-loss equal to chance
  (`ALTA_FREQUENZA.md:3`).
- Microstructure on MGC top-of-book quotes: 49.8-51.2 % against 56 % at 15 minutes, 61 % at 5, 73 % at 1; margins −4.9
  to −23.5 points (`pipeline_pulita/docs/pipeline_pulita/alta_frequenza/RAPPORTO_H2.md:9-14`).
- Power: minimum detectable margin 0.6-1.2 points (1.5 at 240 minutes): a one-point margin would have been seen
  (`ALTA_FREQUENZA.md:5`).

## Verdict and by whom

"Nessuna prova trova margine (0 su 96)" (no trial finds a margin), and "la fase 3 non parte" (phase 3, confirmation on
new data, does not start) (`ALTA_FREQUENZA.md:24`, `:7`). Written by the executing session against the sealed
programme; no separate validator verdict; model/role not recorded in the source.

## Errata affecting it

`pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, entry 33 (15/10): count of primitives and seed of the logistic model
in phase 0 and shared code. Not stated to change any result.

## What it does and does not show

With the power declared, it shows that on GC 1-minute bars 2020-2025, at the detector's moments, these 96 price- and
quote-based trials do not reach break-even direction after MGC retail costs; at 1-5 minutes the required accuracy
(61-73 %) rises because the expected move falls under 10 bps while the round trip stays the same [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]
(`ALTA_FREQUENZA.md:5`). It does not measure trade flow (aggressor side), which was the one data source not read; the
report estimates that a year of it would detect a margin of about 2 points against a gap of 5-22
(`ALTA_FREQUENZA.md:7`). The test years include 2024-2025.
