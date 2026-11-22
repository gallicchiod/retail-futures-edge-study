---
ledger_campaigns: ["pipeline_pulita · v2 (ANALISI_TARGET_GBM, T1-T10)", "pipeline_pulita · v2 punto aggiuntivo LSTM contro GBM · parte A (342 prove)", "pipeline_pulita · v2 punto aggiuntivo LSTM contro GBM · parte B (342 prove)"]
period: 2026-10-13..2026-10-14
instruments: [GC, MGC, BTC]
verdict: "Nessun target è promosso" (no target promoted); LSTM vs GBM: "Istanti sì, occasioni no" (instants yes, opportunities no)
original_report: pipeline_pulita/docs/pipeline_pulita/v2/ANALISI_TARGET_GBM.md
original_verdict: inside the report (pipeline_pulita/docs/pipeline_pulita/v2/RAPPORTO_F.md, pipeline_pulita/docs/pipeline_pulita/v2/RAPPORTO_LSTM_GBM.md)
sealed_plan: pipeline_pulita/docs/pipeline_pulita/v2/PIANO_V2.md (plan committed before the measurements; trading rules sealed with sha256 73649cab5b969d8de91b3c50fbeaf58bf1a5ec02d10c92a977c1175d4d7da57d, pipeline_pulita/docs/pipeline_pulita/v2/RAPPORTO_F.md:62); LSTM vs GBM plan pipeline_pulita/docs/pipeline_pulita/v2/PIANO_LSTM_GBM.md (commit 85df7dfa)
---

# Target analysis with GBM, delegation "V2" (gold, 13-14 October 2026)

## Question

Is there useful information for intraday gold beyond volatility and time of day, for ten candidate targets (labels)
T1-T10, and does any rule built on a GBM prediction of those targets beat buy-and-hold MGC after costs
(`pipeline_pulita/docs/pipeline_pulita/v2/ANALISI_TARGET_GBM.md:3-11`)? An additional point asked whether the LSTM of
earlier work finds opportunities that the GBM misses.

## What was pre-registered

- **Data and execution**: GC 1-minute bars 2017-01-01 to 2025-09-26; decision rows every 5 minutes; decision at the
  close of row t, entry at the open of row t+1; costs per side from the official MGC fee plus half the measured spread
  of the traded contract (`pipeline_pulita/docs/pipeline_pulita/v2/PIANO_V2.md:8-15`).
- **Inputs**: ALL = the 93 step-2 columns; BASE = volatility + clock, 24 columns (`PIANO_V2.md:16-18`).
- **Walk-forward**: monthly test 2020-01 to 2025-09 (69 months), monthly retraining on the 3 years before minus 7 days
  of purging, reselection every 6 months (`PIANO_V2.md:22-26`).
- **Targets** T1-T10: barriers, meta-labelling of the long side, net return, range, drawdown, efficiency, old pivots
  (reference only), direction after volatility spikes, time to first touch, up/down asymmetry (`PIANO_V2.md:45-56`).
- **Money test criteria, all required**: net with 95 % CI above zero; above the 95th percentile of two nulls (random
  entries with same hour, volatility tercile, side and exit; random direction on the same entries, 1 000 repetitions);
  beats buy-and-hold and the simple non-GBM rule with CI of the difference above zero; positive with doubled costs;
  positive in at least 4 of 6 years; Holm over the 10 targets below 0.05, with untested targets counted at p = 1
  (`pipeline_pulita/docs/pipeline_pulita/v2/RAPPORTO_F.md:52-58`, `PIANO_V2.md:107-110`).
- An amendment written after phase B and before any C-F measurement (errata 21) gave BASE its own hyper-parameter sweep
  and replaced a single target selection with a gate per reselection, because one decision over all validations would
  have used test months (`PIANO_V2.md:90-106`).
- No power calculation is recorded in the plan.

## What was run

