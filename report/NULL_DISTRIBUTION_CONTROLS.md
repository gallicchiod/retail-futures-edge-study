# Appendix J. Descriptive controls against a null distribution (8/12/2026)

> Added in version 2.2.1, released with 2.3.0. There are four sources, all in the private archive (the worktree `controlli_nullo`
> of `pipeline_pulita`, branch `ricerca/controlli-nullo-20261208`, folder `research/controlli_nullo_20261208/`):
> - the sealed plan `PIANO_CONTROLLI_NULLO_2.2.1.md` (sha256 `38470ae952ec17ed28c0e63be89842c7f7aede6c6ec3ff1f7d3601273e20101a`,
>   seal in commit `964459f3`);
> - the outputs `uscite/results.json` (sha256 `433a7846b92055167e9e550740945149fb94be2bad1267f1bda5a95ee6707f4f`) and
>   `uscite/RAPPORTO_NUMERI.md` (sha256 `b93d5cd1239bca9b19cb8dfeb5cde3150b539482dde02850967e557bbaa4be7c`), commit `dcefc3a9`;
> - the verdict of the `validator` (`VERDICT_CONTROLLI_NULLO.md`, Opus 5.5, 8/12/2026), commit `9de81c2f`, which recomputed
>   every percentile, p-value and Holm-corrected p-value from the raw draws with its own code and found a maximum difference
>   of 0;
> - the mandate of 6/12/2026 («every comparison against a random distribution, not against a single portfolio»).
>
> The numbers below are copied from the verdict and from `RAPPORTO_NUMERI.md`. As in the rest of the report, no cost in
> basis points and no net result per cell of the closed strategies is republished; the net Sharpe ratios, the drawdowns and
> the shares of positive months of the strategies on the tracts are, as the report does for the certified system
> (section 8.3). The Italian original is `CONTROLLI_NULLO.md`; this is its translation.

## J.1 What this appendix is, and what it is not

It is a **descriptive control**. The study judged three comparisons against a single reference: the volatility-managed ETF
portfolios of the slow system against fixed weights (S1: S1.17 and S1.03; section 8.1 row K, appendix D and
`reports/2026-10_to_11/eight_strategies.md`), the certified long per underlying (ES and GC, section 8.3) and the long/short
model against always-long (E0, 0 cells out of 90 in `reports/2026-06_to_09/2026-09-30_e0_long_short_vs_always_long.md`).
A comparison with one reference may depend on the luck of that reference. S1 is placed here inside two null distributions
(random fixed portfolios, random strategies); the long per asset inside random exposure (on one asset the fixed portfolios
degenerate into a constant exposure, shown but outside the family); E0 inside random sides.

- **The published verdicts do not change.** S1 had a sealed exploration plan; the long per asset and E0 had neither a sealed
  plan nor a verdict of a validator. Nothing here becomes a «pass», a falsification or an «edge». The conclusions of
  section 13 hold.
- **No row is «better than chance».** The sealed label asks for a Holm-corrected p below 0.05 and, for the null of random
  strategies (C), a median turnover ratio ρ inside [0.9; 1.1]. One row passes Holm (S1.03·C·Sharpe, Holm p 0.008) but its
  null is not equal in turnover (ρ 0.891): by the sealed rule it is not «better than chance». No other row passes.
- Every period used was already read by the original trial. Part of the tracts lies in 2024-2025, the period that the report
  calls the exam period for the intraday lines: LA from 2024-01 to 2025-08 (inside the certified window) and E0 up to
  2025-09-27 (the saved predictions cover it); S1 ends in 2019. Nothing is confirmatory, and no confirmation or exam
  data was opened.
- The plan was written by someone who knew the published results; for that reason no parameter of the plan comes from a
  number of those results.
- The check is outside the research mandates: no entry in the registry, no global Benjamini-Hochberg correction, no
  budget of research p-values. The 100 p-values are in the ledger as rows marked «controllo descrittivo, fuori
  dall'N cumulato» (plan §10): the column `p_value` is empty and they do not enter the cumulative N of section 6.5 (J.6).
