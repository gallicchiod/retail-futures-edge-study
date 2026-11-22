---
ledger_campaigns: ["pipeline_pulita · s05_quanto_verso fase B · verso oltre la volatilità: 132 colonne (base ricca 59 + 93 indicatori) contro base ricca, candidati V/RVF/TB, quattro architetture, quanto M_h30, null Bernoulli dalla base-verso R=199", "pipeline_pulita · s05_quanto_verso sweep · d2 (tre classi, V_h30_k100) su MNQ e MGC e quanto M_h30 a 59 colonne sui tre mercati: griglia a tre livelli, plateau esteso-completo, 0 p", "pipeline_pulita · s05 ritorno 1 · tre tecniche (flusso degli ordini, quando sul sistema lento, regime dal VIX)"]
period: 2026-11-07..2026-11-11
instruments: [MNQ, MES, MGC]
verdict: "phase B: CONFIRMED (3 of 7 cells: MNQ/V_h30_k100, MGC/V_h30_k100, MGC/TB_u1_H30); sweep: CONFIRMED (PARI in 5 of 5); return 1: T1 not run (counts as failed), T3 FALSIFIED, T2 INVALID as published (descriptive, 'not detectable with 5 years' on the validator's recomputation)"
original_report: pipeline_pulita/research/s05_quanto_verso/RAPPORTO_STADIO5.md; pipeline_pulita/research/s05_quanto_verso/C_RAPPORTO.md; pipeline_pulita/research/s05_quanto_verso/ritorno1/RAPPORTO_RITORNO1.md
original_verdict: pipeline_pulita/research/s05_quanto_verso/B_validator/VERDICT.md; pipeline_pulita/research/s05_quanto_verso/SWEEP_validator/VERDICT.md; pipeline_pulita/research/s05_quanto_verso/DEFINITIVO_validator/VERDICT.md; pipeline_pulita/research/s05_quanto_verso/ritorno1/B_validator/VERDICT.md
sealed_plan: "phase B pipeline_pulita/research/s05_quanto_verso/B_PIANO.md sha256 02f501ad5674a783417b31841e4869ced927e986dd09f00d7a5b5321f793c6d0 (sealed 2026-11-05T23:22:06Z, notes NOTA 1, AGGIUNTA, NOTA 2); sweep SWEEP_PIANO_v2.md sha256 11dd7c82025475e7b14c0eb43b65c95288d806205d3567c5a132422a7040aa42 (2026-11-07T17:53:52Z); return 1 ritorno1/B_PIANO.md sha256 c3c03769f936dc0c609818baddde1abbc0be566f29f2b7f80871abfd71e3e9de with NOTA_7_7.md e01d6397… (2026-11-11T22:46:17Z); seals in pipeline_pulita/docs/prereg_seals/s05_quanto_verso__*.sha256"
---

# Stage 5 of goal_train: models of "how much" and "direction", fine sweep, and return 1

## Question

Do the 93 technical indicators of the pipeline carry **direction** information beyond volatility, clock and calendar,
and which model of **how much** (move size) should feed the later stages? Judged without money on MNQ, MES, MGC bars,
yearly test folds 2019-2023 (`pipeline_pulita/research/s05_quanto_verso/B_validator/VERDICT.md`, "La risposta").
Return 1 then asked whether three further techniques (order flow, the *when* applied to the slow system, a VIX regime)
could rescue the 30-minute direction on the Nasdaq. The 2024-2025 exam was not read (maximum timestamp 2023-12-29 in
every verdict).

## What was pre-registered

- **Phase B** (`B_PIANO.md`, sealed before any Stage 5 number; seal text in
  `pipeline_pulita/docs/prereg_seals/s05_quanto_verso__B_PIANO.sha256`): inputs 132 columns = the 59-column rich base of
  Stage 4 + 69 of the 93 indicators + 4 pivots; direction candidates V_h30_k100, RVF_h30, TB_u1_H30 (gold); main measure
  Δ_v = AUC(132) − AUC(59) with an **effect threshold of 0.02**, p as second condition; **family of 7 p**; Bernoulli null
  from the direction base, **R = 199**; four architectures; the how-much model M_h30. Gate 7.2: Δ̄_v ≥ 0.02 with IC95 above 0,
  p ≤ 0.10, 4 of 5 folds, beats the constant rule and "always short" on large moves (`B_validator/VERDICT.md`,
  "Verdetto"). Power: a-priori minimum 62 % (same section).
