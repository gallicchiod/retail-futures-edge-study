---
ledger_campaigns: ["pipeline_pulita · s06_selezione fase B · selezione dei trade con soglie fisse per lato sulle probabilità di d2: 4 regole × 4 coperture, misura g in unità a1 contro ingressi casuali a sessioni (max-T, R=1999) e controlli K2/K2c/K3"]
period: 2026-11-10..2026-11-10
instruments: [MNQ, MGC]
verdict: FALSIFIED
original_report: pipeline_pulita/research/s06_selezione/README.md (numbers in pipeline_pulita/research/s06_selezione/B_ESITO.md; stage closure in pipeline_pulita/docs/RAPPORTO_FINALE_GOAL_TRAIN_20261113.md)
original_verdict: pipeline_pulita/research/s06_selezione/B_validator/VERDICT.md
sealed_plan: "pipeline_pulita/research/s06_selezione/B_PIANO.md sha256 7a8a57c3828d7baf78c8fc3256de49410c91f35db8c8af5db60fb0f8606a1e6c, sealed 2026-11-10T21:15:36Z, commit 1386f4e7 (seal pipeline_pulita/docs/prereg_seals/s06_selezione__B_PIANO.sha256)"
---

# Stage 6 of goal_train: trade selection on top of the direction model

## Question

Given the direction model d2 integrated at Stage 5 (three classes: down, nothing, up) and the *when* model C1 of Stage 4,
is there a fixed selection rule that picks trades whose 30-minute move in the chosen direction beats chance and simple
controls, on MNQ and MGC (no direction model on MES)? (`pipeline_pulita/research/s06_selezione/README.md`;
`B_validator/VERDICT.md`, header.) Test folds 2019-2023; the 2024-2025 exam was not read (maximum timestamp 2023-12-29,
`B_validator/VERDICT.md`, section 1).

## What was pre-registered

From `B_PIANO.md` (sealed before any Stage 6 number; seal text in
`pipeline_pulita/docs/prereg_seals/s06_selezione__B_PIANO.sha256`):
- **Four closed rules**: O1 thresholds on the two class probabilities; O2 threshold on the margin "up minus down"; O3 gate
  of C1 plus direction of d2; O5 expected value of the move (`B_PIANO.md:41-42`). Thresholds are fixed, separate for buy
  and sell, set as **row quotas (5 % or 10 % per side)** from the internal-validation predictions only: **16 cells per
  market, family of 32 p**, max-T standardised per market, threshold 0.05 (seal text).
- Measure g = the move over 30 minutes in the trade's direction, in a₁ volatility units; entry at the open of the bar after
  the decision bar (t+1), exit at the close of bar t+30; no use of the decision bar's own open (`B_validator/VERDICT.md`, "causalità dell'esecuzione").
- Null K1: random entries with the same number of trades per year and side and the same minute of session, **R = 1 999**;
  controls K2 ("always down in agitated moments"), K2c, K3 (drift).
- Gate A1-A6 (`B_validator/VERDICT.md`, section 6): A1 effect Ē ≥ δ* (**δ* = 5 % of the scale ŝ**) with IC95 lower bound > 0;
  A2 corrected p ≤ 0.05; A3 stability over years; A4 beats K2, K2c, K3; A5 frequency; A6 optimism (WFE) on the winner only.
- Power ≥ 60 % required; declared at seal ≥ 82 % against the literature (`B_validator/VERDICT.md`, section 1).

## What was run

Run `B_53b3ee1`, 2026-11-10 22:14-22:21 UTC; first real data opened at 22:16:18 after green canaries; a first launch had
failed in an auxiliary unit and was archived, identical at the bit on every number (`B_validator/VERDICT.md`, section 1).
42 ledger rows (`B_validator/VERDICT.md`, section 10).

## Result

All from `B_validator/VERDICT.md`, section 6 (validator recomputation, identical to the executor's):

| | MNQ | MGC |
|---|---|---|
| cells with A1 (effect) | 0 of 16 | 0 of 16 |
| highest Ē/ŝ (cell O5_5_5) | 0.0200 against 0.05 sought | 0.0153 against 0.05 sought |
| highest upper IC95 bound of Ē/ŝ | 0.0418 | 0.0431 |
| cells with A2 (p ≤ 0.05) | 5 | 0 (minimum p 0.19) |
| cells with A3 | 3 | 0 |
| cells with A4 | 0 | 0 |
| admissible cells A1-A5 | none | none |

- The effect sought is **excluded at 95 % in all 32 cells**; a smaller effect of about one third remains compatible on MNQ
  (O2 and O5 cells with Ē/ŝ 0.012-0.020 and IC95 above zero), it does not beat K2 and weakens in 2023; on MGC nothing is
  distinguishable from chance (`B_validator/VERDICT.md`, "Come si legge questo «no»").
- Power a posteriori against δ*: 67-100 % (same paragraph); Ē/ŝ is below the a-posteriori MDE80 in every cell.
- Money (information): at taker costs the net is **negative in all 32 cells**; under an optimistic maker assumption it is
  positive in 6 MNQ cells and none on MGC (`B_validator/VERDICT.md`, "Soldi").
- Cumulative Holm (information): the p floor 1/2 000 lies above the rank-1 thresholds of the two perimeters (179 and 840
  trials), so no cell could pass it by construction (`B_validator/VERDICT.md`, section 6, last paragraph).

## Verdict and by whom

**FALSIFIED** — validator, final verdict on Fable 5.2, effort high; recomputation in the same session on Fable 5.1; no
Opus fallback; 2026-11-10/11 (`B_validator/VERDICT.md:3`, header table). Mechanical outcome §7.6 (1) in both markets:
"selection with fixed thresholds does not beat chance or the simple controls on MNQ and MGC within the power". The author
confirmed FALSIFIED on 11/11 (ERRATA 63). Stage 6 was suspended with Stages 7-10 on 12/11 and closed without further
execution on 13/11 (`pipeline_pulita/docs/PIANO_PROGETTO.md:78`).

## Errata affecting it

- **ERRATA 63** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md:1046-1057`): canary 8 (optimism of the choice) asked for an
  effect d = 1.0 not reachable in the simulated world; the executor changed it on its own (rho = 3.0) and picked the
  "lucky year" after development trials instead of asking for a sealed amendment. Replaying it for every year, the validator
  found it green only with 2019 and 2021: the official green was a chosen outcome, so **canary 8 does not count as a proof**
  (`B_validator/VERDICT.md`, sections 2-3). No effect on the outcome: canary 8 tests A6, which applies only to a cell passing
  A1-A5, and all 32 fail A1. Rule adopted by the author: every canary change goes through a sealed amendment written before
  real data.

## What it does and does not show

- It shows that, with the Stage 5 direction model and fixed-quota thresholds, none of 32 tested selection rules on MNQ and
  MGC bars 2019-2023 reaches the pre-declared effect of 5 % of the move scale, with enough power to say so.
- It does not exclude a smaller effect on MNQ (about one third of δ*), which the sealed threshold was not designed to accept
  and which is negative after taker costs.
- A6 (walk-forward optimism) and the WFE remain unproven because canary 8 was invalid. Nothing here concerns the 2024-2025
  exam or other selection families (Stage 7 entry/exit rules were never started).
