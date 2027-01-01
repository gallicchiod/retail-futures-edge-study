# Appendix K. Trials of December 2026, after the closure

*Version 2.3.0. This appendix changes no number of sections 1-13 and appendices A-J; the corrections to
those texts are errata 95-102. English translation of [`PROVE_DICEMBRE_2026.md`](PROVE_DICEMBRE_2026.md); the Italian
original prevails where the two differ.*

## K.0 What happened, and how to read this

The study closed on 27/11/2026 with a sealed clause: it reopens only with a new datum never used or with a documented
change of costs (section 8.11). Between 8 and 24/12/2026 the author nevertheless ran further trials on micro futures,
largely on years of data already in house and already read. For these the clause was not respected (erratum 92). The
confirmation of the "when" (point 9) and the agent replays (point 7) used instead data the study had not read yet. This
appendix reports all the campaigns, including those stopped, never started or not decided; the readings that have no
ledger row are listed in K.4.

The only certified rule of the study, a long position on the S&P 500 sized to a volatility target, is not touched by these
trials. It passes its criterion, but it is market exposure and earns less than simply staying long: it is not the steady
gain that was sought.

**Words used.**

- **R**: the result divided by the risk of the trade (the stop distance). **Cent of an average day**: one hundredth of the
  average daily move of that market. **bps**: hundredths of a percentage point.
- **± x**: standard error. Other intervals are given with their level. **σ**: the standard deviation of the result of one
  trade. **Sharpe**: mean return divided by its variability, per year.
- **Power**: the probability that the trial sees an effect of the stated size, if it is really there. **p**: the
  probability of a result at least as good by chance alone.
- **Futility**: a stop written beforehand in the plan, when going on can no longer change the outcome. **Reopenable**: the
  form tried did not pass, but other forms of the same idea were not tried.
- **Trade**, **event**: one entry and its exit; a scheduled release (inflation, employment, producer prices, US central
  bank decision, weekly oil inventories).
- **"When"**: a moment at which the study predicts a large move within the next hour, without saying which way
  (sections 8.7 and 8.9).
- **Validator**: a separate artificial-intelligence agent that recomputes the numbers with its own code and issues the
  verdict. It is an internal check, not an external review.
- **Outcomes**: "tested, no" (rejected by the criterion of its plan), "not decided" (the trial cannot tell), "not judged"
  (no verdict of the validator), "not run".
- **Inflated numbers**: a number chosen by looking at the same data it is measured on is higher than the truth. It is
  always said here.
- All results are **after the costs** of the micro contracts, from the file of official price lists (section 5b), unless
  stated. No gross and net pair of the same cell is published, and no price or spread.
- The market symbols (MES, GC, 6E...) are in the glossary of the [report](RESEARCH_REPORT.md).

## K.1 Table

