---
ledger_campaigns: ["quadro_ricerca · esplorazione_larga P2 (pannello cripto)", "quadro_ricerca · esplorazione_larga H (orizzonti brevi, future micro)", "quadro_ricerca · esplorazione_larga M (meta-labeling)", "quadro_ricerca · esplorazione_larga R uso 3 (politica per regime)", "quadro_ricerca · esplorazione_larga R usi 1-2 (regime come feature)"]
period: 2026-10-01..2026-10-01
instruments: [BTC, ETH (CME micro futures MBT, MET), LINK, LTC, SOL, XRP]
verdict: "0 candidates in every branch; confirmation window not opened (H: 0 PASSA, 8 INCONCLUSIVA on the primary model; P2 0/36; M 0/8; R 0/8)"
original_report: quadro_ricerca/risultati/esplorazione_larga/CONFERMA.md (branch reports P2.md, H.md, M.md, R.md)
original_verdict: inside the report (quadro_ricerca/risultati/esplorazione_larga/CONFERMA.md)
sealed_plan: "quadro_ricerca/PREREG_CONFERMA.md sha256 45cc54925008799e9a4e8a1801db13a7ef734b0e3a0d1809f2487ede926eb732; PREREG_P2.md fb327aa0eccd6025974e6dc8d7d76415adc6f5c68545442183a5e77720d1d882; PREREG_H.md bc691ee20fe51d4f9c8b2f79c328762c738fd08048af43b87953c459addd38b6; PREREG_M.md 2c8a6e61a607be74f46aea05cadbc6ccf0238c55d6657d8efae401538ab6e15e; PREREG_R.md 6a58e3a51bb6ca2c5c2af042800753c8e0bd7f686bc7a5ada8d7884ebcf2bd2c (all in quadro_ricerca/)"
---

# Wide exploration of direction on crypto, 1 hour to 1 week

## Question

On crypto (BTC and ETH via CME micro futures, plus a six-coin panel), from 1-hour to 1-week horizons, can GBM or
logistic models, meta-labeling or regime models find a direction that is still worth money after costs, in the
exploration window before 2023-09-28?

## What was pre-registered

- An umbrella confirmation rule sealed before any exploration: per branch, the cell with the lowest Holm p among those
  passing all three integrated criteria (a), (c), (d) in exploration, at most 3 candidates; if none, the confirmation
  window is not touched (`quadro_ricerca/risultati/esplorazione_larga/CONFERMA.md:3-9`).
- Criteria (from amendment `5abcc7e9`, quoted in `quadro_ricerca/PREREG_H.md:101-104`): (a) correct class above the
  positive-class frequency with Holm p < 0.05; (c) net return of the policy minus the unconditional return, block
  bootstrap lower bound > 0 (in three spread scenarios for H); (d) above base in at least 2 of 3 thirds.
- Power gate for H: a planted "spy" feature must be recovered at ≥ 0.60 of the Bayes ceiling, otherwise H is declared
  not measurable (`PREREG_H.md:89-93`). Walk-forward with expanding window, 730 days training only, retrain every 91
  days, purge and embargo = horizon (`PREREG_H.md:85-87`).
- H: 24 cells, Holm over 24 × 3 participations = 72 on the primary model (`PREREG_H.md:96-99`). P2: Holm declared on
  216 tests (`quadro_ricerca/risultati/esplorazione_larga/P2.md:60-62`).
- Interpretation written before: if no candidate passes, "with this data base, spot and micro-futures costs, 1 hour
  to 1 week, GBM, logistic, LSTM, meta-labeling and regime, no monetisable direction holds out of the exploration
  sample" (`CONFERMA.md:40-43`).

## What was run

Five ledger campaigns, all on 2026-10-01: P2 (36 rows), H (36), M (8), R use 3 (8), R uses 1-2 (8) (ledger). Two other
branches of the same delegation have no rows: L (hourly LSTM, gate not passed) and C (carry and basis, feasibility only)
(`CONFERMA.md:20-21`; `pipeline_pulita/research/ledger_riconciliazione.md:307`, `:357`).

