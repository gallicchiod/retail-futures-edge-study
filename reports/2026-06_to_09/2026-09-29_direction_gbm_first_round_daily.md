---
ledger_campaigns: ["quadro_ricerca · direzione_gbm (primo giro v1)"]
period: 2026-09-29..2026-09-30
instruments: [btc, eth, ltc, sol, link, xrp, gold_mgc]
verdict: "0 of 42 main cells pass (12 FALSIFICATA, 30 NON RILEVABILE)"
original_report: quadro_ricerca/risultati/direzione_gbm/ESITO.md
original_verdict: inside the report
sealed_plan: "quadro_ricerca/PREREG_DIREZIONE_GBM.md (sha256 933772f26eb8684f75bb551a852b38da85aaca37306a3c585ae6a05081ae88df) + amendment quadro_ricerca/PREREG_DIREZIONE_GBM_EMENDAMENTO.md (sha256 5abcc7e90ca887a7d3c3a9f343df160a0ce484de85dee43d06dc2d674aae9619)"
---

# Direction with GBM on the new data — first round (daily horizons)

## Question
Do the new input families added to the frozen data base (funding, open interest, COT, cross-asset panel) carry a
detectable and monetisable direction signal at 1-day, 3-day and 1-week horizons, on six crypto assets and gold
(`quadro_ricerca/PREREG_DIREZIONE_GBM.md:38-54`)?

## Pre-registration
- Sealed before any training, as a verbatim copy of the author's delegation of 2026-09-29
  (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:3-4`).
- Horizons below 1 day were excluded before the run because the estimated hit rate needed to cover costs was out of
  reach; 1 month was exploratory only (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:14-24`).
- Execution constraint: the crypto spot venue is long-only, so the primary policy is long/flat; long/short only where a
  short instrument exists (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:28-32`). For gold the execution reference was the
  GLD ETF (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:34`).
- Model: LightGBM with hyperparameters fixed in advance, no tuning; L2 logistic regression as a model-dependence check
  (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:66`). Expanding walk-forward, refit every 3 months, purging and embargo
  equal to the horizon (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:73`). Last 12 months held out, never opened
  (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:62`).
- N: 7 assets × 3 horizons × 2 windows = 42 main cells, Holm on 42 (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:91`).
- Null: block-shuffled target, 100 repetitions, block of 20 samples (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:86`).
- Pass criterion: all of (a) hit rate beats the null with Holm p < 0.05, (b) M1 beats price-only M0 in log-loss
  (Diebold-Mariano), (c) lower bootstrap bound of net return per trade > 0, (d) M1 above 50 % in 2 of 3 chronological
  thirds (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:93-97`). FALSIFICATA if the null is not beaten and power against the
  cost threshold is at least 80 %; NON RILEVABILE if power is below 80 % (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:100-101`).
- Interpretation written in advance: zero passes means "the new data do not carry detectable and monetisable
  direction at 1d, 3d, 1w with these costs", not "there is nothing in direction"
  (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:108`).
- Amendment of 2026-09-29: criteria (a), (c), (d) were made stricter (compare with the asset's up-day frequency, not
  50 %; subtract the unconditional return; per-third base rate) because the originals did not exclude simply being
  long a rising asset (`quadro_ricerca/PREREG_DIREZIONE_GBM_EMENDAMENTO.md:8-20`). The amendment states plainly that
  all 42 cells had already been read under the original criteria (0 of 42 passing), and argues that a strictly stricter
  criterion on fixed predictions can only remove cells (`quadro_ricerca/PREREG_DIREZIONE_GBM_EMENDAMENTO.md:30-44`).

## What was run
One daily decision per asset; M0 (price only), M1 (price + all new families) and M1 minus one family; the open-interest
family only on the short window from 2021-12 (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:56-71`). The outcomes were scored
under both the original and the amended criteria (`quadro_ricerca/risultati/direzione_gbm/ESITO.md:3`). A redo of the
same first round (trading-day targets, uniform zero-return exclusion, the logistic model actually run, threshold at
the training-window base rate) also gave 0 of 42 with both models
(`quadro_ricerca/risultati/direzione_gbm_3/ESITO_PRIMO_GIRO_V2.md:1-10`).

## Result
- 0 of 42 cells pass, with original and amended criteria (`quadro_ricerca/risultati/direzione_gbm/ESITO.md:3`).
- 30 cells NON RILEVABILE, 12 FALSIFICATA (`quadro_ricerca/risultati/direzione_gbm/ESITO.md:10-11`).
- Best margins over the base rate per asset: btc +0.0143 (p 0.091), gold_mgc +0.0129 (p 0.174), sol +0.0158 (p 0.286)
  (`quadro_ricerca/risultati/direzione_gbm/ESITO.md:83-88`).
- The long/flat excess over the unconditional return was negative in 6 of 6 cells for btc, eth, sol and xrp, 5 of 6
  for gold_mgc and ltc, 4 of 6 for link (`quadro_ricerca/risultati/direzione_gbm/ESITO.md:83-89`).
- On btc 1d, long window, the excess was −16.6 bps per trade with 95 % CI [−26.4; −6.3], wholly below zero
  (`quadro_ricerca/risultati/direzione_gbm/ESITO.md:97-99`).
- Ledger: 42 rows, all with a p-value (`pipeline_pulita/research/ledger.csv`, rows 2119-2160). Another 14 one-month
  cells were measured but are exploratory without a verdict and are outside the "0 of 42"
  (`pipeline_pulita/research/ledger_riconciliazione.md:308`).

## Verdict
No cell passes. The outcome was written by the session that ran the study, in the report itself; there was no
separate validator verdict (`quadro_ricerca/risultati/direzione_gbm/ESITO.md:1-11`).

## Errata affecting it
- Cost erratum of 2026-10-09: the gold (MGC) cost floor used a notional computed from the GLD ETF price instead of the
  MGC future price, overstating the gold cost per round trip by a factor of 11.4
  (`quadro_ricerca/docs/CAUSA_ERRORE_COSTI.md:8-13`). Recomputed with official IBKR costs on the saved predictions:
  verdict unchanged for gold and for crypto (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:40-41`); the gold
  cells stay NON RILEVABILE ×6 under the amended criteria (`quadro_ricerca/docs/CENSIMENTO_VERDETTI_COSTI_MGC.md:72`).
- The criteria amendment after the first reading (above), declared in full by its own text.
- No entry in `pipeline_pulita/docs/pipeline_pulita/ERRATA.md` concerns this campaign.

## What it shows and what it does not
It shows that, on this data base, with these costs and a conservative fixed GBM, the new families did not produce a
direction signal that both beats the asset's own base rate and pays its trading cost at 1d/3d/1w. In the largest
samples the long/flat filter earned less than staying in. It does not show that daily direction is unpredictable in
general: 30 of 42 cells were underpowered (not detected), gold was measured through a daily ETF reference, and the
holdout was never opened.