| # | question | markets | period | trades | result after costs | power | outcome | data consumed |
|---|---|---|---|---|---|---|---|---|
| 1 | Follow the direction of the first 5 minutes after an event | MES, MNQ, ZN, MGC, M6E, MCL | 2017 → 26/9/2025 | 2 187 | −0.20 R per trade (95 %: −0.28 to −0.12) | not computed | descriptive, no verdict of existence | 2017 → 26/9/2025 |
| 2 | Entry structure on events chosen year by year (23 ways to enter) | the same | tests 2020 → 26/9/2025 | 0 admitted | no way admitted: the chosen rule is "do not trade" | very low, declared | not decided (descriptive plan); estimate ≤ 0 | 2017 → 26/9/2025 |
| 3 | Entry triggered by the price move | the same | 2020 → 26/9/2025 | 0 admitted | zero test trades | not computed | tested, no (stopped for futility) | 2017 → 26/9/2025 |
| 4 | 108 "logic" rules on events | MES, MNQ, ZN, MGC, M6E, MCL | 2017-2022 | — | no cell beats not trading (minimum p 0.205) | below 60 % | not decided; stopped for futility | 2017-2022 |
| 5 | 655 rules on events, to be chosen on 2017-2022 and verified afterwards | MES, MNQ, ZN, MGC, M6E, MCL | 2017-2022 | 93 769 (332 cells, one without trades) | average of the cell means −0.077 R per event; none of the 332 cells with p < 0.05 | 0.5 % against +0.12 R | stopped at a check (BLOCKED), not decided | 2017-2022 |
| 6 | 353 ways to enter in the 90 minutes after a release, chosen each year on the past | MES, MNQ, ZN, MGC, M6E, MCL | 2019 → 26/9/2025 | 1 337 | −0.12 R per trade | for a "yes": 60 % (20 % and 1 % with correction) | tested, no for 4 families; 2 reopenable; "adapted" part not judged | 2017 → 26/9/2025 |
| 7 | An artificial-intelligence agent that decides whether to trade events (replay) | micros of the events | 21/10 → 16/12/2026, 17 events | 9 (base rule 47) | agent +0.67 R in total, base −11.34 R; difference per event +0.71 R (90 %: −0.18 to +1.63) | about 21 % | not decided | the replayed stretch |
| 8 | Volume and 12-month trend as confirmations of four rules | 20 futures | 2011-2022 | 17 719 | improvement +0.014 σ (90 %: −0.014 to +0.044), p 0.23; level of the confirmed trades −0.030 σ | about 52-54 % | not distinguishable | 2011-2022 |
| 9 | Confirmation of the "when" on files never opened before | GC, CL, NG, 6E, ES, NQ, ZN | 28/9/2025 → 16/10/2026 | 398-622 signals per market | size of the move only: no direction, no gain | — | confirmed on CL, NG, GC, 6E; not confirmed on NQ, ES, ZN | the confirmation period, read once for this trial |
| 10 | Whether direction, entry and exit can be added at the "when" moments | GC, CL, NG, 6E, ES, NQ, ZN | 2017-2021 | 17 912 signals | no candidate rule; on the Nasdaq neither yes nor no shown | low on a single market | the conclusion "holds in part" (less for rare signals on oil and the S&P 500) | 2017-2021 |
| 11 | Holding from 2 hours to 20 days | several futures | construction | — | — | — | **not judged** | 2017-2021 and long histories |
| 12 | Index rule: follow a strong move between 10 and 14 New York time and exit at the end of the session | ES, NQ (micro) | verification 3/1/2022 → 26/9/2025 | 442 (269 days) | −4.6 ± 6.5 bps per traded day, p 0.76 | 19 % for an effect of 5 bps | not decided, with the opposite sign | 2011-2021 (construction), 2022 → 26/9/2025 (read once by this rule; other trials had already read the same years) |
| 13 | "False breakout": verification on years and markets the rule had never seen | 19 futures | 2010-2016 and, for some, 2017-2021 | 6 930 | −4.20 cents (95 %: −5.50 to −2.90), −6.96 bps | — | tested, no | 2010-2021 on those markets |
| 14 | Published intraday techniques (87 variants) | ES, NQ, GC, CL, NG, 6E | 2017-2021 | 208 212 | the best of six techniques +0.06 ± 0.60 cents (4 214 trades) | below 60 % | 5 techniques tested, no (2 only at the measured costs), 1 not decided | 2017-2021 |
| 15 | Direction of the Nasdaq within an hour at the "when" moments (15-measure model) | MNQ | construction 2017-2021 (outcomes 2018-2021) | 1 158 (best cell) | +1.23 ± 1.48 bps (best of six cells) | 5-35 % with a true net of 2 bps | not decided (at 120 minutes, trading every signal: tested, no) | 2017-2021 |
| 16 | Six signals combined, plus the "when" | 11 micros (MES, MNQ, M2K, MGC, MHG, MCL, MNG, M6E, M6B, MJY, MSF) | 2017-2021 | 1 130 | −1.1 ± 4.2 cents per trade | 34 % (Sharpe 0.4) | not decided | 2017-2021 |

## K.2 The campaigns, one by one

