---
ledger_campaigns: ["pipeline_pulita · sistema adattivo 24-25/10 Fase 1-2 (esplorativa; campagna interrotta da Dennis, approccio prematuro)"]
period: 2026-10-24..2026-10-25
instruments: [MNQ, MES, MGC]
verdict: MNQ and MES "STOP" at the phase-2 gate, FALSIFIED (validator); MGC no verdict (run finished, gate not validated); campaign re-labelled exploratory, interrupted by the author as premature
original_report: pipeline_pulita/docs/pipeline_pulita/target_sistema/adattivo/RAPPORTO_SISTEMA_ADATTIVO_20261024.md
original_verdict: pipeline_pulita/storage/pipeline_pulita/target_sistema/adattivo_validator/fase2_MNQ/VERDETTO_FASE2_MNQ.md (private, not under version control); pipeline_pulita/storage/pipeline_pulita/target_sistema/adattivo_validator/fase2_MES/VERDETTO_FASE2_MES.md (private, not under version control)
sealed_plan: pipeline_pulita/docs/pipeline_pulita/target_sistema/adattivo/FASE0_PIANO_ADATTIVO.md (sha256 c0ee86e35c6aaaffe16d9326d9c04496fd165f8eda6f9a96d4ff43f9f5878298) with NOTA1 (9dc381a2…748b7c), NOTA2 (6ebbde52…c59fa), NOTA3 (7f9f7f21…ba334)
---

# Adaptive system, 24-25 October 2026

## Question

Starting from the three best targets per market of the target race of 24/10 (see `target_to_system_night.md`), does a
GBM that is **retrained and reselected over time** (rolling windows or exponential decay, monthly or every four months)
beat (1) the same configuration trained on the whole history, (2) "adaptive chance", i.e. shuffled labels put through
the same adaptive procedure, and (3) a simple breakout ("strappo") rule, on MNQ, MES and MGC?
(`pipeline_pulita/docs/pipeline_pulita/target_sistema/adattivo/RAPPORTO_SISTEMA_ADATTIVO_20261024.md:3-8`).

## What was pre-registered

- Plan and notes sealed by the `proposer` on Fable 5.1 before any adaptive data was opened; the validator's phase-0
  check passed (report, lines 28, 45-67).
- **Power**: the plan holds a power note written before the data, section 8.4 "Nota di potenza (aritmetica, nessun
  dato)" (`pipeline_pulita/docs/pipeline_pulita/target_sistema/adattivo/FASE0_PIANO_ADATTIVO.md:458`).
- **Grid**: 3 frozen targets × 8 schemes (windows W3, W6, W12, W24, whole history; decays D3, D6, D12) × 2 frequencies
  (monthly, every 4 months) = **48 configurations per market, 144 in total**; 312 exploratory configurations in this line
  together with the 168 of the target race (report, lines 81-84). At each retraining, GBM cell, calibration and entry
  threshold are reselected on the past only (line 88).
- **Hard mask**: no data on or after 2024-01-01; the 2024-01 → 2025-09 exam and the confirmation period never opened
  (report, lines 95, 260).
- **Phase-2 gate, six conditions per market** (c1 net taker T > 0; c2 above the 5th bootstrap percentile; c3 at least
  4 of 5 years positive; c4a T above the best of all 19 shuffled-grid replicas; c4b single-configuration p ≤ 0.05 on at
  least 39 replicas; c5 beats the paired breakout rule; c6 whole-history condition) (report, lines 162-169; deviations
  S1-S13 from the delegation declared in lines 103-117).
- No p-value is primary and Holm on the cumulative N was not applied (phase 7 not reached); the gate already takes the
  maximum over the 48 configurations via condition 4a (report, lines 258-259).

## What was run

- **MNQ**: run `adattivo_7c2a745c`, GBM level G2, 200 replicas, 3 h 9 min wall clock (report, lines 141-147);
  execution causality checked on all 160 793 trades of the real-label run: decision at the close of t, entry on the next
  one-minute bar, exit inside (t, t + h] (lines 150-154).
- **MES**: same code, G2 with 92 replicas (all GBM levels exceeded the 14-hour cap at 200), 405 335 trades checked for
  causality (report, lines 203-210).
- **MGC**: the first run stopped hard on a shuffled replica whose exit fell 40 bars beyond the last data bar; the
  executor wrote a BLOCKED note and stopped; NOTA 3 (Fable 5.1) declared such exits invalid in replicas only; a second
  run (code eb2832ad) was still running at closure and was left to finish (report, lines 228-244).

