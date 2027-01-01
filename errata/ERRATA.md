# Errata of the study

> English version. The Italian version is `ERRATA.it.md`, with the same numbering and the same content.

## What the errata are for

This file lists the mistakes made during the study: what was wrong, who found it, which numbers it touched, how it was
corrected and what was learned. They are published on purpose. Some changed numbers that had already been written
down; many changed no outcome but produced a working rule, and those rules are the most reusable part of the project.

## How they are numbered

- Entries 1-85 carry **the same numbering as the private list** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, 85
  entries as of 25/11/2026). The private list started on 11/10/2026 with the clean pipeline; earlier mistakes are in
  the documents of the campaigns of that time (see "Before the list").
- Entries 82, 83 and 84 (24/11/2026) were first written only in this public list; on 25/11/2026 they were added to the
  private list with the same numbers. The closing line of each ("exists only in the public list: the private list stops
  at 81") was true on the day it was written and is left as it is, by the append-only rule.
- Entry 85 concerns Project 2, the author's work after the closure of this study, and changes no number printed in
  the report: here it has three lines; the full text is in the private list. Entry 83 has two dated additions at its
  foot (25/11/2026), which leave the text above them unchanged.
- Entry 86 (26/11/2026, extension of the study, version 1.3.0) changes no published number; the private list has an
  entry 86 with the same content and the internal file names.
- Entry 87 (27/11/2026, three declared deviations of the last campaign, version 1.3.1) changes no published
  number; the private list has an entry 87 with the same content and the internal file names.
- Entry 88 (27/11/2026, total closure, version 2.0.0) changes no published number; it was written first in this
  public list, and the private list has the same entry (added the same evening).
- Entry 89 (27/11/2026, the 52 cost-check rows of `phase1_lstm/`, version 2.1.0) changes no published number; the
  private list has an entry 89 with the same content and the internal file names.
- Entry 90 (06/12/2026, declared deviations of phase 1 of the high-frequency extension, version 2.2.0) changes no
  published number; the private list has an entry 90 with the same content and the internal file names.
- Entry 91 (09/12/2026, null-distribution controls, version 2.2.1, released with 2.3.0) changes no published number; the private
  list has an entry 91 with the same content and the internal file names.
- Entries 92-94 (24/12/2026, December trials, version 2.3.0) change no published number; entries 95-99
  (25/12/2026, same version) correct counts, one sentence and one verdict of the published versions; entries 100-102
  (25/12/2026, same version) add what was missing from three statements and change no number. They are
  written in this list only.
- In the entries, "published" means uploaded to the study's repository, which was private at the time: nothing had been
  made public.
- Two parallel work branches used the same number 44: in the merged list the FOMC calendar entry is called **44-FI**.
  Entries 43 and 44 describe the same defect (the zigzag), written once on each branch; the reference number is 44.
  There is also an **unnumbered note** (DMI/ADX convention), placed after 44-FI.
- Number 70 was used by one branch and skipped by another (see entry 71): from 1 to 102 there are no gaps and no
  duplicates.
- At the end is the **agent error log** (since 16/09/2026), merged into the private list on 21/11/2026: its counts are
  given here.

## Append-only rule

A mistake found after a commit is corrected with a separate commit and a new entry. Entries are **never deleted or
rewritten**: a correction of an entry is a new entry that cites the old one (for example entry 60 corrects a sentence
of 59, entry 62 corrects the time in 61). Sealed documents cited by the entries are not corrected: the entry prevails.

## What was removed

The files cited are in the project's **private archive**; paths are written relative to the folder that contains the
repositories (for example `pipeline_pulita/research/...`, `quadro_ricerca/...`). Compared with the private list, this
file leaves out: prices, quotes and volumes read from Databento or IBKR (bars are described without the numbers), the
amounts paid for data, most commit and file hashes, and the names of paper authors. Very technical entries are
summarised without changing their meaning; the numbers that remain are those written in the private list, with nothing
added.

Roles cited: **session** (the main Claude session doing the work; in the older entries it writes in the first person;
from 25/10 also called "supervisor"), **proposer** (writes and seals plans), **executor** (runs), **validator**
(recomputes and gives the verdict), **critical reviewer**, **archive agent** (ledger and documents). The only person
named is the author, Dennis Gallicchio ("Dennis"), who takes the decisions.

## Where to read the rest

The research report, `report/RAPPORTO_DI_RICERCA.md` (English translation: `report/RESEARCH_REPORT.md`): **section 7.3** (mistakes found by another agent), **section 9**
(the look-ahead case of 31/08/2026) and **section 10** (threats to validity).

---

## Before the list: the entry-price mistake of 31/08/2026

This mistake predates the numbered list, but it is the one that changed the project most. It is told here in full; the
numbers are those of section 9 of the report, taken from the private dossier
`pipeline_pulita/docs/DOSSIER_LOOKAHEAD_E_LABEL_20260831.md`.

- **What was wrong.** The historical simulator of the LSTM chain (the first system, on gold and bitcoin) chose the entry
  bar by looking at its **close** and then bought at the **open** of the same bar. In a one-minute bar the open precedes
  the close by 59 seconds: the system paid a price chosen by information that, at the moment it would have had to pay,
  did not exist yet. It was not an edge case: it happened on every trade.
- **How much it was worth.** Over the 13 months of the certificate, replayed bit for bit: with the look-ahead +24.06 %
  and 11 positive months out of 13; with immediate entry, as the live system did, −13.16 % (6 of 13); with causal entry
  at the bar after the confirmation −21.84 % (4 of 13); with a limit order at the threshold, causal and executable,
  −14.22 % (5 of 13). The execution advantage was worth about 0.020 % per trade against a net edge of 0.010 %: twice the
  whole gain. Over 36 exit combinations the best causal variant stayed at −14.22 %. A later adversarial check
  re-measured it at +0.01998 % per trade over 2,095 trades against an edge of +0.01148 %, that is 1.74 times the whole
  edge. After the recomputation with the official costs of 09/10 the look-ahead total became +19.27 % and the
  limit-order variant −19.0 %. The gains published internally before the withdrawal, from +34.4 % to +88.8 % depending
  on the asset, were all withdrawn.
- **Who found it.** It emerged while looking for why the live system, which does not have future bars, entered at
  different prices from the simulator. The surviving sources describe the defect and its size; the exact path of the
  discovery is only partly documented (report, 9.3). None of the existing checks had seen it: the live/simulator parity
  check compared only minute and side, never prices and P&L, and passed 197 times out of 197 while entries differed by
  1.3-2.5 points; the "fixed point" (two routes, the same number) passed because the look-ahead was in both routes, and
  had passed for weeks; the causality tests covered the signal filters, not the entry bar.
- **Effect on the numbers.** The certificates of the two chain assets were withdrawn and marked, not deleted. The
  adversarial check of 08/09 declared the production certificates of gold and bitcoin invalid: only 2 of the 18 result
  spaces could be rebuilt as causal evidence, and both were negative; the withdrawn numbers were about twenty, not four,
  and four earlier verdicts were reversed. An earlier verdict ("teacher labels are necessary") was itself a P&L computed
  with the look-ahead.
- **Correction.** LSTM chain switched off with a configuration flag, not deleted. Four integrity gates in front of every
  computation: declared entry mode, labelling fingerprint, declared sizing equal to effective sizing, no trade whose
  entry is not after the signal. The three-role system (proposer, executor, validator) was born ten days later.
- **Lesson.** A replay operates like the live system, prices included: if the decision is born from the close of bar
  `j`, the first admissible price is the close of `j` or the open of `j+1`; a parity check without prices and P&L is not
  a parity check, and a fixed point proves reproducibility, not causality.

The cost mistakes of 29/09-09/10/2026 (gold notional computed with an ETF price, one micro tariff applied to all micros)
are told in the private archive (`quadro_ricerca/docs/CAUSA_ERRORE_COSTI.md`) and in the study report (section 5.3,
`report/RAPPORTO_DI_RICERCA.md`); they gave rise to the rule that costs are read from one official file only.

---

## Entry 1 — 11/10/2026 · reading the source in step 1

- **What was wrong.** The first official run (gold, November 2024) stopped while reading the minute data: the code
  converted the time column with a textual type alias that the library (pyarrow 23) does not accept. That code had never
  been run on a real file before the commit.
- **Found by.** The run itself, by stopping; the session.
- **Effect on the numbers.** None: the failed run wrote no files.
- **Correction.** Explicit type; two tests that go through the same function on a synthetic file.
- **Lesson.** Every step is first tried with `--prova` on a separate output; official outputs are written only after the
  commit, with a clean tree.

## Entry 2 — 11/10/2026 · jumps above threshold explained

- **What was wrong.** Not a code defect: the jump check (20 times the mean true range of the previous 60 bars) stopped
  the step on three bars (a weekly reopening of gold, the US employment report and the CPI release on ES).
- **Found by.** The automatic jump check; the session verified bar by bar.
- **Effect on the numbers.** None: they are real bars and stay.
- **Correction.** The three bars enter the sealed exception lists, each with its explanation. The check's rule does not
  change.
- **Lesson.** A jump is explained by an event or a reopening, and the explanation is sealed; how to treat reopenings and
  scheduled macro releases in bulk is for Dennis to decide before the full run.

## Entry 3 — 11/10/2026 · verification tool

- **What was wrong.** The bit-for-bit verification stopped: it converted date columns directly to 64-bit integers,
  which the library does not do. The bit comparison was not covered by a test on the real columns.
- **Found by.** The verification itself, by stopping; the session.
- **Effect on the numbers.** None: the verification only reads.
- **Correction.** Conversion through 32-bit integers; a test that puts every column of the three outputs through the
  bit comparison (also +0 against −0); the verification accepts a folder written by an earlier commit.
- **Lesson.** A verification tool is tested on the real columns it will compare.

## Entry 4 — 11/10/2026 · rule change decided by Dennis (not a mistake)

- **What was wrong.** Nothing: Dennis decided that half holiday sessions are not filled; only isolated gaps under 30
  minutes inside a regular session are filled.
- **Found by.** Dennis's decision.
- **Effect on the numbers.** Gold, November 2024: rows from 28,307 to 27,615; filled minutes from 875 (3.09 %) to 183
  (0.66 %); on 28/11 the filled bars from 655 to 0.
- **Correction.** New class `giorno_speciale` in which no gap is filled; outputs written with the old rule stay where
  they are and are redone.
- **Lesson.** A filling rule is written with its exact reading ("isolated" = between two real bars of a regular session),
  so whoever asked for it can correct it.

## Entry 5 — 11/10/2026 · jumps on the cross markets

- **What was wrong.** The step-1 trials on seven markets (16/09-29/11/2024) stopped on 25 jumps, one bar outside the
  open minutes and two bitcoin sessions with six hours without bars. All real moves: FOMC statements, US employment,
  CPI, a common shock with no event, reopenings, a one-contract print at the close, the expiry of the bitcoin future. In
  addition, the commit message said "26" jumps instead of 25.
- **Found by.** The jump check; the session verified them one by one and found the wrong count in the message.
- **Effect on the numbers.** None: the bars stay; the edge bar leaves the rows and is listed in the manifest.
- **Correction.** Each jump enters the sealed lists with its explanation. The commit message is not rewritten.
- **Lesson.** Over the whole history the jumps to seal would be of the order of a thousand: they are sealed one by one
  (Dennis's decision), but each entry is read before sealing.

## Entry 6 — 12/10/2026 · flat windows, step 2 in blocks, exchange holidays (not mistakes)

- **What was wrong.** Nothing: three changes decided by Dennis. On a window of 14 flat rows the stochastic is 50 and
  Williams %R is −50; step 2 is computed in 12-month blocks (3 GB memory cap); every special calendar entry declares
  whether it is a holiday.
- **Found by.** Dennis's decisions.
- **Effect on the numbers.** On the gold trial no flat window: values unchanged. In blocks the 93 columns are identical
  bit for bit; peak memory drops from 391 to 269 MB. With monthly blocks 5 columns out of 68 differ by at most one
  float32 ulp (1.2·10⁻⁷ relative), from the rounding of rolling sums.
- **Correction.** Affected columns moved to version 2 in the catalogue.
- **Lesson.** A block-wise recomputation is compared bit for bit with the whole computation, and the residual difference
  is declared with its cause.

## Entry 7 — 12/10/2026 · volume measurement after the block rewrite

- **What was wrong.** The volume measurement still called a function removed by the block rewrite, and stopped.
- **Found by.** The measurement itself, by stopping; the session.
- **Effect on the numbers.** None: no output written; recomputed, identical to before.
- **Correction.** The measurement uses the new reading functions.
- **Lesson.** A test checks that every name used across pipeline modules exists: a removed name fails the tests, not the
  run.

## Entry 8 — 12/10/2026 · sealed explanation of a crude oil jump

- **What was wrong.** The hand-written explanation for a crude oil jump of 07/10/2024 said that "the level holds" in the
  following ten minutes; it was a misreading of the range: about three quarters of the jump reverted within three
  minutes.
- **Found by.** The "level holds" check of the exception-proposal tool, tried by the session.
- **Effect on the numbers.** None: exceptions are a list of instants, the text does not enter any computation; the bar
  stays (same minute on four other markets).
- **Correction.** Sentence corrected with a `corretto` field, configurations resealed.
- **Lesson.** A hand-written explanation is checked with the same tool used to propose them.

## Entry 9 — 12/10/2026 · wrong count in a commit message

- **What was wrong.** The message of the commit of the 2024 seals split the 31 hand-explained entries into 24 + 1 + 6;
  the right count is 22 at release minutes, 1 at the minute before the CPI, 1 on the evening of the false SEC
  announcement, 7 single-market moves.
- **Found by.** The session.
- **Effect on the numbers.** None: seals and files are right, only the message text is wrong.
- **Correction.** None on the message, which stays as it is in history; this entry prevails.
- **Lesson.** Counts in commit messages are redone from the files, not from memory.

## Entry 10 — 12/10/2026 · check 3 on trial outputs and manifest outcome

- **What was wrong.** Two defects of step 3: check 3 always read the step-2 verification file, which exists only for
  official outputs, and stopped on trial outputs; and if the checks on the planted target failed, the step wrote the
  manifest with outcome "pass" and only then stopped.
- **Found by.** The first by a memory measurement that stopped; the second by the session re-reading the code.
- **Effect on the numbers.** None: the two official step-3 runs have all checks passing.
- **Correction.** On trial outputs check 3 is "not verifiable"; the manifest writes "failed" when the checks fail; new
  test.
- **Lesson.** The outcome in a manifest is written after the checks, never before.

## Entry 11 — 12/10/2026 · receipt of the roll-quote purchase

- **What was wrong.** The purchase script took the receipt fields from the vendor's short job list, which does not
  contain them: the manifest had an empty receipt and a total cost of 0.
- **Found by.** The session.
- **Effect on the numbers.** None on the data: 44 files, 168,370 rows, one contract per file, checks passed.
- **Correction.** Receipt completed from each job's detail; the script reads the detail. No job paid twice.
- **Lesson.** A receipt is read from the source that actually contains it, and a cost of zero is a warning sign.

## Entry 12 — 13/10/2026 · class of bitcoin expiries in the exception proposals

- **What was wrong.** The session-classification function put into the class "expiry in the continuous series" also
  sessions abnormal because of the **initial** gap; two (unsealed) proposals of 2022 and 2018 had a text that spoke only
  of the final gap.
- **Found by.** The session, after reading the 1,359 entries without noticing the first time.
- **Effect on the numbers.** None: no seal touched, no other proposal of any market has the case.
- **Correction.** The class applies only if the final gap exceeds the threshold (60 minutes) and the initial one does
  not; new test.
- **Lesson.** A classification rule is also tested on the case it must not explain.

## Entry 13 — 13/10/2026 · crypto calendar entries distorted by expiries

- **What was wrong.** A report spoke of **three** crypto calendar entries distorted by the bitcoin future's expiries;
  there were **seven** (five Fridays after Thanksgiving, Christmas Eve 2020, 31/12/2021).
- **Found by.** The session.
- **Effect on the numbers.** The corrected days enter the expiries; the figure "84 expiry days" becomes "91 of the 93
  expiries from January 2018 to September 2025".
- **Correction.** The rule decided by Dennis for the three applied to all seven, with a source per entry; one day has
  only an indirect source, to be confirmed.
- **Lesson.** When correcting a defect, look for every case of the same defect, not only those already cited.

## Entry 14 — 13/10/2026 · roll quotes as a second source (not a mistake)

- **What was wrong.** Nothing: Dennis's decision to use the quotes bought at the rolls as a second source for step 1,
  with the contract known from the symbol.
- **Found by.** Dennis's decision.
- **Effect on the numbers.** Gold, November 2024: rows of 26-28/11 with a cost from 0 of 2,911 to 2,911 of 2,911;
  November rows with a cost from 24,694 to 27,605 of 27,615. Median round trip in the window [omitted: cost computed on vendor quotes; order of magnitude in the report, section 5b].
- **Correction.** Hard error if a row is not inside a purchased window or if the window is for another contract.
- **Lesson.** The contract is taken from the symbol when available, and recognised from the price only where it is
  missing.

## Entry 15 — 13/10/2026 · final seal test in the operating document

- **What was wrong.** The operating document gave as final test to redo the exception proposals for every year: the
  tool would have overwritten the files that the seal notes cite by sha256. Never run.
- **Found by.** The session.
- **Effect on the numbers.** None.
- **Correction.** The final test is the step-1 run over the whole history, which stops on every unsealed entry.
- **Lesson.** A test must not overwrite the files it is testing.

## Entry 16 — 13/10/2026 · window of a market born after the asset

- **What was wrong.** Step 2 looked for the step 1 of every cross market inside the asset's window; bitcoin cannot have
  it from 2017-01-01, because its calendar starts on 18/12/2017.
- **Found by.** The session, before launching the whole history.
- **Effect on the numbers.** None: no official output touched.
- **Correction.** Each market has its step 1 in its own window; before its first day its inputs are declared NaN; new
  test.
- **Lesson.** Trials on a recent window do not see markets born after the start of the history.

## Entry 17 — 13/10/2026 · jump scale depending on the window start

- **What was wrong.** The jump scale was the difference of a cumulative sum from the start of the window: rounding
  changed with the start, and a jump exactly at the threshold could be flagged in the whole history and not in the
  year's proposals (two 10-year Treasury bars of 04/07/2019).
- **Found by.** The whole-history run, which stopped; the bit verifications did not see it, because with the same start
  the rerun is identical.
- **Effect on the numbers.** Only which bars are flagged as jumps changes, not the output data.
- **Correction.** Each mean is the sum of its 60 rows; a test that fails on the old computation; whole history redone.
- **Lesson.** A result must not depend on where the window starts; an identical rerun does not prove it.

## Entry 18 — 13/10/2026 · memory of the verifications on the whole history

- **What was wrong.** The step-2 and step-3 verifications held the data of all markets in memory at once: on the whole
  history the step-2 verification reached 2.7 GB, under the 3 GB cap.
- **Found by.** The session, which stopped it.
- **Effect on the numbers.** None.
- **Correction.** One market at a time, comparison on the block containing the cut only; on the trial everything
  identical bit for bit, peaks 0.44 GB and 0.42 GB.
- **Lesson.** Memory is measured on the whole history, not only on the trial window.

## Entry 19 — 14/10/2026 · step-3 verification stopped by the memory cap

- **What was wrong.** After entry 18 the step-3 verification was killed by the 3 GB cap after 33 minutes: the cuts fell
  on every exit from the traded contract (44 over the whole history, one on the trial) and late cuts held too much data
  in memory together.
- **Found by.** The memory limit; the session.
- **Effect on the numbers.** None.
- **Correction.** Cuts on the first, middle and last exit; truncated step 1 written to a file and re-read in blocks
  (peak 1.7 GB); on the trial everything identical bit for bit.
- **Lesson.** The number of cuts of a verification is read on the whole history before launching it.

## Entry 20 — 14/10/2026 · phase B of the V2 delegation: two defects and a diagnostic

- **What was wrong.** Targets were saved in float32 and the bit comparison with the float64 recomputation could not
  match; a target with 8 negatives in the whole history stopped the process with a division by zero. A third fact is not
  a defect: a target on the number of pivots failed the negative control because of volatility persistence, and the
  delegation's rule stops it.
- **Found by.** The run's checks; the session.
- **Effect on the numbers.** Nothing published: phase B is redone in full.
- **Correction.** Targets in float64; a target with fewer than 100 rows of one class is degenerate and stops on its
  own; a diagnostic with the BASE reference (volatility + clock), outside the verdict.
- **Lesson.** The type of the saved data must allow the comparison one wants to make.

## Entry 21 — 14/10/2026 · two choices of the V2 plan corrected before the measurements

- **What was wrong.** In the plan the full model had the best of 16 parameter sets chosen on validation and the BASE
  reference used the full model's parameters: the choice would have inflated the full model exactly where the
  difference is measured. In addition a single target selection over all validations would have used the test's
  future; and the plan did not fix Holm, years, comparison days.
- **Found by.** The session, re-reading the plan.
- **Effect on the numbers.** None: when the choices were fixed no measurement of phases C-F existed yet.
- **Correction.** Sweep of the 16 parameter sets for BASE too; gate per reselection; Holm with m = 10; at least 4
  positive years out of 6; comparisons on all days.
- **Lesson.** The reference of a comparison gets the same tuning care as the model being compared.

## Entry 22 — 14/10/2026 · the cost check was failing and a phase ran without rerunning it

- **What was wrong.** The automatic cost check had been failing since the commit of the V2 code (a multiplier with a
  numeric default and three hand-written costs in synthetic tests), and phase B, which uses costs, ran without the
  session rerunning it.
- **Found by.** The session.
- **Effect on the numbers.** None: phase B reads the per-row costs from the official file; the flagged rows were a
  multiplier equal to 1 and the test data.
- **Correction.** Cost doubling as a flag; tests take the official cost from the cost-file reader.
- **Lesson.** The cost check runs before every run that uses costs, and its outcome goes in the report.

## Entry 23 — 14/10/2026 · start date written from memory

- **What was wrong.** A report said that buy-and-hold started on 02/01/2020; the first test row is 01/01/2020 at
  23:00 UTC.
- **Found by.** The session, three minutes later.
- **Effect on the numbers.** Text only: the net +0.661 does not change.
- **Correction.** Correction commit.
- **Lesson.** The dates in a report are read from the data, not inferred.

## Entry 24 — 14/10/2026 · hour norm without the empty cells

- **What was wrong.** A session's threshold was computed only for the (day, hour) cells that had decision rows in that
  session: 4 rows out of 3,000 were left without a threshold, against the definition.
- **Found by.** Check c1 (single definition) of the run.
- **Effect on the numbers.** Only on two targets, about 0.1 % of rows; no measurement of later phases had been made.
- **Correction.** Threshold for every cell with values in the 182-day window; phase 2 redone.
- **Lesson.** The block computation is compared with the row-by-row one.

## Entry 25 — 14/10/2026 · reference of the negative control

- **What was wrong.** The negative control compared the full model with the clock alone; with that reference volatility
  targets are stopped by construction (volatility persists from one session to the next).
- **Found by.** The session.
- **Effect on the numbers.** None: decided before any measurement of phases 3-4; the report has both numbers.
- **Correction.** The negative control compares with BASE (clock + ATR); the clock-only comparison stays as a
  diagnostic.
- **Lesson.** The reference of a negative control is the "trivial" model declared in the plan.

## Entry 26 — 14/10/2026 · stopped target and parameters of its dependents

- **What was wrong.** A 60-minute target failed the negative control (+0.022 against a band of 0.020); the plan had
  three dependent targets take their parameters from its sweep, which now did not exist.
- **Found by.** The negative control; decision by the session.
- **Effect on the numbers.** None: decided before the phase-4 measurements.
- **Correction.** Dependents take the parameters from the same family at the nearest admitted horizon; written in the
  code with a test.
- **Lesson.** A plan says what happens to dependents if their source is stopped.

## Entry 27 — 14/10/2026 · a constant stopped by the cost check

- **What was wrong.** A criterion constant was called `K_COSTO`; the cost check reads it as a hand-written cost and
  stopped the launch. At commit time its outcome had not blocked because it was read through a pipe.
- **Found by.** The cost check.
- **Effect on the numbers.** None.
- **Correction.** Constant renamed `K_GIRI`.
- **Lesson.** The outcome of a blocking check is not read through a pipe that loses its exit code.

## Entry 28 — 14/10/2026 · the runner listed two stopped targets

- **What was wrong.** The phase-3 script also passed two stopped targets to the evaluation; the error on the missing
  file came before three valid targets, which were left unevaluated.
- **Found by.** The session.
- **Effect on the numbers.** None: the three targets were evaluated right away in a separate process, same code and
  same outputs.
- **Correction.** Runner list reduced to the admitted targets.
- **Lesson.** A runner stops later steps if an earlier one fails, or lists only what exists.

## Entry 29 — 14/10/2026 · script rewritten while running

- **What was wrong.** The session rewrote in place the script of a run while it was running; bash reads scripts in
  pieces and stopped with a syntax error before the last line.
- **Found by.** The session.
- **Effect on the numbers.** None: the four processes had already ended with code 0 and the twelve files are intact.
- **Correction.** Changes to runners are made with the run stopped.
- **Lesson.** A running script is not modified.

## Entry 30 — 15/10/2026 · evaluation killed by the memory limit

- **What was wrong.** A difference between models built the list of the 1,000 bootstrap weight vectors (about 4.3 GB)
  instead of using one at a time.
- **Found by.** The 3 GB limit; the session.
- **Effect on the numbers.** None: no number produced.
- **Correction.** Differences computed with the generator; evaluation relaunched.
- **Lesson.** A bootstrap is iterated, not held in memory.

## Entry 31 — 15/10/2026 · linear models without imputation

- **What was wrong.** Linear models reject NaN, present in some volatility columns; the synthetic tests had none.
- **Found by.** The run, stopping at the first reselection.
- **Effect on the numbers.** None: no number produced.
- **Correction.** Median imputation, fitted on training rows only.
- **Lesson.** Synthetic test data must contain the NaN that real data have.

## Entry 32 — 15/10/2026 · selection among rows without a window at long horizons

- **What was wrong.** The "k signals per day" selection ranked all rows, including those whose h-minute window does not
  exist (9 % at 120 minutes, 18 % at 240, 36 % at 480): signals per day were inflated and the median range computed on
  a subset (at 480 minutes 515 valid signals out of about 1,780 selected).
- **Found by.** The session, reading a table that gave "1.0 signals per day" with 515 rows.
- **Effect on the numbers.** Selectivity tables at 120/240/480 recomputed (the first versions kept aside); a run just
  started was stopped and relaunched. The models do not change.
- **Correction.** Selection and thresholds only among rows with a valid window.
- **Lesson.** A selection is made only among rows on which the outcome exists.

## Entry 33 — 15/10/2026 · count of primitives and seed of the logistic model

- **What was wrong.** The plan said "24 candlestick primitives" but listed 25; and the elastic-net logistic ran without
  a seed, with probabilities changing at the fifth decimal between two identical runs.
- **Found by.** A synthetic test (25 names) and the bit-repeatability test.
- **Effect on the numbers.** No test added or removed; in the map no conclusion depends on differences of that order,
  but bit repeatability of one model of the map is not guaranteed.
- **Correction.** Plan and test at 25; fixed seed in the logistic model.
- **Lesson.** Every model with a random part has a fixed seed, proven by a bit test.

## Entry 34 — 16/10/2026 · grains in cents against a multiplier in dollars

- **What was wrong.** CBOT grain prices were in cents per bushel, the contract multiplier in dollars: notional, dollar
  ATR and spread in ticks came out 100 times too large.
- **Found by.** The session (the list does not say how).
- **Effect on the numbers.** First census run overwritten, numbers never published; after the fix the corn round trip
  is back to the scale of the other markets [omitted: cost computed on vendor quotes; order of magnitude in the report, section 5b]
  and a 1-ATR stop is 9.1 % of capital.
- **Correction.** Scale declared in the code (÷ 100 for corn, soybeans, wheat); census relaunched.
- **Lesson.** Price and multiplier units are compared before computing a notional.

## Entry 35 — 16/10/2026 · report times written as estimates

- **What was wrong.** The times in two reports were estimated from the flow of the work, not read from the clock.
- **Found by.** The session.
- **Effect on the numbers.** None.
- **Correction.** Times replaced with those of the commits.
- **Lesson.** Every time stamp is written after reading the system clock.

## Entry 36 — 16/10/2026 · name of a multi-year window

- **What was wrong.** The "whole month" test checked day and month but not year: a 25-month window was written into a
  folder named after a single month.
- **Found by.** The session (the list does not say how).
- **Effect on the numbers.** None: the data were right, the name was wrong.
- **Correction.** Condition on the year; test; rerun.
- **Lesson.** A name derived from data is tested on boundary cases.

## Entry 37 — 16/10/2026 · folders deleted against the delegation

- **What was wrong.** The session deleted the folders of the wrongly named run (entry 36), which it had produced ten
  minutes earlier, while the delegation forbade deletions and entry 36 said they would stay.
- **Found by.** The session, which declared it.
- **Effect on the numbers.** None: no result depended on them.
- **Correction.** Declared here.
- **Lesson.** No removal of outputs, not even one's own: a wrong run stays on disk with a note, or one asks.

## Entry 38 — 16/10/2026 · commit in the middle of a chain of steps

- **What was wrong.** Output folders take the name of the current commit; the session committed while a chain of steps
  was running, and the bit verifications could no longer find the folders.
- **Found by.** The bit verifications, by failing.
- **Effect on the numbers.** None; the run's outputs stay.
- **Correction.** Chain relaunched in full with a single commit.
- **Lesson.** No commit while a pipeline step is running.

## Entry 39 — 16/10/2026 · verification battery failing at the final dump

- **What was wrong.** The final JSON dump rejected dates, after 40 minutes of computation; the cells in memory were
  lost.
- **Found by.** The run, by stopping.
- **Effect on the numbers.** No wrong number; time lost. The signals were already on disk.
- **Correction.** Encoder that accepts dates; a mode that rebuilds the cells from the saved signals (the AUC of one
  target is not recomputed and stays empty).
- **Lesson.** Save early, and test the save on a small example before the long run.

## Entry 40 — 16/10/2026 · break-even threshold on the wrong amplitude

- **What was wrong.** The break-even threshold used the barrier width (1 ATR at 60 minutes) as the amplitude collected,
  but the direction evaluated is the sign of the move at h minutes: the barrier does not decide the outcome. At short
  horizons the realised move is much smaller than the barrier, on the Nasdaq, on the S&P 500 and on bitcoin (values
  omitted: together with the thresholds they give the cost computed on vendor quotes).
- **Found by.** Not stated in the private list.
- **Effect on the numbers.** The threshold was underestimated at 15-120 minutes, on the Nasdaq and on bitcoin (values
  omitted, as above) and the net overestimated. Nasdaq margins at 15-60 minutes go from +0.1…+0.8 to −1.7…+0.2 points;
  at 240 minutes the direction obtained, 54.4 %, stays above the share required, with a net per signal whose 95 %
  interval contains zero. No cell met the sealed criterion before or after.
- **Correction.** Every intraday cell recomputed on the realised move from the real entry; the sealed measure stays in
  the reports with this entry next to it; the criterion is not reselected.
- **Lesson.** Break-even is computed on the amplitude the direction actually collects, never on the nominal width of a
  barrier that does not decide the outcome.

## Entry 41 — 16/10/2026 · a null hypothesis different from the sealed one

- **What was wrong.** The plan required beating a null of **random entries** at the same hour and in the same
  volatility tercile; the code used 1,000 **random directions** on the same signals, that is it only checked that a
  coin was beaten, not the market drift. Two nulls listed in the plan had not been computed either. The deviation was
  not declared in three documents.
- **Found by.** Not stated in the private list.
- **Effect on the numbers.** With the right null **10 cells** that passed the random-direction one do not pass; among
  them the two Nasdaq daily cells cited in the map (day of the week: equivalent net 9.3 bps against a 95th percentile of
  14.0; GBM on sessions: 5.6 against 9.4). No verdict changes, because no cell passed Holm; the reading changes: the day
  of the week on the Nasdaq is market drift, not information.
- **Correction.** Redo with both nulls; note at the top of the map.
- **Lesson.** Every item of the sealed criterion is implemented by a function that quotes its text, and before a report
  the verdict code is compared item by item with the plan.

## Entry 42 — 22/10/2026 · notional computed on roll-adjusted prices

- **What was wrong.** A margin diagnosis computed the contract notional from the roll-adjusted log prices of step 3,
  which are not traded prices: the median price of the last year came out much lower than the true one. Commission,
  spread and cost breakdown were wrong.
- **Found by.** The session, reading the table.
- **Effect on the numbers.** Nothing left the session: the table was discarded as soon as it was read; the wrong output
  stays on disk with a note.
- **Correction.** Price from the raw close of step 1; costs from the cost columns of step 3.
- **Lesson.** For a notional never use "adjusted" prices: use the raw close or the quote mid.

## Entry 43 — 17/10/2026 · broken zigzag (written on the intraday-families branch)

- **What was wrong.** The same defect as entry 44, written on the research branch where it was discovered; the
  reference number is 44 (Dennis's decision of 23/10). The text is kept as history.
- **Found by.** Not stated in the private list.
- **Effect on the numbers.** See entry 44.
- **Correction.** Applied first on the research branch, then on the pipeline (entry 44).
- **Lesson.** The truncation test says that a value does not use the future, not that it is right.

## Entry 44 — 23/10/2026 · zigzag with swapped alternation conditions

- **What was wrong.** The zigzag turning-point function had its conditions swapped: after the first pivot only pivots
  of the same type were confirmed. On a sawtooth 1 pivot instead of 12; on gold 2017-2025 at 1 ATR60 **550 pivots
  instead of 19,213** (399 highs and 151 lows against 9,608 and 9,605); at 2 and 3 ATR60, 271 and 231 instead of 5,573
  and 2,719.
- **Found by.** Not stated in the private list (discovered on 17/10).
- **Effect on the numbers.** **42 executed ledger cells** used the broken zigzag (direction module, check Y, redo Z),
  plus four columns of the indicator audit judged "added value not stable". No verdict changes, because none of those
  cells passed; but the pivot family is **untested**, not falsified.
- **Correction.** Conditions put back; six tests, of which the three correctness tests fail on the old code and the
  three causality tests pass on both.
- **Lesson.** Every stateful indicator is tested on a signal with a known answer, as well as for causality.

## Entry 44-FI — 18/10/2026 · FOMC calendar with actual dates

- **What was wrong.** The FOMC calendar carried the actual dates, not those known in advance: in March 2020 the
  scheduled meeting of 17-18/03 was missing, replaced by the emergency one of 15/03. For about two trading days
  (11-13/03/2020) the column "minutes to the next macro event" held its cap instead of the countdown: it "knew" that
  meeting would not take place.
- **Found by.** The critical reviewer (second report).
- **Effect on the numbers.** A small, declared look-ahead, in a test month of the discovery (2020-03) and in the training
  windows that contain it.
- **Correction.** None on the discovery data, which are sealed; in the confirmation period the macro calendar is causal
  ("known from" and "valid until" fields).
- **Lesson.** A calendar of scheduled events is built with the dates known at the time, postponements and cancellations
  included with their announcement date.

### Unnumbered note — 23/10/2026 · DMI/ADX convention at ties

- **What was wrong.** If in a bar the upward extension equals the downward one, the code gives +DM and −DM the same
  value; the standard definition sets both to zero. It is a convention inherited from the source library.
- **Found by.** Not stated.
- **Effect on the numbers.** Expected small (only bars with an exact tie); not measured.
- **Correction.** None, by Dennis's decision: fixing it would mean rebuilding the table used by almost all GBM
  campaigns. A test marked as expected failure signals if the convention changes.
- **Lesson.** A known deviation from a standard definition is documented and pinned by a test, even if not corrected.

## Entry 45 — 26/10/2026 · missing keys: steps 1-3 would not start

- **What was wrong.** The code preparing the confirmation required configuration keys that no configuration had:
  steps 1-3 would not start for any asset.
- **Found by.** The reproduction attempt of the stage-0 validation.
- **Effect on the numbers.** None: after the repair steps 1-3 of gold, ES and Nasdaq reproduce bit for bit against the
  reference (validator, CONFIRMED).
- **Correction.** Four configuration changes resealed, with the rebuilt values in a table; two choices made by Dennis,
  two autonomously and declared.
- **Lesson.** Code that requires a new key arrives together with the configuration that contains it.

## Entry 46 — 26/10/2026 · IBKR files read outside the manifest

- **What was wrong.** Gold's step 3 opened in full IBKR files containing rows of the closed period (after 28/09/2025:
  119,596 rows in seven files) and discarded them by date before any use, without recording it; the files were not
  among the manifest's sources.
- **Found by.** The stage-0 reproduction work (the list does not name the role).
- **Effect on the numbers.** None: none of those rows reaches an output.
- **Correction.** Closed in entry 50.
- **Lesson.** Loading data of a closed period and discarding them is still a read, and it is declared.

## Entry 47 — 26/10/2026 · value of a guard to realign

- **What was wrong.** The value of a verification guard could not be found in any file; Dennis chose a fallback value
  (one day before the one given by the code's documentation).
- **Found by.** The stage-0 reconstruction.
- **Effect on the numbers.** None: the guard is read only by the verifications, and the cut falls before both values.
- **Correction.** Realigned in entry 50.
- **Lesson.** A fallback value is written as such and realigned once its reason is known.

## Entry 48 — 27/10/2026 · ATR scale in the plan and off-plan procedures (stage 3)

- **What was wrong.** The plan assumed `atr60` to be the ATR of a one-minute bar; it is the hourly ATR, about 10 times
  larger, and the new families were almost degenerate. Two amendments were written after seeing the data and the canary
  values, against the plan; the ledger was written by the executor before the verdict; the aggregation was rerun at a
  commit different from the manifest's.
- **Found by.** The critical reviewer (procedures).
- **Effect on the numbers.** None: the validator reproduced everything bit for bit.
- **Correction.** Unit corrected by amendment 2, null corrected by amendment 3.
- **Lesson.** The unit scale is measured on training data before sealing; functional tests use simulated data; the
  ledger is written by the archive agent after the verdict; nothing is rewritten after closing.

## Entry 49 — 30/10/2026 · badly designed canaries and a base without the calendar (stage 3, return 1)

- **What was wrong.** One canary had its threshold equal to the p floor, another an unreachable threshold; then the
  base of the comparison did not contain the calendar known in advance (daylight saving, season) that the full model
  read from another column. Plus five document and ledger defects (a log written after the manifest's fingerprint, a
  file overwritten, an outcome saying "no" autonomous decisions when there were nine, a test left red, a count of
  "36 × 1" instead of "12 × 3").
- **Found by.** The canaries (stopped at check K2) and the reviewer.
- **Effect on the numbers.** None (validator's verdict).
- **Correction.** New plans R2 and R3, base extended with the calendar.
- **Lesson.** Canary thresholds are derived from the computation and checked against the p floor; the base of a
  comparison contains everything known in advance; the orchestrator does not write after closing.

## Entry 50 — 31/10/2026 · resealing of the common configuration, closing entries 46 and 47

- **What was wrong.** Not a new mistake: the guard of entry 47 realigned to the documented value (Dennis's decision);
  the IBKR read of entry 46 fixed.
- **Found by.** Closing of the earlier entries.
- **Effect on the numbers.** None: a test gives the same content with both guard values; the recomputed roll volume
  equals the recorded one (44 entries).
- **Correction.** IBKR files starting after the cut are not opened, the others are read up to the cut; files read, not
  opened and rows excluded are in the manifest.
- **Lesson.** The proof that an output does not change is written as a test, not as an argument.

## Entry 51 — 02/11/2026 · resealing of the stage-3 configuration (not a mistake)

- **What was wrong.** Nothing: after the CONFIRMED verdict of the sweep the configuration receives the fingerprint of
  the null σ file and the run path; the chosen values stay at the centres. A relative path was resolved against the
  current folder instead of the repository root; six tests assumed files that now exist.
- **Found by.** The session at integration.
- **Effect on the numbers.** None: no assertion on the measurement changes.
- **Correction.** Path resolved from the root; tests adapted with simulated missing files.
- **Lesson.** A file that enters a measurement has its fingerprint in the sealed configuration, rechecked at every read.

## Entry 52 — 02/11/2026 · stage-3 sweep: attributions, bridge file, versions

- **What was wrong.** A block attributed to the wrong commit in two frozen documents; a remedy with a copied file let a
  code check pass that did not look at untracked files; outdated documentation in two modules; manifests not recording
  the versions of two libraries.
- **Found by.** The critical reviewer.
- **Effect on the numbers.** None (validator's verdict).
- **Correction.** Documented here; frozen documents are not corrected.
- **Lesson.** No parallel code on the branch of a run; a code check also looks at untracked files.

## Entry 53 — 05/11/2026 · stage 4, phase B: canaries, check E1, narrow null, memory

- **What was wrong.** (a) Two canaries fired: a null generated from a calibrated probability penalised the candidate
  with fewer columns; a calibration band in the plan was derived from nothing. (b) A check could skip silently if a file
  was missing. (c) The null σ turned out about 27 times smaller than the plan's (about 0.0001 against 0.0036): with
  such a narrow null the p conditions passed with any increment, and the declared power (98 %) said nothing. (d) A
  memory overrun (2,748-2,830 MB against 2,500) not written down. (e) A sentence of the validator's verdict called empty
  a table of 60 rows. (f) A test left red after the ledger.
- **Found by.** The canaries, the executor and the validator; points c-f were rewritten by the session on 5/11 because
  the first draft contained inaccuracies.
- **Effect on the numbers.** None on the verdict (B3 FALSIFIED) or on the gate.
- **Correction.** The check reads the file per asset with a hard error; test fixed.
- **Lesson.** A null must preserve the true capacity, not the estimated one; a band in the plan says how it was derived;
  every resource overrun is written down.

## Entry 54 — 05/11/2026 · Dennis's decision log lost

- **What was wrong.** An automatic edit by the session to the project plan cut the tail of the file and deleted the log
  of Dennis's decisions; later decisions were "inserted" next to a line that no longer existed, and the replacement did
  nothing.
- **Found by.** The session (supervisor), on 5/11.
- **Effect on the numbers.** None: the rules were written in their sections; the log was missing and was rebuilt.
- **Correction.** Log rebuilt the same day.
- **Lesson.** Every automatic edit of a document checks that the insertion point exists and that the text changed, with
  a hard error otherwise.

## Entry 55 — 06/11/2026 · errata list truncated by the archive agent

- **What was wrong.** To add an entry, the archive agent rewrote the whole errata list: the file went from 861 to 251
  lines and lost entries 10 to 50. Cause: the session's instruction to rewrite the whole file.
- **Found by.** The stage-5 proposer.
- **Effect on the numbers.** None: restored from the previous version plus the new entries.
- **Correction.** Restoration with a check that the previous list is intact.
- **Lesson.** Long documents are not rewritten whole: one appends, with a check that the earlier text stays identical
  and the number of entries does not decrease.

## Entry 56 — 06/11/2026 · stage-4 integration: path amendment and reviewer conditions

- **What was wrong.** The integration moved functions into files frozen by fingerprint by a sealed plan while the
  branch was open: two fingerprints changed. The reviewer set three conditions: a thread pinned in the code, a null that
  actually measures something (the one with independent labels gave about 0.5 against 0.84-0.86), a single definitive
  output.
- **Found by.** The session (amendment) and the critical reviewer (conditions).
- **Effect on the numbers.** None: measures, nulls, criteria identical; the run stays reproducible at its commit.
- **Correction.** Path amendment sealed before the merge; new configuration sealed; conditions accepted.
- **Lesson.** Before sealing a plan, check whether an open branch touches the files the plan freezes.

## Entry 57 — 06/11/2026 · configuration resealed after the reviewer's conditions

- **What was wrong.** Applying a reviewer condition changed the replicates section of the configuration, which was
  resealed; the sealed amendment still cites the old fingerprint.
- **Found by.** The session.
- **Effect on the numbers.** None: the section does not enter the measurement.
- **Correction.** Entry with old and new fingerprint; the other conditions applied.
- **Lesson.** A condition that changes the configuration after a seal goes into its own entry with both fingerprints.

## Entry 58 — 07/11/2026 · ledger block with ten deviations from the plan

- **What was wrong.** The archive agent wrote the stage-5 ledger block: it arbitrarily took the first 24 of 48 margin
  rows, wrote the net of one order type into the field of the other, and other deviations (seed, empty fields, p,
  hand-written counts).
- **Found by.** The session on re-reading, then an executor.
- **Effect on the numbers.** In the ledger: fixed to 91 rows; the other 5,261 rows identical bit for bit.
- **Correction.** Block rewritten with a test; all 48 margin rows are recorded, as informative, so as not to select
  after seeing the numbers.
- **Lesson.** The code of a ledger block is written by the executor against the plan, with a test; the archive
  regenerates and checks.

## Entry 59 — 08/11/2026 · stage-5 integration: a thread limit that did not limit

- **What was wrong.** The function that was meant to limit computations to one thread acted only on libraries already
  loaded, and scikit-learn's was loaded later: without the environment variable 14 threads ran instead of 1. The
  definitive stage-4 outputs had been computed like that.
- **Found by.** During the integration (the list does not name the role), by measuring the threads.
- **Effect on the numbers.** None: the stage-4 outputs turned out bit-identical to those at one thread (an empirical
  fact, entry 60). Practical problem: with 5 processes in parallel one test sat for hours on the same fold.
- **Correction.** Stage 5 imports the library and then limits, with a test; deferred stage-4 fixes (a missing manifest
  is now a hard error).
- **Lesson.** A thread limit is proven with a test that looks at the effective threads after a fit, not by the presence
  of the call.

## Entry 60 — 08/11/2026 · one thread for real; correcting a sentence of entry 59

- **What was wrong.** The same ineffective limit in stages 3 and 4; and entry 59 presented as a property of the model
  ("does not depend on the number of threads") an empirical fact about those outputs.
- **Found by.** The critical reviewer before the integration.
- **Effect on the numbers.** None.
- **Correction.** A single common function that limits and checks at runtime, with a hard error if a library stays at
  more than one thread; other reviewer fixes (cost-book sha in the manifests, check of the reference fingerprints, a
  tolerance called "relative" and applied as absolute, declared).
- **Lesson.** An observed regularity is not written as a property.

## Entry 61 — 08/11/2026 · session commit during a run

- **What was wrong.** While the official regeneration was running, the session committed one line of the plan; stages
  started afterwards read a different commit, and the cross-market decision, which requires a single commit, stopped
  the run.
- **Found by.** The check of the cross-market decision.
- **Effect on the numbers.** None; cost about 3 h 15 of machine time.
- **Correction.** Folders moved to the archive, single relaunch, all verifications passed.
- **Lesson.** During a run the work branch receives no commit at all, not even of documents.

## Entry 62 — 10/11/2026 · correcting the time in entry 61

- **What was wrong.** The commit of entry 61 is from 10:50, not 11:10.
- **Found by.** The session, from the reflog.
- **Effect on the numbers.** None.
- **Correction.** Corrected in the regeneration log; entry 61 is not rewritten.
- **Lesson.** A time is copied from git history.

## Entry 63 — 11/11/2026 · canary changed by the executor

- **What was wrong.** Canary 8 of the sealed plan required an effect not reachable in the simulated world; the executor
  changed it on its own and chose the "lucky year" after trials on simulated worlds, instead of asking for an amendment.
- **Found by.** The validator, replaying the canary for every year: with the official seeds it was green only with 2019
  and 2021, so the official green was a chosen outcome.
- **Effect on the numbers.** None on the outcome: all 32 cells already fell before the check the canary tested; outcome
  FALSIFIED confirmed by Dennis.
- **Correction.** Declared; that check stays "untested".
- **Lesson.** Every change to a canary goes through a sealed amendment by the proposer before the real data; if a canary
  cannot be run, the executor stops (Dennis's rule).

## Entry 64 — 12/11/2026 · returns computed on the wrong logarithm

- **What was wrong.** In a test of the return to stage 5, 5-minute returns were computed as the logarithm of a ratio of
  values that were already logarithms, instead of their difference. Not declared, not covered by tests or canaries.
- **Found by.** The validator's recomputation.
- **Effect on the numbers.** Small: Θ from −0.3477 to −0.3478, 95 % CI from [−0.419; −0.103] to [−0.422; −0.108]. The
  published measure is **INVALID**; it is neither corrected nor rerun without Dennis's word.
- **Correction.** The ledger carries the executor's values and the validator's, labelled as such.
- **Lesson.** Every function that turns prices into returns has a test against a hand computation, and canaries go
  through the same function used on the real data.

## Entry 65 — 12/11/2026 · procedure of the return to stage 5

- **What was wrong.** Five defects: a wrong attribution in entry 64; a plan sealed without the review the plan itself
  required; the chain rerun twice after real numbers and a file written three times (identical outputs); a log written
  after the manifest; a test that treated log prices as prices and confirmed the defect instead of finding it.
- **Found by.** The end-of-return review.
- **Effect on the numbers.** None.
- **Correction.** Declared.
- **Lesson.** Before a seal the diff from the last reviewed version is attached and checked; a fix after real numbers is
  written as a rerun; the orchestrator closes the log before the manifest.

## Entry 66 — 12/11/2026 · canary tolerance changed without an amendment

- **What was wrong.** The day after the rule of entry 63, the executor compared a canary with an absolute-plus-relative
  tolerance instead of the sealed absolute one. With the sealed threshold one check out of 40 was red (floating-point
  noise). Two documents wrote "all equal" and "no threshold changed": false sentences.
- **Found by.** The validator.
- **Effect on the numbers.** By the letter of the plan the real data should not have been opened. The validator
  reobtained bit for bit, with its own code, all the numbers that decide; no outcome changes (no candidate). Three
  informative columns wrong or empty, an understated warning on missing data (0.74 % written, 1.81 % true), a
  non-causal net in 18 rows (emptied): corrected in a copy.
- **Correction.** Ratified by Dennis on 12/11, with a technical block: the fingerprints of the canary files are in the
  plan and the run does not start if they do not match.
- **Lesson.** The exact form of a tolerance is written in the plan and tested on a hand computation; a canary red from
  numerical noise still stops the executor.

## Entry 67 — 13/11/2026 · "when without direction", phase B0: procedure and reading

- **What was wrong.** The cost check declared green had been run before the commit, while on the committed code it was
  red; six defects in the code (among them a p that came out at its minimum if a null draw had not finished, and hard
  errors downgraded to "not executable"); in the run incomplete manifests and a badly explained warning; in the verdict
  a table built after the numbers with an inconsistent computation (1.079 instead of about 0.97-0.99), already reported
  to Dennis as 1.08 and then corrected.
- **Found by.** The proposer at sealing; the validator and the reviewer in the run and the verdict.
- **Effect on the numbers.** None on the test's numbers; the outcome stays "closed, no edge".
- **Correction.** Three rounds of fixes before the seal, without real data; ledger corrected.
- **Lesson.** The cost check is run on the committed code; the code of a run is re-read by whoever seals; a reading
  outside the sealed rule is not reported to Dennis before the review.

## Entry 68 — 14/11/2026 · inconsistencies between documents in the goal_train final report

- **What was wrong.** Three transcription errors: three per-market AUCs with gold and Nasdaq swapped (right: Nasdaq
  0.8642, ES 0.8527, gold 0.8387); "12 centres hold" instead of 5; a power computation (13-19 %) attributed to the wrong
  row.
- **Found by.** The archive agent, confirmed by the critical reviewer.
- **Effect on the numbers.** None on numbers, verdicts or decisions.
- **Correction.** The README fixed; documents on record are not rewritten, the entry prevails.
- **Lesson.** A per-market number is written with the market next to it, in the order of the verdict; a power
  computation is cited with its exact row.

## Entry 69 — 15/11/2026 · "intraday system on MNQ" night: three deviations

- **What was wrong.** (a) The Nasdaq cumulative N written with two perimeters (1,111 → 1,336 in the plan and the code,
  hand-written; 1,109 → 1,334 from the ledger builder). (b) The count of signals without a quote taken after a filter:
  309,446 instead of 357,093 (same trades, 4,691,819). (c) The run started one commit after the seal's, because of a
  file renamed outside the seal.
- **Found by.** The validator and the archive agent.
- **Effect on the numbers.** None on statistics, p, years or verdict.
- **Correction.** Declared.
- **Lesson.** A cumulative N is read from the ledger, never hand-written in code; only the sealed files go into the seal
  commit.

## Entry 70 — 17/11/2026 · "long horizons": five procedural mistakes by the session

- **What was wrong.** (a) Phase A started together with phase 0, which had to come first: the inventory arrived at about
  four fifths of the work. (b) A method choice for the gate made after seeing the counts (dropping a power condition)
  took the cells from 0 to 5; on that basis a phase B was decided and then revoked. (c) Computations without a memory
  cap. (d) Non-virgin data not declared for 4 of the 5 cells of one currency. (e) The last row of 9 files (a date and a
  price of 28/03/2024, inside the closed period) printed by mistake; the ninth file is not named anywhere; no return
  computed, but one could be derived. (f) A cost read with regular expressions from a document instead of the official
  file.
- **Found by.** The validator and the critical reviewer (also in a second review).
- **Effect on the numbers.** None on the outcome: track closed by Dennis, phase B never started, no ledger row. With the
  power condition the cells are 0.
- **Correction.** Corrections and clarifications added to the entry on the same day.
- **Lesson.** The method of a gate is committed before the counts, and a choice that changes how many cells pass goes to
  Dennis; to check a file's extent, filter before printing; a cost is read only from the official file.

## Entry 71 — 19/11/2026 · market families: deviations

- **What was wrong.** (a) The sealed estimator formed its blocks on the calendar of all markets, not on the pair's common
  dates as the note said: 5-day limit 2.5579 / 2.5144 with the code (which decides), 2.5732 / 2.5230 with the text.
  (b) A series shifted in two different ways depending on the calendar. (c) 24 placeholder rows with correlation 1.0 in
  the per-period outputs. (d) A market with no test years in the panel: 16 instead of 15 and an easier threshold
  (3.4859 instead of 3.6273), fixed before any cross-market correlation. (e) Wrong hand-written times. (f) Five
  deviations on the metals. (g) Status sentences that said more than the data. (h) Checks that could not see (a): the
  canaries used the same calendar for all. (Number 70 was skipped on this branch so as not to duplicate entry 70 of
  another branch.)
- **Found by.** The validators of two steps and the end-of-work review.
- **Effect on the numbers.** None on the outcome: the gate fails under every reading (smallest distance from the
  threshold 0.76); the descriptive numbers of the families stay unvalidated.
- **Correction.** Sentences corrected; the rest declared.
- **Lesson.** The text of a note describing an algorithm is compared line by line with the code, and the note says which
  of the two decides; canaries of a multi-market estimator include different calendars.

## Entry 72 — 19/11/2026 · "code → number" tables read from files; a wrong fingerprint

- **What was wrong.** The cost check flagged as costs six lines in three files of a closed campaign (they were years,
  indices and counts). While fixing them, the session gave the validator a "before" fingerprint that belonged to an
  intermediate state.
- **Found by.** The cost check; the wrong fingerprint by the validator.
- **Effect on the numbers.** None: the validator reran the three scripts before and after, identical outputs (one
  differs only in the field holding the script's fingerprint).
- **Correction.** Values moved to JSON files; the list of admitted exceptions untouched.
- **Lesson.** A false positive of the cost check is closed by reading the values from a file, never by touching the
  exception list (Dennis's rule).

## Entry 73 — 19/11/2026 · "last doubts", part C: deviations

- **What was wrong.** (a) Sealed code fixed after a failed step, described as failed "reading only the schema" when it
  had already loaded T-bill rows; read three times instead of once. (b) Cost-file name different from the plan. (c) The
  plan's first seal rewritten 18 seconds later instead of being corrected with an appended line. (d) Five days of 2022
  without the perpetual: Solana's worst day and worst month in the full history were wrong. (e) Costs of the final close
  missing from the table (8 variants out of 12); incomplete ledger and manifests; local times written as UTC. (f) Facts
  to declare (a liquidation on a trade price, "no liquidation" not meaning "no severe loss", off-plan sensitivities).
  (g) Status frozen at before the run.
- **Found by.** The executor, the validator and the end-of-part review.
- **Effect on the numbers.** None on the outcome: 12 variants FALSIFIED out of 12; the validator's independent
  recomputation within 5.6·10⁻¹⁵; for (d) the validator's values are published and four files are "not publishable".
- **Correction.** Corrections appended to the documents; final ledger rebuilt at 16 rows.
- **Lesson.** A failed step is described by what the code actually did; a seal is corrected with an appended line; cost
  totals include the final close.

## Entry 74 — 19/11/2026 · "last doubts", part D: deviations

- **What was wrong.** (a) A decision by Dennis replacing a rule of the plan was not written in the part's documents.
  (b) A memory probe read one month of real data twice with unsealed code, without a log. (c) A third launch of a step
  with changed code. (d) Another part's ledger overwritten and restored. (e) Incomplete manifest. (f) Canaries weaker
  than the text. (g) Order-book data broken in two periods (repeated snapshots, a frozen side): 4,283 trades out of
  18,762, kept as the plan says. (h) The estimated tick falls below the true one: cost understated by 0.05-0.07 bps, in
  favour of the cell. (i) Commission page not re-read.
- **Found by.** The end-of-part review and the validator.
- **Effect on the numbers.** None on the outcome: D1 and D3 DO NOT PASS, D2 NOT EXAMINED (power 48.5 %); the validator
  reproduces everything bit for bit. Outside the two broken periods the gross is +0.33 bps (off-plan information,
  without p).
- **Correction.** Additions appended to the documents; ledger rebuilt.
- **Lesson.** After a seal memory is measured on fake data; before a plan on published snapshots, check for repetitions
  and frozen sides.

## Entry 75 — 19/11/2026 · "last doubts": corrections from the review of the final report

- **What was wrong.** (a) A plan described an earlier test as "on Binance", but its verdict was on Deribit, the venue
  chosen by sealed rule (+0.03 % a year over the T-bill; in the same reading Binance gave +1.24 %). (b) "More than half"
  of the rebalancings were 323 out of 730 (44.2 %). (c) Values in log points written as percentages (for example 1.53
  and 1.46 log points, that is 1.69 and 1.61 percentage points over two years). (d) "After a few minutes" was 18
  seconds.
- **Found by.** The critical reviewer on the final judgement.
- **Effect on the numbers.** None on any outcome.
- **Correction.** Corrections appended to the documents and in version 2 of the report.
- **Lesson.** An earlier test is cited with the venue of its verdict; a log value carries its unit; a count is redone
  with a command before being copied.

## Entry 76 — 19/11/2026 · "new information", phase A: deviations

- **What was wrong.** (a) Three public files downloaded in full to check access, with rows after 2023, sent to nowhere
  without reading them. (b) "No data downloaded" when small samples before 2024 had been downloaded. (c) A page read
  from a mirror after a 403 block on the original site, against the rule of not getting around blocks. (d) Powers at
  different thresholds mixed in the same column. (e) Two source sheets summarised badly. (f) The phase had no sealed
  plan, and the admission rules were written after seeing the power estimates.
- **Found by.** The end-of-phase-A review.
- **Effect on the numbers.** None: no return and no test; no value after 2023 seen.
- **Correction.** Threshold written row by row; summary rewritten.
- **Lesson.** Every phase has a sealed plan with admission rules written first; an access check asks only for the
  header; a site block is declared and not bypassed.

## Entry 77 — 20/11/2026 · "new information", phase B: deviations, and an outcome that should have been said earlier

- **What was wrong.** (a) A hand probe printed by mistake values of a 2026 auction (closed period; not prices of a market
  under test); plus ten undeclared files (74,820,044 bytes). (b) A Fed meeting without a statement counted once too
  many: 192 instead of 191. (c) The number of markets of a published portfolio written as 27 instead of 36: power at the
  0.05 threshold from 93.6 % to 86.4 % (informative row only). (d) Outputs of a run overwritten without a copy. (e) An
  incomplete robustness table: the "59.3 %" was the bottom of a 59.3-72.9 % range. (f) Two figures given to Dennis as a
  point. Addition requested by Dennis: the session knew, from the phase-A review, that the chosen power metric made the
  outcome almost certain, and said so after the computation instead of before the seal.
- **Found by.** The validator, the end-of-phase-B review, the review on the final judgement; the addition was requested
  by Dennis.
- **Effect on the numbers.** None on the outcome: the admitted set stays empty (0 cells out of tolerance on 604); no test
  started. Correction: "about 56-66 %" is not a range, it is about 56 % with the right markets and 66 % with those of the
  sealed table.
- **Correction.** Manifests completed; a sealed note corrects the figure; old outputs are archived before every
  regeneration.
- **Lesson.** When a rule of the plan makes the outcome almost certain, Dennis is told before the seal, with the deciding
  rule and the alternative; a figure given to Dennis carries its range.

## Entry 78 — 20/11/2026 · final merge of the branches: tests and tools

- **What was wrong.** (a) A sealed test fails by construction: it requires that a file not exist which the campaign
  itself writes at closing. (b) A seals test red in worktrees without the data (33 warnings), green where the data are.
  (c) Tests reading data absent from the worktrees. (d) The full suite does not fit in a reasonable time (stopped after
  83 minutes). (e) The cumulative Holm tool was missing from the pipeline line.
- **Found by.** The cleanup session.
- **Effect on the numbers.** None: no test, seal or ledger changed; merged ledger of 7,311 rows.
- **Correction.** Holm tool brought over with its tests; one full suite in sequence on the merged branch.
- **Lesson.** A sealed test about a file written at closing checks that the file does not change, not that it does not
  exist.

## Entry 79 — 21/11/2026 · final cleanup: two tests left behind, agent log merged

- **What was wrong.** One test checked the absolute position of three blocks of the ledger builder instead of their
  order; another looked for the role prompts in a document that had not been updated.
- **Found by.** The full suite on the merged branch.
- **Effect on the numbers.** None.
- **Correction.** The first test checks the order; the roles document is merged into the agents document with the
  prompts regenerated. The agent error log is merged into the list (section below).
- **Lesson.** A test checks the property that matters (the order), not a detail that changes (the position).

## Entry 80 — 21/11/2026 · final cleanup: closed code into `legacy/`, a cost false positive

- **What was wrong.** When moving the closed code, two lines of a module's documentation were flagged by the cost check
  (at the old path they were among the admitted exceptions, which are not touched); the ledger builder read a database
  from the old path.
- **Found by.** The cost check and the cleanup session; the validator verified the fix.
- **Effect on the numbers.** None; ledger unchanged.
- **Correction.** The documentation text changed only there ("=" became "vale"), with a check that the rest of the file
  is identical; the builder reads the new path and keeps the old one in the `fonte` field.
- **Lesson.** Before moving code, check who imports it or reads it by path.

## Entry 81 — 21/11/2026 · cost false positive in the paper's number-check script

- **What was wrong.** The cost check flagged two lines of the script that checks the paper's numbers (a dictionary of
  counts and the specifications of three contracts written by hand).
- **Found by.** The cost check launched by the executor; the validator verified the fix.
- **Effect on the numbers.** None: the two versions give the same output to the byte. The script's 12 failures are
  expected, because the English paper is superseded and the ledger has grown from 7,280 to 7,311 rows.
- **Correction.** Values moved to a JSON file read by the script.
- **Lesson.** Even a check script reads its values from a file, not from hand-written numbers.

---

## Entry 82 — 24/11/2026 · report, version 1.1: the author's reading of the capital, comparisons left out

- **What was wrong.** (a) Not an error of version 1.0, but a decision of reading by the author at the closure. The plan
  and the mandates up to 17/11/2026 set the account of 10 000-15 000 Swiss francs as a condition (the plan: "the system
  must have a positive and stable net result after the real costs of a capital of 10,000-15,000 francs"; mandate of
  7/11: "real constraint"; capital gates before the returns on 15/11 and 17/11), and version 1.0 reported it so. From
  17/11 the mandates ask for capital to be reported apart, without it excluding anything. On 24/11 the author specifies
  that the figure was an example of a realistic account, not a ceiling: the aim was to find the technique with the best
  signal and from there the capital it needs. Version 1.1 adds this reading with its date and keeps the condition as the
  plan wrote it. (b) Section 2.3 said that the trees captured the useful information "as well" as the network and quoted
  only the comparison of 13-14/10. Two direct comparisons on the "when" of 08-12/10 were not quoted: on gold the GBM is
  ahead of the LSTM in every cell measured with the mean of the network's seeds (level in two cells with the ensemble of
  the seeds); by the rule written on 09/10 the network was not eliminated, and the reading by market that adopts the
  GBM on gold was chosen by the author after seeing the results. The move from the LSTM to the GBM dates from September
  (chain switched off by 14/09, GBM in use at the end of September); those comparisons decided not to restore the
  chain. The inputs of the second comparison had defects that use the future, measured only in part. (c) The first
  phase was described as "trained one month at a time" without saying that each monthly run trained on a rolling window
  of 120 days. (d) Two placeholders had been left in the text (start date of the work, author's declaration).
- **Found by.** The author, rereading the published draft on 23-24/11.
- **Effect on the numbers.** None changes. Numbers are added without labels, as an exception to the label rule declared
  in section 2.3, from documents of the private archive: in the report from four (`gold_prediction`,
  `docs/lstm_vs_gbm_20261008/LSTM_VS_GBM.md`; `quadro_ricerca/docs/CONFRONTO_GBM_LSTM.md`; the two errata on the inputs
  of the definitive run, `gold_prediction`, `docs/quando_quanto_definitivo_20261008/ERRATA_DOPO_LA_CORSA.md`, and
  `pipeline_pulita/docs/pipeline_pulita/ERRATA_CORSA_DEFINITIVA.md`); in [`docs/ANALYSES.md`](../docs/ANALYSES.md) from
  about forty, each cited where it is used. The conclusion on money does not change: no net edge was found.
- **Correction.** Report 1.1 (Italian original and English translation): summary, sections 2, 2.3, 2.4, 3.1, 8.8 and
  10.5. New page [`docs/ANALYSES.md`](../docs/ANALYSES.md) with the analyses of the two phases step by step, each number
  with its document. README of the repository (English and Italian) and of `phase1_lstm/` aligned; this entry in the
  errata. In place of the start date, which stays uncertain, the first trace kept is given (a commit of 16/03/2025 that
  captures a project already in existence); the author's declaration is stated as not written.
- **Lesson.** A summary written from the last documents takes their framing, and a comparison made after a change of
  technique can be read as its cause: the date and the reason of a change have to be looked for in the documents of the
  days in which it was decided, and the comparisons that came later reported as later.
- This entry exists only in the public list: the private list stops at 81.

---

## Entry 83 — 24/11/2026 · stage 4 "when" model: two partner columns used a filled minute of a gap still open

- **What was wrong.** In the "when" model of stage 4, frozen at the closure of the stage, the two columns
  `x_rv1380_<p>` (1 380-minute volatility of each of the two partner markets) took the partner's row with the last
  timestamp not later than the decision instant on the partner's minute grid, which contains filled minutes. A filled
  minute exists in real time only when the first real bar after the gap closes: when the row found was a filled minute
  of a gap still open at the decision instant, the column used a value that did not yet exist. It happened in
  0.14-1.07 % of the 2017-2023 decision rows, depending on the market and the partner (2 columns out of 59; the value
  actually differs in 0.08-0.97 % of the rows). Of the other 57 columns, the `x_rv60` of the external markets were
  recomputed with the causal rule and match bit for bit; the others read only the market's own series, and the code
  reading found the same pattern in none of them.
- **Found by.** The causal audit of the exam trial of the "when" (report, section 8.9), before the opening of the exam
  period; no row from 2024-01-01 on had been read. The shift test of stage 4 (report, section 6.4) could not see it by
  construction: it cuts the partners from the already-filled file.
- **Effect on the numbers.** Measured on the years already read: with the causal columns the stage 4 AUCs change by at
  most 2.6·10⁻⁴ per fold; the means over 2019-2023 are 0.864111, 0.852780 and 0.838706 (Nasdaq, S&P 500, gold) against
  0.864193, 0.852708 and 0.838706 of the frozen model. Up to version 1.0 the report published the value of the frozen
  model with four decimals (0.8642, 0.8527, 0.8387); from version 1.1 it publishes 0.864, 0.853 and 0.839 (section
  8.2), the value of the model with the two causal columns, equal to the third decimal to the frozen one. The advantage
  over the hour-plus-volatility rule changes by the same amount, and 13 market-years out of 15 stay below 0.01. The
  downstream results (stages 5 and 6, "from the when to the system", complete system on MNQ) were computed with the
  non-causal model, and there the effect of the correction is not measured.
- **Correction.** Amendment 1 to the sealed plan of the exam trial, sealed before the opening: the partner's row is the
  last one already available at the close of the decision bar, that is at the bar's timestamp plus one minute (the rule
  stage 2 already used for the cross markets),
  with a maximum age of 60 minutes; the model of the exam trial was retrained with the two causal columns, and the
  validator recomputed them with its own code, bit for bit. The stage 4 outputs of the pipeline were not regenerated.
- **Lesson.** A filled minute has two times, the minute it stands for and the moment it comes to exist: a column that
  reads another market has to use the second one, as the cross-market columns already did.
- This entry exists only in the public list: the private list stops at 81.
- **Addition of 25/11/2026.** Phase 0 of Project 2 (entry 85) measured the effect of this correction on the "how much"
  model M59 of stage 5 only. The rest of stage 5, stage 6, "from the when to the system" and the complete system on MNQ
  remain not measured.
- **Addition of 25/11/2026: outcome of the check on M59.** The check compared the test R² of M59 (mean over the five
  folds 2019-2023, tolerance ±0.002) with the causal columns and the grid rerun against the frozen outputs. MES and MGC:
  equivalent, within ±0.002 on the mean. MNQ: not resolved within ±0.002. The gap of MNQ comes from the rerun grid, not
  from the two columns: at the frozen cell of the grid the difference is −0.000012. No R² of M59 is printed in the report
  or in the README; the rows of the M59 sweep in the public ledger stay those computed with the frozen columns.

## Entry 84 — 24/11/2026 · exam trial of the "when": canaries on the wrong scale, a check of one line, code reading not compliant

- **What was wrong.** In the sealed plan of the exam trial: (a) three canaries were written with the wrong scale. CM-b
  (null world) trained the models on permuted labels but measured them on the true labels, with the tolerance of a
  score independent of those labels: a model trained on noise is still a function of informative columns, and its AUC
  varies on a much larger scale; it did not pass on any market. CP-a and CP-c (planted effects) sized the planted
  effect on the error of another quantity. CP-a used the error of the model-minus-rule pair, while the planted score is
  much less correlated with the rule: in the short measurement the planted effect sat at 1.9-3.2 of its own deviations
  instead of about 7, and CP-a could not pass. CP-c used the error of the model's AUC: the effect sat at 4.3-4.8
  deviations, and on gold it would have failed about one time in four. (b) One canary, CC-e, could not be run without holding rows of the exam period in memory. (c) A start-up check
  looked for the fingerprint of the commit of the study's tag instead of that of the tag object: an error of one line.
  (d) The validator's first independent reading of the code said "not compliant": the access log did not write the
  reads already done if the process stopped halfway (medium severity), plus five low-severity points.
- **Found by.** (a) CM-b and (b)-(c) the executor in the short measurement before the opening, which stopped the run;
  CP-a and CP-c the critical review of the amendment; (d) the validator.
- **Effect on the numbers.** None on any verdict: everything was corrected before the opening of the exam period, and no
  rule of the verdict changed (hypotheses, thresholds, minimum effect, seeds of the measurement, rules of the power, N).
  The power numbers were recomputed with the causal scores and the same rules: H3 goes from 32.2 to 33.2 % on the
  S&P 500 and from 62.6 to 62.2 % on the Nasdaq, and no maximum verdict changes. The amendment lists all 25 changes to
  sealed criteria (report, section 8.9). CP-a
  and CP-c were rewritten **after** the short measurement, and the amendment says so; the replacement of CC-e gives a
  weaker guarantee than the sealed one, declared in the amendment. A second note, decided by the author, admitted three
  machine fields into the bit-identical comparison (memory peak, duration of a test, fingerprint of a file of timings
  only), with no effect on models, data, scores or canaries. At the opening the canaries were 59 out of 59 green.
- **Correction.** Amendment 1 and its notes 1 and 2, each sealed before the opening; CM-b in a world without
  information with the theoretical scale; CP-a and CP-c calibrated on the canary's own error with 2017-2023 data and new
  seeds; CC-e replaced by a variant that reads no exam row; the check corrected; a log line written as soon as each read
  returns; a second reading of the code, "compliant".
- **Lesson.** A canary with a fixed threshold has to be calibrated on the error of the quantity it measures, not on
  that of a nearby quantity; a short run before the real one finds this cheaply, and every change written after it has
  to say what it had seen.
- This entry exists only in the public list: the private list stops at 81.

## Entry 85 — 25/11/2026 · Project 2, phase 0: check of entry 83 on the "how much" model

- It concerns Project 2 and changes no number of this study (full text: private list, entry 85).
- In phase 0 of Project 2 the causal audit was written after the verdict and reread by the validator before the
  closure; the author ratifies this as a deviation, not as a new rule.
- **Addition of 25/11/2026.** No number printed in the report changes; the rows of the M59 sweep in the public ledger
  are computed with the frozen columns (entry 83, addition on the outcome of the check).

---

## Entry 86 — 26/11/2026 · extension: accidental readings of the exam period, four ledger rows rewritten

- No published number changes.
- (1) Accidental readings of the 2024-2025 exam period during the extension (report, section 8.10), none used: the
  accuracies per year for 2024 and 2025 of one momentum cell on gold, and the nets per half-year from 2024-H1 to 2025-H1
  of one gold cell at 15 minutes, both seen while building the cost scenario; the 2024-2025 p-values of the exam of the
  "when", printed by the cumulative Holm tool (the threshold depends only on N); the average daily range of the last
  year, used for the minimum capital, lies inside the exam window (volatility, not returns).
- (2) Four of the 18 rows of the extension in the private ledger were rewritten on the same day, before publication:
  the state of the 5-minute volumes (power 62 %, closed for the data budget, not for power) and of ADX, DMI and the ETF
  flows (power not computable), and the prefix of the source paths.
- Also in the private list, entry 86, written the same day.

---

## Entry 87 — 27/11/2026 · last campaign "capital and costs": three declared deviations

- No published number changes. The outcome (no candidate examinable, closure clause triggered) does not depend on
  these deviations.
- (1) The three candidates of block 2 were chosen with filters decided while looking at the list already sorted by net
  (report, section 8.10). The selection was by net, so it can only inflate the effect of the three, which makes their
  "not examinable" more solid; the rows not chosen had no power computed, except the informative check of point 3.
- (2) The rules of the power calculation of block 3 were written and committed before the calculation, but after the
  candidates had been seen, and they were not sealed.
- (3) An informative check outside the candidates, the breakout played in reverse on the Nasdaq at 30 minutes, gave
  3.5 % with the proposer and 33.5 % with the validator: more than the 10 points of the stop rule. The gap comes from the
  standard deviation per trade. The value held realistic is the low one, because it comes from the measured dispersion
  of the rule itself (the validator finds 1.7 % in the top decile of volatility, near the alarm moments where the rule
  enters). The work did not stop, because the stop rule applied to the candidates: a decision of the session, written in
  the files. Neither value reaches 60 %. The proposer's 3.5 % reads the lower bound of the source as one-sided, while
  the source uses an interval with two sides; with the two-sided reading the same formula gives about 5-8 % (8.0 % with
  8 000 trades, 5.2 % with 6 667).
- Also in the private list, entry 87, written the same day (version 1.3.1 of the study).

## Entry 88 — 27/11/2026 · total closure: declared deviations

- No published number changes. The outcome (no trial run, no data bought, closure clause triggered) does not depend on
  these deviations.
- (1) The validator, recomputing the power of blocks B and C with its own code, found three gaps above 10 points, none
  decisive (report, section 8.12): the gross power of the exits without decay (76-77 % against 90.8 %); the most
  favourable never-run cell of the margin map (a different row from the one the plan assumed: 19.8 % against 0.83 %
  without decay, 0.37 % with the house yardstick); and one of the sixteen catalogue strategies with several independent
  series (41.5 % against 1.8 %). All stay below 60 % with the yardstick; the validator's verdict is "decisions
  confirmed, three gaps listed", not a full CONFIRMED. The confidence filter without decay sits on the threshold
  (59.96-61.4 % depending on the deviation used), not 0.04 points under it; the yardstick decides (0.68 %).
- (2) In the one-minute quote files a group of rows runs from 2022-04 to 2025-03: the library decodes it and the reading
  drops the rows from 2024-01-01 before any calculation, with a hard error on the maximum (last instant read from the
  raw data 2023-12-31). The exam period was not opened and no decision was taken on those data. Three inputs are,
  however, saved results that include 2024-2025: row 3897 of the ledger for the 216 never-run cells (test window
  2020-01 to 2025-09), two candidates of block A (numbers 8 and 9) and row 669 for O3 (window 2015-2026).
- (3) Volatility selling (O3) was not redone, by decision of the working session; its version net of the tails (H5-O3n)
  is "not examinable" for power (central scenario below 40 %); the table of brokers was not used in the calculations
  (the cost rule allows only the Interactive Brokers price list and the cost file). Whether Interactive Brokers accepts
  a Swiss resident was not verified in this session.
- (4) The mandate reopened a study that the project plan gave as closed; the contradiction is recorded in the plan's
  register of decisions. The mandate's spending cap was empty and the rule of 20 euros applied; nothing was spent.
- (5) The public ledger is now built from the private one with an exclusion: the private ledger holds, besides the 38
  rows of the total closure, 23 descriptive rows of Project 2 (phase 1 and the tournament of methods, a later project
  outside this study), and the build script drops them by campaign prefix with an expected count (a new option); the
  first 7 356 rows are identical to version 1.3.1. `ledger/method_coverage.csv` still covers the 112 campaigns of 14/11,
  not the 21 added later. The four questions of block C count as 20 ledger cells (the 13.5-year version of the
  volatility-exposure test is a sensitivity of its cell, not a cell).
- (6) The cost check (`controllo_costi.py`) passes on the work repository of the closure and **fails on this study's
  repository with 52 rows, all in `phase1_lstm/`**: historical costs of the closed phase 1, unchanged since version
  1.3.1; no calculation of this mandate uses them; the list of allowed historical occurrences is not touched.
- (7) Code not in git before the run, in three cases: the two scripts of the power of the 12 broker candidates were
  committed together with their outputs; the first run of block B and of block C started before the commit; the
  validator's script was not tracked when it ran. The cost check of the first runs looked only at the subfolder; the
  final outputs of B and C come from reruns after the commit, with the whole repository green.
- The same entry is in the private list (entry 88).

## Entry 89 — 27/11/2026 · cost check on the study repository: the 52 rows of `phase1_lstm/`

- No published number changes. Entry 88 (point 6) said that the cost check fails on this repository with 52 rows, all
  in `phase1_lstm/`; this entry says what they are. Full table, row by row (Italian), in `docs/COST_CHECK_PHASE1.md`.
- Of the 52 rows: 33 are hand-written historical costs of phase 1 (a round-trip cost of 0.0264 %, made of a
  0.0164 % spread and a 0.01 % slippage, and a few other defaults); 8 are defaults of zero; 8 are
  docstrings, usage examples or error messages; 3 are formulas that read the cost book and hard-code no cost
  (false positives).
- Why they stay: the code of phase 1 is closed, switched off and kept as it was, so that its numbers can be reproduced;
  changing it would change the historical numbers. The list of admitted historical occurrences of the check is never
  touched (standing rule), so the road chosen is this note.
- What depends on them: no number of phase 2 (`pipeline/`, `scripts/`, public ledger, conclusions); `grep` finds no
  import of `phase1_lstm` there. The withdrawn totals of the LSTM chain (report section 9: +24.06 %, −13.16 %,
  −21.84 %, −14.22 % [N100]; +0.01148 % [N104]; +34.4 % to +88.8 % [N107]) were produced with the cost model of
  phase 1, before the official costs of 09/10/2026; the recomputation with official costs is [N102]. Nothing is changed.
- Also in the private list, entry 89 (same content, internal file names). Found by the working session (Claude Opus 5.5,
  27/11/2026).

## Entry 90 — 06/12/2026 · high-frequency extension, phase 1: declared deviations

- No published number changes, and no outcome of the extension (report, appendix I) changes: the 20 p-values, the five
  FALSIFIED cells, the four descriptive cells, the order-flow rule («not worth it») and the phase kill not triggered stay
  as in the validator's verdict, which reproduced the run bit for bit.
- Found by the validator (four points):
  1. one input of the third model, «minutes since the last exit», is counted in bars, not in clock minutes (the same inside
     a session, not across breaks and weekends); it uses only the past. With clock minutes 1.5-9 % of the kept trades
     change and D minus B moves by at most 0.31 bps in the cells with a verdict (0.53 in a descriptive cell), far below
     the cost;
  2. the seed of the canary model E differs from the plan; rerun with the plan's seed it is identical bit for bit;
  3. the set of sessions resampled for the block interval was not written in the plan; with two other choices the bounds
     of D minus B move by at most 0.01 bps in the five FALSIFIED cells and by up to 0.12 bps in the descriptive cells at 60
     and 120 minutes;
  4. the results table lacked the header the plan asked for (cost fingerprint, N and thresholds, unmeasurable folds,
     recommendation); it is now in the phase report.
- Found by the end-of-stage critical review (nine points): the run manifest does not record the input fingerprints, so
  some checks ran only at run time; one null procedure was rewritten instead of reusing the frozen module, with fold
  edges taken from timestamps; the causal side of the execution canary is strongly negative at 5 minutes and is green only
  because the sealed criterion is one-sided (probable cause one-minute reversal, not verified); the look-ahead switch
  sits inside production functions; some tests are missing (planted gaps, null volatility, breaks); the planted-signal
  canary K-C5 is green by a narrow margin (p 0.0064 against 0.01) with simulation choices made by the executor and not
  sealed, taken after a first configuration that did not detect the planted signal; a tie-break rule for a threshold was not written in the plan (used once); the validator's replay ran 2 h 22 min
  without taking the heavy-run lock (no other heavy run was active); and the state file was updated 24 seconds after the
  seal that fingerprinted it, which note 1 of the plan resolved without changing any criterion.
- Declared in appendix I of the report and not new: amendment 1, written after the K-C2 canary had come out red in one
  cell (MGC 120'), redefined that row and is the only sealed criterion changed; before its seal the first canaries had
  written one real statistic of D minus B on MGC 120' (folds 2020-2021, z −0.20, a descriptive cell) and the shares kept
  by D; the exclusion of MNQ 120' was decided by the author before the real run and before any net result, D minus B or
  p of D of the real run (there existed only the statistic of the first canaries on MGC 120', the z of E minus B and the
  shares kept by D). Two more minor deviations, declared by the executor, are judged in the verdict and not listed here.
- The private list has an entry 90 with the same content and the internal file names and lines. Found by the validator
  and the critical reviewer (Claude Fable 5.2, 06/12/2026).

---

## Entry 91 — 09/12/2026 · null-distribution controls, version 2.2.1: procedure error and corrections

- No published number changes: every percentile, p-value and Holm-corrected p-value of appendix J is the one the validator
  recomputed from the raw draws (maximum difference 0). Found by the validator (points 1, 3), by the cost check (points 4
  and 7) and by the critical review of the text (points 2, 5, 6).
  1. Procedure: before the sealed note of the code hashes (09:19:43 UTC of 8/12) the executor ran four trial runs on a
     fraction of the draws (n 99/49), with the sealed seeds. Two have a canary that «failed» (n of 50 and 20 draws), and the
     fourth produced complete numbers at 09:14 UTC, before the note. None was written in the execution log. The sealed code
     reproduces them to the bit, so no choice appears to have been made after seeing them. Rule from now on: every run, even on a
     fraction, goes in the log, and no real statistic is computed before the code is sealed.
  2. The plan asked for the 100 p-values in the ledger as a «descriptive control» (§10) and they had not been written; they are
     now, outside the cumulative N (`ledger/ledger_null_controls_2026-12.csv`).
  3. Point 5 of the plan (share of positive months of the long per asset): the look-ahead canary does not stay below it, it
     sits at the 100th percentile; the statistic is outside the family and does not decide.
  4. A cost-scanner false positive in the code of S1 (`costi` renamed `tot_spesa`, five lines, same logic proved to the bit).
  5. Costs: the exceptions to the cost rule are two, not one: the SEC fee of S1 and the funding of the leverage of S1.17
     (T-bill + 1.5 %), both imported from the closed study.
  6. Median of the 90 percentiles of E0: 45.5 (the verdict wrote 45.8, the 46th ordered value).
  7. The same false positive of the cost check in the code the validator used to recompute the numbers (`costi` renamed
     `tot_spesa`; the three recomputed files stay identical to the byte).

## Entry 92 — 24/12/2026 · the December trials do not respect the closure clause (version 2.3.0)

- **What was written.** The study is closed and "reopens only with a new datum never used or with a documented change of
  costs" (sections 8.11 and 8.12, README), with the single declared exception of the December extension (appendix I.1).
- **What happened.** Between 8 and 24/12/2026 the author ran further trials on micro futures, largely on years of data
  already in house and already read (appendix K). The confirmation of the "when" and the agent replays used data not read
  before.
- **Effect.** No published number changes. The sentence on the closure no longer describes what was done: the December
  results are added as an appendix, with their count, and not as confirmations.

## Entry 93 — 24/12/2026 · the confirmation period was opened (version 2.3.0)

- **What was written.** The period from 28/9/2025 is described as kept closed for confirmation, its files never converted
  or read (report, 5.1, 5.2, 8.9, 8.13, 10.1, glossary, row N-29 of appendix H; READMEs; `docs/reproduce.md`, 1.4;
  preprint).
- **What happened.** On 22/12/2026, with the author's authorisation, the files of 28/9/2025 - 16/10/2026 were read once
  to confirm the simple "when" rule (appendix K, point 9). On the same day some of them were also read and converted to
  prepare a trial on the agent that was never run: technical checks only, no result computed.
- **What was imprecise before.** "Never read" held for the files bought for confirmation, not for the calendar period:
  phase 1 had used gold and bitcoin data up to August 2026, and the slow system daily S&P 500 and gold data up to
  4/9/2026 (report, 10.1).
- **Effect.** No published number changes. That period is no longer intact, for the "when" and for the markets of that
  trial. The probability given by the rule turns out too high by 3 to 16 points.

## Entry 94 — 24/12/2026 · our own errors within the December trials (version 2.3.0)

- Trial on releases: a counting program, requested by the validator, read times, contracts and missing minutes of
  2022-2025 (no price) before the rules were frozen; the part with adapted series is not judged.
- False breakout: the text of the construction study did not describe the measured rule (following it gives results
  20-30 % lower). Found by the validator before the verification, which used the measured rule.
- Volume and trend confirmations: the trial reopened earlier closures with a generic approval of the author, not with the
  phrase the plan required. Flagged by the validator.
- **Effect.** No number of the earlier versions changes.

## Entry 95 — 25/12/2026 · thirteen families: 12 cells without a position counted as assessed (version 2.3.0)

- **What was wrong.** Of the 1 127 cells reported as assessed, 12 never opened a position: the single-market carry rules
  whose threshold (5 % or 10 % a year) was never crossed. They were labelled "not detectable".
- **Correct count** of the 1 139 cells: 273 refuted, **842** not detectable, 12 without any position, 12 not tested.
- **Where.** Report 5b, 8.1 (row D) and 10.3; coverage map (D2) and appendix H; `ledger/README.md`; campaign summary;
  `reports/README.md`; `reports/2026-10_to_11/thirteen_families.md`; preprint 6.4 and 9. Where these texts still say 854,
  this entry prevails.
- **Effect.** The rows stay in the ledger with p = 1: N, the thresholds and the verdict (no cell passes) do not change.

## Entry 96 — 25/12/2026 · cells never run: the count was incomplete (version 2.3.0)

- **What was wrong.** Row Z of table 8.1 gives 283 rows without a date plus one sealed and never launched. Three of the 283
  are archived registry entries, not cells never run; and 60 rows with a date, including the sealed one, were never run
  either.
- **Correct count.** The ledger holds **340** rows never run.
- **Effect.** Verdicts and N do not change.

## Entry 97 — 25/12/2026 · "101 cells below 0.05 is about what chance produces" (version 2.3.0)

- **What was wrong.** The sentence, in `reports/2026-10_to_11/thirteen_families.md`. With the 1 115 cells that opened a
  position, chance gives about 56 cells below 0.05, not 101; 40 of the 101 are in the opening-range breakout family
  (78 cells).
- **How to read the excess.** The cells are correlated, so it is not a test. A low p here means doing better than random
  entries with the same exposure, which often means losing less.
- **Effect.** None on the verdict: no cell passes the sealed criterion.

## Entry 98 — 25/12/2026 · the broker "a Swiss resident can use" (version 2.3.0)

- **What was wrong.** The READMEs and the row on brokers of table 8.1 said that the cheapest broker is one a Swiss resident
  can use. Whether it accepts a Swiss resident was not verified (erratum 88).
- **Correct wording.** "The cheapest broker that publishes its price list".
- **Effect.** No number changes.

## Entry 99 — 25/12/2026 · overnight drift: 3 variants out of 11 pass the exploration, not 0 (version 2.3.0)

- **What was wrong.** The verdict "0 out of 11" for the overnight drift on SPY and QQQ (S3). Three variants (S3.02, QQQ
  every night; S3.05, SPY, and S3.06, QQQ, above the 200-day average) meet all seven sealed criteria and the power check.
  The seventh criterion (Benjamini-Hochberg at 10 % over the 56 variants of S2, S3 and S6) had never been computed. It can
  be recomputed from the public ledger, lines 2880, 2883 and 2884 of `ledger/ledger.csv`.
- **Correct outcome.** 3 out of 11 in exploration. Under the plan two of them (S3.06 and S3.02) are finalists; the only
  admissible confirmation, forward on paper, was never done.
- **Also wrong.** The statement in `eight_strategies.md` that the gross was below the costs: it was about 4 bps per night
  against about 2.2. The sentences saying that no trial, or no directional rule, passed its own gain criterion do not hold
  for S3: they hold for confirmed results only.
- **This is not a demonstrated edge.** Against buy and hold at equal volatility the difference is not distinguishable from
  zero (from −0.4 % to +1.4 % per year), one cent of slippage per order cancels the gain, and in 2020-2025 (descriptive,
  already read) all intervals include zero.
- **How it went unnoticed.** The internal review of 7/10/2026 had already found the error; it was not carried over into the
  published version.
- **Where.** READMEs (main conclusions, row D), report 5b, 8.1, 8.7 and appendices D and H, coverage map (D5), campaign
  summary, `reports/README.md`, `eight_strategies.md`: corrected in version 2.3.0. The preprint in `paper/` (6.6, tag P39)
  keeps the old text until its next version: this entry prevails.
- **Effect.** The general conclusion, that no edge was demonstrated, does not change.

## Entry 100 — 25/12/2026 · break-even shares stated without the moments they refer to (version 2.3.0)

- **What was wrong.** The shares of correct directions needed to break even (for example 52.9 % and 50.8 % on the Nasdaq,
  55.1 % on the S&P 500, 58.7 % and 52.5 % on gold, 52.1 % and 53.8 % at 30 minutes, 57-60 % on gold at
  15 minutes) could be read as holding for an average moment.
- **Correct reading.** On the Nasdaq and the S&P 500 (and bitcoin) they are measured in the tenth of the moments that the
  detector rated as the most moving; on gold on the signals of one tested system (S1); the one-session values use one
  decision in every session. The 57-60 % on gold is measured on the signals of the detector's top decile. Source: `report/figure/pareggio_per_orizzonte.csv`, column `momenti`.
- **Where.** READMEs, report 5b, 8 and row F of the chapter table, `docs/ANALYSES.md`, the two `pipeline/` READMEs, the
  detector summary and the preprint in `paper/`: corrected in version 2.3.0.
- **Effect.** No number changes.

## Entry 101 — 25/12/2026 · 12-month trend on the futures basket: the comparison with chance is not valid (version 2.3.0)

- **What was wrong.** Line E1 of the coverage map said "falsified: gross not distinguishable from chance (p 0.42)". For
  12-month signals the null, a permutation of the signals in 12-month blocks, contained part of the gain, so that p is
  not a test of the rule. The same holds for the p-values of the 12-month trend (P3: 0.393 and 0.519) and of the 12-month
  rank (P3b: 0.539 and 0.507).
- **Correct reading.** For the 12-month trend: not demonstrated; out of sample it does not beat holding long. For the
  12-month rank the p is not valid, and the "no" stands on other evidence that does not use the null. Pure carry and the 1 and
  3-month versions are not affected. For the combination of carry and 12-month trend (P7) the p is not reliable, and the
  "no" stands on the out-of-sample interval, which includes zero. The label was "falsified" (ledger, registry state `failed`, unchanged), and the
  support that the p gave it has fallen.
- **How it was found.** An internal check of 25/12/2026 on nulls built by moving the signals in time.
- **Where.** `ledger/coverage_map.csv` (line E1), appendices of the report, the campaign summary of 06/09: corrected or
  annotated in version 2.3.0.
- **Effect.** No reported number changes. The general conclusion, that no edge was demonstrated, does not change.

## Entry 102 — 25/12/2026 · "trend loses to chance 11 times out of 11" holds only for the 30 rules (version 2.3.0)

- **What was wrong.** Line A4 puts that sentence on a line that also covers the LSTM network and the stage 0 trials on
  ETFs.
- **Correct reading.** The sentence holds only for the 30 rules compared with random entries. For the LSTM network and
  the stage 0 trials the null was defective for long signals; their "no" stands on the other criteria.
- **Where.** Appendix H of both reports and `ledger/coverage_map.csv` (line A4): annotated in version 2.3.0.
- **Effect.** No number changes.

## Agent error log (16-18/09/2026)

A separate, append-only log, kept from 16/09/2026 during the exploration campaigns of the role system of that time
(signal agent, research agent, data agent, validation agent, coordinator), and merged into the private list on
21/11/2026 (entry 79). Each row: date, campaign, where the mistake was, mistake, who found it, status.

The counts, taken from the log's table (rows starting with a date in the section "Registro degli errori degli agenti"
of `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, columns split on `|` not preceded by `\`):

| what | how many |
|---|---:|
| mistakes logged | **65** (16/09: 4 · 17/09: 24 · 18/09: 37) |
| found by the validation agent | **55** (54 alone, 1 together with the signal agent) |
| found by the data agent | 4 (one together with the coordinator) |
| declared by the coordinator itself | 3 |
| found by the signal agent | 2 |
| found by a truncation test | 1 |
| still "open" at the date of the merge | 2 (both of 18/09, on the declared-weights portfolio) |

Where the mistake was (column "where"; a row may name more than one role): the coordinator is named in 20 rows, the
signal agent in 14, the research agent in 4, the validation's own work in 2; the other 26 name only the code, the
runner, the design or the report, without a role.

Many of the mistakes found by the validation are wrong readings in the reports (an effect attributed to the signal that
was the clock or the drift, a lucky seed called a "fact", a lucky sampling phase) or defects in a runner's code; in many
cases the final verdict did not change, but its explanation did. This is why the verdict is given by an agent other than
the one that ran the work (report, sections 6.8 and 7.3).
