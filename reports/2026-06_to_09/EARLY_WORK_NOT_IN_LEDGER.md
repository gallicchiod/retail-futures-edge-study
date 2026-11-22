---
ledger_campaigns: []
period: 2026-07-12..2026-09-18
instruments: [XAU/USD spot, MGC, MBT, ES, SI, multi-asset]
verdict: "OUTSIDE THE LEDGER — closed work with reports but no ledger rows; listed for completeness, not counted in any N"
original_report: "gold_prediction/docs/ (documents listed below)"
original_verdict: "inside each document; adversarial re-reading of the July-August chain era: gold_prediction/docs/audit/VERDICT_CHAIN_ERA.md"
sealed_plan: "mixed: some items had frozen comparison documents (listed), none had a seal in the later sense"
---

# Early work (July - September 2026) that has reports but no ledger rows

**This file is outside the ledger.** The trial register `pipeline_pulita/research/ledger.csv` starts on 2026-08-29:
its earliest sources are the research-office database (29-31/08) and the strategy registry of September; work
before that was never turned into rows (`pipeline_pulita/research/ledger_riconciliazione.md:296-297, :345-346`).
The reconciliation also lists measured items left out on purpose (for example 434 sub-tests of the registry that
are counted in a family N but not listed one by one) (`pipeline_pulita/research/ledger_riconciliazione.md:299-309`).
Anything below therefore **does not enter any N or Holm count** of the study.

## Why the numbers of this period are not reported

Almost everything before 2026-08-31 was measured on the LSTM chain whose replay engine bought at the open of a bar
chosen by looking at its close (`gold_prediction/docs/archivio_lstm.md:130-136`). An adversarial audit of
2026-09-08 re-measured the defect at +0.01998 % per trade on 2095 trades against a net edge of +0.01148 % per trade,
1.74× the whole edge (`gold_prediction/docs/audit/VERDICT_CHAIN_ERA.md:19`), counted about twenty retracted numbers
rather than four (`gold_prediction/docs/audit/VERDICT_CHAIN_ERA.md:43-46`), and classified the families killed while the measurement was
broken as 16 valid kills, 11 to be re-tested and 5 insufficient evidence, with four verdicts reversing
(`gold_prediction/docs/audit/VERDICT_CHAIN_ERA.md:23`). It also found that the only adopted change of the period (the X3 graded exit) had
been adopted on a margin of +0.97 points above its null, against a look-ahead worth 43× that margin
(`gold_prediction/docs/audit/VERDICT_CHAIN_ERA.md:24`). For this reason the table below gives no performance figures from these documents:
their totals are historical and, where they depend on the chain's entry price, not obtainable.

## The documents

Paths are under `gold_prediction/docs/`. "Outcome" is the document's own conclusion, in words.