- **The author's methodological note of 8/12/2026, 22:02** (three outcomes — above chance, not distinguishable given the
  power, below chance —, the uncertainty interval, independent bets, neighbourhood test) **arrived after the plan, the run and the verdict. It is NOT applied to these
  controls**: applying it would change the reading after seeing the results. It is in the list of the author's decisions.

## J.2 What was compared

| null | what it keeps | what it changes | question |
|---|---|---|---|
| F, random fixed portfolios (999 draws; S1) | universe, costs, monthly rebalancing dates, volatility level | the weights, which are fixed | did the comparison with the fixed weights depend on which fixed weights? |
| C, random strategies (999 draws) | S1 and LA: decision dates, costs and a target turnover per decision (reached in LA, not in S1, where the median ratio falls outside the band, J.4); S1.03: also the number of positions | the level chosen at each decision | does the rule manage better than random changes of the same size? |
| E0, random sides (3 999 draws) | the saved predictions' periods, the number of short periods and of side changes, the costs | which periods are short | do the predictions put the short periods better than chance? |

Statistics: net Sharpe (excess over cash for S1) and maximum drawdown for S1; net Sharpe for long per asset (LA); mean net
per period for E0. The percentile is `100·(#{y<x}+0.5·#{y=x})/n`, the p-value `(1+#{y>x}+0.5·#{y=x})/(n+1)`, the
correction Holm inside the campaign (S1 m = 8, LA m = 2, E0 m = 90). The number of draws keeps rank 1 of Holm reachable
(`n + 1 > 40·m`).

- **S1.** S1.17: 60/40 SPY/IEF with exposure `min(1.5; 8 %/σ of the previous month)`; S1.03: 1/σ weights on 8 ETFs at a
  portfolio volatility of 12 %, cap 1.0; both rebalanced monthly. The statistics cover **2007-02-01 to 2019-12-31**, 155
  decisions: the exploration window of the original study (the confirmation is «forward paper only»). The rows are read from
  2006-02-06, only as warm-up.
- **LA (long per asset), ES and GC.** The rule of the certificate (`e = min(1.5; 0.10/σ60)`, monthly decision, two-bar
  shift). The tract is **2010-06 to 2025-08** (rows read up to 2025-09-26, statistics on whole months to 2025-08-31, 180
  decisions for each of ES and GC). It was cut before the confirmation period of the futures (from 28/09/2025) as a
  precaution; the certified window reaches 2026-05-29.
- **E0.** The 90 cells of the original comparison (btc, eth, MGC × 1 day, 3 days, 1 week × ten combinations of source and
  target of saved predictions); only the saved predictions are read, nothing is trained. Six gold cells read T1
  predictions and are an estimate, not a measurement, already in the published report. The last outcome is dated 2025-09-27.

Canaries of the complete run, verified before the outputs were written: a strategy with information from the future
finishes at the 100th percentile (S1: in the null F and in C; LA: in C; E0: in all 90 cells); a random strategy finishes on
average inside the declared band (44-56 for S1 and LA; 48-52 for each asset of E0); parity of the adapters with the original
numbers (the validator's differences: S1.17 to the bit, S1.03 within 1.7e-15; LA against `prod.long_asset.backtest.simulate`
on the same truncated data within 7e-18; E0 90 cells out of 90 after rounding to 3 decimals; the executor's own
differences are 0.0). Earlier trial runs on a fraction of the draws, before the sealed note of the code hashes, are
declared in J.5 point 7.

## J.3 Where each strategy falls

Percentile in the null; p; p corrected with Holm in the campaign's family.

