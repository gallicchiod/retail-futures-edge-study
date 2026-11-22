---
ledger_campaigns: ["pipeline_pulita · modulo direzione (MODULO_DIREZIONE, 192 celle)"]
period: 2026-10-14..2026-10-14
instruments: [GC, MGC]
verdict: "0 celle su 192 trovano direzione" (0 of 192 cells find direction); "direzione non trovata con questi dati"
original_report: pipeline_pulita/docs/pipeline_pulita/direzione/MODULO_DIREZIONE.md
original_verdict: inside the report (pipeline_pulita/docs/pipeline_pulita/direzione/RAPPORTO_D3.md)
sealed_plan: pipeline_pulita/docs/pipeline_pulita/direzione/PIANO_DIREZIONE.md (committed before any measurement, commit 0ca8b33a, pipeline_pulita/docs/pipeline_pulita/direzione/MODULO_DIREZIONE.md:13); no seal sha256 recorded
---

# Direction module on the detector's moments (gold, 14 October 2026)

## Question

At the moments the "when" detector flags, is there direction above 51 %, at which horizon and with which of twelve
techniques; does waiting for confirmation help; and how far is it from the break-even accuracy
(`pipeline_pulita/docs/pipeline_pulita/direzione/MODULO_DIREZIONE.md:3-7`)?

## What was pre-registered

- Moments: top decile of the detector's ALL score for target E_h (threshold from validation), minimum distance h:
  24 062 / 13 454 / 7 305 signals at 15/30/60 minutes (`MODULO_DIREZIONE.md:21-23`).
- Direction label A = sign of the move from the open of t+1 to t+h; label B = first touch of ±1 ATR60. On gold at these
  horizons A = B in 97-99.6 % of signals (`MODULO_DIREZIONE.md:24-27`).
- Break-even accuracy a* (X = 1): 59.3 % / 57.0 % / 55.3 % at 15/30/60 minutes (`MODULO_DIREZIONE.md:28`).
- 192 cells = technique-variant × horizon × label, each one a hypothesis
  (`pipeline_pulita/docs/pipeline_pulita/direzione/PIANO_DIREZIONE.md:90-91`). Two Holm families at 0.05: F1 = the 192
  cells against a* (the criterion), F2 = the 192 cells against 50 % (`MODULO_DIREZIONE.md:29-31`).
- Criterion "direction found": lower 95 % CI bound above a*, above a* in at least 4 of 6 years, passes Holm F1, and for
  confirmation techniques a residual move that covers the round trip (`MODULO_DIREZIONE.md:32-33`).
- Test 2020-01 to 2025-09 (69 months, 1 784 days), MGC official costs (`MODULO_DIREZIONE.md:13-15`). No power
  calculation in the plan; CIs give the resolution.

## What was run

Four blocks D1-D4 on 14/10; the trained techniques (GBM direct on 93 inputs or TOP-15, cross-market guide, pivot GBM,
concordance vote) ran 18:47-19:55 (`pipeline_pulita/docs/pipeline_pulita/direzione/RAPPORTO_D3.md:3-8`); the rule-based
techniques (momentum, breakouts, reversal from extremes, VWAP, regime, confirmations) in D2. 192 ledger rows, all with
a p-value (the p against a*, family F1; the p against 50 % is in `metrics.p_vs_50`)
(`pipeline_pulita/research/ledger_riconciliazione.md:135`).

## Result

- The direct GBM finds a weak direction: ALL 51.6 % [51.0; 52.1] at 15 minutes, 51.7 % [50.9; 52.5] at 30, 51.4 %
  [50.2; 52.6] at 60 (label A); above 50 % in 6 of 6 years at 15 and 30 minutes; it passes Holm against 50 % (F2) at 15
  minutes and at 30 for some variants, not at 60 (`RAPPORTO_D3.md:12-16`).
- It stays far from break-even: 0 cells of 192 find direction; 7.6-8.1 points missing at 15 minutes, 5.2-5.8 at 30,
  3.9-5.1 at 60; net −1.8 to −2.1 bps per signal against a round trip [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b], the same as random direction and
  always-long (`RAPPORTO_D3.md:17-18`).
- Cross-market guide (ES/ZN/6E/CL returns): 50.1 / 50.5 / 48.8 %; pivot features: 50.4 / 49.7 / 49.9 %
  (`RAPPORTO_D3.md:19-20`). Concordance adds nothing to the GBM (`RAPPORTO_D3.md:21-24`).
- What the GBM uses is the position of price within the day (session return, distance from long average and from the
  day's extremes): a weak reversion towards the centre of the day, not new information (`RAPPORTO_D3.md:25-31`).
- Waiting 1-10 minutes for confirmation does not improve direction, and the residual move after the real entry never
  covers the round trip: net −1.2 to −2.3 bps per signal in all 69 confirmation cells (`MODULO_DIREZIONE.md:5`).

## Verdict and by whom

"0 celle su 192 trovano direzione" (0 of 192 cells find direction) (`RAPPORTO_D3.md:17`), i.e. "direzione non trovata
con questi dati" (direction not found with these data) under the plan's wording (`PIANO_DIREZIONE.md:135`). Written by
the executing session against the sealed criterion; no separate validator verdict. Model/role not recorded in the
source.

## Errata affecting it

- `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, entry 44 (found on 17/10 as entry 43 on another branch): the zigzag
  pivot function had its alternation conditions swapped, so after the first pivot only pivots of the same type were
  confirmed (550 pivots instead of 19 213 on gold 2017-2025 at 1 ATR60). In this campaign techniques 9a (pivot
  continuation) and 9b (pivot GBM) at 15/30/60 minutes, labels A and B, 12 cells, used the broken zigzag. No verdict
  changes because none passed, but the pivot family is "non provata" (not tested), not falsified.
- The detector moments come from the detector campaign of the same day (see `detector_when_how_much.md`).

## What it does and does not show

On GC 1-minute bars 2020-2025, at the detector's moments, twelve price-derived techniques give at most about 51.5-52 %
direction, statistically above a coin at 15-30 minutes but 4-8 points below what MGC retail costs require. It does
not test order flow (the plan lists it as missing data, `PIANO_DIREZIONE.md:25`), pivots computed correctly, other
instruments, or horizons beyond 60 minutes (those came in the break-even map). The test years include 2024-2025.
