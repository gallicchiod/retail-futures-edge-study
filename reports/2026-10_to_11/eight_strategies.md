---
ledger_campaigns: ["quadro_ricerca · otto_strategie S1", "quadro_ricerca · otto_strategie S2", "quadro_ricerca · otto_strategie S3", "quadro_ricerca · otto_strategie S6"]
period: 2026-10-05..2026-10-05
instruments: [SPY, IEF, EFA, EEM, TLT, LQD, GLD, DBC, XSP/SPX options, VX/VXM futures, QQQ, MES, MNQ, futures of the S6 signals (CL, NG, NQ in the ledger)]
verdict: "S1 17/17 pass the investment criterion (confirmation only paper-forward); S2 0/21; S3 3/11 pass the exploration, never confirmed (erratum 99; the source says 0/11); S6 0/24 (all NON RILEVABILE [not detectable] for power)"
original_report: quadro_ricerca/risultati/otto_strategie/S1_RAPPORTO.md (S1); none for S2, S3, S6
original_verdict: quadro_ricerca/risultati/otto_strategie/DECISIONE_2.md
sealed_plan: quadro_ricerca/PREREG_OTTO_ESPLORAZIONE.md, seal sha256 cce33dd88a280060656c7ada0bd2ee131918ad774df9dcba22c84dc2f92b964b (quadro_ricerca/docs/prereg_seals/PREREG_OTTO_ESPLORAZIONE.sha256)
---

# Eight strategies (S1, S2, S3, S6 tested), October 2026

## Question

Can one of eight retail strategies, each tradable from an IB UK account, show a net edge after real Interactive Brokers
costs on an exploration window? Four were tested: S1 diversified long portfolio of ETFs at controlled risk, S2 the
volatility premium with defined risk (XSP/SPX put spreads, short VIX futures), S3 the overnight drift (SPY/QQQ, MES/MNQ),
S6 limit-order entry for the sealed F/G event signals of the thirteen-families campaign. S4 (equity factors), S5 (PEAD),
S7 (mergers) were not tested by the author's decision, S8 (short leveraged ETFs) was not testable
(`quadro_ricerca/risultati/otto_strategie/DECISIONE_2.md:3-5`, table at lines 12-21).

## What was pre-registered

- Plan sealed before any strategy return was computed (`quadro_ricerca/PREREG_OTTO_ESPLORAZIONE.md:3-5`); at most 25
  variants per strategy, all listed in the plan.
- Windows: exploration up to 2019-12-31; confirmation 2020-01-01 → 2025-09-26 only for data never touched by the project;
  holdout from 2025-09-28 never on disk (`PREREG_OTTO_ESPLORAZIONE.md:19-20`).
- S1 passes if its net excess Sharpe beats buy-and-hold of the same 8 ETFs at equal volatility, or its maximum drawdown is
  at most 2/3 of that benchmark with net return not more than 1 point lower, and net return beats the T-bill
  (`PREREG_OTTO_ESPLORAZIONE.md:56-60`).
- S2-S8 pass only if all seven criteria hold: net excess > 0 with IC95 lower bound > 0; null p < 0.05; correlation with
  SPY < 0.5 or Sharpe above SPY; positive in 2 of 3 thirds and without the best year; positive with doubled spread and
  slippage; single-event loss < 25 % of capital; Benjamini-Hochberg at 10 % over all S2-S8 variants together
  (`PREREG_OTTO_ESPLORAZIONE.md:62-70`).
- Power: for S2-S8 only (S1 has none), a positive control plants Sharpe 0.25 / 0.5 / 1.0 in zero-mean bootstrap series; a variant with recovery
  below 0.5 at intensity 0.5 is NON RILEVABILE [not detectable] and cannot pass (`PREREG_OTTO_ESPLORAZIONE.md:47-52`).
- Null: 1 000 repetitions, seed 42; causality canary ("clairvoyant" variant must be flagged) for each engine
  (`PREREG_OTTO_ESPLORAZIONE.md:40-46`).
- Costs: IBKR commissions and fees, measured half-spread with a 1-tick floor for futures, bid/ask at 15:45 ET for
  options, closing/opening auctions for ETFs (`PREREG_OTTO_ESPLORAZIONE.md:22-37`).

## What was run

