---
ledger_campaigns: ["pipeline_pulita · audit degli indicatori · sistema S1 (15 celle, N cumulato 819 = 612 + 192 + 15)"]
period: 2026-10-16..2026-10-17
instruments: [NQ, MNQ, ES, MES, GC, MGC]
verdict: "0 celle su 15" (0 of 15 cells find a margin)
original_report: pipeline_pulita/docs/pipeline_pulita/audit_indicatori/RAPPORTO_AUDIT.md
original_verdict: inside the report
sealed_plan: pipeline_pulita/docs/pipeline_pulita/audit_indicatori/PIANO_AUDIT.md sha256 049b9aa2653d2082d422b6787063427f39aec0810bb438635051613f57fc3fb7 (sigillo_audit.sha256; sealed 20:26:36 UTC on 16/10, commit c9af467f, before the Z results were read)
---

# Audit of the technical indicators and system S1 (night of 16-17 October 2026)

## Question

Do the technical indicators used as inputs leak the future, how redundant are they, which ones add information to
direction and to the detector beyond volatility and clock, and does a system built only on the retained lists find a
margin on NQ, ES and GC (`pipeline_pulita/docs/pipeline_pulita/audit_indicatori/RAPPORTO_AUDIT.md:9-12`)?

## What was pre-registered

- Step 0 (audit) uses only training and validation data: written hypotheses for each candidate, truncation test for
  causality, clustering at |ρ| ≥ 0.8, value added on validation, stability inside the walk-forward. The plan states
  that step 0 does not use the test and adds no cells to N
  (`pipeline_pulita/research/ledger_riconciliazione.md:306`).
- Step 1, system S1: detector on VO plus the detector list, direction with the gold method on the direction list,
  lists re-chosen at each reselection from the past only; 15 test cells
  (`RAPPORTO_AUDIT.md:32-33`).
- **Primary cumulative N = 612 + 192 + 15 = 819** (the multi-asset family, the gold direction module, the 15 new
  cells); primary Holm on the cells with a p of this family, with the threshold at m = 819 also reported; secondary
  Holm on the 15 alone; sensitivity m = 1 193 (`PIANO_AUDIT.md:90-94`).
- Criterion unchanged from PIANO_Y, with the null item on both nulls as in PIANO_Z (`PIANO_AUDIT.md:95`).
- Each S1 cell also carries four controls (always long, VO only, permuted labels, random features), not counted in N
  (`ledger_riconciliazione.md:197`).

## What was run

Run of 22:23:40 to 00:46:23 UTC (`RAPPORTO_AUDIT.md:3-4`); a first launch at 22:21 stopped at the truncation check
because filled minutes at the end of a cross-market are not available before the gap closes; fixed and relaunched
(`RAPPORTO_AUDIT.md:57-58`). The test was read once for the 15 declared cells (`RAPPORTO_AUDIT.md:6-7`). 15 ledger rows,
all with a p-value.

## Result

- Truncation: 87 columns bit-identical over 36 cuts on GC, ES and NQ, 0 failures (`RAPPORTO_AUDIT.md:19`).
- Redundancy: 61 candidates become 42 representatives; one cluster holds RSI, stochastic K and D, Williams, CCI, ROC,
  Bollinger %B, 20-period average, 8-period EMA and momentum (`RAPPORTO_AUDIT.md:20`).
- Value added on validation: direction base VO at AUC 0.50, retained indicators add 0.0020-0.0058 (median); detector
  base 0.68-0.84, retained add 0.0017-0.0040 (`RAPPORTO_AUDIT.md:21`). Final lists: 12 for direction (trend
  distances, MACD, session return, distances from daily extremes, +DI/−DI, %B, 15-minute return), 5 for the detector
  (`RAPPORTO_AUDIT.md:23-24`).
- About 0.005 of AUC is worth roughly half a point of accuracy, while break-even after costs asks 51-53 % on the
  indices and 53-59 % on gold (`RAPPORTO_AUDIT.md:27-28`).
- S1 on the test: best cell NQ 240 minutes, 52.7 % against 51.0 % required, margin +1.7 [−0.7; +4.1], p 0.081, net
  −0.05 bps per signal [−4.0; +3.8], while always long gives 53.2 % and +0.64 (`RAPPORTO_AUDIT.md:37`). GC 240: margin
  −0.9 [−3.2; +1.3]; ES 240: −0.5 [−2.8; +2.0] (`RAPPORTO_AUDIT.md:39-40`). At 15-60 minutes from 2.3 points below to
  0.3 above, net negative in all cells (`RAPPORTO_AUDIT.md:42-43`).
- Controls: permuted labels and random features at 49-52 %, as expected (`RAPPORTO_AUDIT.md:43`).
- Holm: no cell passes, neither on the cumulative family (N = 819; 529 cells with a p) nor on the 15 alone (smallest p
  0.081); in the family only the ES detector cells of the multi-asset pre-analysis pass (`RAPPORTO_AUDIT.md:43-45`).

## Verdict and by whom

"Il sistema costruito con la lista non trova margine: 0 celle su 15" (the system built from the list finds no margin:
0 of 15) (`RAPPORTO_AUDIT.md:11-12`). Written by the executing session against the sealed plan; no separate validator
verdict; model/role not recorded in the source. When the ledger rows were added the builder recomputed Holm on 612 +
192 + 15 (m = 529) and on the 15 alone and found the same result as the campaign's file
(`ledger_riconciliazione.md:191`).

## Errata affecting it

- `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, entry 44 (and its twin 43 on the intraday-families branch): the
  zigzag pivot function had swapped alternation conditions. The audit's four pivot columns (`piv_tipo`, `piv_dist`,
  `piv_minuti`, `piv_ritr`), judged "valore aggiunto non stabile", were computed with the broken zigzag: they are not
  tested, not falsified. S1 is not affected: its lists contained no pivot column. The truncation result stays valid
  (the columns were causal, only wrong).
- Entry 41 (random-direction null instead of random entries) concerns the margin map of the same day; this plan already
  required both nulls (`ERRATA.md`, entry 41, "Correzione").

## What it does and does not show

It shows that the price indicators on disk are causal and highly redundant, and that the trend family carries a small,
stable piece of information on direction (about half a point of accuracy) on NQ, ES and GC bars, far below what retail
IB UK costs require; and that a system restricted to the retained lists did not beat always-long where it looked best.
It does not test non-price inputs (real rates, gold volatility index, dollar index with publication dates, trade flow),
which the report names as the step left (`RAPPORTO_AUDIT.md:62-65`), nor the pivot family with a correct zigzag. The
test years include 2024-2025.
