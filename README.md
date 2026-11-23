# Is there a net edge for a retail trader in micro futures? A pre-registered study, 2025-2026

Research on whether a retail trader with a small account can find a net, stable edge in micro futures, carried out by
Dennis Gallicchio, 2025-2026.

**What was done.** From 2025 to November 2026, one person searched for an automatic trading rule that a retail client
of a broker, with 10 000-15 000 Swiss francs and micro futures contracts, could run with a net gain after real costs,
verified on data not used to choose it. The work moved from a neural-network chain on gold (phase 1) to a staged
pre-registered pipeline with gradient-boosted trees on the Nasdaq-100, S&P 500 and gold micro futures (phase 2), and
then to other futures, crypto, options and non-price information. The method grew stricter along the way: of the 112
campaigns registered by 14/11/2026, 88 had a plan sealed before the numbers, 46 had a power calculation or a
positive control written before the measurement, and a separate validator issued the verdict in 24; the full method
was in force only from 11-12/11/2026. The trials are recorded in a ledger: 7 311 rows in 119 campaigns, 4 108 of them
with a p-value, from 29/08/2026 to 19/11/2026, with known gaps. From 09/10/2026 futures costs come from one file of
official broker and exchange price lists.

**Main conclusions.** No net edge was found with these means. No directional rule passed the gain criterion of its own
campaign. The one positive result is modest: predicting *when* a large move is coming (not *where*) reaches an AUC of about
0.84-0.86, but it is almost all clock and recent volatility, has no naive time-of-day benchmark, was never tested on
new data, and the direction that comes with it does not pay the cost. One carry rule on 49 futures passed a
confirmation on an unread period (1990-2009), with reservations, and failed the second (2022-2025). The last complete intraday system, on the micro Nasdaq over 2020-2023, lost 28 029 dollars net (p 0.81,
power 8 %): "not detected", not "absent". The only certified rule, a long position sized to a volatility target,
passes its criterion on the S&P 500 and touches it on gold, but earns less than simply staying long. The study does not
show that an edge cannot exist; it says what was not found, with which data, costs and capital, and what was never
tried. One of its main lessons is an error: in August 2026 an internally certified gain came from an entry price taken
59 seconds before the information that chose it existed.

