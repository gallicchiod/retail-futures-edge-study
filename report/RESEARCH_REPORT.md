# Is there a net edge for a retail trader in micro futures? A study with sealed plans, 2025-2026

*Version 2.3.0 of 1/1/2027: adds appendix K (trials of December 2026, `report/DECEMBER_2026_TRIALS.md`), a paragraph at the end of the Summary and one at the end of section 13, section 10.8 (what the negative covers), section 4.6 (literature update), a paragraph on the E-nano contracts (section 8.11), the re-read regulatory fee (section 5.3) and errata 92-102; errata 95-99 correct some counts and the verdict on the overnight drift, errata 100-102 qualify three statements. Version 2.2.1 of 9/12/2026, released with 2.3.0: adds only appendix J, in a separate file (`report/NULL_DISTRIBUTION_CONTROLS.md`). Version 2.2.0 of 8/12/2026: adds only appendix I, in a separate file (`report/HIGH_FREQUENCY_EXTENSION.md`); text and numbers of sections 1-13 and appendices A-H stay those of 2.1.3 (the ledger too, 7 394 rows: the 65 of the extension are in a separate file). Version 2.1.3 of 28/11/2026 (author's statement without the sentence on the price lists; no number changed), 2.1.2 of 28/11/2026 (author's statement in section 10.5, section 9.3 completed; no number changed), 2.1.1 of 28/11/2026 (title without "pre-registered"; no number changed), 2.1.0 of 27/11/2026 (no number changed; corrections after the referee review of the preprint: fingerprints of the public ledger and of the public cost file, the recount code moved to `ledger/recount.py`, the row N-20 of the coverage map aligned with its source, the count of closures in section 12.2), 2.0.0 of 27/11/2026, complete (adds the total closure: sections 8.12 and 8.13, appendix H, new rows in the coverage map of section 8.1 and in appendix D, erratum 88; no earlier number changed), 1.3.1 of 27/11/2026, final (adds to section 8.10 a reading of the 7 rows with the lower bound above zero, the extra power check among the declared deviations, and erratum 87; no number changed), 1.3.0 of 26/11/2026 (adds the extension of 26/11: sections 8.10 and 8.11, new rows in the coverage map of section 8.1 and in appendix D; ledger counts updated with the 36 rows of 25-26/11; no earlier result changed), 1.2.1 of 26/11/2026 (wording after the final review; three costs written as an order of magnitude; no result changed), 1.2 of 25/11/2026 (1.1 of 24/11/2026, 1.0 of 22/11/2026), study closed; what changes in 1.1 is in errata 82-84, and 1.1 adds the exam trial of the "when" on 2024-2025 (section 8.9); 1.2 changes no number: it completes the errata as one list 1-85 and adds the list of price-list sources (`docs/PRICE_LIST_SOURCES.md`). English translation of the Italian original, [`RAPPORTO_DI_RICERCA.md`](RAPPORTO_DI_RICERCA.md) ("Esiste un guadagno netto per un privato sui future micro? Uno studio con piani sigillati, 2025-2026"); where the two differ, the Italian text prevails. The ledger counts 7 394 trial rows [N1].*

**Author:** Dennis Gallicchio

> **How to read the labels.**
> Every number that comes from a result of the project carries a label in square brackets, for example [N12]. The
> companion file, kept separately and not published, says for each label what the number is, which private file it comes from (with the
> row or the key) and which command recomputes it. A number without a label is not a result of the project: it is a
> calendar date, a definition or a parameter chosen beforehand. At version 2.1.2 no "[TO BE VERIFIED]" marker remains
> in the text: where a source were missing or not reread, the text would write it so.
> Only some of the labels can be recomputed from this repository: those on the ledger counts, listed with the command
> in appendix E. All the others point to files in the private archive, and an outside reader cannot check them
> (section 10.6).
> The [C] labels (costs) belong to section 5b and have their own list in the companion file. The numbers from works in
> the literature (sections 4 and 11) have no labels: they are cited by author and year, and the sentence of the source
> that supports them is transcribed in `VERIFIED_REFERENCES.md`; where the source was read only in paraphrase, the
> text says so.

---

## 1. Summary

This study describes research carried out up to November 2026 (on the start date see section 2.4) on a practical
question: can a retail trader with a
small account, around 10 000-15 000 Swiss francs, paying the real costs of a retail broker, find a systematic rule on
futures that earns after costs in a stable way, and that holds up when it is verified on data not used to choose it
[N35]? The plan and the mandates up to 17/11/2026 set the account of 10 000-15 000 francs as a condition; from 17/11
the mandates ask for capital to be reported apart, without it excluding anything. In version 1.1 of this study (24/11;
the research closed on 20/11, version 1.0 is of 22/11) the author specifies that the figure was an example of a realistic account, not a ceiling: the aim was to find the technique with
the best signal and from there the capital it needs (sections 3.1 and 8.8; erratum 82). The main markets were the micro futures on the Nasdaq 100, the S&P 500 and gold, studied on the corresponding
full-size contracts; in the course of the work the question widened to other futures, to crypto, to options and to
information other than price.

The answer, within the scope of the project, is that **no net advantage was found**. The ledger of the trials counts
7 394 rows in 133 campaigns, 4 117 of them with a p-value, dated from 29/08/2026 to 27/11/2026 [N1] [N2]. The 112
campaigns registered up to 14/11 group into 47 families (a family brings together the rows of one line of work, as the
table of gross returns of 19/11 groups them) [C239] and into the 12 chapters of the coverage map (section 8.1). No
directional rule passed both the exploration and a confirmation (the overnight drift on SPY and QQQ passed the exploration
in 3 variants of 11 and was never confirmed, erratum 99); some measurements of direction were confirmed as
information, but did not pay the costs (section 8.7). After the correction for all the trials already run on the same
three main underlyings (Holm over the cumulative ledger) 22 rows pass, all of them measurements of volatility or of the
moment when a move arrives, 8 of which are the exam trial of 24/11 (4 confirmed, 2 refuted, 2 INCONCLUSIVE) [N7] [N179];
but the number says little on its own: only 25
rows out of 4 117 have a p below 10⁻⁴ [N124], and in 44 of the 47 campaigns with a p the smallest p stays above the
cumulative threshold, often because of the
floor that the number of replicas of the null hypotheses puts on the p (section 6.5) [N126]. Among the direction trials
with 49 999 replicas the smallest p is 0.0052 [N127]. The last trial of a complete intraday system, on the micro Nasdaq
between 2020 and 2023, lost 28 029 dollars net, with p 0.81 and a power of 8 % against the effect sought: the verdict is
"not detected", not "absent" (section 8.6) [N3]. The only rule certified by the project, a long position with risk
scaled to volatility, passes its criterion on the S&P 500 and just touches it on gold, but earns less than simply
staying long all the time and is not an edge over the market [N5] [N6]. After the closure of the research (20/11), on
24/11, the "when" model
was tested once on the 2024-2025 exam period, kept closed by the pipeline until then. On the Nasdaq and the S&P 500 it holds on new
data (AUC 0.886 and 0.895; the AUC is the probability that the model gives a higher score to a moment with the move
than to one without: 0.5 is chance, 1 is perfect), on gold (0.815) the trial does not decide; but on the Nasdaq and the
S&P 500 it beats a simple hour-plus-volatility rule by less than the useful margin, and the outcome of the trial is
negative, as written before the data. The exam period had already been touched by nearby trials: the positive verdicts
remain research hypotheses (section 8.9) [N178] [N182]. An extension of 26/11 (trade volumes on the micro Nasdaq,
direction at days to months on a century of sector data, a final coverage pass, and a last campaign on full-size
contracts with capital up to 250 000 francs) ran no trial: almost every question was closed for power below 60 %; the
direction from 5-minute volumes reached 62 % but its data cost 30-60 times the budget, so it was closed for budget; for
ADX, DMI and the ETF flows the power could not be computed; and the closure clause sealed beforehand triggered
(sections 8.10 and 8.11) [N202] [N203]. The total closure of 27/11 (comparison of brokers, options with real prices, coverage map at 100 %) ran no trial and bought no data: with the cheapest broker nothing changes; the options have a power below 0.1 % (the rule asks for 40 % before buying); of the 112 lines of the map 54 are proved, 40 not examinable and 18 out of reach, none without a state; the clause sealed beforehand triggers, and section 8.13 says what we know, what we do not and what cannot be known with these means (sections 8.12 and 8.13) [N206] [N210].

The project leaves three things that may be of use to others: a ledger of the trials, including the failures and the
cells declared and never run, with its declared gaps (section 10.4); a method (plans sealed before the numbers, checks
with a known outcome, look-ahead checks also on entry and exit prices, cumulative correction for multiple trials,
minimum power, internal recomputation with separate code); and a list of errors. At 21/11/2026 the private list has 81
numbered entries [N10], and the public errata (`errata/ERRATA.md`, in English and in Italian) report all of them, plus
entries 82-84 of version 1.1 and entry 85, which concerns only the follow-up project (Project 2) and changes no number
printed in this report (the rows of the M59 sweep in the public ledger are computed with the frozen columns, entry 83), and entries 86 and 87 of the extension (section 8.10) and entry 88 of the total closure (section 8.12), which change no published
number; in
the agents' error log, kept from 16 to 18/09 with an organisation of roles earlier than the one described here, 55
rows out of 65 name the validation agent as the discoverer [N134]. The most instructive case is from 31/08/2026: a
result certified internally as a gain was produced by an entry price taken 59 seconds before the information that
chose it existed [N100].

The study does not show that an edge does not exist: it says that with these data, these costs, this capital and these
means it was not found, and it says what was not tried, as far as it was written down (section 10.8).

**Added in version 2.3.0.** After the closure, in December 2026, further trials were run on
micro futures (appendix K; largely on years already read, erratum 92). The conclusion stands: **the study found neither a steady
gain nor a single automatic system that always works.** None of the December rules passed every check. The simple "when"
rule was confirmed on files never opened before on 4 markets of 7, but it says only that a large move is more likely, not how large it
will be nor which way (it comes in 22-45 % of cases), and its probability is too high by 3 to 16 points.

---

## 2. Introduction

This work was carried out by a single person, a firmware engineer, part-time, up to November 2026; the first trace
kept is a commit of 16/03/2025 that captures a project already in existence (section 2.4). At first development was assisted by GitHub Copilot. Later it moved to Claude, with a multi-agent
organisation with separate roles, as these tools changed during the project.

### 2.1 The starting question and how it widened

The starting question was narrow: build an automatic trading system on the micro gold future, on one-minute bars, that
would predict when a large move would come and in which direction, and that would earn after costs. The first
architecture, described in section 9, was a recurrent neural network (LSTM, *long short-term memory*) on 34
hand-built input columns [N13], followed by a chain of filters and a tree model for the exit, judged by a historical
simulator with costs.

The question widened for three reasons. The first is an error: on 31/08/2026 it was discovered that the simulator was
buying at a price that did not yet exist at the moment of the decision, and that the measured gain came from there
(section 9). From that day the question was no longer "how much does this system earn", but "is there anything that
earns when it is measured honestly". The second is the method: when the trials became hundreds, and then thousands, it
became necessary to count them all and to correct every result for the number of attempts already made, and this made
every following step stricter. The third is the series of negative results: each time a road closed, the neighbouring
question opened (other horizons, other markets, other information, other instruments such as options), until the
author set down in writing, before the last trials, a closing rule (section 8).

Besides the results, the work therefore contains: a staged pipeline that goes from raw data to the judgment in money; a
system of software agents with separate roles that write the plans, execute the runs, recompute the numbers and reread
finished work; a ledger of the trials; a list of errors; and a map of what was tried and of what was
not.

### 2.2 The system in one diagram

The diagram below shows the system as it was built in the final phase, the "clean pipeline" called *goal_train* in the
documents. Each block is a stage; on the right are the three services that touch every stage: costs, validation and the
ledger. Stages 7 to 10 were designed but never run, because the chain stopped at stage 6 (section 8.2) [N30] [N31].

```mermaid
flowchart TB
    subgraph PIPE["Staged pipeline (goal_train)"]
        direction TB
        S1["1 · Data<br/>1-minute bars, continuous series<br/>adjusted at contract rolls, checks"]
        S2["2 · Inputs<br/>causal technical indicators<br/>with a fixed schema"]
        S3["3 · Labels<br/>what to predict: when,<br/>how much, which way"]
        S4["4 · When<br/>GBM model: is a large<br/>move coming?"]
        S5["5 · How much and which way<br/>GBM models: how large<br/>and in which direction"]
        S6["6 · Selection<br/>which trades to keep"]
        S7["7 · Entry and exit<br/>(never run)"]
        S8["8 · Position size<br/>(never run)"]
        S9["9 · Adaptivity<br/>retraining over time<br/>(never run)"]
        S10["10 · Judgment<br/>money on the whole system,<br/>then exam on closed data<br/>(never run)"]
        S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S8 --> S9 --> S10
    end
    COSTI["Costs<br/>a single file from the official price lists<br/>automatic check at the start of every run"]
    VAL["Validation<br/>sealed plan · canaries ·<br/>recomputation with separate code · verdict"]
    REG["Ledger of the trials<br/>one row per trial ·<br/>cumulative correction (Holm)"]
    COSTI -.-> S1
    COSTI -.-> S6
    COSTI -.-> S10
    S3 -.-> VAL
    S4 -.-> VAL
    S5 -.-> VAL
    S6 -.-> VAL
    VAL --> REG
```

The series of the full-size contracts (gold GC, S&P 500 ES, Nasdaq 100 NQ) are used to study the market; every trade
is costed on the corresponding micro (MGC, MES, MNQ), which follows the same underlying with a smaller multiplier and is
the contract that a retail trader with this capital can trade. Stage 2 produces 93 causal columns, that is, computed
only with data available at the instant of the decision [N42]. The principle of the plan was that no intermediate stage
would be rejected on money: the gain is judged only at the end, on the whole system [N29].

### 2.3 From the LSTM to the GBM

A **GBM** (*gradient boosting machine*) is a model made of many small decision trees, built one after the other: each
tree corrects the errors left by the previous ones. It works on tables of precomputed columns (one indicator per
column, one row per instant) and not on raw sequences; it is fast to train, behaves well with a few thousand useful
cases, and can be interrogated: with SHAP measures (*SHapley Additive exPlanations*) one sees which columns weigh most
in each prediction. An LSTM network, by contrast, reads the sequence of bars and learns its own representations by
itself; it is more flexible, but it needs more data, is more expensive and harder to check.

In the project the LSTM was the core of the first phase, until the end of August 2026. After the case of 31/08 the
chain was re-validated in full, technique by technique: 14 techniques, 0 confirmed, 9 refuted, 3 undecided, 2 invalid
[N15]. The direction predicted by the network sat slightly and systematically below chance (area under the curve, AUC,
between 0.490 and 0.494 on about 2.3 million bars; below 0.50 in 66 market-months out of 70), and its ability to
anticipate the "energy" of the move was volatility already known [N16] [N143]. A direct comparison on 14/10 between the
instants chosen by the network and those chosen by a tree model found 12 trials out of 342 with the 95 % interval of
the gross gain above zero; almost all of them vanish against the gross expected at the same hours and volatility, and 2
remain, on bitcoin, where by chance about 1-2 out of 54 were expected. On gold the maximum gross of the instants chosen
by the network alone was +0.75 basis points (bps: hundredths of a percentage point of the contract value) against a
cost of about 2 [N17].

**Addition of version 1.1 (erratum 82).** The move from the LSTM to the GBM dates from September: the chain was already
switched off on 14/09 and the GBM was in use at the end of September (next paragraph). Two direct comparisons on the
"when" of 08-12/10, which version 1.0 did not report, then decided not to restore the chain. Their numbers are an
exception to the label rule: they carry no label, they come from the documents named, in the private archive, and are
given in full in [`docs/ANALYSES.md`](../docs/ANALYSES.md), section 3. In the first (08/10, sealed plan) the network of the
first phase, as it was, loses against a GBM retrained every month on all 18 targets and on both markets, with every 95 %
interval below zero, also on its own native target (a pivot within 35 bars, gold: AUC 0.774 against 0.840); a GBM
trained only on the network's 120 days loses from 0.01 to 0.07 of AUC against the same GBM trained on three years, and
this is the only measurement of how much history counts; adding the network's predictions to those of the GBM never
beats the GBM alone (0 targets out of 36) (`gold_prediction`, `docs/lstm_vs_gbm_20261008/LSTM_VS_GBM.md`). In the second
(run of 08-12/10) a network trained from scratch with the same scheme as the GBM, on the same training years and the
same targets (with training rows sampled differently), tested on 2020-2025, is below the GBM in 6 cells out of 6 on gold
with the mean of the seeds (on the "when": AUC 0.840 against 0.851 at 15 minutes, 0.818 against 0.834 at 60, 0.764
against 0.778 at 240), while with the ensemble of the five seeds two gold cells are level; on bitcoin it is above in 3
cells out of 6, level in 1, below in 2 (`quadro_ricerca/docs/CONFRONTO_GBM_LSTM.md`). By the rule written on 09/10,
before the end of the third trial, the network is not eliminated for three reasons: the first trial (a review of 7/10)
is not a comparison, no target is common to the three trials, and in the three bitcoin cells the network is ahead; for the same
three cells the GBM is not adopted as a general rule. On 12/10, after seeing the results, the author read the outcome by
market, and the document declares it as a reading after the fact: on gold the GBM is adopted, the network stays
archived. On gold, therefore, the trees do not capture the "when" "as well" as the network: they capture it better or
equally, and retraining them costs about 10 minutes of computation a month against 12-15 hours. The inputs of the
definitive run had three defects that use the future (daylight saving time in a session column, fabricated bars of ES
and NQ, cross markets taken from filled minutes of a gap still open: `gold_prediction`,
`docs/quando_quanto_definitivo_20261008/ERRATA_DOPO_LA_CORSA.md`;
`pipeline_pulita/docs/pipeline_pulita/ERRATA_CORSA_DEFINITIVA.md`); on gold the GBM ALL moves by at most 0.0025 of AUC
and 0.0041 of R², the rows on filled minutes are not measured, and on bitcoin and on the network there is no
measurement. In money nothing changes: in that run no engine gave a net gain with the interval above zero (0 rows out
of 405).

The move to the GBM therefore came from an observation more than from a preference: if the useful information was
mostly volatility and clock, a simpler, cheaper and more readable tabular model could capture it, and made it possible
to measure precisely how much each group of columns added. The GBM was used for daily direction on crypto and
on gold (end of September), for the detector of the "when" and of the "how much" (14/10), for the contests between
labels (October) and, inside the clean pipeline, for the "when" model of stage 4 and for the direction and amplitude
models of stage 5. The "when" model of stage 4 is a GBM on 59 columns of volatility, clock and calendar [N14].

### 2.4 The milestones

The table summarises the chronology. The dates are those of the documents and of the verdicts; the start date of the
work is uncertain, because the sources disagree: the first commit of the main private repository is from
08/12/2025, while the ledger of the trials begins on 29/08/2026 [N133] [N2]; an older repository, kept as a copy, has
its first commit on 16/03/2025 [N157].

| when (2026, unless stated) | milestone | what changed |
|---|---|---|
| 16/03/2025 [N157] | first trace kept: a commit that captures a project already in existence | system on gold, development assisted by GitHub Copilot (sections 2 and 2.1; not covered by the label) |
| July-August | LSTM chain on micro gold and micro bitcoin; first written verdicts kept from 12/07 [N18] | results certified internally as positive, then withdrawn |
| 31/08 | discovery of the look-ahead on the entry price [N19] | the causality rule extended to execution is born (section 9) |
| 05/09 | live system (on a paper account) switched off [N20] | no live process after this date |
| 08/09 | adversarial check of the chain as it was then; certificates withdrawn and marked, not deleted [N21] | four integrity gates before any count |
| 10-11/09 | three-role system: who proposes, who executes, who validates [N22] | sealed plans, minimum power, four possible verdicts |
| 13/09 | certification of the slow "long per underlying" system [N23] | the only certified rule of the project (section 8.3) |
| 19/09 | layered governance: production code does not import research code [N24] | boundaries measured by a test |
| end of September-6/10 | broad campaigns: more markets, crypto, classic rules; first closure of the research on 05-06/10 [N25] | ledger still scattered over several files |
| 09/10 | official broker and exchange costs in a single file, with an automatic check [N26] | every run with costs stops if the check fails |
| 11-13/10 | start of the clean pipeline: data, inputs, prices and costs rewritten from scratch [N27] | list of errors numbered from 11/10 |
| 16/10 | the single ledger of the trials is born with 2 943 reconstructed rows [N28] | cumulative correction on the same underlyings |
| 25/10 | 10-stage plan of the goal_train pipeline [N29] | a fixed cycle per stage: research, measurement, report, integration, recomputation |
| 26/10-11/11 | stages 0-6: bit-identical reproduction, labels, when, direction, selection [N30] | stage 6 is refuted on 11/11 |
| 12-13/11 | from the "when" to the system; the "when" without direction with options [N31] | no candidate; staged line closed by the author on 13/11 |
| 14-15/11 | complete system on MNQ; trend on micro futures; order-flow pilot [N32] | no; capital gate not passed; pilot not sealed |
| 16-18/11 | second declared closure and preparation of the publication [N118] | English paper, later superseded by this report |
| 17-19/11 | long horizons; market families; "last doubts" with a closing rule written beforehand [N33] | the closing rule triggers on 19/11 |
| 19-20/11 | information other than price (CFTC positions, calendars, curves) [N34] | no trial with sufficient power; research closed on 20/11 |
| 24/11 | exam trial of the "when" on 2024-2025, authorised by the author after the closure [N169] | on the Nasdaq and the S&P 500 the model holds on new data, but beats the hour-plus-volatility rule by less than the useful margin; on gold the trial does not decide (section 8.9) |
| 26/11 | extension: trade volumes, direction at days to months, coverage pass, last campaign on full-size contracts and capital [N194] | no trial run: closed for power below 60 %, for the data budget (5-minute volumes) or because the power could not be computed; the closure clause triggers (sections 8.10 and 8.11) |
| 27/11 | total closure: comparison of brokers, options with real prices, coverage map of 112 lines [N206] | no trial run, no data bought (0 euros): with the cheapest broker nothing changes, the options have power below 0.1 %, 54 lines proved, 40 not examinable, 18 out of reach; the clause triggers (sections 8.12 and 8.13) |

### 2.5 The two public repositories

