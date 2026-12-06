# Appendix I. The high-frequency extension (December 2026)

> Added in version 2.2.0. There are two sources, both in the private archive `pipeline_pulita/research/estensione_hf/`:
> - the verdict of the `validator` (`VERDICT_F1.md`, Claude Fable 5.2, 6/12/2026), which recomputed the measurement and
>   reproduced it bit for bit;
> - the phase report at revision 2 (`RAPPORTO_F1.md`), after the end-of-stage critical review. The AUCs, the share kept by
>   E and the Databento price list come from here.
>
> As in the rest of the report (sections 5.3, 5.4 and 5b), costs in basis points and net results appear only as an order
> of magnitude or as a sign, because together with the fee schedule they would give the vendor's spread. Published are
> the differences between two variants on the same sessions, the counts, the powers and the p-values; in the public ledger
> the p-values of the test «D net > 0» have one decimal, because with more digits they would give back the net. Unit: basis points
> (bps) per trade. The Italian original is `ESTENSIONE_ALTA_FREQUENZA.md`; this is its translation.

## I.1 Why the study was reopened

The study closed on 27/11/2026 (section 8.12) with a sealed clause: it reopens only with new data or a documented change
in costs (section 8.11). On 2/12/2026 the author reopened it in a limited way with neither condition met. The third model
uses data already in hand. **The reopening is therefore an exception to the clause**, decided by the author after the
closure, and is to be read as such. It covered two things never tried:
- a third model that learns from the results of the single trades of the complete strategy which trades to take (a final
  filter);
- the order flow (trades with the aggressor side) as an extra input.

Everything else stayed closed. The ledger remains one. The cumulative correction counts the earlier trials recorded on the
same underlying, with the limits written in I.6.

## I.2 Plan

