---
ledger_campaigns: ["quadro_ricerca · ultimo_giro E2 (pannello; logistica primaria, GBM secondario)", "quadro_ricerca · ultimo_giro E3 (eventi estremi)"]
period: 2026-10-01..2026-10-01
instruments: [BTC, ETH, LINK, LTC, SOL, XRP, MGC (gold)]
verdict: "E2: 0 PASSA of 84 (logistic: 5 INCONCLUSIVA, 79 NON PASSA); E3: 0 of 137 assessable combinations pass (55 not assessable)"
original_report: quadro_ricerca/risultati/ultimo_giro/PANNELLO.md; quadro_ricerca/risultati/ultimo_giro/EVENTI.md
original_verdict: inside the report
sealed_plan: "quadro_ricerca/PREREG_E2_PANNELLO.md sha256 b9dbc6f76a20b2e6cdc7ee72b7522ce9537d9dd72f6148c5528cd03a57f7a021; quadro_ricerca/PREREG_E3_EVENTI.md sha256 2aa9194b611fcf805b2880c35436ec2c59136f5082fba735b17c6262f95208b4 (both first committed in 78745d4)"
---

# Last round, E2 (pooled panel model) and E3 (extreme events)

Two branches of the "last round" of the late-September direction study on crypto and gold. Context only: the E0 branch
(long/short re-read of saved predictions, 0 of 90 beat always-long) is dated 2026-09-30 in the ledger and is summarised
with the September campaigns; the E1 branch (LSTM) never ran (gate not passed, no ledger rows:
`pipeline_pulita/research/ledger_riconciliazione.md:307`).

## Question

- E2: earlier per-asset models lost much of their measuring power to small samples. Does pooling seven assets into
  one model (20 504 rows) recover power, and if so, is there a monetisable direction?
- E3: without any model, do extreme values of the new data sources (funding rate, open interest, COT) move the next
  1-day, 3-day or 1-week return enough to pay costs?

## What was pre-registered

- Both plans sealed before training or computing (`quadro_ricerca/risultati/ultimo_giro/PANNELLO.md:3`,
  `quadro_ricerca/risultati/ultimo_giro/EVENTI.md:3`).
- E2: one model on seven stacked assets, `asset_id` categorical, causal per-asset standardisation; only columns present
  for all seven assets (`PANNELLO.md:3-5`, `:34-36`). Power gate: recovery of a planted spy feature vs the Bayes
  ceiling must beat the per-asset recovery (`PANNELLO.md:16-27`). Holm over 252 = 84 cells × 3 participation levels per
  model; logistic primary, GBM as model-dependence control (`PANNELLO.md:48-50`). Same integrated criteria (a) class
  above base with Holm, (c) net excess over the unconditional return with bootstrap lower bound > 0, (d) stability.
- E3: combinations asset × feature × tail × horizon; assessable only with ≥ 20 events; Holm over the assessable ones
  (`EVENTI.md:7-13`).

## What was run

- E2: 84 cells with both models (`PANNELLO.md:41-46`); the ledger has one row per cell from the logistic primary, the GBM
  outcome inside `metrics` (`pipeline_pulita/research/ledger_riconciliazione.md:390`).
- E3: 192 combinations, 137 assessable and in Holm, 55 not assessable (`EVENTI.md:10-11`); all 192 are ledger rows.

## Result

- **E2 gate passes**: median recovery +1.001 / +1.031 for the logistic panel vs 0.864 per asset; GBM +0.831 / +0.894 vs
  0.733 (`PANNELLO.md:22-27`). Pooling buys measuring power.
- **E2 cells**: logistic 0 PASSA, 5 INCONCLUSIVA, 79 NON PASSA; GBM 0, 1, 83; criterion (c) passes in **0** cells for both
  (`PANNELLO.md:43-46`). Five cells pass (a) with Holm p from 0.0000 to 0.0170, but all have negative excess over the
  unconditional return, from −1.3 to −11.0 bps per round trip (`PANNELLO.md:58-69`).
- **E3**: 0 of 137 pass; 4 combinations have raw p < 0.05 where chance alone would give 6.9; the lowest Holm-adjusted p is
  1.000 (`EVENTI.md:7-17`). The most interesting (BTC low funding, 1 day, 67 events) has a long-position net whose lower
  bound crosses zero after costs (`EVENTI.md:32-35`).
- COT is almost untestable in this form: a 156-week z-score needs three years of warm-up, leaving 7 assessable COT
  combinations, almost all on gold (`EVENTI.md:53-59`).

## Verdict and by whom

E2: no cell passes; E3: no combination passes. Written by the executing session in the branch reports; no separate
validator verdict; model and effort not recorded.

## Errata affecting it

- **Correction of 2026-10-01 to E2 (from the V audit branch)**: the significance of the five cells lives only in the
  40 % and 20 % most confident predictions; at full participation ETH 1-day T1 has binomial p 0.155, and the base rate
  changes inside the confident subset (0.554 → 0.502). The correct statement is "on the most confident fifth, in 5 of 84
  cells, the class is guessed more often than the subset base", not "direction is weakly predictable" without
  qualification (`PANNELLO.md:7-14`).
- **Cost error (2026-10-09)**: E3 used the erroneous MGC cost (GLD price as notional) and wrong MBT/MET costs; the
  official-fee recheck gives 0/137, unchanged (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md`, row "E3 eventi";
  cause in `quadro_ricerca/docs/CAUSA_ERRORE_COSTI.md:7-13`).
- E2 test periods differ from the earlier per-asset study, so the two are not comparable cell by cell
  (`PANNELLO.md:80-87`).

## What it does and does not show

- It separates measurability from money on these seven assets: pooling makes a weak daily direction detectable in a few
  confident subsets, and no policy built on it beats being always in after costs.
- Extreme funding and open-interest values did not shift next returns enough to pay costs at 1 day, 3 days or 1 week.
- COT on crypto is **not measured** (no power), not falsified. The 1-week cells with 20-45 events cannot detect an effect
  of the size of the costs (MDE80 above 500 bps) (`EVENTI.md:37-40`).