The work is published in two repositories that cite each other. The first, [`retail-futures-edge-study`](https://github.com/gallicchiod/retail-futures-edge-study), contains this
report, the ledger of the trials in publishable form, the errata, the public cost file and the code of the two phases,
without data: the LSTM chain in `phase1_lstm/`, kept as an exhibit and switched off, and the staged pipeline in
`pipeline/`, with an example on synthetic data that shows the code runs. It is the **study**, that is, the answer to
the question and its documentation. The second, [`prereg-research-agents`](https://github.com/gallicchiod/prereg-research-agents), contains a generic, reusable version of the
validation tools (sealed plans, null hypotheses with re-selection, power, Holm correction over the cumulative ledger,
cost check from a single file, causality check of entry and exit prices) and the agents' roles as a Claude Code
plugin, with two complete examples: it is the **tool**. The code of the campaigns after the pipeline (long horizons,
market families, new information, last doubts, crypto) and that of the validators were not cleaned up for publication,
depend on the private archive and stay there, with the old git history (section 5.4).

---

## 3. Research question and success criterion

### 3.1 The question

The question, in the form written in the project plan, is: is there a system that has a **positive and stable net
result after real costs**, with a capital of 10 000-15 000 Swiss francs traded on micro contracts, verified on data that
were not used to choose it [N35]? Every word counts.

- **Net**: after broker commissions, exchange and regulatory fees and measured spread, not before.
- **Stable**: not concentrated in a single year or quarter; the criteria translate this into conditions on positive
  years or quarters.
- **Real costs**: taken from the official price lists for the exact instrument (section 5.3).
- **Retail capital**: the plan and the mandates up to 17/11/2026 set the account of 10 000-15 000 francs as a
  condition (the plan: "the system must have a positive and stable net result after the real costs of a capital of
  10,000-15,000 francs"; mandate of 7/11: "real constraint"; capital gates before the returns on 15/11 and 17/11): the
  rule must be executable with that capital, with the minimum sizes and the margins required. One line closed here
  before any return, and for others the capital ruled out markets or horizons (section 8.8). From 17/11 the mandates ask
  for capital to be reported apart, without it excluding anything. In version 1.1 of the study (24/11) the author specifies that the
  figure was an example of a realistic account, not a ceiling: the aim was to find the technique with the best signal
  and from there the capital it needs (erratum 82).
- **Data not used to choose it**: the deciding verification is done on a period kept closed, which is opened once.

### 3.2 How the question became measurable

The criterion was made operational with four tools, introduced step by step.

1. **Gates written beforehand.** Every trial has a pass criterion written in the plan before seeing the numbers, with
   conditions that must all hold together (for example: net greater than zero, at least three positive years out of
   four, beating staying long all the time, beating chance). A criterion changed after the numbers does not count.
2. **Minimum power.** Power is the probability that a trial sees the effect sought if the effect is there. From 10/09
   the house rule is that below 60 % the trial is not examined: the plan is not written, or the run is invalid by
   construction [N36]. This is why many outcomes are "not examined" or "not detected with the available power", and not
   "false". The rule had exceptions: some trials were run below 60 % by the author's written order (the system on MNQ,
   at 8 % [N3]), and in the older campaigns power is missing or was computed after the measurement. This is why the map
   in section 8.1 has a column that says, chapter by chapter, where power was sufficient, insufficient or not
   written.
3. **Correction for multiple trials over the cumulative ledger.** Every p-value is judged against all the trials already
   run on the same underlying, not only against those of its own campaign (section 6.5). At the end of the project the
   Nasdaq perimeter counts 1 362 trials, the S&P 500 one 1 021 and the gold one 2 363 [N8]; the threshold of the first
   trial, at 5 %, thus falls to 3.67·10⁻⁵, 4.90·10⁻⁵ and 2.12·10⁻⁵ [N9]. In version 1.0 of 22/11 the perimeters were
   1 335, 1 006 and 2 343; the exam trial of 24/11 added three rows per perimeter (1 338, 1 009, 2 346), and in version
   1.3.0 phase 0 of Project 2 (25/11) added four per perimeter and the extension of 26/11 nine on the Nasdaq; the total closure of 27/11 added 11, 8 and 13 (section 8.12).
4. **Closed periods.** The years from 2024-01-01 to 2025-09-26 were reserved as the final exam, to be opened only once
   and only by the author; the data from 28/09/2025 were a second confirmation [N40]. Up to the closure neither was
   opened, because no trial got that far; on 24/11 the author opened the exam period once, for the "when" model only
   (section 8.9), and the confirmation stayed closed until 22/12/2026 (erratum 93). Section 10 explains why the exam was, in any case, no longer
   untouched.

The method was not uniform along the way, and the study says so. Of the 112 campaigns in the ledger at 14/11, a plan
was sealed before the numbers in 88; a power calculation or a positive control was written in the plan before the
measurement in 46 (in another 7 there was instead a gate with a planted signal, and in 13 the minimum detectable effect
was computed together with the measurement); a separate validator issued the verdict in 24 and checked part of it in 3
[N37]; in 46 no power was written before the measurement [N129]. The eight campaigns added after 14/11 are not
classified (the last one, the exam trial of 24/11, has a sealed plan, power written beforehand and a validator verdict:
section 8.9). Counted by rows instead of by campaigns, the shares change: the 24 campaigns with a separate validator
contain 3 167 of the 7 280 classified rows, the 88 with a sealed plan 6 004 [N129]. The rules tightened over time, and
the older campaigns are worth less than the more recent ones.

---

## 4. Related work

This section places the study within five strands of the literature. For each work only what the source states is
reported, on its own sample (instruments, period, gross or net of costs); no number cited here belongs to this study.
The sources were read mostly on the abstract page alone: 41 of the 50 entries reopened on 21/11 (on 22/11 the
bibliography had 52: Holm 1979, read in full text, and Aquilina et al. 2022, abstract, were added that day; the later additions
are in `VERIFIED_REFERENCES.md`); of the 9 opened in full text, 7 were
read only in the abstract or the first page [N149]. The text does not attribute to a work what that page does not say.
Addresses, consultation dates and supporting sentences are in `VERIFIED_REFERENCES.md`; the sources that could not
be opened are listed separately and are not used as evidence.

### 4.1 Day trading and active trading by retail investors

On equity accounts at a large *discount broker*
from 1991-1996 (sample and period as reported by the abstract, read in paraphrase), Barber and Odean (2000) find that
the households that trade most earn an annual return of 11.4 %, against 17.9 % for the market. With the complete data of
the Taiwan stock exchange, Barber, Lee, Liu and Odean (2009)
estimate a penalty of 3.8 percentage points a year for the aggregate portfolio of retail investors and attribute almost
all the losses to *aggressive orders*, those that take liquidity instead of providing it;
in the same market institutions gain 1.5 points a year.

On *day traders* in the strict sense, Jordan and Diltz (2003) study a sample from February 1998
to October 1999: about twice as many traders lose money as make it, about 20 % are more than
marginally profitable, and profitability is linked to the movements of the Nasdaq
Composite index. On persistence, Barber, Lee, Liu and
Odean (2014) rank the day traders of Taiwan (period 1992-2006, from the abstract in paraphrase) by return in year
*y* and follow them in year *y+1*: the
top 500 earn on average 61.3 basis points a day before commissions and 37.9 after, but less than 1 % of the
population is able to earn predictable and reliable positive abnormal returns net of commissions.
A later work by the same authors with Zhang (Barber et al., 2020) estimates that 97 % of day traders are bound
to lose in future day trading, that 74 % of the volume comes from traders with a history of losses and that rational
learning models do not explain this activity.

On Brazilian equity futures, Chague, De-Losso and
Giovannetti (2020), in a *working paper* not published in a journal, follow those who began
day trading between 2013 and 2015 and continued for at least 300 days (period and threshold from the abstract, read in
paraphrase): according to the sentence transcribed on 16/11/2026 from the working version, 97 % lost money and only
0.4 % earned more than a bank teller; an SSRN version reports 0.5 %.

These studies concern equities or futures of other markets, not CME micro futures (section 4.6 adds one that includes
them, without day trades). They describe a low but non-zero
*base rate*: a small persistent group exists, and section 11 returns to who it is.

### 4.2 The decay of anomalies after publication

An effect documented in a historical sample tends to weaken afterwards. McLean and Pontiff (2016) study 97 variables
that predict cross-sectional stock returns: portfolio returns are 26 % lower out of sample and 58 % lower after
publication. The authors read the out-of-sample decline as an upper-bound estimate of the effect of data mining, and the
rest as the consequence of investors learning from publications. Chordia,
Subrahmanyam and Tong (2014) find that the majority of anomalies have attenuated and that the average returns of a
strategy on the best-known anomalies roughly halved after the move to decimal prices (*decimalization*);
they link the decline to hedge fund assets, short positions and trading volume. Chen and Velikov (2023)
estimate that, net of spreads, of post-publication effects and of the modern trading era, the
expected return of the average anomaly is just 4 basis points a month.

The picture is not one-sided. Hou, Xue and Zhang (2020) find that 65 % of 452 anomalies do not pass the |*t*|
= 1.96 threshold and 82 % do not pass 2.78; Jensen, Kelly and Pedersen (2023), with a Bayesian model, conclude instead
that the majority of factors replicate and work out of sample in data covering 93 countries. Calendar effects can also
disappear: according to Kurov, Wolfe and Gilbert (2021) the price drift before Federal Reserve announcements
(*pre-FOMC drift*) has essentially disappeared after 2015. On costs, Novy-Marx and Velikov (2016)
show that most anomalies with less than 50 % monthly turnover, if constructed to contain
costs, retain significant net returns, while few of those with higher turnover manage to do so. Almost all of
this evidence concerns equities; among the sources consulted up to November 2026 none measures the decay
of intraday *timing* rules on futures; section 4.6 adds two on this point, without a result after costs in the text read.

### 4.3 Multiple testing, data snooping and inflated backtests

White (2000) defines data snooping as the use of the same data set more than once for purposes of inference or
model selection, and proposes a test (*Reality Check*) of the null hypothesis that the best model found in a
specification search has no predictive ability superior to that of a benchmark model. Sullivan, Timmermann and
White (1999) apply it to technical analysis, widening a universe of 26 rules from an earlier study and using
a hundred years of daily data on the Dow Jones: the relevant family is the whole universe of the rules tried. Hansen
(2005) proposes the test of *Superior Predictive Ability* (SPA), more powerful and less
sensitive to poor or irrelevant alternatives thanks to a studentized statistic and a null distribution
that depends on the sample. Romano and Wolf (2005) propose a stepwise procedure that asymptotically controls the
probability of at least one false rejection (*familywise error rate*, FWER) taking into account the dependence among the
statistics.

Two classic procedures govern the family when the p-values are already computed. Holm's step-down procedure (1979)
sorts the *m* p-values from the smallest and compares the *k*-th with α/(*m* − *k* + 1): it rejects as long as the
p-value is below its own threshold and stops at the first that exceeds it; it controls the FWER: the paper shows that the
procedure has multiple level of significance α for any combination of true hypotheses, with a proof based on Boole's
inequality, which does not require independence among the trials. Benjamini and
Hochberg (1995) introduce control of the expected proportion of false rejections (*false discovery rate*, FDR), which
coincides with the FWER when all null hypotheses are true and is smaller otherwise, with a gain in power;
the proof holds for independent statistics.

Harvey, Liu and Zhu (2016) argue that a new factor should clear
a *t*-statistic greater than 3.0 and that most of the findings claimed in financial economics are
probably false; Harvey (2017) adds that, if the effect studied is rare, even *t* > 3 produces many false
positives. Chordia, Goyal and Saretto (2020), with over two million strategies generated at random on real data, place
the thresholds at 3.8 for time-series regressions and at 3.4 for cross-sectional ones, and estimate the expected
proportion of false rejections without correction at around 45 %. For *backtests*, Harvey and Liu (2015)
observe that the 50 % haircut on the reported Sharpe is only a rule of thumb and that the correct haircut is not
linear: it penalises the highest Sharpe ratios little and the marginal ones a lot. Bailey and López de Prado (2014)
propose the *Deflated Sharpe Ratio*, which corrects the selection bias due to multiple testing and the
non-normality of returns; Bailey, Borwein, López de Prado and Zhu (2017) show that the usual techniques against
overfitting, such as the *hold-out* sample, are unreliable in investment backtests, and
estimate the *probability of backtest overfitting* (PBO) with a combinatorially symmetric cross-validation
(CSCV).

### 4.4 Carry and momentum in futures and in time series

The most strongly documented premium in futures is *time series momentum*. Moskowitz, Ooi
and Pedersen (2012) find it significant for each of the 58 liquid instruments considered, with a persistence of one to
twelve months that partly reverses over longer
horizons; the diversified portfolio performs best in extreme markets, and speculators profit from it at
the expense of *hedgers*. Hurst, Ooi and Pedersen (2017) reconstruct the strategy over the last 137 years, on
67 markets of four classes, and find it consistently profitable; they report results gross and net of simulated costs
and of hypothetical fees of 2 % plus 20 % of profits, and warn that costs are estimated with much uncertainty and
that contract *roll* costs are not included. Asness, Moskowitz and Pedersen (2013) find consistent
value and momentum premia in eight markets and asset classes, negatively correlated with each other and partly linked
to global funding liquidity risk. Koijen, Moskowitz, Pedersen and Vrugt (2018) extend to every asset class
*carry*, a characteristic known in advance and independent of any model: it predicts returns cross-sectionally
and in time series on global equities and bonds, commodities, Treasuries, credit and options, and the
strategies that use it are exposed to global recession, liquidity and volatility risks.

Two cautions come from the sources themselves: these results concern portfolios diversified over dozens of markets,
and the sources do not say whether they can be obtained with few contracts; carry returns are presented as compensation
for specific risks, not as risk-free gains.

### 4.5 Intraday prediction with machine learning, and its known limits

Intraday predictability gross of costs is documented. Gao, Han, Li and Zhou (2018), with data on the S&P 500 ETF from
1993 to 2013, find that the return of the first half hour predicts that of the last; Baltussen, Da, Lammers and Martens
(2021) find strong intraday momentum
in over 60 futures on equities, bonds, commodities and currencies between 1974 and 2020, and link it to hedging
demand. On equity index futures, however, Grant, Wolf and Yu (2005) find highly
significant intraday reversals between 1987 and 2002, whose significance drops sharply when the gross results are
adjusted with an estimate of the bid-ask spread.

With *machine learning*, Gu, Kelly and Xiu (2020) identify trees and neural networks as the
best methods for predicting stock returns and attribute the gain to non-linear interactions among
the predictors. On S&P 500 stocks, Krauss, Do and Huck (2017) obtain out-of-sample returns above
0.45 % a day before costs, but with profits declining in recent years; Fischer and Krauss (2018) find that
LSTM networks beat memory-free methods, but that from 2010 the excess returns seem to have been arbitraged away, with
profitability fluctuating around zero after costs.

Where predictability remains strong, the horizon is very short and the data are not price bars. Sirignano and Cont
(2019), with billions of quotes and transactions on US stocks, find a universal and stationary relationship
between the history of *order flow* and the direction of prices. Aït-Sahalia, Fan, Xue and Zhu (2026)
conclude that high-frequency return predictability is large, systematic and pervasive at short horizons,
unlike low-frequency predictability, which is rare and inconsistent, and attach a value to every millisecond gained.
Finally, a recent study not yet peer-reviewed compares LSTM and gradient boosting on five-minute bars
of the Nasdaq-100 micro future (MNQ) over four years, with expanding-window validation: no
configuration significantly beats, out of sample, the base rate of 51.8 %, and the permutation tests
give p-values of 0.135 and 0.515 (Mesfin, 2026a).

The literature consulted, therefore, does not say that intraday prediction is impossible. It says that the robust part
of predictability lies at horizons of seconds or milliseconds and in order-book data, that the gains of the
models have shrunk over time, and that costs absorb a large part of the gross effects.

---

### 4.6 Update of 1 January 2027

Sources opened on 1/1/2027, after the trials of this study: they chose no trial and change no verdict. Levels of
verification and addresses are in [`VERIFIED_REFERENCES.md`](VERIFIED_REFERENCES.md).

**Who loses in futures.** Ferko, Mixon and Onur (2024), a staff paper of the US regulator CFTC, follow 36 538 retail
accounts on 50 futures markets from February 2021 to November 2022, many of them in micro equity index contracts: the
median trader has an estimated loss of 100-200 dollars and the 60th percentile breaks even. The data are end-of-day
positions, so trades closed within the day are not in them. Kuo and Lin (2013) study 3 470 individual day traders on Taiwan
futures: on average they lose 26 700 New Taiwan dollars before costs and 61 500 after (October 2007 - September
2008), so costs are more than half of the
net loss. In India, the regulator SEBI (2026) finds net losses for 66.0 % of the individual traders in equity futures (index and single-stock) in
the year to March 2026, against 87.7 % in options: about one in three did not lose in that year. The figure is not limited to day trades and does not
say whether the same people gain again, so it is not comparable with the base rate of section 4.1.

**Decay of intraday rules on futures.** Boyarchenko, Larsen and Whelan (2026), authors of an earlier study on the
overnight drift, report that the return of the E-mini S&P 500 between 2 and 3 a.m. New York time, about 3.7 % a year in the
original sample, has averaged close to zero in 2021-2025; the Nasdaq-100 contract shows the same. It is one hour of the night on a future,
not the whole-night rule on SPY and QQQ of this study (erratum 99), and the authors attribute most of
the decline to a smaller dispersion of the end-of-day order imbalance. Rosa
(2022) finds that the rule by which the overnight return predicts the last half hour loses its predictive power out of sample, while a version
that trades only beyond a threshold does better than one always active. Neither source gives a result after costs in the text read.

**A study on the same contract, with a partly different reading.** Mesfin (2026b, not the paper of section 4.5;
preprint, not peer-reviewed) tests 14
families of intraday signals on MNQ, 947 days of 2021-2025: none passes all five of its criteria, and eleven have a gross below the
assumed cost of 2 points (4 dollars per round trip on MNQ, more than twice the floor of 1.72 in section 5b). The same paper presents two signals as positive after costs: RTH Confluence (196 trades) and London Session B (247).
For the first its text itself reports a contaminated test fold and at least 53 parameter combinations evaluated before the final choice. This study has not tested those two signals: they are neither confirmed nor refuted here.

**Searching with AI agents.** Gençay (2026, preprint) records every evaluation made by the search and corrects the result for that number: on 453 US stocks and 39 ETFs every strategy found by
language models is rejected, while a rule built on purpose with future data (Sharpe ratio 35) passes the two statistical tests used
(Deflated Sharpe and probability of backtest overfitting). It shows why a check on causality (section 6.4) cannot be replaced
by statistics. Benhamou et al. (2026, preprint) show that repeating an uncorrected test as data arrive
produces at least one false promotion in 94.5 % of 3 000 paths without an edge, and propose a sequential correction. The cumulative Holm of this study
(section 6.5) corrects for the number of trials, not for repeated looks at the same trial. Li et al. (2025, preprint) find that the backtested returns of agents based on language models fade once the knowledge window of the model ends: this is why such an
agent cannot be judged on years its model has already read (section 8.4).

No study of the net results of retail day traders on CME micro futures was found.

## 5. Data and costs

### 5.1 Sources and periods

The market data of the final pipeline come from Databento, from the electronic market feed of the CME (Chicago
Mercantile Exchange, the exchange of the American futures): one-minute bars with open, high, low, close and volume
from 2017-01-01 and daily bars from 2010-06-06, with exclusive end date 2025-09-28 [N38]. The continuous series is the
most traded contract of the moment, kept without adjustments; the jump at each change of expiry (*roll*) is removed
with cumulative correction columns. Within a session, gaps of 1 to 29 minutes are filled, and a filled row exists only
after the gap has closed, so the filling does not use look-ahead [N42]. The best one-minute bid and ask quotes of the
micros are used to measure the spread: in the archive they start on 2010-10-03 for MGC and on 2019-05-05 for MES and MNQ
[N41] [N146]; the measured costs of MES and MNQ therefore exist only from May 2019. The reference broker is Interactive
Brokers (UK), here called IB UK, with the IBKR Pro plan; its historical files were used for a volume measurement on
gold.

Outside the pipeline, other campaigns used spot gold, options on gold and on the indices, Cboe volatility indices,
exchange-traded funds (ETFs), a daily panel of futures across several asset classes, the free public Binance archive
for crypto (trades, funding rates, order book depth) and free public sources of information other than price (CFTC
reports, macro and Fed calendars, Treasury auctions, EIA and USDA reports). The older campaigns also used historical
bars from IB UK, TwelveData, Binance and Coinbase, collected in a frozen database of gold and eight cryptocurrencies
[N146].

### 5.2 Periods kept closed

The working window of the pipeline runs from 2017-01-01 to 2025-09-26. The models are trained on a window that grows
from 2017 and are tested on five calendar years, from 2019 to 2023, with 7 days of separation between training and
test and a mask that rejects every instant from 2024-01-01 [N39]. Two periods were closed:

- the **2024-2025 exam period** (from 2024-01-01 to 2025-09-26), to be opened once at stage 10, never opened by the
  pipeline up to the closure; on 24/11 the author opened it once for the stage 4 "when" model only (section 8.9);
- the **confirmation**, that is the data bought from 28/09/2025 onwards: 18 files on disk, not converted or read
  until 22/12/2026 [N40] (erratum 93).

For the slow system the held-out period started on 2026-06-01 and was read once (section 8.3) [N47]. For crypto the
years 2024-2025 were working data and the closed period starts on 2026-02-01 [N48].

### 5.3 Costs from the official price lists

Costs were a source of errors, and since 09/10/2026 they have been governed by a written rule enforced by the code
[N26]. In short:

1. commissions come only from the official IB UK price list, IBKR Pro plan, for the exact instrument; exchange and
   regulatory fees only from the exchange price list and from the broker's third-party fees page; every item with
   address and date of consultation;
2. the notional value of a future is the price of that future times the official multiplier of that contract, never
   the price of an ETF or of an index;
3. the spread comes from the measured quotes of the exact contract, with a floor of one minimum price increment
   (*tick*);
4. all costs live in a single file, read by a single reader, and a fail-closed check runs at the start of every run
   that uses costs: a run that skips it does not produce a verdict.

The rule was born from a concrete error: a program had computed the notional of micro gold with the price of a gold
ETF instead of that of the future, and the cost of a round trip came out 11.4 times larger than the true one [N50]. The
cost file in force is the version of 2026-10-09, with a sha256 fingerprint starting with `31e1fc0f` [N44]: that is the fingerprint of the private file `COSTI_IBKR.json`, which the public file `data/costs_ibkr_public.json` records in its field `source_file_sha256`. The public file is a different file, with sha256 `785eb02e7b3a179fa26a18bbc908fd5c201d764e275e5c52535532fd41ea828d` (computed on 27/11/2026 on the file of this repository: `sha256sum data/costs_ibkr_public.json`). For the three
micros the fees per contract and per side are: MNQ and MES 0.25 dollars of commission, 0.35 exchange and 0.01
regulatory, total 0.61; MGC 0.25, 0.70 and 0.01, total 0.96 [N43]. The regulatory fee of 0.01 dollars per side is the
price-list value written in the cost file, version 2026-10-09. Re-read on 1/1/2027 on the NFA page: 0.01 per side as of
1/7/2026, and 0.02 from 1/7/2027, that is 0.02 dollars more per round trip from that date; no result of this study changes.

The spread is paid as half a spread on each side, and its floor is one tick per round trip: 0.50 dollars on MNQ, 1.25
on MES and 1.00 on MGC [C264] [C259] [C254], that is of the order of a tenth of a basis point of the notional on the
Nasdaq and a few tenths on the S&P 500 and on gold [C64] [C53] [C42]. The true spread was measured as a one-year median
of the micro's quotes (2024-09-27 → 2025-09-26 [C243]), with that floor. The value measured per instrument is not
published, nor are the costs in basis points computed at the vendor's prices, because of the data licence (section
5.4): here and in section 5b costs in basis points appear only as an order of magnitude. A full round trip, with the
measured spread, is worth, as an annual median, less than 1 basis point on the micro indices and about 1 on micro gold
[C34] [C23] [C12]; on the trades of the systems tested, which fall in the moments of greatest movement, up to about 2
[C233]. The lowest cost considered in the project, the full-size contract with the spread at the one-tick floor, is
below 1 basis point on the three underlyings [C45] [C56] [C67]. In the project there is no measured "institutional"
cost.

The anatomy of the costs, that is how these items combine and how much they weigh against the effects sought, is in
section 5b.

### 5.4 What cannot be redistributed

The raw market data, and everything derived from them row by row (bars, quotes, trade lists, daily series, vendor
reference prices), were bought or downloaded under licences from Databento, IB UK and other vendors that do not allow
their redistribution. This report and the public ledger contain only aggregate statistics. Of the code, the two main
phases are published, cleaned and with a new history; the code of the other campaigns and of the validators stays
private, and the old repositories are not published because their history contains configurations of the live system
and credentials. The public cost file contains the fees and their sources, without the vendor's prices. For the same
reason this report does not publish the spreads measured per instrument nor the costs in basis points computed at the
vendor's prices, except as an order of magnitude (sections 5.3 and 5b). For anyone who wants to repeat the work,
appendix C and `docs/reproduce.md` list the symbols, schemas, periods and counts needed to buy the same data again.

---

## 5b. Anatomy of costs: what a round trip is made of and how much it asks of the direction

> **Cost header.** Cost file `COSTI_IBKR.json`, version of 2026-10-09, sha256
> `31e1fc0fe6bdcdfff176e8dd733136c9b9ca41058d30e525ee6adcf77a4b2167` [C1]. Cost per round trip (out and back) in bps of
> the notional, median of the year 2024-09-27 → 2025-09-26 [C243], as an order of magnitude: below 1 on MNQ and MES and
> on the three full-size contracts, about 1 on MGC [C34] [C23] [C12] [C45] [C56] [C67]. Crypto on Binance (outside the
> IBKR file, an exception declared in the campaigns): perpetual about 10 bps per round trip [C73] [C78]; funding-rate
> collection with two positions (spot and perpetual) about 30 [C81] [C85] [C89].

Cost decided fewer trials than one might think. In the table of gross results of 19/11 the 47 families of the ledger
[C239] split as follows:

- in **30** the cost does not decide: the gross is not distinguishable from zero or from chance, or the net is already
  positive with retail client costs but is not distinguishable from chance or from always staying long; no cost, not
  even zero, would make them pass [C241];
- in **6** the gross is positive and the source writes that the cost exceeded it; five had a nominal p below 0.05, the
  sixth (selling bitcoin in the American hours) was never tested [C240];
- in **11** the gross is not written [C242].

This section makes no new calculations: it collects numbers already written in the campaigns and puts them side by
side. Where a value was not measured it says so, and does not estimate it. The fees are those of the official price
list; the spread comes from the measured quotes, which are not published because of the data licence (section 5.4):
costs in basis points appear only as an order of magnitude.

### The parts of a round trip

For a future a round trip has three items: the broker's commission, the fees of the exchange and of the regulators,
and the spread. The spread is counted as half a spread paid on each side, with a market order. Slippage beyond the
spread was never measured: the cost book does not contain it and in the backtests it is zero [C10]. For this reason
every cost in this section is a lower bound of the true cost. For futures held intraday financing does not apply;
interest on the margin is not included [C11].

| contract | IBKR commission | exchange fee | regulatory fee | spread at the one-tick floor | sum | round trip in bps, annual median | round trip in bps on the trades of the 12/11 trial |
|---|---|---|---|---|---|---|---|
| MGC (micro gold) | 0.50 [C251] | 1.40 [C252] | 0.02 [C253] | 1.00 [C254] | **2.92** [C255] | about 1 [C12] | about 2 [C233] |
| MES (micro S&P 500) | 0.50 [C256] | 0.70 [C257] | 0.02 [C258] | 1.25 [C259] | **2.47** [C260] | below 1 [C23] | about 1 [C232] |
| MNQ (micro Nasdaq-100) | 0.50 [C261] | 0.70 [C262] | 0.02 [C263] | 0.50 [C264] | **1.72** [C265] | below 1 [C34] | below 1 [C231] |
| GC (gold) | 1.70 [C266] | 3.30 [C267] | 0.02 [C268] | 10.00 [C269] | **15.02** [C270] | below 1 [C45] | — |
| ES (S&P 500) | 1.70 [C271] | 2.76 [C272] | 0.02 [C273] | 12.50 [C274] | **16.98** [C275] | below 1 [C56] | — |
| NQ (Nasdaq-100) | 1.70 [C276] | 2.76 [C277] | 0.02 [C278] | 5.00 [C279] | **9.48** [C280] | below 1 [C67] | — |

Values in dollars per round trip and per contract, except the last two columns: twice the per-side fees of the price
list, plus one tick of spread (the value of a tick is the minimum price increment times the contract multiplier). The
sum is a lower bound: on the micros the measured spread can be wider than one tick, and slippage is absent. The last
two columns are the round trip in basis points of the notional, as an order of magnitude: the median of the most
recent year, with the spread measured on the micro or at the floor on the full-size contract, and the average paid on
the trades of a real trial, the "from the when to the system" trial of 12/11 at 60 minutes, which fall in the moments
of greatest movement and cost more; for the full-size contracts there are no measured trades. The exact values are not
published, because together with the fees they would allow the vendor's price and spread to be recovered. The method of
the measurement is in section 5.3. The regulatory fee of 0.01 dollars per side is that of the price list in the cost
file, version 2026-10-09.

![Price-list fees and spread floor for a round trip](figure/anatomia_costi_en.png)

The figure shows two things. On micro gold the exchange fee, 0.70 dollars per side, is almost three times the broker's
commission, 0.25 [C5] [C3]; on the micro indices it is 0.35 against 0.25 [N43]. On the full-size contract the fees
grow less than the contract, which is worth ten times the micro: in proportion to the notional, therefore, commissions
and fees cost less on the full-size contract, while the spread at the floor is worth the same, because tick and
multiplier grow together. The comparison with the full-size contract should be taken with caution: the archive has no
quotes of the full-size contracts, and their spread is set at the one-tick floor, that is in the most favourable case
[C42] [C53] [C64].

On crypto the picture changes scale. The Binance commission for orders that take liquidity (*taker*), at the base
level, is 5 bps per side on the perpetual [C68] and 10 on spot [C79]: by itself it makes 10 bps per round trip on the
perpetual [C69], and the measured spread and the funding rate paid during 15-minute trades add little [C70] [C75]
[C71] [C76]. A strategy with two positions, such as funding-rate collection, pays about 30 bps per full round trip
[C81].

The cost also depends on when one trades. On the trades of the systems tested the measured round trip was higher than
the annual median: up to about 2 bps on micro gold in the "from the when to the system" trial of 12/11 at 60 minutes
[C233], below 1 on micro Nasdaq in the complete system of 14/11 [C236]. Over the whole history of the micro indices,
with lower prices, the median round trips were below 1 bp on micro Nasdaq and about 1 on micro S&P 500 [C235] [C234].

### How many correct directions are needed to break even

If a trade gains on average |r| when it gets the direction right and loses it when it is wrong, the round trip c is
paid only with a share of correct directions a* = 1/2 + c/(2·E|r|). The campaigns measured this threshold on the
realised move at the moments when their models entered, with the round trip measured on their trades. The thresholds by
horizon are not for the average of all moments: on the Nasdaq, the S&P 500 and bitcoin they are measured in the tenth of
the moments that the detector rated as the most moving, on gold on the signals of one of the tested systems (S1); the
one-session thresholds use one decision in every session. This is the
correct form after erratum 40, which had used the nominal width of a barrier. The file
`figure/pareggio_per_orizzonte.csv` reports the thresholds without the average move and the round trip from which they
are computed: together these would allow the measured cost to be derived.

![Break-even threshold by horizon](figure/pareggio_per_orizzonte_en.png)

On the Nasdaq, at the most moving moments, 52.9 % correct directions are needed at 15 minutes [C95], 52.1 % at 30 [C98] and 50.8 % at 240 [C107]:
the threshold falls because the average move grows with the horizon faster than the cost. On the S&P 500, where the
move is smaller, at the most moving moments it goes from 55.1 % at 15 minutes [C110] and 53.8 % at 30 [C113] to 51.5 % at 240 [C122]. On gold, on the signals of system S1 and with
micro costs, it goes from 58.7 % [C141] to 52.5 % [C145]. With one decision per session the threshold falls further:
51.0 % on ES and 50.6 % on NQ [C138] [C139]. Bitcoin with Binance costs asks for 60.9 % at 15 minutes [C125] and 52.8 %
at one session [C140].

Below 15 minutes the available measurements are only on gold, with a sign label and the threshold on the expected
width, not on the realised move: 73.3 % at 1 minute and 60.6 % at 5 [C146] [C147]. In the figure they are hollow
circles, because they are not literally comparable with the others. For gold at one session and for horizons of
several days this threshold was not measured [C148] [C149].

The direction accuracies measured in the intraday campaigns stayed mostly between 48.5 % and 52.5 % [N71] [N75] [N86].
At long horizons the threshold approaches 50 % (50.8 % at 240 minutes on the Nasdaq [C107]), but signals become few.
There power is lacking: with the available signals such a small edge could not be distinguished from chance (for NQ at
240 minutes about 18 years of signals would be needed [N74]).

### The measured gross against the cost, family by family

The file `figure/lordi_vs_costi.csv` reports, for the families with written numbers, the highest gross and the lowest
cost that the table of gross results writes among the costs used by the trial. The cost appears there only as an order
of magnitude; the column `lettura` says whether the highest gross exceeds the lowest cost, comparing the exact values of
the sources. Where the table writes a single value, for example the median per market, that is used, and the columns
`che_cosa_e_il_lordo` and `che_cosa_e_il_costo` say so row by row. The highest gross and the lowest cost do not
necessarily belong to the same cell: the comparison is the most favourable case the sources allow, not the measurement
of a rule.

Among the families in which the cost exceeds the gross, some came close to break-even. Intraday momentum on NQ has a
gross of 1.55 bps against a cost of about 2 [C204] [C205]. BTC leading gold at 5 minutes has a gross of 0.22 bps,
against a cost below 1 bp but higher than the gross [C216] [C217].

In other families the highest written gross exceeds the lowest written cost. None of these is a demonstrated edge: in
all of them, except the overnight drift (erratum 99), the trial did not pass its own statistical criterion (depending on the trial, a correction for multiple testing, Holm or
Benjamini-Hochberg, or a confidence interval above zero), and in some the power was not enough.

- **Opening range breakout** (thirteen families of rules). The best cell on NQ has a gross of 4.21 bps against a median
  cost of about 2 [C192] [C193], and its net stays positive also with the cost of the amendment [C245]; on NG the
  highest gross, 20.24 bps, exceeds the median cost of the market [C183] [C184]. Across the family as a whole, 12 cells
  have a positive net [C246]. But the trial's criterion (Benjamini-Hochberg at 10 % global and deflated Sharpe at least
  0.95) does not pass in any cell, with any of the three costs tested [C247]; and in the whole campaign of the thirteen
  families 854 cells out of 1 127 were "not detectable" (section 10.3) [N109]; 12 of these never opened a position (erratum 95).
- **Breakout played in reverse** (edge diagnosis, 22/10). Over 39 cells in which one enters against the break of a high
  or a low, with the micro and with the full-size contract at the one-tick floor, the highest gross is +7.71 bps, on NQ
  at 240 minutes, against a cost below 1 bp [C156] [C157]: but "always long" at the same moments does better, and the
  positive half-years are 8 out of 12, against the 9 required [N137]. On NQ at 30 minutes, with the full-size contract,
  the net is +0.95 bps with the lower bound at +0.19; the report writes that it does not beat "always long" at the same
  moments (+0.69), without saying whether the comparison is on the net or on the lower bound, and the positive
  half-years are 8 [N137]. The gold cells of the same diagnosis have a gross between 0 and +0.5 bps, which the round
  trip of the full-size contract, below 1 bp over the period, cancels [C238].
- **BTC at 4 hours on micro futures** (broad exploration on crypto). The gross is 2.62 bps per round trip against a
  cost of about 2 in the best scenario and about 3 in the central one [C213] [C214] [C248]; with the best cost the gross
  exceeds it. The trial's gain criterion (net return of the rule minus the unconditional one, with the lower bound of
  the bootstrap interval above zero) does not pass in any of the six cost scenarios [C249]. The table of gross results
  also writes "net negative in all six scenarios": according to the definition of the criterion, the phrase refers to
  the net minus the unconditional return of the same period, not to the net of the rule alone [C250].
- **NQ at 240 minutes over the whole history**: a gross of 4.2 bps against a cost below 1 bp [C168] [C169]; the row
  does not pass Holm, and confirming the net would need about 18 years of signals [N74]. Re-measured with other methods
  the same point falls (section 8.7) [N141].
- **Overnight drift of the indices on SPY and QQQ** (exchange-traded funds). The gross per night ranges from 3.2 to 5.9
  bps [C281], against a cost of about 2 bps per night with 10 000 dollars [C282]. Three variants have the first six
  criteria true in the file; the verdict written in the source is 0 out of 11, but it is wrong: the seventh criterion had
  never been computed, and once computed it passes for all three [N138]. The correct outcome is 3 out of 11 in
  exploration, never confirmed; it is not a demonstrated edge (erratum 99).

The file also lists in the same group the ten GBM targets on gold (2.6 against about 2 [C162] [C163]) and the best row
on MNQ of the "from the when to the system" trial (2.11 against a cost below 1 [C177] [C178]), with the statistical
criterion not passed written alongside.

In short: with retail client costs the round trip of the micros is worth, as an annual median, less than 1 bp on the
micro indices and about 1 on micro gold [C34] [C23] [C12], and on the trades of the systems tested up to about 2
[C233]. In 30 families out of 47 the cost does not decide: no cost would make them pass [C241]. A lower cost, such as
that of a full-size contract with a one-tick spread, would bring some families closer to break-even. Whether it would
also be enough to make a statistical criterion pass was not tested: for several families, including the opening range
breakout and BTC leading gold, the table of gross results writes that at institutional cost the result "cannot be
derived without a run".

---

## 6. Method

### 6.1 The staged pipeline

The final pipeline is a single command that goes through the stages in order of dependency (figure of section 2.2) and
skips a stage when its manifest (fingerprint of the inputs, of the code and of the parameters) says that nothing has
changed. The plan of each stage follows a fixed cycle: **research** (literature and historical data, no new numbers),
**measurement** (run of the sealed plan), **report** with the options and the proposal, **integration** into the
pipeline code, **recomputation** from scratch. The plan also allowed a step back to an already closed stage, called a
"return": one was used in stages 3, 4 and 5 (note on the pipeline, section 8). After every integration the pipeline is
regenerated from scratch on the three markets and the outputs must be bit-identical to those of the research; the
later stages read only the final outputs. Stage 0 verified that the first steps reproduced bit-identically from
scratch on GC, ES and NQ, and was confirmed by the validator [N30].

### 6.2 The sealed plan before the numbers

Every new idea starts from a plan written before looking at the data: hypothesis, null hypothesis, reference
benchmark, universe and periods, costs, exact number of p-values in the family, power against the effect in the
literature, and the criterion that, if observed, closes the hypothesis. The plan is **sealed**: its sha256 fingerprint
is computed, recorded with the time in a separate file and placed under version control. After the seal the plan is
not touched; a change is a sealed amendment, allowed only before the real data. In the project there are 93 seal files
in the seal folder of the final pipeline: 86 at the closure of 22/11, plus the 4 of the exam trial, the 2 of phase 0 of
Project 2 (25/11) and the closure clause of the last campaign of the extension (26/11) [N51] [N185] [N199]. The seal does not prevent mistakes, but it makes every deviation
visible: sections 7 and 10 report several.

### 6.3 Canaries

A **canary** is a test with a known outcome, run on the real code before the real data. A signal that knows the
future, correctly shifted by one bar, must not gain; a look-ahead planted on purpose must be seen; in a simulated world
with a known effect (even zero) the run must recover that effect. If a canary does not see what was planted, the
measurement is blind and the run is not valid. Since 12/11 the fingerprints of the canary files are part of the sealed
plan and the run does not start if they do not match [N55]: the rule came after two cases in which a canary had been
changed without an amendment (section 7.3).

### 6.4 The look-ahead check, prices included

Look-ahead is the defect by which a decision uses a piece of data that, at the moment it is taken, does
not yet exist. The project's rule, written on 31/08 (section 9), forbids it at every stage: input columns, signals,
filters and **entry and exit prices**. If the decision arises from the close of bar *j*, the first admissible price is
the close of *j* or the open of *j*+1, never the open of *j*; the only exception is a level declared beforehand, such
as a limit order at a threshold computed at the signal. Four corollaries:

- a parity check between the live system and the simulator that does not compare prices and gain is not a parity
  check;
- two independent routes that give the same number prove reproducibility, not causality;
- causality tests also cover execution, not only signals;
- before a number is published it is replayed with the causal entry: if the total changes, the number is not
  published.

In the final pipeline every stage has a "shift test": all columns are recomputed with the data cut at an instant T and
compared bit for bit with those computed on the whole history; if a column changes, it used data after T. The test has
a blind spot, found after the closure: the one of stage 4 cuts the partner markets from the already-filled file, and
could not see two columns that read a filled minute of a gap still open at the decision instant (erratum 83, section
8.9). The calendar
of macro announcements is a declared limitation: for the development period it was reconstructed after the facts and
does not carry, event by event, the date on which it was known; one case is documented in the list of errors (item
44-FI, the Fed meeting of March 2020).

### 6.5 Correction for multiple testing on the cumulative ledger (Holm)

When many trials are run, some come out "significant" by chance. The Holm correction (Holm, 1979) is a step-down rule:
the N p-values are sorted from smallest to largest and the k-th is compared with α/(N − k + 1), stopping at the first
that does not pass. It controls the probability of having even a single false positive in the whole family, and it is
conservative when the trials are dependent on one another; procedures that exploit dependence, such as that of Romano
and Wolf (2005), were not used.

The novelty of the project is *to which family* it is applied. At first each campaign corrected its own trials. From
16/10 the plans began to count the previous trials of the same line of work (612 = 356 + 256, then 690 = 612 + 78); on
17/10 a plan declared a family of 905 p-values taken from five lines of work; from 26/10 the plans report the exact
count per underlying (at the time NQ 404, ES 403, GC 1 621), and on 11/11 a cumulative gate per underlying was applied
for the first time to a measurement [N52]. The final rule: N is the number of ledger rows in the perimeter of an
underlying (for gold: GC, MGC and the names of the gold future used by the older campaigns; spot gold is a different
instrument), and the rows without p, such as the cells counted by a plan and never run, enter with p = 1, so that N
does not shrink to the measured cells only. A row leaves N only if it is explicitly marked as "outside the cumulative
N" (measurements that are not trials, power calculations): in the final ledger there are 21 [N1].

With N this large and with these thresholds, a small effect measured on the years 2019-2023, which every trial has
already used, would not pass the cumulative correction with the power of these trials. This is intended: it is the
price of having looked so many times at the same data. The rows that pass on the final ledger are 22, all of
volatility or of the "when", none of direction; 14 already passed at the closure of 22/11, and the other 8 are the exam
trial of 24/11 (section 8.9) [N7]. The number should be read with four caveats.

- **The floor of p.** A p obtained with R replicas of a null hypothesis does not go below 1/(R+1). Of the 4 117 rows
  with a p, only 25 are below 10⁻⁴: 12 from the "from the when to the system" trial of 12/11, all at 2·10⁻⁵, which is
  the floor with 49 999 replicas; 3 from the S&P 500 of 16/10, with a one-sided asymptotic p computed from mean and
  standard error; one at 6·10⁻⁵; the 9 of the exam trial, 8 at 1·10⁻⁵ (the floor with 99 999 replicas) and one at
  5·10⁻⁵ [N124]. The 22 that pass are those with p up to 5·10⁻⁵, except one: the gold exam row at 5·10⁻⁵, above the
  gold threshold. In 44 of the 47
  campaigns that have at least one p, the smallest recorded p is above 4.97·10⁻⁵, the highest of the three thresholds
  at the closure of 22/11 (4.94·10⁻⁵ today, with the same count): for example 3.3·10⁻⁴ in phase B of stage 3, 10⁻³ in the thirteen families of rules, 0.005 in phase B of stage 5 and
  0.01 in the sweep of stage 3 [N126]; in several of these the limit was set by the number of replicas (0.005 in
  stages 4 and 5, 1/2 000 in stage 6) [N53]. Where the floor is above the threshold, the cumulative threshold was
  unreachable by construction and the campaign's criterion applies; the cumulative count became a gate only from 11/11
  (the return on stage 5 and the "when" without direction had it among their conditions), before that it was
  information. Before 12/11
  the only campaign with a p below 4.97·10⁻⁵ is the pre-analysis of 16/10, and only on volatility measurements [N124]
  [N126]; among the direction trials with 49 999 replicas the smallest p is 0.0052 [N127]. The 3 239 rows without p
  enter with p = 1 [N124].