| campaign | null | statistic | percentile | p | p Holm | reading |
|---|---|---|---|---|---|---|
| S1.17 | F fixed portfolios (equal volatility) | Sharpe | 71.67 | 0.284 | 0.852 | not distinguishable from chance |
| S1.17 | F | drawdown | 78.98 | 0.211 | 0.844 | not distinguishable from chance |
| S1.17 | C random strategies | Sharpe | 93.09 | 0.070 | 0.420 | null not equal in turnover (median ρ 0.848 < 0.9): the row is not read |
| S1.17 | C | drawdown | 96.80 | 0.033 | 0.231 | same: null not equal in turnover |
| S1.03 | F | Sharpe | 89.89 | 0.102 | 0.510 | not distinguishable from chance |
| S1.03 | F | drawdown | 55.36 | 0.447 | 0.852 | not distinguishable from chance |
| S1.03 | C | Sharpe | 100.00 | 0.001 | 0.008 | passes Holm, but null not equal in turnover (median ρ 0.891 < 0.9): by the sealed §3.4 it is **not** «better than chance»; the row is not read |
| S1.03 | C | drawdown | 59.66 | 0.404 | 0.852 | same: null not equal in turnover |
| LA-ES | C random exposure, same turnover (ρ 0.995, in band) | Sharpe | 33.93 | 0.661 | 0.672 | not distinguishable from chance |
| LA-ES | F constant exposure (degenerate, outside the family) | Sharpe | 0.00 | | | descriptive: it equals the comparison with exposure 1, it does not decide |
| LA-GC | C (ρ 1.021, in band) | Sharpe | 66.47 | 0.336 | 0.672 | not distinguishable from chance |
| LA-GC | F constant exposure (degenerate, outside the family) | Sharpe | 100.00 | | | descriptive, it does not decide |
| E0 | random sides, 90 cells (n = 3 999) | mean net per period | from 0.55 to 99.80 (median 45.5) | min 0.00225 (cell 35) | min 0.2025 | 0 of 90 above chance: all not distinguishable from chance |
| E0 | standardized maximum over the 90 cells (outside the family) | max z | 87.05 | 0.130 (descr.) | | descriptive, it does not decide |
| E0 | fixed portfolios | | | | | not applicable on one asset (plan §5); always-long and always-short are in `results.json` |

Values of the strategies on the tract (net Sharpe in excess of cash for S1, net Sharpe for LA): S1.17 0.818511 and maximum
drawdown −0.17447; S1.03 0.666034 and −0.200075; LA-ES 0.676856; LA-GC 0.381922.

The band of the turnover (sealed §3.4: median ratio of the null's turnover to the strategy's inside [0.9; 1.1]):

| null | median ρ | q05 | q95 | in band |
|---|---|---|---|---|
| S1.17 C | 0.8478 | 0.7511 | 0.9543 | no |
| S1.03 C | 0.8908 | 0.8274 | 0.9632 | no |
| LA ES C | 0.9948 | 0.9620 | 1.0273 | yes |
| LA GC C | 1.0208 | 0.9790 | 1.0616 | yes |

## J.4 Readings

- **S1.** Against the fixed portfolios the comparison published with a single reference does not distinguish S1.17 or S1.03
  from that null (percentiles 55.36 to 89.89, every Holm p above 0.5). In particular the Sharpe difference of S1.03 against
  its own ETFs at fixed weights, published as significant (+0.21, interval [+0.02; +0.43], `eight_strategies.md`), falls at
  the 89.89th percentile of the null F (p 0.102, Holm 0.510): the single reference sits near the median of that null, so
  the published «significant» does not carry over to the distribution. The published numbers do not change. **The null of
  random strategies is not read for S1**: the median turnover of the draws is outside the band [0.9; 1.1] (0.848 and 0.891),
  so the draws do not have the same turnover as the strategy; as the plan (§7) asks for such rows, only the turnover ratio is
  read. The study's reading of S1 stands: «an orderly way of staying invested, not an edge over the market».
- **Long per asset.** On the tract 2010-06 to 2025-08 the sizing is not distinguishable from a random sizing of the same size
  (percentiles 33.93 for ES and 66.47 for GC, Holm p 0.672 for both). The certified criterion, which concerns the whole
  window and not the timing, does not change; the reading of section 8.3 stands: market exposure with sizing, not an
  advantage over the market. **The tract stops before the confirmation period, and the parity with the 140 leaves of the
  certificate was not verified**: the certificate holds only aggregates of the whole window and recomputing it would read
  beyond the cut. What is verified is the parity with the production simulator on the same truncated data.