Phases A-F on 13-14/10 (`ANALISI_TARGET_GBM.md:73-80`). Phase B checks (leakage, planted signal, negative controls):
44 configurations of 55 passed (`ANALISI_TARGET_GBM.md:53`). Phase F money test on the six targets whose gate passed
in at least one reselection (T1, T2, T4, T6, T8, T9), 31 seconds of computation after the rule seal was committed
(`RAPPORTO_F.md:3-6`). The LSTM vs GBM point compared already-sealed predictions on the same targets and rows: part A
the LSTM of the definitive "when/how much" run against GBM ALL (gold and bitcoin, 2020-2025), part B the frozen LSTM of
the old system against the monthly GBM (3 months) (`RAPPORTO_LSTM_GBM.md:47-56`). Its own plan,
`pipeline_pulita/docs/pipeline_pulita/v2/PIANO_LSTM_GBM.md`, is titled "written before the measurements" and was
committed before the report, with no hash and no seal file (number check of the superseded English paper, private archive).

The ledger has 10 rows for T1-T10 (6 with a p-value) and 108 + 234 = 342 rows for the LSTM vs GBM point, matching the
342 trials the report counts (`pipeline_pulita/research/ledger_riconciliazione.md:139-140`).

## Result

- Information beyond BASE on the test: in 3 targets of 10, by 0.002 to 0.015 of AUC
  (`ANALISI_TARGET_GBM.md:3-4`); T8 +0.0152 [+0.0056; +0.0266], T9 +0.0023 [+0.0012; +0.0034], and the reference T7
  +0.0064 [+0.0054; +0.0073] (`ANALISI_TARGET_GBM.md:37-39`).
- Money test: no target promoted (`RAPPORTO_F.md:10-11`). Net (sum of log returns): T1 −0.150, T2 −0.029, T4 −1.502,
  T6 −0.116, T9 −1.063 (`RAPPORTO_F.md:14-20`). T8 was the only positive one: +0.043, 95 % CI [−0.127; 0.216], 627
  trades in 24 active months, null p 0.006 (random entries) and 0.031 (random direction), Holm 0.31, −0.077 with
  doubled costs, positive in 1 year of 6 (`RAPPORTO_F.md:23-31`).
- Buy-and-hold MGC over the same period: +0.661 (`RAPPORTO_F.md:28`, `:34`).
- Gross edge per trade from −0.2 to +2.6 bps against average round-trip costs [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (`RAPPORTO_F.md:32-33`).
- LSTM vs GBM: 11 % to 60 % of the LSTM top-decile instants are not in the GBM top decile, but at equal hour and
  volatility their lift on gold is 0.85-1.08, above 1 with the CI in 1 case of 48 (`RAPPORTO_LSTM_GBM.md:11-22`).
  Of 342 rule trials, 12 had a gross with 95 % CI above zero, and 2 stayed above the hour-and-volatility expectation,
  both on bitcoin, about +2.1 to +2.2 bps, below the round trip [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]; none on gold, whose best gross was
  +0.75 bps, below the round trip (`RAPPORTO_LSTM_GBM.md:29-41`).

## Verdict and by whom

"Nessun target è promosso" (no target promoted), written in the phase F report by the executing session; there was no
separate validator verdict (`RAPPORTO_F.md:111`; inventory: verdict inside the report). The model/role is not recorded
in the source (the ledger's `model`/`effort` columns are empty for these rows). For the LSTM point the report's answer
is "Istanti sì, occasioni no" (instants yes, opportunities no) (`RAPPORTO_LSTM_GBM.md:10`).

## Errata affecting it

From `ANALISI_TARGET_GBM.md:60-69` and `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, entries 20-23:
- 20: first phase-B run saved targets in float32 and a degenerate target stopped the process; rerun.
- 21: plan corrected before any C-F measurement (BASE sweep, gate per reselection, Holm over 10 targets).
- 22: the cost check had been failing since the V2 code commit and phase B ran without re-executing it; no invented
  cost entered a measurement; the check now runs at the head of every run.
- 23: the buy-and-hold start date in the F report was written from memory (text only).

## What it does and does not show

It shows that, on GC 1-minute bars 2020-2025 with these 93 inputs, these ten targets and these rules, the small extra
information over volatility and clock did not survive official MGC retail costs, and that no rule came near
buy-and-hold in a rising gold market. It does not test other instruments, inputs that are not price-derived (order
flow was not used), or other execution styles. The test years 2020-2025 include 2024-2025, which therefore were no
longer an untouched exam period for later work. The pivot targets of the old detector (T7) are a reference, not a
rule. The LSTM comparison covers only targets where both models had predictions; T1-T10 had no LSTM.
