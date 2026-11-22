---
ledger_campaigns: ["pipeline_pulita · s04_quando fase B (B3) · il quando oltre la volatilità: base ricca 59 contro 101 (C2) e TOP-15 contro TOP-15 di sola volatilità (C3 vs C1_15), griglia 16, null Bernoulli dalla volatilità calibrata R=199"]
period: 2026-11-05..2026-11-05
instruments: [MNQ, MES, MGC]
verdict: "FALSIFIED (phase B, plan B3); integration of C1 into goal_train: CONFIRMED (integration proof only)"
original_report: pipeline_pulita/research/s04_quando/C_RAPPORTO.md
original_verdict: pipeline_pulita/research/s04_quando/B3_validator/VERDICT.md; integration pipeline_pulita/research/s04_quando/DEFINITIVO_validator/VERDICT.md
sealed_plan: "pipeline_pulita/research/s04_quando/B3_PIANO.md sha256 989ef38d01f512f8ffc1eb2d3c99ba893cf8ddc48fd57fd14825b2a0aa8f0567, sealed 2026-11-03T21:56:14Z (seal pipeline_pulita/docs/prereg_seals/s04_quando__B3_PIANO.sha256); superseded plans B_PIANO.md e1b87f5d… and B2_PIANO.md 6a204868…"
---

# Stage 4 of goal_train: the "when" model

## Question

Does a model of **when** a large move happens (label Q_h30_k075 from Stage 3: a 30-minute excursion of at least 0.75
volatility units) add anything **beyond a rich volatility base**, and by how much? Judged without money, on MNQ, MES, MGC
bars, five yearly test folds 2019-2023 (`pipeline_pulita/research/s04_quando/C_RAPPORTO.md`, "La risposta";
`B3_validator/VERDICT.md`, header). The 2024-2025 exam was not read.

## What was pre-registered

- Candidates (seal text of `pipeline_pulita/docs/prereg_seals/s04_quando__B_PIANO.sha256`, carried into B3): **C1** GBM on
  a rich base of 59 columns (volatility, clock, calendar); **C2** = C1 plus the 42 technical-indicator columns of the
  pipeline (101); **C3** = top-15 SHAP columns among the 101, chosen on each fold's training data only; **C1_15** = top-15
  among the 59; **C4** = logistic regression on the 59. 16-cell hyperparameter grid; isotonic/Platt calibration.
- Main measure Δ₂ = AUC(C2) − AUC(C1) and, at equal capacity, Δ₃* = AUC(C3) − AUC(C1_15). Null: Bernoulli labels drawn
  from the calibrated volatility model, **R = 199** replicas, maximum over the **6 comparisons** (3 markets × 2)
  (ledger campaign name; `B3_validator/VERDICT.md`, "The answer").
- Gate (section 7): p ≤ 0.10, **Δ̄₂ ≥ 0.015**, 4 of 5 folds above the null's q95, ΔBrier ≤ 0; kill K1 if no comparison
  passes (`B3_validator/VERDICT.md`, "Verdict" and `mancante_per_CONFIRMED`).
