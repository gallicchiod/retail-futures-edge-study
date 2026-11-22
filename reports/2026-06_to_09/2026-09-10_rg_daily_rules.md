---
ledger_campaigns: ["gold_prediction registry · RG"]
period: 2026-09-07..2026-09-08
instruments: [MGC, MBT, SIL, GC options]
verdict: "failed (F2 opening without model, F3 macro events, F4 cross-asset, F5 straddles at macro events); exploratory / INCONCLUSIVE (F1 LSTM opening fade); F2 gold overnight later FALSIFIED on retest"
original_report: gold_prediction/docs/VERDETTO_RG_REGOLE_GIORNALIERE_20260907.md
original_verdict: inside the report; re-read in gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md §5; retest in gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md §3.3
sealed_plan: gold_prediction/docs/PREREG_RG_REGOLE_GIORNALIERE_20260907.md, sha256 6eab180a72c4298d321266d286fda3234e0d8e4a3d8e85088aeca31e1d220487 (append-only history in gold_prediction/docs/prereg_seals/regole_giornaliere__PREREG_RG.sha256)
---

# RG — Daily rules ("one trade a day") on gold, bitcoin and silver micro futures

## Question
At one trade per day, costs drop to a small share of gross; is there a daily rule — with or without the LSTM
signal — that survives a sealed gate on gold, bitcoin and silver micros?
(gold_prediction/docs/PREREG_RG_REGOLE_GIORNALIERE_20260907.md:1-7)

## Pre-registration
- Same laboratory rules as P1: decision at the bar close, fill at the next traded open, per-asset per-hour cost
  books, day-level sign-flip null with 500 draws, BH 10 % per family, holdout opened once for survivors only
  (gold_prediction/docs/PREREG_RG_REGOLE_GIORNALIERE_20260907.md:9-13).
- Selection windows: gold 202505-202605, bitcoin 202507-202605, silver shorter; holdouts 2026-06 onward
  (gold_prediction/docs/PREREG_RG_REGOLE_GIORNALIERE_20260907.md:15-20).
- 32 p in five families (F1 LSTM opening fade, F2 opening without model, F3 macro events, F4 cross-asset daily,
  F5 GC straddles at macro releases) (gold_prediction/docs/PREREG_RG_REGOLE_GIORNALIERE_20260907.md:63).
- Survival in selection: p below the family BH threshold, mean net > 0 with CI excluding zero, >= 60 % positive
  months, sign replicated in both semesters (gold_prediction/docs/PREREG_RG_REGOLE_GIORNALIERE_20260907.md:74-77).
- Prior written in advance: about 25 % that at least one cell survives selection, about 10 % that one reaches
  freezing (gold_prediction/docs/PREREG_RG_REGOLE_GIORNALIERE_20260907.md:85-90). Power of the gate was not computed.
- F3 and F5 were added to the engine before being read; each addition is hashed in the seal history.

## What was run
All 32 cells; holdout not opened because no cell survived selection
(gold_prediction/docs/VERDETTO_RG_REGOLE_GIORNALIERE_20260907.md:6-7).

## Result
- F1 LSTM opening fade: gold positive (EOD exit +0.141 %/trade, CI [-0.05, +0.35], p 0.064), bitcoin negative
  in all three exits; no BH survivor (gold_prediction/docs/VERDETTO_RG_REGOLE_GIORNALIERE_20260907.md:19-31).
- F2 without model: gold overnight long passed the family BH (+0.013 % per night, p 0.004, hit 64 %) but its CI
  included zero and the first semester was negative; the 30-minute fade was positive on gold and silver but only
  in the second semester (gold_prediction/docs/VERDETTO_RG_REGOLE_GIORNALIERE_20260907.md:33-47).
- F3 macro events (46 events): no BH survivor; F4 cross-asset: nothing
  (gold_prediction/docs/VERDETTO_RG_REGOLE_GIORNALIERE_20260907.md:49-60).
- F5 straddles: buying 5 minutes before a release and selling 30 minutes after lost -660 USD/contract
  [-877, -466] on 43 events, 7 % positive (gold_prediction/docs/VERDETTO_RG_REGOLE_GIORNALIERE_20260907.md:64-68).
- Zero rules frozen (gold_prediction/docs/VERDETTO_RG_REGOLE_GIORNALIERE_20260907.md:11).
- Retest of F2 gold overnight on the 279 earlier sessions never seen by the cell (rule, cost and null unchanged):
  Sharpe +1.394 in selection, -3.977 before it, 1/13 positive months; on the full 558 sessions costs are 4.07 times
  the gross (gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:192-207).

## Verdict
The running session: zero rules frozen, programme closed, reopenable only with more history or a fourth asset
(gold_prediction/docs/VERDETTO_RG_REGOLE_GIORNALIERE_20260907.md:79-87). The adversarial audit of 2026-09-08: **RETEST** on F2 gold
overnight, **KILL** on F5 buying volatility, **INSUFFICIENT EVIDENCE** on the rest; a Monte Carlo simulation of
the five-condition gate gives 7.8 % probability of passing at a true Sharpe of 1.0 and 35 % at 2.0
(gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:346-368, :399-408). The retest then gave **FALSIFIED** for
F2 gold overnight (PIPELINE_AND_W_AUDIT.md:617). Registry states: pipeline_pulita/research/ledger.csv:648-652.

## Errata affecting it
Found by the 2026-09-08 audit (VERDICT_FAMILIES_SEP2026.md):
- The p-value tests the gross edge: the cost appears on both sides of the null comparison and cancels (:74-89).
- Continuation and fade of the same opening move are one two-sided test counted as two (3 redundant p) (:92-118).
- The price series was truncated to the model's window even for model-free families, leaving 286 earlier sessions
  unused (:150-182); the retest above used them.
- The bitcoin replication arm of F1 had 9-15 % power to see the gold effect, so "does not generalise" was not
  measured (:380-395).
- The verdict's "costs are no longer the problem (5-10 % of gross)" does not hold for the one BH survivor, where the
  cost is a large share of gross [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (:372-374).
- Costs: 0.47 USD per side book; "unchanged by construction" in the cost recheck of 2026-10-09
  (quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:66).
- No entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns this campaign.

## What it shows and what it does not
On 9-13 months of one high-volatility regime, no daily rule passed the sealed gate, and the one cell that passed
its family BH reversed on the preceding, unseen year. Buying GC straddles before macro releases lost on every event
type (a well-powered negative). The gate had very low power at plausible Sharpe ratios, so most other cells are
"not detected", not refuted; the LSTM opening fade on gold was not tested on enough history to decide.