- **Sweep** (`SWEEP_PIANO_v2.md`; v1 and a canary-only amendment preceded it, `SWEEP_validator/VERDICT.md`, header):
  extended vs complete level, plateau gate, no new p (family 0); MDE80 a priori 85 % for d2 (same file, "Verdetto").
- **Return 1** (`ritorno1/B_PIANO.md`, sealed 2026-11-11T22:46:17Z): T1 order flow on MNQ, to be bought only if a power
  step P0 on 2017-2018 data reached 80 %; T3 d2 + previous-day VIX on MNQ against controls K2, K2c, K3; T2 descriptive
  (*when* on the slow system, MES and MGC). Rule 7.6: if T1 and T3 both fail, the 30-minute direction on the Nasdaq is
  closed (`ritorno1/B_validator/VERDICT.md`, header).

## What was run

- Phase B run `B_adfe43b` (2026-11-06/07), 91 ledger rows (`B_validator/VERDICT.md`, header; ERRATA 58).
- After the author's decision of 07/11 (direction V_h30_k100 on MNQ and MGC with the three-class architecture d2; no
  direction on MES; how much on the 59 columns, an autonomous choice), the fine sweep `SWEEP_f920494` ran in 3 h 56
  (`RAPPORTO_STADIO5.md`, sections 2-3 and 6), 435 informative ledger rows with p = 1.
- Integration into goal_train and regeneration from scratch on GC, ES, NQ (18 h 52 + 8 h 27 CPU) (`RAPPORTO_STADIO5.md`,
  section 6).
- Return 1 run `RITORNO1_fcebaf7` (11-12/11): T1 not run after P0; T3 and T2 run; 6 ledger rows
  (`ritorno1/RAPPORTO_RITORNO1.md`, sections 1-2).

## Result

**Phase B, family of 7** (`B_validator/VERDICT.md`, Table 1, validator recomputation):

| market | candidate | Δ̄_v | IC95 | passes 7.2 |
|---|---|---|---|---|
| MNQ | V_h30_k100 | +0.0329 | [+0.0234, +0.0423] | yes |
| MNQ | RVF_h30 | +0.0137 | [+0.0090, +0.0187] | no |
| MES | V_h30_k100 | +0.0186 | [+0.0107, +0.0269] | no (below 0.02 by 0.0014) |
| MES | RVF_h30 | +0.0152 | [+0.0105, +0.0198] | no |
| MGC | V_h30_k100 | +0.0317 | [+0.0230, +0.0402] | yes |
| MGC | RVF_h30 | +0.0182 | [+0.0137, +0.0230] | no |
| MGC | TB_u1_H30 | +0.0840 | [+0.0686, +0.0995] | yes |

