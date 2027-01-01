---
ledger_campaigns: ["pipeline_pulita · rilevatore (RILEVATORE_QUANDO_QUANTO, fase 4)", "pipeline_pulita · rilevatore (RILEVATORE_QUANDO_QUANTO, giornaliero: obiettivo secondario)"]
period: 2026-10-14..2026-10-14
instruments: [GC, MGC]
verdict: intraday "aggiunge informazione utile a 15, 30 e 60 minuti" (adds useful information) for 18 of 21 targets, "no" for P_tempo; daily secondary objective "non passa il criterio" (does not pass)
original_report: pipeline_pulita/docs/pipeline_pulita/rilevatore/RILEVATORE_QUANDO_QUANTO.md
original_verdict: inside the report (pipeline_pulita/docs/pipeline_pulita/rilevatore/RAPPORTO_R5.md, section "Verdetto della fase 5")
sealed_plan: pipeline_pulita/docs/pipeline_pulita/rilevatore/PIANO_RILEVATORE.md (commit dae39cd4, pipeline_pulita/docs/pipeline_pulita/rilevatore/RAPPORTO_R5.md:7); no seal sha256 recorded in the report
---

# The "when / how much" detector on gold (14 October 2026)

## Question

Does a GBM detector on GC 1-minute bars predict **when** the market moves and **how much** better than clock + ATR,
at which horizons, and how large is the move compared with the cost and with the direction accuracy that would be
needed to break even (`pipeline_pulita/docs/pipeline_pulita/rilevatore/RILEVATORE_QUANDO_QUANTO.md:3-7`)? It is a
question about information, not a money test: the detector predicts magnitude and timing, never direction.

## What was pre-registered

- Inputs ALL = the 93 step-2 columns; BASE = clock + ATR (5 clock columns plus ATR)
  (`pipeline_pulita/docs/pipeline_pulita/rilevatore/PIANO_RILEVATORE.md:16`); a third comparison VO = all volatility
  measures + clock.
- Targets: event E (range above the hour's 90th percentile), log range M_bps, range/ATR M_atr, range minus norm M_res,
  amplitude P_amp, time to extreme P_tempo, reversal P_ev, time to touch D_60, at 15/30/60 minutes; each had to pass
  seven checks (leakage, planted signal, negative controls); 22 passed and M_bps_60 stopped at the negative control,
  leaving **21 targets** (`pipeline_pulita/research/ledger_riconciliazione.md:134`).
- Phase-5 criterion, written before the test was read: ALL − BASE with 95 % CI above zero on the test, same sign in at
  least 4 of 6 years, calibrated, and amplitude of the residual decile of at least 3 round trips
  (`pipeline_pulita/docs/pipeline_pulita/rilevatore/RAPPORTO_R5.md:62-63`). If no intraday horizon passed, the same
  criterion on daily targets (`PIANO_RILEVATORE.md:128-129`).
- Test 2020-01 to 2025-09 (69 months, 1 784 days, about 400 000 decision rows), read for the first time after the
  protocol and criterion were committed (`RAPPORTO_R5.md:6-8`). CIs by 1-day block bootstrap, 1 000 repetitions.
- No p-values and no multiple-testing correction: the source gives CIs and the sealed verdict only
  (`ledger_riconciliazione.md:134`). No power calculation is recorded.

## What was run

Evaluation run of 14/10, 14:26 to 16:05, four processes, cost check passed at the head
(`RAPPORTO_R5.md:3-6`); a daily secondary run of 319 s. The ledger has 21 rows for the intraday targets and 4 rows for
the daily targets (E_1d, M_bps_1d, E_5d, M_bps_5d), kept as a separate campaign because they are outside the declared
21 (`ledger_riconciliazione.md:134`).

## Result

- 18 of 21 intraday targets meet the criterion at all three horizons; P_tempo does not (ALL below BASE at every
  horizon) (`RAPPORTO_R5.md:13-18`).
- Event E: ALL − BASE +0.027 AUC at 15, 30 and 60 minutes (CIs [0.022; 0.032], [0.022; 0.033], [0.020; 0.034])
  (`RAPPORTO_R5.md:14-15`).
- Three fifths (E) to nine tenths (M_bps) of the advantage is volatility measured better than a single ATR: against VO
  what remains is +0.011/+0.010/+0.009 AUC for E and 0.002-0.014 for the others (`RAPPORTO_R5.md:19-24`). E is below
  BASE in 2022 and 2023 and passes "4 of 6 years" at the limit (`RAPPORTO_R5.md:25-26`).
- Move size: in the top decile the mean range over the next minutes is 22-29 bps at 15 minutes, 31-40 at 30, 43-51 at
  60, against a median MGC round trip [omitted: cost computed on vendor quotes; order of magnitude in the report, section 5b] (`RAPPORTO_R5.md:38-40`).
- Direction needed to break even, on the signals of the detector's top decile, with symmetric ±X·ATR60 exits and official cost: 57-60 % at 15 minutes, 55-57 % at
  30, 54-55 % at 60; direction measured so far on gold stays around 51 % (`RAPPORTO_R5.md:42-46`).
- Signals: 9-14 per day at 15 minutes, 5-7 at 30, 2.6-4 at 60 (`RAPPORTO_R5.md:31-33`).
- Daily: sees more than BASE (E_1d AUC 0.70 against 0.57) but is not calibrated (ECE 0.041 and 0.081 against a ceiling
  of 0.02) and does not pass (`RAPPORTO_R5.md:49-53`).

## Verdict and by whom

"Il rilevatore aggiunge informazione utile a 15, 30 e 60 minuti" (the detector adds useful information at 15, 30 and
60 minutes), with "no" for P_tempo and "non passa il criterio" for the daily objective
(`RAPPORTO_R5.md:63-65`, `:51`). Written by the executing session against the sealed criterion; no separate validator
verdict exists. The report itself adds two caveats: the comparison that matters downstream is against VO, where the
gain is 0.002-0.014; and the k = 3 round-trip amplitude threshold does not discriminate on gold because any decile
exceeds it (`RAPPORTO_R5.md:67-72`).

Counting note: the files give 18 of 21 targets with `aggiunge_informazione_utile = true`; one sentence of the report
says 16 (it refers to ALL − VO above zero, `RAPPORTO_R5.md:23`); the reconciliation note records the difference
(`ledger_riconciliazione.md:134`).

## Errata affecting it

`pipeline_pulita/docs/pipeline_pulita/ERRATA.md` entries 24-28 (14/10): the hour norm did not cover cells without rows
in the session (24); the reference of the negative control was corrected so that ALL must beat clock + ATR (25);
M_bps_60 stopped and the parameter source of dependent targets fixed (26); a hard-coded constant `K_COSTO` stopped by
the cost check (27); the runner listed two stopped targets (28). None changes the verdict as written.

## What it does and does not show

It shows that on GC 1-minute bars 2020-2025 timing and size of moves are predictable beyond clock + ATR, mostly
because of richer volatility measures, with a small residual from cross-markets and event clock. It does not show any
money result: the detector gives no direction, and the direction needed to break even (54-60 %) is well above what was
measured on gold. The test years include 2024-2025.