- Power: 98 % against 0.015 declared by the plan; a-priori MDE80 0.011 (`B3_validator/VERDICT.md`, "Verdict" and "The
  answer"). The 0.015 threshold has no economic derivation: it was the proposer's proposal, sealed on 31/10
  (`C_RAPPORTO.md`, revisore notes).

## What was run, including the first return

1. **Plan B** (sealed 2026-10-31) was replaced, before any phase-B data, by **plan B2** (sealed 2026-11-02T17:59:25Z)
   (`s04_quando__B2_PIANO.sha256`).
2. **B2 stopped at the canaries**: run `B2_ec67159`, 15 canary units on simulated walks, kill K2 fired on canary 6 (mean of
   the z of Δ₃ above the null, p_mean 0.005 against a kill threshold ≤ 0.01) and canary 7 (calibration slope outside
   [0.9, 1.1] on MES for every calibrator); **no real data opened** (`B2_BLOCCO.md`). An independent diagnosis by the
   validator (Opus 5.5) found the cause of canary 6 in the null generator, which drew labels from a probability calibrated
   on the 59-column C1 and so penalised the 15-column candidate; it also found a silent-skip defect in the E1 label check
   (`DIAGNOSI_B2_CANARINI.md`; ERRATA 53 (a)-(b)).
3. **Plan B3** (sealed 2026-11-03T21:56:14Z) is a new plan, not an amendment; the project counts B2 → B3 as the **first
   return** of Stage 4 (`pipeline_pulita/docs/PIANO_PROGETTO.md:76`; `C_RAPPORTO.md` calls option 3 "the second and last"
   return). Run `B3_f8d85f4`, manifest 2026-11-03T22:30Z, finish 2026-11-05T07:37Z (`B3_validator/VERDICT.md`, header).
   12 ledger rows (6 comparisons + 6 informative).

## Result

| market | Δ̄₂ = C2 − C1 (IC95) | Δ̄₃* = C3 − C1_15 | AUC of C1 |
|---|---|---|---|
| MNQ | +0.0023 [+0.0017, +0.0031] | +0.0006 | 0.8642 |
| MES | +0.0025 [+0.0017, +0.0032] | +0.0014 | 0.8527 |
| MGC | +0.0012 [+0.0008, +0.0016] | +0.0004 | 0.8387 |

Source: `B3_validator/VERDICT.md`, "The answer" table and per-candidate table (validator recomputation).

- All six p sit at the floor 1/200; observed z ≥ 5.9 against a largest null max-z of 3.47: the increments are real but
  0.001-0.003 AUC, at most 0.0032 at the upper IC95 bound, one fifth to one tenth of the 0.015 threshold
  (`B3_validator/VERDICT.md`, "The answer").
- At equal capacity C3 does not beat the full base C1; the logistic C4 is within ±0.0014 of C1 (same section).
- C1 alone is well calibrated (ECE 0.012-0.016) and in the 10 % most confident predictions the large move arrives 91-97
  times in 100 against a base rate of about 42 % (`C_RAPPORTO.md`, "La parte prevedibile"); SHAP ranks time-of-day
  volatility, realised volatility over 30 and 120 minutes and minutes from open/to close highest (same file).
- In 2022 the increment is negative on MES and MGC (`C_RAPPORTO.md`, "La risposta").

**Choice and integration.** The author chose C1 ("the when is a volatility model") on 05/11; C1 was integrated into
goal_train and regenerated from scratch to stage 4v at the bit on GC, ES, NQ, AUC of C1 0.8642 / 0.8527 / 0.8387 as in B3
(`PIANO_PROGETTO.md:76`; `DEFINITIVO_validator/VERDICT.md`, "Verdict").

## Verdict and by whom

- **FALSIFIED** — validator on Fable 5.1, effort high, 2026-11-05: measure valid, power sufficient, the gate does not pass in
  any of the six comparisons, kill K1 fires (`B3_validator/VERDICT.md:1-16`).
- **CONFIRMED** for the integration — validator on Fable 5.1, 2026-11-06: it confirms the faithful regeneration, "not any
  edge: the scientific verdict of Stage 4 remains FALSIFIED" (`DEFINITIVO_validator/VERDICT.md`, "Verdict").
- revisore-critico (Fable 5.1): NON CONFORME only on documentation and a red test, fixed on 05/11; confirms the "no"
  (`C_RAPPORTO.md`, header). Pre-integration review: CONFORME under conditions D1-D3 (`PIANO_PROGETTO.md:76`).

## Errata affecting it

- **ERRATA 53** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md:863-909`): (a) canaries 6-7 of B2 (above); (b) a label check
  that skipped silently when a file was missing, fixed in B3; (c) **the null was about 27 times narrower than the plan
  assumed** (σ about 1·10⁻⁴ against 0.0036), so the p-value and fold conditions pass with any non-zero increment and only
  the effect threshold decided; (d) a memory overshoot not written in the run decisions; (e) a sentence of the validator's
  verdict wrongly called a 60-row table empty; (f) a test left red by the ledger commit. No number of the verdict changes.
- **ERRATA 56-57** (`ERRATA.md:934-970`): integration needed a sealed path amendment because two frozen files changed sha
  while being moved; the replica null of `--repliche` was realigned to whole-session permutation.
- **ERRATA 59-60** (`ERRATA.md:985-1027`): the single-thread pin of the GBM did not take effect in Stages 3-4; outputs were
  identical at the bit anyway, which is an empirical fact on these outputs, not a property.

## What it does and does not show

- It shows that on MNQ, MES, MGC bars 2019-2023 the predictable part of "a large move within 30 minutes" is volatility,
  clock and calendar: 42 technical indicators add 0.001-0.003 AUC on top of a 59-column volatility base.
- The result is a FALSIFIED of a sealed hypothesis with a stated effect threshold (0.015 AUC), not a statement that the
  indicators carry no information: the increment is measured and non-zero, just small.
- No money, no exposure benchmark, no costs enter Stage 4; nothing here bears on profitability. The exam 2024-2025 was not
  used.