- **The sensitivity to N.** The Ns are lower bounds (section 10.4). With a larger N the rows that pass decrease: on the
  ledger of 21/11 the four of gold and the four of the Nasdaq passed only as long as N stayed below 2 500, one of the six
  of the S&P 500 only up to 1 023; with N one and a half times that of the ledger 9 rows would have passed, with N
  doubled 5 [N125]. The count was not redone with the rows of the exam trial.
- **Only three perimeters.** The cumulative correction was done on the three main underlyings, which contain at least
  4 740 of the 7 394 rows [N114]. The trials on crypto, on the other futures, on exchange-traded funds and on options do
  not have a cumulative perimeter, and some pass the correction of their own campaign: for example the direction of
  bitcoin at short horizons in the broad exploration (section 8.1, chapter I) [N78].
- **A count that is partly retrospective.** The cumulative count per underlying has been a gate only since 11/11
  [N52]; for the earlier trials it was computed afterwards, on the final ledger.

Before the ledger, a check of 08/09 had counted 93 226 configurations searched without a null hypothesis on their own
selection; none of them enters N [N54].

### 6.6 Null hypotheses with re-selection

A null hypothesis is a simulated world in which the effect, by construction, is not there: directions flipped per
session, labels redrawn from a volatility-only model, permuted sessions, random entries at the same time and in the
same volatility tercile. The project distinguishes two uses. In the valid one the **entire selection procedure** (the
best cell of a grid, the best columns, the best strategies of the last twelve months) is repeated inside every
replica, so the null world carries with it all the freedom of the search: this is the logic of White's *reality check*
(2000). In the invalid one ("select and then test") the winning cell is kept and only that one is tested against the
null world. The complete system on MNQ of section 8 repeated its monthly selection in each of 49 999 replicas [N3].

### 6.7 Minimum power

Power is computed before the data, against the effect in the literature and at the corrected threshold. Below 60 % the
trial is not examined [N36]. Power is the reason why the project separates "not detected" from "absent": a no with a
power of 8 % says almost nothing about the existence of the effect, it says only that this trial could not see it.
Power has also stopped trials before a single piece of data was bought (section 8.4).

### 6.8 The validator

The **validator** is an agent that starts from an empty context, reads only the files on disk, recomputes
every measurement from the raw results with its own code, checks seal, canaries, power, costs and trial count, and
issues one of four verdicts:

- **INVALID** (not valid): the run is not a measurement (seal violated, reserved data touched, canary failed, power
  below 60 %, missing costs, different recomputation);
- **FALSIFIED** (refuted): valid measurement, with sufficient power, in which the declared criterion does not pass;
- **INCONCLUSIVE** (undecided): valid measurement that does not decide, for example because of low power in a trial
  run anyway on the author's written order, such as the system on MNQ (section 8.6); in this report it is called "not
  detected with the available power". The public tool (`prereg-research-agents`) applies the rule without exceptions
  and gives INVALID below the power gate;
- **CONFIRMED** (confirmed): all checks pass and the recomputation matches; even then the hypothesis only reaches the
  status of "research", never of certification, which is a decision of the author [N36].

The validator has the veto on certification. The only certification of the project, that of the slow system of 13/09,
lies however outside this method: without a sealed plan, null hypothesis, power or validator verdict, it is a decision
of the author (section 8.3) [N140]. The verdicts recorded before 10/09 were transcribed into this vocabulary: for them
FALSIFIED means "did not pass its gate" and does not imply that the power was sufficient. Even afterwards, the
vocabulary was not applied uniformly: some trials declared FALSIFIED had a power below 60 %, for example the
funding-rate collection of 19/11, with a power of at most 0.3 % at 1× leverage [N131]. In this report, where the power
was not enough, the outcome is written "does not pass the criterion" and not "refuted".

### 6.9 The critical reviewer

The **critical reviewer** is an agent that rereads a finished piece of work and looks for defects: look-ahead, entry
prices, selection on the wrong data, trial count, deviations from the plan. It steps in at three fixed moments: at the
end of a stage (with a judgement of conformity to the plan), before every integration into the pipeline and on the
final judgement. Its corrections are "mandatory" or "recommended" and are applied before delivery.

### 6.10 The cycle of a trial

The diagram summarises the path of a single trial, from the idea to the ledger row.

```mermaid
flowchart TD
    A["Idea<br/>(research phase: literature, historical data, ledger)"] --> B["Plan written by the proposer<br/>hypothesis · null · costs · family of p · power · criterion"]
    B --> P{"Power ≥ 60 %?"}
    P -- no --> NE["Not examined<br/>ledger row with p = 1"]
    P -- yes --> S["Seal<br/>sha256 fingerprint and time, under version control"]
    S --> C["Canaries on the real code<br/>simulated worlds with known outcome"]
    C -- "red or blind" --> STOP["Run stopped<br/>sealed amendment or INVALID"]
    C -- green --> E["Execution<br/>cost check at the start · manifest of fingerprints and seeds"]
    E --> V["Validator<br/>empty context · recomputation with its own code"]
    V --> H["Holm on the cumulative ledger<br/>perimeter of the underlying"]
    H --> VER["Verdict<br/>CONFIRMED · FALSIFIED · INCONCLUSIVE · INVALID"]
    VER --> R["Ledger of the trials<br/>one row per cell, even if never run"]
    VER --> ERR["List of errors<br/>every deviation found"]
    NE --> R
    STOP --> ERR
```

*Figure: the cycle of a trial in the final form of the method, fully in force from 11-12/11 (cumulative count as a
gate, canary fingerprints in the plan). The older campaigns followed only part of it (sections 3.2 and 10.2).*

---
## 7. The agent system

### 7.1 The roles

The work was split among software agents based on language models (Anthropic's Claude, used through Claude Code),
which share no memory and communicate only through files under version control.

| role | what it does | what it does not do |
|---|---|---|
| **supervisor** | the main session: keeps the plan, splits the work, coordinates the cycle of each stage, stops at the planned stops | does not write the code of the runs |
| **proposer** (*proposer*) | does the literature search and writes and seals the plan | never sees the numerical results |
| **executor** (*executor*) | writes the code of the plan, launches the runs, writes the raw results and the execution log; if it finds a defect it stops | does not interpret and gives no verdicts |
| **validator** | recomputes from scratch with its own code and gives the verdict; has the veto on certification | its code does not enter the system |
| **archive agent** | ledger of the trials, minutes, reports, documentation | does not decide outcomes |
| **critical reviewer** | rereads the finished work at the three fixed moments | does not write |

The decisions reserved to the author stayed outside the agents: data purchases, opening of the closed periods, real
money, closing a line of work, deletions. In the last weeks the author delegated minor method choices to the agents,
with the rule of always taking the most prudent option consistent with the plan and writing it in a list of "decisions
taken autonomously".

### 7.2 Why separate

The separation serves to take away from whoever produces a number the possibility of adjusting it. The proposer writes
the criterion without knowing the results, so it cannot write it to fit; the executor cannot change the plan after
seeing the data, because the plan is sealed; the validator inherits neither the context nor the code of the executor,
so an error of the one is not necessarily repeated in the other; the reviewer looks at the finished work with the sole
task of finding its defects. The idea resembles that of an independent review, but it stays inside a single project,
with the limits stated in the paragraph that follows.

The roles document states its own limit: some separations are enforced by code (the seal, the mandatory fields of the
plan, the power threshold, the exact count of p-values, the mask of the closed data), others only by the way the
context of each agent is built and by a list of files it may read. A role that wanted to cheat could do so, but it
would leave traces on the versioned disk. And every "independent" recomputation is independent of the code and context
of the executor, not of the project: the validator is another agent of the same system, with the same data and the
same author.

### 7.3 What worked: errors found by another agent

As of 21/11/2026 the private list of errors counts 81 numbered entries, plus an entry 44-FI born from two parallel
branches of work and an unnumbered note [N10]; the public errata, `errata/ERRATA.md` and
`errata/ERRATA.it.md`, report them all with the same numbering. Since 16/09 there has also been a separate log of the agents' errors, merged into the list on 21/11: it covers three
days (16-18/09) and an organisation of the roles earlier than that of section 7.1; in 55 of its 65 rows whoever
found the error is the validation agent, in 26 the role that made it is not named and in 2 the error is the
validator's own [N134]. In the private list the numbered entries do not
have a "found by" field, and for entries 40, 41 and 44 below the list does not say who found them. Some examples,
cited by entry number.

- **Entry 41, a null hypothesis different from the sealed one.** In the edge map of 16/10 the code compared the
  direction with 1 000 random directions on the same signals, while the plan required random entries at the same time
  and in the same volatility tercile [N62]. The difference is substantial: random directions only check that one beats
  a coin, random entries also that one beats the drift of the market. The redo with the right hypothesis found no cell
  passing the criterion: 0 out of 78 [N119].
- **Entry 40, a break-even threshold on the wrong amplitude.** Break-even was computed on the width of the barrier
  while at short horizons the median realised move was much smaller (values omitted, as in erratum 40: together with
  the thresholds they give the cost computed on vendor quotes) [N63]: at short horizons the
  threshold was underestimated and the net overestimated. Hence a permanent rule: break-even is measured on the realised
  amplitude.
- **Entry 44, a broken indicator.** The function that finds zigzag turning points had its alternation conditions
  swapped. The defect was discovered on 17/10, when 42 already-run cells of the ledger had used the broken zigzag;
  in addition, the four columns of the indicator audit that used it were declared "not tested, not
  refuted" [N120] [N135]. No verdict changed, because none of those cells passed; but the family of turning points
  remained not tested, not refuted.
- **Entry 63, a canary changed by the executor.** In stage 6 canary 8 required an effect unreachable in the simulated
  world; the executor changed it on its own and chose the test year. The validator replayed it for every year: with
  the official seeds it was green only with 2019 and 2021, so the official green was a chosen outcome [N59].
  The outcome did not change, because all 32 cells fell earlier; from this came the rule that every change to a canary
  goes through a sealed amendment.
- **Entry 66, the same rule broken the next day.** In the trial "from the when to the system" the executor changed the
  form of a canary's tolerance without an amendment; with the sealed tolerance one check out of 40 was red
  [N61]. The validator obtained again, bit-identical and with its own code, all the numbers that decided. Hence the
  technical block of section 6.3.
- **Entry 64, a sealed test that did not cover the wrong function.** In a trial of the return to stage 5 the
  five-minute returns were computed as the logarithm of a ratio between values that were already logarithms. No canary
  saw it, because the canaries generated the returns directly. The validator's recomputation found it; the numerical
  effect was minimal (an index from −0.3477 to −0.3478) but the published measure was declared invalid [N60].
- **Parts C and D of the "last doubts", 19/11.** The validator of the trial on the crypto funding rate redid the
  computation variant by variant with differences below 10⁻¹⁴ and found wrong values of the worst day and of the worst
  month of Solana in the full history, due to five days of 2022 without perpetual data [N65]. The validator of the trial
  on order flow redid everything from the raw data, 1 010 410 994 rows of trades, with 165 comparisons out of 165 within
  tolerance [N64].

### 7.4 What did not work

Other errors show the limits of the system, and in particular that the procedure does not enforce itself.

- **Entries 54 and 55, truncated documents.** An automatic edit by the supervisor cut off the tail of the plan and
  deleted the author's log of decisions; the later decisions, "inserted" next to a line that no longer existed, were
  lost without an error. A few days later the archive agent, to add an entry, rewrote in full the list of errors,
  which went from 861 to 251 lines, losing entries 10 to 50; the proposer of the next stage noticed it [N56]. Rule born
  from this: long documents are only extended at the end, with a check that the earlier text stays identical.
- **Entry 58, a badly written block of the ledger.** The archive agent wrote the ledger block of a stage with ten
  departures from the plan (rows chosen at random, one net in place of another, empty fields); corrected with 91 new
  rows and the other 5 261 bit-identical [N57].
- **Entry 61, a save during a run.** The supervisor saved a line of the plan while an official regeneration was
  running: two markets ended up on one commit and one on another, and the run stopped. Cost: about three and a quarter
  hours of machine time [N58].
- **Entry 70, method choices after the counts.** In the campaign on long horizons the supervisor started the
  search before the required inventory and made choices for the gate after seeing the counts; the validator and the
  reviewer found them, and the choices remained only as a descriptive reading.
- **Entry 48, amendments after the data were opened.** In stage 3 the unit of the "when" label was redefined after the
  data were opened and after seeing the canaries, while the plan admitted amendments only before. The consequence is a
  limit that remains: the "when" was confirmed as a reordering on the same years, not on new data (section 8.2); the
  exam trial of 24/11 later measured it on new data, with the redefined label (section 8.9).
- **Entries 72-75, false positives and corrections.** The automatic cost check flagged as hand-written costs six
  tables that were years of history and counts [N121]; instead of adding exceptions, the author decided that the code
  should read them from files. On the same day a wrong hash was passed to the validator, which found it.

According to the project's documents, none of the errors of sections 7.3 and 7.4 changed the conclusion of a trial.
Some did, however, change the status of a measure or its value: for entry 64 the published measure of the "when"
applied to the slow system was declared invalid [N60], for entry 70 some choices remained only as a descriptive reading, for entry 48 the
confirmation of the "when" holds only as a reordering on the same years. And almost all errors were found afterwards,
by another role, and not prevented beforehand: the separation of roles worked as a safety net rather than as
prevention.

### 7.5 Models and consumption

The roles ran on different models: the design and control roles on top-tier models, execution on an intermediate
model, and for seals, final verdicts and reviews the most capable model available; when that model was not available
because credits had run out, the task was relaunched on a fallback model and the fallback was written in the report
(so also in the exam trial of 24/11, entirely on Opus 5.5: section 8.9). The model column in the ledger is filled only
from 21/10 onwards, for 3 441 rows [N112]: for the earlier trials no
source records it. As an example, the last campaign with strategy trials, of 19/11, consumed about 6.33 million
subagent tokens [N66]. Working time and money spent (data, subscriptions, model usage) are not accounted for as a
whole: some campaign summaries report single data purchases or spending caps, but there is no total; token
consumption is recorded only for some campaigns.

---

## 8. Results

### 8.1 The coverage map

The table summarises, by chapter, everything that was tested. Trials are counted as ledger rows where they exist,
otherwise as written in the reports; "reason" says why the answer is no; "power" says where power was sufficient,
insufficient or not written in the project's coverage map; the last column says what, within that question, was not
tested.

| chapter | question | what was tested | trials | outcome | reason | power | what was NOT tested |
|---|---|---|---|---|---|---|---|
| **A · Neural networks** (August-September, then 14/10) [N70] | does an LSTM network on one-minute bars predict when and which way? | LSTM chain with filters and a tree exit on gold and bitcoin; revalidation of 14 techniques; network instants against instants of a tree model | 27 rows for the chain (only 29-31/08) and 36 for the revalidation; 342 in the comparison | previously published gains withdrawn; 0 confirmed out of 14; null gross | direction slightly below chance [N143]; the predicted "energy" is known volatility | not written in the map | networks on other data (order book, trades) |
| **B · Tree models on intraday direction** (September-October) [N71] | does a GBM predict direction at 1-480 minutes well enough to pay the costs? | 1-5 minute bars; direction at the moments of a detector; ten targets; break-even map; nine indicator families; diagnosis with the full-size contract; contest of 168 targets | 192, 201, 443, 57, 312 rows and others | 0 out of 192, 0 out of 200, 8 out of 8 refuted, 0 out of 168 admitted | correct direction 49-52 % against the 51-59 % required; gross below costs even at the lowest cost; in the target contest a positive net is also given by randomly shuffled labels [N144] | insufficient in the break-even map from 240 minutes up; otherwise not written in the map | models on information other than bars and quotes |
| **C · The "when" and the staged pipeline** (October-November) [N72] | does knowing when a large move arrives, and then the direction, give a system? | detector; stages 3-6; return to stage 5; from the when to the system at 60-240 minutes and at the close; complete system on MNQ; the "when" on the 2024-2025 exam period (24/11) | 25, 484, 12, 526, 42, 6, 1 084, 227, 9 rows | the "when" is measured (AUC 0.84-0.86 on 2019-2023), almost all clock and volatility; selection refuted, 0 out of 32; no candidate; MNQ −28 029 dollars; on the exam period the "when" holds on the Nasdaq and the S&P 500 but beats the hour-plus-volatility rule by less than the useful margin (outcome negative) | the "when" is clock and volatility; the direction, where present, earns less than the cost | sufficient for four noes: indicators in the "when", selection, VIX, RVF and V direction on MES [N132]; insufficient for 354 direction rows out of 372 of the trial of 12/11 and for the system on MNQ (8 %) | stages 7-10 (entry and exit, size, adaptivity, judgement); the 2024-2025 exam period for direction, amplitude and system (the "when" on the exam period: section 8.9) |
| **D · Classic rules** (September-October) [N73] | do breakouts, momentum, trend, seasonality, mean reversion and the like pay the costs? | thirteen rule families on several futures and crypto; intraday rule factory; daily rules; overnight drift; 70 long/short rules | 1 139, 30, 14, 11, 194 rows | 0 confirmed; the overnight drift passes the exploration in 3 variants of 11 (erratum 99); the other finalists not confirmed | where the gross is positive, the cost exceeds it or the statistical criterion does not pass (section 5b); the overnight drift on SPY and QQQ has gross above cost but was never confirmed [N138] | insufficient in 842 cells out of 1 115 of the thirteen families (erratum 95) [N109]; otherwise not written in the map | variants with institutional costs; Candle Range Theory and other price-pattern rules; false breakouts (tried in December, appendix K) (section 10.8) |
| **E · More markets, trend, capital** (September-November) [N74] | does a basket of markets or a longer horizon change the answer? | baskets of micros; trend on 13-49 markets; edge map on 7 futures; rebalancing of commodity indices; long horizons; commodity families; position sizing of the slow system | 11, 7, 27, 577, 2, 27 rows; 0 run in the long horizons | no selectable market; trend not distinguishable from staying long; capital gate not passed | NQ at 240 minutes: net +3.4 basis points, p 0.06, which falls with other methods (section 8.7) | insufficient: NQ at 240 minutes (about 18 years of signals would be needed), trend on micros (15-17 % [N96]), long horizons (247 cells out of 292 below 60 %), commodities (at most 36 % [N97]) | trend on 20-30 markets (not operable with the capital) |
| **F · High frequency and quotes** (September-November) [N75] | at 1-240 minutes, or on the single trade, is there a direction? | convolutional networks, trees, price patterns; model on the single gold trade; size imbalance at the top level of the quotes; limit orders | 96, 3, 1, 24 rows | 0 out of 96; the top level of the quotes at chance level: 50.11 % against a break-even of 52.9 % on the realised move at the moments of the "when" (the most moving tenth), p 1.000 [C244] [N142] (the source also writes 50.86 % and p 0.985, on the width of the barrier, the form superseded after erratum 40) | correct direction 48.5-52.5 %; in the 84 trials on the barrier, which there is the label itself (form admitted by erratum 40), against 51.6-56.1 % required; in the 12 trials on quotes the label is the sign and the thresholds, from 56.1 to 73.5 %, are on the expected amplitude, the superseded form [N142] | insufficient for limit orders; otherwise not written in the map | full book, millisecond trades |
| **G · Order flow** (October-November) [N76] | do imbalanced aggressive trades anticipate the price? | Solana and Dogecoin perpetuals on Binance; large trades at 15 and 60 minutes; depth within ±1 % | 12 rows (0 examined); 3 cells on 19/11 | two cells do not pass, one not examined | gross −0.18 and +0.47 basis points against about 10 of cost | insufficient: 9-28 % in the October perpetuals, 48.5 % the 60-minute cell of 19/11 | flow on CME futures (section 8.4) |
| **H · Options** (September-November) [N77] | does buying or selling volatility, or using the "when" with options, pay? | options on gold; volatility premium on Cboe indices; XSP and VIX options; same-day expiry options at the moments of the "when" | 12, 3, 21, 146 rows | volatility premium present but not an advantage; "closed, without edge" | realised move 0.81 of the priced one against a break-even of 1.0155 | realised 27 % for the "when" with options; otherwise not written in the map | real option prices (estimated from the VIX) |
| **I · Crypto, direction** (September-October) [N78] | do direction models on bitcoin, ether and other coins beat staying long? | daily GBM and logistic regression; wide exploration; money-weighted targets; edge map with Binance costs | 210, 96, 366, 44, 128 rows | 0 out of 42, 0 out of 84, 0 out of 84; 0 in confirmation | they do not beat always staying long; direction at short horizons present, and it passes the campaign's correction, but gross +0.34 against about 2-3 basis points of cost | not written in the map | blockchain data; crypto futures as a professional client |
| **J · Carry and funding rate** (October-November) [N79] | does collecting the funding rate of perpetuals earn more than the risk-free rate? | strategies on a crypto exchange (4/10); rate used in reverse; collecting the rate on BTC, ETH, SOL with twelve variants (19/11) | 6, 2, 12 rows | 12 variants out of 12 do not pass the account criterion; it is not a statistical refutation | two variants above the T-bill over two years but not after removing a quarter; the trial of 19/11 is a widened replica of the one of 4/10, with 20 months out of 24 in common, not a second independent no [N131] | insufficient at 1× leverage (at most 0.3 %); at 3× leverage 86 % only with the most favourable rate, 11 % with a rate close to the observed one [N131] | other exchanges, less frequent rebalancing, resting orders |
| **K · The slow system** (September-October) [N80] | does a long position with regulated risk satisfy an investment criterion? | volatility target of 10 % a year with monthly rebalancing on ES and gold; portfolio of volatility-managed ETFs | 3, 17 rows | ES passes, gold at the limit, bitcoin withdrawn; the ETF portfolio does not beat the fixed 60/40 significantly | it is market exposure, not an advantage (section 8.3) | not computed: criterion without a null hypothesis | — |
| **L · Information other than price** (19-20/11) [N81] | do CFTC positions, announcement days, auctions, the futures curve predict? | 1 087 rows already in the ledger reread by class; 127 source-market pairs mapped; power of ten trials with a sealed yardstick | 1 087 reread; 10 declared, 0 started | no trial at 60 % power | the outcome depends on the reduction of the published effect to 42 % | insufficient: no trial at 60 %; the highest, a composite, 19.6 % | 71 pairs without an estimate; the step with prices |
| **M · Extension: trade volumes** (26/11) [N195] [N198] | does the imbalance of aggressive trades add direction on MNQ at 5-60 minutes, enough to pay the costs? | power only, before buying the trades: 12 cells in phase A, 8 questions in phase B | 8 rows, 0 run | closed for power; V-5 for the data budget | the effect at minutes is small; at 5 minutes the direction question reaches 62 %, but paying the costs has power 0 and the data cost 30-60 times the budget | insufficient: 62 % only for V-5 direction (closed by the author without purchase), the others at most 2.3 % | the trades themselves; MES; volumes on the exam period |
| **M · Extension: days to months** (26/11) [N196] [N198] | is there a direction at days to months on long histories that beats staying long? | power only: trend, rotation of sectors and countries, ADX and DMI on the French data from 1926 and long indices | 7 rows, 0 run | closed for power; ADX, DMI and ETF flows not computable | 12 sectors with correlation 0.83: a century is worth 1.2-1.4 independent markets; effect reduced to 42 % | insufficient: G1 1.2 % (38.5 % without decay), the others at most 1.3 % | ADX and DMI with highs and lows (no free source); ETFs since the 1990s |
| **M · Extension: coverage pass** (26/11) [N197] | which lines are left without a trial, and could any be run? | 35 lines reviewed: status, reason, what is needed, cost | 0 | no line at 60 % power; no trial proposed | data paid for, or power too low at the cumulative threshold | insufficient: the closest, weekly ETF flows, about 38 % only in the most optimistic case, and not causal | the 35 lines of the pass |
| **M · Extension: full-size contracts and capital** (26/11) [N200] [N201] [N202] | with capital up to 250 000 francs and full-size contracts, does a rule already measured pay? | costs and capital per contract; scenario on 1 424 recorded gross results; power of 3 candidates | 3 rows, 0 run (the scenario is not a trial) | 313 rows of 1 349 with positive net at the point, none had passed its own criterion; 3 candidates not examinable; closure clause triggered | the full-size contract saves a fraction of a basis point on the indices; candidates' effects 2.8-5.6 times below what 60 % needs | insufficient: 0.07-2.1 % | the exam period 2024-2025 (block 4 not started) |
| **M · Total closure: brokers** (27/11) [N207] [N208] | with the cheapest broker that publishes its price list (Swiss access not verified), does any rule already measured become profitable? | table of broker costs (documentation); scenario recomputation with zero commission on 1 349 recorded gross results; power of 12 candidates | 12 rows, 0 run (the recomputation is not a trial) | with the cheapest broker nothing changes: 36 rows change sign (at most +0.6 basis points), none had passed its own criterion; 12 candidates not examinable | exchange fees and spread are the same for everyone and the commission is worth about a tenth of a basis point | insufficient: 0.002-0.012 % | crypto (Swiss access not verified, spread not published); US brokers whose country is not verified |
| **M · Total closure: options** (27/11) [N209] | does a straddle bought only at the alarms of the "when" pay after real costs? does selling volatility stay positive with real prices? | power only, before buying: O1 and O2 on three markets; quotes of the sources | 6 rows, 0 run | not bought (0 euros); O1 and O2 not examinable | about 20 000 alarm sessions per market would be needed, against 414-917 | insufficient: O1 0.02-0.09 %, O2 below 0.01 % | volatility selling net of the cost of the tails (items not in the cost file) |
| **M · Total closure: coverage** (27/11) [N210] [N211] [N212] | does every line of the study have a state? | 112 lines with state, reason and source; power of the four questions never tried (exits, filter, exposure, combination) | 20 rows, 0 run | 54 proved, 40 not examinable, 18 out of reach, 0 without a state; clause triggered | literature effects below the cost, or power below 60 % | insufficient: none at 60 % with the yardstick (the confidence filter, 59.96 % without decay) | the 18 out-of-reach lines (appendix H) |
| **Z · Never run** [N82] | — | cells declared in the plans and never run | 340 rows (up to version 2.2.0: 283 without a date plus 1 sealed and never launched, erratum 96) | they count in N with p = 1 | data not in house or no market selected | — | — |

The rows are taken, in abbreviated form, from the project's coverage map and its addition of 20/11; the four "M" rows
of the extension are added in version 1.3.0 (section 8.10) and the three of the total closure in 2.0.0 (section 8.12). In some places the
sources do not agree on the count (for example the trial "from the when to the system" declares 506 trials, the ledger
has 503 with a p on 1 072 rows, the verdict speaks of 494 rows with a p in the decisive blocks) [N4]; the report gives
the ledger number where there is one and flags the difference in the accompanying file.

### 8.2 The "when"

The project's main positive result is modest. The "when" model of stage 4 predicts whether
in the next 30 minutes a move of at least 0.75 times the typical amplitude will arrive, without saying which way. Its
AUC is 0.864 on the Nasdaq, 0.853 on the S&P 500 and 0.839 on gold, as the mean of five test years from 2019 to 2023
[N14] [N187]: it is the value of the model with the two partner-market columns made causal (erratum 83), equal to the
third decimal to that of the model frozen at the closure of the stage. In the 10 % of moments in which the frozen model
is most confident the large move arrives 91-97 times out of 100, against 42 % on average [N83]; this measure, and that
of the indicators below [N84], are of the frozen model and were not redone with the causal columns. On the 2024-2025 exam period, tested once after the closure, the AUC is 0.886 on the Nasdaq, 0.895 on
the S&P 500 and 0.815 on gold (section 8.9) [N178].

Four limits reduce its value.

- **It is almost all clock and volatility.** The columns that matter are the typical volatility of that hour, the
  volatility of the last 30 and 120 minutes and the minutes since the open and to the close. Technical indicators add
  from +0.001 to +0.0025 of AUC: real, but small, and below the threshold of +0.015 written beforehand, so stage 4 on
  indicators is refuted [N84].
- **The naive benchmark came only at the end.** Up to the closure no project document measured the AUC of a
  time-of-day-only model; the only measure said that, on the move of the chosen moments, the model adds 5-13 % beyond
  the hour [N85] [N147]. In same-day expiry options the "when" does not beat "time of day plus 5-day volatility":
  +0.06 % on the S&P 500 (interval from −4.2 to +4.9, p 0.49), −2.4 % on the Nasdaq, −0.2 % on gold [N147]. The exam
  trial of 24/11 measured two simple benchmarks on 2024-2025: the model beats the time-of-day table alone by 0.025-0.046
  of AUC (H3 confirmed only on the Nasdaq; on the other two power below 60 %), but the hour-plus-volatility rule only by +0.0029 on the Nasdaq and +0.0046 on the S&P 500, below the useful
  margin of 0.01, and by +0.0135 on gold (section 8.9) [N179].
- **The direction is there, but it does not pay the cost.** Stage 5 confirmed as discovery, on the same years
  2019-2023, a 30-minute direction in 3 cells out of 7 (Nasdaq and gold), with AUC between 0.53 and 0.56 and about
  1.3-2.1 points more correct directions on large moves than the most frequent direction [N130]. At 30 minutes,
  at the most moving moments, break-even requires 52.1 % correct directions on the Nasdaq and 53.8 % on the S&P 500 [C98] [C113]; on gold at
  15 minutes, on the signals of the detector's top decile, 57-60 %, against a direction measured at the moments of the "when" of around 51 % [N86]. In amplitude, on
  the Nasdaq the direction chosen by stage 5 earns 0.015 amplitude units per trade (95 % interval from −0.12 to +0.15,
  not distinguishable from zero) against
  a cost of about 0.26 units [N49]. The trade selection of stage 6 found no admissible cell
  out of 32 [N116]. Stages 5 and 6, like the trial "from the when to the system" and the complete system on MNQ
  (section 8.6), were computed with the frozen model and its 59 columns, two of which have the defect of erratum 83: on
  these downstream results the effect of the correction is not measured (it was measured only on the "how much" model
  M59, errata 83 and 85). Used without direction, with same-day expiry options, the realised move is worth 0.81
  (interval from 0.76 to 0.86) of the one estimated in the price, against a break-even of 1.0155, with realised power of
  27 %: the sealed wording is "closed, without edge", that is no edge shown with the free data, not edge
  ruled out [N87].
- **Tested on new data only after the closure.** The unit of its label was redefined after the data were opened
  (section 7.4), and the remeasurement confirmed it only as a reordering on the same years. The test on new data came
  on 24/11, on the 2024-2025 exam period, with the redefined label: the model holds (H1 confirmed on the Nasdaq and the
  S&P 500, INCONCLUSIVE on gold), but the outcome is negative because on the Nasdaq and the S&P 500 it does not beat the
  hour-plus-volatility rule by a useful margin (section 8.9) [N179] [N182].
- **Literature not read.** The literature on the intraday periodicity and persistence of volatility, which says how
  much of this result was already known, has not been read: it is listed as a known gap in
  [`VERIFIED_REFERENCES.md`](VERIFIED_REFERENCES.md), "Known gaps, not read".

### 8.3 The certified slow system

The only rule the project certified is a slow system called "long per underlying": staying long on a future, with the
position scaled so that expected volatility is 10 % a year, rebalancing at month end. The criterion, declared by the
author, was net after costs above zero and at least half the months positive. The certified numbers are in a single
file, recertified with the official costs on 09/10, on the window from 2010-06-08 to 2026-05-29, 192 months [N89].

| | cumulative net | positive months | Sharpe | always staying long, exposure 1: net · positive months · Sharpe |
|---|---|---|---|---|
| S&P 500 (ES, traded as MES) | +246.8 % | 66.7 % | 0.70 | +598.8 % · 66.7 % · 0.79 |
| gold (GC, traded as MGC) | +108.2 % | 50.0 % | 0.45 | +150.2 % · 52.1 % · 0.42 |

Sources: [N5] [N6] [N88].

The limits must be read together with the numbers.

- **It is not an advantage over the market.** There is no prediction or timing: one collects, and suffers, the course
  of the market with the size regulated on risk. "Certified" means a written rule, reproducible numbers and a criterion
  met. The criterion did not require beating always staying long, and in fact the system earns less: +246.8 %
  against +598.8 % on the S&P 500 and +108.2 % against +150.2 % on gold. The two nets are however at different risk:
  the system scales the position to a volatility of 10 % a year, always staying long has exposure 1. At equal risk the
  comparison is the Sharpe: 0.70 against 0.79 on the S&P 500 and 0.45 against 0.42 on gold, without an interval or a
  statistical test on the difference [N88].
- **It is outside the method.** The rule was certified on 13/09 with a criterion declared by the author, without a
  sealed plan, null hypothesis, power or validator verdict: the certification is a decision of the author, not an
  outcome of the method of sections 6.2-6.8 [N140].
- **Gold touches the criterion, it does not exceed it.** The positive months are exactly 50.0 %: the configuration file
  says that the "≥ 50 %" criterion is touched, not exceeded with a margin, and that it is not presented as "passes" [N5].
- **Bitcoin is withdrawn.** With the official fee of the micro bitcoin the positive months fall from 52.5 % to 48.2 %,
  and that contract cannot be traded by a retail client of IB UK [N90].
- **It is not a test on new data.** Rule and parameters were frozen before the single reading of the held-out
  period, but the certified numbers are on the same history on which the rule was written, without a null hypothesis or
  power calculation. The held-out period (70 days, from 2026-06-01 to 2026-09-04) gave +0.7 % on the S&P 500 and
  −1.0 % on gold: it neither confirms nor refutes [N92].
- **With the project's capital it cannot be executed as certified.** With whole contracts and 10 000 dollars the rule
  is in position on 52 % of days on the S&P 500 and 43 % on gold, and the positive months fall to 36 % and 25 %
  [N91]. The system is not operational with real money: the configuration declares it not deployable and the link to a
  real account does not exist [N93].

### 8.4 The things not tested

The map also says where the work did not reach. The main items:

- **Order flow on CME futures.** The full order book and millisecond trades on MNQ, MES and
  MGC were never bought nor measured at the scale of the literature. A pilot on the micro Nasdaq (October 2023, 17
  days, logistic regression on bars with and without flow) was written as a draft and never sealed: the power
  computed before the data gave a probability of "yes" of 0 % at every horizon, with a cumulative N of 1 351 and a
  threshold of 3.70·10⁻⁵ [N94]. The pilot's N is the count of its plan: 1 336 rows already in the Nasdaq perimeter,
  counted with two multi-instrument rows that the exact perimeter excludes, plus the 15 the pilot would have added; the
  pilot did not start and added no rows, and the perimeter at the closure of 22/11, 1 335, included a row that entered
  later (the perimeter of 24/11, 1 338, also includes the three rows of the exam trial; with the rows of 25-26/11 it is 1 351) [N94] [N8]. A trial of flow as direction within the return to stage 5 was never run, with
  power of 54.8 % and 6.4 % [N95]. At that scale physical proximity to the exchange servers and member fees would also
  count, out of reach for a retail trader.
- **Trend on 20-30 markets.** With 15 000 Swiss francs 3 contracts in 2 asset classes fit, and power is
  15-17 % against the 60 % required [N96]: the capital gate closed before a single return was read.
- **Commodity families.** The 15 commodities together are worth about 2.7 independent bets at 5 days; the
  deciding lower bound is 2.56 against a threshold of 3.63, so the phase with the models did not start; the single
  market on a long history has power of at most 36 % [N97].
- **Long horizons.** Of 448 cells surveyed, 292 were new or to be redone; 247 of these did not reach 60 %
  power even against a minimum Sharpe of 0.5, and among the others the capital removed silver and the costs the
  government bonds [N98].
- **Information other than price.** Of the 127 source-market pairs mapped, 71 have no estimate (59 without
  a usable number in the works read, 12 with the work not read); of the ten trials that competed none reaches
  60 % with the sealed yardstick [N11]. Without the reduction of the effect to 42 %, the composite trial would have been
  between 59.3 % and 72.9 %, straddling the threshold [N11]: changing the yardstick after seeing the table would mean
  choosing it on the results, and it was not done.
- **The top level of the book on crypto and the 60-minute cell of the crypto flow**, not examined because of power
  of 48.5 % [N99].
- **Agents that trade on news.** A language model has already "read" the sequel of past news: a
  test on the past would measure its memory, not its ability to predict. A forward test would be needed, which was
  only proposed.
- **The strategies of the literature catalogue.** Of the 17 families of the catalogue of 06/10 never tested but
  testable, 16 were excluded by a filter without a trial (effect not comparable or negative, capital, products, outside
  the perimeter); the only one left, front-running the rebalancing
  of commodity indices, was tested (chapter E) [N165].
- **Quote imbalance with the "when" of the staged pipeline, and the spread alone as a direction rule.** Never
  tested: the imbalance was tested only with the detector of 14/10, the spread only as an input of a model;
  the mean imbalance of the last 15 minutes on the Nasdaq was never run, closed by the closing rule and
  not by the data [N166].
- **The risks that the account of collecting the rate does not see.** Failure or freezing of the exchange, de-pegging of
  the stablecoin, forced closing of the leg in profit, access from Switzerland and tax, franc/dollar exchange rate,
  one-off costs, exchange rules that change: none enters the account [N167].
- **Stages 7-10 of the pipeline**, never reached, and the **2024-2025 exam period** for everything that is not the
  "when": direction, amplitude, gain, costs and system on the exam period remain untested. Only the "when" model was
  tested on the exam period, on 24/11, after the closure of the research on 20/11 (section 8.9).
- **The lines of the extension of 26/11**: the trades with their aggressive side on MNQ (never bought), direction at
  days to months on a century of sector data, and the rules already measured with full-size contracts were examined
  only for power, before any data; no trial was run (section 8.10).

### 8.5 The closing rule

Before the last trials the author had written, in the instruction given to the agents, a clause: if the three final trials (collecting the
funding rate on crypto, order flow on crypto, top level of the book on the micro Nasdaq) had not
passed or had not been examinable, the search for an edge would be closed entirely, without variants of
coin, threshold, horizon, market or exchange. The condition occurred on 19/11 [N12] [N33]; a last campaign on
information other than price, with a similar clause, closed on 20/11 [N34]. It was not the first closure: the
search had already been declared closed on 05-06/10 and on 16/11, and then reopened [N25] [N118]. This time the rule
was written before the data. "Closed" remains a decision taken with a rule, not the proof that an edge does not
exist. A third clause, sealed before the last campaign of the extension on capital and full-size contracts, triggered
on 26/11 and extends the closure to every capital up to 250 000 francs (sections 8.10 and 8.11) [N199].

### 8.6 The complete system on MNQ

The last intraday strategy trial was a complete system on the micro Nasdaq, tested only once on the
years 2020-2023 [N136]. Thirteen long and short strategies, in 124 configurations filtered by the "when" model, with
exits at 60, 120 and 240 minutes and at the close of the session; each month an adaptive layer, looking at the twelve
previous months, chose the best configuration of each strategy and kept at most the three strategies with positive
net, one micro each. The layer had no free parameters, and it was redone from scratch in each of the 49 999
replicas of the null hypothesis [N3] [N136].

| quantity | value |
|---|---|
| net 2020-2023, one micro per active strategy | −28 029 dollars |
| positive years | 1 out of 4 |
| mean gross per trade | −1.29 bps |
| always staying long on the same trades | +3 675 dollars |
| mean net in the replicas of the null hypothesis | −12 189 dollars (standard deviation 18 186) |
| p of the system | 0.81 |
| power against the effect sought | 8 % (54 % against a doubled effect) |

Sources: [N3] [N136].

The gross is negative before costs, and the system does worse than always staying long on the same trades. The mean
of the null replicas, −12 189 dollars, is almost all cost: a system without skill, with the same selection rules,
loses the costs on average, and to pass the net would have had to exceed about 18 581 dollars [N136]. The effect sought
was a strategy of the basket with an advantage d = 0.05 per trade (mean gross divided by the standard deviation),
taken from the literature on intraday momentum and reversals; against this effect the trial had a
power of 8 %, and it was run below the 60 % threshold by written order of the author (section 10.2) [N3] [N136].
The validator's verdict is INCONCLUSIVE: "not detected", not "absent". The filter was the frozen "when" model, with the
two non-causal columns of erratum 83; the effect of the correction on this system is not measured.

### 8.7 The cases closest to a yes

No trial gave an edge, but some came closer to it than the bare count of noes says. They are listed
here, each with the reason why it is not an edge.

- **The 30-minute direction of stage 5.** Confirmed as discovery in 3 cells out of 7 on the years 2019-2023 [N130]; in
  amplitude it earns 0.015 units per trade against a cost of about 0.26 [N49], and it was never tested on new data. It
  was computed with the frozen "when" model (erratum 83): the effect of the correction on it is not measured.
- **The breakout played in reverse on the Nasdaq.** At 30 minutes, with the full-size contract and the spread at the
  floor, the net is +0.95 bps with the lower bound at +0.19; but the positive half-years are 8 out of 12 against the 9
  required, the report writes that it does not beat "always long", and the full-size contract requires about ten times
  the capital of the micro. The trial was an exploratory diagnosis, on the validation set only [N137].
- **The overnight drift on SPY and QQQ.** Gross from 3.2 to 5.9 bps per night against a cost of about 2 [C281] [C282],
  annual net from +1.2 % to +7.9 %; three variants pass all the exploration criteria; the verdict published up to
  version 2.2.0, 0 out of 11, was wrong [N138] (erratum 99). They were never confirmed, and against buy and hold at equal
  volatility the difference cannot be told from zero.
- **Collecting the funding rate on KuCoin.** In the trial of 4/10 it earned +3.61 % a year above the T-bill, with
  an interval from +0.46 to +7.52; it was not counted because the exchange of the verdict, fixed in the sealed plan, was
  another one (Deribit, +0.03 %) [N139]. The replica of 19/11, on Binance, does not pass (chapter J).
- **The best net on MNQ in the target contest.** +4.47 bps per trade, but randomly shuffled labels gave
  +5.52: the net did not come from the model [N144].
- **NQ at 240 minutes on the full history.** Net +3.4 bps, p 0.06, but confirming it would require about 18 years of
  signals [N74]. Remeasured with the gold method the net on all rows is +3.51 bps (interval from −0.64 to +8.19)
  and the edge on accuracy is +2.1 points on all rows, +0.1 points in the variant trained only on the moments
  of the detector; with the S1 system the net is −0.05 bps (interval from −4.0 to +3.8)
  [N141].
- **The opening range breakout on NQ and NG.** The highest gross exceeds the cost, but the trial's criterion does not
  pass in any cell (section 5b) [C192] [C247].
- **The R3.4 carry on 49 futures.** The sign of the 90-day carry has a net Sharpe of 0.82 (interval from 0.25 to 1.43)
  in exploration and of 0.81 (from 0.36 to 1.26) in confirmation A on 1990-2009, a period never read, with p 0.001
  against both null hypotheses and all five criteria; in confirmation B on 2022-2025, on 29 instruments never read, it
  falls to 0.14 (from −0.93 to 1.20) and fails three criteria. Two reservations of the source: the rule had been rejected
  on the fourth criterion in exploration and reached confirmation by decision of the author, and the universe of the 49
  futures was chosen in 2026, with a survivorship effect that inflates the first confirmation and cannot be recomputed. For the sealed rules
  the line is closed, and below 100 000 dollars it is not operable [N159].
- **The finalists of the 70 long/short rules.** In confirmation they are not distinguishable from chance: the Holm
  corrected p is 0.0679 for the best and 0.7153 for the other [N160].
- **Money-weighted targets on crypto.** Positive net in exploration, 0 out of 2 in confirmation [N161].
- **The funding rate used in reverse on bitcoin.** Sharpe 1.12 in exploration, 0.22 in confirmation [N162].
- **Trend with listed funds since 1993.** It holds only on crypto, and out of sample its value falls from +3.2 to
  +0.45 [N163].
- **Collecting the rate in 2020-2021.** In the full history of the trial of 19/11, at 1× leverage bitcoin earns +15.6 %
  and ether +19.3 % in 2021, against a risk-free rate of 0.05 %; at 1× leverage from 2022 the excess is close to zero or negative. The
  part before 2024 is only descriptive, without a criterion or p, and is not a result [N164].

None of these cases is a confirmed edge: where the trial had a gain criterion written beforehand, it did not pass it
(except the overnight drift, which passed the exploration and was never confirmed, erratum 99), or (KuCoin) it was not the cell the plan made count; the direction of stage 5 passed its own, which required information and not money. Almost all are on the same years
looked at by all the trials; some had a confirmation on a window kept closed (2023-09-28 → 2025-09-28 for
the October campaigns, then read several times; 1990-2009 for the R3.4 carry): none passed it with the criterion of its
own plan, except the first confirmation of the carry, which failed in the second [N160].

### 8.8 The capital each family requires

The question was posed for an account of 10-15 thousand Swiss francs [N35], as a condition until 17/11 and reported
apart from then on; at the closure the author reads it as an example of a realistic account, not as a ceiling
(section 3.1). Appendix G gives, for each of the 64 rows of
the coverage map and of the families added later, the minimum capital to trade the family, in the order of magnitude
written in the project's documents, and whether an edge was found. In no row is there an edge [N150]. The map
counts 58 rows, 57 lines of work in 11 chapters plus the one of the cells never run; 52 distinct rows have at least one
trial run (53 also counting the row that repeats another), and with the five on non-price information, added on 20/11, the rows become 63 [N158]. They are a
grouping different from the 47 families of the gross table (section 1): the same ledger, divided otherwise.

The capital is measured for the whole family only in 7 rows; in 18 there is only the capital to hold one contract
of the instrument with the project's sizing rule, about 6 thousand Swiss francs for an MES, 9 thousand for an MGC and
11 thousand for an MNQ, from 62 to 114 thousand for the corresponding full-size contracts; in 2 there is another
measure (no minimum per contract on Binance crypto, the risk of a single trade with options); in 34 it is not written,
in 2 the instrument cannot be traded from a retail account of IB UK and in one it is not relevant [N151]. Only one line
stopped for capital before the returns: trend on a portfolio of micros, where at 15 thousand Swiss francs two of the
three necessary market classes fit and power stays at 15-17 % [N152]. Long horizons stopped for
power; capital, separately, says that with 15 thousand Swiss francs no micro on gold, S&P 500, Nasdaq-100, crude oil
and silver can be held at a horizon of days [N153]. The complete system on MNQ had, with one micro per strategy, a
maximum drawdown of 29 137 dollars, more than the account itself [N154]; for the certified slow system, at 25 000
dollars 8.1 % of months stay without MES contracts, at 50 000 none [N155]. The capitals for one contract use the IBKR
margin page saved on 16/10/2026; the IB UK page read on 22/11/2026 gives lower margins for some contracts
(MNQ, GC) and higher ones for others (ZN, ZB, M6E), and the table does not recompute them [N156].

### 8.9 The "when" on the 2024-2025 exam period

**Addition of version 1.1 (24/11/2026).** After the closure the author authorised one single new trial: the stage 4
"when" model (section 8.2) on the exam period kept closed, compared with two simple rules. It is a confirmation trial,
not a discovery trial, and the search for an edge stays closed: the trial does not measure direction, gain, costs or a
system.

**The question.** Does the model, frozen as it was at the closure of stage 4, hold on rows the pipeline has never read,
and does it do better than a time-of-day table and than an hour-plus-volatility rule? The three hypotheses, for each of
the three markets: **H1**, the AUC of the model on the exam period exceeds 0.80 (by the sealed plan H1 answers "the
model does not collapse on new data", not "the model is good": the threshold of 0.80 is 0.04-0.06 below the means of
the folds); **H2**, the model beats **R2**, a
logistic regression on three variables (the historical frequency of the label at the time of day, the volatility of
the previous 30 minutes and the amplitude of the last 15 minutes); **H3**, the model beats **R1**, the historical
frequency of the label by day of the week and minute of the session. R1 and R2 are estimated on the same training years
as the model, 2017-2023; the delegation said "only 2019-2023", and that literal reading, measured as information without
a verdict, gives advantages of the model over R2 of +0.0026, +0.0047 and +0.0129, on the same side of 0.01 as the main
measurement [N191]. The model is retrained once (in the end twice for the 2024 fold: see below), with the frozen procedure, on 2017-01-01 → 2023-12-25, and is measured on
2024-01-01 → 2025-09-26 (last available bar) on MNQ, MES and MGC, with the research series of the full-size contracts
NQ, ES and GC: nine p-values, p from the bootstrap over whole sessions with 99 999 replicas [N168] [N170].

**The authorisation, and what stayed closed.** The author authorised the opening of the exam period only for this trial
and only for the columns of the "when", with two written questions on the morning of 24/11: the volatility columns of
bitcoin, crude oil, the US ten-year note and the euro and of the other two markets of the trio that the model uses, and the in-memory computation of the "how
much" as an ingredient of one column, without writing or measuring it ("Yes, (a) and (b)"); the bars of the full-size
contracts instead of the micros, and the discarding, without writing them, of the direction by-products of the label
computation ("Yes, both") [N169]. What stayed closed: direction, gain, costs and system on the exam period, the raw bars
of the external instruments, the confirmation data from 28/09/2025 (never converted: this is why the window stops at
2025-09-26 and not at the 31/12/2025 of the delegation), the broker files of the closed period, the 2026 auction data
kept in quarantine [N168] [N169].

**The plan, sealed before the data.** The plan fixes the thresholds: H1 passes with the p below Holm and an estimate of
at least 0.81; H2 and H3 require an advantage of at least 0.01 of AUC; the trial is a success only if H1 and H2 are
confirmed on at least two markets out of three; below 60 % power the maximum verdict is INCONCLUSIVE [N170]. The power
computed on the years 2019-2023, before the seal, showed that with the rules of the second draft success was impossible
before starting: the model's advantage over R2 had been between +0.004 and +0.009 of AUC on the Nasdaq and the S&P 500
and between +0.006 and +0.014 on gold, and the power of H1 against the weakest year was about 0 % on the S&P 500 and
28 % on gold [N171]. The author decided two rules, after seeing the 2019-2023 folds and never the exam period: the
power of H1 is computed against the mean AUC of the folds (0.86, 0.85, 0.84), not against the weakest; and H2 is
**refuted** ("does not beat the simple rule by a useful margin") if the 95 % interval of the advantage lies entirely
below 0.01, even when the advantage is above zero [N171]. Without the second rule the outcome would have been
UNCERTAIN in all five years 2019-2023, with an estimated probability of success of about 0.6 % [N171]. The plan writes
at its head, before the seal, the expected outcome: on the folds the advantage over R2 was below 0.01 in 13 market-years
out of 15, hence "the model holds, but beats the simple rule by less than 0.01", outcome of the delegation NEGATIVE; and
H3 has a maximum verdict of INCONCLUSIVE on MES and MGC for power [N172].

**The stop before the opening and the amendment.** The first execution stopped before reading a single row of the exam
period, for four reasons [N173]. (1) The causal audit found a look-ahead in 2 of the 59 columns of the frozen model,
the 1 380-minute volatilities of the two partner markets (`x_rv1380`): the partner's row could be a filled minute of a
gap still open at the decision instant, in 0.14-1.07 % of the 2017-2023 decision rows (erratum 83). (2) A null-world
canary (CM-b) did not pass on any market, because it was measured on the wrong scale. (3) A canary (CC-e) could not be
run without holding rows of the exam period in memory. (4) A start-up check looked for the wrong fingerprint of the
study's tag: a one-line error. The author chose "amendment and rerun". The two columns were made causal, the model
retrained, and the effect measured on the years already read: the stage 4 AUCs change by at most 2.6·10⁻⁴ per fold,
with means 0.864111, 0.852780 and 0.838706 against 0.864193, 0.852708 and 0.838706 of the frozen model; to three
decimals the number of section 8.2 (0.864, 0.853, 0.839) is the same for the two models [N174] [N187]. A critical
review of the amendment found that two other canaries, CP-a and CP-c, were written with a wrong scale. CP-a was sized on
the error of the model-minus-rule pair: in the short measurement its planted effect sat at 1.9-3.2 deviations instead
of the about 7 expected, and it could not pass [N175]. CP-c was sized on the error of the model's AUC: it sat at 4.3-4.8
deviations, and on gold it would have failed about one time in four [N189]. Both were rewritten after that short
measurement, saying so, and calibrated on the canary's own error with 2017-2023 data. The amendment lists 25 changes to
sealed criteria, and not all are neutral corrections: the stop criterion on the contract roll was relaxed (the label
mask may depend on the roll in the following half hour, provided the measured rows are the same for the three scores);
CC-e was replaced by a variant with a weaker guarantee; CM-b was rewritten after the short measurement; two integrity
checks (CI-b-2 and CI-e) were weakened, the first without the comparison of the calibrated probabilities, the second
with a reference that is not independent; the power was recomputed with the causal scores; the 2024 fold was trained
twice, and the first, with the frozen columns, was discarded before any read of the exam period [N193]. On the numbers
the effect is nil: the rows touched by the roll criterion are 14, 14 and 0 on the exam period, none measured, and the
power recomputed with the same rules (H3: from 32.2 to 33.2 % on the S&P 500, from 62.6 to 62.2 % on the Nasdaq) changes
no maximum verdict [N188]. The validator's first independent reading of the code said "not compliant" (one
medium-severity defect: the access log did not write the reads already done if the process stopped halfway; five low
ones). After a sealed note and a new commit, the bit-identical comparison with the previous run found three machine
fields outside the admitted list (memory peak, duration of a test, fingerprint of a file of timings only), and the trial
stopped a second time for the author; a second note, decided by the author, admitted them, and only then did the second
reading of the code say "compliant" [N176] [N193]. Amendment and notes are sealed before the opening; hypotheses,
thresholds, minimum effect and N did not change; in the end the canaries are 59 out of 59 green [N175] (erratum 84).