**1. First 5 minutes after an event.** Fixed rule: follow the direction of the first five minutes. 835 events.
Descriptive plan, without a hypothesis: the validator reproduced the numbers and the row does not enter the cumulative
count. Counted per event instead of per trade the loss is −0.12 R (95 %: −0.23 to +0.02), an interval that includes zero. Every type of event is negative, including oil inventories, the least negative (−0.02 R). One declared procedural
correction: an internal check retouched after the run had been written, with no effect on the numbers.

**2. Event structure, year by year.** In none of the six test years (2020-2025) does any of the 23 ways to enter pass
the training on the previous years, so the plan says "do not trade". The rule of point 1, recomputed in the same engine
on 2020-2025, loses 0.21 R per event. **Limit:** since no entry passed the first step, wider stops, trailing stops and combinations
were never tried. The "no" holds for that procedure.

**3. Entry on the move.** The selection rule, written beforehand, admitted no configuration in any year: there are zero
test trades, and the plan prescribed a stop in this case. The "no" says that nothing passed training, not that a
negative gain was measured on the test years.

**4. Logic rules on events.** Stopped after the first phase because none of the 108 cells beat not trading. The second
phase was not run and 2023 → 26/9/2025 was not opened by this trial.

**5. Stage 1 on events.** The first part measured 332 cells; 29 have a positive mean, but they are the best of 332
without correction and are not candidates. The second part (the choice of the cells) stopped at a check (one run with
zero decisions), a risk accepted beforehand: **BLOCKED**, no candidate, no stage 2.

**6. Releases.** Letting the best past rules be chosen each year loses money; from 2022 to 26/9/2025 it is −0.15 R over
624 trades. It would lose even without costs. 0 of 353 cells with p < 0.05, when about 18 would be expected by chance
alone: the loss is widespread. Four families (entry 2-30 minutes after the release, break of the reaction range, false
breakout, move still holding at 15 minutes) are "tested, no": a mean gain of 0.12 R per trade is excluded (not one of
0.01-0.02 R). Two (return to the broken level, agreement between markets) were tried in one form only and remain
reopenable. **Our error:** the part with hand-adapted series is not judged, because a
counting program, requested by the validator, read times, contracts and missing minutes of 2022-2025 (no price) before
the rules were frozen.

**7. Artificial-intelligence agent.** A first replay (15 events, 21/10 to 10/12/2026): the agent discarded all 42
candidates; the base rule alone made −13.85 R. The instructions told the agent that the generator loses on average,
which probably drove the total discard. A second one (17 events, table): the advantage comes mostly from having
abstained on two central bank decisions; the agent's direction cannot be told from a coin (p 0.23). A replay on the past
is not evidence: the model may know what happened. Never run: a longer comparison on events of 2025, the agent choosing
among the 332 rules of point 5, a full walk-forward path and a catalogue of 46 combinations of techniques (plans
written, some sealed, no result).

**8. Volume and trend confirmations.** The question was whether two confirmations together improve four base rules that
all lose after costs. The improvement cannot be told from zero and the level of the confirmed trades stays negative.
The trades are 17 719, including the ambiguous days of one of the four rules;
those that enter the measure are 17 672. That level is however estimated too low: in 540 trades out of 17 672 the cost exceeds 1 % of the price, partly because
of meaningless quotes the code accepted; with a cap on the cost the level rises to −0.023 or −0.009 σ depending on the
cap, and the outcome does not change. **Deviations:** the trial reopened earlier closures and the author's approval came
in a generic form, not with the phrase the plan required; the validator flagged it.

**9. Confirmation of the "when".** The files bought for confirmation, from 28/9/2025, had never been opened (the one for
gas was bought on 21/12/2026). Other campaigns of the study had however used other data of the same calendar period:
gold and bitcoin in phase 1, daily S&P 500 and gold data up to 4/9/2026. On 22/12/2026, with the author's authorisation,
the files were read once for this trial. On the same day some files of that period were also read to prepare a trial on
the agent that was never run: technical checks, no result computed. It is **not** the GBM model of sections 8.7 and 8.9:
it is the simple rule "time of day plus recent volatility", which gives a probability. A large move (at least twice the
recent median) is 2.1 to 3.3 times more frequent after the signal, on all seven markets. NQ, ES and ZN are not confirmed
because of one criterion of three: the move arrives less often than promised, by more than 10 points. But:

