---
ledger_campaigns: ["pipeline_pulita · mappa di pareggio · M1 (rilevatore a orizzonti lunghi)", "pipeline_pulita · mappa di pareggio · M4 (MAPPA_PAREGGIO, 200 celle)", "pipeline_pulita · mappa di pareggio · M4 punto di lavoro (1 lettura pre-dichiarata sul test)"]
period: 2026-10-14..2026-10-15
instruments: [GC, MGC]
verdict: "0 celle su 200" (0 of 200 cells, margin not found); working point "margine non trovato"; map declared under-powered from 240 minutes on
original_report: pipeline_pulita/docs/pipeline_pulita/mappa/MAPPA_PAREGGIO.md
original_verdict: inside the report
sealed_plan: pipeline_pulita/docs/pipeline_pulita/mappa/PIANO_MAPPA.md (committed before any measurement, commit e005b576, pipeline_pulita/docs/pipeline_pulita/mappa/MAPPA_PAREGGIO.md:12-13); no seal sha256 recorded
---

# Break-even map: amplitude and direction at longer horizons (gold, 14-15 October 2026)

## Question

At which horizons (60-480 minutes) and amplitude bands does the direction a model obtains exceed the direction the
cost requires; how much amplitude does a model add over volatility alone; how many signals per day remain and with
what statistical power (`pipeline_pulita/docs/pipeline_pulita/mappa/MAPPA_PAREGGIO.md:3-7`)?

## What was pre-registered

- M1: the detector's targets (E, M_bps, M_atr, D) at 120/240/480 minutes, seven checks each; the comparison that
  counts is ALL − VO (`MAPPA_PAREGGIO.md:22-25`).
- M2 "how much": five quantile models plus a VO baseline, selectivity at k = 1/2/5/10 signals per day
  (`MAPPA_PAREGGIO.md:26-28`).
- M3 direction per band: five direction models on the moments, bands = quintiles of the predicted amplitude X_t,
  label = first barrier touched at ±f·q50 (f = 0.5 and 1); required accuracy p* = 0.5 + round trip / (2·X_t)
  (`MAPPA_PAREGGIO.md:29-31`).
- M4 map: **200 cells** (4 horizons × 5 bands × 5 models × 2 f) with Holm over 200; power = 1.96 × standard error of
  the margin; criterion "margin found": lower 95 % CI > 0, at least 4 of 6 years, Holm, at least 1 signal per day; and
  one working point chosen on validation and read once on the test (`MAPPA_PAREGGIO.md:32-34`).
- Test 2020-01 to 2025-09 (69 months), MGC official costs (`MAPPA_PAREGGIO.md:14-15`).

## What was run

M1 on 14-15/10 (12 targets: E, M_bps, M_atr, D × 120/240/480); M2-M3 with a stopped and restarted M3 run (errata 32);
M4 map. Ledger: 12 rows for M1 (no p-value: only CIs), 200 rows for M4 (all with a p-value), 1 row for the working
point (no p-value) (`pipeline_pulita/research/ledger_riconciliazione.md:136-137`).

## Result

- M1: all 12 targets pass the seven checks (`pipeline_pulita/docs/pipeline_pulita/mappa/RAPPORTO_M1.md`, "In breve").
  ALL − VO is small: E +0.011 [0.003; 0.018] at 120 and +0.014 [0.004; 0.024] at 240 minutes, −0.013 at 480; M_atr
  +0.010 at 240 and +0.013 at 480 (`RAPPORTO_M1.md`, section "Test 2020-2025").
- M2: on fit, no amplitude gain over volatility; on choosing one signal per day, +5.5 bps of median realised range at
  60 minutes, +8.2 at 120, +2 to +4 at 240, +6.4 at 480, CIs above zero; this moves the break-even by one or two points
  only (`MAPPA_PAREGGIO.md:5`).
- M4: **0 cells of 200**. Obtained direction 49-52 % against required 51-53 %; at 240 minutes the direct GBM reaches
  break-even (51.5 % against 51.6 %, margin −0.1, 2.9 signals per day). The only cell above zero in all six years
  (240 minutes, band 3, direct GBM) has margin +2.6 [−0.6; 6.0] on 835 signals (0.56 per day), Holm 1.0, against a
  minimum detectable margin of 3.4 points (`MAPPA_PAREGGIO.md:3`).
- Power: minimum detectable margin per band 1.7 / 2.3 / 3.5 / 4.8 points at 60/120/240/480; signals per band 2 / 1 /
  0.5 / 0.3 per day. "Mappa sottopotenziata da 240 minuti in su, dichiarato" (map under-powered from 240 minutes on,
  declared) (`MAPPA_PAREGGIO.md:7`).
- Working point: chosen among 232 validation candidates (60 minutes, k = 5, all bands, reversal-from-extremes model,
  f = 1); read once on the test: 1 404 signals (0.89 per day), accuracy 51.8 % [49.3; 54.4] against required 52.4 %,
  margin −0.7 [−3.1; 1.9], 3 of 6 years positive; margin not found (`MAPPA_PAREGGIO.md:248-251`).

## Verdict and by whom

"0 celle su 200" and, for the working point, "margine non trovato" (margin not found), written by the executing
session against the sealed criterion (`MAPPA_PAREGGIO.md:3`, `:510`). No separate validator verdict; model/role not
recorded in the source. Because cells from 240 minutes up are under-powered, the correct reading there is "not
detected", not "absent".

## Errata affecting it

- `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, entry 32: the "k signals per day" selection ranked all decision
  rows, including rows whose h-minute window does not exist (roll or pause inside: 9 % at 120 minutes, 18 % at 240,
  36 % at 480), so signals per day were inflated. Found reading the 480-minute table; the M2 selectivity tables at
  120/240/480 were recomputed and the M3 run was stopped after 15 minutes and restarted with the corrected code.
- Entries 29-31: runner script rewritten while running (29), an evaluation killed by the memory limit (30), linear
  pipelines without NaN imputation in M2 (31).

## What it does and does not show

On GC 1-minute bars 2020-2025, longer horizons lower the required direction to 51-53 % but the five models still stay
at 49-52 %; no cell clears the sealed criterion. At 240-480 minutes the map cannot exclude margins below 3-5 points.
It does not test other instruments (see `multi_asset_margin_map.md`), non-price inputs, or multi-day holding. The test
years include 2024-2025.