## Result

- **H (short horizons, BTC/ETH micro futures).** The power gate passes clearly: median recovery +1.164 (GBM) and
  +1.135 (logistic) against 0.60 required (`quadro_ricerca/risultati/esplorazione_larga/H.md:18-19`). Primary GBM:
  0 PASSA, 8 INCONCLUSIVA, 10 NON PASSA; criterion (a) passes in 8 cells, (c) in 0 (`H.md:30-33`). BTC 1h hits the
  direction 54.51 % of the time vs a base of 50.34 % on 23 574 non-overlapping observations, Holm p 0.00000, yet the
  net is negative: the model is right on small bars and wrong on large ones (mean |r| 43.70 bps when right vs 51.62 when
  wrong), giving +0.34 bps gross per round trip, below the cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (`H.md:52-82`). In the largest-|r| quartile
  accuracy is below base (0.4946 vs 0.5034) (`H.md:73-74`).
- **P2 (six-coin panel).** 0 of 36 cells pass; not even (a) passes; lowest Holm p 0.152 (`P2.md:21-31`). Funding
  ablation shows no sign in either direction (`P2.md:64-78`). Open interest could not be measured (short window ends
  inside the training period) (`P2.md:51-58`).
- **M (meta-labeling of the F2 entry family, hourly).** The secondary model improves the primary in 0 of 8 cells and
  beats the random-entry null in 0 of 8 (`M.md:41-42`).
- **R (regimes, hand-written filtered HMM).** Use 3, two-direction policy per regime: 0 of 8; the in-sample selected
  policy's excess equals the 95th percentile of the null exactly (BTC HMM-2: +0.335 vs +0.335) (`R.md:20-29`). Uses 1-2:
  adding regime features changes log-loss by about ±0.0004 with discordant sign between assets (`R.md:43-46`).
- **Total candidates: 0**; the window 2023-09-28 → 2025-09-28 was read by no model; holdout closed
  (`CONFERMA.md:23-24`). Criterion (c) failed in every cell of every branch (`CONFERMA.md:28-31`).

## Verdict and by whom

Zero candidates, confirmation not opened, written by the executing session against the sealed umbrella rule
(`CONFERMA.md:23-24`). No separate validator verdict; model and effort not recorded.

## Errata affecting it

- **Look-ahead found in the M code before publication**: the first primary signal used the return of the *next* hour
  at decision time; on BTC F2a it turned −2.50 bps per trade into +49.10 (51.60 bps per trade). All M results are after
  the correction (`M.md:11-26`).
- **Cost error (2026-10-09)**: MBT and MET round-trip costs were wrong (the MET cost used was about 2.8 times the official one). The
  official-fee recheck leaves every branch unchanged: H 0 PASSA / 13 INCONCLUSIVE, P2 0/36, M 0/8, R 0/8
  (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md`, rows "Esplorazione larga H", "P2", "M", "R"). With the official
  ETH cost several ETH excesses become much less negative but none passes (same rows).
- **Count mismatches**: H declares 24 cells (× 2 models in `CONFERMA.md:16`), the result file has 36 rows (24 per asset
  + 12 panel) (`pipeline_pulita/research/ledger_riconciliazione.md:320-321`). The ledger has 13 INCONCLUSIVA rows for H
  (GBM and logistic together), the H report counts 8 on the primary and 5 on the control (`H.md:30-33`).
- P2 Holm: declared on 216, executed 108; reported both ways, no difference (`P2.md:60-62`).

## What it does and does not show

- It shows weak but statistically clear hourly direction predictability on BTC and ETH that is not monetisable with
  these contracts and costs, for a structural reason (accuracy concentrated on small moves), not only cost.
- One MBT contract is larger than a 10 000 USD account (`H.md:86-94`): even a passing cell would not have been
  tradable at that size.
- Not measured (not falsified): open interest, COT on crypto, CME basis, measured MBT/MET spreads, the rare low-volatility
  HMM state (`CONFERMA.md:48-56`).
- The confirmation window had already been seen by earlier rounds; it was not virgin (`CONFERMA.md:58-63`).