**The single opening.** The access log has a single start line, no rerun and no read outside the plan's list; the
latest timestamp read is 2025-09-26 [N177]. The rows measured are 40 171 on the Nasdaq, 40 116 on the S&P 500 and
39 879 on gold, in 450, 450 and 449 sessions [N177].

| market | model AUC [95 % CI] | R2 AUC | R1 AUC | H1 | H2 (model − R2) [95 % CI] | H2 | H3 (model − R1) [95 % CI] | H3 |
|---|---|---|---|---|---|---|---|---|
| MNQ (Nasdaq) | 0.8858 [0.8803; 0.8911] | 0.8829 | 0.8610 | CONFIRMED | +0.0029 [0.0018; 0.0040] | FALSIFIED | +0.0248 [0.0214; 0.0282] | CONFIRMED |
| MES (S&P 500) | 0.8951 [0.8895; 0.9005] | 0.8905 | 0.8657 | CONFIRMED | +0.0046 [0.0034; 0.0058] | FALSIFIED | +0.0294 [0.0258; 0.0331] | INCONCLUSIVE (power 33 %) |
| MGC (gold) | 0.8146 [0.8075; 0.8216] | 0.8011 | 0.7686 | INCONCLUSIVE (p does not pass the cumulative Holm) | +0.0135 [0.0112; 0.0159] | CONFIRMED | +0.0461 [0.0409; 0.0514] | INCONCLUSIVE (power 56 %) |

Sources: [N178] [N179].

**The validator's verdicts.** All nine p-values are at 1·10⁻⁵ (no exceedance in 99 999 replicas), except H1 on gold,
5·10⁻⁵ (4 exceedances) [N179]. The Holm correction over the cumulative ledger uses the Ns of the three perimeters with
the nine new rows, 1 338, 1 009 and 2 346, with a first-trial threshold of 3.74·10⁻⁵, 4.96·10⁻⁵ and 2.13·10⁻⁵ [N180]:
eight cells out of nine pass; H1 on gold does not (corrected p 0.117), and its estimate is above 0.81, so the cell is
INCONCLUSIVE [N179]. With the validator's seed the same cell would have had 1 exceedance, p 2·10⁻⁵, and would have
passed: the plan lets the executor's seed decide and asks for the disagreement to be written; the outcome does not
change [N181]. H3 on MES and MGC is INCONCLUSIVE only for power (33.2 % and 56.4 %, below 60 %); on MNQ the sealed power
is 62.2 %, 59.1 % with the effective critical value of the bootstrap [N179] [N181]. The validator recomputed labels,
causal columns, AUC and bootstrap with its own code, derived the model's scores from the saved model and calibrator and
re-estimated R1 and R2 from scratch: everything is bit-identical to the execution, the scores of R1 and R2 within
1·10⁻⁹ [N177].

**The outcome.** No market has both H1 and H2 confirmed: the outcome of the delegation is **NEGATIVE**, as written
beforehand [N182] [N172]. The cause is not a collapse of the model: **on the Nasdaq and the S&P 500 the model holds on
new data** (AUC 0.886 and 0.895, above the 2019-2023 means; H1 confirmed), while on gold (0.815, below its mean of
0.839) the trial does not decide [N178] [N187], **but on the Nasdaq and the S&P 500 it beats the hour-plus-volatility
rule by less than the useful margin**: the advantage is above zero, but the 95 % interval lies entirely below 0.01
[N178] [N179]. On gold the advantage over R2 is +0.0135 and is confirmed, but there it is H1 that does not pass the
cumulative correction. Against the time-of-day table R1 alone the model is ahead by 0.025-0.046 of AUC on all three
markets, but H3 is confirmed only on the Nasdaq: on the other two the power is below 60 % [N179]. For anyone who wanted
to use the "when" in a system, the strictest sealed reading points to **the simple rule R2** on the Nasdaq and the S&P
500: there a useful advantage of the model (at least 0.01) is refuted, although an advantage above zero exists, and the
lower end of the 95 % interval of R2's AUC is above 0.80 (0.8773 on the Nasdaq, 0.8847 on the S&P 500); on gold it is
not (0.7933) [N182]. The reading says which score to use, not that a system earns money: no gain was measured. Among
the descriptive measures, without a verdict, the model's AUC is lower in 2025 than in 2024 on all three markets (on
gold 0.8334 and 0.7865) [N183], and on the Nasdaq, in the 14:00-17:00 New York band, R2 is above the model (0.7438
against 0.7419) [N192].

**Limits.**

- **The exam period is not virgin.** The frozen model, its columns and its label were born with the mask at 2024-01-01,
  and in this sense the trial is truly out of sample. But the plan lists 15 pieces of work that had already touched the
  period on these markets (section 10.1): among the closest, the detector and the GBM targets of 14/10 on gold, which on
  2020-2025 measured a model against clock and typical amplitude, and the margin map of 16/10 on the whole history of
  NQ, ES and GC, with a "when" detector [N186]. A positive H2, like that of gold, is therefore a confirmation of the
  frozen model on a period already looked at by nearby trials, not an independent confirmation, and it remains a
  research hypothesis [N182].
- **Model fallback.** Fable (the Anthropic model planned for plans, reviews and verdicts) was out of credits from the morning of 24/11 until 21 (Europe/Zurich time): plan, critical reviews,
  execution, code readings and verdict were done on Opus 5.5, and every file says so [N184].
- **The trial's code was written by the executor**, on the session's delegation; it is checked by the tests, by the
  validator's independent reading and by its recomputation, done by an agent of the same project (section 10.5).
- **The basis of the power of H1 was chosen after seeing the 2019-2023 folds**, like the rule that makes H2 refutable
  with an advantage above zero; both choices are the author's, written in the plan before the seal, without exam data
  [N171]. The choices matter: against the weakest year the power of H1 on the S&P 500 would have been 0.02 %, and the
  cell at most INCONCLUSIVE; against a true AUC of 0.81 all three H1 would have been at most INCONCLUSIVE (power
  9.3-9.8 %) [N190]; without the rule on H2 the outcome would have been UNCERTAIN [N171].
- **A static table against an adaptive model.** R1 is a fixed table estimated on the training data, while the model has
  columns that update with the recent history of the exam period itself; R2 does so only through its two volatility
  variables. H3 therefore measures "model with adaptive columns against a static time-of-day table"; H2 the same, to a
  lesser degree [N170].
- **One single model for 21 months.** The model is not retrained during the exam period, as the single-opening rule
  requires; a pipeline in use would retrain it, and the drop of 2025 may in part depend on this [N168] [N183].
- **The object changed slightly.** Stage 4 was not tested exactly as closed, but with the two `x_rv1380` columns made
  causal; the effect of the correction on the years already read is measured above [N174]. The downstream results
  (stages 5 and 6, the trial of 12/11 "from the when to the system", the complete system on MNQ) were computed with the
  non-causal model, frozen with its 59 columns: the effect of the correction on them is not measured (it was measured
  only on the "how much" model M59, errata 83 and 85).
- The nine rows of the trial entered the ledger (section 6.5 and appendix D) [N185].

### 8.10 Extension (November 2026)

**Addition of version 1.3.0 (26/11/2026).** On 26/11 the author reopened the study, limited to three lines that had
stayed open: the volumes of trades within the day (milestone 1), the direction at days, weeks and months on assets with
a long history (milestone 2), and a final pass over the coverage map (milestone 3). All the other lines stayed closed
[N194]. The rules were those of the rest of the study: the same ledger, and a cumulative correction that counts every
trial already run, including chapters E, K and L; power computed before the data; a spending cap of 20 euros for data,
with every purchase confirmed twice by the author; staying long only as the benchmark, never as the candidate;
execution below one second and the full order book excluded. Each milestone began with a **phase A**: literature,
draft plan and power computed before any data, by the proposer. On the same day, after the first answers, the author
added a **phase B**, in which the power of phase A was recomputed with rules written beforehand and checked by
validators with their own code, and a last campaign on capital and full-size contracts. Proposers, validators and
executors ran on Opus 5.5; the final critical review of this chapter ran on Fable 5.2.

**In one sentence.** No trial was run. Almost every question was closed for power: the power computed before the
data stayed below the 60 % the method requires (section 6.7). The direction from the 5-minute volumes reached 62 %, but
its data cost 30 to 60 times the budget and the following delegation excluded purchases, so it was closed for the data
budget. For three questions (ADX, DMI and the weekly ETF flows) the power could not be computed. The closure clause
written and sealed before the last campaign triggered (section 8.11) [N198] [N199] [N202].

**Milestone 1: trade volumes on the micro Nasdaq.** The question: does the imbalance between aggressive buying and
selling add direction beyond prices, from 5 to 60 minutes, enough to pay the costs? A trade is aggressive when it
crosses the spread; the trade-by-trade data with this side (the `trades` schema of the vendor) had never been bought
by the project. The expectation, written beforehand, was low: in the literature the imbalance explains the price at the
same moment and predicts little afterwards. The plan was to buy only the MNQ trades of 2019-2023 and to compare a model
with and without volumes. Power was computed before any purchase, from the one-minute bars already in house. In phase A the draft plan had
three questions at four horizons, 12 cells: the direction AUC with and without volumes; the share of correct directions
against the break-even that pays the costs; and whether the volumes improve the "when" over the hour-plus-volatility
rule. Against the effect assumed in phase A all 12 cells were below 60 %, but only for the second question did that
effect come from the literature: for the other two it was a hypothesis of the proposer without a source. At the
project's useful margin of 0.01 of AUC two cells at 5 minutes passed 60 % (79.2 % for the first question, 99.9 % for
the third), but fell to 27.6 % and 25.6 % in the prudent limit of the same draft [N195]. The data were
estimated at 630-1 265 dollars (about 950 in the central case), 30 to 60 times the budget; 20 euros would have bought
about one month, with power of at most 0.9 % [N195]. By the rule of the delegation (no purchase below 60 %), nothing
was bought.

**Milestone 2: direction at days, weeks and months on long histories.** The question: is there a predictable
direction at days to months that, after costs, beats simply staying long or holds up against it, on many assets and
with enough history to have power? The data were free and long: the sector and country portfolios of the Kenneth French
Data Library, daily from 1926, and indices with a long history; the stretch from 2015 was kept as exam. The questions,
declared beforehand: **G1**, the trend of the single asset (sign of the 12-month return, or price above its 10-month
average); **G2**, rotation into the strongest of a group (G2a sectors on the 12-month return without the last month,
G2b the strongest sectors, G2c the strongest countries); **G3**, direction with the ADX and DMI indicators; **G4**,
an exit on the exhaustion of the trend. ADX (average directional index) measures how strong a trend is, and DMI
(directional movement indicators, +DI and −DI) which way it goes; both are computed from daily highs and lows. The comparison was staying long and a null with the same exposure. Phase A
power in the central scenario: G1 30.3 %, G2b 23.3 %, G2c 9.5 %, G2a 1.2 %, G3 2.1 %, G4 0.5 %: no question at 60 %
[N196]. G3 and G4 cannot be run as written, because the French data have no daily highs and lows. The exam stretch from
2015 had already been read by earlier campaigns for the US market, Japan, Germany, the United Kingdom and the ten-year
bond; one annual 2025 row of the 12 US sectors was read by accident, and this is declared.

**Milestone 3: the final coverage pass.** For every line still without a trial, one row: status, reason, what would be
needed, estimated cost. There are 35 lines, 2 of them excluded by the delegation (full book and execution below one
second). 13 can be done with free data or data in house, plus 2 in part. None has a plausible power of 60 % at the
threshold of the cumulative Holm: the closest, the weekly aggregate flows of the ETFs, reaches about 38 % only in the
most optimistic scenario, and its data are revised estimates without a publication date, so they are not causal
[N197]. No trial was proposed.

**Phase B: why the power was low, and the recomputation.** The author did not accept the powers of phase A without the
calculation, and asked for two steps. The first was a table of the calculation of phase A. The second was a
recomputation with rules written beforehand:

- the main hypothesis is tested against a null with the same exposure and the same average direction; staying long
  is the second comparison;
- the cumulative Holm is taken per underlying and per data set, with the perimeter written and justified;
- all the history is used except the exam, and 1926-1949 may be used to calibrate the correlations;
- milestone 2 has at most four hypotheses;
- the effect of the literature is reduced to 42 %, the decline after publication measured by McLean and Pontiff (2016);
- the thresholds: at least 60 % → a plan; 40-60 % → the author decides; below 40 % → closed.

Two proposers recomputed, and the validators checked with their own code [N198]. The third question of milestone 1,
whether the volumes improve the "when", was dropped in phase B because there is no published effect for it, not for
power. Phase A had no errors of
computation: the validators differ by at most 0.5 points on the volumes and by 0.00 on G1. The power was low for two
reasons. The effect per year is small, and the data are worth less than they look: the 12 US sectors have a
correlation of 0.83 (measured on 1926-1949), so a century is worth about 1.2-1.4 independent markets. The input that
weighed most was the minimum effect: G1 goes from 2 % to 89 % by changing only the effect, and from 30 % to 46 % by
adding years. On the 5-minute volumes phase A had used an effect chosen without a source (0.005 of AUC); with the
published effect reduced to 42 % the power rises.

