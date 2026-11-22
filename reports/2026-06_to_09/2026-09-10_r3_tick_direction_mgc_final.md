---
ledger_campaigns: ["gold_prediction registry · R3_TICK"]
period: 2026-09-04..2026-09-05
instruments: [MGC]
verdict: "failed / FALSIFIED (pre-signal and post-signal tick models); invalid (OFI pilot, retracted)"
original_report: gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md
original_verdict: inside the report (family FDR file gold_prediction/storage/research/r3_tick/fdr_famiglia_9.json (private, not under version control))
sealed_plan: gold_prediction/docs/DELEGA_R3BIS_MODELLO_TICK_20260904.md (sha256 a1e2c5a1601e50fb400e95929d3790b9193bf90c4deabc7a34b84a023ff15087) and storage/research/r3_tick/PREREG_MODELLO_TICK.md (private, not under version control) + PREREG_R3TER_POST_SEGNALE.md, hash history in gold_prediction/docs/prereg_seals/r3_tick__PREREG_MODELLO_TICK.sha256
---

# R3 — Is the direction readable in the MGC tick flow around the LSTM signal? (final verdict on linear gold)

## Question
The gold LSTM signal knows *when* a move happens and roughly *how large*, but its direction is a coin flip on
1-minute bars. Is the direction readable in tick data, either in the order flow just before the signal or in the
first 1-5 minutes after it? (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:8-17)

## Pre-registration
- Three tests on the same tick dataset (OFI pilot, GBM, LSTM) treated as one family with FDR, never read alone
  (gold_prediction/docs/DELEGA_R3BIS_MODELLO_TICK_20260904.md:24).
- Gate for each model: out-of-sample AUC > 0.55 with a CI excluding 0.50, walk-forward
  (gold_prediction/docs/DELEGA_R3BIS_MODELLO_TICK_20260904.md:45, :60). Null with re-training; holdout 202606-08 sealed.
- R3-ter (only ticks *after* the signal) was added to the same FDR family of 9 before any number; the seal
  history records the freeze, an erratum and the amendment, all before results
  (gold_prediction/docs/prereg_seals/r3_tick__PREREG_MODELLO_TICK.sha256).
- No explicit power calculation.

## What was run
GBM on 22 microstructure features and an LSTM on raw tick sequences, before the signal; GBM and LSTM on the first
n in {1, 3, 5} minutes after the signal. The first tick download (v1) was discarded unread after an adversarial
review found a de-duplication that lost 27 % of true trades and wrong contracts after rolls; v2 was checked tick by
tick against official IBKR bars, with volume and count parity 1.0000 on 3 600 minutes of 800 events
(gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:55-63).

## Result
- Pre-signal GBM: AUC 0.547, CI [0.482, 0.613], p 0.070; pre-signal LSTM: AUC 0.494, CI [0.429, 0.559], p 0.516
  (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:30-31).
- Post-signal GBM: max AUC 0.526 (n = 1), p 0.435 on the max null; post-signal LSTM: max AUC 0.539 (n = 3),
  p 0.190 (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:32-33).
- FDR on the family of 9 (BH 10 %): zero survivors, minimum p 0.070
  (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:34; gold_prediction/storage/research/r3_tick/fdr_famiglia_9.json#sopravvissuti_bh (private, not under version control)).
- Context numbers in the same verdict: the timing head has AUC 0.85 and the size head AUC 0.66; a zero-cost oracle
  entering at the signal close in the system's direction gave -0.0034 %/trade, CI [-0.017, +0.011]
  (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:11-13, :25).

## Verdict
"Complete falsification": no model passes gate and FDR; on linear MGC, with the current model, no monetisable
technique exists (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:10, :64-66; fdr_famiglia_9.json#verdetto). Written by the research
session that ran the programme. Registry: pre-signal and post-signal `failed`, OFI pilot `invalid`
(pipeline_pulita/research/ledger.csv:674-676). This family was not part of the 2026-09-08 audit.

## Errata affecting it
- The OFI pilot (120 events, 4 features) was **retracted**: IBKR ignored the `end` parameter of the historical-tick
  request and about 30 % of the ticks were later than the decision (look-ahead)
  (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:52-54). Its four p-values nevertheless remain in the family of 9
  (fdr_famiglia_9.json#famiglia_9); since no p survives, removing them would not change the outcome.
- The chain value quoted for context in the same report was restated after the entry-price look-ahead of
  2026-08-31 (the previous positive total "was look-ahead on the entry") (gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md:23); see
  the LSTM chain summary and the study report, section 9.
- Costs are not involved in the AUC gates.
- No entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns this campaign.

## What it shows and what it does not
On MGC tick data around the LSTM events (2025-08 to 2026-08), neither a GBM nor an LSTM read the direction before
the signal or in the first minutes after it, at the pre-registered AUC gate. It does not show that tick data carry
no directional information in general: the tests were conditioned on this model's events, on one instrument and
one year; the pre-signal GBM (AUC 0.547) sat just under the gate with a wide CI.
