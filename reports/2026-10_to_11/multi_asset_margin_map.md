---
ledger_campaigns: ["pipeline_pulita · multi-asset · PIANO_X Fase 2 (pre-analisi 2022-06 → 2024-06)", "pipeline_pulita · multi-asset · PIANO_X Fase 3 (non eseguita)", "pipeline_pulita · multi-asset · PIANO_Y Fase 2 (verifica storia intera)", "pipeline_pulita · multi-asset · PIANO_Y Fase 3 BTC (prezzi CME proxy, costi Binance)", "pipeline_pulita · multi-asset · PIANO_Y Fase 3 BTC su klines Binance (non eseguita)", "pipeline_pulita · multi-asset · PIANO_Z rifacimento col metodo dell'oro (78 celle, N cumulato 690)"]
period: 2026-10-16..2026-10-16
instruments: [ES, MES, NQ, MNQ, GC, MGC, CL, ZN, 6E, NG, BTC (CME future as proxy, Binance costs)]
verdict: "margine non trovato" (margin not found) - PIANO_X phase 3 not opened (0 roots selectable), PIANO_Y 0 of 322 executed cells, PIANO_Z 0 of 78 cells
original_report: pipeline_pulita/docs/pipeline_pulita/multi_asset/MAPPA_MARGINI.md
original_verdict: inside the reports (pipeline_pulita/docs/pipeline_pulita/multi_asset/RAPPORTO_X2.md, RAPPORTO_X3.md, RAPPORTO_Y2.md, RAPPORTO_Y3.md, RAPPORTO_Z.md)
sealed_plan: pipeline_pulita/docs/pipeline_pulita/multi_asset/PIANO_X.md sha256 ee9aa8847a9ed3a4f9b8ba5f7f0ea2ae901eb2c4987afecf4c24230fab55b7e3 (sigillo.sha256); PIANO_Y.md sha256 c1c00203786e0080f227c6c849682efce431ab7591c16765bd81c14b1367f423 (sigillo_y.sha256); PIANO_Z.md sha256 c4f1f3918a81a950d031a6d363fc546ed998ba99cda98724fa9626101c45b950 (sigillo_z.sha256)
---

# Multi-asset delegation and margin map: X, Y and Z (16 October 2026)

## Question

After the gold studies of 14-15 October, the delegation of 16 October asked the same question on other markets: on
which futures does the obtained intraday direction exceed the required direction after real costs and multiple
testing, at a capital of up to 20 000 CHF; does bitcoin with Binance costs do better or worse than gold and the
indices; and what would be needed for a last step or to close
(`pipeline_pulita/docs/pipeline_pulita/multi_asset/MAPPA_MARGINI.md:5-35`).

## What was pre-registered

Three sealed plans, in sequence.

- **PIANO_X** (pre-analysis and verification): phase 2 a cheap pre-analysis on the window 2022-06-01 to 2024-06-30 on
  the roots with 1-minute bars on disk (ES, NQ, CL, ZN, 6E, NG, with GC as reference); 20 cells per root (direction
  techniques D1-D4 × 4 horizons plus 4 detector cells ALL − VO); phase 3 = 72 cells for each of at most 3 selected roots
  on the full history. **N for Holm = 20 × 7 + 72 × 3 = 356**, cells not run included
  (`pipeline_pulita/docs/pipeline_pulita/multi_asset/RAPPORTO_X2.md:19-20`). Power reported per cell as MDE = 1.96 ×
  block standard error (`PIANO_X.md:124`).
- **PIANO_Y** (margin map): full-history verification on NQ/MNQ and ES/MES, and bitcoin with Binance costs (perpetual
  BTCUSDT, taker 0.05 %, funding), prices from the CME bitcoin future as a proxy, with a second pass on Binance klines
  if time allowed (`PIANO_Y.md:20-26`). Confirmation read only on months outside the pre-analysis window (2020-01 to
  2022-05 and 2024-07 to 2025-09, about 3.7 years, a declared weakness) (`PIANO_Y.md:27-29`). **Cumulative N = 356 +
  64 × 4 = 612**, cells not run included (`pipeline_pulita/research/ledger_riconciliazione.md:44`).
