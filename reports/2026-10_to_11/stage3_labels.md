---
ledger_campaigns: ["pipeline_pulita · s03_etichette fase B (B1 rilettura 168 + B2 nuove 75)", "pipeline_pulita · s03_etichette R3 rimisura (continuazione del ritorno 1 di 2; sostituisce R2): incremento su base ora+calendario+volatilità, null riallenato R=399", "pipeline_pulita · s03_etichette SWEEP fine livelli (esteso) · ESPLORATIVA · plateau intorno a Q_h30_k075, M_h30, V_h30_k100, RVF_h30, TB_u1_H30: incremento su base ora+calendario+volatilità, null riallenato R=99"]
period: 2026-10-27..2026-11-02
instruments: [MNQ, MES, MGC]
verdict: "phase B: INCONCLUSIVE; R3 remeasure: CONFIRMED (as a re-ordering on data already seen); SWEEP: CONFIRMED (all five centres kept)"
original_report: pipeline_pulita/research/s03_etichette/RIMISURA_RAPPORTO.md (phase C report of 27/10 archived as pipeline_pulita/docs/archivio/C_RAPPORTO_S03_20261027.md)
original_verdict: pipeline_pulita/research/s03_etichette/validator/VERDICT.md; pipeline_pulita/research/s03_etichette/R3_validator/VERDICT.md; pipeline_pulita/research/s03_etichette/SWEEP_validator/VERDICT.md; integration pipeline_pulita/research/s03_etichette/DEFINITIVO_validator/VERDICT.md
sealed_plan: "pipeline_pulita/research/s03_etichette/B_PIANO.md sha256 05c89f61992d34dd8edc7c8ec8f8058c826ca75d5c0f3c09da58b13848730091 (+ amendments 1 23e7c906…, 2 b2ad6cea…, 3 e92fab79…); R3_PIANO.md sha256 4693492e01075c0c6ea53cd69eca258a13f1377fa55b11c1f7eca3a5035da9dc; SWEEP_PIANO.md sha256 ef42f6a75088d31dd74af0fe54e959391c713ccd5ca45c3604746ce98335e799 (seals in pipeline_pulita/docs/prereg_seals/s03_etichette__*.sha256)"
---

# Stage 3 of goal_train: labels (phase B, return 1 remeasure, fine sweep)

## Question

goal_train is the project's single pipeline script that builds an intraday system stage by stage on 1-minute futures
bars of NQ, ES and GC, traded as the micro contracts MNQ, MES, MGC, with Interactive Brokers UK retail costs
(`pipeline_pulita/docs/PIANO_PROGETTO.md`, "Obiettivo"). Stage 3 asks which **labels** (the targets the later models
learn: "does a large move happen?" = *when*, "how large?" = *how much*, "in which direction?" = *direction*) serve
Stages 4-5 best, judged **without money** (`pipeline_pulita/research/s03_etichette/README.md`). Development data
2017-01 → 2023-12; the 2024-2025 exam period was not read in any of the three runs (each verdict reports a maximum
timestamp of 2023-12-29 and `holdout_accessed: false`).

## What was pre-registered

- **Phase B** (`B_PIANO.md`, sealed 2026-10-26T21:50:44Z, proposer on Fable 5.1, seal file
  `pipeline_pulita/docs/prereg_seals/s03_etichette__B_PIANO.sha256`). Measure: how well one fixed reference GBM
  (same model, same 65 inputs for all) predicts each label on 5 yearly folds 2019-2023, against a null that shuffles
  labels by whole days with the maximum over all K configurations; plus calibration, fold stability, effective number of
  events and coherence with a real exit. **K = 243**: block B1 re-reads the 168 configurations of the 24/10 target race,
  block B2 adds 75 new ones (`B_PIANO.md`, "Apertura"); null with 2 999 draws; cumulative Holm as information only.
  Three amendments followed (seal lines in `s03_etichette__B_PIANO_EMENDAMENTO_2.sha256`); amendment 2 redefined the
  volatility unit as a₁ = atr60/√60 and set minimum power at 70 %.
