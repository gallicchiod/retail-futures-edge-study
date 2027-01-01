# Is there a net edge for a retail trader in micro futures? A study with sealed plans, 2025-2026

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24624366.svg)](https://doi.org/10.5281/zenodo.24624366)

Research on whether a retail trader with a small account can find a net, stable edge in micro futures, carried out by
Dennis Gallicchio with the help of artificial-intelligence agents. The study was declared closed in November 2026; further
trials were run in December 2026 (appendix K). A preprint article derived from the report is in [`paper/`](paper/paper.pdf).

**What was done.** Up to November 2026, one person looked for the technique that gives the best trading signal
(when the market is about to move, by how much, which way) and for a way to turn it into a net gain after real costs,
on several markets, verified on data not used to choose it. The plan and the mandates up to 17/11/2026 set the account
of a retail client of a broker, 10 000-15 000 Swiss francs (CHF) and micro futures contracts, as a condition; from 17/11
capital is reported apart; in version 1.1 of the study (24/11) the author specifies that the figure was an example of a
realistic account, not a ceiling (section 1). The research closed on 20/11/2026. The versions of this study:

- 1.0 (22/11): the study as first published;
- 1.1 (24/11): the exam trial of the "when";
- 1.2 (25/11): corrections, no number changed;
- 1.2.1 (26/11): wording and order-of-magnitude costs after the final review, no result changed;
- 1.3.0 (26/11): the extension of 26/11, no trial run;
- 1.3.1 (27/11): a reading of the scenario rows and the declared deviations of the last campaign (erratum 87), no number changed;
- 2.0.0 (27/11): the total closure (broker comparison, options with real prices, coverage map of 112 lines), no earlier number changed;
- 2.1.0 (27/11): the pre-publication checks (erratum 89, `docs/COST_CHECK_PHASE1.md`), the preprint article in [`paper/`](paper/paper.pdf) and the corrections after its referee review ([`paper/REVIEW_RESPONSE.md`](paper/REVIEW_RESPONSE.md)); no number changed.
- 2.1.1 (28/11): title without "pre-registered"; no number changed.
- 2.1.2 (28/11): the author's statement, section 9.3 completed; no number changed.
- 2.1.3 (28/11): author's statement without the sentence on the price lists, which the author had not checked; no number changed.
- 2.1.4 (28/11): version for the Zenodo archive (DOI), no content change.
- 2.2.0 (8/12): the high-frequency extension of December 2026 ([appendix I](report/HIGH_FREQUENCY_EXTENSION.md)); the filter is FALSIFIED in the five cells that admit a verdict and undecided where power is lacking, with an estimated net negative in all nine measured cells; under the sealed rule the order-flow data are not worth buying, nothing was bought; the conclusions do not change.
- 2.2.1 (9/12, not released separately, included in 2.3.0): descriptive controls against a null distribution ([appendix J](report/NULL_DISTRIBUTION_CONTROLS.md)); no number changed.
- 2.3.0 (1/1/2027): the trials of December 2026 ([appendix K](report/DECEMBER_2026_TRIALS.md)) and errata 92-102, which correct some counts and one verdict of the earlier versions and qualify three statements; literature updated to 1/1/2027 (report, 4.6), with the new regulatory fee and the E-nano contracts (report, 5 and 8.11). Details of every version: [`CHANGELOG.md`](CHANGELOG.md).

The work moved from a neural-network chain on gold (phase 1, an LSTM: long short-term memory
network) to a staged pre-registered pipeline with gradient-boosted trees (GBM: gradient boosting machine) on the
Nasdaq-100, S&P 500 and gold micro futures (MNQ, MES, MGC), studied on the corresponding full-size contracts (NQ, ES,
GC) (phase 2), and then to other futures, crypto, options and non-price information. The method grew stricter along the way: of the 112
campaigns registered by 14/11/2026, 88 had a plan sealed before the numbers, 46 had a power calculation or a
positive control written before the measurement, and a separate validator issued the verdict in 24; the full method
was in force only from 11-12/11/2026. The trials are recorded in a ledger: 7 394 rows in 133 campaigns (version 2.1; the extension of December 2026 adds 65 rows in a separate file), 4 117 of them
with a p-value, from 29/08/2026 to 27/11/2026, with known gaps. From 09/10/2026 futures costs come from one file of
official broker and exchange price lists.

**Main conclusions.** No confirmed net edge was found with these means: no directional rule passed both the exploration and a
confirmation on data kept apart (the overnight drift on SPY and QQQ passed the exploration in 3 variants of 11 and was never confirmed, erratum 99), and the last complete intraday system, on MNQ over 2020-2023, lost 28 029 dollars net (p 0.81, power 8 %:
"not detected", not "absent"). The one positive result is modest: a GBM predicts *when* a large move is coming (not
*where*) with an AUC (the probability that a moment with the move gets a higher score than one without: 0.5 is chance,
1 is perfect) of 0.84-0.86, almost all from clock and recent volatility, and the direction that comes with it does not
pay the cost. Tested once after the closure (on 24/11) on the 2024-2025 exam period, kept closed by the pipeline, that model holds on
new data on the Nasdaq and the S&P 500 (AUC 0.886-0.895; on gold the trial does not decide), but there it beats a
simple hour-plus-volatility rule by less than a useful margin, and the period had been touched by nearby trials, so
even this is a research hypothesis. The only certified rule, a long
position sized to a volatility target, passes its criterion on ES and touches it on gold, but earns less than simply
staying long.

With more capital and full-size contracts (the first, the S&P 500, from about 62 000 francs) no edge could be measured with the data in house: none of the three best candidates could even be examined (report, 8.10).

The last step, on 27/11 (version 2.0.0), gave a final state to every remaining line of the coverage map: with the cheapest broker that publishes its price list (whether it accepts a Swiss resident was not verified, erratum 88), nothing changes (exchange fees and the spread are the same for everyone); options at real prices were not bought, because the chance of detecting an effect was below 0.1 % (the rule asks for 40 % before buying anything); and all 112 lines of the coverage map now have a state: 54 tested, 40 too weak to be examined (the power calculation is attached), 18 out of reach (an order of magnitude of the cost with its source, or the reason why it cannot be given, is attached; the attachments are the last column of `ledger/coverage_map.csv` and of appendix H of the report).

**With the means of a private individual, up to 250 000 francs, no net edge was found; on 27/11/2026 the study was
declared closed.** By its rule it reopens only with new data or a documented change in costs. The rule was not respected in
December 2026 (appendix I.1, appendix K, erratum 92). What we know, what we do not know and what cannot be known with these means are in the report, sections 8.12 and 8.13. The study does not show that an edge cannot exist; it says what was not found, with which data, costs and
capital, and the main things that were never tried (section 8 below; report, 10.8).

**December 2026 (version 2.3.0).** **The study found neither a steady gain nor a single automatic system that always
works.** After the closure the author ran further trials on micro futures, largely on years already read: the clause
above was not respected for them (errata 92). None of the rules passed every check; the simple "when" rule was confirmed
on files never opened before on 4 markets of 7: it says that a large move is more likely, not how large it will be nor which way (it
comes in 22-45 % of cases), and its probability is too high by 3 to 16 points. Details and limits: [appendix K](report/DECEMBER_2026_TRIALS.md). Their rows are in a separate file:
8 199 rows, 15 658 trial rows in all with the two earlier files, plus the 100 descriptive rows of appendix J.

> **Related repository.**
> [`prereg-research-agents`](https://github.com/gallicchiod/prereg-research-agents): the reusable toolkit
> extracted from this study: sealed plans, nulls with re-selection, power, cumulative Holm over a ledger, single-source
> costs, causality checks on entry and exit prices, and a Claude Code plugin with six skills and five agents with
> separated contexts. Two worked examples that run without paid data.

The full report is [`report/RESEARCH_REPORT.md`](report/RESEARCH_REPORT.md), an English translation of the Italian
original [`report/RAPPORTO_DI_RICERCA.md`](report/RAPPORTO_DI_RICERCA.md), which prevails where the two differ. This page
summarises it; every number below is in the report, with its source label, or in the documents linked from it. An Italian version of this page is in
[`README.it.md`](README.it.md).

---

## Who this is for

Anyone weighing systematic trading with a small account who wants to see what one careful attempt found and what it
cost in method; researchers interested in pre-registration and multiple-testing correction applied to a single
author's trading research; people building research workflows with AI agents. It is not investment advice and offers
no strategy to copy.

## 1. Goal

Find the technique that gives the best signal, turn it into an automatic system with a positive and stable net gain
after real costs, verified on data never used to build it, and from there read the capital it needs. The work started
intraday on gold and widened to other markets. The plan and the mandates up to 17/11/2026 set the account of 10 000-15 000
Swiss francs as a condition (the plan: "the system must have a positive and stable net result after the real costs of
a capital of 10,000-15,000 francs"; mandate of 7/11: "real constraint"; capital gates before the returns on 15/11 and
17/11). From 17/11 the mandates ask for capital to be reported apart, without it excluding anything. In version 1.1
of the study (24/11; the research had closed on 20/11) the author specifies that the figure was an example of a realistic account, not a ceiling: the aim was to find
the technique with the best signal and from there the capital it needs (report, section 3.1; what the documents measure
with more capital is in [`docs/ANALYSES.md`](docs/ANALYSES.md#6-three-ideas-that-explain-the-result)). "Real costs" means the Interactive Brokers UK
(IB UK, IBKR Pro) commission, the exchange and regulatory fees from the official price lists, and a spread measured on quotes
of the exact contract, with a floor of one tick (report, sections 3 and 5).

## 2. Context

This work was carried out by a single person, a firmware engineer, part-time, up to December 2026; the first trace
kept is a commit of 16/03/2025 that captures a project already in existence. At first development was assisted by GitHub Copilot. Later it moved to Claude, with a multi-agent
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
| critical reviewer | a read-only reviewer at three fixed moments: the end of each stage, before an integration, the final judgment | 6.9 |

## 4. The two phases

**Phase 1: the LSTM chain** ([`phase1_lstm/`](phase1_lstm/README.md)). An LSTM network on one-minute bars of micro
gold and micro bitcoin, with filters and a tree-based exit. Its internally certified gains were withdrawn after the
look-ahead error of 31/08/2026 was found: the entry price was taken before the signal that chose it existed. After the
correction and a re-validation with 14 techniques, nothing was confirmed. The chain is kept as a historical exhibit,
switched off; the README tells the story and what was left.

```mermaid
flowchart LR
    A1["1 · Data<br/>one-minute bars<br/>micro gold (MGC),<br/>micro bitcoin (MBT)"]
    A2["2 · Inputs<br/>34 curated features"]
    A3["3 · LSTM<br/>multitask network,<br/>retrained every month<br/>on a rolling 120 days"]
    A4["4 · Filters<br/>chain of filters<br/>on the signals<br/>(P-ROLL)"]
    A5["5 · Exit<br/>graded exit with a<br/>gradient-boosting<br/>model (GBM), until 19/08"]
    A6["6 · Replay with costs<br/>monthly certificates<br/>(the look-ahead on the<br/>entry price was here)"]
    A1 --> A2 --> A3 --> A4 --> A5 --> A6
```

**Phase 2: the staged pre-registered pipeline** ([`pipeline/`](pipeline/README.md)), internally called *goal_train*.
One pipeline in stages, each with a manifest, schemas, seals and bit-identical regeneration from scratch: data (1),
model inputs (2), labels (3), the "when" model (4), direction and size (5). Stage 6 (selection) was falsified;
stages 7-10 were never reached. Each stage has its own README with inputs, outputs, checks and results.

```mermaid
flowchart TB
    subgraph PIPE["Staged pipeline (goal_train)"]
        direction TB
        S1["1 · Data<br/>Databento one-minute bars, continuous series<br/>corrected at contract rolls, checks"]
        S2["2 · Inputs<br/>93 causal columns<br/>with a fixed schema"]
        S3["3 · Labels<br/>what to predict: when,<br/>how much, which way"]
        S4["4 · When<br/>GBM model: is a<br/>large move coming?"]
        S5["5 · How much and which way<br/>GBM models: how large<br/>and in which direction"]
        S6["6 · Selection<br/>which trades to keep<br/>(falsified)"]
        S7["7 · Entry and exit<br/>(never run)"]
        S8["8 · Position size<br/>(never run)"]
        S9["9 · Adaptivity<br/>retraining over time<br/>(never run)"]
        S10["10 · Judgement<br/>money on the whole system,<br/>then the exam on closed data<br/>(never run)"]
        S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S8 --> S9 --> S10
    end
    COSTS["Costs<br/>one file from the official price lists<br/>automatic check before every run"]
    VAL["Validation<br/>sealed plan · canaries ·<br/>recomputation with separate code · verdict"]
    LED["Ledger of the trials<br/>one row per trial ·<br/>cumulative correction (Holm)"]
    COSTS -.-> S1
    COSTS -.-> S6
    COSTS -.-> S10
    S3 -.-> VAL
    S4 -.-> VAL
    S5 -.-> VAL
    S6 -.-> VAL
    VAL --> LED
```

The second diagram is the one of the report (section 2.2).

### The two chains side by side

| | phase 1: LSTM + GBM | phase 2: GBM + GBM | documents |
|---|---|---|---|
| period (2026) | July-August, closed in September (written verdicts kept from 12/07; ledger rows from 29/08) | 11/10 to 13/11 | report [2.4](report/RESEARCH_REPORT.md) |
| markets | micro gold (MGC), micro bitcoin (MBT) | research on GC, ES, NQ; every trade costed on MGC, MES, MNQ | [`phase1_lstm/`](phase1_lstm/README.md) · [`pipeline/`](pipeline/README.md) |
| data | one-minute bars; the oldest campaigns used historical bars of IB UK, TwelveData, Binance and Coinbase | Databento one-minute bars of the CME (Chicago Mercantile Exchange) from 2017-01-01, one-minute best quotes of the micros for the spread | report 5.1 · [`docs/reproduce.md`](docs/reproduce.md) |
| model inputs | 34 curated features | 93 causal columns; the "when" model uses 59 (volatility, clock, calendar) | [`pipeline/s02_ingressi/`](pipeline/s02_ingressi/README.md) |
| first model | multitask LSTM, retrained every month on a rolling window of 120 days (about four months) | GBM for "when" (stage 4) | [`pipeline/s04_quando/`](pipeline/s04_quando/README.md) · [summary](reports/2026-10_to_11/stage4_when.md) |
| training | short rolling window: no production model saw more than four months | long history: each yearly fold is fitted on everything from 2017-01-01 | [`docs/ANALYSES.md`](docs/ANALYSES.md) |
| second model | GBM for the graded exit, until 19/08 | GBM for "how much" and "which way" (stage 5) | [`pipeline/s05_quanto_verso/`](pipeline/s05_quanto_verso/README.md) · [summary](reports/2026-10_to_11/stage5_quantity_direction.md) |
| "when" | after a signal the market moved about 38 % more than normal, without a direction | AUC 0.864 (Nasdaq), 0.853 (S&P 500), 0.839 (gold; the value of the model with the two partner columns made causal, equal to the third decimal to the frozen one), almost all clock and volatility; on the 2024-2025 exam period 0.886 / 0.895 / 0.815, better than an hour-plus-volatility rule by less than a useful margin on Nasdaq and S&P 500 | report 8.2, 8.9, 9.4 |
| direction | AUC 0.490-0.494 on about 2.3 million bars; below 0.50 in 66 market-months of 70 | AUC 0.53-0.56 in 3 cells of 7; the break-even is 52.1 % correct directions on the Nasdaq at the most moving moments (a share, not an AUC: different measures) | report 2.3, 8.2 |
| money | certified +24.06 % with the look-ahead; −21.84 % with the causal entry, −14.22 % with a limit order | selection: 0 admissible cells of 32; complete system on MNQ −28 029 USD (p 0.81, power 8 %) | report 9.2, 8.6 · [summary](reports/2026-10_to_11/night_mnq_intraday_system.md) |
| checks | internal certificates; parity check on minute and side only | sealed plan per stage, canaries, separate validator, bit-identical regeneration | report 6, 9.3 |
| outcome | 14 techniques re-validated: 0 confirmed, 9 falsified, 3 undecided, 2 invalid | stage 6 falsified on 11/11; stages 7-10 never run | [summary](reports/2026-06_to_09/2026-09-08_lstm_chain_closure_and_revalidation.md) · [summary](reports/2026-10_to_11/stage6_selection.md) |

**Did the trees beat the network?** On the "when", on gold they did better or as well (a reading after the fact); in money, neither chain pays its costs. The move to the
trees dates from September (the chain was switched off by 14/09); two direct comparisons run on 08-12/10 then decided
not to restore the chain ([all the numbers](docs/ANALYSES.md#3-the-network-against-the-trees-on-the-when); they come
from private documents and carry no label of the report). The network of phase 1, as it was, loses against a GBM
retrained every month on all 18 targets and on both markets, also on the target it was trained for (a pivot within 35
bars, gold: AUC 0.774 against 0.840); adding its predictions to the GBM never beat the GBM alone (0 targets of 36). A
network trained again from scratch with the same scheme as the GBM, tested on 2020-2025, is behind the GBM in 6 cells of
6 on gold with the mean of its seeds (on the "when": AUC 0.840 against 0.851 at 15 minutes, 0.818 against 0.834 at 60,
0.764 against 0.778 at 240; with the ensemble of the seeds two gold cells are level), and on bitcoin ahead in 3 cells of
6, level in 1, behind in 2. The inputs of that run had defects that use the future: on gold the GBM moves by at most
0.0025 of AUC, the rows on filled minutes are not measured, and on bitcoin and on the network there is no measurement
([details](docs/ANALYSES.md#3-the-network-against-the-trees-on-the-when)). Retraining costs about 10 minutes of CPU a
month for the GBM and 12-15 hours for the network. By the rule written on 09/10, before the end of the third trial, the
network was not eliminated, for three reasons: the first trial (a review of 7/10) is not a comparison, no target is common to the three
trials, and the network is ahead in three bitcoin cells; the reading by market (gold: GBM adopted; the network stays
archived) was chosen by the author on 12/10 after seeing the results. A third comparison, on 13-14/10
([summary](reports/2026-10_to_11/target_gbm_v2.md)), asked whether the instants chosen by the network hold opportunities
the GBM misses: instants yes, opportunities no (lift 0.85-1.08 on gold at equal hour and volatility; of 342 rule
trials, 2 remain, both on bitcoin and below the round trip). The direction figures in the table come from different
set-ups and are not a like-for-like comparison.

Everything that was analysed in the two phases, step by step (label sweeps, sweeps before and after the network, the
GBM stages, SHAP (SHapley Additive exPlanations: the weight of each column in a prediction), the attempts to turn the signal into money, what the documents measure with more capital), is in
[`docs/ANALYSES.md`](docs/ANALYSES.md).

Later campaigns (long horizons, market families, non-price information, "last doubts", crypto) are in the report and in
the ledger as results; their code was not cleaned up for publication, depends on the private archive and stays there.

## 5. Work done

The coverage map has 112 lines, in chapters A-N, the brokers and the questions of the mandate (`ledger/coverage_map.csv`); each line is in exactly one state: 54 tested (a verdict or a saved measurement exists), 40 not examinable for power, 18 out of reach (report, sections 8.1 and 8.12). The table below summarises chapters A-M. Grouped by the gross-return table, the 112
campaigns registered by 14/11 form 47 families (report, sections 1 and 8.8).

| chapter | question | markets | period (2026) | outcome | documents |
|---|---|---|---|---|---|
| A · neural networks | does an LSTM on 1-minute bars predict when and which way? | micro gold, micro bitcoin | Aug-Sep, 14/10 | gains withdrawn; 0 of 14 confirmed | [phase1_lstm](phase1_lstm/README.md) · [LSTM re-validation](reports/2026-06_to_09/2026-09-08_lstm_chain_closure_and_revalidation.md) · [LSTM vs GBM](reports/2026-10_to_11/target_gbm_v2.md) |
| B · trees on intraday direction | does a GBM predict direction at 1-480 minutes well enough to pay costs? | gold, bitcoin, Nasdaq, S&P | Sep-Oct | 0 of 192, 0 of 200, 0 of 168; right direction 49-52 % vs 51-59 % needed | [direction module](reports/2026-10_to_11/direction_module.md) · [break-even map](reports/2026-10_to_11/break_even_map.md) · [target to system](reports/2026-10_to_11/target_to_system_night.md) |
| C · the "when" and the staged pipeline | does knowing when a large move comes, then its direction, give a system? | MNQ, MES, MGC | Oct-Nov, exam 24/11 | "when" measured (AUC 0.84-0.86 on 2019-2023), almost all clock and volatility; selection falsified; MNQ −28 029 USD; on the 2024-2025 exam period the "when" holds on MNQ and MES (not decided on MGC) but beats an hour-plus-volatility rule there by less than a useful margin | [pipeline](pipeline/README.md) · [stage 3](reports/2026-10_to_11/stage3_labels.md) · [4](reports/2026-10_to_11/stage4_when.md) · [5](reports/2026-10_to_11/stage5_quantity_direction.md) · [6](reports/2026-10_to_11/stage6_selection.md) · [MNQ](reports/2026-10_to_11/night_mnq_intraday_system.md) · [exam: report 8.9](report/RESEARCH_REPORT.md) |
| D · classic rules | breakouts, momentum, trend, seasonality, mean reversion | several futures and crypto | Sep-Oct | 0 confirmed; the overnight drift passes the exploration in 3 variants of 11 (erratum 99); most cells not detectable for lack of power; breakouts tested in the direction of the break, reversed only in an exploratory form | [classic rules](reports/2026-06_to_09/2026-09-10_phase1_phase1b_classic_rules_long_history.md) · [eight strategies](reports/2026-10_to_11/eight_strategies.md) · [thirteen families](reports/2026-10_to_11/thirteen_families.md) |
| E · more markets, trend, capital | does a basket or a longer horizon change the answer? | up to 49 futures | Sep-Nov | no market selectable; capital gate not passed | [margin map](reports/2026-10_to_11/multi_asset_margin_map.md) · [one rule, many assets](reports/2026-10_to_11/multi_asset_rules_ma.md) · [capital gate](reports/2026-10_to_11/micro_portfolio_trend_capital_gate.md) |
| F · high frequency and quotes | is there direction at 1-240 minutes or on single trades? | gold, MNQ | Sep-Nov | 0 of 96; first-level quote imbalance at chance | [high frequency](reports/2026-10_to_11/high_frequency.md) |
| G · order flow | do imbalanced aggressive trades anticipate price? | Solana and Dogecoin perpetuals | Oct-Nov | not passed or not examinable for power | [intraday research 21-23/10](reports/2026-10_to_11/intraday_research_21_23_oct.md) |
| H · options | does buying or selling volatility, or "when" with options, pay? | gold options, Cboe volatility indices, XSP (mini S&P 500 index options), 0-DTE (same-day expiry) | Sep-Nov | volatility premium present, not an edge | [gold options](reports/2026-06_to_09/2026-09-10_gold_options_feasibility_straddle_at_signal.md) · [volatility premium](reports/2026-06_to_09/2026-09-10_p4_index_volatility_premium_characterisation.md) · [when with options](reports/2026-10_to_11/when_without_direction_options.md) |
| I · crypto direction | do direction models on bitcoin and others beat staying long? | BTC, ETH and others | Sep-Oct | 0 of 42 (30 not detectable), 0 of 84, 0 of 84 | [daily direction](reports/2026-06_to_09/2026-09-29_direction_gbm_first_round_daily.md) · [wide exploration](reports/2026-10_to_11/wide_exploration.md) |
| J · carry and funding rate | does collecting perpetual funding beat the risk-free rate? | BTC, ETH, SOL | Oct-Nov | 12 of 12 variants fail the account criterion | [exchange carry](reports/2026-10_to_11/exchange_carry.md) · [funding](reports/2026-10_to_11/final_b6_funding.md) |
| K · the slow system | does a volatility-targeted long position meet an investment criterion? | ES, gold | Sep-Oct | ES passes, gold at the limit; not an edge | [certification](reports/2026-06_to_09/2026-09-13_long_per_asset_certification_track_a.md) · [official costs](reports/2026-10_to_11/long_per_asset_ibkr_costs.md) |
| L · non-price information | CFTC (US Commodity Futures Trading Commission) positions, announcement days, auctions, futures curve | 127 source-market pairs | 19-20/11 | no test reaches 60 % power | [campaign table](ledger/campaign_summary.md) |
| M · extension | do trade volumes, direction at days to months on long histories, or full-size contracts with more capital give an edge? | MNQ; French sectors and countries from 1926; NG, CL, NQ | 26/11 | no trial run: closed for power below 60 %, for the data budget (5-minute volumes) or with power not computable; closure clause triggered | [report, 8.10-8.11](report/RESEARCH_REPORT.md) |

Data: for the final pipeline, Databento CME one-minute bars from 2017-01-01 and daily bars from 2010-06-06, and
one-minute best quotes of the micros for the spread; other campaigns used spot gold, options, Cboe volatility indices,
exchange-traded funds (ETFs), a daily multi-asset futures panel, the free Binance archive and free non-price sources
(CFTC, macro and Fed calendars, Treasury auctions, the US Energy Information Administration and Department of
Agriculture). Up to the closure the pipeline never opened the 2024-2025 exam period; on 24/11 it was opened once, for
the stage-4 "when" model only (report, 8.9). The confirmation data, from 28/09/2025 onwards, was bought and its files stayed unread
until 22/12/2026 (report, 5.1-5.2; appendix K, point 9; erratum 93).

## 6. Results

- **No net edge was found with these means** (report, 8.1 and 13).
- **The one positive result is "when", not "where", and it is modest.** The stage-4 model predicts whether a move of at least 0.75 typical ranges comes
  in the next 30 minutes, with an AUC of 0.864 on the Nasdaq, 0.853 on the S&P 500 and 0.839 on gold (2019-2023; the
  value of the model with the two partner columns made causal, equal to the third decimal to the frozen one); almost all of it is time of day and recent volatility; its label unit was redefined after the data were opened, and
  the direction measured with it pays less than the cost (report, 8.2).
- **On new data the "when" holds on Nasdaq and S&P 500, but beats a simple rule there by less than the useful margin
  (24/11).** After the closure the author opened the 2024-2025 exam period once, for this model only (no direction,
  gain, costs or system). With a sealed plan, one model trained on 2017-2023 (the 2024 fold was trained twice: the
  first, with the frozen columns, was discarded before any exam read) and measured on 2024-01-01 → 2025-09-26 against a time-of-day table (R1) and an
  hour-plus-volatility logistic rule (R2), the validator's verdicts are: H1 (AUC above 0.80; by the sealed plan it answers
  "the model does not collapse on new data", not "the model is good": 0.80 is 0.04-0.06 below the 2019-2023 means) confirmed on MNQ (0.8858)
  and MES (0.8951), inconclusive on MGC (0.8146: the p does not pass the cumulative Holm correction); H2 (beats R2 by
  at least 0.01) falsified on MNQ (+0.0029, 95 % interval 0.0018-0.0040) and MES (+0.0046, 0.0034-0.0058), confirmed
  on MGC (+0.0135, 0.0112-0.0159); H3 (beats R1) confirmed on MNQ, inconclusive for power on MES and MGC. The outcome is
  negative, as the plan wrote before the data; the strictest sealed reading points to R2 on Nasdaq and S&P 500 (H2
  falsified, lower end of the 95 % interval of R2's AUC above 0.80), not on gold, and no gain was measured. The
  confirmed verdicts are research hypotheses: the period had been touched by nearby trials. Before the opening the
  trial stopped twice: first because two of the model's 59 columns used a filled minute of a gap still open (0.14-1.07 %
  of the rows; effect on the AUC at most 2.6·10⁻⁴ per fold, erratum 83), a null-world canary (CM-b) was written on the
  wrong scale, another (CC-e) could not be run without exam rows and a start-up check had a one-line error; the critical
  review of the amendment then found two more canaries (CP-a, CP-c) sized on the wrong scale; the second stop came
  because a bit-identical comparison found three machine fields outside the admitted list (erratum 84); all was settled
  by sealed amendment and notes before the single opening (report, 8.9).
- **The most instructive error.** In August 2026 an internally certified gain of phase 1 came from an entry price
  taken 59 seconds before the information that chose it existed (report, 9).
- **The certified slow system is not an edge.** Volatility-targeted long on ES: +246.8 % net vs +598.8 % for staying
  long, Sharpe 0.70 vs 0.79; on gold +108.2 % vs +150.2 %, exactly 50.0 % positive months, the criterion touched, not
  passed with margin (report, 8.3). It was certified with a criterion declared by the author, outside the sealed-plan
  method.
- **Near cases.** A carry rule on 49 futures had a net Sharpe of 0.81 on an unread period (1990-2009), then 0.14 and
  three criteria failed on 2022-2025; it reached confirmation by the author's decision after failing one exploration
  criterion, its 49 markets were chosen in 2026 (survivorship), it is closed under the sealed rules and not operable
  below 100 000 dollars. The other near cases, and why none is an edge, are in the report (8.7).

### The extension of 26/11 and the closure clause (version 1.3.0)

On 26/11 the author reopened the study on three lines left open: trade volumes on the micro Nasdaq (the imbalance
between aggressive buying and selling), direction at days, weeks and months on long histories (the sector and country
portfolios of the Kenneth French Data Library from 1926), and a final pass over the 35 lines of the coverage map still
without a trial. Then came a last campaign with more capital: the full-size contracts NQ, ES and GC cost less than the
micros in proportion to the notional, and a scenario on 1 424 gross results already recorded picked three candidates.
**No trial was run.** The power was computed before the data, with rules written beforehand and checked by a
validator with its own code. Almost every question was closed for power below 60 %: the 12-month trend at 1.2 %, the
three candidates with the full-size contract between 0.07 % and 2.1 %. The 5-minute volumes reached 62 % for direction
(not for paying the costs), but the data would have cost 30 to 60 times the budget and the following delegation
excluded purchases, so that question was closed for the budget. For ADX and DMI (indicators of the strength and
direction of a trend, computed from daily highs and lows) and for the weekly ETF flows the power could not be
computed. Eighteen closed questions entered the
ledger. A clause sealed before the last campaign triggered: **the search for an edge is closed for
every capital up to 250 000 francs and for all the data already in house**, and it reopens only with a new datum never
used or a documented change of costs, always with one question and a sealed plan (in December 2026 the author made an
exception for the high-frequency extension, which used data already in house: appendix I.1, and then
ran the trials of appendix K without respecting the clause, erratum 92). From about 62 000 francs one
full-size S&P 500 fits, from about 88 000 gold, from about 115 000 the Nasdaq (report, 8.10 and 8.11).

### Results stage by stage (phase 2)

| stage | what it produced | outcome | documents |
|---|---|---|---|
| 1 · data | continuous one-minute series of GC, ES, NQ; tradable prices and cost per side on the micros | rebuilt from scratch, bit-identical to the research runs | [`s01_dati`](pipeline/s01_dati/README.md) |
| 2 · inputs | 93 causal columns | verified, with an independent count | [`s02_ingressi`](pipeline/s02_ingressi/README.md) · [indicator audit](reports/2026-10_to_11/indicator_audit_s1.md) |
| 3 · labels | labels for "when", "how much" and "which way" | 20 of 36 cells confirmed by the sealed rule (as a reordering on years already seen; erratum 48); integrated on 02/11, 205 of 205 label files identical | [`s03_etichette`](pipeline/s03_etichette/README.md) · [summary](reports/2026-10_to_11/stage3_labels.md) |
| 4 · when | GBM on 59 columns of volatility, clock and calendar | AUC 0.864 / 0.853 / 0.839 (Nasdaq / S&P 500 / gold; with the two partner columns made causal, equal to the third decimal); the technical indicators add +0.001 to +0.0025, below the +0.015 written in advance: falsified on the indicators | [`s04_quando`](pipeline/s04_quando/README.md) · [summary](reports/2026-10_to_11/stage4_when.md) |
| 5 · how much, which way | GBM regression on three markets; direction on Nasdaq and gold | direction at 30 minutes confirmed as a discovery on 2019-2023 in 3 cells of 7, never tested on new data, AUC 0.53-0.56; the break-even is 52.1 % correct directions on the Nasdaq at the most moving moments (a share, not an AUC: different measures) | [`s05_quanto_verso`](pipeline/s05_quanto_verso/README.md) · [summary](reports/2026-10_to_11/stage5_quantity_direction.md) |
| 4 · when, exam 2024-2025 (24/11) | the stage-4 model trained on 2017-2023 (two partner columns made causal; one model used on the exam) and measured on 2024-01-01 → 2025-09-26 against R1 and R2 | holds on Nasdaq and S&P 500 (AUC 0.8858 / 0.8951; on gold 0.8146, not decided), but beats R2 there by less than a useful margin (+0.0029, +0.0046); outcome negative | [report 8.9](report/RESEARCH_REPORT.md) · [errata 83-84](errata/ERRATA.md) |
| 6 · selection | which trades to keep | 0 admissible cells of 32: falsified | [summary](reports/2026-10_to_11/stage6_selection.md) |
| 7-10 | entry and exit, position size, adaptivity, final judgement | never run | [closure](reports/2026-10_to_11/goal_train_closure_change_of_ground.md) |
| whole system on MNQ | complete intraday system, 2020-2023 | −28 029 USD net, p 0.81, power 8 % | [summary](reports/2026-10_to_11/night_mnq_intraday_system.md) |

The same table for phase 1 is in section 4; the table of all 133 campaigns, with counts and verdicts, is
[`ledger/campaign_summary.md`](ledger/campaign_summary.md), and the index of the campaign summaries is
[`reports/README.md`](reports/README.md).

## 7. Costs, speed and capital

A retail client pays the non-member exchange fee (about four times the member fee on micro index futures), the first
commission tier, and the spread; it sees snapshots every 250 ms and sits about 113 ms round-trip from Chicago (measured between servers from Zurich), against
latency races of 5-10 microseconds (measured on FTSE 100 stocks); and a single full-size Nasdaq contract needs ten times the margin of a micro.
With 15 000 CHF one line of work stopped on capital before any return was read (a trend portfolio of micros: two
asset classes of the three needed), and capital also rules out holding a micro on gold, S&P, Nasdaq, oil or silver at a
horizon of days (report, 5b, 8.8 and 11.7).

![Share of correct directions needed to pay one round trip, by exit horizon](report/figure/pareggio_per_orizzonte_en.png)

*The share of correct directions needed just to pay one round trip, by exit horizon ("day" = one decision per
session). On the
Nasdaq with micro costs it goes from 52.9 % at 15 minutes to 50.8 % at 240; on gold from 58.7 % to 52.5 %. These
thresholds are not for an average moment: on the Nasdaq they are measured in the tenth of the moments that the detector
rated as the most moving, on gold on the signals of one tested system. The
tree models on intraday direction measured 49-52 % (chapter B above). Report, section 5b; the plotted values are in
[`report/figure/pareggio_per_orizzonte.csv`](report/figure/pareggio_per_orizzonte.csv) (Italian column names).*

## 8. Limitations and what was not tried

Data already read in earlier campaigns, rules changed along the way, low power in many cells, an incomplete ledger
(nothing before 29/08/2026, gaps after it), decisions taken by agents, verification that is mostly internal, code that entered git after some runs (errata 29, 38, 61 and 88), costs the model does not contain (report, section 10). The exam trial of the "when" has its own limits: the exam period had already been touched by
nearby campaigns, so its positive verdicts are research hypotheses, not independent confirmations; all its agents ran
on the fallback model (the planned model was out of credits); the basis of the power of H1 was chosen after seeing the
2019-2023 folds, and so was the rule that decides the outcome, "H2 falsified when the whole 95 % interval of the
advantage is below 0.01" (without it the outcome would have been undecided); R1 is a static table against a model with adaptive columns; one model served 21 months without retraining
(report, 8.9 and 10.1). The downstream results (stages 5 and 6, the trial "from the when to the system", the complete
system on MNQ) were computed with the non-causal "when" model, frozen with the two columns of erratum 83: the effect of
the correction on them is not measured (it was measured only on the "how much" model M59, errata 83 and 85). Not tried up to the closure: Candle Range Theory, order blocks and fair value gaps, candlestick patterns as rules, the false breakout (tried in December, appendix K; report, 10.8); the full order book and millisecond trades, execution below one second, CME order
flow, stages 7-10 of the pipeline, the 2024-2025 exam for direction, size and system (only the "when" was tested on it),
trend on 20-30 markets (not operable with this capital), real option prices (report, 8.4 and the last column of 8.1).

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
| [`report/`](report/) | the research report ([English](report/RESEARCH_REPORT.md), [Italian original](report/RAPPORTO_DI_RICERCA.md)), [verified references](report/VERIFIED_REFERENCES.md), figures |
| [`ledger/`](ledger/README.md) | the public ledger of the trials (7 394 rows, plus the 65 rows of the December 2026 extension in `ledger_hf_extension_2026-12.csv`, the 100 descriptive rows of appendix J and the 8 199 rows of the December trials in `ledger_december_trials_2026-12.csv`, with their net results in `ledger_december_net_results_2026-12.csv`), the map of the 112 lines (`coverage_map.csv`), campaign summaries, method-coverage table, builders, and `recount.py`, which recomputes the labels of appendix E of the report |
| [`errata/`](errata/ERRATA.md) | the errors recorded from 11/10/2026, numbered 1-102, plus the case of 31/08 and the counts of the agent error log of September, with their effect on the numbers (English and Italian) |
| [`phase1_lstm/`](phase1_lstm/README.md) | code of the LSTM chain, switched off, with the story of the look-ahead error |
| [`pipeline/`](pipeline/README.md) | code of the staged pre-registered pipeline, one README per stage, a synthetic example |
| [`reports/`](reports/README.md) | English summaries of the 112 campaigns registered by 14/11, written before 18/11 for an earlier draft (some carry older cost figures; the report and the ledger prevail) |
| [`data/`](data/) | the public cost file: official fees with URL and date, no measured spreads |
| [`docs/ANALYSES.md`](docs/ANALYSES.md) | what was analysed, technique by technique: the steps of the two phases, the sweeps, SHAP, the network against the trees, the attempts to monetise the signal, capital |
| [`docs/reproduce.md`](docs/reproduce.md) | the complete guide: what can be checked with this repository alone (installation, tests, synthetic example, recount of the ledger and of the cumulative correction, the cost file), what data to buy again, from whom, for which symbols, schemas and dates; the order of the pipeline and what cannot be reproduced |
| [`paper/`](paper/paper.pdf) | the preprint article derived from the report: [`paper.md`](paper/paper.md) (English; PDF in the same folder), a [short Italian version](paper/paper.it.md), figures, the check of its numbers against the report and the ledger (`NUMBERS.csv`, `number_check.py`), and the [response to the referee review](paper/REVIEW_RESPONSE.md) |
| [`docs/PRICE_LIST_SOURCES.md`](docs/PRICE_LIST_SOURCES.md) | every figure read from a Wayback Machine copy of a CME or IBKR page, with the original link to check it in a browser |
| [`scripts/`](scripts/) | builders of the public cost file, the method-coverage table and the campaign-summary index |

**Reproducible from this repository alone:** every count of the ledger and the cumulative Holm correction (report, appendix E; `python ledger/recount.py`); the fee part of the cost file against the cited price lists; the pipeline and its tests on synthetic data.
**Not reproducible without buying the data again:** every market measurement. The data (Databento, IBKR) cannot be
redistributed and is not here; `docs/reproduce.md` lists what to buy. Numbers that come from private result files are
labelled in the report and can be checked only with the private archive (report, 10.6).

## Licence and citation

© 2026 Dennis Gallicchio. Text, report, ledger, data tables and figures: CC BY 4.0 ([`LICENSE`](LICENSE)). Code: Apache-2.0
([`LICENSE-CODE`](LICENSE-CODE)). To cite this work, see [`CITATION.cff`](CITATION.cff).

This is research, not investment advice.
