# Is there a net edge for a retail trader in micro futures? A study with sealed plans, 2025-2026

**Dennis Gallicchio, independent researcher**

Preprint, November 2026, based on version 2.1.3 of the study (28/11/2026). Licence: Creative Commons Attribution 4.0
International (CC BY 4.0). Companion repository files: `report/RESEARCH_REPORT.md` (the full report, from which this
article is derived), `ledger/` (public trial ledger and coverage map), `errata/ERRATA.md`.

*Note added with version 2.3.0 of the study (1/1/2027). This article describes the study up to 28/11/2026; one clause on the
30-minute break-even was added later (erratum 100). Since then the overnight drift was found to pass the exploration in 3
variants of 11, never confirmed (erratum 99), the confirmation period was read on 22/12/2026 (erratum 93) and further trials
were run (report, appendix K). Where they differ, the errata prevail.*

**How to read the source tags.** This article contains no result that is not in the full report. Every number that
reports a result of the study carries a tag such as [P12]. `paper/NUMBERS.csv` gives, for each tag, the number as
written, what it is, the section of the report or the file of `ledger/` it comes from, and how it is checked;
`paper/number_check.py` recomputes the ledger and map numbers from the public files and verifies that every other
number is present in the cited section of the report (appendix C of the report explains what an outside reader can and
cannot recompute). Conventional levels (α = 0.05), formulas, dates and bibliographic data carry no tag. Numbers quoted
from the literature are attributed by author and year; the sentences of the sources that support them are in
`report/VERIFIED_REFERENCES.md`.

---

## 1. Abstract

Can a retail trader with a small account (10 000-15 000 francs at the start) find a rule on
futures that earns after real costs, stably, and that holds on data not used to choose it? A single researcher, helped by
software agents, searched on CME micro futures (Nasdaq-100, S&P 500, gold), then on other
futures, crypto, options and non-price information, at Interactive Brokers UK costs. The method was built along the way:
plans sealed before the numbers in most campaigns, canaries, causality checks on prices, minimum power, and a
Holm correction over the cumulative ledger of trials, 7 394 rows in 133 campaigns [P1]. No net edge was found. No
intraday directional rule passed its own criterion, and the only certified rule, a volatility-targeted long position, is
market exposure. The one positive finding is the "when": a model predicts that a large move is coming, not which way, but it
is mostly clock and recent volatility; on the 2024-2025 exam a simple hour-plus-volatility rule matches it within the useful
margin on the Nasdaq and the S&P 500, while on gold the model beats it. More capital or a cheaper broker saves a fraction of a
basis point. A coverage map of 112 lines has 54 tested, 40 not examinable for power and 18 out of reach [P2]. The study does not show that no edge exists; it lists what was not tried and its threats to validity: data read many times, closures followed by reopenings, mostly internal verification.

---

## 2. Introduction

The question is practical and narrow: is there a system with a positive and stable net result after real costs, for a
retail trader with a small account, verified on data that were not used to choose it? Each word matters. *Net* means
after broker commission, exchange and regulatory fees and measured spread. *Stable* means not concentrated in one year
or quarter. *Real costs* means costs taken from the official price lists for the exact instrument. *Data not used to
choose it* means a period kept closed and opened once. The plan set the account at 10 000-15 000 Swiss francs as a
condition until 17/11/2026; at the closure the author reads the figure as an example of a realistic account, not a
ceiling (erratum 82), and section 8 reports what changes with more capital.

The question is useful for two reasons. The literature on retail traders is almost entirely about equities, and almost
all of it finds that active retail trading loses after costs (section 3); a measured answer for micro futures, with
every trial counted, does not exist in the sources consulted. And a negative answer is only informative if the number of
attempts is known: a researcher who runs thousands of trials on the same few years will find "significant" results by
chance, and the threshold for the next one rises with every attempt.

The work started narrower. It began as a trading system on micro gold, built around a recurrent neural network (LSTM)
on one-minute bars, judged by a historical simulator with costs. On 31/08/2026 it was found that the simulator bought at
a price that did not yet exist at the moment of the decision, and that the measured gain came from there (section 5.4).
From that day the question was no longer "how much does this system earn" but "is there anything that earns when it is
measured honestly". The method became stricter, the trials became hundreds and then thousands, and the question widened
to other horizons, markets, instruments and information. A closing rule was written and sealed before the last trials
(section 6.7).

**What was done.** (i) A staged pipeline, from raw data to a judgment in money, with gradient-boosted trees; (ii) a
system of agents with separate roles that write and seal the plans, execute the runs, recompute the numbers and reread
the finished work; (iii) a public ledger with one row per trial cell, including the cells declared and never run;
(iv) a list of errors, published in full; (v) a final coverage map in which every line of the study ends in one of three
states. Section 4 describes the data and costs, section 5 the method, section 6 the results, section 7 the one positive
finding, section 8 capital and costs, section 9 the threats to validity, section 10 lessons, and section 11 the
conclusions. The appendices summarise the errata, give the complete coverage map, and state the conditions for
reopening.

The study has one author, a firmware engineer working part-time. Development was first assisted by GitHub Copilot and
later by Claude, in a multi-agent organisation (section 5.7). Almost everything supporting the numbers is in a private
archive; section 9 says what that implies.

---

## 3. Related work

This section places the study in four strands. For each work only what the source states is reported, on its own sample;
no number cited here belongs to this study. Most sources were read on the abstract page alone; the entries, addresses,
consultation dates and supporting sentences are in `report/VERIFIED_REFERENCES.md`, and nothing is attributed to a work
that its page does not say.

**Retail investors and day traders.** On equity accounts at a large discount broker in 1991-1996, Barber and Odean
(2000) find that the households that trade most earn 11.4 % a year against 17.9 % for the market [P3]. With the complete
data of the Taiwan stock exchange, Barber, Lee, Liu and Odean (2009) estimate a penalty of 3.8 percentage points a year
for the aggregate portfolio of retail investors and attribute almost all the losses to aggressive orders, those that
take liquidity [P4]. On day traders, Jordan and Diltz (2003) find that about twice as many lose as gain; Barber, Lee, Liu
and Odean (2014) find that less than 1 % of the day traders of Taiwan can earn predictable and reliable positive
abnormal returns net of commissions; Barber, Lee, Liu, Odean and Zhang (2020) estimate that 97 % of day traders are bound
to lose in future day trading; Chague, De-Losso and Giovannetti (2020), in a working paper on Brazilian equity futures,
report that 97 % of those who persisted for at least 300 days lost money [P5]. These studies concern equities or futures
of other markets, not CME micro futures. They describe a low but non-zero base rate: a small persistent group exists
(Coval, Hirshleifer and Shumway, 2021).

**Costs.** Novy-Marx and Velikov (2016) show that most anomalies with less than 50 % monthly turnover retain significant
net returns when constructed to contain costs, while few of the higher-turnover ones do. Grant, Wolf and Yu (2005) find
highly significant intraday reversals in stock index futures in 1987-2002, whose significance drops sharply when gross
results are adjusted with an estimate of the bid-ask spread. Fischer and Krauss (2018) find that LSTM networks beat
memory-free methods on S&P 500 stocks but that, from 2010, excess returns seem to have been arbitraged away, with
profitability fluctuating around zero after costs. Where predictability stays strong the horizon is very short and the
data are not price bars: Sirignano and Cont (2019) and Aït-Sahalia, Fan, Xue and Zhu (2026) place it at seconds or
milliseconds, and Aquilina, Budish and O'Neill (2022) describe races of the order of microseconds. A recent
non-peer-reviewed study of LSTM and gradient boosting on five-minute bars of the micro Nasdaq future finds no
configuration that significantly beats the base rate out of sample (Mesfin, 2026).

**Multiple testing and inflated backtests.** White (2000) defines data snooping and proposes the Reality Check; Sullivan,
Timmermann and White (1999) apply it to technical trading rules; Hansen (2005) and Romano and Wolf (2005) refine it.
Holm (1979) gives a step-down procedure that controls the probability of at least one false rejection without requiring
independence among the trials; Benjamini and Hochberg (1995) control the false discovery rate under independence.
Harvey, Liu and Zhu (2016) argue that a new factor should clear a t-statistic above 3.0, and Chordia, Goyal and Saretto
(2020), with over two million strategies generated at random on real data, place the thresholds at 3.8 and 3.4. Harvey
and Liu (2015) show that the haircut on a reported Sharpe ratio is not linear; Bailey and López de Prado (2014) propose
the Deflated Sharpe Ratio, and Bailey, Borwein, López de Prado and Zhu (2017) the probability of backtest overfitting.

**Decay after publication.** McLean and Pontiff (2016) study 97 variables that predict cross-sectional stock returns and
find that portfolio returns are 26 % lower out of sample and 58 % lower after publication [P6]. Chordia, Subrahmanyam and
Tong (2014) find that the majority of anomalies have attenuated; Chen and Velikov (2023) estimate that, net of spreads,
the expected return of the average anomaly is just 4 basis points a month [P7]. The picture is not one-sided: Hou, Xue and
Zhang (2020) find that most anomalies do not pass conventional thresholds, while Jensen, Kelly and Pedersen (2023)
conclude that the majority of factors replicate. Kurov, Wolfe and Gilbert (2021) find that the pre-FOMC announcement drift (before the announcements of the US Federal Open Market Committee, FOMC) has essentially disappeared after 2015. Almost all of this evidence concerns equities; among the sources consulted none
measures the decay of intraday timing rules on futures. For momentum and carry in futures, the documented premia are on
portfolios of dozens of markets (Moskowitz, Ooi and Pedersen, 2012; Hurst, Ooi and Pedersen, 2017; Koijen, Moskowitz,
Pedersen and Vrugt, 2018) and the sources do not say whether they can be obtained with few contracts.

The literature on the intraday periodicity and persistence of volatility, which says how much of the "when" result of
section 7 was already known, was not read; it is a declared gap in `report/VERIFIED_REFERENCES.md`. The literature on sequential and online control of multiple testing (rules such as α-investing and online control of the false discovery rate), which deals with a correction that grows trial after trial, was not read either, so the way Holm is applied here to a cumulative ledger is not claimed as new.

---

## 4. Data and costs

**Data.** The market data of the final pipeline come from Databento, from the CME (Chicago Mercantile Exchange) electronic feed: one-minute bars from
2017-01-01 and daily bars from 2010-06-06, with exclusive end date 2025-09-28. The continuous series is the most traded
contract, kept without adjustments; the jump at each roll is removed with cumulative correction columns. Gaps of 1 to 29
minutes inside a session are filled, and a filled row exists only after the gap has closed. The best one-minute bid and
ask quotes of the micros measure the spread; they start on 2010-10-03 for micro gold and on 2019-05-05 for the micro
indices. Other campaigns used spot gold, options, volatility indices, exchange-traded funds, a daily panel of futures,
the free public Binance archive and free public non-price sources (reports of the US Commodity Futures Trading Commission, CFTC, macro calendars, Treasury auctions,
energy and agricultural reports). The reference broker is Interactive Brokers (UK), IBKR Pro.

**Periods kept closed.** The working window runs from 2017-01-01 to 2025-09-26. Models are trained on a growing window
and tested on five calendar years, 2019 to 2023, with 7 days between training and test and a mask that rejects every
instant from 2024-01-01. Two periods were closed: the *exam period* 2024-01-01 to 2025-09-26, to be opened once, and the
*confirmation*, the data bought from 28/09/2025, 18 files never converted or read [P8]. Section 7 reports the single
opening of the exam period, authorised for the "when" model only.

