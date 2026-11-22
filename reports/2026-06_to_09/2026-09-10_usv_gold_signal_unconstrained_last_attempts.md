---
ledger_campaigns: ["gold_prediction registry · USV"]
period: 2026-09-07..2026-09-11
instruments: [MGC, GC, GLD, GC options, MES, MNQ]
verdict: "failed / FALSIFIED (B1, A1-A3, B2-lite, B3, D, E, F: 7 variants); exploratory (G fade INCONCLUSIVE; A4, B2-LSTM, C, D2, H1, H2 not executed)"
original_report: gold_prediction/docs/VERDETTO_USV_20260907.md
original_verdict: inside the report; re-read in gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md §3
sealed_plan: gold_prediction/docs/PREREG_USV_20260907.md, sha256 9f53526c9fba3d31da1f3011f8aca0d1760c39f98559dd42a6275cc44493fb12 (gold_prediction/docs/prereg_seals/ultimi_senza_vincoli__PREREG_USV.sha256)
---

# USV — "Last attempts without constraints" on the gold LSTM signal

## Question
For everything that could still be tried with the data in house, does any use of the gold LSTM signal — raw
direction at longer holdings, its fade, exits, sizing, longer bars, daily baselines, macro calendar, regime,
execution vehicle, transfer to index micros — survive a global multiple-testing correction?
(gold_prediction/docs/PREREG_USV_20260907.md:1-7)

## Pre-registration
- Selection window 202505-202605, MGC stitched 1-minute series joined to the model outputs; execution as in P1
  (decision at the close of bar j, fill at the next traded open); per-hour cost book
  (gold_prediction/docs/PREREG_USV_20260907.md:37-44).
- p = (1 + #{null >= observed}) / (N + 1), N = 500 (200 where models are retrained); BH 10 % per block and a
  global BH 10 % on all p (gold_prediction/docs/PREREG_USV_20260907.md:45-47).
- "Found" = survives the global BH, CI excludes zero at full cost, sign replicated in both semesters, positive
  independent re-read (gold_prediction/docs/PREREG_USV_20260907.md:48-49).
- Declared global family: 76-79 p across blocks B1, A, C, G, F, B2-lite, B2-LSTM, B3, D, E, H1
  (gold_prediction/docs/PREREG_USV_20260907.md:108). Prior written in advance: 10-15 % that one block survives
  (gold_prediction/docs/PREREG_USV_20260907.md:7). Holdout 2026-06 onward sealed. No power calculation.

## What was run
57 of the declared tests; 22 could not run because the saved model did not reproduce the run's predictions (the
MinMax scaler was never persisted) and because of two data limits (options only at LSTM events, CPI calendar not
reachable) (gold_prediction/docs/VERDETTO_USV_20260907.md:9-11, :128-130).

## Result
- Global BH on 57 p: zero survivors (lowest threshold 0.0018); no p passes even its own block's BH
  (gold_prediction/docs/VERDETTO_USV_20260907.md:7, :106-108).
- B1 raw direction lost at every holding; at end of day -0.176 %/trade, hit 46 %
  (gold_prediction/docs/VERDETTO_USV_20260907.md:20, :35).
- G, the fade of the raw direction at end of day: +0.1577 %/trade, CI [-0.017, +0.349], p 0.026, max-over-holdings
  p 0.0439; it is the mirror of B1 at the same 271 entries (gold_prediction/docs/VERDETTO_USV_20260907.md:43-48).
- B2-lite GBM on longer bars: direction AUC 0.512 [0.5049, 0.5201] at 15 minutes and 0.524 [0.5087, 0.5364] at
  1 hour (CI above 0.5 but below the 0.53 gate); the size forecast (Spearman 0.20-0.28) is matched or beaten by an
  ATR proxy at every granularity (gold_prediction/docs/VERDETTO_USV_20260907.md:73-79).
- B3 daily GBM on public features: AUC 0.450 (1 day) and 0.387 (5 days) (gold_prediction/docs/VERDETTO_USV_20260907.md:84).
- F vehicles: the incumbent signals in cash hours had a gross of -0.0025 %/trade before any cost, so the vehicle
  (GLD, GC, MGC) was not the issue (gold_prediction/docs/VERDETTO_USV_20260907.md:100).

## Verdict
The running session closed the gold drawer with the complete list (gold_prediction/docs/VERDETTO_USV_20260907.md:110-130), with an
independent re-read of the fade cell by a second session (:50-58). The adversarial audit of 2026-09-08:
**INSUFFICIENT EVIDENCE** — within this perimeter the evidence can neither establish an edge nor exclude one below
Sharpe about 2.7 (3.8 after BH); well-powered kills are B1 at 35 minutes / 1 hour, B3 and F; A4, C, H1, B2-LSTM and
D2 were never executed (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:286-293). Registry states per variant:
pipeline_pulita/research/ledger.csv:629-642.

## Errata affecting it
Found by the 2026-09-08 audit (VERDICT_FAMILIES_SEP2026.md), none reported by the original verdict:
- With 500 permutations the minimum attainable p (0.001996) is above the BH rank-1 threshold on 57 tests
  (0.001754): no single test could pass, however strong (:49-59).
- Six B2-lite cells ran with 50 permutations against the 200-500 the plan required (:61-68).
- 57 p are 46 distinct tests on about 15 hypotheses (2 literal duplicates, 2 empty cells, 7 mirror pairs)
  (:92-107); recomputing without them still gives no survivor (:114-118).
- A unit bug in the minimum-cost function applied a cost 100 times too small in F3 (favourable to the hypothesis,
  which failed anyway) (:265).
- The production model is not reproducible from its saved artefacts (gold_prediction/docs/VERDETTO_USV_20260907.md:11).
- Costs: 0.47 USD per side book; "unchanged by construction" in the cost recheck of 2026-10-09
  (quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:66).
- No entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns this campaign.

## What it shows and what it does not
On MGC 1-minute data over 13 months with one frozen model, no use of the signal passed the sealed criterion; the
direction information that exists (AUC about 0.52) is real but smaller than the round-trip cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b], and the
size forecast adds nothing over ATR. It does not show that the untested blocks fail (five hypotheses were never
run), and with no single test able to pass the global BH the "zero survivors" is partly a property of the design.
The end-of-day fade is marginal and unconfirmed, not falsified; its replication on bitcoin in RG was negative but
under-powered.