> **Related repository.**
> [`prereg-research-agents`](https://github.com/gallicchiod/prereg-research-agents): the reusable toolkit
> extracted from this study: sealed plans, nulls with re-selection, power, cumulative Holm over a ledger, single-source
> costs, causality checks on entry and exit prices, and a Claude Code plugin with six skills and five agents with
> separated contexts. Two worked examples that run without paid data.

The full report is in Italian: [`report/RAPPORTO_DI_RICERCA.md`](report/RAPPORTO_DI_RICERCA.md). This page summarises
it in English; every number below is in the report, with its source label. An Italian version of this page is in
[`README.it.md`](README.it.md).

---

## Who this is for

Anyone weighing systematic trading with a small account who wants to see what one careful attempt found and what it
cost in method; researchers interested in pre-registration and multiple-testing correction applied to a single
author's trading research; people building research workflows with AI agents. It is not investment advice and offers
no strategy to copy.

## 1. Goal

An automatic system, preferably intraday on gold, with a positive and stable net gain after real costs, for a private
trader with 10 000-15 000 CHF and micro contracts, verified on data never used to build it. "Real costs" means the IB UK
(IBKR Pro) commission, the exchange and regulatory fees from the official price lists, and a spread measured on quotes
of the exact contract, with a floor of one tick (report, sections 3 and 5).

## 2. Context

This work was carried out by a single person, a firmware engineer, part-time, between [DA COMPLETARE: month year] and
November 2026. At first development was assisted by GitHub Copilot. Later it moved to Claude, with a multi-agent
organisation with separate roles, as these tools changed during the project.

The start date is uncertain (the sources disagree: report, section 2.4). Sealed plans and the three-role system
exist from 10-11/09/2026; earlier work, without them, is described in the report and mostly falls outside the ledger.

## 3. Method

| element | what it does | report |
|---|---|---|
| sealed plan before the numbers | hypothesis, null, benchmark, power, costs and falsification criterion written and hashed (sha256 + UTC time) before any data is read | 6.2 |
| canaries | checks with a known outcome (a planted effect must be found, a null world must not) run before the real test | 6.3 |
| causality, prices included | no decision uses data that did not exist at the moment of action, including the entry and exit prices | 6.4, 9 |
| separate validator | a separate role, an agent of the same project, recomputes the metrics from raw files with its own code and issues CONFIRMED / FALSIFIED / INCONCLUSIVE / INVALID (in 24 of the 112 campaigns registered by 14/11) | 3.2, 6.8, 7.2 |
| ledger of the trials | one row per trial, including failures and cells declared but never run (counted with p = 1); nothing before 29/08/2026 and known gaps after | 6.5, 10.4, appendix A |
| correction for multiple trials | Holm over the cumulative number of trials on the same underlying, not only within the campaign | 6.5 |
| minimum power | from 10/09/2026, below 60 % power against the declared effect no plan is run; some trials ran below it by the author's written order, among them the MNQ system at 8 % | 3.2, 6.7 |
| critical reviewer | a read-only reviewer at the end of each stage and on the final judgment | 6.9 |

## 4. The two phases

**Phase 1: the LSTM chain** ([`phase1_lstm/`](phase1_lstm/README.md)). An LSTM network on one-minute bars of micro
gold and micro bitcoin, with filters and a tree-based exit. Its internally certified gains were withdrawn after the
look-ahead error of 31/08/2026 was found: the entry price was taken before the signal that chose it existed. After the
correction and a re-validation with 14 techniques, nothing was confirmed. The chain is kept as a historical exhibit,
switched off; the README tells the story and what was left.

**Phase 2: the staged pre-registered pipeline** ([`pipeline/`](pipeline/README.md)), internally called *goal_train*.
One pipeline in stages, each with a manifest, schemas, seals and bit-identical regeneration from scratch: data (1),
model inputs (2), labels (3), the "when" model (4), direction and size (5). Stage 6 (selection) was falsified;
stages 7-10 were never reached. Each stage has its own README with inputs, outputs, checks and results.

Later campaigns (long horizons, market families, non-price information, "last doubts", crypto) are in the report and in
the ledger as results; their code depends on paid data and stays in the private archive.

## 5. Work done

The coverage map has 58 lines (57 lines of work in 11 chapters, A-K, plus the cells never run); chapter L, non-price
information, was added on 20/11 with 5 more lines. 52 distinct lines have at least one test run (one of them, the
order flow on crypto perpetuals, ran but had no cell examinable for power). Grouped by the gross-return table, the 112
campaigns registered by 14/11 form 47 families (report, sections 1 and 8.8).

| chapter | question | markets | period (2026) | outcome |
|---|---|---|---|---|
| A · neural networks | does an LSTM on 1-minute bars predict when and which way? | micro gold, micro bitcoin | Aug-Sep, 14/10 | gains withdrawn; 0 of 14 confirmed |
| B · trees on intraday direction | does a GBM predict direction at 1-480 minutes well enough to pay costs? | gold, bitcoin, Nasdaq, S&P | Sep-Oct | 0 of 192, 0 of 200, 0 of 168; right direction 49-52 % vs 51-59 % needed |
| C · the "when" and the staged pipeline | does knowing when a large move comes, then its direction, give a system? | MNQ, MES, MGC | Oct-Nov | "when" real but mostly clock and volatility; selection falsified; MNQ −28 029 USD |
| D · classic rules | breakouts, momentum, trend, seasonality, mean reversion | several futures and crypto | Sep-Oct | 0 pass |
| E · more markets, trend, capital | does a basket or a longer horizon change the answer? | up to 49 futures | Sep-Nov | no market selectable; capital gate not passed |
| F · high frequency and quotes | is there direction at 1-240 minutes or on single trades? | gold, MNQ | Sep-Nov | 0 of 96; first-level quote imbalance at chance |
| G · order flow | do imbalanced aggressive trades anticipate price? | Solana and Dogecoin perpetuals | Oct-Nov | not passed or not examinable for power |
| H · options | does buying or selling volatility, or "when" with options, pay? | gold options, Cboe indices, XSP, 0-DTE | Sep-Nov | volatility premium present, not an edge |
| I · crypto direction | do direction models on bitcoin and others beat staying long? | BTC, ETH and others | Sep-Oct | 0 of 42, 0 of 84, 0 of 84 |
| J · carry and funding rate | does collecting perpetual funding beat the risk-free rate? | BTC, ETH, SOL | Oct-Nov | 12 of 12 variants fail the account criterion |
| K · the slow system | does a volatility-targeted long position meet an investment criterion? | ES, gold | Sep-Oct | ES passes, gold at the limit; not an edge |
| L · non-price information | CFTC positions, announcement days, auctions, futures curve | 127 source-market pairs | 19-20/11 | no test reaches 60 % power |

Data: for the final pipeline, Databento CME one-minute bars from 2017-01-01 and daily bars from 2010-06-06, and
one-minute best quotes of the micros for the spread; other campaigns used spot gold, options, Cboe volatility indices,
ETFs, a daily multi-asset futures panel, the free Binance archive and free non-price sources (CFTC, macro and Fed
calendars, Treasury auctions, EIA and USDA). The pipeline never opened the 2024-2025 exam period, and the confirmation
data bought from 28/09/2025 was never read (report, 5.1-5.2).

## 6. Results

- **No net edge with a retail trader's means** (report, 8.1 and 13).
- **The one positive result is "when", not "where", and it is modest.** The stage-4 model predicts whether a move of at least 0.75 typical ranges comes
  in the next 30 minutes, with an AUC of 0.8642 on the Nasdaq, 0.8527 on the S&P 500 and 0.8387 on gold (2019-2023);
  almost all of it is time of day and recent volatility; there is no naive time-of-day benchmark, it was never tested
  on new data, its label unit was redefined after the data were opened, and the direction measured with it pays less
  than the cost (report, 8.2).
- **The certified slow system is not an edge.** Volatility-targeted long on ES: +246.8 % net vs +598.8 % for staying
  long, Sharpe 0.70 vs 0.79; on gold +108.2 % vs +150.2 %, exactly 50.0 % positive months, the criterion touched, not
  passed with margin (report, 8.3). It was certified with a criterion declared by the author, outside the sealed-plan
  method.
- **Near cases.** A carry rule on 49 futures had a net Sharpe of 0.81 on an unread period (1990-2009), then 0.14 and
  three criteria failed on 2022-2025; it reached confirmation by the author's decision after failing one exploration
  criterion, its 49 markets were chosen in 2026 (survivorship), it is closed under the sealed rules and not operable
  below 100 000 dollars. The other near cases, and why none is an edge, are in the report (8.7).

## 7. Costs, speed and capital

A retail client pays the non-member exchange fee (about four times the member fee on micro index futures), the first
commission tier, and the spread; it sees snapshots every 250 ms and sits about 113 ms round-trip from Chicago, against
latency races of 5-10 microseconds (measured on FTSE 100 stocks); and a single full-size Nasdaq contract needs ten times the margin of a micro.
With 15 000 CHF one line of work stopped on capital before any return was read (a trend portfolio of micros: two
asset classes of the three needed), and capital also rules out holding a micro on gold, S&P, Nasdaq, oil or silver at a
horizon of days (report, 5b, 8.8 and 11.7).

![Share of correct directions needed to pay one round trip, by exit horizon](report/figure/pareggio_per_orizzonte.png)

*The share of correct directions needed just to pay one round trip, by exit horizon (labels in Italian: "versi giusti
necessari per pareggiare" = correct directions needed to break even; "giorno" = one decision per session). On the
Nasdaq with micro costs it goes from 52.9 % at 15 minutes to 50.8 % at 240; on gold from 58.7 % to 52.5 %. The
tree models on intraday direction measured 49-52 % (chapter B above). Report, section 5b; the plotted values are in
[`report/figure/pareggio_per_orizzonte.csv`](report/figure/pareggio_per_orizzonte.csv).*

## 8. Limitations and what was not tried

Data already read in earlier campaigns, rules changed along the way, low power in many cells, an incomplete ledger
(nothing before 29/08/2026, gaps after it), decisions taken by agents, verification that is mostly internal, costs the model does not contain
(report, section 10). Not tried: the full order book and millisecond trades, execution below one second, CME order
flow, stages 7-10 of the pipeline, the 2024-2025 exam, trend on 20-30 markets (not operable with this capital), real
option prices (report, 8.4 and the last column of 8.1).

## 9. Lessons for anyone taking the same road

1. Set a time and money limit, and a closing rule, before the tests.
2. Count every trial: each discarded variant raises the bar for the next one.
3. Check the entry price before anything else: the most expensive defect of this project was one minute.
4. Compute power before the data.
5. Compare with simply staying long, and with random entries at the same hour and volatility.
6. Take costs from the price list, never from memory.
7. Capital is a constraint, not a detail.
8. With agents: separate the roles, make the validator recompute rather than reread, and enforce the rules that matter
   in code.

(report, section 12)

## 10. How to read this repository, and what can be reproduced without paid data

| folder | content |
|---|---|
| [`report/`](report/) | the research report (Italian), verified references, figures |
| [`ledger/`](ledger/README.md) | the public ledger of the trials (7 311 rows), campaign summaries, method-coverage table, builders |
| [`errata/`](errata/ERRATA.md) | every error found, numbered 1-81, with its effect on the numbers (English and Italian) |
| [`phase1_lstm/`](phase1_lstm/README.md) | code of the LSTM chain, switched off, with the story of the look-ahead error |
| [`pipeline/`](pipeline/README.md) | code of the staged pre-registered pipeline, one README per stage, a synthetic example |
| [`reports/`](reports/README.md) | English summaries of the 112 campaigns registered by 14/11, written before 18/11 for an earlier draft (some carry older cost figures; the report and the ledger prevail) |
| [`data/`](data/) | the public cost file: official fees with URL and date, no measured spreads |
| [`docs/reproduce.md`](docs/reproduce.md) | what data to buy again, from whom, for which symbols, schemas and dates; the order of the pipeline and what cannot be reproduced from this repository alone |
| [`scripts/`](scripts/) | builders of the public cost file, the method-coverage table and the campaign-summary index |

**Reproducible from this repository alone:** every count of the ledger and the cumulative Holm correction (report,
appendix E); the fee part of the cost file against the cited price lists; the pipeline and its tests on synthetic data.
**Not reproducible without buying the data again:** every market measurement. The data (Databento, IBKR) cannot be
redistributed and is not here; `docs/reproduce.md` lists what to buy. Numbers that come from private result files are
labelled in the report and can be checked only with the private archive (report, 10.6).

## Licence and citation

Text, report, ledger and figures: CC BY 4.0 ([`LICENSE`](LICENSE)). Code: Apache-2.0
([`LICENSE-CODE`](LICENSE-CODE)). To cite this work, see [`CITATION.cff`](CITATION.cff).

This is research, not investment advice.
