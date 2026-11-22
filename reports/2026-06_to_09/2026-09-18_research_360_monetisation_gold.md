---
ledger_campaigns: ["gold_prediction registry · RICERCA_360"]
period: 2026-09-17..2026-09-17
instruments: [MGC, gold options (OG), pool of gold, bitcoin, ES, NQ, RTY for road 4a]
verdict: FALSIFIED (roads 1, 2, 4a); roads 3 and 4b closed by prior measurement and arithmetic; road 5 not opened (registry status failed for 4 variants)
original_report: gold_prediction/docs/research_reports/STRADA1_ORO_CATALOGO_V2_20260917.md; STRADA2_ORO_VENDITORE_VOL_20260917.md; STRADA4A_ORO_SESSIONE_V2_20260917.md; STRADA4A_POOL_SESSIONE_V2_20260917.md (all in gold_prediction/docs/research_reports/)
original_verdict: gold_prediction/docs/VERDETTO_RICERCA_360_ORO_20260917.md; gold_prediction/docs/VERDETTO_STRADA1_ORO_CATALOGO_V2_20260917.md
sealed_plan: design files hashed before the first number -- gold_prediction/research/proposals/strada1_oro_catalogo_v2_DISEGNO.json (sha256 d5d4081f433a5f10a6dbeb7b022fc29e22ca14aae326457bb58c5fda0577d31d); strada2_oro_venditore_vol_DISEGNO.json (c97c4f69aa0bbf148ba7df27fd84d26a2b1bae1aebf8ff5642ead69f51d0bd5f); strada4a_oro_sessione_v2_DISEGNO.json (a4a07937e02ef8ecffd22d94853efe456d4524c3b71a952c12c27f734bd965d9); strada4a_pool_sessione_v2_DISEGNO.json (39749d7f4b3376563fcad838d5e4505a0bc828d85ce414c753cdf99079cd6c56). Full sha256 computed on current files.
---

# "360-degree" search for a monetisable method on gold (five roads)

## Question

With the data on disk, is there any way to make money on gold **in both directions**? Five roads were ordered from
the cost and the literature (a "margin map"): extended features, session effects, short volatility, calendar spread
/ basis, combination of weak signals, and a sequence model only if a weak signal survived
(gold_prediction/docs/VERDETTO_RICERCA_360_ORO_20260917.md:1-5, :9-16).

## Pre-registration

Each executed road had a design file hashed before its first number, one run, and an adversarial veto with own code
(…VERDETTO_RICERCA_360_ORO_20260917.md:4-5). Road 1 declared 48 E1 delta-AUC readings and 144 E2 readings on the
v2 gold data, discovery 2024-06 to 2025-05 (70 502 five-minute bars) (gold_prediction/docs/VERDETTO_STRADA1_ORO_CATALOGO_V2_20260917.md:3-8).
Road 4a was a BH family at q 0.10 (…RICERCA_360_ORO_20260917.md:12).

## What was run

| road | hypothesis (literature cited in the source) | outcome | deciding number | power |
|---|---|---|---|---|
| 1 extended features | 42 new features (microstructure, complexity, realised vol, minute momentum, regime, calendar) move direction | FALSIFIED | E2 0/144; E1 "pass" = the clock (0/24 without calendar); direction AUC 0.50-0.51 | 0.96-1.00 at 15-60 min |
| 4a session effects | intraday momentum, overnight/day, fixing, hour seasonality | FALSIFIED (0/22 gold; pool: 1 pass that falls at the drift gate) | intraday momentum upper 90 % CI +0.012 % (gold) against 0.03 % in the literature | 0.91-0.94 gold |
| 2 short volatility | short ATM straddles/strangles at 1-6 days collect the variance premium | FALSIFIED | primary -8.15 USD/oz, CI [-15.3; -1.7]; RV/IV 1.17 | MDE80 10.5 USD/oz |
| 3 calendar spread / basis | basis predicts return | closed by earlier measurement (P7) + arithmetic, not re-run | a-priori power 0.16 gold, 0.07 bitcoin | -- |
| 4b weak-signal combination | k signals add up | closed by arithmetic | would need about 4 non-redundant signals of class 0.10; at most 2 exist | -- |
| 5 sequence model | only with a reproducible weak signal | not opened | -- | -- |

Source: gold_prediction/docs/VERDETTO_RICERCA_360_ORO_20260917.md:11-16.

## Result

- Road 1 detail: E1 passes 10/48 in letter; without the three calendar columns 0/24; against "normalised sigma +
  hour of day" 0/24; the 42 new features add no direction (…VERDETTO_STRADA1_ORO_CATALOGO_V2_20260917.md:14-16).
  E2: 2/144 candidates in letter at 240 minutes, explained by drift ("always long" passes the same rule in 34/48
  phases) (…STRADA1:15). MDE80 0.571 / 0.557 / 0.549 / 0.551 at 15/30/60/240 min, power 1.00/1.00/1.00/0.27 (…STRADA1:18).
- Road 2: the realised volatility beat the implied in the period; the P&L is correlated +0.52 with gold's return,
  i.e. a short position on crashes; three one-day crashes account for the whole sign (…RICERCA_360_ORO_20260917.md:13).
- Road 4a: the raw candidates live in 10 days out of 200 and their out-of-sample period had already been read by
  earlier campaigns (P2, RG F2) (…:12, :28-29).
- Project count: 3 618 readings of the candidate rule, 0 surviving validation (…:18).
- Cost wall by horizon: 53-58 % accuracy needed at 15-60 minutes, 50.6 % at one day (…:22-23).

## Verdict

Written by the session coordinator with the vetoes of the validation agent; registry status `failed`, verdict
FALSIFIED for `strada1_oro_catalogo_v2_20260917`, `strada4a_oro_sessione_v2_20260917`,
`strada4a_pool_sessione_v2_20260917`, `strada2_oro_venditore_vol_20260917` (gold_prediction/config/strategies/registry.json).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Road 1 recorded agent errors in
gold_prediction/docs/log_errori_agenti.md: the first report used the wrong verdict formula and attributed the
delta to "the 42 new features" when it was 3 calendar columns; the candidate rule did not exclude drift and was
corrected in code (a one-sided reading must beat "always that side in the cell"); E3 was started on non-candidates;
the 240-minute delta-AUC standard error was underestimated in the design (0.015 vs 0.030)
(…VERDETTO_STRADA1_ORO_CATALOGO_V2_20260917.md:34-37).

## What it shows and what it does not

- Shows: on gold over 12 months of 2024-2025, extended bar features, session effects and short short-dated
  straddles did not produce a direction or premium above cost; the only robust fact is the clock, which concerns
  energy, not direction (…RICERCA_360_ORO_20260917.md:24-25).
- Does not show: portfolio-level trend and carry over 20-50 markets and decades (needs a wider universe), long
  1-minute histories, or anything about bitcoin road 1 (not re-run) (…:36-40).
- Road 3 and 4b are closed by arithmetic and earlier measures, not by a new test.
