---
ledger_campaigns: ["quadro_ricerca · direzione_gbm_3 Parte C (logit_sel10)", "quadro_ricerca · direzione_gbm_4_filtri addendum (logit_sel10)"]
period: 2026-09-29..2026-09-30
instruments: [btc, eth, ltc, sol, link, xrp, gold_mgc]
verdict: "Part C: 0 of 84 pass (83 NON PASSA, 1 INCONCLUSIVA); filter addendum: 0 of 84 pass (84 NON PASSA)"
original_report: quadro_ricerca/risultati/direzione_gbm_3/ESITO_C.md · quadro_ricerca/risultati/direzione_gbm_4_filtri/ESITO_ADDENDUM.md
original_verdict: inside the report
sealed_plan: "quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md (sha256 464df94d94df9a648944b9e6465399f12e695cea1b4f43d2adc491ab6e3a3478) · quadro_ricerca/PREREG_ADDENDUM_FILTRI.md (sha256 f8ffa68b5ba99c159947b19861b377eb11181438e798b113d5d6c806943a6ae1)"
---

# Direction, second round (Part C) and the causal-filter addendum

## Question
After the first round found nothing (0 of 42), two follow-ups on the same seven assets and daily horizons:
(Part C) can direction be extracted with four different targets and a measurement tool chosen for its ability to
recover a planted signal; (addendum) do 51 causal trend-filter columns, which never reached the study before, add
monetisable direction (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:11-15`, `quadro_ricerca/PREREG_ADDENDUM_FILTRI.md:9-13`)?

## Pre-registration
- Part C sealed before any Part C training (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:3-4`). Targets: T0 sign,
  T1 "pays the cost", T2 triple barrier at ±1σ, T3 above the causal 252-day drift
  (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:12-15`). Nested sweep inside the training window only
  (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:18-27`).
- N: long window × 7 assets × 3 horizons × 4 targets = 84 main cells; three confidence participations (100/40/20 %)
  counted, so Holm on 84 × 3 = 252 (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:30`, `:42`).
- Criteria: the stricter amended criteria (a) Holm p < 0.05 against the positive-class frequency, (c) lower bootstrap
  bound of in-position net return minus unconditional return > 0 with real costs, (d) above the base rate in 2 of 3
  thirds (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:35-38`).
- Added before the run (D3): the tool `logit_sel10` (L2 logistic with nested selection of 10 features and a threshold
  at the training base rate), chosen only on recovery of a planted continuous signal, never on the real target; its
  median share of the theoretical ceiling was 0.842 (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:52-58`). A per-cell
  loss factor was declared, and cells with factor below 0.30 were declared non-measuring
  (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:61-95`).
- Interpretation in advance: if no cell passes, direction at 1d/3d/1w is not extractable in a monetisable way on this
  data base and the direction search on it closes; a negative means "no effect large enough to survive the measured
  loss", not "no effect" (`quadro_ricerca/PREREG_DIREZIONE_GBM_2_D3.md:46`, `:89-92`).
- Addendum sealed before its training, as a separate test (`quadro_ricerca/PREREG_ADDENDUM_FILTRI.md:3-5`): family L
  of 51 columns (slope and distance from five filter families × five parameters), all 25 filters verified causal by
  truncation with zero tolerance, with a centred Savitzky-Golay negative control failing 60 of 60 truncations
  (`quadro_ricerca/PREREG_ADDENDUM_FILTRI.md:24-33`). Same 84 cells, same tool, same criteria, Holm on 252 inside the
  addendum (`quadro_ricerca/PREREG_ADDENDUM_FILTRI.md:37-50`). Any pass would have been exploratory only, because the
  test was born after seeing Part C (`quadro_ricerca/PREREG_ADDENDUM_FILTRI.md:70-72`).

## What was run
Expanding walk-forward with `logit_sel10` on the 84 cells for Part C; for the addendum, M1 plus family L (M1L)
against M1 rebuilt on the same rows, and the loss factor re-measured with the same planted-signal protocol
(`quadro_ricerca/PREREG_ADDENDUM_FILTRI.md:39-57`). Holdout never opened in either
(`quadro_ricerca/risultati/direzione_gbm_3/ESITO_C.md:3-5`, `quadro_ricerca/risultati/direzione_gbm_4_filtri/ESITO_ADDENDUM.md:3`).