- **E0.** In none of the 90 cells do the saved predictions put the short periods better than chance (smallest Holm p 0.2025,
  cell 35). This is coherent with the published verdict, which is another question: a high percentile would not have said
  that the long/short beats always-long (it does so in no cell), and E0 had neither a plan of its own nor a verdict of the
  `validator`; this control does not turn it into a test.
- **«Below chance» is not a reading that is available.** The sealed rule is one-sided («better than chance»), and the plan
  requires every other outcome to be written as «not distinguishable from chance with this null». The low percentiles (for
  example cell 28 of E0, 0.55) are descriptive and are not reported as a finding. The note of 8/12 22:02 would allow a third
  outcome; it was not applied (J.1).
- A strategy with a positive P&L that does not beat its own null is a «profitable strategy», never a «demonstrated edge».

## J.5 Limits and corrections

1. **S1 · random strategies.** The null is not equal in turnover (J.3, J.4); the rows are shown, not read.
2. **LA · tract.** 2010-06 to 2025-08, cut before the confirmation period. It says something on the certificate only for that
   tract. Extending it to 2026-05-29 is a question left to the author.
3. **Two exceptions on costs.** All costs come from `COSTI_IBKR.json` (sha256
   `31e1fc0fe6bdcdfff176e8dd733136c9b9ca41058d30e525ee6adcf77a4b2167`), read with `costi_ibkr.py` (sha256
   `8b5c0f7892777ac2c996c90f14f943fa6bbb3b90a4d4999a97a1e394107b979d`), with two exceptions, both items of the closed study,
   imported and identical in the strategy and in every null path, only so that the parity with the closed study holds: the
   SEC fee of S1 (`otto_s1.SEC_FEE` = 2.06e-05) and the funding of the leverage of S1.17 (T-bill + 1.5 %), for which
   `COSTI_IBKR.json` has no entry. The first was declared before the run; the second was found by the critical review of
   9/12 (erratum 91). The ETF commission is `ETF_US_IBKR_PRO_FIXED` (0.005 USD per share, minimum 1 USD, maximum 1 % of the
   value). The cost check (`controllo_costi.py`) was run again by the validator: exit 0 on four folders, which belong to two
   git repositories (the check on `controlli_nullo` was made before the validator renamed an accumulator in its own recompute
   code, point 9; after the rename it passes again, verified on 9/12).
4. **Note of the `validator` on point 5 of the plan (share of positive months of LA).** The plan said that the canary with
   the future could not exceed the share of positive months, so that the statistic «cannot be better than chance». It is
   not so: the canary sits at the 100th percentile (the active periods do not coincide with calendar months). The statistic
   stays outside the family and does not decide; the statement of the plan is corrected here. Descriptive: on the cut tract
   the share is 67.21 % for ES (percentile 71.07 in the null C) and 49.18 % for GC (percentile 11.61), below 50: 90 positive
   months out of 183 (three of the 183, in 2010, have no position); on the 180 months with a position it is exactly 50.0 %. The
   certified criterion concerns the whole window (where gold sits exactly at 50.0 %, section 8.3) and does not change.
5. **Sensitivity of the null C (note N6 of the validator).** A first generator of the validator with a symmetric sign, not
   faithful to the declared algorithm, gave LA-ES 48.5 instead of 33.9 and S1.17 C drawdown 89.7 instead of 96.8; its first
   regeneration was outside the tolerance (LA-ES +14.6 against 6.0; S1.17 C drawdown −7.1 against 2.2). The generator written
   from the declared algorithm agrees within tolerance (−3.7 and +0.5), but for LA-ES a Kolmogorov-Smirnov test between the Sharpe
   distributions of the two generators gives p 0.0083. The percentile of LA-ES depends on the dynamics of the random null, but in both versions the
   label is «not distinguishable from chance».