- **PIANO_Z** (redo with the gold method, written the same evening): hyper-parameter sweep at each reselection, TOP-15,
  direction trained only on the detector's moments, and the null of the criterion on both nulls (random entries and
  random direction). **Cumulative N = 612 + 78 = 690**; Holm on the cumulative family and on the 78 new cells
  (`PIANO_Z.md:72-80`).
- Criterion "margin found" (unchanged across plans): lower 95 % CI of the margin > 0, same sign in every confirmation
  year, Holm, at least 1 signal per day, residual covering the round trip, positive with doubled costs, net above the
  null's 95th percentile (`MAPPA_MARGINI.md:85-86`).

## What was run

- PIANO_X phase 2: 7 roots pre-analysed, pipeline steps 1-2 verified bit-identical on the window
  (`RAPPORTO_X2.md:19-29`). Phase 3 not opened because no root was selected (`RAPPORTO_X3.md:3-6`).
- PIANO_Y phase 2: steps 1-3 on 2017-01-01 to 2025-09-26 for ES and NQ, test months 2020-01 to 2025-09; MES/MNQ fee
  0.61 USD per side plus half the measured spread with a one-tick floor; 73 % of rows have a cost (micro quotes exist
  from May 2019) (`RAPPORTO_Y2.md:14-19`). Median round trip on MES and MNQ [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (`RAPPORTO_Y2.md:19-20`).
- PIANO_Y phase 3: bitcoin on CME prices with Binance costs; the Binance klines pass was not run (time) and its 64 cells
  stay in N as not run (`RAPPORTO_Y3.md:3-11`).
- PIANO_Z: 18 jobs of 18 on 16/10, 18:36 to 22:19 UTC (`RAPPORTO_Z.md:3-4`).
- Ledger rows: X phase 2 140 (140 with p), X phase 3 216 (0), Y phase 2 128 (124), Y BTC 64 (58), Y klines 64 (0),
  Z 78 (78). The 612 is fully in the ledger, key by key, 322 rows with a p-value
  (`pipeline_pulita/research/ledger_riconciliazione.md:68-75`).

## Result

- **PIANO_X**: no root selectable for phase 3. Six of seven roots miss the sealed rule by −2.8 to −17 points; NQ passes
  the screening rule (+1.1 [−1.6; 3.8] at 60 minutes) but MNQ was not eligible with the sealed capital (stop at one
  daily ATR = 6.9 % of capital against a 5 % limit); ES missed by 0.8 points (`RAPPORTO_X2.md:12-15`,
  `RAPPORTO_X3.md:14-15`).
- **PIANO_Y, closest market NQ/MNQ at 240 minutes**: GBM direction 54.4 % [51.7; 56.8], above the share required on the
  realised amplitude [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]; in money +3.4 bps per signal [−1.0; +7.7], p 0.06, 0.9 signals per day; Holm not passed
  (adjusted p 1.0) (`MAPPA_MARGINI.md:7-10`). ES/MES 0.2-3.5 points below break-even at every horizon; gold, CL, ZN, 6E,
  NG and bitcoin 2 to 30 points below (`MAPPA_MARGINI.md:12-14`).
- **Bitcoin with Binance costs**: a perpetual round trip costs 10-11 bps (spot 20), many times the micro futures; GBM
  50.6-53.4 %, i.e. −3 to −8 points, loss −8 to −13 bps per signal (`MAPPA_MARGINI.md:19-24`).
- **Holm on the 322 executed cells**: only three detector cells on ES pass (ALL − VO > 0 at 60, 30, 120 minutes,
  adjusted p 0.004, 0.016, 0.029); they measure information about expansion beyond volatility and clock, not a
  direction margin. The smallest direction p is 0.0008 (NQ day-of-week), adjusted 0.25. **Full criterion: 0 cells of
  322** (`MAPPA_MARGINI.md:78-88`).
- **PIANO_Z**: 0 of 78 cells meet the criterion, with Holm on the cumulative N 690 (400 cells with a p) and on the 78
  alone (`RAPPORTO_Z.md:8-13`). NQ at 240 minutes falls from +3.4 to +0.1 points with the gold method; trained on all
  rows it stays at +2.1 [−0.4; +4.6] (`RAPPORTO_Z.md:37-39`). The smallest p of the 78 is NQ daily ZG1, 0.0089
  (`ledger_riconciliazione.md:190`).
- Capital: MES and MGC tradable from 10 000 CHF, MNQ from 11 400 CHF; standard contracts at no capital up to
  20 000 CHF (`MAPPA_MARGINI.md:16-17`).
- Power: the problem at NQ 240 is power, not data: confirming +3.4 bps would need about 4 200 signals, about 18 years
  at 0.9 per day (`MAPPA_MARGINI.md:27-30`).

**What the three ES passes meant afterwards.** They are detector cells (information on move size), not direction, as
the margin map states (`MAPPA_MARGINI.md:80-84`). With m = 612 (cells not run counted at p = 1) only two pass (30 and 60
minutes), not three; the same two pass with m = 690 in the cumulative Z family (`RAPPORTO_Z.md:9-12`;
`MAPPA_MARGINI.md:3`). No direction cell of any of the three plans reached a Holm level.

## Verdict and by whom

"Margine non trovato" (margin not found): for PIANO_X "su 7 radici pre-analizzate, 0 selezionabili"
(`RAPPORTO_X3.md:8`); for the map "il verdetto è «margine non trovato»" (`MAPPA_MARGINI.md:26-27`); for Z "0 celle su
78" (`RAPPORTO_Z.md:8`). Written by the executing session; no separate validator verdict; model/role not recorded in
the source.

## Errata affecting it

All in `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`.
- **40**: the sealed break-even a* used the barrier width (1 ATR at 60 minutes) as the amplitude, while the direction
  scored was the sign of the move at h. At 15-120 minutes the threshold was too low and the positive NQ margins at
  those horizons were an artefact; with the realised move NQ at 15-60 minutes goes from +0.1…+0.8 to −1.7…+0.2 points.
  The sealed measure stays in the reports with the corrected one beside it; the criterion was not reselected.
- **41**: the first pass of the map used random directions as the null, not the sealed random entries at the same
  hour and volatility tercile. Recomputed in Z: 10 cells that beat the random-direction null fail the random-entry null,
  among them the NQ day-of-week cell, which was the market's drift. No verdict changed.
- **44**: the broken zigzag (pivots) was used by 9a on ES and NQ in Y phase 2 (10 cells), on bitcoin in Y phase 3 (5
  cells) and by Z9 in Z (15 cells): that pivot family is not tested, not falsified.
- 34-39: census and run issues (CBOT grain contracts quoted in cents against a dollar multiplier; report times written
  from estimate; window naming; folders of a run without outcome deleted; a commit in the middle of a chain of steps;
  a verification battery failing in its final dump).

## What it does and does not show

On NQ/MNQ, ES/MES, GC/MGC, CL, ZN, 6E, NG futures (bars, IB UK retail costs) and on bitcoin with Binance costs and CME
prices, with these price-derived techniques and horizons from 15 minutes to one session, no cell clears the sealed
criterion; the one result that looked close (NQ at 240 minutes) depends on how training rows are chosen and is
under-powered. It does not test the other 30 roots of the census (not pre-analysed), bitcoin on Binance's own prices,
trade flow, or horizons beyond one session. Several confirmation years are 2024-2025, so that period is not untouched.