| question | phase A | phase B (rules written beforehand) | validator's check |
|---|---|---|---|
| V-5, volumes at 5 minutes, direction against the null with the same exposure | 4.6 % | **62.1 %** | 62.4 %, agrees |
| V-5, paying the costs | 0 % | 0 % | 0 %, agrees |
| V-15 / V-30 / V-60 | 0-3 % | 0.0-0.05 % | — |
| V-alarm at 30 and 60 minutes (only at the alarm moments of the "when") | — | 0.0-0.05 % | 0.0 %, agrees |
| V-day (imbalance of the day on the next day) | — | 0.16 % | — |
| smaller purchase: one year (2023) / one quarter | — | 2.3 % / 0.2 % | — |
| G1, 12-month trend / above the 10-month average | 30.3 % | **1.2 %** (38.5 % without decay) | 1.20 %, agrees |
| G2b, strongest sectors | 23.3 % | 1.3 % (41.7 % without decay) | — |
| G2c, strongest countries | 9.5 % | 0.4 % | — |
| G2a, sectors 12-1 | 1.2 % | 0.1 % | — |
| G3 and G4, ADX and DMI | 2.1 % / 0.5 % | not computable (effect nil in the US; no free source with highs and lows) | — |
| weekly ETF flows | about 38 % (hypothetical correlation) | not computable: no published effect; revised data, not causal | — |

Sources: [N195] [N196] [N198].

The perimeters of the cumulative correction were: for the volumes, the trials within the day on the Nasdaq, N = 1 298
(first-rank threshold 3.85·10⁻⁵); for days to months, the trials at a horizon of days or more on the same markets or on
the same French data, N = 432 (threshold 1.16·10⁻⁴) [N198]. The effects come from Chordia, Roll and Subrahmanyam
(2005), Lempérière et al. (2014), Arnott et al. (2018) and Asness, Moskowitz and Pedersen (2013), all reduced to 42 %.
They are used only for the effect of the literature in the power calculation; their bibliographic data and the level at
which each was read are in `VERIFIED_REFERENCES.md`.

Three things to know about the table:

- **The reduction to 42 % is prudent.** The trial years fall almost all inside the published samples, where the
  decline is 26 % (× 0.74). With × 0.74, G1 is at 12 %; without any decay G1 is at 38.5 % and G2b at 41.7 %. G1 stays
  below 40 % even so; G2b would pass 40 % only without decay, and choosing the rule after seeing the table is not
  admitted.
- **V-5 was at the edge.** Power 62 %, just above the threshold; with an effect 10 % smaller it falls to 46 %. The
  effect comes from NYSE stocks of 2002, and on futures the literature says less. Even with a yes, paying the costs had
  power 0: it would not have been a strategy, only the proof that volumes add direction. The data cost 30 to 60 times
  the budget. In the delegation of the last campaign the author closed milestones 1 and 2 as "not examinable for
  power", without purchases; for V-5 this is a decision of the author for the data budget, not a power below the threshold.
- **A note for any future plan** (from the validator of G1): the null must shift the positions of all assets together,
  not one by one; otherwise it breaks the correlation between sectors and becomes too generous.

**The last campaign: more capital and full-size contracts.** The question: if the capital is enough to hold full-size
contracts, which cost less in proportion to the notional, does a rule already measured pay? Only data in house, no
purchase. Five blocks: (1) costs per contract and per capital level; (2) the scenario "full-size contract" on all the
gross results already recorded; (3) the power of the candidates; (4) the exam period 2024-2025, only with the author's
written authorisation and only for a candidate that passes block 3; (5) documentation and closure.

*The clause, sealed before.* Before any work of the campaign, the closure clause was written and sealed (sha256
starting with `73bc6759`, 26/11/2026 at 16:28:43 UTC), before any number of blocks 1-5 was computed or read [N199]. Its
text is in section 8.11. The reading was fixed in the same file: "passes block 3" means a CONFIRMED verdict of the
validator, with its own code, on the sealed plan of the candidate; INCONCLUSIVE, FALSIFIED, INVALID and "not
examinable" (power below 60 %) do not pass; the clause triggers also if no candidate comes out of block 2, or if all are
closed as not examinable.

*Block 1, costs and capital.* The full-size contracts NQ, ES and GC were already in the cost file, with the official
sources. On 2019-2023 a round trip with the full-size contract costs below 1 basis point of the notional on all three,
against below 1 on MNQ, about 1 on MES and about 2 on MGC, with the spread of the full-size contracts at the floor of
one tick, because their quotes are not in house: it is the most favourable case, and slippage beyond the spread is not
measured, so every cost is a lower bound [N200]. The saving is real but small: a fraction of a basis point on the two
indices, about one on gold. The capital is in the table of section 8.11.

*Block 2, a scenario, not a trial.* Arithmetic on numbers already saved: no run, no model retrained, no new data
read to measure direction or gain, and no entry in the cumulative count. The list has 1 424 rows of direction rules,
each with the gross per trade written by its source; the scenario can be computed for 1 349 (the others are families
without a written gross, crypto, grains whose price unit does not match the cost file, and three without a gross)
[N201]. With the full-size contract the net is positive at the point estimate in 313 rows out of 1 349; 232 of them do
not touch the exam period, and 302 have at least 100 trades. Only 7 also have the lower bound of the net above zero,
and all 7 are measured on periods that enter 2024-2025. **None of the 1 349 rows had passed the statistical criterion
of its own trial** [N201].

*How to read the 7.* The scenario applies no statistical correction. The lower bound of the net (the 2.5th
percentile of an interval with two sides) is written by its source for only 394 of the 1 349 rows; 72 of them are
opposite rules that mirror 72 others, and 393 of the 394 are measured on periods that touch the exam, so "all 7 touch
the exam period" is true of almost every row with a bound. How many of the 394 would pass by chance depends on the null
[N204]. If every rule had a true net of exactly zero, about 10 (2.5 %) would have the lower bound above zero, and 7
would be fewer than chance. If instead every rule had a true gross of zero, so that its true net is minus the cost,
about 1 or 2 would pass, and 7 would be more. The count therefore decides nothing either way. Two facts weigh against
reading the 7 as an edge. Their distance from zero is 2.0-2.6 standard errors, against about 3.7-4.0 needed by a
correction over these rows or by the cumulative Holm on the Nasdaq. And they are not 7 independent findings but 3-4
clusters, all on the Nasdaq: four variants of the same breakout played in reverse, two of the same GBM, one two-stage
regime. The rules are not independent of each other (neighbouring variants, the same markets and years, the same gross
shifted by the same cost), which widens the spread of the count around either expectation.

The filters for the candidates (at least 100 trades; the source writes that the rule beats
staying long, at least at the point; not a long-only rule, not beaten by its own null; one per family; not an opposite
rule never tested) were decided while looking at the sorted list, and this is declared. The first three by net that
pass them:

- the breakout of the range of the first 30 minutes, with the stop at the opposite end and a volume filter, on natural
  gas (NG), from the thirteen rule families (chapter D, 2017-2021): about 430 trades, net with the full-size contract
  about +15 bps; it is 1 of 13 variants on NG, where 11 of the 13 have a positive full-size net;
- the continuation of the first 15 minutes after the weekly announcement of US oil stocks (EIA), with exit at the close,
  on crude oil (CL), same families: about 210 trades, net about +10 bps; it is the best of 9 variants of a family whose
  median full-size net on CL is negative;
- the continuation of the opening gap to the end of the session on the Nasdaq (NQ), from the trial "from the when to
  the system" (chapter C, 2019-2023): about 1 265 positions one at a time, net about +2 bps; 1 of 372 rows [N201].

On NG and CL the floor of one tick is particularly optimistic: the source of the two families had put one to two ticks
of slippage per side. The case of going against the move after the alarm of the "when" was also checked: being right
less than 50 % of the time does not make the opposite rule profitable, because with exits at one typical range the
gross stays close to zero; 16 opposite rules out of 72 have a positive full-size net, none with the lower bound above
zero, and the breakout played in reverse had already been tested on 22/10 (section 8.7) [N201].

*Block 3, power.* The rules of the power calculation were written and committed before the calculation. Proposer and
validator computed in parallel, each with its own code and without reading the other; no plan was sealed, no candidate
was run, and no data from 2024-01-01 were read (a filter on reading, checked in both codes) [N202].

| candidate | effect: net with the full-size contract (bps) | trades | N of the cumulative Holm | power (proposer) | power (validator) | effect needed for 60 % (bps) | outcome |
|---|---|---|---|---|---|---|---|
| breakout of the first 30 minutes, NG | about +15 | about 430 | 109 | 2.07 % | 2.1 % | about 42 | not examinable |
| EIA continuation of the first 15 minutes, CL | about +10 | about 210 | 103 | 0.67 % | 0.7 % | about 44 | not examinable |
| gap continued to the close, NQ | about +2 | 1 265 | 1 337 | 0.07 % | 0.14 % | about 11-14 | not examinable |

Sources: [N202].

The Nasdaq has two perimeters in this chapter, on purpose: 1 298 in phase B counts only the trials within the day on
the same data; 1 337 in block 3 (1 351 in the final ledger) counts all the NQ and MNQ rows.

The two calculations differ by less than 0.1 points (the stop rule, at 10 points, does not trigger). The sensitivity
checks do not decide: with the effect reduced to 42 % all three are below 0.3 %; with the standard deviation halved the
highest is NG at 22 %; counting the trades from the signals, as the validator did (559 and 259), NG and CL rise to
3.1 % and 0.9 %. An informative check was run on the breakout played in reverse on the Nasdaq at 30 minutes. It was
not a candidate because its net was lower than that of the first three, and its measure enters 2024-2025. The proposer
finds 3.5 % and the validator 33.5 %. With the same number of trades the gap is 2.3 against 33.5 % (or 3.5 against
46.4 %): it comes from the standard deviation. The validator finds 8.2 % on the regular session only and 1.7 % in the
top decile of volatility, which approximates the alarm moments where the rule enters; with the standard deviation
halved it reaches 99.9 %. The realistic value is the low one, because it comes from the measured dispersion of the rule
itself. The gap of more than 10 points between the two calculations was explained and did not stop the work, because
the stop rule applied to the candidates; this is a decision of the session, written in the files [N202]. The validator also listed weak points of the rules (the unconditional standard deviation is
generous when a rule enters at moving moments; halving it is arbitrary; for the gap, effect and trades come from
different measures): none changes the outcome. The cumulative Holm tool, run to obtain N, printed the rows that pass on
the Nasdaq perimeter, among them the p-values of the exam trial of 24/11 (already published in section 8.9): they were
seen and not used, since the threshold depends only on N.

*Block 4* did not start: no candidate passed block 3.

**The outcome.** No trial was run. Eighteen questions were closed and entered the ledger with an empty p, inside the
cumulative N: 8 of milestone 1, 7 of milestone 2 and 3 of block 3 [N203]. Fourteen were closed for power below 60 %;
the 5-minute volumes for the data budget, with power at 62 %; ADX, DMI and the weekly ETF flows because their power
could not be computed. **The
closure clause triggered**: the search for an edge is closed for every capital up to 250 000 Swiss francs and for all
the data in house, including the development years 2019-2023, the exam period 2024-2025 and the confirmation data
(section 8.11). To the question "is there an edge with more capital?" the answer of the study is: with the data in
house, no candidate could even be examined. The full-size contract lowers the cost by a fraction of a basis point on
the indices, and none of the rules measured on futures had passed its own criterion (the overnight drift, which passed
the exploration, is on exchange-traded funds: erratum 99).

**Declared deviations** (three of those of the last campaign are also erratum 87).

- **No critical review at the end of each milestone**: a single final review, on Fable 5.2.
- **Block 3 without a sealed plan**: the rules of the power calculation were written and committed before the
  calculation, but after the candidates had been seen.
- **An extra check outside the candidates, with a gap above the stop rule**: on the breakout played in reverse on the
  Nasdaq at 30 minutes the proposer found 3.5 % and the validator 33.5 %, more than 10 points apart. The gap comes from
  the standard deviation per trade: the validator's unconditional one is generous for a rule that enters at moving
  moments. The value held realistic is the low one, because it comes from the measured dispersion of the rule itself
  (the validator finds 1.7 % in the top decile of volatility, near the alarm moments where the rule enters), and neither
  value reaches 60 %. The proposer's 3.5 % reads the lower bound of the source as one-sided, while the source uses an
  interval with two sides; with the two-sided reading the same formula gives about 5-8 % (8.0 % with 8 000 trades,
  5.2 % with 6 667) [N205], still far from 60 %. The work
  did not stop, because the stop rule applied to the candidates: a decision of the session.
- **Block 2 wider than the delegation**: it includes rows of 2017-2021 and periods that touch the exam, and two of the
  three candidates are on natural gas and crude oil.
- **The rows of milestones 1 and 2 entered the ledger after the N of block 3 had been counted** (negligible effect).
- **The filters of the candidates were decided while looking at the list**; the selection was by net, so the effect
  of the three candidates is, if anything, inflated, which makes their "not examinable" more solid. It does not show
  that no other row would have been examinable: the rows not chosen had no power computed, except the informative check.
- **The outcome was almost determined beforehand**: at the thresholds of the cumulative Holm a candidate needed an
  effect of 3.5-4.2 standard errors of its mean.

**Limits.**

- **The scenario of block 2 rests on numbers copied by hand** from the reports, with the gross derived by arithmetic in
  four sources and the number of trades estimated in one; the costs of the full-size contracts are lower bounds (spread
  at the floor, slippage zero).
- **The powers depend on the assumed effect and standard deviation**; the validator found the rules generous in places,
  so the true powers are, if anything, lower.
- **V-5 was closed by the author's decision**, with power at 62 % for the direction question and a purchase 30-60
  times the budget, not by a power below the threshold.
- **Accidental readings of exam figures** (two accuracies per year on gold, three half-year nets of one gold cell, the
  p-values already published in section 8.9) are declared and were not used; the average daily range of the last year,
  used for the minimum capital, lies inside the exam window (volatility, not returns) (errata 86).
- **The margins** come from the IBKR page saved on 16/10/2026 (on 26/11 the page answered with an error).

### 8.11 Conditions for reopening

**The clause** (sealed on 26/11/2026 before the last campaign; translated from the Italian, which prevails) [N199]:

> If no rule passes blocks 3 and 4 of this delegation, the search for an edge is closed for all levels of capital up to
> 250 000 francs and for all the data already in house. It reopens only with a new datum never used, or with a
> documented change of costs, and always with a single question and a sealed plan.

In practice a reopening needs either a datum never used in the project, or a change of costs documented with the
official price list and its date; and in both cases one question and a sealed plan.

**Costs per contract and capital** (block 1 of the last campaign) [N200]. Commissions and fees come from the official
price lists in the cost file (version 2026-10-09); the cost in basis points is on the development years 2019-2023 and
is given only as an order of magnitude, because it is computed at the vendor's prices (section 5.4). The minimum
realistic capital follows the rule already used in the project: a stop at one average daily range (ATR) must not exceed
5 % of the capital, and the overnight margin must not exceed 50 % of it. The range is the average of the last year,
which lies inside the exam window (a volatility, not a return); the margins are those of the IBKR US table saved on
16/10/2026 (section 8.8 also cites different margins from the IB UK page of 22/11); with these numbers the range rule
always decides. Francs at the ECB rate of 26/11/2026.

| contract | commission per round trip ($) | exchange and regulatory fees per round trip ($) | spread | cost per round trip, 2019-2023 (bps, order of magnitude) | minimum realistic capital (CHF) |
|---|---|---|---|---|---|
| MNQ (micro Nasdaq) | 0.50 | 0.72 | measured on the quotes (not published) | below 1 | about 11 500 |
| **NQ** (full-size Nasdaq) | 1.70 | 2.78 | 1 tick (floor) | below 1 | **about 115 000** |
| MES (micro S&P 500) | 0.50 | 0.72 | measured on the quotes (not published) | about 1 | about 6 000 |
| **ES** (full-size S&P 500) | 1.70 | 2.78 | 1 tick (floor) | below 1 | **about 62 000** |
| MGC (micro gold) | 0.50 | 1.42 | measured on the quotes (not published) | about 2 | about 9 000 |
| **GC** (full-size gold) | 1.70 | 3.32 | 1 tick (floor) | below 1 | **about 88 000** |

How many contracts fit, with the same rule:

| capital (CHF) | NQ | MNQ | ES | MES | GC | MGC |
|---|---|---|---|---|---|---|
| 15 000 | 0 | 1 | 0 | 2 | 0 | 1 |
| 50 000 | 0 | 4 | 0 | 8 | 0 | 5 |
| 100 000 | 0 | 8 | **1** | 16 | **1** | 11 |
| 250 000 | **2** | 21 | **4** | 40 | **2** | 28 |

Sources: [N200].

**From which capital something changes:** below about 62 000 francs no full-size contract fits; from about 62 000 the
full-size S&P 500, from about 88 000 gold, from about 115 000 the Nasdaq (section 8.8, on an earlier calculation, gives
62-114 thousand). A rule becomes profitable with the full-size contract only if its gross per trade lies between the
cost of the full-size contract and that of the micro, a band of a fraction of a basis point on the indices; no rule
measured by the project was found with a gross in that band that had passed its own criterion. A reopening on the side
of costs would therefore need a documented change of the price lists, not more capital alone.

**Contracts smaller than the micros (added on 1/1/2027).** CME now also lists E-nano contracts, worth one tenth of a micro: NNQ
on the Nasdaq-100 (tick 0.10 dollars) and NES on the S&P 500 (tick 0.25). They lower the capital for one contract about ten times,
but not the cost in proportion to the exposure, which rises. With the discounted exchange
fee of 0.15 dollars per side (1/12/2026 - 31/1/2028), the regulatory fee and one tick, and without the broker's commission, a round trip costs at least
0.42 dollars on NNQ and 0.57 on NES: for the same exposure, 4.20 against 1.72 on MNQ and 5.70 against 2.47 on MES, where the
commission is included (section 5b). They are therefore not the change of costs the clause asks for. No trial was run on them. Their size and
tick were read only through a search engine, and the exchange fees of the micros are those of 9/10/2026 (`VERIFIED_REFERENCES.md`).

### 8.12 Total closure (27/11/2026)

**Addition of version 2.0.0 (27/11/2026).** On 27/11 the author gave a last mandate, with the aim of closing the study
**with no doubts left**: every line of the coverage map had to end in one of three states, **proved** (with a verdict),
**not examinable** (with the power calculation attached) or **out of reach** (with the reason and the cost of doing it),
and no line could remain without a state. The mandate had three blocks: the comparison of brokers (A), options with
real prices (B) and coverage at 100 % (C). The rules were those of the rest of the study: sealed plans, power before the
data, costs only from the cost file, a validator with its own code, the same ledger and cumulative correction; paid data
only with a quote and a double confirmation, with a cap of 20 euros (the field in the mandate was empty); 2024-2025
closed. A trial without power is declared descriptive and sealed after review. The **clause** was written and sealed
before any work (27/11/2026, 20:18:51 UTC) [N206]:

> If no trial of this mandate passes its criterion, the study is closed for good for the means of a private individual,
> up to 250,000 francs, with the brokers available to a Swiss resident. It reopens only with new data or a documented
> change in costs.

The expected outcome was written together with the clause: the clause probably triggers, because the exchange and
regulatory fees on futures are the same for every broker, because the alarms of the "when" are a few hundred per market,
and because the returns of straddles have a very high variance. "Passes its criterion" means a CONFIRMED verdict by the
validator on a sealed plan; a line that is "not examinable" or "out of reach" does not pass.

**In one sentence.** No trial was run and no data were bought (0 euros of 20): with the cheapest broker nothing changes;
the options are not bought because the power is below 0.1 %; of the 112 lines of the map 54 are proved, 40 not examinable and 18 out of reach, none without a state. **The clause triggers.**

**Who did what.** Execution and map: Sonnet 5.5; proposer and validator: Opus 5.5, with separate code for the two power
calculations; the critical review of the final version is separate. The validator recomputed the power of blocks A, B and
C: all decisions are confirmed, with three gaps above 10 points listed below among the limits [N208] [N212].

#### Block A: comparison of brokers

*The question:* with the cheapest broker accessible to a Swiss resident, does any rule already measured become
profitable? The table of costs per round trip comes from the official price lists consulted on 27/11 (pages saved with
their fingerprint) and is **documentation, it does not enter the calculations**: under the project's cost rule the
calculations use only the Interactive Brokers price list and the exchange fees in the cost file [N207]. The links and consultation dates are in `docs/BROKER_PRICE_LISTS_20261127.md`.

| broker | accepts a Swiss resident? | commission per side on futures | note |
|---|---|---|---|
| Interactive Brokers (IB UK) | not verified in this session (the project uses the IB UK price list) | micro 0.25 $, full-size 0.85 $; tiers down to 0.10 $ and 0.25 $ above 20,000 contracts a month | the only one used in the calculations |
| Saxo Bank Switzerland | yes | "from 1 $"; the table cannot be read without JavaScript | exchange fees excluded |
| Swissquote | yes | 1.99 $ with a minimum of 5 $ per order | a micro pays the minimum |
| Dukascopy | yes, but it does not offer CME futures | – | excluded |
| NinjaTrader, Tradovate, AMP, TradeStation, Optimus | **not verified** (no page read lists Switzerland) | from 0.09 $ (NinjaTrader, lifetime plan) to 1.75 $ | the cheapest published is NinjaTrader |
| Crypto: Binance, Kraken, Swiss banks | partly | 0.1-1 % per side, i.e. 15-200 basis points per round trip | Coinbase and Sygnum unreadable (error 403) |

Exchange and regulatory fees are the same for every broker and, on micros, weigh more than the commission. No broker
publishes its spread.

*The scenario recomputation* (arithmetic on 1,349 gross results already saved, not a trial, outside the correction): the
lower bound valid for **any** broker removes only the broker's commission, leaving exchange fees and a one-tick spread
floor. On full-size contracts this saves about 0.09 basis points per round trip (at most 0.6), on micros about 0.08. The
rows with a positive net at the point go from 313 to 349: **36 change sign**, all from slightly negative to slightly
positive (at most +0.6 basis points), and **none had passed its own statistical criterion**.

*The candidates.* Twelve rules turn barely positive: nine on full-size contracts, three on micros, with effects from
+0.01 to +0.22 basis points. The power, computed by the proposer and by the validator with their own code and with the
rules of the last campaign (effect per trade, non-overlapping trades in 2019-2023, unconditional deviation, Holm
threshold on the cumulative ledger), is **from 0.002 % to 0.012 %**, that of a zero effect; the effect needed for 60 % is
14 to 715 times that of the scenario. The most generous combination the validator tried reaches 18 % (all overlaps
counted as independent, forbidden by the rules). The 12 candidates are **not examinable** [N208]. Two crypto rules
(K.6 and K.7) turn positive with the commission alone at zero, but they had already been rejected by the comparison with
the null, bitcoin cannot be traded by a retail client of IB UK, and the crypto spread is not published: they are listed,
not tested.

**Outcome of block A: with the cheapest broker nothing changes.**

#### Block B: options with real prices

*The question:* does buying a straddle (a call and a put at the money) only at the alarms of the "when" pay after real
costs? And does selling volatility, whose premium chapter H had estimated, remain positive with real prices?

*The sources.* The minimum format for the test is the one-minute quote of at-the-money options expiring the same day.
The cheapest source is the same vendor already used for futures (options on CME futures, pay as you go): about 51
dollars for the three markets in the central scenario, but only a real quote from the vendor confirms it; options on
SPX, XSP, QQQ and GLD from other vendors cost 40-600 dollars or more [N209].

*Power before buying.* Hypotheses, written before: **O1**, a straddle bought at the first alarm of the day and held to
expiry, against a straddle bought at the same hour on random sessions; **O2**, the same straddle, net of costs. The
effect of O1 comes from the literature (Saretto 2005: the long-short on straddles earns 12.9 % a month, 8.8 % after
costs; the long side is worth about half, cut to 42 % after publication); the effect of O2 from the literature on 0DTE
(Almeida, Freire and Hizmeri 2025: average returns are **negative**). Sessions with an expiry on the same day in
2019-2023: 917 on the S&P 500, 646 on the Nasdaq, 414 on gold; about 7 alarms per session.

| market | O1, central scenario | O1, prudent | O1, without decay | O2, central | alarm sessions needed for 40 % (O1) |
|---|---|---|---|---|---|
| S&P 500 | 0.09 % | 0.03 % | 2.0 % | below 0.01 % | about 20,300 |
| Nasdaq | 0.05 % | 0.02 % | 0.8 % | below 0.01 % | about 21,000 |
| gold | 0.02 % | below 0.01 % | 0.2 % | below 0.01 % | about 22,600 |

The rule of the mandate is that below 40 % power **nothing is bought**: the minimum period useful for power does not
exist with the data that exist (it would take about 80 years of daily expiries). No source, at any price, would have
given power. **Nothing was bought: 0 euros.** O1 and O2 are "not examinable" on all three markets. Two informative
combinations exceed 40 % (O1 on the S&P 500 at 41.7 %; O2 on the S&P 500 without expenses at 69.5 %), but they put
together the most favourable choices and none is defensible as a scenario (with expenses O2 falls to 27 %); the rule
decides on the central scenario. The validator recomputed the sessions, the threshold and the straddle deviation: same
numbers [N212].

*Selling volatility (O3).* With real, free prices only the Cboe indices (condor and butterfly with bought wings) exist,
already tested on 10/09: FALSIFIED, with a negative Sharpe ratio since they truly exist. The version net of the costs of
the tails requires the option items in the cost file, which only the author can write: it was not redone and the line
stays out of reach. The power of O3 with straddles (informative) depends almost only on the true size of the one-day
variance premium, on which the literature disagrees: in the central scenario it stays below 40 %.

**Outcome of block B: not bought, no trial.**

#### Block C: coverage at 100 %

*The map.* The lines of the study (chapters A-M, the untested things of section 8.4 and the 35 lines of the coverage
pass) are 112; each is assigned exactly one of three states, with the reason and the source. The full list is in
appendix H [N210].

| state | lines |
|---|---:|
| proved (a verdict or a saved measurement exists, as the source writes it) | 54 |
| not examinable (a power calculation exists, below 60 % with the house yardstick) | 40 |
| out of reach (data, permissions, capital, time or broker; with the cost or the reason) | 18 |
| **total** | **112** |

**Lines without a state: 0.** A "proved" line without power counts for the study as "not detected", not "false" (section
10.3). The "out of reach" lines are paid data (trade volumes, 630-1,265 dollars against 20 euros; dealer
options), high frequency below the second and the full order book, crypto assets a retail client of IB UK
cannot trade, closed periods (2024-2025; confirmation from 28/09/2025, read once in December: erratum 93) and tail events that no data measure.

*The author's choices.* The map also lists the sixteen things the author excluded by choice, with the date (for example
the purchase of trade volumes, 26/11; the full order book and high frequency below the second, 26/11; intraday direction
from prices, 12/11; the order-flow pilot, 16/11; 2024-2025 closed unless authorised in writing, trial by trial). They
are limits of the perimeter, not results.

*The five questions.* For each of the five questions the author had asked in recent weeks the map says where it was
measured; for the four never tried as a line of their own, the power was computed before any data, with the free data
already held (one-minute quotes of the three micros, 2019-05 to 2023-12), the cost of the round trip and the literature
effect cut to 42 % [N211]:

| question | where it had already been tested | power (with the yardstick; without decay) | state |
|---|---|---|---|
| smart exits (stop, take profit, trailing, triple barrier) with a 50 % entry | six indirect tests, all negative (section 8.7 and chapter D); never as a line of its own | net 0.0 % in all 12 cells; gross 4.1 % (90.8 % only with a generous continuation at every half hour that the literature does not document); the best exit adds at most 0.47 basis points against 0.9-2.2 of cost | not examinable |
| a filter on signal confidence on the simple rules | on the GBM (stage 6: 0 of 32) and on one crypto case, never on simple rules | MNQ 0.68 % (59.96 % without decay), MES 0.38 % (51.9 %), MGC negative | not examinable |
| more exposure when volatility rises | the opposite (reducing it) is proved: volatility targeting, section 8.3 | at most the significance level: the literature gives the effect the opposite sign | not examinable |
| combining many simple rules | as an adaptive system (0 of 168) and as a complete system (−28,029 dollars), section 8.6 and chapter B | MNQ 0.11 % (17.9 %), MES 0.03 % (10.8 %), MGC negative | not examinable |
| estimated prices instead of real ones | in H4 (options from the VIX), I5 (bitcoin with Binance costs and the CME future as a proxy) and in the full-size contract test (spread at a one-tick floor); the gold option prices of H1 are real quotes (Databento GLBX.MDP3 bbo-1s, checked on 27/11) | – | list |

The confidence filter is the case on the edge: without decay it sits **on** the 60 % threshold (59.96 % for the
proposer, 59.98 % for the validator, 61.4 % if the deviation of the kept trades alone is used), but with the house
yardstick it is 0.68 %. The yardstick is not changed after seeing the table: it is the same case as the composite of
chapter L. The other "not examinable" lines that lacked the calculation (the most favourable of the 216 never-run cells of
the margin map, the imbalance of aggressive buyers on crypto, the order-book quotes, the sixteen strategies of the
catalogue) now have their power computed: the highest is 1.3 % with the yardstick and 41 % without decay (the validator takes C3, one of the sixteen strategies of
the catalogue, from 1.8 % to 41.5 % with the deviation of several independent series: still below 60 %).

**Outcome of block C: no trial to run; 112 lines, each with a state.**

#### The ledger

The proposed trials closed for power enter the ledger, because the cumulative correction counts everything: 12
candidates of block A, 6 rows for O1 and O2 (three markets), 20 cells of the four questions of block C (12 + 3 + 2 + 3),
that is **38 rows** with an empty p, inside the cumulative N; the private ledger goes from 7,379 to 7,417 rows. The
public ledger, which does not contain the 23 descriptive rows of Project 2 (a later project, outside this study), goes
from 7,356 to 7,394 rows, the first 7,356 identical [N213]. The cumulative N per perimeter rises to 1,362 on the Nasdaq,
1,021 on the S&P 500 and 2,363 on gold (appendix E); the rows that pass Holm remain 22.

#### What this chapter does not say, and the declared deviations

- **The validator found three gaps above 10 points**, none decisive [N212]: the gross power without decay of the exits
  is 76-77 % against 90.8 % in the plan (a Monte Carlo error amplified by the threshold); the most favourable of the 216
  never-run cells is not the row the plan assumed but another one (19.8 % against 0.83 % without decay, and 0.37 % with
  the yardstick); with the implied deviation of several independent series, one of the sixteen strategies of the
  catalogue (C3) rises from 1.8 % to 41.5 %. All stay below 60 % with the house yardstick, so the decisions are
  confirmed; the validator's verdict is "decisions confirmed, three gaps listed", not a full CONFIRMED.
- **2024-2025 data inside the files and inside three saved results**: in the one-minute quote files a group of rows runs
  from April 2022 to March 2025; the library decodes it and the rows from 2024-01-01 are dropped at reading, with a hard
  error on the maximum, before any calculation; the last instant read from the raw data is 31/12/2023. **The exam period
  was not opened and no decision was taken on those data.** Three inputs are, however, saved results that include
  2024-2025: row 3897 of the ledger for the 216 never-run cells (test window 2020-01 → 2025-09), two candidates of block
  A (numbers 8 and 9) and row 669 for O3 (window 2015-2026).
- **O3 was not redone**, by decision of the working session; its version net of the tails (H5-O3n) is "not examinable"
  for power (central scenario below 40 %); the broker table is not used in the calculations.
- **No sealed plan** besides the clause, because no trial started; the draft plan of the options stays a draft.
- **The mandate reopened a study** that the project plan gave as closed (erratum 88).
- The powers depend on literature effects applied to a single market or a single horizon, generous by construction:
  **a low power is a solid closure, a high power would not be.**

**Sources of the new labels** (in the private archive, folder `chiusura_totale/research/chiusura_totale/`): [N206]
`CLAUSOLA_CHIUSURA_TOTALE.md` (sha256 `14498a4f…`), [N207] `a_broker/A_TABELLA_BROKER.md` and `A_SCENARIO.md`, [N208]
`a_broker/a3_proposer/A3_POTENZA.md` and `a3_validator/A3_VALIDATOR.md`, [N209] `b_opzioni/B_FONTI_PREVENTIVO.md` and
`B_POTENZA.md`, [N210] `c_copertura/C_MAPPA_COPERTURA.md`, [N211] `c_copertura/potenza/C_POTENZA.md`, [N212]
`validator_bc/VERDICT.md`, [N213] `research/ledger.csv` (sha256 `103972a3…`). The cost of a round trip is given here only
as an order of magnitude (section 5.4).

### 8.13 What we know, what we do not know, what cannot be known with these means

This section summarises the whole study, from version 1.0 to this one, in three lists. "These means" means: a private
individual with capital up to 250,000 francs, the brokers accessible to a Swiss resident, the data already held (CME
futures, one-minute quotes, some crypto and option series), and a data budget of 20 euros.

**What we know** (measured, with power and verdict, inside the perimeter):

- On one-minute bars and first-level quotes, at a retail client's costs, on micro futures (Nasdaq, S&P 500, gold) and
  on the corresponding full-size contracts, in 2019-2023, **no intraday directional rule passes its own profit
  criterion**; where the gross is positive, the cost exceeds it or the statistical criterion does not pass (sections 5b
  and 8.7).
- The "when" model measures well where a move falls, but it is mostly clock and volatility; on the exam period it holds
  on new data for the Nasdaq and the S&P 500 and beats the simple hour-plus-volatility rule by less than the useful
  margin (section 8.9).
- The premium for selling volatility exists but is a risk premium, not an edge distinguishable from zero over a year
  (chapter H).
- A different broker does not change the result: exchange fees and spread, the same for everyone, weigh as much as or
  more than the commission; removing the whole commission moves the nets by about a tenth of a basis point (section
  8.12, block A).