- **Return 1, remeasure R3** (`R3_PIANO.md`, sealed 2026-10-28T18:23:28Z, proposer on Fable 5.1). 12 labels × 3 markets =
  **K = 36** cells. Measure Δ = AUC(full model, 68 columns) − AUC(base model, 26 columns: clock, calendar known in
  advance, volatility), same GBM, same 5 folds; null: both models retrained on labels shuffled by whole sessions,
  **R = 399**, maximum over 36, p floor 0.0025 (seal text in `s03_etichette__R3_PIANO.sha256`). Power ≥ 60 % required; the
  plan declared a minimum of about 87 % (`R3_validator/VERDICT.md`, mechanical checks).
- **Fine sweep** (`SWEEP_PIANO.md`, sealed 2026-10-31T01:47:16Z, proposer on Fable 5.1). Grids around the five chosen
  centres Q_h30_k075, M_h30, V_h30_k100, RVF_h30, TB_u1_H30 (TB gold only) at three levels (fast 39 / complete 81 /
  extended **205** cells), same Δ as R3, null R = 99, gate = the author's plateau rule ("keep the centre" by default)
  (seal text in `s03_etichette__SWEEP_PIANO.sha256`).

## What was run

- Phase B run `faseB_caac4d7`, 2026-10-27 04:12-06:10 UTC (`validator/VERDICT.md`, header). 243 ledger rows.
- R1 and R2 (the first two attempts of the return) stopped at simulated-data canaries before touching real labels
  (`R1_BLOCCO.md`, `R2_BLOCCO.md`, `DIAGNOSI_R2_C4.md`); R3 replaced R2 as a new plan, not an amendment. R3 run
  `R3_4cc771b`, 1 219 units, all exit code 0 at the first attempt (`R3_validator/VERDICT.md`, section 1). 36 ledger rows.
- Sweep run `SWEEP_6642aef`, 2026-10-31 → 2026-11-02 (`SWEEP_validator/VERDICT.md`, header). 205 ledger rows, all
  exploratory.

## Result

- **Phase B.** The discovery gate passes: 172 of 243 cells with p ≤ 0.10, 69 candidates under rule 7.2
  (`validator/VERDICT.md:13-14`). But the sealed grid check K3 fires in all three markets: the share of retrained
  replicas above the 95th percentile of null A is 44.3 % (MNQ), 43.1 % (MES), 42.2 % (MGC) against a 10 % threshold
  (`validator/VERDICT.md:14-15`), so the null was too narrow and every candidate is "with reserve". For volatility-type
  labels the AUC of about 0.83-0.87 is about 0.83 structure (time of day and regime) and about +0.02 genuine link; for
  direction labels structure is about 0 and AUC is 0.51-0.54 (`validator/VERDICT.md:22-25`).