| date | document | what it asked | outcome as written | note |
|---|---|---|---|---|
| 2026-07-12 | `GBM_REGIME_VERDICT.md` | does a GBM regime model over all history improve stability and performance of the gold-spot system? | step-1 engineering verdict | gold-spot era; thresholds later found chosen on the out-of-sample month (registry `lstm_directional_gold_spot`) |
| 2026-07-16/17 | `FREEZE_FINALE_PREREG_20260716.md` → `GATE_LIQUID_HOURS_VERDICT_20260717.md` | final gate on "liquid hours" variants, frozen before the numbers | incumbent kept; both variants do not pass (`GATE_LIQUID_HOURS_VERDICT_20260717.md:6`) | frozen in advance, one pass |
| 2026-07-26 | `M0_IBKR_VERDICT_20260726.md` | feasibility of the IBKR data/order path | gate pass | operational; contains an account identifier, not to be copied |
| 2026-07-26 | `M1BIS_CORRECTION_20260726.md`, `M1_STRUCTURAL_RETRACTION_20260727.md` | does a structural explanation select better trades? | retracted: an apparent logistic accuracy came from synthetic bars; the explanation does not hold as a selection rule | self-correction |
| 2026-07-26 | `M2_COST_VERDICT_20260726.md`, `M2_SPOT_VS_FUTURE_MICROSTRUCTURE_20260726.md` | real MGC cost; does the spot series the model learns on have the future's microstructure? | spread measured, effective cost "not resolved"; spot and future microstructure differ | cost work superseded by the single cost file of 2026-10-09 |
| 2026-07-27 | `M4BIS_TARGET_VERDICT_20260727.md` | which targets are learnable | target verdict "measure, not hypothesis" | — |
| 2026-07-29 | `VERDETTO_MIGLIORIE_20260729.md`, `ANALISI_POLICY_MGC_20260729.md` | improvements and policy for the MGC chain | verdicts per lever | chain numbers contaminated |
| 2026-07-31 | `VERDETTO_LSTM_LAB_20260731.md`, `GOLD_MGC_V2_CONFERMATA_20260731.md` | last training levers of the LSTM | honest gain estimate "zero" (`gold_prediction/docs/VERDETTO_LSTM_LAB_20260731.md:28`) | — |
| 2026-08-01 | `VERDETTO_LSTM_STORIA_20260801.md` | how much history the LSTM should see | closed; a reproducibility defect demonstrated | determinism later fixed (`DIFETTO_DETERMINISMO_20260901.md`) |
| 2026-08-04 → 08-13 | `CONFRONTO_PREREGISTRATO_20260804.md` → `VERDETTO_RUN_UNICO_20260813.md` | rebuild with MGC labels vs inherited system, criteria written before any model | gold "true regression"; bitcoin "grey zone at the edge of the band" (`gold_prediction/docs/VERDETTO_RUN_UNICO_20260813.md:16, :21`) | frozen in advance |
| 2026-08-14 → 08-17 | `VERBALE_SCREENING_MAESTRO_20260814.md`, `VERBALE_T3_SPECCHIO_20260814.md`, `VERBALE_S4_REGIME_EXIT_20260814.md`, `VERBALE_PORTAFOGLIO_20260815.md`, `VERBALE_BRACCIO_A_FORTE_20260815.md`, `VERBALE_BRACCIO_A_DEBOLE_*`, `VERBALE_BTC_DEBOLE_20260817.md`, `DOSSIER_FINALE_CAMPAGNA_20260817.md` | "clean teacher" campaign: label teacher, spot mirror, regime exit, portfolio layer | mostly KILL; the weak arm on gold "no adoption" by the replica rule | each step had a frozen protocol; campaign closed 17/08 |
| 2026-08-19 | `VERBALE_TIMESTOP_20260819.md` | where run-to-run variance comes from; which exit lever | a single 60-bar time-stop | chain numbers contaminated |
| 2026-08-23 | `VALUTAZIONE_SISTEMA_20260823.md` | full system assessment for external review | snapshot of certified numbers | those certificates were retracted on 2026-09-08 |
| 2026-08-30 | `VERIFICA_INDIPENDENTE_PIPELINE_20260830.md` | independent read-only verification of the gold_mgc pipeline | gates executed, discrepancies doc ↔ disk listed | — |
| 2026-08-31 | `DOSSIER_LOOKAHEAD_E_LABEL_20260831.md` | the entry-price look-ahead | defect found and measured | see the study report, section 9 |
| 2026-09-01 | `MILESTONE_RICOSTRUZIONE_CAUSALE_20260901.md`, `PERCORSO_LSTM_PULITO_20260901.md`, `RAPPORTO_BASI_LSTM_20260901_*.md`, `DIFETTO_DETERMINISMO_20260901.md` | causal rebuild of the chain from scratch; training determinism | rebuild run; non-reproducible training closed as a defect | leads to the closure of 08/09 |
| 2026-09-03 | `ALTERNATIVE_MODELLI_POST_LSTM_20260903.md`, `MILESTONE_POLICY_SU_TIMING_20260903.md` | model alternatives on top of the LSTM timing; policy on what the model knows | literature review and plan | no test of its own |
| 2026-09-04 | `VERDETTO_DIAGNOSI_EDGE_20260904.md` | where the edge is, how much, is it monetisable | "the edge exists but has no direction; on this instrument at these costs it is not monetisable" (`gold_prediction/docs/VERDETTO_DIAGNOSI_EDGE_20260904.md:10-12`) | later found underpowered 5.2× on gold (`audit/VERDICT_CHAIN_ERA.md:22`) |
| 2026-09-18 | `VERDETTO_PORTAFOGLIO_PESI_20260918.md` | does a declared-weight portfolio of the certified sleeves beat the best single sleeve? | H1 INCONCLUSIVE at the declared severity; H2 (downside protection) falsified in strong form (`gold_prediction/docs/VERDETTO_PORTAFOGLIO_PESI_20260918.md:26-36`) | sealed design file, but no registry entry and no ledger row |

## How to use this list

Read these documents as history of method, not as evidence about markets. Their findings that survived were
re-measured later under causal entry and appear in the ledger (the LSTM re-validation, the September families, the
long-per-asset certification). The others are either superseded or contaminated, and the study does not rely on them.
