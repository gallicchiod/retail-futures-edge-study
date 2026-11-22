---
ledger_campaigns: ["pipeline_pulita · target_sistema 24/10 Fase 1 (gara, nessuna ammessa)"]
period: 2026-10-24..2026-10-24
instruments: [MNQ, MES, MGC]
verdict: STOP CONFERMATO (stop confirmed) at the phase-2 gate; no target admitted to the shortlist on any market
original_report: pipeline_pulita/docs/pipeline_pulita/target_sistema/RAPPORTO_NOTTE_TARGET_SISTEMA_20261024.md
original_verdict: inside the report (validator recomputation, "STOP CONFERMATO")
sealed_plan: pipeline_pulita/docs/pipeline_pulita/target_sistema/FASE0_PROGETTO.md (rules committed before the numbers, sha 0d5beaa0ee37…2eca; not sealed with the prereg tool)
---

# From the best targets to a complete system: the target race of 24 October 2026

## Question

Delegated by the author on the evening of 23/10 (`pipeline_pulita/docs/pipeline_pulita/target_sistema/DELEGA_NOTTE_TARGET_E_SISTEMA.md`):
in one night, find the best learning targets (labels) for a GBM on each of MNQ, MES and MGC, then build the complete
system (model, entry, exit, sizing, internal exam), stopping at the first gate that fails. Only phases 0-2 were reached.

## What was pre-registered

Rules were committed before the first run (`FASE0_PROGETTO.md`, commits 8b9f37ba and 171955ab; first run 00:09 UTC)
(`pipeline_pulita/docs/pipeline_pulita/target_sistema/RAPPORTO_NOTTE_TARGET_SISTEMA_20261024.md:41-43`).

- **Windows**: development 2017-01 → 2023-12 with 5 folds evaluating 2019-2023 (training on all the past, 7-day
  embargo); internal exam 2024-01 → 2025-09 and confirmation after 2025-09-28 **not opened** (report, lines 44-49).
- **Catalogue**: 56 configurations per market, 168 in total: 50 single targets (27 from the requested families:
  zigzag, triple barrier, max/min in window, start of a large move, amplitude, MFE/MAE, rebuilt LSTM labels; 23
  unconventional ones) and 6 target pairs (report, lines 84-91).
- **One GBM for all**, 65 causal columns (volatility, clock, the 42 representatives of the indicator audit with
  pivots from the corrected zigzag), a decision every 15 minutes or on events (report, lines 99-102).
- **Controls fixed beforehand**: random same-side entries (499 draws), "always long" scaled to the same volatility,
  labels shuffled in session blocks (9 replicas × 56 configurations) (report, lines 103-106).
- **Shortlist criteria** on the taker net per trade in the most confident 10 % of predictions (NT10): R1 top 10 of
  56 in at least 4 folds of 5; R2 NT10 > 0 in at least 4 of 5; R3 the median beats the best median of the shuffled
  controls; R4 coherence (report, lines 119-123).
- **Power note written beforehand**: with Holm on the ledger's cumulative N (about 450 rows), the internal exam of
  about 436 sessions could confirm only a system with an annualised Sharpe of about 2.8 or more (report, lines
  114-115).
- No p-values in this phase: the configurations are exploratory and Holm was planned only for phase 7 (report, lines
  218-221). The validator required 6 corrections to the rules before any number (report, lines 107-113).

## What was run

Phase 1 race, run `fase1_b84abef6`, 03:32 → 05:54 UTC; 168 configurations plus 1 512 shuffled controls (not ledger
rows) (report, lines 7, 78, 193). Median round-trip cost per market [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b];
taker decides the gates, maker (fee only, every order filled) is an optimistic bound (report, lines 53-58).

## Result

- **Shortlist empty on all three markets** (report, line 79, and table at lines 142-146): R3 is met by 0
  configurations on each market.
- **Best per market** (median NT10 over the 5 folds, bps per trade): MNQ `FP_k1_h60_c1` +4.47 (AUC 0.53) against
  +5.52 for the best shuffled-label control; MES `RVF_h120` +2.39 (AUC 0.52) against +3.52; MGC `MR_N60_u2` −0.12
  (AUC 0.53), no gold target with positive net in 4 folds of 5 (report, lines 8-14, 128-138).
- Predictability is barely above chance (AUC 0.51-0.55); one easy-to-predict target (MES `MG_k2_h60`, AUC 0.87, well
  calibrated) has a net near zero (report, lines 15, 151-152).
- **Why the shuffled controls make money**: on MNQ, "always continue" after a 1-ATR jump nets +3.15 bps in 2019 and
  +3.91 in 2020, then between −0.2 and −1.1 in 2021-2023; the shuffled control keeps the yearly class mix and inherits
  this market regularity. The validator verified it on the trades (report, lines 157-164).
- **Not measurable on 4 folds**: 18 configurations on MNQ and MES whose target contains the cost (the micro contracts
  exist only from May 2019, so the 2019 fold has no training data), plus 4 with fewer than 30 trades in two folds.
  Triple barrier on these two markets was therefore not really tested; borrowing another instrument's cost is forbidden
  by the cost rule (report, lines 166-171).

## Verdict and by whom

**"STOP CONFERMATO"** (stop confirmed) by the `validator` (Opus 5.5, high effort), recomputed from the raw outputs with its
own code; phases 3-8 (model, entry, exit, sizing, internal exam) were not done (report, lines 5-6, 19-20, 61-67, 226).
The `revisore-critico` was not called (planned only for phases 7-8). Executor Sonnet (medium); proposer Opus 5.5
(high). The ledger has 168 exploratory rows, without p-values (report, lines 188-190).

The project plan later recorded that several intraday campaigns up to 25/10 had been "judged on money too early", and
that this 168-label race was to be re-read in Stage 3 phase B with the right measure, without rerunning it
(`pipeline_pulita/docs/PIANO_PROGETTO.md`, "Stato attuale").

## Errata affecting it

- **First race not interpretable** (`fase1_8b0171df`): partner-market columns that were also input columns stayed
  empty in the GBM matrix (64 columns instead of 65). Found by the validator; fixed in b84abef6 with a test that fails on
  an empty or missing column; the race was **rerun in full**. The nearest case of the first run (MNQ
  `FP_k1_h120_c2`, +4.75) fell to +2.38 after the fix; the stop stands (report, lines 175-182). The discarded run has no
  ledger rows.
- A float-index cast error in the metrics, technical only, fixed in 0e146f49 (report, line 183).
- The rebuilt LSTM labels: the original sweep chose pivot parameters on the same month it labelled (a design flaw); here
  it was redone causally on the 12 months before each fold, in 2 configurations (report, lines 92-98).

## What it does and does not show

- It shows that, on 2019-2023 folds, with prices and 65 causal columns, none of 168 target configurations gives a
  top-decile taker net that beats what shuffled labels give; the positive nets on MNQ and MES come from a market
  regularity in 2019-2020, not from model information.
- It does not judge targets by anything other than money in this phase (the later goal_train stages re-measured labels
  without money), does not test triple barrier properly on MNQ/MES, and opened neither the internal exam nor the
  confirmation period.