- **R3.** 20 of 36 cells confirmed by the sealed rule (`R3_validator/VERDICT.md:7`). The increments of the *when* and
  *how much* labels are +0.002 to +0.007 AUC on total AUCs of 0.83-0.91: statistically clear (z 6-11) but 3 to 10 times
  smaller than the +0.02 the plan looked for, and as large as the deliberate control label EAS_p1_h60 ("disguised
  volatility") (`RIMISURA_RAPPORTO.md`, "In breve"). For direction the increment is the whole information: V_h30_k100
  +0.0311 / +0.0245 / +0.0225 on MNQ / MES / MGC, RVF_h30 +0.0147 / +0.0143 / +0.0124, TB_u1_H30 +0.0547 on MGC
  (`RIMISURA_RAPPORTO.md`, "Classifica"). Q_h30_k075 +0.0041 / +0.0040 / +0.0040 and M_h30 +0.0021 / +0.0035 / +0.0029
  (same table).
- **Sweep.** All five centres kept (`MANTIENI`); plateau profile for Q, M and RVF in all three markets; V and TB show a
  slope profile ("PENDIO"), kept only because the rule is prudent by construction; for V the extended and complete levels
  disagree (complete would adopt V_h30_k125) (`SWEEP_validator/VERDICT.md:14-17`, `:75`, `:84`). 196 of 205 cells sit at
  the p floor 0.01 with R = 99 (`SWEEP_validator/VERDICT.md:122`).
- **Choice and integration.** The author chose the triple when = Q_h30_k075, how much = M_h30, direction = V_h30_k100
  (with RVF_h30 and, for gold, TB_u1_H30 as alternatives) (`RIMISURA_RAPPORTO.md`, "Proposta"; `PIANO_PROGETTO.md:75`).
  Stage 3 was closed and integrated into goal_train on 2026-11-02; goal_train from scratch reproduced the sweep at the bit
  on GC, ES, NQ (205/205 label files identical) (`DEFINITIVO_validator/VERDICT.md`, "Meaning of CONFIRMED").

## Verdict and by whom

| step | verdict | by | source |
|---|---|---|---|
| phase B | **INCONCLUSIVE** (the measure does not decide: sealed check K3 fired) | validator, Fable 5.1, effort high, 2026-10-27 | `validator/VERDICT.md:3`, `:11` |
| R3 remeasure | **CONFIRMED** as a re-ordering on already-seen years; not a confirmation on unseen data, not a certification | validator, Fable 5.1, 2026-10-30 | `R3_validator/VERDICT.md:3-7` |
| sweep | **CONFIRMED** (plateau read; all centres kept) | validator, Fable 5.1, 2026-11-02 | `SWEEP_validator/VERDICT.md:7-9` |
| move into goal_train | **CONFIRMED** (integration only, no new hypothesis) | validator, Fable 5.1, 2026-11-02 | `DEFINITIVO_validator/VERDICT.md` |

The revisore-critico (Fable 5.1) found the R3 work NON CONFORME on documentation and ledger, fixed on 30/10
(`RIMISURA_RAPPORTO.md`, header).

## Errata affecting it

- **ERRATA 48** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md:742-762`): the phase B plan assumed `atr60` was the ATR of
  a 1-minute bar; it is the hourly ATR, about 10 times larger, so several new label families were nearly degenerate.
  Amendments 2 and 3 were written **after the data had been opened** and after canary values and class rates had been
  seen, which the plan did not allow; the executor wrote the ledger before the verdict; aggregation was re-run after
  `finish`. No number changed (validator reproduced everything). The unit of the chosen *when* label was therefore
  redefined after the data were opened; R3 confirms it only as a re-ordering on the same years, and the true test is the
  2024-2025 exam, never run (`PIANO_PROGETTO.md:231-233`).
- **ERRATA 49** (`ERRATA.md:764-792`): R1 and R2 stopped on badly designed canaries (a kill threshold equal to the p floor;
  an unreachable threshold; a base model without the calendar while the full model could read the season). Lessons: derive
  canary thresholds before sealing; a "full vs base" comparison must put everything known in advance into the base.
- **ERRATA 51-52** (`ERRATA.md:816-861`): resealing of the Stage 3 config with the null-σ file; a code block bypassed by a
  bridge file during the sweep (harmless); library versions not recorded in the Stage 3 manifests.
- Selection inflation: the R3 list of 12 was chosen after phase B on the same years, so Δ and z are inflated by selection
  (`R3_validator/VERDICT.md:7`).

## What it does and does not show

- It shows that, on MNQ, MES, MGC bars 2019-2023, a label "large move within 30 minutes" is about 83 % predictable from
  clock and volatility regime alone, and that other technical inputs add only +0.002 to +0.007 AUC to that.
- It shows a measurable direction signal for V_h30_k100 (+0.022 to +0.031 AUC over a base at 0.5) on already-seen
  years; whether it survives costs is a later-stage question (Stages 5-6).
- It does not certify anything: every verdict is a research hypothesis, no money criterion entered, and the R3
  confirmation is a re-ordering, not an out-of-sample test. The 2024-2025 exam was never opened for this stage.
- Of the two returns allowed for the stage, one was used (R1, R2, R3 count as one return; `RIMISURA_RAPPORTO.md`,
  "Da ratificare" point 3).