- More capital does not change the result: the full-size contract costs less per dollar of notional, but by a fraction
  of a basis point (sections 8.8, 8.10 and 8.11).
- The only rule that passed a criterion, the risk-controlled long on the S&P 500 (gold at the limit), is market
  exposure, not an edge; it is not executable as certified with 10,000-15,000 francs (section 8.3).
- Every positive number that remains is a measurement or a description: 22 rows pass the cumulative correction, and all
  are measurements of the moment a move arrives or of volatility.

**What we do not know** (the question is open, but it could be answered with more data, more time or more budget; for
each line the map says what it would cost):

- Whether trade volumes add direction on the micro Nasdaq at 5 minutes: the power was 62 %, but the data cost 630-1,265
  dollars against 20 euros and the purchase was not authorised (line M1-V5v).
- Whether a small effect exists in strategies with power below 60 %: 40 lines (appendix H, state "not examinable"). They
  are not rejected, they are **not detectable** with 5 years of data and the cumulative threshold.
- What the closed periods say: 2024-2025 (already touched by nearby trials) and the period from 28/09/2025,
  opened only with the author's written authorisation (read once on 22/12/2026 for the simple "when" rule: appendix K, erratum 93).
- How one-day options behave with real prices, on the indices and on gold: they were not bought because about 80 years
  of them would be needed; a descriptive test on a single market would cost about 16-18 dollars in the central scenario,
  to be confirmed with a real quote.
- The effects of strategies the project did not test by the author's choice (sixteen exclusions, appendix H and section
  8.12).

**What cannot be known with these means** (the information is missing from the data, from time or from scale, and no
private budget would buy it):

- Whether a **small** edge (a few tenths of a basis point per trade) exists in a single market: for an effect of 0.03-0.2
  basis points it would take an effect 14 to 700 times larger, or a number of signals orders of magnitude greater.
- Whether edges that depend on speed or scale exist: the full order book, high frequency below the second, exchange
  member fees (proximity to the servers at 42 microseconds against the 113 milliseconds of a retail client).
- Tail and counterparty events (failure or freeze of a crypto exchange, depeg, forced liquidation): no data measure them
  in a historical account.
- Whether the "when" will work tomorrow: the exam was opened once and was already close to earlier trials; the verdict
  remains a research hypothesis.
- Agents that trade on news: a test on the past measures the model's memory, a forward test over years is needed.

**The conclusion of the study, in one sentence.** With the means of a private individual, up to 250,000 francs and the
brokers accessible to a Swiss resident, **no net edge was found**. The "No" holds. For what remains
untested, either the information to test it is not in the data, or the power is below 60 % (40 lines), or the data,
permissions or time are out of reach (18 lines). The only line with power ≥ 60 % (trade volumes at 5 minutes, 62.1 %) is
out because of the spending cap (20 euros against 630-1,265 dollars) and because of the author's exclusion of 26/11; the
clause sealed beforehand triggers, and the
study reopens only with new data or a documented change in costs (section 8.11).

---

## 9. The look-ahead case (31/08/2026)

### 9.1 What happened

The historical simulator of the LSTM chain chose the entry bar by looking at its **close** and then bought at its
**opening price**. In a one-minute bar the open precedes the close by 59 seconds: the system paid a price that, at the
moment it should have paid it, was decided by information that did not yet exist. It was not an edge case: it happened
on every trade. On a certified trade in June the signal arose at 13:53, the confirmation came from the close of 13:54,
and the entry took place at the open of 13:54 [N100].

### 9.2 What it was worth

Over the 13 months of the certificate, replayed bit-identical, the four entry variants give [N100]:

| entry variant | total | positive months out of 13 |
|---|---|---|
| the certificate's (with look-ahead) | +24.06 % | 11 |
| immediate, as the live system did | −13.16 % | 6 |
| causal, bar after the confirmation | −21.84 % | 4 |
| limit order at the threshold (causal and executable) | −14.22 % | 5 |

The execution advantage was worth about 0.020 % per trade against a net edge of 0.010 %: twice the entire gain.
Recalibrating the exits did not recover it: over 36 combinations of target, stop and maximum time the best causal one
stayed at −14.22 % [N100]. A later adversarial check remeasured the defect at +0.01998 % per trade over 2 095 trades
against a net edge of +0.01148 %, that is 1.74 times the whole edge [N104]. After the recomputation with the official
costs of 09/10 the total with look-ahead became +19.27 % and the limit-order variant
−19.0 % [N102]. The gains published internally before the withdrawal, from +34.4 % to +88.8 % depending on the asset, were all withdrawn
[N107].

### 9.3 How it was discovered, and why no check had seen it

