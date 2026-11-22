---
ledger_campaigns: ["quadro_ricerca_ma · multi_asset esplorazione 2010-2021 (20 regole; verdetto = emendamento 2)", "quadro_ricerca_ma · multi_asset conferma di R3.4", "quadro_ricerca_ma · multi_asset Parte D (5 strategie nuove, esplorazione 2010-2021)"]
period: 2026-10-05..2026-10-05
instruments: [panel of 49 futures in 6 classes (equity indices incl. ES/MES, NQ/MNQ; rates; currencies; energy; metals incl. GC/MGC; agriculturals)]
verdict: "0/20 in exploration (three rounds); R3.4 passes confirmation A, fails confirmation B: chiusa [closed]; Part D 0/5"
original_report: quadro_ricerca_ma/risultati/multi_asset/DECISIONE_MULTI_ASSET.md
original_verdict: inside the report
sealed_plan: quadro_ricerca_ma/PREREG_MULTI_ASSET.md (seal 4646a831625f3029e9a35f9c44ed4036c67014e092b6a6ea45d04c0f2f232f27); amendment 1 (2cea9d947944e6f81a5ac63c734ec4e3ba1ac2672ecd234bc67d99d7c8456e12); amendment 2 (cad16be13650c60ab48700fdb60909c79fa50feb16991fb073d3beeb038f779d); R3.4 confirmation (c46b1aeb75400765635752772d5372b188c855677d3bea374e58d19ffae856b7); Part D (212c33f4dd06f717bff5b8bf080e36a08dc38fbe2e6f6ac036648bd1176f5f6a); all in quadro_ricerca_ma/docs/prereg_seals/
---

# One rule, many assets: 20 classic futures rules, carry confirmation, five new strategies (October 2026)

## Question

Does one rule, applied without per-asset parameters to a fixed panel of 49 futures in 6 classes, earn a net return on
an equal-risk portfolio after costs? Rules from the literature: time-series momentum, EWMAC trend, carry (four
versions), Donchian/breakout, and combinations (R1.1-R6.4, 20 variants). Part D added five new strategies: value,
basis-momentum, skewness, betting-against-beta in futures, seasonality
(`quadro_ricerca_ma/PREREG_MULTI_ASSET.md:7-16, 60-75`; `quadro_ricerca_ma/risultati/multi_asset/DECISIONE_MULTI_ASSET.md:53-63`).

## What was pre-registered

- Plan sealed and committed with the scripts before any rule return was computed; universe fixed in the plan
  (`PREREG_MULTI_ASSET.md:3-5`). Exploration 2010-2021, confirmation A 1990-2009 and B 2022-2025, one read each, only
  for finalists.
- Criteria on the equal-risk portfolio: (1) IC95 lower bound of net Sharpe > 0; (2) p < 0.05 against the null;
  (3) correlation with the equal-risk long portfolio < 0.3; (4) positive in 2 of 3 thirds and in at least 4 of 6
  classes (confirmation-specific versions for A and B); (5) positive with doubled spread costs; (6) Holm on the
  finalists (`PREREG_MULTI_ASSET.md:88-99`).
- Power: a positive control plants a per-instrument Sharpe of 0.2 / 0.3 / 0.5 in block-bootstrapped panels; minimum
  detectable effect = lowest intensity with recovery ≥ 0.8, reported before confirmations
  (`PREREG_MULTI_ASSET.md:101-107`). Before the R3.4 confirmation seal the recovery was 0.95 / 0.99 / 1.00
  (`DECISIONE_MULTI_ASSET.md:15-16`).
- Costs: 2 ticks per side plus the IBKR commission of the standard contract; doubled (4 ticks) for criterion 5
  (`PREREG_MULTI_ASSET.md:80-86`).