17 S1 variants, 21 S2, 11 S3, 24 S6 (ledger rows: 17 / 21 / 11 / 24; 0 / 21 / 11 / 24 with a p-value,
`pipeline_pulita/research/ledger_riconciliazione.md:115`). Data spend 143.2 USD of a 250 USD cap
(`DECISIONE_2.md:40-41`).

## Result

- **S1**: 17 of 17 variants pass the investment criterion; finalists S1.17 (60/40 SPY/IEF with managed volatility,
  Moreira-Muir) and S1.03 (risk parity on 8 ETFs) (`DECISIONE_2.md:14`). Exploration 2007-02 → 2019-12, 10 000 USD:
  S1.17 net 8.2 %/year, net Sharpe 0.82 [0.35; 1.27], maximum drawdown −17.4 %; the same ETFs at fixed weights
  7.8 %, Sharpe 0.66, drawdown −32.3 % (`quadro_ricerca/risultati/otto_strategie/S1_RAPPORTO.md:29,33`). The Sharpe
  difference of S1.17 against the same ETFs at fixed weights is +0.15 [−0.13; +0.43], not significant
  (`S1_RAPPORTO.md:44`); that of S1.03 against its own ETFs at fixed weights is +0.21 [+0.02; +0.43], significant, with a
  return 0.3 points lower (`S1_RAPPORTO.md:45`). On 2011-05 → 2019-12 the fixed 60/40 does better (Sharpe 1.10 against 1.03 for S1.17,
  `S1_RAPPORTO.md:49-52`): the advantage comes from 2008 alone. Report's own line: "an orderly way of staying invested,
  not an edge over the market" (`S1_RAPPORTO.md:3-5`).
- **S2**: 0 of 21. Monthly XSP put spreads −6 % to −29 %/year; weeklies −17 % to +0.5 %; short VIX futures +1 % to
  +7 %/year but IC95 always containing zero (`DECISIONE_2.md:15`).
- **S3**: 3 of 11 (S3.02, S3.05, S3.06); the source says 0 of 11, but its seventh criterion had never been computed
  (erratum 99). SPY/QQQ overnight gross about +4 bps per night, above a cost of about 2 at 10 000 USD (report, section
  5b). Never confirmed; against buy and hold at equal volatility the difference cannot be told from zero; MES/MNQ NON RILEVABILE or negative (`DECISIONE_2.md:16`).
- **S6**: 0 of 24. Limit orders miss 3-27 % of orders and the missed ones are the best trades (S6.01: filled +14 bps
  gross, missed +42 bps); all NON RILEVABILI for power (`DECISIONE_2.md:19`).

## Verdict and by whom

No separate validator verdict exists. The outcome is written in the decision document
`quadro_ricerca/risultati/otto_strategie/DECISIONE_2.md`, which states it contains no recommendation (line 7). S2, S3
and S6 have no report of their own (inventory section (c)); their outcomes are only in that document. No model or
effort is recorded for these rows (`ledger_riconciliazione.md:35-39`). S1's historical confirmation is impossible
because 2020-2025 ETF data had already been read by earlier studies: only paper trading forward remains
(`DECISIONE_2.md:3-5`; `PREREG_OTTO_ESPLORAZIONE.md:93`).

## Errata affecting it

- VX spreads before 2018-11-04 are not measurable; the plan uses the 90th percentile of the measured 2018-11 → 2019-12
  half-spread as a declared estimate (`PREREG_OTTO_ESPLORAZIONE.md:33-35`).
- XSP option quotes before 2020 are very wide; crossing them costs more than the premium
  (`quadro_ricerca/risultati/otto_strategie/DECISIONI_NON_PREVISTE.md`, item 19; `DECISIONE_2.md:15`).
- S6 rows: all variants are NON RILEVABILE, so "0 of 24" is a lack of power, not a falsification.

## What it does and does not show

- It shows that, with these data and IBKR retail costs, none of the 45 variants of S2 and S6 passed the sealed
  exploration criteria; for S6 the reason is lack of power (not detected). Three of the 11 variants of S3 passed them and
  were never confirmed (erratum 99): not a demonstrated edge.
- It shows S1 as a risk-control portfolio whose benefit in 2007-2019 is a smaller drawdown concentrated in one crisis.
- It does not show anything out of sample for S1: there is no confirmation, only a possible paper-forward test.
- It says nothing about S4, S5, S7, S8 (not tested).