**Costs.** Since 09/10/2026 costs are governed by a written rule enforced by code. Commissions come only from the
official IB UK price list for the exact instrument; exchange and regulatory fees only from the exchange price list and
the broker's third-party fees page; the notional of a future is the price of that future times its official
multiplier, never the price of an ETF or an index; the spread comes from the measured quotes of the exact contract with
a floor of one tick; all costs live in one file read by one reader, and a fail-closed check runs at the start of every
run that uses costs. The rule was born from an error: a program had computed the notional of micro gold with the price of
a gold ETF and the cost of a round trip came out 11.4 times larger than the true one [P9]. The fees per contract and per
side are 0.25 dollars of commission, 0.35 exchange and 0.01 regulatory for the micro indices (total 0.61) and 0.25, 0.70
and 0.01 for micro gold (total 0.96) [P10]. The spread is paid as half a spread on each side with a floor of one tick per
round trip. As a median over the last year of quotes (2024-09-27 to 2025-09-26, a window inside the exam period), a round trip costs less than 1 basis point on the micro indices and about 1 on micro gold; section 8 gives the figures over 2019-2023, the years of the trials, which differ; on the trades of the systems tested, which fall in the moments of greatest movement, up to about 2 [P11]. The
lowest cost considered, the full-size contract with the spread at the one-tick floor, is below 1 basis point on the
three underlyings [P12]. Slippage beyond the spread was never measured and is zero in the backtests, so every cost is a
lower bound.

**What is not redistributable.** Raw market data and everything derived row by row were bought or downloaded under
licences that do not allow redistribution. The public material contains only aggregate statistics, the cost file with its
sources and no vendor prices; costs in basis points appear only as an order of magnitude. `docs/reproduce.md` lists the
symbols, schemas and periods needed to buy the same data again.

---

## 5. Method

### 5.1 Staged pipeline