- the probability shown is **too high by 3 to 16 points**;
- even after the signal the large move arrives only in 22-45 % of cases;
- among the confirmed markets, GC and the euro are at the limit (with 3 fewer successful signals they would not pass);
- it does not say the direction and says nothing about gain. Scheduled events are excluded;
- the rule is made of time of day and recent volatility: how much of this a trader already knows without it is not measured.

**10. Direction, entry and exit at the "when" moments.** A construction study on 2017-2021, with 3 178 rows of variants,
without p-values. For the rules tried, direction cannot be obtained on gold, gas, euro and Treasuries; on the Nasdaq it
is shown neither way (insufficient power). On oil and the S&P 500 the "no" holds for frequent signals, less for rare
ones. A linear model on the Nasdaq is positive before costs and cannot be told from
zero after them. On the euro and Treasuries there is a small real reversal, below even the minimum cost.

**11. Long holding periods.** 2 814 rows of variants. The validator did not reread them: **not judged**, no numbers in
this table; the sign and class of each row are in the second file of K.4. The rule of point 12 came out of it.

**12. Index rule.** Built by looking at 2017-2021 (+13.1 ± 5.6 bps per day, **inflated**) and recomputed on 2011-2016
(+3.3 ± 4.0, not distinguishable from zero and below always buying). The single reading of 2022 → 26/9/2025 gives
−4.6 ± 6.5; always buying on the same days, −2.7. It is not "tested, no" because the good case reaches +6 bps, and the
trial saw little. Since 24/12 the rule is collected forward on paper (no orders); there is nothing to judge yet.

**13. False breakout.** The rule, built on 7 markets in 2017-2021 (+3.54 cents over 1 839 trades, a number chosen on the
same data), loses on years and markets the rule had never seen (other trials of the study had already used them). The
same engine on the 7 construction markets still gives a positive (+4.12): the gain belonged to the choice. **Our
error:** the text of the construction study did not describe the rule actually measured (following the text gives
results 20-30 % lower); the validator found it before the verification, which used the measured rule. The construction
has 646 ledger rows, without p.

**14. Published techniques.** Only one technique, the "noise area", passed admission to verification. With the variant
chosen on data other than those measured it makes +0.06 ± 0.60 cents over 4 214 trades, that is nothing distinguishable from
zero after costs; the variant then frozen makes +0.71 ± 0.89 on the whole sample, a number inflated by the choice. What gain
there is comes only from the S&P and the Nasdaq (the other markets lose), on the same days as the rule of point 12 (one does
not confirm the other). The other choices lose between −0.8
and −3.9 cents. The 2022-2025 verification was not opened.

**15. Nasdaq within an hour.** The best of six cells is +1.23 ± 1.48 bps (inflated by the choice). Without March 2020
the net is about zero or below; always buying at the same moments beats the model in 6 cases of 6; the result depends on
which 2017 moments train it.

**16. Six signals together.** With the choice made on years other than those measured, the net is −1.1 ± 4.2. The
"frozen" variant makes +3.9 ± 5.1, but it is the best of eight on the same years: it is not a result. Staying long at
the same moments would have made more (+5.9 ± 4.6). The gains come only from the indices. The verification on other
years was not opened. Declared deviations: one run of about 30 seconds without the machine lock and a code defect on the
contract roll, fixed afterwards, with no effect on the verdict.

## K.3 Errors and deviations that affect validity

- This month's trials mostly use years already read by the study: they are not new data (erratum 92).
- The confirmation period (from 28/9/2025) is no longer intact: it was read once for the "when", and in part for a
  technical preparation without results (erratum 93).
- 2022 → 26/9/2025 was read in December by several trials (points 1, 2, 3, 6 and 12), and 2024-2025 already by the exam of
  24/11: it is not a new period for any future trial on these markets.
