---
ledger_campaigns: ["gold_prediction registry · ANALISI_INVERSA"]
period: 2026-09-18..2026-09-18
instruments: [MGC, gold options (OG)]
verdict: FALSIFIED (A2 at 15 minutes; part B hedged short volatility); 1 hour INCONCLUSIVE for power; registry status failed
original_report: gold_prediction/docs/research_reports/INVERSA_ORO_PARTE_A_20260918.md
original_verdict: gold_prediction/docs/VERDETTO_ANALISI_INVERSA_ORO_20260918.md
sealed_plan: gold_prediction/research/proposals/inversa_oro_a23_DISEGNO.json (A2/A3 design hashed before the first number; sha256 3d82aef65637eb89c3bc0f3401022b055015d6c7859ca82ff468be61f58a32e4 computed on the current file, the verdict quotes the prefix 3d82aef6). A1 descriptive; B not pre-registered as a separate design.
---

# Inverse analysis on gold (from the money to the information) and hedged short volatility

## Question

Instead of asking "does feature X predict direction", start from the money: where is the profit that a perfect
oracle would have made, and does anything observable announce it? Second part: does a systematic **hedged**
short-volatility position on gold options pay, after the naked version had failed the day before
(gold_prediction/docs/VERDETTO_ANALISI_INVERSA_ORO_20260918.md:1-6, :46-51).

## Pre-registration

A1 is descriptive. A2 and A3 have a design file hashed before the first number (…:5-6). Part B reused the cached
option quotes (Databento bbo-1s, 2025-05 to 2026-05, 261 expiries) and MGC raw data for settlement; no purchase
(…:3-4). Data: gold v2, 70 features, discovery 2024-06 to 2025-05.

## What was run

- A1: the "wall" by horizon -- accuracy needed to break even and to make +20 %/year (…:10-16).
- A2: walk-forward classifier of "good" trades, per side; feature screening with Bonferroni over 70 (…:23-35).
- A3: grouping of good moments by clock buckets and long-minus-short asymmetry (…:37-44).
- B: iron butterfly with adjacent wings (the only hedge first thought available), then wings at about 1 sigma found
  already cached by the validator (…:46-65).
- Adversarial validation with own code: gold_prediction/research/runs/inversa_oro/VALIDAZIONE_INVERSA.md (15 findings),
  cited at …:77-78.

## Result

A1 (…:10-16): break-even accuracy acc* 0.564 at 15 minutes, 0.532 at 1 hour, 0.516 at 4 hours, 0.505 at one day;
accuracy needed for +20 %/year 0.570 / 0.546 / 0.543 / 0.563. The perfect-oracle figures are large (+1 456 %/year at
15 minutes) but at 56 % accuracy one still loses at 15 minutes. Annualisation corrected by the validation (first
version low by 19 %) (…:17).

A2 (…:25-35):
- 88.6 % of 15-minute trades are profitable from one of the two sides, so "good vs rest" is about 90 % a direction
  classifier.
- Top decile of the walk-forward "good" classifier at 15 minutes: net per trade negative on both sides, with the 95 % CI
  below zero, about minus the cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]; hit 0.499 / 0.485 against acc* 0.549; power against
  the cost 0.88 / 0.94 -> FALSIFIED at 15 minutes; 1 hour INCONCLUSIVE (power 0.23-0.28); 4 hours not measured (n 123).
- Feature side: "good from either side" = clock + volatility (AUC 0.61-0.64); at 15 minutes four highly correlated
  mean-reversion features change sign between long and short -- the same 15-minute mean reversion already falsified
  as a rule -- and as a one-feature rule it loses the whole cost in sample.

A3 (…:39-44): 32 / 13 / 1 buckets beyond Bonferroni at 15 min / 1 h / 4 h for "good from either side" (clock:
New York morning, regular-session open); long-minus-short asymmetry: 0 buckets at 15 minutes and 1 hour; the hourly
asymmetry correlates 0.92-0.99 with 2P(up)-1, i.e. it is drift.

B (…:53-65): with adjacent wings the structure loses -5.4 USD/oz [-6.5; -4.5] after excluding phantom wing quotes in
crashes; with wings at about 1 sigma -6.7 USD/oz [-10.1; -3.1] (random instants) and -10.7 [-18.6; -4.2] (events). The
loss is the spread of the four legs and realised volatility above implied in the period. Spreads and book depth were
measured on the vendor's option quotes (Databento) and are not republished here.

Project count: 5 064 readings, 0 surviving (…:77).

## Verdict

A2 FALSIFIED at 15 minutes, B FALSIFIED; registry status `failed`, verdict FALSIFIED for `inversa_oro_a23_20260918`
(gold_prediction/config/strategies/registry.json). Written by the session coordinator; the validation agent confirmed
the partial verdicts and corrected three of the coordinator's claims (…:77-78).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Corrections recorded in the verdict (9 lines in
gold_prediction/docs/log_errori_agenti.md, …:77-78): the A1 annualisation (low by 19 %); the claim that the A2 region
"is the volatility decile" (overlap only 13-24 %); in B, the first -8.4 USD/oz reading was contaminated by phantom wing
quotes; the adjacent-wing cell had already been read on 05/09; and 1-sigma wings were already cached, so no purchase
was needed (…:28-30, :58-62).

## What it shows and what it does not

- Shows: on gold over the 2024-2025 discovery, the money exists behind an accuracy wall of 53-56 % at 15 minutes to 1
  hour; observable features announce **when** (energy, clock) but not **which side** at a size worth the cost.
- Shows: short volatility on gold options, naked or hedged, lost in the period with realised above implied.
- Does not show: the 1-hour direction (not demonstrated, power 0.23-0.28), the 4-hour horizon (not measured), or
  volatility selling on equity indices (out of perimeter) (…:31, :75). Bitcoin: only A1 was computed, confirming the
  same wall with 3.3x cost (…:79-80).