- Amendment 2 (written after amendment 1's exploration, before any confirmation): two causal nulls, A (random signs
  with the rule's past long share) and B (P(+1) = 0.5); criterion 2 requires p < 0.05 against both
  (`quadro_ricerca_ma/PREREG_MULTI_ASSET_EMENDAMENTO_2.md:6-25`).

## What was run

Three exploration rounds of the 20 rules on 2010-2021: first-seal costs, amendment 1 (measured costs, buffer, filter),
amendment 2 (causal nulls) (`DECISIONE_MULTI_ASSET.md:41-45`). Then the two R3.4 confirmations and the Part D
exploration. Ledger: 20 rows (one per rule, the amendment-2 verdict; earlier rounds inside `metrics`), 2 confirmation
rows, 5 Part D rows with p (`pipeline_pulita/research/ledger_riconciliazione.md:170-174`). Counting each round as a
separate trial would add 40 (`ledger_riconciliazione.md:174`).

## Result

- **Exploration**: 0/20 in each of the three rounds; under amendment 2, R3.4 (sign of the 90-day EWMA carry) fails only
  criterion 4 (`DECISIONE_MULTI_ASSET.md:43-45`).
- **R3.4 confirmations** (`DECISIONE_MULTI_ASSET.md:18-33`): exploration net Sharpe 0.82 [0.25; 1.43]; confirmation A
  1990-2009 0.81 [0.36; 1.26], p 0.001 against both nulls, all five criteria; confirmation B 2022-2025 (29-instrument
  virgin sub-panel) 0.14 [−0.93; 1.20], p 0.037 against null A and 0.365 against null B, fails criteria 1, 2, 4.
- **Part D** (`DECISIONE_MULTI_ASSET.md:57-65`): no strategy passes; best is D3 skewness, net Sharpe +0.41
  [−0.13; +0.97]; Holm on the five rejects none.
- **Capital (descriptive)**: at 10 000 USD only 2-4 instruments in 2 classes are holdable with whole contracts, and no
  bond future is holdable up to 100 000 USD (`DECISIONE_MULTI_ASSET.md:75-84`).

## Verdict and by whom

Written inside the decision document: R3.4 "passa la conferma A … ma fallisce la conferma B … secondo le regole sigillate
R3.4 è chiusa" [passes confirmation A but fails confirmation B; under the sealed rules R3.4 is closed]; no other rule
reached the confirmations (`DECISIONE_MULTI_ASSET.md:3-5`); Part D: none passes, confirmations and Part E not done
(`DECISIONE_MULTI_ASSET.md:55`). No separate validator verdict; no model or effort recorded
(`ledger_riconciliazione.md:35-39`).

## Errata and deviations

- **Look-ahead in a null (amendment 1).** The random-sign null of amendment 1 used each instrument's long share over
  the whole evaluated period, future information; amendment 2 replaced it with causal nulls before any confirmation was
  opened (`PREREG_MULTI_ASSET_EMENDAMENTO_2.md:6-12`).
- **Declared deviation.** R3.4 went to the confirmations as the only candidate although it had failed criterion 4 in
  exploration, by the author's decision recorded in the confirmation plan (`DECISIONE_MULTI_ASSET.md:11-13`).
- Final audit of 2026-10-06: the 49-future universe was chosen today (survivorship, inflates A, not recomputable);
  confirmation A uses 2010-12 spreads for the 1990s (with doubled costs A stays 0.74); confirmation B has a data-source
  change in 2024-03, and restricted to one source it gives −0.10 [−1.50; 1.28]; verdicts unchanged
  (`quadro_ricerca/risultati/finale/AUDIT_FINALE.md:49-51`).

## What it does and does not show

- It shows one carry rule (R3.4) that held up on an older, unread period (1990-2009) and did not on 2022-2025, where
  rates lost; under the sealed rules it is closed.
- It shows none of the other 19 classic rules or the five Part D strategies passing the sealed exploration on this panel.
- It does not show that the panel could be traded at 10-15 thousand CHF: the capital table says it could not.