The final pipeline is a single command that goes through ten planned stages (data, inputs, labels, "when", "how much and
which way", selection, entry and exit, sizing, adaptivity, final judgment) and skips a stage when its manifest says
nothing has changed. Stages 7 to 10 were designed but never run, because the chain stopped at stage 6. After every
integration the pipeline is regenerated from scratch on the three markets and the outputs must be bit-identical to those
of the research.

### 5.2 Sealed plans, canaries and power

Every new idea starts from a plan written before the data: hypothesis, null hypothesis, benchmark, universe and periods,
costs, exact number of p-values in the family, power against the effect in the literature, and the criterion that closes
the hypothesis. The plan is sealed with a sha256 fingerprint and a timestamp under version control; a later change is a
sealed amendment, allowed only before the real data. The seal folder holds 93 seal files [P13]. A *canary* is a test with
a known outcome run on the real code before the real data: a signal that knows the future must not gain once correctly
shifted, a look-ahead planted on purpose must be seen, and in a simulated world with a known effect the run must recover
it. A run whose canary does not see what was planted is blind and invalid. *Power* is computed before the data, against
the effect in the literature and at the corrected threshold; from 10/09 below 60 % the trial is not examined [P14]. Power
is the reason why the study separates "not detected" from "absent".

### 5.3 Causality, prices included

Look-ahead is the use of a datum that, at the moment of the decision, does not yet exist. The rule written on 31/08
forbids it at every stage, including entry and exit prices: if the decision arises from the close of bar *j*, the first
admissible price is the close of *j* or the open of *j*+1, never the open of *j*. Four corollaries follow. A parity check
between the live system and the simulator that does not compare prices and gain is not a parity check. Two independent
routes giving the same number prove reproducibility, not causality. Causality tests also cover execution. Before a number
is published it is replayed with the causal entry. Every stage of the pipeline has a shift test (all columns recomputed with
the data cut at an instant T and compared bit for bit with those computed on the whole history); the test has a blind
spot, found after the closure, described in section 7.

### 5.4 The look-ahead case of 31/08/2026

The historical simulator of the LSTM chain chose the entry bar by its close and bought at its opening price, 59 seconds
earlier. Over the 13 months of the certificate, the entry variant of the certificate returned +24.06 % with 11 positive
months out of 13; the immediate entry as the live system did returned −13.16 %, the causal entry on the bar after
confirmation −21.84 %, and a limit order at the threshold, causal and executable, −14.22 % [P15]. The execution advantage was
worth about 0.020 % per trade against a net edge of 0.010 %, twice the whole gain [P15]. These totals were produced with the cost model of phase 1, before the official costs of 09/10/2026; recomputed with the official costs the total with look-ahead becomes +19.27 % and the limit-order variant −19.0 % [P75]. The existing checks had not seen
it: the live-versus-simulator parity compared only the minute and side of the trades with a minute of tolerance and passed
197 times out of 197 while entries differed by 1.3-2.5 points [P16]; the fixed-point check passed because the look-ahead
was in both routes; the causality tests covered filters, not the entry bar. The certificates were withdrawn and marked,
not deleted, and the LSTM chain was switched off with a configuration switch. The model upstream of execution, remeasured,
turned out to be a volatility detector: after a signal the market moved about 38 % more than normal, without a direction
[P17].

### 5.5 Correction over the cumulative ledger

When many trials are run some come out "significant" by chance. The Holm correction (Holm, 1979) sorts the N p-values
from the smallest and compares the *k*-th with α/(N − k + 1), stopping at the first that fails. What the study chooses, without claiming it as new given the sequential-testing literature left unread (section 3), is *the family to which it is applied*. At first each campaign corrected its own trials; from 16/10 plans counted
previous trials of the same line of work; from 26/10 plans reported the exact count per underlying, and on 11/11 a
cumulative gate per underlying was first applied to a measurement. The final rule: N is the number of ledger rows in the
perimeter of an underlying, and rows without a p (cells counted by a plan and never run) enter with p = 1, so N does not
shrink to the measured cells; a row leaves N only if marked as outside the cumulative N (in the final ledger there are 21 such rows) [P18]. At the end the
three perimeters count 1 362 trials on the Nasdaq, 1 021 on the S&P 500 and 2 363 on gold, and the first-rank threshold,
at 5 %, falls to 3.67·10⁻⁵, 4.90·10⁻⁵ and 2.12·10⁻⁵ [P19]. These Ns are lower bounds (section 9).

The rows that pass the corrected threshold on the final ledger are 22, all measurements of volatility or of the moment a move
arrives and none of direction [P20]. Eight of the 22 are the exam trial of 24/11 (4 confirmed, 2 refuted, 2 INCONCLUSIVE) [P80], and two of the 14 rows that passed at the closure of 22/11 also measure a window that enters the exam period, from 2023-01-01 to 2024-06-30 [P81]. Four caveats govern the reading of that count. First, a p obtained with R replicas of a null
hypothesis cannot go below 1/(R+1): of the 4 117 rows with a p, only 25 are below 10⁻⁴, and in 44 of the 47 campaigns with a p the smallest p stays above 4.97·10⁻⁵ (0.05/1 006, the highest of the three cumulative thresholds at the closure of 22/11, used here as one common benchmark, also for campaigns whose instruments belong to no perimeter), often because of the replica floor [P21]; among direction
trials with 49 999 replicas the smallest p is 0.0052 [P22]. Second, the Ns are lower bounds, and the rows that pass
decrease as N grows: with N one and a half times that of the ledger 9 rows would have passed, with N doubled 5 [P23]; this sensitivity was computed on the ledger of 21/11, before the exam trial, and was not redone on the final 22.
Third, only three perimeters have a cumulative correction; crypto, other futures, ETFs and options have none. Fourth, the
count was a gate only from 11/11 and was computed afterwards for earlier trials. Figure 3 shows the p-values of the
ledger against the three thresholds.

![p-values of the ledger and cumulative thresholds](figures/fig3_p_values.png)

*Figure 3. Distribution of the 4 117 recorded p-values (grey, log scale) and, in blue, those of the rows that belong to the three perimeters; the three first-rank thresholds 0.05/N apply only to the blue rows, and the other rows have no cumulative correction. Generated by `paper/figures/make_figures.py` from `ledger/ledger.csv`.*

### 5.6 Null hypotheses with re-selection

A null hypothesis is a simulated world without the effect: directions flipped per session, labels redrawn from a
volatility-only model, permuted sessions, random entries at the same time and in the same volatility tercile. In the
valid use the entire selection procedure is repeated inside every replica, so the null carries all the freedom of the
search (the logic of White's Reality Check); in the invalid use ("select and then test") only the winning cell is tested
against the null world. The complete system on the micro Nasdaq (section 6.4) repeated its monthly selection in each of
49 999 replicas [P24].

### 5.7 Roles of the agents

The work was split among agents based on language models (Anthropic's Claude, used through Claude Code), which share no
memory and communicate only through files under version control. The *proposer* does the literature search and writes
and seals the plan, and never sees numerical results. The *executor* writes the code of the plan, launches the runs and
writes raw results; if it finds a defect it stops; it gives no verdicts. The *validator* starts from an empty context,
reads only files on disk, recomputes every measurement with its own code, and issues INVALID, FALSIFIED, INCONCLUSIVE or
CONFIRMED; it has the veto on certification. The *critical reviewer* rereads finished work at three fixed moments (end of
a stage, before an integration, final judgment). An *archive agent* keeps the ledger and documents. The decisions reserved
to the author stayed outside the agents: purchases, opening closed periods, real money, closing a line of work, deletions.

The separation takes from whoever produces a number the possibility of adjusting it, and the validator inherits neither the
context nor the code of the executor. Its limits are stated: some separations are enforced by code (the seal, the
mandatory plan fields, the power threshold, the mask on closed data), others only by how each agent's context is built;
and every "independent" recomputation is independent of the executor's code and context, not of the project. The
numbered list of errors had 89 entries at the end; the clearest lessons are in section 10. Examples of errors that the separation did not prevent: a null hypothesis different from the sealed one (entry 41), a break-even threshold on the wrong amplitude
(entry 40), a broken zigzag indicator that had been used by 42 cells (entry 44), and a canary changed by the executor so that the official green was a chosen outcome (entry 63) [P25]. The private list does not record who found entries 40, 41 and 44, so the article does not say; entry 63 was found by the validator, who replayed the canary for every year. Almost all errors were found afterwards, not prevented: the
separation of roles worked as a safety net rather than as prevention.

---

## 6. Results

The coverage map (appendix B) organises everything that was tested. Trials are counted as ledger rows where they exist.
Figure 1 shows the 112 lines by chapter and state; figure 2 shows the growth of the ledger; the ledger rows are dated
from 29/08/2026 to 27/11/2026 [P1].

![Coverage map by chapter and state](figures/fig1_coverage_map.png)

*Figure 1. The 112 lines of the coverage map by chapter and state ("tested" is the state called "proved" in the map). Generated from `ledger/coverage_map.csv`.*

![Growth of the ledger](figures/fig2_ledger_growth.png)

*Figure 2. Cumulative ledger rows by calendar date of the source record (the undated rows are not drawn). Generated from `ledger/ledger.csv`.*

### 6.1 The LSTM chain

After 31/08 the chain was revalidated technique by technique: 14 techniques, 0 confirmed, 9 refuted, 3 undecided, 2
invalid [P26]. The direction predicted by the network sat slightly below chance (AUC, the probability that a model ranks a positive case above a negative one, with 0.5 as chance: between 0.490 and 0.494 on about 2.3 million bars), and its ability to anticipate the "energy" of the move was volatility already known [P26]. A direct comparison
of the instants chosen by the network and by a tree model found 12 trials out of 342 with the 95 % interval of the gross gain
above zero, almost all of which vanish against the gross expected at the same hours and volatility; on gold the maximum
gross of the network-only instants was +0.75 basis points against a cost of about 2 [P26]. The chain was not deleted, but
switched off.

### 6.2 Gradient-boosted trees on intraday direction

A tree model (GBM) works on tables of precomputed columns, trains in minutes and can be interrogated. The move from the
LSTM to the GBM came from an observation more than from a preference: if the useful information was mostly volatility
and clock, a simpler tabular model could capture it. On direction at 1 to 480 minutes the results are uniformly negative:
0 out of 192, 0 out of 200, 8 out of 8 refuted, and 0 out of 168 targets admitted in a contest of 168 targets [P27].
The correct directions measured were 49-52 % against the 51-59 % required [P27]. In the target contest a positive net was
also given by randomly shuffled labels: on the micro Nasdaq the best net, +4.47 bps per trade, was matched by shuffled
labels at +5.52, so the net did not come from the model [P28].

### 6.3 The staged pipeline: when, how much, direction

Stage 4 predicts whether in the next 30 minutes a move of at least 0.75 times the typical amplitude (the unit of move size of the pipeline: the hourly average true range divided by √60) will arrive (section 7). Stage 5 confirmed, as discovery and on the same years, a 30-minute direction in 3 cells out of 7 (Nasdaq and gold), with
AUC between 0.53 and 0.56 and about 1.3-2.1 points more correct directions on large moves than the most frequent
direction; but at 30 minutes, at the most moving moments, break-even requires 52.1 % correct directions on the Nasdaq and 53.8 % on the S&P 500 [P29]. In units of that typical amplitude the direction chosen by stage 5 earns 0.015 per trade (95 % interval from −0.12 to +0.15) against a cost of
about 0.26 [P29]. Stage 6 found no admissible cell out of 32 [P29]. Figure 4 shows the break-even share of correct
directions by horizon: the threshold falls as the horizon grows because the average move grows faster than the cost, but
signals become few and power is lacking (about 18 years of signals would be needed to confirm the Nasdaq at 240
minutes) [P30].

![Break-even accuracy by horizon](figures/fig4_breakeven.png)

*Figure 4. Share of correct directions needed to pay the round trip, on the realised move, by horizon in minutes. The gold series uses the signals of system S1; the other series use the top decile of the detector. The open squares (one decision per session) are a different measure and are not joined to the lines. The test window of the underlying measures is 2020-01 to 2025-09, which overlaps the 2024-2025 exam period. Generated from `report/figure/pareggio_per_orizzonte.csv`.*

### 6.4 Rule families and the complete system on the micro Nasdaq

Thirteen families of classic rules (opening range breakout, momentum, trend, seasonality, mean reversion) on several
futures and crypto: in the whole campaign 854 cells out of 1 127 were "not detectable" and 273 refuted, and the criterion
(Benjamini-Hochberg at 10 % global and deflated Sharpe at least 0.95) did not pass in any cell with any of the three costs
tested [P31] [P73]. Cost decided fewer trials than one might think: of the 47 families of the ledger, in 30 the gross is not
distinguishable from zero or from chance, or the net is already positive but indistinguishable from chance or from always
staying long, so no cost would make them pass; in 6 the gross is positive and the cost exceeds it; in 11 the gross is not
written [P32]. In other families the highest written gross exceeds the lowest written cost (opening range breakout on
the Nasdaq, 4.21 bps against about 2; bitcoin at 4 hours on micro futures, 2.62 against about 2), but in none did the trial
pass its own statistical criterion [P33].

The last intraday trial was a complete system on the micro Nasdaq, run once on 2020-2023: thirteen long and short
strategies in 124 configurations filtered by the "when" model, with an adaptive monthly selection redone in each of 49 999
replicas. It lost 28 029 dollars net, with 1 out of 4 positive years and a mean gross of −1.29 bps per trade; always staying
long on the same trades gained 3 675 dollars; the null replicas averaged −12 189 dollars; p was 0.81; power against the
effect sought was 8 % [P34]. The verdict is INCONCLUSIVE: "not detected", not "absent". The trial was run below the 60 %
power threshold by written order of the author (section 9).

### 6.5 Multi-asset panels, options, order flow, crypto, carry, non-price information

On multi-asset panels and margin maps (chapter E of the map) no cell passed its criterion; it was there that the cumulative count began (612 = 356 + 256, then 690 = 612 + 78) [P35]. For options,
used without direction with same-day expiry, the realised move is worth 0.81 of the one estimated in the price against a
break-even of 1.0155, with realised power of 27 %; the sealed wording is "closed, without edge" [P36]. A volatility
premium exists on the Cboe indices but is a risk premium, not an edge distinguishable from zero over a year. Order flow on
CME futures was never measured at the scale of the literature: a pilot on the micro Nasdaq was written as a draft and never
sealed, because the power computed before the data gave a probability of "yes" of 0 % at every horizon [P37]. Trend on 20-30
markets stopped at a capital gate: with 15 000 Swiss francs 3 contracts in 2 asset classes fit and power is 15-17 % against
the 60 % required [P37]. Commodity families stopped at a lower bound of 2.56 against a threshold of 3.63 [P37]. Information
other than price: of 127 source-market pairs mapped, 71 have no estimate, and of ten trials none reaches 60 % power with the sealed yardstick (the effect found in the literature, cut to 42 % for the decline after publication, against which the powers of the last campaigns are computed; section 6.8) [P37]. On crypto and carry, the funding-rate collection replica on Binance does not pass; a
collection strategy on KuCoin that earned +3.61 % a year above the T-bill was not counted because the exchange of the
verdict, fixed in the sealed plan, was another one [P38].

### 6.6 The cases closest to a yes

No trial gave an edge, but some came closer than the bare count of noes says, and each has a reason why it is not one. The
breakout played in reverse on the Nasdaq at 30 minutes, with the full-size contract and the spread at the floor, had a
net of +0.95 bps with the lower bound at +0.19, but the positive half-years were 8 out of 12 against the 9 required [P39]. The
overnight drift on SPY and QQQ had a gross of 3.2 to 5.9 bps against a cost of about 2, but the verdict was 0 out of 11 [P39].
The 90-day carry on 49 futures passed a first confirmation (net Sharpe 0.81, from 0.36 to 1.26, on 1990-2009) and failed
the second on 2022-2025 (0.14, from −0.93 to 1.20); the universe had been chosen in 2026, with a survivorship effect; and the rule had failed the fourth criterion in exploration and reached the confirmation only by decision of the author, who overrode that failure [P40].
The finalists of the 70 long/short rules are not distinguishable from chance in confirmation (Holm-corrected p 0.0679 for
the best) [P40]. None of these is an edge: where the trial had a gain criterion written beforehand, it did not pass it.

### 6.7 The closing rule

Before the last trials the author wrote, in the instruction given to the agents, a clause: if the three final trials
(funding-rate collection on crypto, order flow on crypto, top level of the book on the micro Nasdaq) had not passed or had
not been examinable, the search for an edge would be closed entirely, without variants. The condition occurred on 19/11. It was not the first closure: the search had been declared closed on 05-06/10 and on 16/11, and then reopened. The rule of 19/11 was written before the data, which the earlier closures were not, and it said "without variants"; it did not hold either. The author reopened the study on 24/11 (the exam trial of the "when"), on 26/11 (the extension) and on 27/11 (the total closure), each time by his own decision and with a plan or a clause sealed before the new data; erratum 88 records that the last mandate reopened a study that the project plan gave as closed. The clause of 27/11 ("closed for good") binds only through the author's commitment: nothing in the files prevents another reopening. "Closed" remains a decision taken with a rule, not the proof that an edge does not exist, and the clauses that triggered add little evidence beyond the power calculations on which they rest (section 6.8). The clauses of 26/11 and 27/11 are in appendix C.

### 6.8 Extension of November and total closure

*The extension of 26/11.* No trial was run. The author reopened three lines: trade volumes within the day on the micro
Nasdaq, direction at days to months on long histories (French data library from 1926), and a final coverage pass; plus a last
campaign on capital and full-size contracts. The power was computed before any purchase, with the literature effect reduced to 42 %, the post-publication decline measured by McLean and Pontiff (2016) on cross-sectional stock anomalies. That yardstick was introduced late, in the last campaign on information other than price (closed on 20/11), and it is borrowed by analogy: section 3 says that no source consulted measures the decay of timing rules on futures. The years of the trials fall almost all inside the published samples, where the decline is 26 % (a factor 0.74): with that factor the power of the 12-month trend (G1, below) would be 12 % instead of 1.2 %, still below 60 % [P79]. Almost every question was closed for
power below 60 %: the 5-minute volume direction reached 62.1 % but its data cost 630-1 265 dollars against a budget of
20 euros (30 to 60 times), so it was closed for budget by the author's decision; for ADX and DMI (the average directional index and the directional movement index, two indicators of trend strength) and for weekly ETF flows the power could not be computed [P41]. For days to months the central-scenario power was 1.2 % for the 12-month trend, 38.5 % without decay: what separates the two figures is the assumed size of the effect, more than the correlation of the 12 US sectors (0.83), which makes a century worth about 1.2-1.4 independent markets [P42]. On 1 349 gross results already recorded, with the full-size contract, 313 are net-positive at the point
estimate; only 7 also have the lower bound above zero, all on periods that touch 2024-2025, and none of the 1 349 had passed
the statistical criterion of its own trial [P43]. The three best candidates had a power between 0.07 % and 2.07 % (about 11-14
basis points of effect would be needed for 60 % on the Nasdaq, and about 42-44 on natural gas and crude oil) and are not examinable [P44]. Eighteen questions entered the ledger
with an empty p [P45].

*The total closure of 27/11.* A last mandate asked that every line of the coverage map end in one of three states: proved,
not examinable (with the power calculation attached), or out of reach (with the reason and the cost). No trial was run and
no data were bought (0 euros of 20). Section 8 reports the broker comparison. For options with real prices, the power to
detect a straddle bought at the alarms of the "when" is 0.09 % on the S&P 500, 0.05 % on the Nasdaq and 0.02 % on gold in
the central scenario (about 20 300 to 22 600 alarm sessions would be needed for 40 %), so nothing was bought [P46]. Of the
112 lines of the map, 54 are proved, 40 not examinable and 18 out of reach, none without a state [P2].

*Five questions asked by the author.* For four questions never tried as a line of their own the power was computed with
the free data in house: smart exits (net power 0.0 %), a filter on signal confidence on simple rules (0.68 % on the micro
Nasdaq with the yardstick), more exposure when volatility rises (at most the significance level), and the combination of
many simple rules (0.11 %) [P47]. A fifth, estimated rather than real prices, is a list. *The two cases at the edge.* Two lines came close to a threshold and were not tried. The filter on signal confidence, without literature decay, sits on the 60 % threshold (59.96 % for the proposer, 59.98 % for the validator, 61.4 % with the dispersion of the kept trades), but with the house yardstick it is 0.68 % [P48]. And one of the sixteen strategies of the literature catalogue (C3) is at 1.8 % in the proposer's calculation and at 41.5 % in the validator's, who counts several independent series, both with the house yardstick; 41.5 % lies in the 40-60 % band of the rule of 26/11, the band in which the author decides [P48] [P74]. By decision of the author on 27/11/2026 neither was tried, and the closure clause stays valid. The reasons differ. For the filter, the yardstick (effect cut to 42 %) was fixed before the tables were seen, and changing it after seeing which cells it leaves just under or over 60 % would mean choosing it on the results, which the study declines to do here and in the earlier case of the composite non-price trial, whose power would have been between 59.3 % and 72.9 % without the cut [P76]. That reason does not apply to C3, whose 41.5 % already uses the yardstick: for C3 the rule of 26/11 permitted a trial but did not require one, and the author chose not to run it, consistently with the clause sealed on 27/11, which closes the study for good unless new data or a documented change in costs arrive. This is a decision of the author, not a consequence of a rule, and it is reported as such. It is not a selection on results, since both powers were computed before any data; but a trial of the two cases nearest to the threshold after the clause would have reopened what the clause closes, and the author preferred not to. Both cases remain open for anyone who brings a new datum, as appendix C states.

*How open the outcomes were.* For several of these closures the outcome was close to certain before the data. At the thresholds of the cumulative Holm a candidate of the capital campaign needed an effect of 3.5-4.2 standard errors of its mean [P78]; and the clause of 27/11 was sealed together with its expected outcome, "it probably triggers", because exchange and regulatory fees are the same for every broker, the alarms of the "when" are a few hundred per market, and the returns of straddles have a very high variance. The triggering of the clauses is therefore weak evidence beyond the power calculations.

---

## 7. The one positive finding: the "when", and why it is not a margin

The main positive result of the study is modest. The "when" model of stage 4 (a GBM on 59 columns of volatility, clock and
calendar) predicts whether in the next 30 minutes a move of at least 0.75 times the typical amplitude will arrive, without
saying which way. Its AUC is 0.864 on the Nasdaq, 0.853 on the S&P 500 and 0.839 on gold, as the mean of five test years from
2019 to 2023 [P49]. In the 10 % of moments in which the frozen model is most confident the large move arrives 91-97 times
out of 100, against 42 % on average [P49].

**The single exam.** After the closure of the research on 20/11 the author authorised one single trial: the "when" model, retrained once on 2017-2023 with the frozen procedure (twice in the end for the 2024 fold, see report, section 8.9), on the exam period 2024-2025 never opened by the pipeline, compared with two simple rules: R1, the historical
frequency of the label by day of the week and minute of the session, and R2, a logistic regression on three variables
(the historical frequency at the time of day, the volatility of the previous 30 minutes, the amplitude of the last 15
minutes). Three hypotheses per market, nine p-values: H1, AUC above 0.80 with a point estimate of at least 0.81; H2, the model beats R2 by at least 0.01 of AUC;
H3, the model beats R1 by at least 0.01. The trial succeeds only if H1 and H2 are confirmed on at least two markets out of
three. The plan was sealed before the data, with the expected outcome written at its head: the model holds, but beats the
simple rule by less than 0.01, outcome negative [P50]. Two rules of the plan were decided after seeing the 2019-2023 folds, never the exam period: the basis of the power of H1, and the rule that H2 is refuted when the whole interval of the advantage lies below 0.01; without the second the outcome would have been uncertain in all five years, with a probability of success of about 0.6 % [P77]. The outcome was close to certain before the exam was opened. A first execution stopped before reading one row of the exam period,
because the causal audit found a look-ahead in 2 of the 59 columns (the 1 380-minute volatilities of two partner markets,
which could read a filled minute of a gap still open at the decision instant; erratum 83), and because canaries were
measured on the wrong scale. After an amendment that made the two columns causal, the stage 4 AUCs changed by at most
2.6·10⁻⁴ per fold [P51]. The access log has a single start line and no read outside the plan's list.

| market | model AUC [95 % CI] | R2 AUC | R1 AUC | H1 | H2 (model − R2) | H3 (model − R1) |
|---|---|---|---|---|---|---|
| Nasdaq (MNQ) | 0.8858 [0.8803; 0.8911] | 0.8829 | 0.8610 | CONFIRMED | +0.0029 [0.0018; 0.0040] FALSIFIED | +0.0248 CONFIRMED |
| S&P 500 (MES) | 0.8951 [0.8895; 0.9005] | 0.8905 | 0.8657 | CONFIRMED | +0.0046 [0.0034; 0.0058] FALSIFIED | +0.0294 INCONCLUSIVE (power 33 %) |
| gold (MGC) | 0.8146 [0.8075; 0.8216] | 0.8011 | 0.7686 | INCONCLUSIVE (p fails the cumulative Holm) | +0.0135 [0.0112; 0.0159] CONFIRMED | +0.0461 INCONCLUSIVE (power 56 %) |

*Table 1. Results on the 2024-2025 exam period [P52]. H2 is refuted when the 95 % interval of the advantage lies entirely below
0.01, even if the advantage is above zero.*

**The outcome is negative, as written beforehand.** No market has both H1 and H2 confirmed [P53]. The cause is not a
collapse of the model: on the Nasdaq and the S&P 500 it holds on new data (AUC 0.886 and 0.895, above the 2019-2023 means),
and on gold (0.815) the trial does not decide; but on the Nasdaq and the S&P 500 it beats the hour-plus-volatility rule by
less than the useful margin. Against the time-of-day table alone the model is ahead by 0.025-0.046 of AUC, but H3 is
confirmed only on the Nasdaq because the power on the other two is below 60 %. For anyone who wanted to use the "when" in a
system, the strictest sealed reading points to the simple rule R2 on the Nasdaq and the S&P 500. On gold the verdict of H1 depends on the bootstrap seed: with the validator's seed instead of the executor's, which the plan makes decisive, the cell would have passed the cumulative Holm.

**Why it is not a margin.** Five reasons, each stated in the report.

1. *It is almost all clock and volatility.* The columns that matter are the typical volatility of that hour, the volatility of
   the last 30 and 120 minutes and the minutes since the open and to the close. Technical indicators add from +0.001 to
   +0.0025 of AUC, below the threshold of +0.015 written beforehand [P54].
2. *It says when, not which way.* The direction, where it shows, does not pay the cost (section 6.3, figure 4), and no
   gain was measured: the reading says which score to use, not that a system earns money.
3. *The naive benchmark came only at the end.* Up to the closure no document measured a time-of-day-only model. On same-day
   expiry options the "when" does not beat time of day plus 5-day volatility: +0.06 % on the S&P 500 (interval from −4.2 to
   +4.9, p 0.49) [P55].
4. *The exam period was not virgin.* The plan lists 15 pieces of work that had already touched the period on these markets
   [P56]; a positive result such as that of gold is a confirmation of the frozen model on a period already looked at by
   nearby trials, and remains a research hypothesis. The unit of the label had also been redefined after the data were opened (erratum 48; report, section 7.4), and the remeasurement confirmed it only as a reordering of the same years: the exam is the first test on new data with the redefined label.
5. *The object changed slightly and the downstream is unmeasured.* Stage 4 was tested with the two columns made causal;
   stages 5 and 6, the "from the when to the system" trial and the complete system were computed with the frozen non-causal
   model, and the effect of the correction on them was not measured.

The model's AUC is lower in 2025 than in 2024 on all three markets (descriptive, without verdict), and the model was not
retrained during the exam period as the single-opening rule requires [P57].

---

## 8. Capital and costs

**What the capital allows.** At the project's sizing rule (a stop at one average daily range must not exceed 5 % of the
capital, and the overnight margin must not exceed 50 %) the minimum realistic capital is about 11 500 Swiss francs for a
micro Nasdaq contract, 6 000 for a micro S&P 500 and 9 000 for micro gold, and about 115 000, 62 000 and 88 000 for the
corresponding full-size contracts [P58]. With 15 000 francs no full-size contract fits; at 100 000 one full-size S&P 500 and
one gold fit; at 250 000 two Nasdaq, four S&P 500 and two gold [P58]. Only one line stopped for capital before the returns
(trend on a portfolio of micros, power 15-17 % at 15 000 francs) [P37]; the complete system on the micro Nasdaq had, with
one micro per strategy, a maximum drawdown of 29 137 dollars, more than the account itself [P59]. Appendix G of the report gives
the capital family by family; in no row is there an edge [P59].

**What the full-size contract changes.** The full-size contracts cost less in proportion to the notional: below 1 basis
point on the three underlyings, against below 1 on the micro Nasdaq, about 1 on the micro S&P 500 and about 2 on micro gold over 2019-2023 (the window of the trials; section 4 gives the median of the last year, with different figures), with the spread of the full-size contract set at the floor of one tick, the most favourable case
[P60]. The saving is real but small: a fraction of a basis point on the two indices, about one on gold. A rule becomes
profitable with the full-size contract only if its gross per trade lies in a band of a fraction of a basis point between the
cost of the full-size contract and that of the micro; no rule measured was found with a gross in that band that had passed its
own criterion. On 1 349 recorded gross results the net is positive at the point estimate in 313 with the full-size contract
and 7 also have the lower bound above zero, but none had passed its criterion (section 6.8).

**What a different broker changes.** The last campaign compared brokers with the cheapest one that publishes its price list (table of official price lists consulted on 27/11, in `docs/BROKER_PRICE_LISTS_20261127.md`). Whether Interactive Brokers, or the cheapest published broker, accepts a Swiss resident was not verified (erratum 88); the argument does not need it, because the lower bound below, a commission of zero, holds for any broker. The table is documentation: under
the cost rule the calculations use only the IB UK price list and the exchange fees. Exchange and regulatory fees are the same
for every broker and, on micros, weigh more than the commission; no broker publishes its spread. As a lower bound valid for any
broker, removing only the commission saves about 0.09 basis points per round trip on full-size contracts (at most 0.6) and about
0.08 on micros. The rows with a positive net at the point go from 313 to 349: 36 change sign, all from slightly negative to
slightly positive (at most +0.6 basis points), and none had passed its own criterion [P61]. Twelve rules turn barely positive,
with effects of +0.01 to +0.22 basis points; their power, computed by the proposer and by the validator with separate code, is
from 0.002 % to 0.012 %, and the effect needed for 60 % is 14 to 715 times the scenario's [P62]. With the cheapest broker
nothing changes. For crypto, brokers charge 0.1-1 % per side, i.e. 15-200 basis points per round trip, and crypto rules
that turn positive with commission zero had already been rejected [P63].

**The distance from those who earn.** Public price lists and studies reserve to exchange members and high-frequency traders
conditions that differ from the retail ones by orders of magnitude: exchange fees about four times higher for a non-member on
micro indices, commissions down to 0.10 dollars only above 20 000 contracts a month, and network latency from Zurich to
Chicago of about 113 milliseconds against a direct link of 42.4 microseconds (a vendor figure). [P71] The study did not test
strategies that require execution below one second.

---

## 9. Limitations and threats to validity

**Data already read.** No result of the study is confirmed on untouched data: the only one that passed a confirmation on a
period never read, the 90-day carry on 1990-2009, which had been rejected on the fourth criterion in exploration and reached that confirmation by decision of the author, failed the second on 2022-2025 [P40]. The years 2019-2023 were looked at by
every trial. The 2024-2025 exam period was opened once, for the "when" model only, but it is not virgin: campaigns of
13-22/10 used the period 2020-01 to 2025-09 as a trial, bit-identical checks read files that run to 2025-09-26, and the plan
of the exam trial lists 15 pieces of work that had already touched it [P56]. Two accidental exposures of closed data (broker files with rows of the closed period, options files downloaded by mistake) were discarded before use. They are not the only ones: a bar of 28/03/2024 was printed during a check (erratum 70); the extension read, by accident and without using them, some 2024-2025 figures (erratum 86); and three inputs of the last campaign were saved results that include 2024-2025 (erratum 88). The held-out period of the slow system (70 days from 2026-06-01) had been partly seen by two external
analyses of chain files, and the costs of section 4 are medians of quotes from a window inside the exam period (quotes and
fees, not returns, but it must be said). After the trial of 24/11 a new trial of the "when" on those years would no longer be
out of sample.

**Rules changed along the way.** The method was built while the research was being done. The power threshold exists from 10/09,
the official costs from 09/10, the single ledger from 16/10, the cumulative correction per underlying from 26/10 as information
and from 11/11 as a gate, and the canary fingerprints in the plan from 12/11 [P14]. The campaigns of August and September were
judged with weaker rules than those of November. There were explicit changes of yardstick, declared in writing: the complete
system on the micro Nasdaq was judged with a single trial at 5 % and the cumulative count only as information, and was run
below the power threshold by written order. The 42 % yardstick of the power calculations was introduced late, in the campaign on information other than price (closed on 20/11), and comes from cross-sectional equity anomalies (section 6.8). None of the changes produced a pass, but the direction of the changes matters:
a yardstick loosened after negative results is a threat even when it produces no false positive. Of the 112 campaigns at
14/11, a plan was sealed before the numbers in 88, a power calculation or positive control was written before the measurement
in 46, and a separate validator issued the verdict in 24 [P64]. In the exam trial the amendment lists 25 changes to sealed
criteria, not all neutral, and two rules of the plan were chosen after seeing the 2019-2023 folds, never the exam period
[P65].

**Low power.** Many negatives are "not detected", not "false". Of 1 127 cells of the thirteen rule families, 273 are refuted and
854 not detectable; in the "from the when to the system" trial 354 direction rows of 372 had no power; the complete system had
power of 8 % [P66]. The literature effects used for power were collected by the proposer agent, and the power is worth as much
as those readings. On the coverage map, 40 lines are not examinable: they are not rejected, they are not detectable with five
years of data and the cumulative threshold.

**Ledger incomplete before 29/08/2026.** The ledger starts on 29/08/2026 and does not contain the earlier work, which has only
reports depending almost entirely on the chain with the look-ahead. Even after that date it is not complete: some trials are
counted in a family but not listed one by one (434 sub-trials in 47 entries), and two campaigns were left out (a "triangle" of
20 cells and a trial with 405 trials measured in money); 93 226 configurations searched before the ledger enter no N [P67]. The
cumulative Ns are therefore lower bounds and the true thresholds would be stricter. 283 rows have no date, and the rows on the
three main underlyings are at least 4 740 of the 7 394 [P67].

**Verification largely internal.** Almost everything that supports the numbers is private: the code of the campaigns and the
validators (only the two main phases are public, and cannot be rerun without the data), the market data, the sealed plans. From
the public repository only the ledger counts can be recomputed. The sealed plans have 93 seal files with fingerprint and time,
but the witness of the date is the git commit of a private repository: there is no external timestamp. The validator
recomputes with its own code but is an agent of the same project, with the same author and the same data. Part of the minor
method choices was delegated to agents with a rule of the most prudent option, some verdicts were issued on a fallback model,
and the documents record the author's mandates; what the author verified in person is stated in the author's statement before the
references.

**Code that entered git after some runs.** In three cases of the total closure the code was not in git before the run (erratum
88, item 7): the two scripts of the power of the 12 broker candidates were committed together with their outputs; the first
run of the options block and of the coverage block started before the commit; the validator's script was not tracked when it
ran. The final outputs come from reruns after the commit, with the whole repository green, but the first runs are an exception to the rule that sealed code is in version control before the run; the same happened earlier (errata 29, 38 and 61). The public repository does not carry the old git history, which stays in the private archive, so that "code committed before the run" can be shown only there. The cost check also fails on the closed code of
phase 1 with 52 rows (erratum 89): 33 are hand-written historical costs of phase 1, 8 are defaults of zero, 8 are docstrings or
messages and 3 are false positives; they stay because that code is closed and kept as it was. No number of phase 2, of the ledger or of the conclusions depends on them; the totals of section 5.4 do come from the phase-1 cost model, and the recomputation with official costs is given there [P72].

**Costs the model does not contain.** The modelled cost includes commission, fees and spread. It does not include slippage beyond
the spread, real-time data subscriptions, the dollar-franc exchange, taxes, or the latency between signal and order; all would raise the cost, not lower it. Whether the brokers compared accept a Swiss resident was not verified either (erratum 88).

**The case of the slow system.** The rule was certified on 13/09 with a criterion declared by the author, without a sealed plan,
null hypothesis, power or validator verdict: a decision of the author, outside the method. On the window 2010-06-08 to
2026-05-29 (192 months) it nets +246.8 % on the S&P 500 with 66.7 % positive months and a Sharpe of 0.70, against +598.8 %, 66.7 %
and 0.79 for always staying long; on gold +108.2 %, exactly 50.0 % positive months (the "≥ 50 %" criterion is touched, not
exceeded) and Sharpe 0.45 against +150.2 %, 52.1 % and 0.42 [P68]. It is not an advantage over the market (the nets are compared at different risk, so the fair comparison is the Sharpe ratio: 0.70 against 0.79 on the S&P 500, 0.45 against 0.42 on gold, the latter difference untested), and with whole contracts
and 10 000 dollars the positive months fall to 36 % and 25 % [P68]. Bitcoin is withdrawn: with the official micro bitcoin fee the
positive months fall from 52.5 % to 48.2 % and that contract cannot be traded by a retail client of IB UK [P68].

---

## 10. Lessons

**For research with agents.** (1) Separate the roles, and know what separation does not do: it found many errors, but afterwards;
the rules that matter must be enforced by code (canary fingerprints in the plan, cost check at the top, mask on closed data), not
left to context. (2) The validator must recalculate, not reread. (3) Long documents grow at the tail: two losses of text (entries 54
and 55) came from whole rewrites done by an agent, and a mechanical check that earlier text stays identical costs little. (4) Every
number needs its source, and even that is not enough alone: a check with an empty context found numbers still without a label and
some differing from the source. (5) Purchases, opening closed data, money and closures stay with the person.

**For systematic trading as a retail trader.** (1) Set a cap on time and spending first, and write the closure rule before the
trials: this study wrote it only at the end, after closures declared and reopened (05-06/10, 16/11 and, after the clause of 19/11, 24/11, 26/11 and 27/11). (2) Count all the trials: every variant tried
and discarded raises the threshold of the next one. (3) Check the entry price before everything else: the costliest defect was worth
twice the edge and was a one-minute difference in the price. (4) Compute the power before the data. (5) Compare with simply staying
long, and with random entries at the same time of day and volatility. (6) Take costs from the price list, not from memory: a notional
computed with the wrong price inflated a cost by 11.4 times [P9]. (7) Capital is a constraint, not a detail (section 8).

---

## 11. Conclusions

With one-minute bars and top-of-book quotes, at the costs of a retail client on micro contracts, in the markets and years studied, no
intraday directional rule was found that passes its own gain criterion written beforehand. It was not the cumulative correction that
stopped them, which no direction trial came close to, but the criterion of the campaign. What the models learn well is when the market
will move, and this is mostly clock and recent volatility; the direction, where it shows, is too small to pay the costs. The only
certified rule is a controlled form of market exposure and not an advantage. More capital and a cheaper broker change the round-trip
cost by a fraction of a basis point and no measured rule that had passed its own criterion sits in the band where that matters.

What can and cannot be concluded is kept apart. It cannot be concluded that an intraday advantage cannot exist: other data (full order
book, millisecond trades), instruments, costs, capital or information may give a different answer. It cannot be concluded that the paths
not examined for lack of power are closed by the data: they are closed by a written rule. It cannot be concluded that the slow system will
work, that the "when" is independently confirmed, or that the effects of the literature do not exist.

In the study's own terms, **what we know** is the measured negative inside the perimeter, the "when" as a modest descriptive result, a saving of a fraction of a basis point from a different broker or from more capital, and the 22 rows that pass the cumulative correction, all measurements of
volatility or timing. **What we do not know** is whether 5-minute trade volumes add direction on the micro Nasdaq (power 62 %, data out of
budget), whether a small effect exists in the 40 lines not examinable for power, what the closed periods say, and how one-day options
behave with real prices. **What cannot be known with these means** is whether a small edge of a few tenths of a basis point exists in a
single market, whether edges that depend on speed or scale exist, and what tail and counterparty events would do [P69].

Two cases were left at the edge and not tried, by decision of the author of 27/11/2026: the filter on signal confidence (59.96 % without the decay of the literature, but 0.68 % with the yardstick fixed beforehand) and strategy C3 of the catalogue (1.8 % in the proposer's calculation, 41.5 % in the validator's, inside the 40-60 % band in which the author decides: the rule of 26/11 allowed a trial but did not require it) [P48] [P74]. The closure clause stays valid, for the reasons of section 6.8; the choice not to try them is the author's, not a consequence of a rule.

With the means of a private individual, up to 250 000 Swiss francs and the brokers accessible to a Swiss resident, no net edge was found.
No edge was found, and the question is closed by a written rule, not by a proof. The clauses sealed beforehand trigger, adding little evidence beyond the power calculations on which they rest (section 6.8): the study reopens only with new data never used or with a documented change in
costs, and always with a single question and a sealed plan (appendix C).

---

## Author's statement

This work was carried out by me, Dennis Gallicchio, without funding and without ties to the brokers or data providers cited. I designed the structure of the project: folders, rules, documentation and the organisation of the agents. In the first phase I checked the code in person. Afterwards, once rules and roles had been set, a large part of the code, the analyses and the texts was produced by artificial-intelligence agents (Claude) under my direction, and verification was entrusted to separate roles, the validator with its own code and the critical reviewer, as described in the method. I decided objectives, reopenings and every purchase. I took part in person in the discovery of the future-use error, comparing the live simulation with the backtest. The study is not investment advice.

## References

Verified references only, from `report/VERIFIED_REFERENCES.md` (level of reading and addresses are given there).

- Aït-Sahalia, Y., Fan, J., Xue, L., Zhu, X. (2026). How and When Are High-Frequency Stock Returns Predictable? *Management Science* 72(9), 7792-7815. doi:10.1287/mnsc.2022.02435.
- Aquilina, M., Budish, E., O'Neill, P. (2022). Quantifying the High-Frequency Trading "Arms Race". *Quarterly Journal of Economics* 137(1), 493-564. doi:10.1093/qje/qjab032.
- Bailey, D. H., Borwein, J. M., López de Prado, M., Zhu, Q. J. (2017). The Probability of Backtest Overfitting. *Journal of Computational Finance* 20(4), 39-69. doi:10.21314/JCF.2016.322.
- Bailey, D. H., López de Prado, M. (2014). The Deflated Sharpe Ratio. *Journal of Portfolio Management* 40(5), 94-107. doi:10.3905/jpm.2014.40.5.094.
- Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T. (2009). Just How Much Do Individual Investors Lose by Trading? *Review of Financial Studies* 22(2), 609-632. doi:10.1093/rfs/hhn046.
- Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T. (2014). The Cross-Section of Speculator Skill: Evidence from Day Trading. *Journal of Financial Markets* 18, 1-24. doi:10.1016/j.finmar.2013.05.006.
- Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T., Zhang, K. (2020). Learning, Fast or Slow. *Review of Asset Pricing Studies* 10(1), 61-93. doi:10.1093/rapstu/raz006.
- Barber, B. M., Odean, T. (2000). Trading Is Hazardous to Your Wealth. *Journal of Finance* 55(2), 773-806. doi:10.1111/0022-1082.00226.
- Benjamini, Y., Hochberg, Y. (1995). Controlling the False Discovery Rate. *Journal of the Royal Statistical Society, Series B* 57(1), 289-300. doi:10.1111/j.2517-6161.1995.tb02031.x.
- Chague, F., De-Losso, R., Giovannetti, B. (2020). Day Trading for a Living? Textos para discussão 525, FGV EESP (working paper).
- Chen, A. Y., Velikov, M. (2023). Zeroing In on the Expected Returns of Anomalies. *Journal of Financial and Quantitative Analysis* 58(3), 968-1004. doi:10.1017/S0022109022000874.
- Chordia, T., Goyal, A., Saretto, A. (2020). Anomalies and False Rejections. *Review of Financial Studies* 33(5), 2134-2179. doi:10.1093/rfs/hhaa018.
- Chordia, T., Subrahmanyam, A., Tong, Q. (2014). Have Capital Market Anomalies Attenuated in the Recent Era of High Liquidity and Trading Activity? *Journal of Accounting and Economics* 58(1), 41-58. doi:10.1016/j.jacceco.2014.06.001.
- Coval, J. D., Hirshleifer, D., Shumway, T. (2021). Can Individual Investors Beat the Market? *Review of Asset Pricing Studies* 11(3), 552-579. doi:10.1093/rapstu/raab017.
- Fischer, T., Krauss, C. (2018). Deep Learning with Long Short-Term Memory Networks for Financial Market Predictions. *European Journal of Operational Research* 270(2), 654-669. doi:10.1016/j.ejor.2017.11.054.
- Grant, J. L., Wolf, A., Yu, S. (2005). Intraday Price Reversals in the US Stock Index Futures Market: A 15-Year Study. *Journal of Banking & Finance* 29(5), 1311-1327. doi:10.1016/j.jbankfin.2004.04.006.
- Hansen, P. R. (2005). A Test for Superior Predictive Ability. *Journal of Business & Economic Statistics* 23(4), 365-380. doi:10.1198/073500105000000063.
- Harvey, C. R., Liu, Y. (2015). Backtesting. *Journal of Portfolio Management* 42(1), 13-28. doi:10.3905/jpm.2015.42.1.013.
- Harvey, C. R., Liu, Y., Zhu, H. (2016). ... and the Cross-Section of Expected Returns. *Review of Financial Studies* 29(1), 5-68. doi:10.1093/rfs/hhv059.
- Holm, S. (1979). A Simple Sequentially Rejective Multiple Test Procedure. *Scandinavian Journal of Statistics* 6(2), 65-70. JSTOR 4615733.
- Hou, K., Xue, C., Zhang, L. (2020). Replicating Anomalies. *Review of Financial Studies* 33(5), 2019-2133. doi:10.1093/rfs/hhy131.
- Hurst, B., Ooi, Y. H., Pedersen, L. H. (2017). A Century of Evidence on Trend-Following Investing. *Journal of Portfolio Management* 44(1), 15-29. doi:10.3905/jpm.2017.44.1.015.
- Jensen, T. I., Kelly, B., Pedersen, L. H. (2023). Is There a Replication Crisis in Finance? *Journal of Finance* 78(5), 2465-2518. doi:10.1111/jofi.13249.
- Jordan, D. J., Diltz, J. D. (2003). The Profitability of Day Traders. *Financial Analysts Journal* 59(6), 85-94. doi:10.2469/faj.v59.n6.2578.
- Koijen, R. S. J., Moskowitz, T. J., Pedersen, L. H., Vrugt, E. B. (2018). Carry. *Journal of Financial Economics* 127(2), 197-225. doi:10.1016/j.jfineco.2017.11.002.
- Kurov, A., Wolfe, M. H., Gilbert, T. (2021). The Disappearing Pre-FOMC Announcement Drift. *Finance Research Letters* 40, 101781. doi:10.1016/j.frl.2020.101781.
- McLean, R. D., Pontiff, J. (2016). Does Academic Research Destroy Stock Return Predictability? *Journal of Finance* 71(1), 5-32. doi:10.1111/jofi.12365.
- Mesfin, M. (2026). Sequential Structure in Intraday Futures Data: LSTM vs Gradient Boosting on MNQ. arXiv 2605.17724 (preprint, not peer-reviewed).
- Moskowitz, T. J., Ooi, Y. H., Pedersen, L. H. (2012). Time Series Momentum. *Journal of Financial Economics* 104(2), 228-250. doi:10.1016/j.jfineco.2011.11.003.
- Novy-Marx, R., Velikov, M. (2016). A Taxonomy of Anomalies and Their Trading Costs. *Review of Financial Studies* 29(1), 104-147. doi:10.1093/rfs/hhv063.
- Romano, J. P., Wolf, M. (2005). Stepwise Multiple Testing as Formalized Data Snooping. *Econometrica* 73(4), 1237-1282. doi:10.1111/j.1468-0262.2005.00615.x.
- Sirignano, J., Cont, R. (2019). Universal Features of Price Formation in Financial Markets. *Quantitative Finance* 19(9), 1449-1459. doi:10.1080/14697688.2019.1622295.
- Sullivan, R., Timmermann, A., White, H. (1999). Data-Snooping, Technical Trading Rule Performance, and the Bootstrap. *Journal of Finance* 54(5), 1647-1691. doi:10.1111/0022-1082.00163.
- White, H. (2000). A Reality Check for Data Snooping. *Econometrica* 68(5), 1097-1126. doi:10.1111/1468-0262.00152.

Price lists and documentation (pages read on 22/11/2026 and 27/11/2026; figures and links in `docs/PRICE_LIST_SOURCES.md` and
`docs/BROKER_PRICE_LISTS_20261127.md`): CME Group equity product fee schedules (October 2026); Interactive Brokers (UK)
commissions for futures, IBKR Pro; Databento documentation on network connectivity; WonderNetwork ping measurements between
Zurich and Chicago.

---

## 12. Appendices

### Appendix A. Errata (summary)

The full text of every erratum is in `errata/ERRATA.md` (English) and `errata/ERRATA.it.md` (Italian), with the same numbering;
entries are append-only. They are published on purpose: some changed numbers already written down, many changed no outcome but
produced a working rule. From 1 to 89 there are no gaps and no duplicates [P70], with two explained cases: two branches of work used the number 44 (the FOMC calendar entry is called 44-FI), and entries 43 and 44 describe the same defect, the zigzag, written once on each branch (the reference number is 44); number 70 was used by one branch and skipped by another. Entries 88 (total closure) and 89 (the cost check on the closed
code of phase 1) change no published number. The table lists the entries; it is generated by `paper/make_appendix.py` from the errata file.

<!-- ERRATA:BEGIN -->

| entry | date | subject |
|---|---|---|
| 1 | 11/10/2026 | reading the source in step 1 |
| 2 | 11/10/2026 | jumps above threshold explained |
| 3 | 11/10/2026 | verification tool |
| 4 | 11/10/2026 | rule change decided by Dennis (not a mistake) |
| 5 | 11/10/2026 | jumps on the cross markets |
| 6 | 12/10/2026 | flat windows, step 2 in blocks, exchange holidays (not mistakes) |
| 7 | 12/10/2026 | volume measurement after the block rewrite |
| 8 | 12/10/2026 | sealed explanation of a crude oil jump |
| 9 | 12/10/2026 | wrong count in a commit message |
| 10 | 12/10/2026 | check 3 on trial outputs and manifest outcome |
| 11 | 12/10/2026 | receipt of the roll-quote purchase |
| 12 | 13/10/2026 | class of bitcoin expiries in the exception proposals |
| 13 | 13/10/2026 | crypto calendar entries distorted by expiries |
| 14 | 13/10/2026 | roll quotes as a second source (not a mistake) |
| 15 | 13/10/2026 | final seal test in the operating document |
| 16 | 13/10/2026 | window of a market born after the asset |
| 17 | 13/10/2026 | jump scale depending on the window start |
| 18 | 13/10/2026 | memory of the verifications on the whole history |
| 19 | 14/10/2026 | step-3 verification stopped by the memory cap |
| 20 | 14/10/2026 | phase B of the V2 delegation: two defects and a diagnostic |
| 21 | 14/10/2026 | two choices of the V2 plan corrected before the measurements |
| 22 | 14/10/2026 | the cost check was failing and a phase ran without rerunning it |
| 23 | 14/10/2026 | start date written from memory |
| 24 | 14/10/2026 | hour norm without the empty cells |
| 25 | 14/10/2026 | reference of the negative control |
| 26 | 14/10/2026 | stopped target and parameters of its dependents |
| 27 | 14/10/2026 | a constant stopped by the cost check |
| 28 | 14/10/2026 | the runner listed two stopped targets |
| 29 | 14/10/2026 | script rewritten while running |
| 30 | 15/10/2026 | evaluation killed by the memory limit |
| 31 | 15/10/2026 | linear models without imputation |
| 32 | 15/10/2026 | selection among rows without a window at long horizons |
| 33 | 15/10/2026 | count of primitives and seed of the logistic model |
| 34 | 16/10/2026 | grains in cents against a multiplier in dollars |
| 35 | 16/10/2026 | report times written as estimates |
| 36 | 16/10/2026 | name of a multi-year window |
| 37 | 16/10/2026 | folders deleted against the delegation |
| 38 | 16/10/2026 | commit in the middle of a chain of steps |
| 39 | 16/10/2026 | verification battery failing at the final dump |
| 40 | 16/10/2026 | break-even threshold on the wrong amplitude |
| 41 | 16/10/2026 | a null hypothesis different from the sealed one |
| 42 | 22/10/2026 | notional computed on roll-adjusted prices |
| 43 | 17/10/2026 | broken zigzag (written on the intraday-families branch) |
| 44 | 23/10/2026 | zigzag with swapped alternation conditions |
| 44-FI | 18/10/2026 | FOMC calendar with actual dates |
| 45 | 26/10/2026 | missing keys: steps 1-3 would not start |
| 46 | 26/10/2026 | IBKR files read outside the manifest |
| 47 | 26/10/2026 | value of a guard to realign |
| 48 | 27/10/2026 | ATR scale in the plan and off-plan procedures (stage 3) |
| 49 | 30/10/2026 | badly designed canaries and a base without the calendar (stage 3, return 1) |
| 50 | 31/10/2026 | resealing of the common configuration, closing entries 46 and 47 |
| 51 | 02/11/2026 | resealing of the stage-3 configuration (not a mistake) |
| 52 | 02/11/2026 | stage-3 sweep: attributions, bridge file, versions |
| 53 | 05/11/2026 | stage 4, phase B: canaries, check E1, narrow null, memory |
| 54 | 05/11/2026 | Dennis's decision log lost |
| 55 | 06/11/2026 | errata list truncated by the archive agent |
| 56 | 06/11/2026 | stage-4 integration: path amendment and reviewer conditions |
| 57 | 06/11/2026 | configuration resealed after the reviewer's conditions |
| 58 | 07/11/2026 | ledger block with ten deviations from the plan |
| 59 | 08/11/2026 | stage-5 integration: a thread limit that did not limit |
| 60 | 08/11/2026 | one thread for real; correcting a sentence of entry 59 |
| 61 | 08/11/2026 | session commit during a run |
| 62 | 10/11/2026 | correcting the time in entry 61 |
| 63 | 11/11/2026 | canary changed by the executor |
| 64 | 12/11/2026 | returns computed on the wrong logarithm |
| 65 | 12/11/2026 | procedure of the return to stage 5 |
| 66 | 12/11/2026 | canary tolerance changed without an amendment |
| 67 | 13/11/2026 | "when without direction", phase B0: procedure and reading |
| 68 | 14/11/2026 | inconsistencies between documents in the goal_train final report |
| 69 | 15/11/2026 | "intraday system on MNQ" night: three deviations |
| 70 | 17/11/2026 | "long horizons": five procedural mistakes by the session |
| 71 | 19/11/2026 | market families: deviations |
| 72 | 19/11/2026 | "code → number" tables read from files; a wrong fingerprint |
| 73 | 19/11/2026 | "last doubts", part C: deviations |
| 74 | 19/11/2026 | "last doubts", part D: deviations |
| 75 | 19/11/2026 | "last doubts": corrections from the review of the final report |
| 76 | 19/11/2026 | "new information", phase A: deviations |
| 77 | 20/11/2026 | "new information", phase B: deviations, and an outcome that should have been said earlier |
| 78 | 20/11/2026 | final merge of the branches: tests and tools |
| 79 | 21/11/2026 | final cleanup: two tests left behind, agent log merged |
| 80 | 21/11/2026 | final cleanup: closed code into `legacy/`, a cost false positive |
| 81 | 21/11/2026 | cost false positive in the paper's number-check script |
| 82 | 24/11/2026 | report, version 1.1: the author's reading of the capital, comparisons left out |
| 83 | 24/11/2026 | stage 4 "when" model: two partner columns used a filled minute of a gap still open |
| 84 | 24/11/2026 | exam trial of the "when": canaries on the wrong scale, a check of one line, code reading not compliant |
| 85 | 25/11/2026 | Project 2, phase 0: check of entry 83 on the "how much" model |
| 86 | 26/11/2026 | extension: accidental readings of the exam period, four ledger rows rewritten |
| 87 | 27/11/2026 | last campaign "capital and costs": three declared deviations |
| 88 | 27/11/2026 | total closure: declared deviations |
| 89 | 27/11/2026 | cost check on the study repository: the 52 rows of `phase1_lstm/` |

<!-- ERRATA:END -->

### Appendix B. The complete coverage map (112 lines)

The 112 lines of the study at the total closure of 27/11/2026, each with exactly one of three states: *tested* (a verdict or a saved measurement exists, as the source writes it), *not examinable* (a power calculation exists, below 60 % with the house
yardstick) and *out of reach* (data, permissions, capital, time or broker, with the cost or the reason). Lines without a state: 0 [P2]. The state called *proved* in `ledger/coverage_map.csv` and in the report is shown here as *tested*: it means that a verdict or a saved measurement exists, not that a hypothesis was proved. A tested line without power counts as "not detected", not "false". The locators in the last column (`RF:`, `RS:`, `FB`, `M3`, `REG:`, files `*_POTENZA.md`, and `[N131]`, a label of the private report) are short references to files and lines of the private archive, kept as written in the coverage map; they cannot be followed from this repository and the expansion of each is not recorded in the public files. The table is generated by `paper/make_appendix.py`
from `ledger/coverage_map.csv`; the Italian reasons are in that file.

<!-- MAP:BEGIN -->

| id | chapter | line | state | attachment (power or cost) |
|---|---|---|---|---|
| A1 | A neural networks | LSTM chain + filters + tree-based exit (gold, bitcoin) | tested | — |
| A2 | A neural networks | LSTM revalidation, 14 techniques | tested | — |
| A3 | A neural networks | Moments chosen by LSTM against moments chosen by GBM | tested | — |
| A4 | A neural networks | LSTM (third revision) and classic rules on 28 listed funds | tested | — |
| B1 | B trees on direction | ML on 1-5 minute bars (trees, forests, states, 5 techniques), gold and bitcoin | tested | — |
| B2 | B trees on direction | The "triangle" (when, how much, time, direction) and the final when/how-much | tested | — |
| B3 | B trees on direction | Direction at the detector's moments, gold (direction module) | tested | — |
| B4 | B trees on direction | Ten GBM targets with a money test (v2) | tested | — |
| B5 | B trees on direction | Break-even map by amplitude, gold 120-480 minutes | tested | — |
| B6 | B trees on direction | Nine families of technical indicators on gold | tested | — |
| B7 | B trees on direction | Diagnosis with the full-size contract (GC, ES, NQ) and the overnight zigzag test | tested | — |
| B8 | B trees on direction | Race of 168 targets and adaptive system (MNQ, MES, MGC) | tested | — |
| C1 | C when and stages | Detector of when and how much, gold | tested | — |
| C2 | C when and stages | Stage 3: choice of what to predict (labels) | tested | — |
| C3 | C when and stages | Stage 4: the when and the technical indicators | tested | — |
| C4 | C when and stages | Stage 5: direction beyond volatility, and amplitude | tested | — |
| C5 | C when and stages | Stage 6: trade selection with fixed thresholds | tested | — |
| C6 | C when and stages | Return to stage 5: VIX (T3), when on the slow system (T2) | tested | — |
| C6-T1 | C when and stages | Order flow as direction on MNQ (T1 of the return to stage 5) | not examinable | power 54.8 % / 6.4 % (RF:491; M3 row 9) |
| C7 | C when and stages | From the when to the system, 60-240 minutes, exits, limit order (milestone 12/11) | tested | — |
| C8 | C when and stages | Complete intraday system on MNQ, single trial | tested | — |
| D1 | D classic rules | Opening-range breakout (ORB) and intraday momentum (thirteen families) | tested | — |
| D2 | D classic rules | The other eleven of the thirteen families (Donchian, EIA, COT, seasonality, mean reversion...) | tested | — |
| D3 | D classic rules | Intraday rule factory, gold/silver/bitcoin | tested | — |
| D4 | D classic rules | Daily rules and filters for staying long (night, gap, premia, regimes) | tested | — |
| D5 | D classic rules | Overnight drift of the indices | tested | — |
| D6 | D classic rules | Wide selection of 70 long/short rules and confirmation of the finalists | tested | — |
| E1 | E markets and capital | Basket of 6 micro futures: momentum, carry, relative value | tested | — |
| E2 | E markets and capital | Trend on 13 and 26 markets with listed funds since 1993 | tested | — |
| E3 | E markets and capital | 49 futures: 20 rules, carry, five new strategies | tested | — |
| E4 | E markets and capital | Margin map: 7 futures, NQ and ES, gold redo, system S1 | tested | — |
| E4-NE | E markets and capital | 216 cells declared in the margin map and never run (no market selected) | not examinable | power 0.37 % (×0.42) / 19.8 % (without decay), validator on r601 (proposer 0.04 % / 0.83 % on r3897), upper bound from the most favourable cell; C_POTENZA.md §3 |
| E5 | E markets and capital | Anticipating the rebalancing of commodity indices | tested | — |
| E6 | E markets and capital | Trend on 20-30 markets / micro portfolio | not examinable | power 15-17 % (RF:515; RS:1024) |
| E7 | E markets and capital | Long horizons: 292 new cells (2 hours to days) | not examinable | power: 247/292 < 60 %, max 15.8 % (M3 row 15) |
| E8 | E markets and capital | Commodity families: model phase and single market on long history | not examinable | max power 36 % (M3 row 14); N_eff 2.56 (REG:r7298-7301) |
| E9 | E markets and capital | Position sizing of the slow system (hourly volatility, monthly, lows) | tested | — |
| F1 | F high frequency and quotes | Convolutional nets, trees, price patterns, quotes (gold 1-5 minutes) | tested | — |
| F2 | F high frequency and quotes | Single-trade (tick) model on MGC | tested | — |
| F3 | F high frequency and quotes | First-level book imbalance, MNQ at 15 minutes at the moments of the when | tested | — |
| F4 | F high frequency and quotes | Limit orders and passive liquidity supply (NG, NQ, CL, gold, micros) | tested | — |
| G1 | G order flow | Order flow on perpetuals (Solana, Dogecoin), 23/10 | not examinable | power 9-28 % (RS:1026); ledger r4443-4454 (measure) |
| G2 | G order flow | Large unbalanced trades at 15 and 60 minutes and depth (crypto, 19/11): cells D1 and D3 | tested | — |
| G2-D2 | G order flow | Cell D2 at 60 minutes of the crypto flow | not examinable | power 48.5 % (RF:534, :594) |
| G3 | G order flow | Imbalance of aggressive buyers on bitcoin and ether, 15 minutes, 1 h, 4 h | not examinable | power ≤ α (0.006 %) in money; as a gross question 7.5 % with the yardstick, 97.0 % without decay; C_POTENZA.md §3 |
| H1 | H options | Gold options (straddle, selling volatility, LSTM amplitude) and last attempts | tested | — |
| H2 | H options | Volatility premium on the Cboe indices (36 years) | tested | — |
| H3 | H options | Volatility premium with XSP options and short VIX | tested | — |
| H4 | H options | The when without direction: 0DTE options at the moments of the when (prices estimated from the VIX) | tested | — |
| H5-O1 | H options | O1: straddle bought at the first alarm of the when against a same-hour straddle on random sessions | not examinable | power 0.09 / 0.05 / 0.02 % (B_POTENZA.md, outcome); no purchase; the informative maximum 41.7 % (S&P 500) pools every favourable choice and does not decide |
| H5-O2 | H options | O2: net mean return of the alarm straddle after real costs | not examinable | power < 0.01 % (B_POTENZA.md, outcome); with μ₀ −2 % without decay 1.78 / 0.71 / 0.19 % (section 3); informative maximum at zero costs 69.5 % S&P 500, 27.2 % with costs |
| H5-O3 | H options | O3: risk-limited volatility selling with real prices (Cboe condor and butterfly indices) | tested | — |
| H5-O3n | H options | O3n: the same selling net of the real cost of the tails (bought wings) | not examinable | power with costs, S&P 500 (916 sessions): 0.0 / 1.8 / 97.5 % (μ₀ −2 / −10 / −20 %, without decay); with the yardstick at zero costs 0.0 / 1.4 / 30.7 %; central scenario below 40 % (B_POTENZA.md §4; the costs of the four legs are informative, not from COSTI_IBKR.json); data: OPRA quotes already in house, bought for 88 USD in October, no new spend |
| H5-T18 | H options | T18: directional options bought on a signal | out of reach | data cost from the block B quote (minimum format, 2019-2023): Databento GLBX about 15.7-18.4 USD per market (about 51 USD for the three; cautious about 275 per market); ThetaData 40 USD (from 2020) or 80 USD (2019-2023); above the 20 euro cap for three markets |
| BRK | brokers | Comparison of brokers accessible to a Swiss resident (cost per round trip) and scenario recomputation | tested | — |
| BRK-C | brokers | The 12 new candidates of the scenario recomputation (9 full-size, 3 micro), listed and not tested | not examinable | proposer power 0.002-0.012 % (A3_POTENZA.md); validator with own code 0.0023-0.0122 % (A3_VALIDATOR.md); sensitivity up to 18 % only with the extreme combination on candidate 10 |
| I1 | I crypto direction | Daily crypto direction with trees and logistic regression, three rounds | tested | — |
| I2 | I crypto direction | Wide exploration: coins together, short horizons, second level, regimes | tested | — |
| I3 | I crypto direction | "Last round": long/short, panel, extreme events | tested | — |
| I4 | I crypto direction | Money-weighted targets, bitcoin and ether | tested | — |
| I5 | I crypto direction | Bitcoin in the margin map with Binance costs | tested | — |
| I6 | I crypto direction | Selling bitcoin in US hours (description only) | out of reach | what it would take: a crypto broker accessible to a Swiss resident with a cost below the gross (today 20 bps per round trip read, against 5.7 bps/day); cost 0 for the (public) data |
| J1 | J carry | Strategies on a crypto exchange: pairs, funding collection, difference with CME | tested | — |
| J2 | J carry | Funding rate "the other way round" on bitcoin | tested | — |
| J3 | J carry | Funding collection on BTC, ETH, SOL, 12 variants (replica of J1, 19/11) | tested | — |
| J3-V | J carry | Untested variants of funding collection (other exchanges, rare rebalancing, limit orders, collateral) | not examinable | power 0.3 % (1×), 11 % (3×, observed rate) [N131] (RS:1029) |
| J3-R | J carry | Risks the funding account does not see (exchange failure/freeze, depeg, forced closure, tax, currency) | out of reach | cost not given, reason: no provider or data measures tail and counterparty events, so there is no price to pay; it would take a history of counterparty events and the Swiss tax framework |
| K1 | K slow system | Risk-controlled long per asset, 10 % volatility target, ES and gold (bitcoin withdrawn) | tested | — |
| K2 | K slow system | Volatility-managed ETF portfolio | tested | — |
| L1 | L non-price information | The 10 trials with CFTC, BLS/Fed days, Treasury auctions, curve, composite | not examinable | max power 19.6 % (M3 row 16; RS:1031); ledger r7302-7312 |
| L2 | L non-price information | 12 source-market pairs with the work not read (weather to gas, EIA, WASDE, Crop Progress, OPEC...) | out of reach | cost not given, reason: the texts are paid or blocked and no project file gives a price (M3:97); a price would not change the state, since without the effect from the work there is no power to compute |
| L3 | L non-price information | 59 pairs without a literature number; stocks with publication date | out of reach | cost not given, reason: the 59 pairs have no literature figure (it cannot be bought); for stocks with a publication date no project file gives a price (M3:98); the 4 EIA energy series are free (power 7.9 %) |
| M1-V5v | M extension: volumes | V-5: 5-minute direction with aggressive volumes on MNQ against a null with the same exposure | out of reach | data cost 630-1,265 USD (central ~950, 30-60× the cap); source: estimate from Databento quotes already in house, not from a price list (M3:71); power 62.1 % |
| M1-V5c | M extension: volumes | V-5: paying the costs | not examinable | power 0 % (RS:1032; FB) |
| M1-V15 | M extension: volumes | V-15 / V-30 / V-60: direction with volumes | not examinable | power 0.0-0.05 % (RS:1032; FB) |
| M1-VAL | M extension: volumes | V-alarm at 30 and 60 minutes (only at the moments of the when) | not examinable | power 0.0-0.05 % (FB) |
| M1-VG | M extension: volumes | V-day: imbalance of the day on the next day | not examinable | power 0.16 % (FB) |
| M1-MES | M extension: volumes | The same on MES | out of reach | data cost: same order of magnitude as M1-V5v, hundreds of USD against the 20 euro cap; tariff about 1.25 USD per million trades from quotes already in house (A_DATI_PREVENTIVO.md:56-62; MES 120.84 USD for 96.5 million trades in a year); internal estimate, not from a price list |
| M1-X | M extension: volumes | Unsigned volume in the when | tested | — |
| M2-G1 | M extension: days-months | G1: 12-month trend / price above the 10-month average, history from 1926 | not examinable | power 1.2 % (RS:1033; FB; REG:r7348) |
| M2-G2a | M extension: days-months | G2a: sectors 12-1 | not examinable | power 0.1 % (FB) |
| M2-G2b | M extension: days-months | G2b: strongest sectors | not examinable | power 1.3 % (FB) |
| M2-G2c | M extension: days-months | G2c: strongest countries | not examinable | power 0.4 % (FB) |
| M2-G34 | M extension: days-months | G3/G4: ADX, DMI and exit on trend exhaustion | not examinable | power 0.01 % (α) with the yardstick and without decay: effect nil in the US after the 1980s (B2_RICALCOLO.md:172-173, :246-247; C_POTENZA.md §3); OHLC data cost Norgate 148.50 USD/6 months, 270 USD/12 months (licence not read) |
| M2-ETF | M extension: days-months | Aggregate weekly ETF flows | not examinable | max power 37.6 % (M3P: flussi_etf_settimanali_ici; M3:82) |
| M3-NG | M full-size contracts | 30-minute breakout with volume filter on natural gas (full-size) | not examinable | power 2.07 % / 2.1 % (RS:1035; REG:r7355-7357) |
| M3-CL | M full-size contracts | EIA continuation of the first 15 minutes on crude oil (full-size) | not examinable | power 0.67 % / 0.7 % (RS:1035) |
| M3-NQ | M full-size contracts | Opening gap continued to the close on NQ (full-size) | not examinable | power 0.07 % / 0.14 % (RS:1035) |
| N-X1 | N other untested lines | Full order book (MBO, MBP-10) on MNQ, MES, MGC | out of reach | cost not given, reason: Databento's price page does not state the tariff per schema of GLBX.MDP3 (opened 26/11); only a real quote (get_cost, with the key) gives it; all that is known is that trades cost about 1.25 USD per million trades, and the full book has more records than trades; proximity to the servers and member tariffs are not a matter of price |
| N-X2 | N other untested lines | High frequency below the second (millisecond trades, latency) | out of reach | cost not given, reason: colocation and member tariffs have no public price list in the project files; the barrier is physical more than financial (250 ms snapshots and ~113 ms to Chicago against 42 µs; report section 11.7) |
| N-06 | N other untested lines | Post-earnings drift (PEAD) on stocks | not examinable | power 0.05 % (M3:81); data: Norgate Platinum 346.50 USD/6 months, Diamond 433.13 USD/6 months (URL P4 in M3) |
| N-08 | N other untested lines | Gold and stocks in opposite directions at moments of fear, the following week | not examinable | power 0.05 %, max 21.5 % (M3:83; M3P) |
| N-10 | N other untested lines | Quote imbalance with the when; spread alone as a rule; mean imbalance in the last 15 minutes on the Nasdaq | not examinable | power 0.0 % (×0.42 and without decay; gross 0.10 % / 3.2 %): literature accuracy 0.5035 at 5', 0.5018 at 15' against break-evens 0.545 and 0.529; C_POTENZA.md §3 |
| N-11a | N other untested lines | First level of the book on crypto | out of reach | cost 0 for the public Binance data, which cover only 6 months out of 28; for complete historical quotes no provider or price in the project files (M3:91) |
| N-11b | N other untested lines | Crypto flow variants (other coins, spot, resting orders, other horizons, opposite direction) | not examinable | power ≤ α (0.004 %) with the yardstick and without decay: same gross as G3 on less liquid coins, costs ≥; C_POTENZA.md §3 |
| N-12 | N other untested lines | Blockchain transaction data; crypto futures as a professional client | out of reach | cost not given, reason: no on-chain data provider or price list in the project files (M3:92); professional-client status is not a price |
| N-19 | N other untested lines | Agents trading on news | out of reach | cost not in money: it takes time and a forward register over years (5 rows proposed, never started); no data cost estimated in the files (M3:99) |
| N-20 | N other untested lines | 16 strategies of the 06/10 literature catalogue | not examinable | max power 1.27 % (×0.42) / 41.0 % (without decay) with the proposer; C3: 1.8 % with the proposer, 41.5 % (×0.42) with the validator, who counts 20 independent series; N in days 432+16; H3, H6 negative and L1 nil = α; detail per item in C_POTENZA.md §3; limits: capital and products |
| N-21 | N other untested lines | Bonds to stocks at months (T07) | not examinable | power 23-38 % (one country), 42-71 % (panel of 8-10 countries, not tradable) (M3:101) |
| N-22 | N other untested lines | VIX curve: short micro VIX in contango, hedged (T16) | not examinable | power 33 % (M3:102) |
| N-23 | N other untested lines | Currency carry on micro FX (T04) | not examinable | power 34-40 % (M3:103) |
| N-24 | N other untested lines | Option dealer hedging and leveraged ETFs at the close (T26) | out of reach | OPRA data cost (statistics): Standard 199 USD/month, Plus 1,500 USD/month on an annual contract, i.e. from about 2,400 to 18,000 USD a year (M3:104, sources P1-P2); no price in the files for the leveraged-ETF data |
| N-25 | N other untested lines | Oil to stocks (T08) | out of reach | cost not given, reason: not a matter of price; there is no verifiable source and no tradable index (discarded 14/11, M3:105) |
| N-27 | N other untested lines | Stages 7-10 of the chain (entry and exit, size, adaptivity, money judgement) | not examinable | max power 8 % (C8) with the yardstick; max 59.96 % without decay (via filter (b)); stages 7-9 = tests (a), (b), (c), (d) and E9, B8; C_POTENZA.md §3 |
| N-28 | N other untested lines | 2024-2025 exam for direction, amplitude, profit, costs, system | out of reach | what it would take: written authorisation; data cost 0 (in house) |
| N-29 | N other untested lines | Confirmation from 28/09/2025 (18 never-converted vendor files) and crypto from 2026-02-01 | out of reach | what it would take: the author's go-ahead and conversion; data cost 0 (on disk) |
| N-30 | N other untested lines | Institutional cost for the six families with positive gross; gross of the 11 without a number | out of reach | cost not given, reason: there is no price; an institutional cost book is measured only by an exchange member (M3:110) |
| N-31b | N other untested lines | 64 bitcoin cells on Binance bars (PIANO_Y phase 3, not run) | out of reach | what it would take: an accessible crypto broker (country check for Binance); data 0 |
| Q1 | Q questions of the mandate | Smart exits (dynamic stop, take profit, barrier exit) with a 50 % entry | not examinable | net power 0.0 % (decides); gross 4.1 % with the yardstick, 90.8 % without decay (validator 76-77 %, gap from Monte Carlo noise; only with the generous continuation); C_POTENZA.md §2(a) |
| Q2 | Q questions of the mandate | Filter on signal confidence (meta-labelling) on the simple rules | not examinable | power 0.68 % (MNQ, ×0.42); without decay 59.96 % (MNQ; validator 59.98 %, 61.4 % with the dispersion of the kept trades: on the threshold), 51.9 % (MES); the yardstick ×0.42 decides; threshold 60 %; C_POTENZA.md §2(b) |
| Q3 | Q questions of the mandate | Increasing exposure when volatility rises | not examinable | power ≤ α (0.01 %) in every scenario, with and without decay; C_POTENZA.md §2(c) |
| Q4 | Q questions of the mandate | Combination (average) of many simple rules | not examinable | power 0.11 % (MNQ, ×0.42); without decay 17.9 % (MES 10.8 %); gross 0.99 % / 43.1 %; C_POTENZA.md §2(d) |

<!-- MAP:END -->

### Appendix C. Conditions for reopening

The study is closed, and reopening needs a new datum or a documented change in costs.

The clause sealed on 26/11/2026 (sha256 starting with `73bc6759`, 16:28:43 UTC) before the last campaign of the extension, translated
from the Italian original, which prevails:

> If no rule passes blocks 3 and 4 of this delegation, the search for an edge is closed for all levels of capital up to 250 000
> francs and for all the data already in house. It reopens only with a new datum never used, or with a documented change of costs,
> and always with a single question and a sealed plan.

The clause sealed on 27/11/2026 (sha256 starting with `14498a4f`, 20:18:51 UTC) before the total closure:

> If no trial of this mandate passes its criterion, the study is closed for good for the means of a private individual, up to
> 250,000 francs, with the brokers available to a Swiss resident. It reopens only with new data or a documented change in costs.

In practice a reopening needs one of two things, and in both cases one question and a sealed plan. A *datum never used in the
project*: for example the trades with their aggressive side on the micro Nasdaq (630-1 265 dollars, to be bought only by an
explicit decision), the 2024-2025 exam data for a question other than the "when" (only with the author's written authorisation),
the confirmation data from 28/09/2025, or real option quotes. A *documented change of costs*: a change of the price lists, with
the official page and its date; more capital alone does not suffice, because a rule becomes profitable with the full-size contract
only if its gross lies in a band of a fraction of a basis point. The lines that a reopening would start from are, in order of
power, the 5-minute trade volumes (power 62.1 %, out of budget) and the lines in the 40-60 % band of the rule of 26/11, which
the author decides on; two of them (the signal-confidence filter and strategy C3 of the catalogue) were examined and left untested
by decision of 27/11 for the reasons in section 6.8.

Nothing in this article should be read as a basis for trading real money.