- Releases: one part is not judged because of a procedural error of ours (point 6).
- False breakout: the rule described in the first report was not the one measured (point 13).
- Volume and trend confirmations: approval in a form the plan did not provide for (point 8).
- Many trials had little power: "not decided" does not mean "not there".
- Several construction campaigns have no p-values and no multiple-testing correction: their numbers are not results.

## K.4 The ledger

The rows of these trials are in a separate file,
[`ledger/ledger_december_trials_2026-12.csv`](../ledger/ledger_december_trials_2026-12.csv), with the same 14 columns as
`ledger.csv`: **8 199 rows** in 25 campaigns, 1 367 of them with a p-value; 540 of these have p = 1 by rule (trials not
run or not decided, counted all the same). Of these 1 367 p-values only one is below 0.05 (another one is
among the missing rows listed under «Gap»): the 2017-2021 reconstruction of
the rule of point 12, that is on the years it was built on. The row of point 1 is outside the cumulative count. The file
holds no result in money, bps, cents or R: only counts, the share of correct directions (`giuste`, in the rows of the
construction studies), labels, states and p. The columns naming private files are reduced to the
fingerprint.

**The net results, negative ones included,** are in a second file,
[`ledger/ledger_december_net_results_2026-12.csv`](../ledger/ledger_december_net_results_2026-12.csv): at least one line for
each of the 8 199 trials (8 276 lines, because some are measured on several durations or rules).

| what is there | lines |
|---|---|
| the result after costs, with unit and error where there is one | 1 591 (1 515 trials): 1 122 negative, 467 positive, 2 zero |
| only the sign and a class of t (the result divided by its error) | 5 745, the two studies of points 10 and 11: below −2 3 495, from −2 to 0 1 400, from 0 to 2 713, above 2 104, class not available 33 |
| only the sign | 15 |
| no number, with the reason written | 925 |

**Why not every number.** In the two studies of points 10 and 11 the result before costs is often close to zero:
the net numbers, taken together, would give the cost of each market and so the spread, which cannot be published. For the
same reason 15 lines have only the sign: they are the mirror of another trial already written, or the same trial at another
cost level.

The positive results are not evidence of a gain: many come from the years on which the rules were built, the others are
positive cells among hundreds without correction, secondary readings, or differences between two measures. The `caution` column says so line by line. The counts
are of lines, not of distinct measures: the same result appears more than once when it is compared with different
references. For point 6 the file gives the mean **per event**: each event counts once, with the mean of
its trades, and zero if there is no trade (−0.05 R over 643 events for all families together), table K.1 the mean **per trade** (−0.12 R over 1 337). The outcomes of K.1 prevail.

The total of public rows becomes: 7 394 (ledger) + 65 (high-frequency extension) + 8 199 (December) = 15 658 trial
rows, plus the 100 descriptive rows of appendix J, outside the count: 15 758 rows in four files.

**Gap:** the event structure chosen year by year (point 2), the agent replays (point 7) and the confirmation of the
"when" (point 9) have no rows in these files, and their tests are not in the totals above. Also missing: about 5 700 cells
looked at midway in the entry and exit study and summarised in 4 rows (point 10), about 630 variants recomputed by the
validator on the construction of the false breakout (point 13), 170 of the first step of the study on long holding periods
(point 11), 48 position-size variants, 12 p-values of the published techniques (point 14; descriptive; one
is below 0.05: the noise area against random entries, p 0.010, while against zero gain its p is 0.46) and 9 readings of the
confirmations (point 8). Rows for these main results are missing too: −1.1 ± 4.2 (point 16),
+0.06 ± 0.60 (point 14), +3.54 and +4.12 (point 13; the file has the validator's recomputation, 3.48 over 1 840 trades). In all about 6 600 readings without a row. The totals are therefore a minimum: ledger rows, not
every test performed.

## K.5 What is not here

- **Work on stocks and companies** by the same author (a later project): not micro futures, not part of this study.
- **Forward collections on paper** still running (the index rule, the observation on events, a register of eight rules to
  be judged towards the end of 2027): not judged.
- **A descriptive sheet on 24 triple-expiry Fridays** (ES and NQ): no rule, no costs, no outcome.
- **Broker connection systems and web pages**: engineering work, not trials.
