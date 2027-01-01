# What was analysed, technique by technique

> Written on 2026-11-24 from the project's documents, after the report. It brings together numbers from the
> [report](../report/RESEARCH_REPORT.md) and from documents of the private archive, about forty, each cited where it is
> used; the numbers taken from private documents carry no label of the report. It puts in one place the analyses of the
> two phases, in the order in which they ran. Paths that start with a folder of this repository are links; the others
> (`gold_prediction/...`, `quadro_ricerca/...`, `pipeline_pulita/...`) point into the private archive, as in the
> campaign summaries of [`reports/`](../reports/README.md). The comparisons of section 3 are given in short in the
> report (section 2.3, addition of version 1.1).

## 1. The aim, and how capital entered it

The order below is the one in which the author describes the aim at the closure (24/11/2026); point 4 says how the plan
and the mandates wrote capital before that date.

1. **Find the technique that gives the best signal**: a model that says when the market is about to move, by how
   much, and which way.
2. **Monetise the signal**: turn it into a rule with entries, exits and sizes that leaves a net gain after the real
   costs of a retail client. In the staged pipeline no intermediate stage was rejected on money; the gain is judged
   only at the end, on the whole system (`pipeline_pulita/docs/PIANO_PROGETTO.md`, "Principio").
3. **On several markets**, not one: gold and bitcoin first, then Nasdaq-100 and S&P 500, then baskets of futures,
   crypto, options (section 7).
4. **Capital.** The plan and the mandates up to 17/11/2026 set the account of 10 000-15 000 Swiss francs as a
   condition (the plan: "the system must have a positive and stable net result after the real costs of a capital of
   10,000-15,000 francs", `pipeline_pulita/docs/PIANO_PROGETTO.md:183-186`; mandate of 7/11: "real constraint",
   `pipeline_pulita/docs/DELEGA_S05_GO_FINO_S10_20261107.md:54`; capital gates before any return on 15/11 and 17/11,
   `pipeline_pulita/docs/DELEGA_TENDENZA_PORTAFOGLIO_MICRO_20261115.md:15`,
   `pipeline_pulita/docs/archivio/DELEGA_1_ORIZZONTI_LUNGHI_20261117.md:38`). From 17/11 the mandates ask for capital
   to be reported apart, without it excluding anything
   (`pipeline_pulita/docs/archivio/DELEGA_2_CONTINUA_MATERIE_PRIME_20261117.md:14-19`;
   `pipeline_pulita/docs/DELEGA_INFORMAZIONI_NUOVE_20261119.md:48`). At the closure (24/11) the author specifies that
   the figure was an example of a realistic account, not a ceiling: the aim was to find the technique with the best
   signal and from there the capital it needs. Section 6 says what the documents measure with more capital.

## 2. Phase 1: the LSTM chain, step by step

Markets: micro gold (MGC, COMEX) and micro bitcoin (MBT, CME), one-minute bars downloaded from the broker (IBKR) and
stitched across contracts; an earlier system used spot gold from TwelveData, deprecated on 2026-08-03 because the feed
had zero volume and fabricated weekend bars (`gold_prediction/docs/M0_IBKR_VERDICT_20260726.md`,
`M1BIS_CORRECTION_20260726.md`). Code: [`phase1_lstm/`](../phase1_lstm/README.md).

**How the network was trained.** One run per month. Each run trained on a rolling window of 120 days (about four
months) of one-minute bars ending at the end of the previous month, about 117 000 bars, and was tested on the
following month ([`gold_train.py`](../phase1_lstm/gold_train.py), `training.fetch_days = 120`;
`gold_prediction/docs/PIPELINE.md:37-41`). No production model of this phase saw more than four months
(`gold_prediction/docs/VERDETTO_LSTM_STORIA_20260801.md:16-23`); a test with expanding windows of 465-800 days was cut
short and left the question "does more history help?" without an answer (same document, lines 25-34, 299-326).