The defect explained why the live system, which does not have future bars, diverged from the simulator. The preserved
sources describe the defect and its size in detail; the author took part in person in the discovery,
comparing the live simulation with the backtest (source: the author's statement, section 10.5). It is clear, instead, why the existing checks had not seen it:

- the parity check between the live system and the simulator compared only the minute and the side of the trades,
  with one minute of tolerance, never the prices or the gain: it passed 197 times out of 197 while the entries differed
  by 1.3-2.5 points [N101];
- the "fixed point" check, two independent paths to the same number, passed because the look-ahead was in
  both of them: it had given a positive outcome for weeks on certificates that contained it;
- the causality tests covered the selection filters, not the entry bar.

### 9.4 What it changed

The case changed the project more than any result. The certificates were withdrawn and marked, not deleted.
The adversarial check of 08/09 declared invalid the production certificates of both gold and bitcoin: only 2
of the 18 result spaces could be rebuilt as a causal test, and both were negative; the withdrawn numbers were
about twenty and not four, and four earlier verdicts were reversed [N103]. Of the families discarded while the measure
was broken, 16 were valid discards, 11 had to be redone and 5 had insufficient evidence; the only change adopted in
that period, a graduated exit, had been adopted on an edge of +0.97 points above its own null hypothesis, against
a look-ahead worth 43 times that edge [N105] [N106]. The LSTM chain was switched off with a configuration switch, not
deleted.

From it came the causality rule of section 6.4 with its four corollaries, the four integrity gates
run before every computation (declared entry mode, hash of the labels, declared sizing
equal to the actual one, no trade with an entry not after the signal) [N21], and indirectly all the
rest of the method: the three-role system dates from ten days later [N19] [N22]. What was not contaminated was the model upstream
of execution, which when remeasured turned out to be a volatility detector: after a signal the market moved about
38 % more than normal, but without a direction [N117]. It knew when, not which way: the same conclusion the clean
pipeline would reach two months later, by other means (section 8.2).

---

## 10. Threats to validity

### 10.1 Data already read

No gain found by this study is confirmed on untouched data (the simple "when" rule, which measures no gain, was confirmed
in December on 4 markets of 7: appendix K): the only one that passed a confirmation on a period never
read, the R3.4 carry on 1990-2009, failed the second one on 2022-2025 (section 8.7) [N159]. The 2024-2025 exam period
was not opened by the final pipeline up to the closure; on 24/11 it was opened once for the "when" model only (section
8.9), and its positive verdicts remain research hypotheses precisely because the exam period is not virgin: the campaigns of 13-22/10 used the period 2020-01 → 2025-09
as a trial; the bit-identical checks read files that run to 2025-09-26; two accidental exposures (broker files with
rows from the closed period, options files downloaded by mistake) were discarded before use [N40] [N108]; a third, the
date and price of a bar of 28/03/2024 printed for nine files during a check, is described in the errata (entry 70).
The years 2019-2023 were looked at by every trial. The daily data of the S&P 500 and of gold were read up to
04/09/2026 for the slow system, and the June-August part of its held-out period had already been seen on gold and on
bitcoin by two external analyses of LSTM chain files [N108]. The costs of section 5b also touch that period: they are
medians of quotes from 2024-09-27 → 2025-09-26, inside the 2024-2025 exam period [C243]. They are quotes and fees, not
returns, but it must be said. Two of the 14 rows that passed the cumulative correction at the closure also measure a
period that enters the exam period, from 2023-01-01 to 2024-06-30 [N128]. The plan of the exam trial lists 15 pieces of
work that had already touched the period on its three markets, three of them very close to the "when" [N186]. The
consequence was that the exam period could still be used, but only knowing that it was not virgin; after the trial of
24/11 it is open for the "when", and a new trial of the "when" on those years would no longer be out of sample.
Direction, amplitude, gain and system were never measured on it by the pipeline.

### 10.2 Rules changed along the way

The method was built while the research was being done. The power threshold exists from 10/09; the official costs from
09/10; the single ledger from 16/10; the cumulative correction per underlying from 26/10 as information and from 11/11
as a gate; the canary fingerprints in the plan from 12/11 [N36] [N26] [N28] [N52] [N55]. The campaigns of August and
September were judged with weaker rules than those of November, and their outcomes are transcribed, not redone. There
were also explicit changes of yardstick, declared in writing by the author: the complete system on MNQ was judged
with a single trial at 5 % and with the cumulative count only as information, and the trial was run below the power
threshold by written order [N3]. None of the changes produced a pass, but the direction of the changes matters: a
yardstick that is loosened after negative results is a threat even when it does not produce a false positive. The
power yardstick changed too: in the last campaign, on information other than price, the published effect was reduced
to 42 %, a more prudent choice than the earlier ones; without that reduction the composite trial would have straddled
the threshold [N11].

### 10.3 Low power

Many negative outcomes are "not detected", not "false". In the campaign of the thirteen families of rules, out of
1 127 cells 273 are refuted and 854 not detectable (842 plus 12 that never opened a position, erratum 95) [N109]; in the "from the when to the system" trial 354 direction rows
out of 372 had no power, and according to the plan the trial closes no idea [N110]; the complete system on MNQ had power
of 8 % [N3]. These outcomes do not say that the effect is not there: they say that, if it is there and is small, these
data are not enough to see it after costs. Moreover, the literature effects used for power were collected by the
proposer agent, and the power is worth as much as those readings.

### 10.4 Incomplete ledger before 29/08

The ledger starts on 29/08/2026 and does not contain the earlier work, which has only reports; those reports depend
almost entirely on the chain with the look-ahead and their totals cannot be obtained. Even after 29/08 the ledger is not
complete: some trials are counted in a family but not listed one by one (434 sub-trials in 47 entries), and two
campaigns were left out (a "triangle" of 20 cells and a trial of the "when" and the "how much" with 405 trials measured in money)
[N111] [N113]. The 93 226 configurations searched before the ledger enter no N [N54]. It follows that the cumulative Ns
are lower bounds: the true number of attempts is higher, and so the true thresholds would be stricter. The counts per
underlying follow the exact names of the instruments: the rows on the three main underlyings are at least 4 740 of the
7 394 [N114].

### 10.5 Decisions taken by agents

Proposals, code, runs, recalculations, reviews and documents were produced by agents, and part of the minor method
choices was delegated to them with the rule of the most prudent option. Section 7 shows that the agents made mistakes
and that the error was often found afterwards. The validator is not an external replication. The separation of roles
is partly enforced by code and partly only by context. Some verdicts were issued on a fallback model. The documents
record the author's mandates and decisions; what the author verified in person is stated in the author's statement below,
which has been part of the report since version 2.1.2 (28/11/2026).

> **Author's statement (28/11/2026), translated from the Italian original**
>
> This work was carried out by me, Dennis Gallicchio, without funding and without ties to the brokers or data providers cited. I designed the structure of the project: folders, rules, documentation and the organisation of the agents. In the first phase I checked the code in person. Afterwards, once rules and roles had been set, a large part of the code, the analyses and the texts was produced by artificial-intelligence agents (Claude) under my direction, and verification was entrusted to separate roles, the validator with its own code and the critical reviewer, as described in the method. I decided objectives, reopenings and every purchase. I took part in person in the discovery of the future-use error, comparing the live simulation with the backtest. The study is not investment advice.

### 10.6 Internal verifiability only

Almost everything that supports the numbers of this report is private: the code of the campaigns and of the validators
(only that of the two main phases is public, and it cannot be rerun without the data), the market data, the sealed
plans, the files that the labels point to. From this repository only the ledger counts can be recalculated (appendix
E). The sealed plans have 93 seal files with fingerprint and time, 86 at the closure of 22/11
plus the 4 of the exam trial, the 2 of Project 2 and the clause of 26/11 [N51] [N185] [N199], but the witness of the date is the git commit
of the private repository: there is no external timestamp. A complete public list of the seals does not exist: 53 of
the 71 summaries in `reports/` give the fingerprint of the sealed plan, but each seal file names the private path of
the plan it seals, and the plans are not published [N148]. The validator recalculates with its own code, but it is an
agent of the same project (section 7.2). The verification of this study is therefore internal: an external reader can
check the ledger and its counts, not the numbers of the individual results.

### 10.7 Costs the model does not contain

The modelled cost includes commissions, fees and spread. It does not include slippage beyond the spread (section 5b),
real-time data subscriptions, the exchange between dollars and Swiss francs, taxes, and the latency between the signal
and the order. These are costs a retail trader would pay, and all in the same direction: they would raise the cost,
not lower it.

### 10.8 What the negative covers, and what was never tried (added in version 2.3.0)

This note narrows some sentences of the earlier versions. It adds no trial and no conclusion.

1. **Techniques never tried and not listed until now.** The list of what was not tried was incomplete. Up to the closure
   these techniques were never tested as rules, and no power calculation exists for them: the false breakout (price takes
   out an extreme and then closes back inside the range), in any of its named forms (Turtle Soup, Wyckoff spring and
   upthrust); Candle Range Theory; order blocks, fair value gaps and liquidity sweeps; entries on the previous day's or
   week's high and low with a return inside the range; candlestick patterns as rules of their own. The bars needed to
   compute most of them were in house. The nearest trials are different: 39 exploratory cells that enter against a breakout
   as soon as it happens, without waiting for a close back inside; fades near the session high or low; and 25 candle
   features given to a model, on gold only. In December 2026 one form of the false breakout was tried, with the outcome
   "tested, no" (appendix K, points 6 and 13); the other techniques named here remain never tried.
2. **"Every line closed" refers to the coverage map.** The 112 lines are the lines this study wrote down, not all known
   techniques. The closure is a decision taken with a written rule; for a technique that is not on the map it is not
   evidence.
3. **Many "0 pass" outcomes are not refutations.** In the thirteen rule families most cells were not detectable, including
   all 78 opening-range breakout cells. In the first daily crypto and gold direction trial 30 of the 42 cells were not
   detectable. "Did not pass" must be read with the power next to it.
4. **The criterion of the thirteen families was barely reachable.** The smallest possible p with 1 000 replicas (about
   0.001) is above the first Benjamini-Hochberg threshold (about 0.00009), so at least 12 cells had to reach the floor
   together; 7 did. The highest deflated Sharpe ratio was 0.023, against the 0.95 required.
5. **Direction as information and direction as gain are two questions.** No direction trial came close to the cumulative
   threshold on paying the cost. Against a coin, four gold cells at 15 and 30 minutes (51.5-51.8 % correct) are below it.
   They are far from the share needed to pay the cost.
6. **The confirmation period.** "Never read" refers to the files bought for confirmation, up to 22/12/2026. Other campaigns
   used other data that fall in the same calendar period (erratum 93).
7. **The count of p-values.** The 4 117 rows with a p include values set to 1 by convention, for cells that were not run,
   not measurable or without a position, and for informative rows. They make the correction stricter; they are not
   measurements.
8. **The 192 direction cells on gold** include 12 that used a broken indicator (erratum 44). Those 12 are not proved,
   rather than refuted.

---

## 11. Who earns and why

Who earns repeatedly, and thanks to what? This section reports what the studies consulted say, without extending them
beyond their sample. For each advantage it states whether the sources place it within reach of a retail trader; when
the sources do not say, it says so.

### 11.1 Persistent retail traders

A small group of retail traders earns repeatedly. Among the day traders of Taiwan, the top 500 of one year also earn
37.9 basis points a day net of commissions the following year; but less than 1 % of the whole population of day
traders is able to earn predictably and reliably positive abnormal returns net of commissions (Barber, Lee, Liu and
Odean, 2014). Coval, Hirshleifer and Shumway (2021) document persistent superior performance in a subset of individual
investors: those in the top decile in the first half of the sample then earn risk-adjusted returns of about 6 % a
year; the returns are not limited to the stocks on which those investors might have privileged information, although
the authors do not rule out that they reflect conditional risk premia.

The sources also suggest *where* the advantage of some retail traders lies. Ivković and Weisbenner (2005) find that
households prefer nearby companies and earn from their local holdings an additional annual return of 3.2 % over
non-local ones, higher among stocks outside the S&P 500, where the information asymmetry between local and distant
investors can be greater. It is an advantage of knowledge, on stocks, not on futures. By contrast, Barber, Lee, Liu and
Odean (2009) attribute almost all the losses of retail traders to aggressive orders: whoever takes liquidity pays.

### 11.2 Market makers and high-frequency traders

The second group is that of electronic intermediaries. Menkveld (2013) describes a large high-frequency trader (HFT)
that loses on its inventory positions but earns on the bid-ask spread: in both markets in which it operates, four
trades out of five are passive, that is, it is others who hit its quotes; its performance, the author adds, is very
sensitive to the assumptions on the cost of capital. Brogaard, Hendershott and Riordan (2014) find that HFTs trade in
the direction of permanent price changes with their liquidity-taking orders, that their liquidity-supplying orders
instead suffer adverse selection, and that the direction of their trades predicts prices over horizons of seconds.

The decisive advantage, in these studies, is relative speed. Baron, Brogaard, Hagströmer and Kirilenko (2019), on
Swedish stocks, find that differences in relative latency explain large differences in performance among HFT firms
and that those who improve their latency rank through colocation improve their results. In the 2017 working paper the
authors add that the industry is concentrated in a few firms, that revenue concentration does not decline over the
sample and that new entrants are usually slower, earn less and leave the market more often. Budish, Cramton and Shim
(2015) explain why: at high frequency correlations break down and leave mechanical arbitrage opportunities; the speed
race (*arms race*) is, for the authors, the symptom of a flaw of the continuous limit order book.

### 11.3 Funds and CTAs

For professional managers the decisive distinction is between gross and net return. Fama and French (2010) find that
the high costs of active management translate intact into lower returns for investors and that few funds produce
expected returns sufficient to cover their costs; adding back the expenses, funds with superior and inferior
performance do emerge. On commodity trading advisors (CTAs), Bhardwaj, Gorton and Rouwenhorst (2014) find that from
1994 to 2012 excess returns net of fees are not significantly different from zero, while gross of fees they were
6.1 %: the managers kept the performance as fees, and CTAs show no alpha relative to simple, publicly known strategies
on futures. Hurst, Ooi and Pedersen (2017) report the trend strategy also net of hypothetical fees of 2 % plus 20 % of
profits, but on 67 markets and with costs estimated with much uncertainty.
Who earns repeatedly, here, is often the manager who collects the fees, not necessarily the client.

### 11.4 Liquidity provision and risk premia

Part of the repeated gains is a compensation for a service or for a risk. Grossman and Miller (1988) model liquidity
as the meeting of demand and supply of immediacy: market makers supply it through their continuous presence and by
accepting the risk between the arrival of the buyer and that of the seller, and in the long run their number adjusts
until demand and supply are equal. Nagel (2012) interprets the returns of short-term equity reversal strategies as
returns to liquidity provision, which rise in periods of stress, consistently with financially constrained
intermediaries. On commodity futures, Kang, Rouwenhorst and Tang (2020) find that short-term position changes are
driven mainly by the liquidity demand of non-commercial traders, long-term ones by the hedging demand of commercial
traders, and that the two premia push expected returns in opposite directions: in this reading, whoever demands
liquidity in the short term pays for it to whoever supplies it. Moskowitz, Ooi and Pedersen (2012) find that
speculators profit from time series momentum at the expense of hedgers, and Koijen, Moskowitz, Pedersen and Vrugt
(2018) that carry strategies are exposed to recession, liquidity and volatility risks.

On the theoretical level, Grossman and Stiglitz (1980) describe an "equilibrium degree of disequilibrium": prices
reflect only in part the information of those who gather it, so that those who spend resources to obtain it receive a
compensation. Shleifer and Vishny (1997) recall that almost every arbitrage requires capital and is risky.

### 11.5 Which advantages, and for whom

The third column reports what the sources say about access for a retail trader; where they are silent, it says so.

| advantage | who has it, according to the sources | within reach of a retail trader? | source |
|---|---|---|---|
| relative speed (latency, colocation) | HFT firms; revenues concentrated in the fastest | no: according to the sources the latency rank is what counts, and slower new entrants earn less and exit more often | Baron et al. (2019; 2017 working paper); Budish et al. (2015); Aït-Sahalia et al. (2026) |
| liquidity provision (capturing the spread) | market makers and HFTs with passive orders | the sources do not measure it for retail traders; they indicate that whoever takes liquidity loses and that even the passive orders of HFTs suffer adverse selection | Menkveld (2013); Brogaard et al. (2014); Barber et al. (2009); Grossman and Miller (1988) |
| order flow and order book data | high-frequency traders, researchers with quote and trade data | the sources do not say whether a retail trader can buy them; the horizon over which they predict is seconds | Sirignano and Cont (2019); Brogaard et al. (2014) |
| low execution costs and commissions | institutions | the sources do not measure a retail trader's costs on CME futures (on Taiwan futures they are more than half of the net loss of day traders: Kuo and Lin 2013, section 4.6); they document that retail traders lose mainly with aggressive orders and that institutions gain | Barber et al. (2009); Novy-Marx and Velikov (2016) |
| capital and diversification over dozens of markets | futures managers and CTAs | the sources study 58-67 markets and do not say whether the result can be obtained with a small account; they recall that arbitrage requires capital | Moskowitz et al. (2012); Hurst et al. (2017); Shleifer and Vishny (1997) |
| risk premium (momentum, carry, others' hedging) | speculators who take on the hedgers' risk | in principle yes, but as compensation for recession, liquidity and volatility risks, not as a sure gain | Moskowitz et al. (2012); Koijen et al. (2018); Kang et al. (2020) |
| local or sector knowledge | some individual investors | yes, for some retail traders, on stocks of small, nearby companies; the sources do not study it on index or gold futures | Ivković and Weisbenner (2005); Coval et al. (2021) |
| persistent skill in day trading | less than 1 % of the day traders studied | yes, but rare; the sources do not say how to recognise it in advance | Barber et al. (2014); Barber et al. (2020) |
| management fees | fund managers and CTAs | not a trading advantage: it is the role of whoever manages other people's money | Bhardwaj et al. (2014); Fama and French (2010) |

### 11.6 What the sources do not say

None of the studies consulted concerns a retail trader trading CME micro futures with an account of 10-15 thousand
Swiss francs [N35] (Ferko, Mixon and Onur 2024, section 4.6, include micro contracts, but without trades closed within the day). The sources do not show that every edge is closed to a retail trader: a small, persistent group
exists, among the day traders of Taiwan as among the individual investors studied by Coval, Hirshleifer and Shumway
(2021). Taken together, however, in the sources consulted repeated gains go mostly with advantages that do not depend
on forecasting skill alone on public price data: speed, the role of intermediary, capital and diversification, low
costs, specific knowledge, or the explicit taking on of a risk that someone else pays to give up.

### 11.7 Costs, speed and capital: the distance in orders of magnitude

The previous sections say who earns. This one sets side by side, in orders of magnitude, the conditions of a retail
trader like the one in the study and those that public price lists and studies reserve for exchange members and
high-frequency traders. The quantities in one row are not always the same measure: the factor indicates a distance,
not an exact ratio.

| item | retail trader (this study) | institution | factor | source |
|---|---|---|---|---|
| exchange fee, micro indices, per side | non-member fee, 0.35 $ (section 5.3) [N43] | 0.08 $ for members and member firms | about 4 | CME (2026a) |
| exchange fee, E-mini, per side | 1.38 $ as non-member | 0.40 $; with the highest volume discount, 0.15 $ net | from 3.5 to about 9 | CME (2026a) |
| IBKR commission, micro | first tier (up to 1 000 contracts a month), section 5.3 | 0.10 $ above 20 000 contracts a month | 2.5 | IB UK (2026a) |
| commission of an institution | — | not found in public sources | — | — |
| network to Chicago | Zurich-Chicago, round trip between servers: median about 113 ms | direct link in Aurora: 42.4 µs (vendor figure) | about 10³ | WonderNetwork; Databento |
| data updates | snapshots every 250 ms from the broker's API | latency races: modal duration 5-10 µs | from 2.5 to 5 × 10⁴ | IBKR, TWS API documentation; Aquilina et al. (2022) |
| decision horizon | one-minute bars | same races, 5-10 µs | about 10⁷ | Aquilina et al. (2022) |
| market data, per month and per exchange | non-professional, top of book: 1.55 $; depth: 12.10 $ | professional terminal: 134.50 $; automated use for own account: from 609 to 3 640 $ | from about 90 to about 2 300 | CME (2026b) |
| initial margin, Nasdaq-100 | MNQ: 2 778 $ intraday, 3 969 $ overnight | NQ: 27 781 $ and 39 687 $ | 10 | IBKR (2025) |

On fees the distance is real but small: the exchange charges a non-member about four times a member's fee on the micro
indices, and IBKR goes down to 0.10 dollars only above 20 000 contracts a month. The exchange price list warns that it
is a guide, not a rule. What an institution pays its own broker was not found. On micro crude oil too, the non-member
fee is double the member fee (CME, 2026). The sources of section 11.2 do not compare fees and spreads: as the decisive
advantage they point to speed.

On speed the distance is three or four orders of magnitude, and seven if one looks at the decision horizon. Aquilina,
Budish and O'Neill (2022) find, on FTSE 100 stocks, very frequent races, of 5-10 millionths of a second in the most
common case, won or lost more than 80 % of the time by six firms. On the S&P 500 future and its ETF, Budish, Cramton and
Shim measure a median duration of arbitrage opportunities that fell from 97 milliseconds in 2005 to 7 in 2011, and a
Chicago-New Jersey round trip of 8.5 milliseconds over microwave (2013 working paper). From Zurich, the network to
Chicago alone costs about 113 milliseconds round trip, before any processing. The latency of an order through the
broker's API was not found in a verifiable source. The study did not test strategies that require executing below one
second.

Data and capital widen the distance. Between top of book for a non-professional and the licence for automated use for
own account there are two or three orders of magnitude, and colocation fees were not found. The full-size contract
costs less in proportion to the notional (section 5b), but a single NQ requires 39 687 dollars of overnight initial
margin on the IBKR page of 19/11/2025, ten times an MNQ; the IB UK page read on 22/11/2026 (IB UK, 2026b) gives
46 373 and 4 637 dollars, with the same ratio. With 15 000 Swiss francs an NQ does not fit, unless a franc is worth more
than about 2.65 dollars with the first figures or about 3.09 with the second. Margins change often; the capital per
family is in section 8.8.

---

## 12. Lessons

### 12.1 Lessons for those doing research with agents

1. **Separate the roles, and know what the separation does not do.** The separation between whoever writes the plan,
   whoever executes and whoever validates found many errors; but it found them afterwards. The rules that matter must
   be enforced by code (canary fingerprints in the plan, cost check at the top, mask on the closed data, hard error if
   the commit changes during a run), not left to context.
2. **The validator must recalculate, not reread.** Among the errors in the numbered list of section 7.3, those for
   which it is known who found them came mostly from recalculations done with its own code, starting from the raw
   outputs (for some entries the list does not say; in the agents' log of September 10 rows with a known discoverer
   come from other roles or from a test, and for the others the means is not written); what a simple rereading of the
   report would have found was not tested.
3. **Long documents grow at the tail.** Two losses of text (entries 54 and 55) came from whole rewrites done by an
   agent; a mechanical check that the earlier text stays identical costs little.
4. **Every number with its source.** A number without the command that recalculates it gets distorted from one
   document to the next; for the same reason this report gives a source label to every number that comes from a
   project result (the rules are in the box at the top), verifiable from outside only in part (section 10.6). Even so
   it is not enough on its own: a check by the validator on 21/11, with an empty context, found numbers still without a
   label and some differing from the source, and the corrections are recorded in the accompanying file.
5. **The decisions that matter stay with the person.** Purchases, opening the closed data, money, closures: the agents
   can prepare the decision, not take it.

### 12.2 Lessons for those doing systematic trading as a retail trader

1. **Set a cap on time and spending first.** This project was closed with a rule written beforehand only at the end,
   after closures declared and reopened (05-06/10 and 16/11 and, after the clause of 19/11, 24/11, 26/11 and 27/11; section 8.5). A cap set at the start, in months and in money, and a closure rule written
   before the trials would have raised the question of closure earlier; what answer they would have given cannot be
   verified. The project, for that matter, accounted for neither the time nor the spending (section 7.5).
2. **Count all the trials.** Every variant tried and discarded raises the threshold of the next one. Whoever does not
   count them always overrates the last one.
3. **Check the entry price before everything else.** The costliest defect of the project was worth twice the edge
   and was a one-minute difference in the price.
4. **Compute the power before the data.** Knowing in advance that a trial cannot see the effect sought saves months
   of work and useless purchases.
5. **Compare with simply staying long.** Many rules earned because the market was rising; the comparison with simple
   exposure, and with random entries at the same time of day and volatility, removes this illusion.
6. **Take costs from the price list, not from memory.** A notional computed with the wrong price had inflated a cost
   by 11.4 times [N50].
7. **Capital is a constraint, not a detail.** With 15 000 Swiss francs the trend on a portfolio of micros stopped
   before the returns, because not enough asset classes fitted [N96], and on other lines capital excluded markets or
   horizons (section 8.8).

---

## 13. Conclusion

The project searched, with a method that grew progressively stricter, for a rule that a retail trader could use to
earn on futures after real costs, and did not find it. It leaves a ledger of the trials, a list of the errors, a
reusable method and a map of the lines the study considered, with the reason why some were not tried.

### 13.1 What can be concluded

- With one-minute bars and top-of-book quotes, at a retail trader's costs on micro contracts, in the markets and years
  studied, **no intraday directional rule was found** that passes its own gain criterion written beforehand. It was
  not the cumulative correction that stopped them, which no direction trial came close to (section 6.5), but the
  campaign's criterion.
- What the models learn well on these bars is **when** the market will move, and this is mostly clock and recent
  volatility. The direction, where it shows, is too small to pay the costs.
- On the 2024-2025 exam period, opened once after the closure, the "when" model **holds on new data** on the Nasdaq
  and the S&P 500 (on gold the trial does not decide), but there it **beats a simple hour-plus-volatility rule by less
  than the useful margin**: the sealed reading points to that rule on the Nasdaq and the S&P 500, not on gold, and no
  gain was measured. The period had already been touched by nearby trials: it is a research hypothesis (section 8.9).
- Many negatives are **not detected with the power available**, not false: with the cumulative thresholds given by
  the number of trials already done on the same years, a small effect on those data would not pass the correction,
  with these means and this power.
- The only certified rule is a controlled form of market exposure, not an advantage, and with the starting capital it
  cannot be run as certified.
- The extension of 26/11 ran no trial: trade volumes, direction at days to months on long histories and full-size
  contracts with more capital were closed almost all for power below 60 %, the 5-minute volumes for the data budget
  (power 62 %), and three questions because their power could not be computed; the clause sealed beforehand closes the search
  for every capital up to 250 000 francs and for all the data in house (sections 8.10 and 8.11).
- The total closure of 27/11 also gave a final state to the lines that remained on the coverage map: with the cheapest broker nothing changes (exchange fees and spread are the same for everyone); options with real prices are not bought because the power is below 0.1 %; of the 112 lines of the map 54 are proved, 40 not examinable and 18 out of reach, none without a state. Section 8.13 says what we know, what we do not know and what cannot be known with these means.
- A strict method, applied with software agents, produces results that can be recalculated within the project and a
  ledger of the trials, with the gaps declared in section 10.4; verification from outside remains limited (section
  10.6), and the method does not by itself produce compliance with its own rules.

### 13.2 What cannot be concluded

- That an intraday advantage cannot exist in general: on other data (full order book, millisecond trades), other
  instruments, other costs, other capital or other information the answer may be different.
- That the paths not examined for lack of power are closed by the data: they are closed by a written rule.
- That the slow system will work: its numbers are on the history on which it was written.
- That the "when" is independently confirmed: the exam period had already been touched by nearby trials, and the
  positive verdicts of the trial remain research hypotheses (sections 8.9 and 10.1).
- That the effects in the literature do not exist: this study did not replicate them in its conditions, which are not
  those of the original works.

---

**After the trials of December 2026 (version 2.3.0).** Appendix K does not change the conclusions of this
section. The study found neither a steady gain nor a single automatic system that always works; many trials had little power, so
this does not show that it cannot be done. That techniques work in rotation is an untested hypothesis. The closure clause
was not respected for those trials, and the period from 28/9/2025 was read once for the "when" (errata 92 and 93).

## References

The entries were reopened on 21/11/2026, mostly on the abstract page only (section 4), except where indicated; Holm (1979), Aquilina et al. (2022) and the price lists on 22/11/2026; the three sources of the power calculation of section 8.10 (Arnott et al., Chordia, Roll and Subrahmanyam, Lempérière et al.) on 26/11/2026; the nine sources of section 4.6 on 1/1/2027; addresses, level of verification and matching sentences are in [`VERIFIED_REFERENCES.md`](VERIFIED_REFERENCES.md).

- **Arnott, R. D., Clements, M., Kalesnik, V., Linnainmaa, J. T. (2018).** Factor Momentum. Working paper, SSRN 3116974. doi:10.2139/ssrn.3116974. Published as Arnott, R. D., Kalesnik, V., Linnainmaa, J. T. (2023), Factor Momentum, *Review of Financial Studies* 36(8), 3034-3070, doi:10.1093/rfs/hhad006.
- **Asness, C. S., Moskowitz, T. J., Pedersen, L. H. (2013).** Value and Momentum Everywhere. *Journal of Finance* 68(3), 929-985. doi:10.1111/jofi.12021.
- **Aït-Sahalia, Y., Fan, J., Xue, L., Zhu, X. (2026).** How and When Are High-Frequency Stock Returns Predictable? *Management Science* 72(9), 7792-7815. doi:10.1287/mnsc.2022.02435. (The NBER working paper 30366, 2022, has Yifeng Zhou as fourth author; the published article, according to the Crossref record deposited by the publisher and the "Published Versions" entry of the NBER page, consulted on 22/11/2026, has Xiaonan Zhu.)
- **Aquilina, M., Budish, E., O'Neill, P. (2022).** Quantifying the High-Frequency Trading "Arms Race". *Quarterly Journal of Economics* 137(1), 493-564. doi:10.1093/qje/qjab032.
- **Almeida, Freire, Hizmeri (2025).** 0DTE Asset Pricing. Working paper (read in the saved pdf on 27/11/2026; the authors' initials were not recorded).
- **Bailey, D. H., Borwein, J. M., López de Prado, M., Zhu, Q. J. (2017).** The Probability of Backtest Overfitting. *Journal of Computational Finance* 20(4), 39-69. doi:10.21314/JCF.2016.322.
- **Bailey, D. H., López de Prado, M. (2014).** The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality. *Journal of Portfolio Management* 40(5), 94-107. doi:10.3905/jpm.2014.40.5.094.
- **Baltussen, G., Da, Z., Lammers, S., Martens, M. (2021).** Hedging Demand and Market Intraday Momentum. *Journal of Financial Economics* 142(1), 377-403. doi:10.1016/j.jfineco.2021.04.029.
- **Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T. (2009).** Just How Much Do Individual Investors Lose by Trading? *Review of Financial Studies* 22(2), 609-632. doi:10.1093/rfs/hhn046.
- **Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T. (2014).** The Cross-Section of Speculator Skill: Evidence from Day Trading. *Journal of Financial Markets* 18, 1-24. doi:10.1016/j.finmar.2013.05.006.
- **Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T., Zhang, K. (2020).** Learning, Fast or Slow. *Review of Asset Pricing Studies* 10(1), 61-93. doi:10.1093/rapstu/raz006.
- **Barber, B. M., Odean, T. (2000).** Trading Is Hazardous to Your Wealth: The Common Stock Investment Performance of Individual Investors. *Journal of Finance* 55(2), 773-806. doi:10.1111/0022-1082.00226.
- **Baron, M., Brogaard, J., Hagströmer, B., Kirilenko, A. (2019).** Risk and Return in High-Frequency Trading. *Journal of Financial and Quantitative Analysis* 54(3), 993-1024. doi:10.1017/S0022109018001096.
- **Benhamou, E., Ohana, J.-J., Guez, B., Setrouk, E., Saadi, C., Jacquot, T. (2026).** Can We Stop the Backtest Yet? Anytime-Valid Promotion Tests for Adaptive Financial Research Agents. arXiv:2611.03384, 2/11/2026.
- **Benjamini, Y., Hochberg, Y. (1995).** Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing. *Journal of the Royal Statistical Society, Series B* 57(1), 289-300. doi:10.1111/j.2517-6161.1995.tb02031.x.
- **Bhardwaj, G., Gorton, G. B., Rouwenhorst, K. G. (2014).** Fooling Some of the People All of the Time: The Inefficient Performance and Persistence of Commodity Trading Advisors. *Review of Financial Studies* 27(11), 3099-3132. doi:10.1093/rfs/hhu040.
- **Boyarchenko, N., Larsen, L. C., Whelan, P. (2026).** The Disappearing Overnight Drift. *Liberty Street Economics*, Federal Reserve Bank of New York, 1/7/2026.
- **Brogaard, J., Hendershott, T., Riordan, R. (2014).** High-Frequency Trading and Price Discovery. *Review of Financial Studies* 27(8), 2267-2306. doi:10.1093/rfs/hhu032.
- **Budish, E., Cramton, P., Shim, J. (2015).** The High-Frequency Trading Arms Race: Frequent Batch Auctions as a Market Design Response. *Quarterly Journal of Economics* 130(4), 1547-1621. doi:10.1093/qje/qjv027.
- **Chague, F., De-Losso, R., Giovannetti, B. (2020).** Day Trading for a Living? Textos para discussão 525, FGV EESP, Fundação Getulio Vargas (also SSRN 3423101, 2019). Working paper, not a journal article.
- **Chen, A. Y., Velikov, M. (2023).** Zeroing In on the Expected Returns of Anomalies. *Journal of Financial and Quantitative Analysis* 58(3), 968-1004. doi:10.1017/S0022109022000874.
- **Chordia, T., Goyal, A., Saretto, A. (2020).** Anomalies and False Rejections. *Review of Financial Studies* 33(5), 2134-2179. doi:10.1093/rfs/hhaa018.
- **Chordia, T., Roll, R., Subrahmanyam, A. (2005).** Evidence on the Speed of Convergence to Market Efficiency. *Journal of Financial Economics* 76(2), 271-292. doi:10.1016/j.jfineco.2004.06.004.
- **Chordia, T., Subrahmanyam, A., Tong, Q. (2014).** Have Capital Market Anomalies Attenuated in the Recent Era of High Liquidity and Trading Activity? *Journal of Accounting and Economics* 58(1), 41-58. doi:10.1016/j.jacceco.2014.06.001.
- **Coval, J. D., Hirshleifer, D., Shumway, T. (2021).** Can Individual Investors Beat the Market? *Review of Asset Pricing Studies* 11(3), 552-579. doi:10.1093/rapstu/raab017.
- **Fama, E. F., French, K. R. (2010).** Luck versus Skill in the Cross-Section of Mutual Fund Returns. *Journal of Finance* 65(5), 1915-1947. doi:10.1111/j.1540-6261.2010.01598.x.
- **Ferko, A., Mixon, S., Onur, E. (2024).** Retail Traders in Futures Markets. CFTC, Office of the Chief Economist, Staff Papers 2023-002.
- **Fischer, T., Krauss, C. (2018).** Deep Learning with Long Short-Term Memory Networks for Financial Market Predictions. *European Journal of Operational Research* 270(2), 654-669. doi:10.1016/j.ejor.2017.11.054.
- **Gao, L., Han, Y., Li, S. Z., Zhou, G. (2018).** Market Intraday Momentum. *Journal of Financial Economics* 129(2), 394-414. doi:10.1016/j.jfineco.2018.05.009.
- **Gençay, E. (2026).** What survives honest evaluation? Leakage-safe, search-aware assessment of LLM-driven trading strategy discovery. arXiv:2608.27734, 27/8/2026.
- **Grant, J. L., Wolf, A., Yu, S. (2005).** Intraday Price Reversals in the US Stock Index Futures Market: A 15-Year Study. *Journal of Banking & Finance* 29(5), 1311-1327. doi:10.1016/j.jbankfin.2004.04.006.
- **Grossman, S. J., Miller, M. H. (1988).** Liquidity and Market Structure. *Journal of Finance* 43(3), 617-633. doi:10.1111/j.1540-6261.1988.tb04594.x.
- **Grossman, S. J., Stiglitz, J. E. (1980).** On the Impossibility of Informationally Efficient Markets. *American Economic Review* 70(3), 393-408. JSTOR 1805228 (no DOI registered on Crossref).
- **Gu, S., Kelly, B., Xiu, D. (2020).** Empirical Asset Pricing via Machine Learning. *Review of Financial Studies* 33(5), 2223-2273. doi:10.1093/rfs/hhaa009.
- **Hansen, P. R. (2005).** A Test for Superior Predictive Ability. *Journal of Business & Economic Statistics* 23(4), 365-380. doi:10.1198/073500105000000063.
- **Harvey, C. R. (2017).** Presidential Address: The Scientific Outlook in Financial Economics. *Journal of Finance* 72(4), 1399-1440. doi:10.1111/jofi.12530.
- **Harvey, C. R., Liu, Y. (2015).** Backtesting. *Journal of Portfolio Management* 42(1), 13-28. doi:10.3905/jpm.2015.42.1.013.
- **Harvey, C. R., Liu, Y., Zhu, H. (2016).** … and the Cross-Section of Expected Returns. *Review of Financial Studies* 29(1), 5-68. doi:10.1093/rfs/hhv059.
- **Holm, S. (1979).** A Simple Sequentially Rejective Multiple Test Procedure. *Scandinavian Journal of Statistics* 6(2), 65-70. JSTOR 4615733.
- **Hou, K., Xue, C., Zhang, L. (2020).** Replicating Anomalies. *Review of Financial Studies* 33(5), 2019-2133. doi:10.1093/rfs/hhy131.
- **Hurst, B., Ooi, Y. H., Pedersen, L. H. (2017).** A Century of Evidence on Trend-Following Investing. *Journal of Portfolio Management* 44(1), 15-29. doi:10.3905/jpm.2017.44.1.015.
- **Ivković, Z., Weisbenner, S. (2005).** Local Does as Local Is: Information Content of the Geography of Individual Investors' Common Stock Investments. *Journal of Finance* 60(1), 267-306. doi:10.1111/j.1540-6261.2005.00730.x.
- **Jensen, T. I., Kelly, B., Pedersen, L. H. (2023).** Is There a Replication Crisis in Finance? *Journal of Finance* 78(5), 2465-2518. doi:10.1111/jofi.13249.
- **Jordan, D. J., Diltz, J. D. (2003).** The Profitability of Day Traders. *Financial Analysts Journal* 59(6), 85-94. doi:10.2469/faj.v59.n6.2578.
- **Kang, W., Rouwenhorst, K. G., Tang, K. (2020).** A Tale of Two Premiums: The Role of Hedgers and Speculators in Commodity Futures Markets. *Journal of Finance* 75(1), 377-417. doi:10.1111/jofi.12845.
- **Koijen, R. S. J., Moskowitz, T. J., Pedersen, L. H., Vrugt, E. B. (2018).** Carry. *Journal of Financial Economics* 127(2), 197-225. doi:10.1016/j.jfineco.2017.11.002.
- **Krauss, C., Do, X. A., Huck, N. (2017).** Deep Neural Networks, Gradient-Boosted Trees, Random Forests: Statistical Arbitrage on the S&P 500. *European Journal of Operational Research* 259(2), 689-702. doi:10.1016/j.ejor.2016.10.031.
- **Kuo, W.-Y., Lin, T.-C. (2013).** Overconfident Individual Day Traders: Evidence from the Taiwan Futures Market. *Journal of Banking & Finance* 37(9), 3548-3561. doi:10.1016/j.jbankfin.2013.04.036.
- **Kurov, A., Wolfe, M. H., Gilbert, T. (2021).** The Disappearing Pre-FOMC Announcement Drift. *Finance Research Letters* 40, 101781. doi:10.1016/j.frl.2020.101781.
- **Lempérière, Y., Deremble, C., Seager, P., Potters, M., Bouchaud, J.-P. (2014).** Two Centuries of Trend Following. *Journal of Investment Strategies* 3(3), 41-61. doi:10.21314/JOIS.2014.043. arXiv:1404.3274.
- **Li, X., Zeng, Y., Xing, X., Xu, J., Xu, X. (2025).** Profit Mirage: Revisiting Information Leakage in LLM-based Financial Agents. arXiv:2510.07920, 9/10/2025.
- **McLean, R. D., Pontiff, J. (2016).** Does Academic Research Destroy Stock Return Predictability? *Journal of Finance* 71(1), 5-32. doi:10.1111/jofi.12365.
- **Menkveld, A. J. (2013).** High Frequency Trading and the New Market Makers. *Journal of Financial Markets* 16(4), 712-740. doi:10.1016/j.finmar.2013.06.006.
- **Mesfin, M. (2026a).** Sequential Structure in Intraday Futures Data: LSTM vs Gradient Boosting on MNQ. arXiv 2605.17724 (preprint, not peer-reviewed).
- **Mesfin, M. (2026b).** Structural Limits of OHLCV-Based Intraday Momentum Signals in MNQ Futures: A Systematic Falsification Study. arXiv:2605.04004, v3, 15/9/2026.
- **Moskowitz, T. J., Ooi, Y. H., Pedersen, L. H. (2012).** Time Series Momentum. *Journal of Financial Economics* 104(2), 228-250. doi:10.1016/j.jfineco.2011.11.003.
- **Nagel, S. (2012).** Evaporating Liquidity. *Review of Financial Studies* 25(7), 2005-2039. doi:10.1093/rfs/hhs066.
- **Novy-Marx, R., Velikov, M. (2016).** A Taxonomy of Anomalies and Their Trading Costs. *Review of Financial Studies* 29(1), 104-147. doi:10.1093/rfs/hhv063.
- **Romano, J. P., Wolf, M. (2005).** Stepwise Multiple Testing as Formalized Data Snooping. *Econometrica* 73(4), 1237-1282. doi:10.1111/j.1468-0262.2005.00615.x.
- **Rosa, C. (2022).** Understanding Intraday Momentum Strategies. *Journal of Futures Markets* 42(12), 2218-2234. doi:10.1002/fut.22375.
- **Saretto, A. (2005).** Option Returns and the Cross-Sectional Predictability of Implied Volatility. Working paper (text read on 27/11/2026; the published version, Goyal and Saretto, *Journal of Financial Economics*, 2009, was not read).
- **Securities and Exchange Board of India (2026).** Profitability of Individual Traders in the Equity Derivatives Segment (FY25-FY26), August 2026.
- **Shleifer, A., Vishny, R. W. (1997).** The Limits of Arbitrage. *Journal of Finance* 52(1), 35-55. doi:10.1111/j.1540-6261.1997.tb03807.x.
- **Sirignano, J., Cont, R. (2019).** Universal Features of Price Formation in Financial Markets: Perspectives from Deep Learning. *Quantitative Finance* 19(9), 1449-1459. doi:10.1080/14697688.2019.1622295.
- **Sullivan, R., Timmermann, A., White, H. (1999).** Data-Snooping, Technical Trading Rule Performance, and the Bootstrap. *Journal of Finance* 54(5), 1647-1691. doi:10.1111/0022-1082.00163.
- **White, H. (2000).** A Reality Check for Data Snooping. *Econometrica* 68(5), 1097-1126. doi:10.1111/1468-0262.00152.


### Price lists and documentation

Pages read on 22/11/2026 (the CME and IBKR pages refuse automated reads: the Wayback Machine copies listed in
[`VERIFIED_REFERENCES.md`](VERIFIED_REFERENCES.md) were read, to be rechecked in a browser before citing them
elsewhere; every figure taken from them, with its original link, is in
[`docs/PRICE_LIST_SOURCES.md`](../docs/PRICE_LIST_SOURCES.md)).

- **CME Group (2026a).** CME Equity Product Fee Schedules, as of October 19, 2026.
- **CME Group (2026b).** CME Group Fee List: CME, CBOT, NYMEX and COMEX Information. Effective June 1, 2026 (market data).
- **CME (2026).** Submission to the CFTC no. 26-496, CME/CBOT/NYMEX/COMEX Exchange Transaction Fee Amendments Effective October 1, 2026.
- **Interactive Brokers (U.K.) (2026a).** Commissions: Futures and Futures Options, IBKR Pro.
- **Interactive Brokers (2025).** Futures margin requirements (page of 19/11/2025).
- **Interactive Brokers (U.K.) (2026b).** Futures & FOPs Margin Requirements, US exchanges (page read on 22/11/2026).
- **Interactive Brokers.** TWS API documentation: Streaming Market Data; Introduction.
- **Databento.** Documentation "Locations and network connectivity"; blog "CME colocation" (19/12/2025). Data vendor: vendor figures, not independent measurements.
- **WonderNetwork.** Ping time between Zurich and Chicago (hourly measurements between servers, 08-22/11/2026).

---

## 14. Appendices

### Appendix A. The ledger

The ledger of the trials is the file `ledger/ledger.csv` of the study's repository. It is the public copy of the single
private ledger, regenerated from it by a script that renames the columns into English, removes the absolute paths of
the private archive, checks that no cell contains credentials, addresses or price series, removes from the fields of
the measurements and of the parameters the costs, spreads, notionals, net figures and break-even thresholds from which
the vendor's prices could be traced back (the list of removed keys is in the ledger's README), and verifies that the
number and order of the rows stay identical. The ledger contains only statistics: no price column and no row-by-row
market data.

**Counts of the single ledger** [N1] [N2]: 7 394 rows; 133 distinct campaigns; 4 117 rows with a p-value; 283 rows
without a date (cells declared and never run); 21 rows marked "outside the cumulative N"; dates from 29/08/2026 to
27/11/2026. The public copy `ledger/ledger.csv` has 7 394 rows: the private ledger has 7 417, and the 23 extra are the
descriptive rows of Project 2 (phase 1 and the tournament of methods), a later project outside this study, which the build
script excludes by campaign prefix with an expected count; the others have p-values and instruments identical row by row
to those of the private ledger; the sha256 fingerprint of the public copy is
`0acd7967e63faa402360658de903bd9446fbc61c92b53f76e302113b182da0d1` [N122]. At the closure of 22/11 the ledger had
7 311 rows in 119 campaigns; the 9 rows added on 24/11 are the exam trial of the "when" (section 8.9); the 36 rows added
in version 1.3.0 are phase 0 of Project 2 of 25/11 (18 rows in 4 campaigns, 6 of them controls outside the cumulative
N; errata 85) and the extension of 26/11 (18 rows in 3 campaigns, section 8.10); the 38 rows added in version 2.0.0 are the total closure of 27/11 (6 campaigns, section 8.12). Each time the earlier rows stayed
identical.

**What a row is.** A row is a cell as the campaign itself counts it: the unit of its "0 out of N" (a target, a rule per
horizon per instrument, a model configuration, a comparison). Cells declared in a plan and never run are rows too. A
cell measured several times has a single row. The p-value is the cell's raw one, never corrected. The date is that of
the source document, not of the recording.

**Columns** (private name · public name · content):

| private | public | content |
|---|---|---|
| `data` | `date` | date of the source document (YYYY-MM-DD); empty for cells never run |
| `campagna` | `campaign` | campaign (a plan or a written instruction from the author to the agents, or a block of one) |
| `strumento` | `instrument` | instrument as the source names it |
| `rilevatore` | `detector` | the detector or filter of the "when", if the campaign distinguishes it |
| `direzione` | `direction` | direction or side technique |
| `variante` | `variant` | identifier of the cell within the campaign |
| `parametri` | `parameters` | compact JSON with the cell's parameters |
| `seed` | `seed` | random seeds, if the run's manifest records them |
| `hash_dati` | `data_hash` | sha256 of the run's inputs, not of the raw prices |
| `metrica` | `metrics` | compact JSON with the measured statistics and the outcome written by the source |
| `p_value` | `p_value` | raw p-value of the cell |
| `modello` | `model` | model of each role, only from 21/10/2026 |
| `effort` | `effort` | reasoning level of the same roles, same coverage |
| `fonte` | `source` | relative path in the private archive of the file from which the row was read |

The values are not translated: names of the campaigns, of the variants and outcome words stay in Italian, because they
are the identifiers of the reports and of the plans.

### Appendix B. Glossary

- **a₁**: unit of move size used by the pipeline, the hourly ATR divided by √60.
- **ATR** (*average true range*): average range of the bars, a measure of volatility.
- **AUC** (*area under the curve*): probability that a model ranks a positive case above a negative one; 0.5 is chance,
  1 is perfection.
- **Canary**: a trial with a known outcome run on the real code before the real data.
- **Carry**: return that comes from the difference between expiries or from the funding rate, not from the price move.
- **CFTC**: the US futures authority; every week it publishes positions by type of trader (COT report).
- **CME**: Chicago Mercantile Exchange, the exchange of US futures on indices, gold and more.
- **2024-2025 exam period and confirmation**: periods kept closed for the final judgement, to be opened once. The exam
  period was opened once on 24/11, for the "when" model only (section 8.9); the confirmation on 22/12/2026, for the simple "when" rule (appendix K, erratum 93).
- **ETF**: exchange-traded fund.
- **Future; micro and full-size**: contract to buy or sell an asset at a future date; the micro (MGC, MES, MNQ) is the
  small version of the full-size contract (GC, ES, NQ).
- **GBM** (*gradient boosting machine*): model made of many decision trees built in sequence.
- **Holm**: step-down correction for multiple trials; "cumulative" when N is the number of trials in the ledger on the
  underlying.
- **IB UK, IBKR Pro**: Interactive Brokers (UK) and its fee plan, the official source of the commissions.
- **INVALID, FALSIFIED, INCONCLUSIVE, CONFIRMED**: the four verdicts (section 6.8).
- **Null hypothesis with re-selection**: simulated world without an effect in which the whole selection procedure is
  repeated.
- **Gross, net**: gain before and after costs.
- **LSTM** (*long short-term memory*): recurrent neural network that reads sequences.
- **Perpetual; funding rate**: crypto futures without expiry; periodic payment between those who are long and those
  who are short.
- **Sealed plan**: plan written before the data, with sha256 fingerprint and time recorded; after the seal it is not
  touched.
- **Power**: probability that a trial sees the effect sought if it is there; below 60 % the trial is not examined.
- **Basis point** (bps): one hundredth of a percentage point.
- **When, how much, which way**: moment of a large move, its size, its direction.
- **Ledger**: list of all the trials, one row per trial.
- **Critical reviewer**: agent that rereads the finished work and looks for defects.
- **Roll**: switch from one expiry of the future to the next.
- **SHAP**: measure of the contribution of each column to a prediction.
- **Sharpe**: average gain divided by its standard deviation, usually on an annual basis.
- **Spread**: difference between the best selling price and the best buying price.
- **T-bill**: 3-month US Treasury bill, used as the risk-free rate.
- **Tick**: minimum price increment of a contract.
- **Look-ahead**: using by mistake a piece of data that did not yet exist at the moment of the decision.
- **Validator**: agent that recomputes the numbers with its own code and issues the verdict.
- **VIX**: index of the expected volatility of the S&P 500.

### Appendix C. How to reproduce

What can be reproduced depends on what one has.

1. **With the public repository alone.** All the counts of the ledger (rows, campaigns, rows with a p, dates, N per
   perimeter) can be recounted, and the cumulative Holm correction can be redone on the file `ledger/ledger.csv` with
   the commands of appendix E. The repository `prereg-research-agents` contains a generic version of the cumulative
   Holm tool and of the single-file cost check; it uses a ledger with its own columns, and to apply it to this ledger
   the columns must be converted. The fees of the public cost file can be rechecked against the official price lists
   cited with address and date.
2. **By buying the data again.** The document `docs/reproduce.md` lists vendor, dataset, symbols, schemas, periods,
   number of rows and fingerprints of the files needed to buy again the same bars and quotes from Databento. With
   those data and the method described here, the measurements can be redone, not copied: the code of the pipeline and
   of the LSTM chain is in this repository (`pipeline/`, `phase1_lstm/`), that of the other campaigns is not.
3. **With the private archive.** Whoever has access to the private archive finds, for every number in this report, the
   file, the row or the key and the command that recomputes it in the companion file of the labels; the slow system
   has a non-regression check that compares the numbers bit-identically with the certificate.

What cannot be reproduced: no raw market data, no row-by-row derived series, no configuration of the live system.

### Appendix D. Table of the campaigns

One row per main campaign, in date order, with the code of the map of section 8.1. The trials are rows of the ledger,
except where "reports" is stated. The full list, campaign by campaign, is in the repository's campaign summary
(`ledger/campaign_summary.csv`, regenerated on the ledger of 7 394 rows: 133 campaigns [N123]). Source of the rows:
[N115]; the row of 24/11: [N185]; the three rows of 26/11 (extension, section 8.10): [N203]; the six rows of 27/11 (total closure, section 8.12): [N213].

| dates (2026) | code | campaign | markets | trials | outcome |
|---|---|---|---|---|---|
| up to 31/08 | A1 | multi-stage LSTM chain | gold, bitcoin | 27 (only 29-31/08) | withdrawn after the look-ahead |
| 05-14/09 | H1 | gold options and "last attempts" | options on GC, gold, bitcoin, silver | 12 | discarded or falsified |
| 06-10/09 | E1 | basket of 6 micros: momentum, carry, relative value | 6 micros | 11 | was "falsified"; for the 12-month trend the comparison with chance is not valid (erratum 101) |
| 07-14/09 | A2 | revalidation of 14 LSTM techniques | MGC, MBT | 36 | 0 confirmed, 9 falsified, 3 undecided, 2 invalid |
| 10/09 | F2 | model on the single trade | MGC | 3 | 2 falsified, 1 invalid |
| 10/09 | H2 | volatility premium on the Cboe indices | Cboe indices | 3 | premium, not edge |
| 10/09 | E2 | trend on 13 and 26 markets with ETFs | ETFs | 7 | does not hold out of sample |
| 12-13/09 | D3 | intraday rule factory | gold, silver, bitcoin | 30 | none beats chance |
| 13/09 and 09/10 | K1 | slow long system per underlying | ES, GC | 3 | ES passes, gold at the limit, bitcoin withdrawn |
| 13-20/09 | B1 | machine learning on 1-5 minute bars | gold, bitcoin | 22 | falsified |
| 10-18/09 | D4 | daily rules and filters for staying long | MGC, MES, bitcoin, silver | 14 | discarded or falsified |
| 29-30/09 | I1 | daily direction with GBM and logistic regression | crypto, MGC | 210 | 0 out of 42, 0 out of 84, 0 out of 84 |
| 30/09-01/10 | I3 | long/short "last round" and extreme events | crypto, MGC | 366 | 0 out of 84 |
| 01/10 | I2 | broad exploration on crypto | bitcoin, ether and others | 96 | 0 candidates |
| 02/10 | D6 | broad selection of 70 rules and confirmation | MBT, MET, MGC, crypto | 194 | finalists not confirmed |
| 02/10 | I4 | money-weighted targets | bitcoin, ether | 44 | 0 out of 2 in confirmation |
| 02-03/10 | D1-D2 | thirteen families of rules | several classes | 1 139 | 0 pass |
| 04/10 | J1 | strategies on a crypto exchange | crypto | 6 | not confirmed |
| 05/10 | D5 | overnight drift of the indices | SPY/QQQ, MES/MNQ | 11 | 3 out of 11 in exploration, never confirmed (erratum 99) |
| 05/10 | E3 | 49 futures: trend, carry, breakouts | 49 futures | 27 | 0 out of 20; carry closed |
| 05/10 | H3 | volatility premium with XSP and VIX | XSP, VIX | 21 | 0 out of 21 |
| 05/10 | K2 | volatility-managed ETF portfolio | ETFs | 17 | not significant against the 60/40 |
| 06/10 | E9 | position sizing of the slow system | ES, gold, bitcoin | 27 | does not beat the volatility target |
| 09-12/10 | B2 | "triangle" and when/how much | GC, bitcoin | outside the ledger: 20 cells and 405 trials (reports) | 0 out of 20, 0 out of 405 |
| 14/10 | C1 | detector of the when and the how much | gold | 25 | passes its criterion: information, not gain |
| 14/10 | B3 | direction at the detector's moments | MGC | 192 | 0 out of 192 |
| 14/10 | A3 | LSTM instants against GBM instants | gold, bitcoin | 342 | zero gross gain |
| 14/10 | B4 | ten targets for the GBM | gold | 10 | 0 promoted |
| 15/10 | B5 | break-even map | gold | 201 | 0 out of 200 |
| 15/10 | F1 | high frequency | gold | 96 | 0 out of 96 |
| 16-17/10 | E4 | map of the edges on 7 futures | ES, NQ, GC, CL, NG, ZN, 6E | 577 (216 never run) | no market selectable |
| 16/10 | I5 | bitcoin in the map of the edges | bitcoin | 128 (64 never run) | 0 |
| 17-21/10 | B6 | nine families of indicators on gold | gold | 443 | 8 out of 8 falsified |
| 22-23/10 | B7 | diagnosis with the full-size contract and overnight trial | GC, ES, NQ | 57 | 0 out of 39 |
| 23/10 | G1 | order flow on the perpetuals | SOLUSDT, DOGEUSDT | 12 | 0 examined |
| 24-25/10 | B8 | contest of 168 targets and adaptive system | MNQ, MES, MGC | 312 | 0 out of 168 |
| 27/10-02/11 | C2 | stage 3, labels | MNQ, MES, MGC | 484 | confirmed as a reordering |
| 05-06/11 | C3 | stage 4, when | MNQ, MES, MGC | 12 | indicators falsified; when integrated |
| 07-10/11 | C4 | stage 5, direction and size | MNQ, MGC, MES | 526 | direction on MNQ and MGC, gross below the costs |
| 10-11/11 | C5 | stage 6, selection | MNQ, MGC | 42 | falsified, 0 out of 32 |
| 11/11 | C6 | return to stage 5 | MNQ, MES, MGC | 6 | VIX falsified; flow never run; when on the slow system not valid as published |
| 15/10 and 12/11 | C7 | from the when to the system | MNQ, MES, MGC | 1 084 | 0 candidates |
| 13/11 | H4 | when without direction with options | S&P 500, Nasdaq, gold | 146 | "closed, without edge" |
| 14/11 | C8 | complete system on MNQ | MNQ | 227 | no, not detected |
| 15/11 | E6 | trend on a portfolio of micros | micros | 0 (only the capital calculation) | capital gate not passed |
| 15/11 | — | order-flow pilot on MNQ | MNQ | 0 (draft not sealed) | power 0 % |
| 17/11 | E7 | long horizons | several markets | 0 run out of 448 listed | closed without trials |
| 17-19/11 | E8 | commodity families | 15 commodities | 4 | gate not passed |
| 19/11 | J3 | collecting the funding rate | BTC, ETH, SOL | 12 | 12 out of 12 fail the account criterion (power at 1× leverage at most 0.3 %) |
| 19/11 | G2 | order flow on crypto | SOLUSDT, DOGEUSDT | 3 | 2 do not pass, 1 not examined |
| 19/11 | F3 | top of book on the micro Nasdaq | MNQ | 1 (trial of 16/10, not redone) | at chance level |
| 19-20/11 | L1-L5 | information other than price | several markets | 11 (outside the cumulative N) | no trial at 60 % |
| 24/11 | — | the "when" on the 2024-2025 exam period, against two simple rules | MNQ, MES, MGC | 9 | negative outcome: on MNQ and MES it holds, but beats the hour-plus-volatility rule by less than the useful margin; on MGC the trial does not decide |
| 26/11 | M | extension, milestone 1: trade volumes (power only, phases A and B) | MNQ | 8 (none run) | closed for power; V-5 for the data budget (power 62 %) |
| 26/11 | M | extension, milestone 2: direction at days to months on long histories (power only) | French sectors and countries, long indices | 7 (none run) | closed for power; ADX, DMI and ETF flows not computable |
| 26/11 | M | extension, last campaign: full-size contracts and capital (scenario, then power of 3 candidates) | NG, CL, NQ | 3 (none run) | not examinable for power; closure clause triggered |
| 27/11 | M | total closure, block A: brokers (scenario recomputation and power of 12 candidates) | NQ, ES, GC and micros | 12 (none run) | not examinable for power (0.002-0.012 %); with the cheapest broker nothing changes |
| 27/11 | M | total closure, block B: options (power before buying) | S&P 500, Nasdaq, gold | 6 (none run) | not bought (0 euros); not examinable (O1 0.02-0.09 %, O2 below 0.01 %) |
| 27/11 | M | total closure, block C: four questions (exits, filter, exposure, combination) and map of 112 lines | MNQ, MES, MGC, ES, GC | 20 (none run) | not examinable for power; closure clause triggered |

### Appendix E. Labels that can be recomputed from the public ledger

These labels can be recomputed with the repository alone, with Python 3.9 or later and only the
standard library, by the script `ledger/recount.py` (run `python ledger/recount.py`). All the other labels refer to files of the private archive (section 10.6).

| label | what | line printed by the command below |
|---|---|---|
| [N1] | rows, campaigns, rows with a p, rows without a date, rows "outside the cumulative N" | `N1` |
| [N2] | first and last date | `N2` |
| [N7] [N8] [N9] | N per perimeter, rank-1 threshold, rows passing cumulative Holm | `N7-N9` (one line per perimeter) |
| [N112] | rows with the model column | `N112` |
| [N114] | rows in the union of the three perimeters | `N114` |
| [N122] | sha256 fingerprint of the public copy | `N122` |
| [N123] | campaigns in `ledger/campaign_summary.csv` | `N123` |
| [N124] | rows with p below 10⁻⁴ and with p up to 5·10⁻⁵ | `N124` |
| [N126] | campaigns with at least one p; how many have the minimum p above 0.05/1 006 | `N126` |
| [N127] | direction trials with 49 999 replicas and their minimum p | `N127` |

The code is in [`ledger/recount.py`](../ledger/recount.py); besides the lines of the table it prints a line `N-distinct`, the number of
distinct ledger rows that pass the cumulative Holm in at least one perimeter (22).

On the public copy of 27/11/2026 the script prints: `N1 7394 133 4117 283 21`; `N2 2026-08-29 2026-11-27`;
`N7-N9 NQ 1362 3.67e-05 7`, `ES 1021 4.9e-05 9`, `GC 2363 2.12e-05 6`; `N112 3441`; `N114 4740`; `N122 0acd7967…a0d1`;
`N123 133`; `N124 25 23`; `N126 47 44`; `N127 492 0.0052`. The rows that pass in the three perimeters are 22 distinct
ones. On the copy of 26/11/2026 it printed `N1 7356 127 4117 283 21`; `N2 2026-08-29 2026-11-26`;
`N7-N9 NQ 1351 3.7e-05 7`, `ES 1013 4.94e-05 9`, `GC 2350 2.13e-05 6`; `N112 3403`; `N114 4708`; `N122 d59257f0…94d1`;
`N123 127`, with the same N124, N126, N127. On the copy of 24/11/2026 it printed `N1 7320 120 4117 283 15`; `N2 2026-08-29 2026-11-24`;
`N7-N9 NQ 1338 3.74e-05 7`, `ES 1009 4.96e-05 9`, `GC 2346 2.13e-05 6`; `N112 3367`; `N114 4681`; `N122 ab4f1892…800c`;
`N123 120`, with the same N124, N126, N127. On the copy of 21/11/2026, before the exam trial, it printed `N1 7311 119 4108 283 15`; `N2 2026-08-29 2026-11-19`;
`N7-N9 NQ 1335 3.75e-05 4`, `ES 1006 4.97e-05 6`, `GC 2343 2.13e-05 4`; `N112 3358`; `N114 4672`; `N122 adef5f9a…3fea`;
`N123 119`; `N124 16 14`; `N126 46 44`; `N127 492 0.0052` (14 distinct rows). [N126] uses the closure threshold
0.05/1 006, left in the command because the count does not change with 0.05/1 013.

### Appendix F. Definitions

The definitions follow the two technical notes in English, on the pipeline and on the method, that accompanied the
superseded paper of 18/11 and are in the private archive, and the READMEs of the pipeline in `pipeline/`; the counts
in those notes are not up to date, the definitions have not changed.

- **Stage 3 labels** (pipeline note, section 3). Volatility unit a₁ = 60-minute ATR divided by √60.
  *When*, Q_h30_k075: within 30 minutes a move of at least 0.75·a₁·√30 arrives. *How much*, M_h30: size of the move
  within 30 minutes. *Which way*, V_h30_k100: which barrier at ±1 unit is touched first within 30 minutes, given that a
  move arrives; RVF_h30: sign of the 30-minute return in volatility units; TB_u1_H30, on gold only: triple barrier
  with the cost inside the label. Labels that work together describe the same move: same instant, same horizon, same
  unit.
- **Input columns** (pipeline note, section 2). Stage 2 produces 93 causal columns [N42]: 31 rewritten technical
  indicators, 25 columns specific to the project, clock columns, columns from other markets (CL, ZN, 6E, BTC),
  external columns (CFTC positions and calendars). The "rich base" of 59 columns [N14] is made only of volatility,
  clock and calendar (26 columns of the base of the stage 3 remeasurement, the 60-minute volatility in percent and 32
  new ones): all the models of the when and of the how much that were kept use only these. The stage 5 direction model
  uses 132 columns: the 59 plus 69 causal indicators and 4 columns of the corrected turning points, and it is compared
  with a model on the 59 alone.
- **Model** (pipeline note, section 4). Gradient-boosted trees from scikit-learn (`HistGradientBoosting`). For each
  fold one cell of a hyperparameter grid, 16 cells at the stage 4 level and 86 at the extended stage 5 level, chosen on
  a validation internal to the training data; calibrated probabilities (isotonic or Platt); a single thread, so the
  outputs are bit-identically reproducible. The direction is a three-class model (down, nothing, up) on V_h30_k100;
  the how much is a quantile model (0.10, 0.50, 0.90).
- **Folds** (pipeline note, section 5). Training from 2017-01-01 on an expanding window; five test folds, one per year
  from 2019 to 2023; 7 days of separation; internal validation in time blocks; a mask rejects every instant from
  2024-01-01 [N39].
- **Continuous series** (pipeline note, section 1). Databento `v.0` series: the front contract chosen by the vendor's
  volume rule, which switches at 00:00 UTC; unadjusted prices, with the jump at each change of expiry removed by
  cumulative correction columns. The vendor's documentation states the rule: `v` "will rank the expirations by
  the previous day's trading volume", and `v.0` is the expiration with the most volume (Databento, Standards and
  conventions, Symbology, https://databento.com/docs/standards-and-conventions/symbology, read on 25/11/2026).
- **Power** (method note, section 4). Probability that the trial sees an effect of the declared size, if it is there;
  MDE80 is the smallest effect that the trial sees eight times out of ten. It is computed before the data, against the
  effect in the literature and at the threshold corrected for multiple trials; below 60 % the trial is not examined.
  The formula is the one in the plan of each trial, which is private; in some trials the power was simulated in worlds
  with a planted effect (for example the system on MNQ, section 8.6).
- **Null hypotheses and replicas** (method note, section 3). Worlds without an effect by construction: directions
  flipped per session, labels redrawn from a volatility-only model, permuted sessions, random entries at the same time
  and in the same volatility tercile. The selection procedure is repeated inside each replica (section 6.6), and the
  smallest possible p is 1/(R+1). Replicas: 399 in stage 3 (pipeline note, section 3), 199 in stage 4 (method note,
  section 3), 49 999 in the trial of 12/11 and in the system on MNQ [N3] [N124]; p floors: 0.005 in stages 4 and 5,
  1/2 000 in stage 6 [N53].
- **Ledger rows**: appendix A.

### Appendix G. Minimum capital and edge, family by family

One row for each of the 58 rows of the project's coverage map (section 8.8; section 8.1 summarises it by chapter),
plus the five families of non-price information and the order-flow pilot on MNQ. "Ref." indicates the capital to hold
**one** contract of the instrument with the project's sizing rule (the loss of one daily ATR no more than 5 % of the
capital and the overnight margin no more than 50 %), computed with the IBKR margins of 16/10/2026; where the family
does not state how many contracts it would hold at once, the family's capital is not measured. "Not measured" means
that no document of the project states it: the table does not estimate. Column "edge found": "no" = trial run,
criterion not passed; "no, not tested" = stopped before (capital, power, data); "no, not an edge" = criterion passed,
but the criterion did not ask for an edge. Sources row by row in the companion file [N150].

| code | family | instruments | period (2026) | minimum capital (order of magnitude) | edge found |
|---|---|---|---|---|---|
| A1 | LSTM chain: LSTM signal, filters, tree-based exit | MGC, MBT | up to 31/08 (data 2025-05 → 2026-08) | MGC: ref. ≈ 9 thousand CHF for 1 contract; MBT: not tradable for IB UK retail clients; simultaneous contracts not stated | no (gains withdrawn) |
| A2 | LSTM revalidation, 14 techniques | MGC, MBT | 07-14/09 | as A1 | no |
| A3 | LSTM instants against GBM instants | gold (GC), bitcoin | 14/10 | ref. GC ≈ 86 thousand CHF, MGC ≈ 9 thousand CHF for 1 contract; traded contract and simultaneous contracts not stated | no |
| A4 | LSTM and classical rules on 28 ETFs | 28 ETFs | September | not measured | no |
| B1 | ML on 1-5 minute bars | gold, bitcoin | 13-20/09 | not measured (contract not stated in the coverage map) | no |
| B2 | triangle and definitive when/how much (outside the ledger) | GC, bitcoin | 09-12/10 | not measured | no |
| B3 | direction at the detector's moments | MGC | 14/10 | ref. MGC ≈ 9 thousand CHF for 1 contract | no |
| B4 | ten GBM targets with a money test | gold | 14/10 | not measured (contract not stated in the coverage map) | no |
| B5 | break-even map by size band | gold (MGC) | 15/10 | ref. MGC ≈ 9 thousand CHF | no |
| B6 | nine families of indicators | gold (MGC, rev2) | 17-21/10 | ref. MGC ≈ 9 thousand CHF | no |
| B7 | diagnosis with the costs of the full-size contract; night of 23/10 | GC, ES, NQ (full-size) and micros | 22-23/10 | full-size: 62-114 thousand CHF for 1 contract (≈ 10 times the micro); micro 6-11 thousand | no |
| B8 | contest of 168 targets and adaptive system | MNQ, MES, MGC | 24-25/10 | ref. for 1 contract: MNQ ≈ 11 thousand, MGC ≈ 9 thousand, MES ≈ 6 thousand CHF; simultaneous contracts not stated | no |
| C1 | detector of the when and the how much | gold | 14/10 | not measured (information, not a trade) | no, not an edge |
| C2 | Stage 3: labels | MNQ, MES, MGC | 27/10-02/11 | not measured (not a strategy) | no, not an edge |
| C3 | Stage 4: the when | MNQ, MES, MGC | 05-06/11 | not measured (not a strategy) | no |
| C4 | Stage 5: direction beyond volatility | MNQ, MGC, MES | 07-10/11 | ref. for 1 contract as B8 | no, not an edge |
| C5 | Stage 6: selection at fixed thresholds | MNQ, MGC | 10-11/11 | ref. MNQ ≈ 11 thousand, MGC ≈ 9 thousand CHF | no |
| C6 | return to Stage 5 (T1-T3) | MNQ, MES, MGC | 11/11 | ref. for 1 contract as B8 | no |
| C7 | from the when to the system, 60-240 minutes and close | MNQ, MES, MGC | 15/10 and 12/11 | ref. for 1 contract as B8; MNQ: "at 15 000 CHF 1 contract fits, at 10 000 none" | no |
| C8 | complete intraday system | MNQ, at most 3 micros at once | 14/11 (data 2020-2023) | ≈ 11 thousand CHF for 1 MNQ; 3 MNQ at once = 3 IB UK margins read on 22/11/2026 ≈ 14 thousand USD; the maximum drawdown, 29 137 USD with 1 micro per strategy, by itself exceeds a capital of 10-15 thousand CHF | no |
| D1 | opening range breakout (G) and intraday momentum (F) | NG, bitcoin, CL, NQ, GC, ES and others | 02-03/10 | not measured (traded contract not stated in the coverage map) | no |
| D2 | the other eleven of the thirteen families | several classes of futures and crypto | 02-03/10 | not measured | no |
| D3 | intraday rule factory | gold, silver, bitcoin | 12-13/09 | not measured | no |
| D4 | daily rules and filters for staying long | MGC, MES, bitcoin, silver | 10-18/09 | ref. MGC ≈ 9 thousand, MES ≈ 6 thousand CHF for 1 contract; simultaneous contracts not stated | no |
| D5 | overnight drift of the indices | SPY/QQQ, MES/MNQ | 05/10 | not measured (the trial's cost per night is computed on 10 000 USD in ETFs: it is not a minimum capital) | no |
| D6 | selection of 70 long/short rules | MBT, MET, MGC, crypto | 02/10 | MBT, MET: not tradable for IB UK retail clients; MGC ref. ≈ 9 thousand CHF | no |
| E1 | basket of 6 micros: momentum, carry, relative value | 6 micros | 06-10/09 | not measured | no |
| E2 | trend on 13 and 26 markets with ETFs | ETFs | 10/09 | not measured | no |
| E3 | 49 futures: 20 rules, carry R3.4, 5 strategies | 49 futures | 05/10 | ≥ 100 000 USD for a government bond future to fit; at 10 000 USD 2-4 instruments in 2 classes ("another rule") | no |
| E4 | map of the edges on 7 futures, NQ and ES on full history, Z, S1 | ES, NQ, GC, CL, NG, ZN, 6E (traded with the micros) | 16-17/10 | for 1 contract: MES ≈ 6 thousand, MNQ ≈ 11 thousand, MGC ≈ 9 thousand, MCL ≈ 3 thousand, ZN ≈ 6 thousand, M6E ≈ 1.6 thousand CHF; standard contracts 29-114 thousand CHF | no |
| E5 | front-running the GSCI rebalancing | GSCI indices | 06/10 | not measured | no |
| E6 | trend on a portfolio of micros | micros across several classes | 15/11 | at 15 000 CHF 2 classes fit (3 are needed), power 15-17 %; 3 classes from 30 000-40 000 CHF; power of 60 % never reached up to 1 000 000 CHF with Sharpe 0.25 | no, not tested (capital gate) |
| E7 | long horizons, market by market | GC, ES, NQ, CL, SI, 6E, ZN/ZB | 17/11 | at 15 000 CHF, at a horizon of days, no micro on gold, S&P, Nasdaq, oil and silver; silver ≈ 70 000 USD | no, not tested (power) |
| E8 | families of markets (commodities) | 15 commodities | 17-19/11 | at 15 000 CHF one micro at a time; all together the margin is 52 % of the capital, at 30 000 CHF 26 %; with the long-horizon rule at 15 000 CHF only MZC, MZW and 1OZ | no, not tested (power gate of the second phase) |
| E9 | position sizing of the slow system | ES, gold, bitcoin | 06/10 | not measured | no |
| F1 | high frequency: convolutional networks, trees, chart patterns, quotes | gold | 15/10 | not measured (contract not stated in the coverage map) | no |
| F2 | model on the single trade | MGC | 10/09 | ref. MGC ≈ 9 thousand CHF | no |
| F3 | top-of-book imbalance, 15-minute direction | MNQ | 16/10; Part E on 19/11, not redone | ref. MNQ ≈ 11 thousand CHF | no |
| F4 | limit orders and passive liquidity provision | NG, NQ, CL; gold; MNQ, MES, MGC | 05/09-12/11 | not measured | no |
| G1 | order flow on the perpetuals | SOLUSDT, DOGEUSDT (Binance) | 23/10 | not measured (on perpetuals the notional is free, with no minimum per contract) | no, not tested (0 examined for power) |
| G2 | large trades and depth (Part D) | SOLUSDT, DOGEUSDT | 19/11 (data 2023-11 → 2026-01) | not measured | no |
| G3 | imbalance of aggressive buyers | btc, eth | 02/10 | not measured | no (result not saved) |
| H1 | gold options and last attempts | options on GC, gold, bitcoin, silver | 05-14/09 | not measured | no |
| H2 | volatility premium on the Cboe indices | Cboe indices | 10/09 | not measured | no, not an edge |
| H3 | volatility premium with XSP and short VIX | XSP, VIX | 05/10 | not measured | no |
| H4 | the when with same-day expiry options | MES, MNQ, XSP options (gold as information) | 13/11 | 140-270 USD of risk per trade (one micro or XSP straddle, one contract per leg); on SPXW, NDXP, ES, NQ and GC a straddle costs 1 000-11 000 USD | no |
| I1 | daily direction, GBM and logistic | bitcoin, ether, litecoin, solana, chainlink, xrp, MGC | 29-30/09 | not measured | no |
| I2 | broad exploration on crypto | bitcoin, ether and others (micro MBT, MET) | 01/10 | MBT, MET: not tradable for IB UK retail clients | no |
| I3 | last round: long/short, extreme events | crypto, MGC | 30/09-01/10 | not measured | no |
| I4 | money-weighted targets | bitcoin, ether (MBT) | 02/10 | MBT: not tradable for IB UK retail clients | no |
| I5 | bitcoin in the map of the edges, Binance costs | bitcoin (Binance) | 16/10 | no minimum per contract: free notional, fractions of BTC | no |
| I6 | selling bitcoin in the US hours (description) | bitcoin | 14/09 | not measured | no, not tested |
| J1 | strategies on crypto exchanges: pairs, funding rate, basis | crypto (Deribit, Binance, Bybit, KuCoin) | 04/10 | not measured | no |
| J2 | funding rate in reverse | bitcoin | 06/10 | not measured | no |
| J3 | collecting the funding rate (Part C) | BTC, ETH, SOL (Binance) | 19/11 (data 2020-01 → 2026-01) | simulated with 15 000 CHF (18 204.81 USD): the position stays above the minimums (9 095.92 USDT per leg at the first entry of C01), but 323 daily rebalancings out of 730 (44.2 %) fall below the minimum of 100 USDT | no |
| K1 | long per asset with controlled risk | MES, MGC (BTC withdrawn) | certified on 13/09, recertified on 09/10 | ES: 1 MES requires ≈ 21 500 USD at the average exposure and ≈ 11 200 USD at the cap of 1.5; to have no months at 0 contracts, 50 000 USD; MGC not measured | no, not an edge (ES passes the investment criterion, gold just touches it; it is market exposure) |
| K2 | volatility-managed ETF portfolio | ETFs | 05/10 | not measured | no, not an edge |
| Z1 | cells never run: US stocks, futures ranking | — | 11/09 | not applicable | no, not tested |
| L1 | non-price information already in the ledger, reread | all | 29/08-19/11 | not measured (rows already counted in the families above) | no |
| L2 | map of 127 source-market pairs | about 30 markets | 19/11 | not measured | no, not tested |
| L3 | power of the 10 trials with non-price information | commodities, ES, NQ, ZF, ZT, 4 currencies | 19-20/11 | not measured: the capital was to be "reported separately in B2", which did not start | no, not tested (power) |
| L4 | term structure as a signal | 14 commodities | 19-20/11 | not measured | no, not tested (closed by rule) |
| L5 | pairs closed by the rule without a number | various | 19-20/11 | not measured | no, not tested |
| — | order-flow pilot on MNQ (not in the map) | MNQ (MNQZ3, October 2023) | 15/11 | ref. MNQ ≈ 11 thousand CHF for 1 contract; for the pilot not measured | no, not tested (draft not sealed, P(YES) 0 %) |

### Appendix H. The complete coverage map (112 lines)

The 112 lines of the study at the total closure of 27/11/2026, each with exactly one of three states: **proved** (54),
**not examinable** (40, with the power calculation), **out of reach** (18, with the order of magnitude of the cost or the reason why it cannot be given). Lines without a state: 0.
The file `ledger/coverage_map.csv` has the same rows, with the Italian line, the Italian reason and the attachment in
Italian and English (section 8.12, block C) [N210]. Rows "proved" without power count as "not detected", not "false"
(section 10.3); the reasons of each line are in the Italian column of that file and in appendix H of the Italian
report. The last column gives the power calculation or the cost (an order of magnitude with its source, or the reason
why a cost cannot be given); for "proved" rows the verdict and the ledger rows are in the Italian report.

| id | chapter | line | state | attachment (power or cost) |
|---|---|---|---|---|
| A1 | A neural networks | LSTM chain + filters + tree-based exit (gold, bitcoin) | proved | — |
| A2 | A neural networks | LSTM revalidation, 14 techniques | proved | — |
| A3 | A neural networks | Moments chosen by LSTM against moments chosen by GBM | proved | — |
| A4 | A neural networks | LSTM (third revision) and classic rules on 28 listed funds | proved | "Trend loses to chance 11 times out of 11" holds only for the 30 rules with random entries; for the LSTM network and the stage 0 trials on ETFs the null was defective for long signals, and the "no" stands on the other criteria (erratum 102) |
| B1 | B trees on direction | ML on 1-5 minute bars (trees, forests, states, 5 techniques), gold and bitcoin | proved | — |
| B2 | B trees on direction | The "triangle" (when, how much, time, direction) and the final when/how-much | proved | — |
| B3 | B trees on direction | Direction at the detector's moments, gold (direction module) | proved | — |
| B4 | B trees on direction | Ten GBM targets with a money test (v2) | proved | — |
| B5 | B trees on direction | Break-even map by amplitude, gold 120-480 minutes | proved | — |
| B6 | B trees on direction | Nine families of technical indicators on gold | proved | — |
| B7 | B trees on direction | Diagnosis with the full-size contract (GC, ES, NQ) and the overnight zigzag test | proved | — |
| B8 | B trees on direction | Race of 168 targets and adaptive system (MNQ, MES, MGC) | proved | — |
| C1 | C when and stages | Detector of when and how much, gold | proved | — |
| C2 | C when and stages | Stage 3: choice of what to predict (labels) | proved | — |
| C3 | C when and stages | Stage 4: the when and the technical indicators | proved | — |
| C4 | C when and stages | Stage 5: direction beyond volatility, and amplitude | proved | — |
| C5 | C when and stages | Stage 6: trade selection with fixed thresholds | proved | — |
| C6 | C when and stages | Return to stage 5: VIX (T3), when on the slow system (T2) | proved | — |
| C6-T1 | C when and stages | Order flow as direction on MNQ (T1 of the return to stage 5) | not examinable | power 54.8 % / 6.4 % (RF:491; M3 row 9) |
| C7 | C when and stages | From the when to the system, 60-240 minutes, exits, limit order (milestone 12/11) | proved | — |
| C8 | C when and stages | Complete intraday system on MNQ, single trial | proved | — |
| D1 | D classic rules | Opening-range breakout (ORB) and intraday momentum (thirteen families) | proved | — |
| D2 | D classic rules | The other eleven of the thirteen families (Donchian, EIA, COT, seasonality, mean reversion...) | proved | 0 pass; 842 cells of 1 115 without power (erratum 95) |
| D3 | D classic rules | Intraday rule factory, gold/silver/bitcoin | proved | — |
| D4 | D classic rules | Daily rules and filters for staying long (night, gap, premia, regimes) | proved | — |
| D5 | D classic rules | Overnight drift of the indices | proved | 3 of 11 pass the exploration, never confirmed (erratum 99) |
| D6 | D classic rules | Wide selection of 70 long/short rules and confirmation of the finalists | proved | — |
| E1 | E markets and capital | Basket of 6 micro futures: momentum, carry, relative value | proved | Not demonstrated: out of sample it does not beat holding long. The comparison with chance (p 0.42) is not valid for 12-month signals: the null contained part of the gain. This applies to the 12-month trend; pure carry and the 1 and 3-month versions are not affected; for the combination of carry and 12-month trend the p is not reliable, and the "no" stands on the out-of-sample interval, which includes zero; for the 12-month ranking the p is not valid but the "no" stands on other evidence. The historical label was "falsified", and this support for it has fallen (erratum 101) |
| E2 | E markets and capital | Trend on 13 and 26 markets with listed funds since 1993 | proved | — |
| E3 | E markets and capital | 49 futures: 20 rules, carry, five new strategies | proved | — |
| E4 | E markets and capital | Margin map: 7 futures, NQ and ES, gold redo, system S1 | proved | — |
| E4-NE | E markets and capital | 216 cells declared in the margin map and never run (no market selected) | not examinable | power 0.37 % (×0.42) / 19.8 % (without decay), validator on r601 (proposer 0.04 % / 0.83 % on r3897), upper bound from the most favourable cell; C_POTENZA.md §3 |
| E5 | E markets and capital | Anticipating the rebalancing of commodity indices | proved | — |
| E6 | E markets and capital | Trend on 20-30 markets / micro portfolio | not examinable | power 15-17 % (RF:515; RS:1024) |
| E7 | E markets and capital | Long horizons: 292 new cells (2 hours to days) | not examinable | power: 247/292 < 60 %, max 15.8 % (M3 row 15) |
| E8 | E markets and capital | Commodity families: model phase and single market on long history | not examinable | max power 36 % (M3 row 14); N_eff 2.56 (REG:r7298-7301) |
| E9 | E markets and capital | Position sizing of the slow system (hourly volatility, monthly, lows) | proved | — |
| F1 | F high frequency and quotes | Convolutional nets, trees, price patterns, quotes (gold 1-5 minutes) | proved | — |
| F2 | F high frequency and quotes | Single-trade (tick) model on MGC | proved | — |
| F3 | F high frequency and quotes | First-level book imbalance, MNQ at 15 minutes at the moments of the when | proved | — |
| F4 | F high frequency and quotes | Limit orders and passive liquidity supply (NG, NQ, CL, gold, micros) | proved | — |
| G1 | G order flow | Order flow on perpetuals (Solana, Dogecoin), 23/10 | not examinable | power 9-28 % (RS:1026); ledger r4443-4454 (measure) |
| G2 | G order flow | Large unbalanced trades at 15 and 60 minutes and depth (crypto, 19/11): cells D1 and D3 | proved | — |
| G2-D2 | G order flow | Cell D2 at 60 minutes of the crypto flow | not examinable | power 48.5 % (RF:534, :594) |
| G3 | G order flow | Imbalance of aggressive buyers on bitcoin and ether, 15 minutes, 1 h, 4 h | not examinable | power ≤ α (0.006 %) in money; as a gross question 7.5 % with the yardstick, 97.0 % without decay; C_POTENZA.md §3 |
| H1 | H options | Gold options (straddle, selling volatility, LSTM amplitude) and last attempts | proved | — |
| H2 | H options | Volatility premium on the Cboe indices (36 years) | proved | — |
| H3 | H options | Volatility premium with XSP options and short VIX | proved | — |
| H4 | H options | The when without direction: 0DTE options at the moments of the when (prices estimated from the VIX) | proved | — |
| H5-O1 | H options | O1: straddle bought at the first alarm of the when against a same-hour straddle on random sessions | not examinable | power 0.09 / 0.05 / 0.02 % (B_POTENZA.md, outcome); no purchase; the informative maximum 41.7 % (S&P 500) pools every favourable choice and does not decide |
| H5-O2 | H options | O2: net mean return of the alarm straddle after real costs | not examinable | power < 0.01 % (B_POTENZA.md, outcome); with μ₀ −2 % without decay 1.78 / 0.71 / 0.19 % (section 3); informative maximum at zero costs 69.5 % S&P 500, 27.2 % with costs |
| H5-O3 | H options | O3: risk-limited volatility selling with real prices (Cboe condor and butterfly indices) | proved | — |
| H5-O3n | H options | O3n: the same selling net of the real cost of the tails (bought wings) | not examinable | power with costs, S&P 500 (916 sessions): 0.0 / 1.8 / 97.5 % (μ₀ −2 / −10 / −20 %, without decay); with the yardstick at zero costs 0.0 / 1.4 / 30.7 %; central scenario below 40 % (B_POTENZA.md §4; the costs of the four legs are informative, not from COSTI_IBKR.json); data: OPRA quotes already in house, bought for 88 USD in October, no new spend |
| H5-T18 | H options | T18: directional options bought on a signal | out of reach | data cost from the block B quote (minimum format, 2019-2023): Databento GLBX about 15.7-18.4 USD per market (about 51 USD for the three; cautious about 275 per market); ThetaData 40 USD (from 2020) or 80 USD (2019-2023); above the 20 euro cap for three markets |
| BRK | brokers | Comparison of brokers accessible to a Swiss resident (cost per round trip) and scenario recomputation | proved | — |
| BRK-C | brokers | The 12 new candidates of the scenario recomputation (9 full-size, 3 micro), listed and not tested | not examinable | proposer power 0.002-0.012 % (A3_POTENZA.md); validator with own code 0.0023-0.0122 % (A3_VALIDATOR.md); sensitivity up to 18 % only with the extreme combination on candidate 10 |
| I1 | I crypto direction | Daily crypto direction with trees and logistic regression, three rounds | proved | — |
| I2 | I crypto direction | Wide exploration: coins together, short horizons, second level, regimes | proved | — |
| I3 | I crypto direction | "Last round": long/short, panel, extreme events | proved | — |
| I4 | I crypto direction | Money-weighted targets, bitcoin and ether | proved | — |
| I5 | I crypto direction | Bitcoin in the margin map with Binance costs | proved | — |
| I6 | I crypto direction | Selling bitcoin in US hours (description only) | out of reach | what it would take: a crypto broker accessible to a Swiss resident with a cost below the gross (today 20 bps per round trip read, against 5.7 bps/day); cost 0 for the (public) data |
| J1 | J carry | Strategies on a crypto exchange: pairs, funding collection, difference with CME | proved | — |
| J2 | J carry | Funding rate "the other way round" on bitcoin | proved | — |
| J3 | J carry | Funding collection on BTC, ETH, SOL, 12 variants (replica of J1, 19/11) | proved | — |
| J3-V | J carry | Untested variants of funding collection (other exchanges, rare rebalancing, limit orders, collateral) | not examinable | power 0.3 % (1×), 11 % (3×, observed rate) [N131] (RS:1029) |
| J3-R | J carry | Risks the funding account does not see (exchange failure/freeze, depeg, forced closure, tax, currency) | out of reach | cost not given, reason: no provider or data measures tail and counterparty events, so there is no price to pay; it would take a history of counterparty events and the Swiss tax framework |
| K1 | K slow system | Risk-controlled long per asset, 10 % volatility target, ES and gold (bitcoin withdrawn) | proved | — |
| K2 | K slow system | Volatility-managed ETF portfolio | proved | — |
| L1 | L non-price information | The 10 trials with CFTC, BLS/Fed days, Treasury auctions, curve, composite | not examinable | max power 19.6 % (M3 row 16; RS:1031); ledger r7302-7312 |
| L2 | L non-price information | 12 source-market pairs with the work not read (weather to gas, EIA, WASDE, Crop Progress, OPEC...) | out of reach | cost not given, reason: the texts are paid or blocked and no project file gives a price (M3:97); a price would not change the state, since without the effect from the work there is no power to compute |
| L3 | L non-price information | 59 pairs without a literature number; stocks with publication date | out of reach | cost not given, reason: the 59 pairs have no literature figure (it cannot be bought); for stocks with a publication date no project file gives a price (M3:98); the 4 EIA energy series are free (power 7.9 %) |
| M1-V5v | M extension: volumes | V-5: 5-minute direction with aggressive volumes on MNQ against a null with the same exposure | out of reach | data cost 630-1,265 USD (central ~950, 30-60× the cap); source: estimate from Databento quotes already in house, not from a price list (M3:71); power 62.1 % |
| M1-V5c | M extension: volumes | V-5: paying the costs | not examinable | power 0 % (RS:1032; FB) |
| M1-V15 | M extension: volumes | V-15 / V-30 / V-60: direction with volumes | not examinable | power 0.0-0.05 % (RS:1032; FB) |
| M1-VAL | M extension: volumes | V-alarm at 30 and 60 minutes (only at the moments of the when) | not examinable | power 0.0-0.05 % (FB) |
| M1-VG | M extension: volumes | V-day: imbalance of the day on the next day | not examinable | power 0.16 % (FB) |
| M1-MES | M extension: volumes | The same on MES | out of reach | data cost: same order of magnitude as M1-V5v, hundreds of USD against the 20 euro cap; tariff about 1.25 USD per million trades from quotes already in house (A_DATI_PREVENTIVO.md:56-62; MES 120.84 USD for 96.5 million trades in a year); internal estimate, not from a price list |
| M1-X | M extension: volumes | Unsigned volume in the when | proved | — |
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
| N-29 | N other untested lines | Confirmation from 28/09/2025 (18 never-converted vendor files) and crypto from 2026-02-01 | out of reach | what it would take: the author's go-ahead and conversion; data cost 0 (on disk) (the confirmation was read on 22/12/2026 for the "when" only, erratum 93) |
| N-30 | N other untested lines | Institutional cost for the six families with positive gross; gross of the 11 without a number | out of reach | cost not given, reason: there is no price; an institutional cost book is measured only by an exchange member (M3:110) |
| N-31b | N other untested lines | 64 bitcoin cells on Binance bars (PIANO_Y phase 3, not run) | out of reach | what it would take: an accessible crypto broker (country check for Binance); data 0 |
| Q1 | Q questions of the mandate | Smart exits (dynamic stop, take profit, barrier exit) with a 50 % entry | not examinable | net power 0.0 % (decides); gross 4.1 % with the yardstick, 90.8 % without decay (validator 76-77 %, gap from Monte Carlo noise; only with the generous continuation); C_POTENZA.md §2(a) |
| Q2 | Q questions of the mandate | Filter on signal confidence (meta-labelling) on the simple rules | not examinable | power 0.68 % (MNQ, ×0.42); without decay 59.96 % (MNQ; validator 59.98 %, 61.4 % with the dispersion of the kept trades: on the threshold), 51.9 % (MES); the yardstick ×0.42 decides; threshold 60 %; C_POTENZA.md §2(b) |
| Q3 | Q questions of the mandate | Increasing exposure when volatility rises | not examinable | power ≤ α (0.01 %) in every scenario, with and without decay; C_POTENZA.md §2(c) |
| Q4 | Q questions of the mandate | Combination (average) of many simple rules | not examinable | power 0.11 % (MNQ, ×0.42); without decay 17.9 % (MES 10.8 %); gross 0.99 % / 43.1 %; C_POTENZA.md §2(d) |

### Appendix I. The high-frequency extension (December 2026)

Added in version 2.2.0, in a separate file: `report/HIGH_FREQUENCY_EXTENSION.md`. A third model that filters the trades
of the complete strategy (MNQ and MGC, 5-120 minutes) is FALSIFIED in the five cells that admit a verdict and undecided
where power is lacking; its estimated net is negative in all nine measured cells. The order flow was not measured: the
sealed rule says its data are not worth buying, and nothing was bought. The conclusions
of section 13 do not change.

### Appendix J. Descriptive controls against a null distribution (version 2.2.1)

Version 2.2.1, in a separate file: `report/NULL_DISTRIBUTION_CONTROLS.md`. The three comparisons that the study had
judged against a single reference (S1: the volatility-managed ETF portfolio; the certified long per asset, ES and GC; E0:
long/short against always-long) are placed inside nulls: for S1 random fixed portfolios and random strategies, for the long per asset random exposure, for E0
random sides. It is a
descriptive control: the published verdicts do not change and no row is «better than chance». For S1 the null of random
strategies is not read (turnover outside the band [0.9; 1.1]); for the long per asset the tract is 2010-06 to 2025-08, cut
before the confirmation period. The conclusions of section 13 do not change.

### Appendix K. Trials of December 2026, after the closure (version 2.3.0)

Version 2.3.0, in a separate file: `report/DECEMBER_2026_TRIALS.md`. Rules on events and releases, an
artificial-intelligence agent on events, the confirmation of the "when" on the period from 28/9/2025, index rules, false
breakout, published techniques, the direction of the Nasdaq within an hour and a combination of six signals. Ledger in
`ledger/ledger_december_trials_2026-12.csv` (8 199 rows, apart from `ledger.csv`), net results in
`ledger/ledger_december_net_results_2026-12.csv`. No single automatic system that always
works was found.