- Sealed plan `F1_PIANO.md` (sha256 `ee22091d…bb75`, 2026-12-05T21:04:46Z).
  - Note 1 was sealed before any number and changes no criterion.
  - Amendment 1 was written after the look-ahead canary K-C2 had come out red in one cell (MGC 120', z 2.8 against 3). It
    redefined that row, because the first execution did not follow the sealed text. The new definition is more severe on
    the causal side but wider in one point: it uses all years instead of 2022 alone, and with it MGC 120' goes from red
    (z 2.84) to green (z 7.88). It is the only sealed criterion that changed.
  - Before the amendment was sealed, the first canaries had already written one real statistic of D minus B on MGC 120'
    (folds 2020-2021, z −0.20; a descriptive cell) and the shares of trades kept by D. No real run had started.
- Markets: MNQ (data NQ) and MGC (data GC). MES only as a descriptive variant A.
- Horizons: 5, 15, 30, 60 and 120 minutes.
- Development years: yearly folds 2019-2023 (for D on MNQ: 2020-2023). The 2024-2025 exam period stayed closed and was not
  read: the last instant read is 29/12/2023.
- Variants, on the same horizons and years:
  - A: a simple rule without trees;
  - B: the two GBMs without filter (the complete strategy);
  - C: the simple filter;
  - D: the two GBMs with the third model (the candidate);
  - E: the canary, the third model on shuffled labels.
- Execution: entry at the open of the bar after the decision, exit at the close after h minutes, one position at a time.
  Costs from the official IBKR price list and the measured quotes. A round trip costs less than 1 bps on MNQ, about 1 on
  MES and about 2 on MGC.
- Family of 20 p-values: 2 markets × 5 horizons × {D minus B, D net > 0}.
- Power computed before the data (`P0_POTENZA.json`).
  - Five cells admit a verdict on D minus B: MNQ 5' (power 100 %), MGC 5', 15', 30' (100 %) and MGC 60' (80.2 %).
  - Only descriptive: MNQ 15' (53.2 %), 30' (2.6 %), 60' (0.2 %), 120' (0.0 %) and MGC 120' (7.7 %).
  - For MNQ the power that decides is that of 2020-2023, the years in which D is measured. The choice was made after the
    power was computed and before the seal. It is the more severe one: MNQ 15' falls from 79.6 % to 53.2 % and becomes
    descriptive.
- Declared before the seal: «D net > 0» has power equal to α by construction, because the gross of B is about zero. So
  phase 1 cannot say «pays the costs» with a verdict.
- Decision of the author of 6/12/2026: the cell MNQ 120' is excluded (p = 1).
  - There the canary K-C2.D, as redefined by the amendment, came out red (z 2.03 < 3).
  - The decision was taken before the real run and before any net result, D minus B or p of D of the real run. There
    existed only the statistic of the first canaries on MGC 120', given above, the z of E minus B in all ten cells and
    the shares kept by D.
  - With p = 1, the most prudent choice, no outcome changes. The text is in `F1_DECISIONE_DENNIS_20261206.md`.

## I.3 Results

**The filter is falsified where the measurement can decide, and undecided where power is lacking.**
- In the five cells that admit a verdict the filter D is **FALSIFIED**: the upper bound of the 95 % interval of D minus B
  lies below the round-trip cost of the cell, so the effect that would be needed is ruled out. No cell is confirmed.
- The estimated net of D is negative in all nine measured cells. In three descriptive cells (MNQ 30' and 60', MGC 120')
  its interval crosses zero.
- For this reason the kill of the whole phase did not trigger: the plan triggers it only if those intervals too lie below
  zero. So the sealed sentence «the filter adds nothing that pays the costs» is not written.

| cell | power | D − B | 95 % CI of D − B | folds with D − B > 0 | p1 | net of D | verdict |
|---|---|---|---|---|---|---|---|
| MNQ 5' | 100.0 % | −0.029 | [−0.131; +0.085] | 2/4 | 0.653 | negative, CI below zero | FALSIFIED |
| MNQ 15' | 53.2 % | −0.283 | [−0.648; +0.112] | 1/4 | 0.916 | negative, CI below zero | descriptive |
| MNQ 30' | 2.6 % | −0.167 | [−0.788; +0.468] | 3/4 | 0.782 | negative, CI crosses zero | descriptive |
| MNQ 60' | 0.2 % | −0.862 | [−2.159; +0.431] | 1/4 | 0.910 | negative, CI crosses zero | descriptive |
| MNQ 120' | 0.0 % | not estimated | — | — | 1 | — | excluded before the data |
| MGC 5' | 100.0 % | −0.003 | [−0.037; +0.033] | 3/5 | 0.516 | negative, CI below zero | FALSIFIED |
| MGC 15' | 100.0 % | +0.140 | [+0.016; +0.255] | 5/5 | 0.019 | negative, CI below zero | FALSIFIED |
| MGC 30' | 100.0 % | −0.039 | [−0.282; +0.209] | 2/5 | 0.517 | negative, CI below zero | FALSIFIED |
| MGC 60' | 80.2 % | +0.007 | [−0.508; +0.505] | 3/5 | 0.408 | negative, CI below zero | FALSIFIED |
| MGC 120' | 7.7 % | +0.375 | [−0.732; +1.504] | 4/5 | 0.167 | negative, CI crosses zero | descriptive |

D minus B is the difference between the net results per trade of D and of B on the same sessions. The round-trip cost
frozen in the plan, which acts as the threshold, is below 1 bps on MNQ and about 2 on MGC. The gross of the trades
kept by D covers less than half of it in every cell.

- **MGC 15'** is the only cell with D minus B positive and an interval above zero, in 5 folds out of 5. It is an
  uncorrected nominal difference, not an edge:
  - it is the cell with the lowest p of nine, so it is read after the fact;
  - p1 = 0.019 passes neither the Holm of the family of 20 (rank-1 threshold 0.0025) nor the cumulative Holm on gold
    (threshold 2.08·10⁻⁵, I.6);
  - the estimate is less than a tenth of the cost, and even the upper bound, +0.255 bps, is about one eighth of it.
- **Multiple-testing correction.** None of the 20 p-values passes the Holm of the family or the cumulative Holm on the
  ledger.
- **The descriptive cells** have no verdict by design. In the four measured ones the upper bound of D minus B also lies
  below the cost, but the plan does not allow closing them for that.
- **The other variants.** The net estimates of A, B, C and E are negative in every cell, with two exceptions at MNQ 60': B
  and E. Both have an interval that crosses zero and power 0.2 %: they are descriptive rows, not an edge.

**Canary E.** The third model trained on shuffled labels beats B in no cell: the difference E minus B has |z| at most
1.49 in all nine measured cells (green below 3.29). The canary says only that the method does not create gains out of
nothing; there is no test of D against E. D does not behave like E: it keeps between 38 % and 91 % of the trades
depending on the fold (nominal 50 %), while E stays close to 50 %.

**Checks.**
- The `validator` rebuilt one by one, with its own code, 1 194 870 trades from the prices: 1 306 comparisons with the
  results of the run, no difference.
- It replayed B and D on 23 folds (MNQ 5' and 60', MGC 5', 15' and 60') and got them back bit for bit. The two upstream
  GBMs were re-executed, not rewritten.
- Every trade enters at the bar after the decision. The exam period was not read.
- Thirteen deviations from the plan are in the errata (I.6): four found by the validator and nine by the critical review.
  Two more, minor and declared by the executor, are in the verdict. None changes an outcome.

## I.4 Order flow (phase 2)

The sealed rule (§7.3 of the plan) says «worth buying the order-flow data» in two cases: if the filter comes close to
the costs in at least one cell, or if the order flow would have power. Neither holds.
- **The filter does not come close to the costs.** The gross of the trades kept by D covers less than half of the cost,
  against the 75 % required, in all nine measured cells. This is the criterion that decided.
- **The order flow would have no power.** Computed before the data with the effect from the literature, the power is
  about 0 (at most 1.5·10⁻⁹) on every MNQ horizon.
  - Two older calculations used the same data. The order flow as direction on the Nasdaq at 30 minutes gave 54.8 % (line
    C6-T1 of appendix H). The 5-minute direction with aggressive volumes on MNQ gave 62.1 % (line M1-V5v), the only line of
    the study with power above 60 %.
  - That power is about the direction, not about paying the costs, which for the same line was 0 % (line M1-V5c). The
    sealed rule looks at the second.
  - The question of line M1-V5v stays unexamined, because of the decision below.

**Outcome of the rule: not worth it.**
- The Databento price list read on 6/12/2026 (CME Standard plan, 199 $ a month) covers only the last 12 months. They fall
  in the closed confirmation period.
- The 2019-2023 history is bought pay as you go and its rate is not published. An internal estimate, not a quote, gives
  about 980-1 960 $ for MNQ, MES and MGC together.

**The author's decision (6/12/2026): do not buy.** In the author's words: «if all the analyses gave negative results,
yes, that is fine». Phase 2 was not run and nothing was bought. The high-frequency research is therefore closed by this
decision, taken on the recommendation of the sealed rule. It was not closed by the phase kill, which did not trigger
(I.3), nor by a test of the order flow, which did not take place.

## I.5 What changes in the conclusions

Nothing. Section 13 holds.
- Where it has the power to say so, the measurement rules out that a third model filtering the trades of the complete
  strategy adds a gain equal to the round-trip cost. In the five cells with a verdict the estimated difference ranges from −0.04 to
  +0.14 bps, against a round-trip cost below 1 bps on MNQ and about 2 on MGC.
- Where power is lacking the question stays undecided, with the estimated net negative all the same.
- The bottleneck remains the direction (AUC 0.52-0.54), not the «when».
- The order flow was not measured.

The coverage map of appendix H stays as it was at the closure of 27/11/2026 (112 lines). The extension adds two lines,
which are listed here and do not change the counts of appendix H:

| id | line | state | reason |
|---|---|---|---|
| HF-1 | Third model that filters the trades of the complete strategy (MNQ, MGC; 5-120 minutes) | proved | Falsified where measurable (5 cells FALSIFIED), undecided in the 4 descriptive cells, 1 cell excluded before the data; estimated net of D negative in 9 cells out of 9 |
| HF-2 | Order flow as an input of the filter (MNQ) | not examinable | Power about 0 with the effect from the literature; sealed rule «not worth it»; the author decided not to buy the data |

The point of section 13.2 holds here too: on other data (the full order book), other costs or other capital the answer
may differ.

## I.6 Ledger and errata

- **Ledger.** Phase 1 adds 65 rows to the single private ledger, campaign «Estensione HF · Fase 1 filtro D».
  - 20 rows carry a p-value: the two tests of D in the ten cells. The two of MNQ 120' carry p = 1 by the author's decision.
  - 45 rows are descriptive (A, B, C, E): MNQ 20, MGC 20, MES 5.
  - Their public copy is the separate file `ledger/ledger_hf_extension_2026-12.csv`, made with the same script and the
    same rules as `ledger/ledger.csv`.
  - `ledger/ledger.csv` stays as in version 2.1 (7 394 rows in 133 campaigns), so the counts of the report and of the
    paper remain recomputable. The README of the ledger explains the two files.
- **Cumulative N and rank-1 thresholds.**

  | perimeter | perimeters of the extension's plan | perimeters of the report (section 6.5, `ledger/recount.py`), with the 65 rows |
  |---|---|---|
  | Nasdaq | 1 384 (NQ, MNQ) · 3.61·10⁻⁵ | 1 392 · 3.59·10⁻⁵ |
  | S&P 500 | 1 013 (ES, MES) | 1 026 · 4.87·10⁻⁵ |
  | gold | 2 404 (ten names, with spot gold and options) · 2.08·10⁻⁵ | 2 393 · 2.09·10⁻⁵ |

  - None of the 20 p-values passes with either definition.
  - The 22 ledger rows that passed the cumulative Holm in 2.1 (7 Nasdaq, 9 S&P, 6 gold) still pass, recomputed with the
    65 rows appended (`python ledger/recount.py --with-extension`). The margin is narrow for one S&P row,
    which holds up to N = 1 026: exactly the new N.
  - The Ns are lower bounds. They leave out 405 ledger rows without an instrument. They also leave out the extra
    evaluations on the development years: the variants of D in the canaries, the validator's sensitivity checks and the
    statistic of the first canaries.
- **Errata.** Entry 90 (`errata/ERRATA.md`) lists thirteen declared deviations, four found by the validator and nine by
  the end-of-stage critical review. None changes an outcome.