| step | what it did | what was swept | what it showed | code and documents |
|---|---|---|---|---|
| 1 · data | one-minute bars, front contract by volume, back-adjusted at the rolls | nothing | the spot feed of the first system was not usable (see above); the code analysis of the future's data lists defects of its own (lines 257-300) | `gold_prediction/docs/architecture/ANALISI_CODICE/01_DATO.md` |
| 2 · inputs | 55 raw columns reduced to 34 by a fixed whitelist (`gold_prediction/docs/PIPELINE.md:48`; the code analysis counts 102 columns in the features file, and 33 distinct features among the 34, `01_DATO.md:170-171, 200-204`) | nothing: no feature sweep was found | the list was curated by hand | [`lstm_feature_whitelist.json`](../phase1_lstm/config/lstm_feature_whitelist.json) |
| 3 · labels | pivots (local minima and maxima) found by the detector on the native price with four windows (a smoothed price is computed but the detector does not use it, `02_LABEL.md:104, 118-151`); targets "pivot within N bars" and direction of the next pivot | **label sweep**: seven keys, 20 grid trials plus 280 Bayesian ones per month; never run on the 14 production runs of micro gold, whose labelling block was inherited from the spot runs and which did not even load the sweep picks (`02_LABEL.md:285-292, 598, 603`) | six dimensions of seven inert: the sweep never wrote the windows and the detector used only `min_diff_ratio` (`PIPELINE_AND_W_AUDIT.md:494-500`); from 0.010 to 0.002 of `min_diff_ratio` the pivots go from 220 to 4 988 (`gold_prediction/docs/PIPELINE.md:266-270`) | [`sweep_labels.py`](../phase1_lstm/algorithm/sweep/sweep_labels.py) · `.../ANALISI_CODICE/02_LABEL.md` |
| 4 · sweep before the network | short trainings to choose learning rate and one target parameter | **pre-LSTM sweep**: 24 of the 35 combinations of the grid, per run | 3 600 trial folders in all, with no null on the choice | [`sweep_lstm_pre_v3.py`](../phase1_lstm/algorithm/sweep/sweep_lstm_pre_v3.py) · `.../ANALISI_CODICE/03_MODELLO.md` |
| 5 · LSTM | multitask network with four heads (pivot quality, time to pivot, direction, pivot within N); later an ensemble of five seeds | see step 4 | probabilities not calibrated (section 3, point a); direction below chance (report, section 2.3) | [`algorithm/lstm/`](../phase1_lstm/algorithm/lstm) |
| 6 · sweeps after the network | filters on the signals: a rolling quantile gate ("P-ROLL", parameters keep and W), forbidden hours, exit parameters | **post-LSTM sweeps**: keep × W grid; hours with a walk-forward rule and a circular null; exit matrix of 2 400 combinations × 13 months | the keep/W grid was moved five times: 335 cells in 15 explorations, with no null on the winner | [`policy_sweep.py`](../phase1_lstm/scripts/policy_sweep.py) · `gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md` |
| 7 · GBM after the network | a gradient-boosting model on 41 market columns at the signal bar predicts whether the trade will be in the top decile of the month; a low probability shortens the time stop ("graded exit", X3) | 266 GBM variants; 27 + 18 + 18 cells (q, K) for the exit (`PIPELINE_AND_W_AUDIT.md:471-472`) | its value was the time stop, not the ranking (`VERBALE_TIMESTOP_20260819.md:20-24`); the sources do not agree on when it was active: the minutes of 19/08 switch it off for a single 60-bar time stop (`VERBALE_TIMESTOP_20260819.md:58-73`); the code analysis finds it off in the configurations of the 14 production runs while a verdict file adopts it (`.../ANALISI_CODICE/04_CATENA.md:486`); a withdrawn total was measured on a ledger that applied it while switched off (`gold_prediction/docs/ARCHITETTURA.md:783`); INVALID in the re-validation (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:265-273`) | [`freeze_x3_state.py`](../phase1_lstm/scripts/freeze_x3_state.py) · `gold_prediction/docs/VERBALE_TIMESTOP_20260819.md` |
| 8 · replay and certificate | replay of every month with a per-minute cost book, monthly certificate | nothing | **the look-ahead was here**: entry at the open of the bar whose close confirmed the signal | [`canonical_replay.py`](../phase1_lstm/algorithm/engine/canonical_replay.py) · [phase 1 README](../phase1_lstm/README.md) |

The audit of 8/09 counted 93 226 configurations tried in this phase, of which 89 291 in the labelling, 3 600 in the
hyper-parameters and 335 in keep/W: the three largest, and the three without a null on their own selection process
(`gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:43-44`).

**Other uses of a GBM in phase 1**, all on top of the network's signals:

| use | outcome | document |
|---|---|---|
| confidence model, probability that a trade wins (on micro gold six inputs, `gold_prediction/docs/archive/PIANO_SISTEMA_TOP.md:78`; the LSTM probability among the inputs, `VERDETTO_MIGLIORIE_20260729.md:281-285`) | accepted with an AUC of 0.554 measured at the entry bar, which holds one minute of the future; in the re-measurement the peek is worth +0.079 of AUC (0.600 against 0.522) and without it the model is inside the null in 6 months of 7; deprecated on 29/07 | `gold_prediction/docs/VERDETTO_MIGLIORIE_20260729.md:271-275` |
| direction model | "coin flip", AUC 0.53 (`gold_prediction/docs/archive/CLEANUP_DIRECTION_GBM.md:18`; the documents give 0.48 to 0.535, not reconciled, `gold_prediction/docs/archive/GBM_STATO_COMPLETO_20260721.md:76`); removed | `gold_prediction/docs/archive/CLEANUP_DIRECTION_GBM.md` |
| regime model by month | NO-GO | `gold_prediction/docs/GBM_REGIME_VERDICT.md` |
| position sizing (multipliers 0.5 / 1 / 1.5) | read inputs of a bar not yet closed; gain withdrawn; INVALID in the re-validation | `gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md` |
| selector, entry veto, trailing exit, extra inputs | none beat the simple gate or its null | `gold_prediction/docs/archive/GBM_TOP_ELITE_20260731.md` |
| position sizing on bitcoin | failure called "structural" | `gold_prediction/docs/DIAGNOSI_GBM_BTC_20260802.md` |

**SHAP in phase 1.** It was used on the GBMs, not on the network. On the top-decile model it showed "a detector of
the volatility regime, not of direction" (`gold_prediction/docs/archive/GBM_TOP_ELITE_20260731.md:28-36`). On the
confidence model the LSTM probability fell from first place to eighth once the inputs were read at the signal bar
instead of the entry bar (`gold_prediction/docs/VERDETTO_MIGLIORIE_20260729.md:281-285`). An ablation of the ranker
read the selectivity as coming from the market columns, not from the LSTM columns
(`gold_prediction/docs/ANALISI_SELETTIVITA_ELITE_20260721.md:100-105`); its totals were measured with the non-causal
entry at the open of the confirming bar and were withdrawn
(`gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:16-20, 51-55`).

**How phase 1 ended.** The certified gains were withdrawn after the look-ahead of 31/08; the chain was re-validated
technique by technique, 14 techniques: 0 confirmed, 9 falsified, 3 undecided, 2 invalid
([summary](../reports/2026-06_to_09/2026-09-08_lstm_chain_closure_and_revalidation.md); report, section 9).

## 3. The network against the trees on the "when"

The move from the LSTM to the GBM happened in September: the chain was already switched off by 14/09
(`gold_prediction/docs/audit/RIVALUTAZIONE_LSTM_GBM_LOGICA_LONG_20260914.md:7`) and a GBM was in use for daily direction
at the end of September (report, section 2.3). The two comparisons of 08-12/10 below (points a and b) were run to "decide whether to restore
the LSTM pipeline" (`gold_prediction`, branch `research/lstm_vs_gbm_20261008`, `docs/lstm_vs_gbm_20261008/DELEGA.md:6`),
and decided not to restore it. **On gold the GBM predicts when a large move comes better than the LSTM in every cell
measured, with the mean of the network's seeds; with the ensemble of the five seeds it is ahead or level.**

**a. The network of phase 1 as it was (frozen ensemble of five seeds) against a GBM retrained every month**, same
rows, test from 2025-07-01 to 2025-09-26, 17 516 common test rows on gold and 17 246 on bitcoin; sealed plan
`docs/lstm_vs_gbm_20261008/PREREG.md`, results in `LSTM_VS_GBM.md` (same branch and folder).

| target (AUC) | gold: LSTM | gold: GBM | difference [95 % interval] | bitcoin: LSTM | bitcoin: GBM |
|---|---|---|---|---|---|
| price touches a level within 60 minutes (reference cell) | 0.653 | 0.793 | −0.140 [−0.158; −0.119] | 0.656 | 0.739 |
| the network's own target: a pivot within 35 bars | 0.774 | 0.840 | −0.066 [−0.089; −0.042] | 0.772 | 0.810 |
| the network's own target: a pivot within 8 bars (network score composed from two heads, `PREREG.md:62`) | 0.813 | 0.865 | −0.052 [−0.074; −0.029] | 0.824 | 0.867 |

The network loses on all 18 targets and on both markets, with every interval below zero, also on the target it was
trained for. Its probabilities are far from calibrated (calibration error 0.47 on gold and 0.40 on bitcoin, against
0.01-0.04 for the GBM). A GBM trained only on the network's 120 days loses 0.01-0.07 of AUC against the same GBM
trained on three years (`LSTM_VS_GBM.md:80-81`): this is the only measurement of how much the long history counts.
Adding the network's out-of-sample predictions of 2020-2025 (from the run of point b) to the GBM never beat the GBM
alone: above it on 0 targets of 36, below on 1 (`LSTM_VS_GBM.md:114-121`).

**b. A network trained again from scratch against the GBM, with the same scheme for both** (same walk-forward, same
training years and targets, the training rows sampled differently; test 2020-2025 in six yearly steps; network chosen
by a sweep, five seeds); sealed plan `docs/quando_quanto_definitivo_20261008/PREREG.md` (`gold_prediction`, branch
`research/quando_quanto_definitivo_20261008`; years and rows: lines 56-71), verdict in
`quadro_ricerca/docs/CONFRONTO_GBM_LSTM.md` (12/10/2026). "When" = a move above the 90th percentile of the previous
60 days within 15, 60 or 240 minutes (AUC); "how much" = the range over the same horizons (R²).

| cell | GBM | LSTM (mean of seeds) | LSTM − GBM [95 % interval] |
|---|---|---|---|
| gold, when, 15 min | 0.851 | 0.840 | [−0.013; −0.010] |
| gold, when, 60 min | 0.834 | 0.818 | [−0.020; −0.013] |
| gold, when, 240 min | 0.778 | 0.764 | [−0.021; −0.006] |
| gold, how much, 15 min | 0.630 | 0.616 | [−0.016; −0.013] |
| gold, how much, 60 min | 0.598 | 0.588 | [−0.012; −0.007] |
| gold, how much, 240 min | 0.472 | 0.441 | [−0.039; −0.024] |
| bitcoin, when, 15 min | 0.796 | 0.793 | [−0.006; −0.001] |
| bitcoin, when, 60 min | 0.748 | 0.752 | [−0.001; +0.009] |
| bitcoin, when, 240 min | 0.662 | 0.685 | [+0.009; +0.037] |
| bitcoin, how much, 15 min | 0.452 | 0.461 | [+0.003; +0.015] |
| bitcoin, how much, 60 min | 0.530 | 0.521 | [−0.013; −0.007] |
| bitcoin, how much, 240 min | 0.447 | 0.455 | [+0.003; +0.014] |

On gold the GBM is ahead in 6 cells of 6 with the mean of the seeds; with the ensemble of the five seeds the 240-minute
"when" and the 60-minute "how much" cells are level (`CONFRONTO_GBM_LSTM.md:46-51`). On bitcoin the network is ahead
in 3 cells of 6, level in 1, behind in 2; in the 15-minute "how much" cell its advantage is almost all in 2020, and
from 2022 to 2025 the GBM is ahead. Retraining every month costs about 10 minutes of CPU for 45 cells with the GBM and
12-15 hours with the network.

**The inputs of the run of point b had three defects that use the future**: daylight saving time in a session column,
fabricated bars of ES and NQ in their old daily pause, and cross markets taken from filled minutes of a gap still open
(`gold_prediction`, branch `research/quando_quanto_definitivo_20261008`,
`docs/quando_quanto_definitivo_20261008/ERRATA_DOPO_LA_CORSA.md:16-41`;
`pipeline_pulita/docs/pipeline_pulita/ERRATA_CORSA_DEFINITIVA.md:118-127`). Only the GBM ALL on the 9 gold cells was measured:
each correction moves it by at most 0.0025 of AUC and 0.0041 of R² (`ERRATA_DOPO_LA_CORSA.md:119`); the rows that are
themselves filled minutes were not measured (lines 121-122); on bitcoin and on the network there is no measurement. The
GBM ALL of point a uses all the columns of the same table (`docs/lstm_vs_gbm_20261008/PREREG.md:43-47`).

**The verdict, as the document writes it.** By the rule written on 09/10, when the second trial had been read and 5
of the 45 cells of the third were known (`quadro_ricerca/docs/DIREZIONE.md:40-48, 97-105`), the LSTM is *not*
eliminated, for three reasons: the first trial (a review of 7/10) is not a comparison, with no GBM in the same test; no
target is common to the three trials; and in the third the network wins in three bitcoin cells. For the same three
cells the GBM alone is *not* adopted as a general rule (`CONFRONTO_GBM_LSTM.md:11-14, 73-90`). By market, a reading
chosen by the author on 12/10 after seeing the results and declared as such: on gold the GBM is adopted; bitcoin is
not relevant (the micro bitcoin future cannot be traded by a retail client of IB UK); the LSTM stays archived.

**c. Do the instants chosen by the network hold opportunities that the GBM misses?** (13-14/10,
[summary](../reports/2026-10_to_11/target_gbm_v2.md)). "Instants yes, opportunities no": 11 % to 60 % of the network's
top-decile instants are not in the GBM's top decile, but at equal hour and volatility they are worth no more (lift
0.85-1.08 on gold); of 342 rule trials, 2 remain above the gross expected at the same hours and volatility, both on
bitcoin and both below the round trip.

**What the comparison does not say.** In money nothing changes: in the run of point b no engine produced a net gain
with the interval above zero (0 rows of 405). On gold the GBM is the better and far cheaper detector of the "when";
neither detector, alone, is a system.

## 4. Phase 2: the trees, step by step

Markets: gold, S&P 500 and Nasdaq-100, studied on the full-size contracts (GC, ES, NQ) and costed on the micros (MGC,
MES, MNQ); crude oil, 10-year note, euro and CME bitcoin as cross markets. Data: Databento, CME one-minute bars from
2017-01-01. Code: [`pipeline/`](../pipeline/README.md).

**How the trees were trained.** Normal walk-forward training on the long history, not a short rolling window: in
stages 3-5 the test years are 2019 to 2023, each model is fitted on everything from 2017-01-01 to 25 December of the
year before, with an embargo of 7 days, once per year; the hyper-parameters are chosen on an internal validation year
([`config/s04_quando.json`](../pipeline/config/s04_quando.json), key `pieghe`). The detector of 14/10 used a monthly
test with a rolling three-year training window.

| step | what it did | what was swept | what it showed | documents |
|---|---|---|---|---|
| 1 · data | continuous series, rolls, gaps, quotes of the traded micro, cost per side | nothing | rebuilt from scratch, bit-identical | [`s01_dati`](../pipeline/s01_dati/README.md) |
| 2 · inputs | 93 causal columns: indicators, clock, calendar known in advance, CFTC positions, cross markets | **indicator audit**: 61 indicators reduce to 42 representatives | the indicators add +0.0017 to +0.0058 of AUC on validation | [`s02_ingressi`](../pipeline/s02_ingressi/README.md) · [audit](../reports/2026-10_to_11/indicator_audit_s1.md) |
| 3 · labels | what to predict. "When" (Q): does a move of at least k typical ranges arrive within h minutes. "How much" (M): the largest excursion in units of the typical range. "Which way" (V): which of two barriers is touched first; alternatives: return over volatility (RVF), triple barrier (TB) | **label sweep**: 243 configurations in the first round (168 re-read from an earlier race plus 75 new), then a re-measurement on 36 cells, then a fine sweep around the centres at three levels (39, 81, 205 cells) | 20 of 36 cells confirmed; for "when" and "how much" the gain over volatility and clock is +0.002 to +0.007 of AUC; for direction the gain is the whole information (+0.02 to +0.03). The centres were chosen by the author on years already seen (the remeasurement is confirmed only as a re-ordering on the same years); the "plateau" rule of the fine sweep, which keeps a centre unless a neighbour beats it in 4 folds of 5 on every market, kept all five, V and TB with a slope profile ("PENDIO"): when = Q at 30 minutes and 0.75 ranges, how much = M at 30 minutes, which way = V at 30 minutes and 1.00 range | [`s03_etichette`](../pipeline/s03_etichette/README.md) · [summary](../reports/2026-10_to_11/stage3_labels.md) |
| 4 · when | GBM on 59 columns of volatility, clock and calendar, calibrated | **model sweep**: 1, 16 or 86 cells (leaves, learning rate, trees, rows per leaf); within 0.002 of the best the simplest cell wins | AUC 0.864 / 0.853 / 0.839 (Nasdaq / S&P 500 / gold; the value of the model with the two partner columns made causal, equal to the third decimal to the frozen one, erratum 83). The 59 columns add about +0.013 over a base of 26; going to 101 columns adds +0.0012 to +0.0025, below the +0.015 written in advance. The 16-cell grid chose cells slightly worse than the simple one | [`s04_quando`](../pipeline/s04_quando/README.md) · [summary](../reports/2026-10_to_11/stage4_when.md) |
| 5 · how much and which way | a second GBM: regression for the size on three markets, three classes for the direction on Nasdaq and gold; four architectures compared (separate, cascade, stacking, three classes) | the same levels 1 / 16 / 86 | direction at 30 minutes confirmed in 3 cells of 7, AUC 0.53-0.56; the extended sweep equals the complete one in 5 cases of 5 | [`s05_quanto_verso`](../pipeline/s05_quanto_verso/README.md) · [summary](../reports/2026-10_to_11/stage5_quantity_direction.md) |
| 6 · selection | which trades to keep, at fixed thresholds | sealed grid, null with 1 999 draws | 0 admissible cells of 32: falsified | [summary](../reports/2026-10_to_11/stage6_selection.md) |
| 7-10 | entry and exit, size, adaptivity, judgement on money | — | never run | [closure](../reports/2026-10_to_11/goal_train_closure_change_of_ground.md) |

**SHAP in phase 2.** In the run of 08-12/10 (point b of section 3), among the first 15 columns volatility weighs 43 %,
the clock 30 %, the rest 27 % (`gold_prediction`, branch `research/quando_quanto_definitivo_20261008`,
`QUANDO_QUANTO_DEFINITIVO.md:3`). On the stage-3 "when" label, volatility, clock and calendar columns carry 0.69 of the
total, the 42 indicators 0.31; on the direction labels V and RVF the base columns carry only 0.29-0.36, on the triple
barrier TB on gold 0.57 (`pipeline_pulita/research/s03_etichette/SWEEP_ESITO.md:291-307`); in the stage-5 direction
model volatility, clock and calendar carry 0.61-0.79 ([summary](../reports/2026-10_to_11/stage5_quantity_direction.md)). In the stage-4 model the first columns are the
expected volatility at that time of day, the realised volatility at 30 and 120 minutes, the minutes since the open and
to the close (`pipeline_pulita/research/s04_quando/B3_validator/VERDICT.md:55`). This is what "the when is almost all
clock and volatility" means.

**Checks around every step**: sealed plan before the numbers; canaries with a known outcome (two label measurements
and one "when" plan were stopped by their canaries before real data was opened); nulls by shuffling with the selection
repeated inside every replica, and in stages 4 and 5 Bernoulli labels drawn from the base model
([stage 4](../reports/2026-10_to_11/stage4_when.md), [stage 5](../reports/2026-10_to_11/stage5_quantity_direction.md)); recomputation by a separate validator; regeneration from scratch, bit-identical (205
label files of 205) (report, section 6).

**The stage-4 model on the 2024-2025 exam period (24/11, after the closure).** The only trial that opened the exam
period: the stage-4 model, trained on 2017-2023 with its two partner-volatility columns made causal (erratum 83; one
model used on the exam, the 2024 fold trained twice and the first discarded before any exam read), measured on 2024-01-01 → 2025-09-26 against a time-of-day table (R1) and an hour-plus-volatility logistic rule
(R2), with a sealed plan, amendments sealed before the opening (erratum 84) and the validator's recomputation. The model
holds on new data on the Nasdaq and the S&P 500 (AUC 0.886 / 0.895; on gold 0.815, not decided) and beats R1 by
0.025-0.046 (H3 confirmed only on the Nasdaq), but beats R2 only by +0.0029 and +0.0046 on the Nasdaq and the S&P 500,
with the whole 95 % interval below the useful margin of 0.01 (H2 falsified); on gold +0.0135 (confirmed), but there the
AUC test does not pass the cumulative Holm correction. Outcome NEGATIVE, as written before the data; the strictest
sealed reading points to R2 on the Nasdaq and the S&P 500 (lower end of the 95 % interval of its AUC above 0.80), not on
gold, and no gain was measured. Full account, numbers and
limits (the exam period was not virgin; all agents on the fallback model): [report, section 8.9](../report/RESEARCH_REPORT.md)
([Italian original](../report/RAPPORTO_DI_RICERCA.md)).

## 5. From the signal to money

Each of these took the best signal available at the time and tried to turn it into a net gain.

| attempt | signal used | outcome | document |
|---|---|---|---|
| ten targets with a money test (13-14/10) | GBM on ten candidate labels, gold | no target promoted | [summary](../reports/2026-10_to_11/target_gbm_v2.md) |
| direction in the moments of the detector (14/10) | "when" detector plus direction | 0 of 192 at break-even | [summary](../reports/2026-10_to_11/direction_module.md) |
| break-even map by size of move (15/10) | direction by amplitude band | 0 of 200 | [summary](../reports/2026-10_to_11/break_even_map.md) |
| from the target to the system (24/10) | 168 targets on MNQ, MES, MGC | 0 of 168 | [summary](../reports/2026-10_to_11/target_to_system_night.md) |
| adaptive system (24-25/10) | retraining and adapting over time | on MNQ and MES none beats the shuffled adaptive system; on MGC no verdict | [summary](../reports/2026-10_to_11/adaptive_system.md) |
| selection, stage 6 (10-11/11) | "when" of stage 4 and direction of stage 5 | 0 of 32 | [summary](../reports/2026-10_to_11/stage6_selection.md) |
| from the "when" to the system at 60-240 minutes and at the close (12/11) | "when" with longer exits | no candidate on 506 trials | [summary](../reports/2026-10_to_11/milestone_when_to_system.md) |
| the "when" without a direction (13/11) | buy or sell movement with same-day options | closed, without an edge | [summary](../reports/2026-10_to_11/when_without_direction_options.md) |
| complete intraday system on MNQ (14/11) | the whole chain on one market, 2020-2023 | −28 029 USD net, p 0.81, power 8 % | [summary](../reports/2026-10_to_11/night_mnq_intraday_system.md) |

Most of them stop at the same point: the "when" is measured (AUC 0.84-0.86 on 2019-2023, almost all clock and volatility) but it is not a direction, and the direction that exists is
measured as an AUC of 0.53-0.56, a measure of ranking, while a round trip asks for a share of correct directions (the
tree models on intraday direction measured 49-52 % against 51-59 % needed; next section).

## 6. Three ideas that explain the result

*Updated in version 2.3.0 with the trials of December 2026
([appendix K](../report/DECEMBER_2026_TRIALS.md)).*

One person, with powerful computing tools and artificial-intelligence agents, looked for more than a year for a net gain
in micro futures with a small account. **The study found neither a steady gain nor a single automatic system that always
works.** Some rules gain in certain periods or on certain markets, but none passed every check: the "false breakout" rule
made +3.54 cents of an average day per trade on the 2017-2021 years it was built on (inflated) and −4.20 on years and
markets it had never seen; the
index rule made +13.1 bps per traded day on 2017-2021 (inflated) and −4.6 ± 6.5 on 2022-2025. The one certified rule, a
long position sized to a volatility target, is not an exception of that kind: it passes its criterion on the S&P 500 (at
the limit on gold) but earns less than simply staying long. The result does not say that it is impossible: many trials
had little power. It says that, in this case, computing power was not enough.

**What was measured**

1. **The shorter the horizon, the larger the share of correct directions needed to pay the costs** (first idea below): no
   model measured here reached it.
2. **Capital limits what can be done, but does not create the advantage** (second idea below): with larger contracts a
   round trip costs less in proportion and one can diversify, but none of the rules tried becomes good only by adding
   capital. More contracts multiply the same loss.
3. **An advantage may not last** (third idea below): the carry on 49 futures had a net Sharpe of 0.81 in 1990-2009 and of
   0.14 in 2022-2025. The second reading had little power and a wide interval (−0.93 to 1.20): it does not prove that the
   advantage is gone.
4. **Putting several confirmations together did not show a gain**; the question is not decided. A mix of six signals on 11
   markets, 1 130 trades in 2017-2021: −1.1 ± 4.2 cents of the average daily move. Outcome "not decided": the trial saw a
   realistic advantage 34 times out of 100. Volume and trend as confirmations of four rules: improvement not
   distinguishable from zero.
5. **We could predict when, not where.** A large move can be partly recognised in advance; we did not manage to predict its
   direction well enough to pay the costs, and on the Nasdaq within an hour the question stays open. On files never opened
   before (28/9/2025 - 16/10/2026) a simple hour-plus-volatility rule was confirmed on 4 of 7 markets, with a probability
   too high by 3 to 16 points and nothing about gain.

**What the literature says.** On 97 published stock-return predictors, returns are 26 % lower out of sample and 58 %
lower after publication (McLean and Pontiff, 2016). Almost all this evidence is on stocks.

**Hypotheses, not shown by this study**

- **Rotation.** Techniques might work for periods: whoever finds an inefficiency consumes it and others open. A good
  period followed by a bad one is also seen by pure chance: alone it does not prove rotation, which was not tested in this study on futures.
- **A noisy system with many factors.** Rules may change over time. "Chaotic" has a precise technical meaning that was
  not measured.

### The shorter the horizon, the more the costs eat

A round trip costs a fixed amount; the move available to pay for it shrinks with the horizon. The share of correct
directions needed just to break even is 1/2 + cost / (2 × average move):

| market (costs of the micro) | 15 min | 30 min | 240 min | one decision per session |
|---|---|---|---|---|
| Nasdaq-100 | 52.9 % | 52.1 % | 50.8 % | 50.6 % |
| S&P 500 | 55.1 % | 53.8 % | 51.5 % | 51.0 % |
| gold | 58.7 % | 56.4 % | 52.5 % | — |

The 15, 30 and 240-minute thresholds are not for an average moment: for the Nasdaq and the S&P 500 they are measured in
the tenth of the moments that the detector rated as the most moving, for gold on the signals of one tested system. The
last column uses one decision in every session.

The models measured 49-52 % (report, section 5b; figure
[`pareggio_per_orizzonte_en.png`](../report/figure/pareggio_per_orizzonte_en.png)). Very short horizons are therefore
closed to anyone who does not have favourable costs, and a retail client has the opposite: the non-member exchange fee
(about four times the member fee on micro index futures), the first commission tier, snapshots every 250 ms and about
113 ms of round trip to Chicago, against direct links of 42 microseconds and latency races of 5-10 microseconds,
measured on FTSE 100 stocks (report, section 11.7). The high-frequency programme on gold found 0 of 96
([summary](../reports/2026-10_to_11/high_frequency.md)).

### Capital limits what can be run, and it stopped or narrowed some lines

No row of appendix G of the report (64 rows) has an edge. Capital decides which rules can be *run*, and it also acted
on the research: one line of work stopped on capital before any return was read, for the long horizons capital took
out silver, and capital is among the reasons why 16 families of the literature catalogue were excluded without a trial
(report, sections 8.4 and 8.8). The table gives each capital as the documents measure it, in its own currency.

| line of work | capital, as the documents measure it | and the signal? |
|---|---|---|
| intraday on one micro | one contract: about 6 000 CHF for MES, 9 000 for MGC, 11 000 for MNQ | direction 49-52 %: more contracts multiply the same loss |
| full-size contracts (GC, ES, NQ) | 62 000-114 000 CHF for one contract, about ten times the micro; the extension of 26/11 recomputes about 62 000 (ES), 88 000 (GC) and 115 000 (NQ) | not measured better than on the micro; in the scenario of 26/11 with full-size costs no rule that had passed its own criterion, and the three best candidates had power of 0.07-2.1 % (report, sections 8.10 and 8.11) |
| carry on 49 futures | at 10 000 USD, 2-4 instruments in 2 classes ("another rule"); at least 100 000 USD for a government-bond future to fit | net Sharpe 0.81 on 1990-2009, then 0.14 and three criteria failed on 2022-2025 |
| trend on a portfolio of micros | at 15 000 CHF, 2 asset classes of the 3 needed: stopped at the capital gate; 3 classes from 30 000-40 000 CHF | with an expected Sharpe of 0.25, power never reaches 60 % up to 1 000 000 CHF |
| horizons of days | at 15 000 CHF no micro on gold, S&P, Nasdaq, oil or silver can be held; silver about 70 000 USD | stopped on power |
| the certified slow system (long with a volatility target) | at 25 000 USD, 8.1 % of months with no MES contract; none from 50 000 USD | passes its criterion but earns less than staying long: market exposure, not an edge |
| complete intraday system on MNQ | the largest drawdown, 29 137 USD with one micro per strategy, exceeds an account of 10 000-15 000 CHF | −28 029 USD net |

Why capital limits so much: a micro costs more than the full-size contract in proportion to its value; contracts
cannot be split, so a small account cannot size positions finely or hold enough markets to diversify; and the margin
of one full-size Nasdaq contract is ten times that of a micro. The capital is measured for the whole family in only 7
rows of the 64 (report, section 8.8).

### An effect changes once it is known

A rule found in historical data tends to weaken afterwards, for two reasons that add up. Part of it was never there:
it was selected among many trials (the study counts its own: 7 394 rows, and 93 226 configurations in phase 1 alone).
The rest is traded away by those who read about it. On 97 published stock-return predictors, returns are 26 % lower
out of sample and 58 % lower after publication (McLean and Pontiff, 2016); the drift before Federal Reserve
announcements largely disappeared after 2015 (Kurov, Wolfe and Gilbert, 2021). Almost all this evidence is on stocks;
none of the sources consulted measures the decay of intraday timing rules on futures (report, section 4.2;
[verified references](../report/VERIFIED_REFERENCES.md)). This is why the project came to seal its plans before the
numbers, to judge each p-value against all the trials already made on the same underlying, and to not call a result on
data already read a confirmation; these rules came in stages and did not cover every campaign. Of the 112 campaigns
registered by 14/11, 88 had a plan sealed before the numbers (report, section 3.2); the cumulative correction per
underlying is a gate only from 11/11 (report, section 10.2); the stage-3 remeasurement was confirmed only as a
re-ordering on years already seen, after a plan amended once the data were open (ERRATA 48,
[summary](../reports/2026-10_to_11/stage3_labels.md)); and the run of comparison b in section 3 stayed outside the
ledger (report, section 10.4).

## 7. Markets covered

| phase | markets | document |
|---|---|---|
| LSTM chain | micro gold, micro bitcoin; transfer of the gold model to S&P and Nasdaq micros | [summary](../reports/2026-06_to_09/2026-09-11_m2_h_transfer_gold_model_to_mes_mnq.md) |
| staged pipeline | gold, S&P 500, Nasdaq-100, with oil, 10-year note, euro and bitcoin as cross markets | [`pipeline/`](../pipeline/README.md) |
| wide campaigns | 49 futures in six classes; commodities; crypto on exchanges; options on gold and on indices; stock and bond ETFs | [campaign table](../ledger/campaign_summary.md) |

The ledger counts 2 363 trials on the gold perimeter, 1 362 on the Nasdaq and 1 021 on the S&P 500 in the cumulative N,
the exam trial of 24/11, phase 0 of Project 2 (25/11), the extension of 26/11 and the total closure of 27/11 included ([`ledger/`](../ledger/README.md)).
