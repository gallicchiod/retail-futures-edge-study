---
ledger_campaigns: ["gold_prediction registry · 5_TECNICHE"]
period: 2026-09-17..2026-09-18
instruments: [MGC, MBT]
verdict: FALSIFIED (5/5 techniques on gold, 5/5 on bitcoin; registry status failed for 6 variants)
original_report: gold_prediction/docs/research_reports/TECH1_ORO_CONFORMAL_20260917.md, TECH2_ORO_CODE_20260917.md, TECH3_ORO_POLICY_20260917.md, TECH4_ORO_REPR_20260918.md, TECH5_ORO_TRANSFORMER_20260918.md, TECH_1_5_BTC_20260918.md (all in gold_prediction/docs/research_reports/)
original_verdict: gold_prediction/docs/SINTESI_5_TECNICHE_ORO_20260918.md; gold_prediction/docs/SINTESI_5_TECNICHE_BTC_20260918.md
sealed_plan: one design file per technique and asset, hashed before the run -- gold_prediction/research/proposals/tech1..tech5_{oro,btc}_*_DISEGNO.json; e.g. tech1_oro_conformal_DISEGNO.json sha256 cd1c713d06779d538d6abe6540a7901cde77ccc90700c8bbc24c5bd8af2b2ee5, tech5_oro_transformer_DISEGNO.json sha256 5c10daaca7a9a76b00fc7d89cd55ab0664ef40cd20dacfcbea6e2a7e9e5846d1 (sha256 of the current files; all ten listed in the same folder)
---

# Five techniques never tried before, gold then bitcoin

## Question

The author asked for five techniques not yet tried in the project that could produce a **bidirectional**
system on the current data, and to "find the best one, adapt and retest" rather than stop at a go/no-go. The rule set
in the roadmap: an adaptation is a new sealed design and is counted, never a tweak after seeing a number
(gold_prediction/docs/SINTESI_5_TECNICHE_ORO_20260918.md:3-5).

## Pre-registration

Per technique: design sealed by a research agent, one run by a signal agent, veto with own code by a validation agent
(bit-level reproduction, new seeds, sampling phases, altered future), errors logged (…SINTESI_5_TECNICHE_ORO_20260918.md:6-8).
Data: gold v2, discovery 2024-06 to 2025-05, 70 502 five-minute bars, 70 catalogue features; out-of-sample and holdout
never read (…:5-6). Bitcoin was run only after the gold synthesis, as a compact replica with discovery 2024-11 to
2025-08 and new seeds (gold_prediction/docs/SINTESI_5_TECNICHE_BTC_20260918.md:3-5).

## What was run

| # | technique | readings (gold) |
|---|---|---|
| 1 | conformal prediction with abstention | 216 |
| 2 | direction of the tails (classifier trained only on large moves) | 216 |
| 3 | direct policy optimised on net P&L (cross-entropy method, linear and MLP) | 18 |
| 4 | self-learned representations (autoencoder, contrastive, random-kernel control) + gradient boosting | 162 |
| 5 | light causal transformer with auxiliary heads | 108 |

Source: gold_prediction/docs/SINTESI_5_TECNICHE_ORO_20260918.md:14-18.

## Result

Gold (…SINTESI_5_TECNICHE_ORO_20260918.md:14-20):
- T1: conformal singletons behave like coin flips; the 2 BH survivors are the 15-minute reversal (hit 0.518 vs acc*
  0.563, net < 0 with CI) and fall without the 3 calendar columns.
- T2: tail probability is predictable (AUC 0.71-0.80, i.e. sigma and clock), but the direction of true tails has AUC
  0.507 [0.492; 0.521] at 15 minutes.
- T3: linear policy gross +29 %, net negative after costs [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]; the apparent gross timing residual was the best of
  4 seeds (3 new seeds negative). Power only against Sharpe >= 2.
- T4: the three learned representations sit below the hand-made 70 features at 15 minutes (CI90 < 0).
- T5: does not beat the GBM at any horizon (delta +0.002 / -0.005 / +0.016, CI includes 0).
- 720 readings in this delegation, 0 surviving candidates; project total 4 338 readings, 0.

Bitcoin (…SINTESI_5_TECNICHE_BTC_20260918.md:10-16):
- T1 0/216, T2 0/216, T4 0/162 surviving; T3 policy -136 % over 8 months (gross negative as well); T5 learned poorly
  (train AUC 0.55-0.80, test 0.45-0.52).
- 720 readings, 0 candidates; project total 5 058 readings, 0 surviving.
- Round-trip cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]; acc* 0.58 / 0.54 / 0.52 at 15 minutes / 1 hour / 4 hours (…BTC:6).

The one convergent fact: five structurally different selectors land on the same 15-minute microstructure reversal on
gold, hit 0.515-0.541, while the cost wall at 15 minutes is 0.56-0.57; as an entry-timing tweak to the long system it
would be worth 0.01-0.05 % a year, below every MDE (…ORO:24-28). On bitcoin the reversal is weaker (hit 0.51, p
0.02-0.03), 6-7 points below the wall (…BTC:19-20).

## Verdict

FALSIFIED for all five techniques on both assets (T5 on gold: "closed/falsified" by mandate). Written by the session
coordinator after the validation agent's veto; registry status `failed` for `tech1`..`tech5_oro_*_20260917` and
`tech_1_5_btc_20260918` (gold_prediction/config/strategies/registry.json). No adaptation was triggered: each was
evaluated on the numbers and rejected (…ORO:14-18, column "adattamento v2").

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Seven new lines in gold_prediction/docs/log_errori_agenti.md
for gold and seven for bitcoin, including a x100 unit error in the bitcoin report on the T3 training objective
(corrected) and an inert ninth refit on the last bar (corrected in code); no causality defect found
(…ORO:8; …BTC:16-17).

## What it shows and what it does not

- Shows: on MGC and MBT, over the 2024-2025 discovery windows, none of the five techniques gives a bidirectional
  system above cost; promising "adaptations" were almost always a lucky seed or sampling phase (…ORO:32-33).
- Shows a method lesson: conformal intervals under-cover on gold and over-cover on bitcoin in the following month --
  the volatility drift breaks exchangeability (…ORO:34; …BTC:10).
- Does not show: results on other data (wider universe, long 1-minute history) or on out-of-sample periods, which were
  never read. Bitcoin 4-hour readings with positive net CI exist (4 of them) but at power 0.1-0.3 and with contradictory
  signs: not detected rather than absent (…BTC:21).