## Result

- **MNQ**: of 38 candidates with a defined T, c1 passes for 2, c3 for 2, **c4a for 0**, c5 for 10; none passes all
  six. Best `FP_k1_h120_c2__W6__Q4`: 400 trades, net taker +2.77 bps per trade, maker +3.13, bootstrap 5th percentile
  −1.68, 3 of 5 years positive (no trades in 2019-2020), AUC 0.501, p_s 0.158 (report, lines 158-188).
- **MES**: of 42 candidates, c1 0, c2 0, c3 6, **c4a 0**, c4b 7, c5 16, c6 0; none passes more than 2 conditions. Best
  `MG_k2_h60__D3__M`: net taker +0.62 bps, maker +1.34, 3 of 5 years, 1 315 trades, AUC 0.856 (it measures volatility,
  a 2-ATR move in either direction, not direction), bootstrap 5th percentile −0.94, p_s 0.0215 on 92 (beats its own
  configuration's null, not the grid-corrected one) (report, lines 211-215).
- **Answers** (report, lines 4-8, 187-189, 216-217): against whole-history training, no (2/38 on MNQ, 6/42 on MES with
  ≥ 4 of 5 years); against adaptive chance, no (0/38, 0/42 on condition 4a, the common block); against the breakout rule,
  partly (10/38, 16/42), not enough.
- **MGC**: no numbers (report, lines 11, 226).

## Verdict and by whom

- MNQ: **"STOP per MNQ"**, FALSIFIED for the 48 adaptive configurations, by the `validator` (Opus 5.5, high), with its
  own code written from scratch (`pipeline_pulita/storage/pipeline_pulita/target_sistema/adattivo_validator/fase2_MNQ/VERDETTO_FASE2_MNQ.md:3-6` (private, not under version control)).
- MES: **"STOP per MES"**, FALSIFIED for the 48 adaptive configurations, same validator
  (`.../fase2_MES/VERDETTO_FASE2_MES.md:3-7`).
- MGC: **no verdict**; the second run's gate was neither read nor validated at closure (report, lines 226, 243-244). The ledger
  description says the MGC run eb2832ad finished on 25/10 with its gate not validated
  (`pipeline_pulita/research/ledger_riconciliazione.md`, "Aggiunta del 25/10").
- **Campaign status**: the author closed the campaign on 25/10 and labelled it **interrupted as premature: it did stage
  9 (adaptivity) of the goal_train plan before stages 3-8** (`pipeline_pulita/docs/PIANO_PROGETTO.md`, "Stato attuale";
  report, line 3). The 144 ledger rows carry the outcome "esplorativa; campagna interrotta da Dennis, approccio
  prematuro" (exploratory; campaign interrupted by the author, premature approach), with the earlier technical outcome
  kept in a separate field (`pipeline_pulita/research/ledger_riconciliazione.md`, "Aggiunta del 25/10").
- No Fable call for a final verdict and no `revisore-critico` (phases 7-8 not reached) (report, lines 261-262).

## Errata affecting it

- MGC first run: the shuffling procedure carried over trade durations and produced an exit beyond the data; NOTA 3
  fixed the rule, and the executor found that NOTA 3's own "known answer" for its test was wrong (the last bar of the
  synthetic world always yields an invalidated exit); no effect on code or criteria (report, lines 228-238).
- Non-invalidating procedural deviations: the timing decision file was not committed (written before any metric and
  reproduced identically by the validator); a 1.2 % discrepancy in a projected G16 time; an ambiguity on how to time the
  pair target C3 for MES (both readings above the minimum of 39 replicas) (report, lines 193-194, 218-220).
- A closing rewrite of the report by the archive agent lost phase 0 and contained times that were not true; it was
  discarded by the main session (report, lines 265-268).
- The ledger was not regenerated at closure because a source lived only in another worktree; the rows were added later
  (report, lines 251-256; `ledger_riconciliazione.md`, "Aggiunta del 25/10").
- The per-instrument round-trip cost was not extracted into the report, an open point against the cost rule (report,
  lines 263-264).

## What it does and does not show

- It shows that on MNQ and MES, 2019-2023, adaptive retraining of these three frozen targets does not produce a net
  per trade above what the same adaptive procedure gives on shuffled labels.
- It does not say anything about MGC, about the exam or confirmation periods, or about adaptivity built on top of
  properly measured stages 3-8: the author judged the approach premature for that reason.