6. **E0 · cell 3 regenerated** with the validator's seeds: difference of 3.68 points against a tolerance of 3.14, sampling
   noise between two independent draws (the exact reproduction with the plan's seeds gives 90 of 90 identical to the bit);
   the label of the cell is the same.
7. **Trial runs before the seal of the code (erratum 91).** Before the sealed note of the code hashes (09:19:43 UTC) the
   executor ran four trial runs on a fraction of the draws (n 99/49) with the sealed seeds, in its own temporary folder.
   Two of them have a canary that «failed» (run 2: 50 canary draws; run 4: 20), noise of a small n; **run 4 produced
   complete numbers at 09:14 UTC, before the note**. None is in the execution log. The sealed code reproduces them to the bit
   (run 2: canaries, parity and `BLOCKED.md` identical; run 4: raw draws, canaries, parity and `results.json` without the
   timings), so no choice appears to have been made after seeing them; the fact remains that real numbers existed before the
   code was sealed.
8. The location of code and outputs differs from the one in the plan (worktree `controlli_nullo`, not the folder of
   `pipeline_pulita`); the scope of the plan (code outside this repository, in a repository that passes the cost check) is
   respected.
9. **Cost-scanner false positive in the validator's recompute code.** The validator renamed the accumulator `costi` to
   `tot_spesa` in `validator/recompute.py` (rule of 19/11: the code changes, the list of exceptions does not), sha256 of the
   file from `a5215e41…` to `e1da91a5…`. The three recomputed files stay identical to the byte (sha256 `bb34f0b7…`,
   `61a6699a…`, `4b320bd2…`) and `recompute_log.txt` is the new run (commit `a52a0e3f`; the same commit corrects the median of
   E0 in the verdict, 45.8 to 45.5). Erratum 91, point 7.

## J.6 Order of events, ledger and errata

- **Order of events (UTC, 8/12/2026).** Seal 08:51:19; four trial runs on a fraction of the draws (the fourth with complete
  numbers at 09:14, J.5 point 7); note of the code hashes and code (commit `0d01733b`) 09:19:43; first start 09:19:51,
  stopped by the cost check K4 at 09:19:55 before reading any data; rename of an accumulator (`costi` to `tot_spesa`, a false
  positive of the cost scanner; five lines, same logic, proved to the bit) and new note (commit `7ec5430d`) 09:20:44; the
  only complete run `cn-2.2.1` 09:20:49 to 09:28:46. Outputs in commit `dcefc3a9`; verdict in `9de81c2f`.
- **Verdict on the procedure: CONFIRMED** (the procedure of the descriptive control, not a research hypothesis;
  `mancante_per_CONFIRMED` empty). Executor: Sonnet 5.5, medium effort; validator: Opus 5.5. The consumption of the run
  was not measured (the plan asks for it). The certification stays with the author.
- **Ledger.** The 100 p-values are written in the private ledger as 100 rows, campaigns «Controlli nullo 2.2.1 · S1», «· long
  per asset» and «· E0» (S1 8, LA 2, E0 90), variant «controllo descrittivo, fuori dall'N cumulato», empty `p_value`
  (percentile, p and Holm p are in `metrics`): they do not enter the cumulative N of section 6.5 or the counts of appendix E.
  Their public copy is the separate file `ledger/ledger_null_controls_2026-12.csv` (sha256
  `20b83bfcc8b4b014321beddcce4e9b096c9742fab6389f5edc608e3ad0106efc`), with the same header and the same redaction as
  `ledger/ledger.csv` (the E0 observed values, which are nets in bps, are removed); `ledger/ledger.csv` and
  `ledger/ledger_hf_extension_2026-12.csv` do not change. The coverage map does not change (112 lines).
- **Errata.** Entry 91 (`errata/ERRATA.md`): the trial runs before the seal, the 100 ledger rows (point 2), the two exceptions on
  costs, the median of E0 (point 6, 45.5), the rename in the validator's recompute code and the corrections to the plan. No published number changes. `paper/paper.md` is not touched and `paper/number_check.py` does not
  cover this appendix, whose numbers are checked by hand against the sources above.