All 7 p sit at the floor 0.005; the effect size, not the p, separates the cells (`B_validator/VERDICT.md`, "Famiglia di 7
p"). Information only: with IBKR costs none of 48 one-position-at-a-time margin readings is positive except MNQ/V on the
10 % most confident rows (net taker +1 711 $ over 5 years; always long −16 047 $, always short −10 333 $, random
directions −12 548 $) — "one profitable cell in 48, not an edge" (same file, paragraph after `mancante_per_CONFIRMED`).
On how much, going from 59 to 132 columns adds ΔR² +0.0007 (MNQ), +0.0010 (MGC), +0.0038 (MES)
(`RAPPORTO_STADIO5.md`, section 4).

**Sweep.** PARI (extended equal to complete) in all five cases: d2 on MNQ D −0.00204 [−0.00603, +0.00205], MGC +0.00275
[−0.00045, +0.00602]; how much on MNQ, MES, MGC within ±0.0017 (`RAPPORTO_STADIO5.md`, section 4, plateau table). The d2
advantage is small (AUC 0.53-0.56) and declining: 2023 is the weakest year on both markets, e.g. MNQ Δ +0.0167 complete
(same section, year table). SHAP: volatility + clock + calendar make up 0.61-0.79 of d2's attributions (same section).

**Return 1** (`ritorno1/B_validator/VERDICT.md`, header and section 1; `ritorno1/RAPPORTO_RITORNO1.md`, sections 2-4):
- T1 order flow: P0 power of the whole test **54.84 %** (2019-2023) and **6.38 %** (2021-2023) against the required 80 %
  → not run, no data bought, no call to the data vendor; counts as failed. Order flow was therefore **not measured**.
- T3 VIX: Δ/σ **0.6381** against 3.90; p **0.25883** against 0.016667 (family) and 7.112·10⁻⁵ (cumulative, 0.05/703);
  fails all three controls; the VIX addition does not pay one round trip (Ē 0.0411 in a₁ units, below the cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]).
- T2: the executor's 5-minute returns were computed with the wrong logarithm (ERRATA 64); on the validator's recomputation
  Θ −0.348, IC95 [−0.422, −0.108]: "not detectable with 5 years".
- By rule 7.6 the **30-minute direction on the Nasdaq is closed**, with no further variants.

## Verdict and by whom

| step | verdict | by | source |
|---|---|---|---|
| phase B | CONFIRMED (discovery, `research` status) in 3 of 7 cells | validator, Fable 5.1, effort high, 2026-11-07 | `B_validator/VERDICT.md:1-18` |
| sweep | CONFIRMED (plateau read; PARI 5/5) | validator, Fable 5.1, 2026-11-07/08 | `SWEEP_validator/VERDICT.md:1-14` |
| regeneration in goal_train | CONFIRMED | validator on **Opus 5.5** (fallback: Fable hit the spending limit), 2026-11-10 | `DEFINITIVO_validator/VERDICT.md:1-6`, `:24` |
| return 1 | T1 NON ESEGUITA (counts as failed) · T3 FALSIFIED · T2 INVALID as published | validator, Fable 5.2, 2026-11-11/12 | `ritorno1/B_validator/VERDICT.md:3-12` |

revisore-critico at end of Stage 5 (Fable 5.1, max effort): NON CONFORME on documentation and traceability, no defect in
numbers or code (`RAPPORTO_STADIO5.md`, header); at end of return 1 (Fable 5.2): NON CONFORME on documentation, execution
and verdicts conformant (`ritorno1/RAPPORTO_RITORNO1.md`, header).

## Errata affecting it

All in `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`:
- **58** (`:972-983`): the ledger block was first written by the archive agent with ten departures from the plan
  (arbitrary "first 24" margin rows, maker net in the taker field…); corrected to 91 rows.
- **59-60** (`:985-1027`): the single-thread pin did not actually limit OpenMP; a checked helper was added.
- **61-62** (`:1029-1044`): a documentation commit during the regeneration run mixed two commits on GC; GC stages 3-5 were
  moved to an archive folder and rerun once.
- **64** (`:1059-1066`): T2 used log(lc_b/lc_a) on prices already in logs instead of lc_b − lc_a; small effect, but the
  published T2 measure is INVALID and was not rerun.
- **65** (`:1068-1076`): the return-1 plan was sealed at v5 without the review the v5 itself required; the chain was
  relaunched twice after real numbers (outputs identical); a test confirmed the T2 defect instead of catching it.

## What it does and does not show

- It shows a small, measured direction signal of V_h30_k100 on MNQ and MGC bars 2019-2023 (+0.03 AUC), largely resting
  on volatility features and weakening in 2023; on MES and for RVF it stays below the sealed effect threshold.
- A CONFIRMED here is a research discovery on development years, not a profitability result: the money reading is
  information and is negative almost everywhere.
- Trade-level order flow was **not measured**: T1 was stopped by a power calculation. The VIX addition was falsified. Nothing here
  speaks about the 2024-2025 exam.