## Result
Part C:
- 83 NON PASSA, 1 INCONCLUSIVA, 0 pass (`quadro_ricerca/risultati/direzione_gbm_3/ESITO_C.md:9-10`).
- Median margin over the base rate by target: T0 −0.0124, T1 −0.0065, T2 −0.0231, T3 −0.0167; the best Holm p among
  the best cells per target was 0.092 (T3) (`quadro_ricerca/risultati/direzione_gbm_3/ESITO_C.md:16-19`).
- Closest case, eth 1d T3: margin +0.0142 on 2112 observations, Holm p 0.0486 at 40 % participation, passes (a) and
  (d); fails (c): excess −11.5 bps per trade, CI [−23.197, 0.764]; at 100 % participation Holm p is 1.000
  (`quadro_ricerca/risultati/direzione_gbm_3/ESITO_C.md:38-50`).
- Median loss factor 0.842 (`quadro_ricerca/risultati/direzione_gbm_3/ESITO_C.md:67`).

Filter addendum:
- 84 NON PASSA (`quadro_ricerca/risultati/direzione_gbm_4_filtri/ESITO_ADDENDUM.md:9`).
- Coverage of all 51 L columns ranged from 0.724 (btc) to 0.889 (xrp) on crypto and was 0.056 on gold, so the gold
  cells do not measure the filters at all (`quadro_ricerca/risultati/direzione_gbm_4_filtri/ESITO_ADDENDUM.md:17-25`).
- Share of nested selections that were L columns: 0.154-0.252 on crypto, 0.000 on gold
  (`quadro_ricerca/risultati/direzione_gbm_4_filtri/ESITO_ADDENDUM.md:33-39`).
- M1L better than M1 in 9, 11, 12 and 5 of 21 cells for T0-T3 (`quadro_ricerca/risultati/direzione_gbm_4_filtri/ESITO_ADDENDUM.md:62-65`).
- Re-measured median loss factor 0.864 (`quadro_ricerca/risultati/direzione_gbm_4_filtri/ESITO_ADDENDUM.md:69`).

Ledger: 84 + 84 rows, no single p-value per row because each cell has three participations
(`pipeline_pulita/research/ledger.csv`, rows 2161-2328; `pipeline_pulita/research/ledger_riconciliazione.md:379-382`).

## Verdict
Both: no cell passes, by the criteria written in advance; the outcome was written by the running session in each
report, with no separate validator verdict (`quadro_ricerca/risultati/direzione_gbm_3/ESITO_C.md:52-60`,
`quadro_ricerca/risultati/direzione_gbm_4_filtri/ESITO_ADDENDUM.md:95-99`).

## Errata affecting it
- Data-base defect behind the addendum: until export v2, 51 of the 52 filter columns computed by the data step were
  silently dropped and never reached any earlier cell (`quadro_ricerca/PREREG_ADDENDUM_FILTRI.md:9-13`).
- Cost erratum of 2026-10-09 (gold notional computed from the GLD ETF price, `quadro_ricerca/docs/CAUSA_ERRORE_COSTI.md:8-13`):
  verdicts unchanged after re-reading with official costs (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:40`). The gold
  T1 cells, whose target itself contains the cost, were not re-trained: their unchanged verdict is an estimate, not a
  measurement (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:204-211`).
- No entry in `pipeline_pulita/docs/pipeline_pulita/ERRATA.md` concerns these campaigns.

## What it shows and what it does not
With four targets, a tool validated on planted signals, and 51 causal filter columns, no daily direction cell beat its
base rate and paid its cost on these seven assets. The one INCONCLUSIVE cell guessed the class slightly more often
than the base but lost money against staying in. It does not show the absence of any effect: a negative here means no
effect large enough to survive the measured loss of the tool, and the addendum says nothing about gold, where the
filter columns barely exist.
