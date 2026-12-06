# Appendix I. The high-frequency extension (December 2026)

> Added in version 2.2.0. The numbers come from the verdict of the extension's `validator` (`VERDICT_F1.md`, agent
> `validator` on Claude Fable 5.2, 6/12/2026, in the private archive `estensione_hf/research/estensione_hf/`), which
> recomputed the measurement with its own code and reproduced it bit for bit. The Italian original is
> `ESTENSIONE_ALTA_FREQUENZA.md`; this is its translation. Unit: basis points (bps) per trade, net of costs where it says
> «net».

## I.1 Why the study was reopened

The study closed on 27/11/2026 (section 8.12). On 2/12/2026 the author reopened it in a limited way, for two things never
tried:
- a third model that learns from the net results of the single trades of the complete strategy which trades to take (a
  final filter);
- the order flow (trades with the aggressor side) as an extra input.

Everything else stayed closed. The reopening line is in the plan of the pipeline. The ledger remains one, and the
cumulative correction counts every earlier trial.

## I.2 Plan

- Sealed plan `F1_PIANO.md` (sha256 `ee22091d…bb75`, 2026-12-05T21:04:46Z), with note 1 and amendment 1. Both were sealed
  before any result of the strategy was read.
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
- Entry at the open of the bar after the decision, exit at the close after h minutes, one position at a time. Costs from
  the official IBKR price list and the measured quotes; measured round-trip cost: MNQ 0.82 bps, MGC 2.00 bps, MES 1.25 bps
  (median over the trades).
- Family of 20 p-values: 2 markets × 5 horizons × {D minus B, D net > 0}.
- Power computed before the data (`P0_POTENZA.json`). Five cells admit a verdict on D minus B: MNQ 5' (power 100 %), MGC 5',
  15', 30' (100 %) and MGC 60' (80.2 %). Only descriptive: MNQ 15' (53.2 %), 30' (2.6 %), 60' (0.2 %), 120' (0.0 %) and
  MGC 120' (7.7 %).
- Declared before the seal: «D net > 0» has power equal to α by construction, because the gross of B is about zero. So
  phase 1 cannot say «pays the costs» with a verdict.
- Decision of the author of 6/12/2026, written before any result of D or E: the cell MNQ 120' is excluded (p = 1). There the
  look-ahead canary K-C2.D stayed red (z 2.03 < 3). The text is in `F1_DECISIONE_DENNIS_20261206.md`.

## I.3 Results

**The filter is falsified where the measurement can decide, and undecided where power is lacking.** In the five cells
that admit a verdict the filter D is **FALSIFIED**: the upper bound of the 95 % interval of D minus B lies below the
round-trip cost of the cell, so the effect that would be needed is ruled out. No cell is confirmed. The estimated net of D
is negative in all nine measured cells; in three descriptive cells (MNQ 30' and 60', MGC 120') its interval crosses zero.
For this reason the kill of the whole phase, which the plan triggers only if those intervals too lie below zero, did not
trigger, and the sealed sentence «the filter adds nothing that pays the costs» is not written.

| cell | power | D − B | 95 % CI of D − B | folds with D − B > 0 | p1 | net of D | 95 % CI of net of D | verdict |
|---|---|---|---|---|---|---|---|---|
| MNQ 5' | 100.0 % | −0.029 | [−0.131; +0.085] | 2/4 | 0.653 | −0.787 | [−0.984; −0.580] | FALSIFIED |
| MNQ 15' | 53.2 % | −0.283 | [−0.648; +0.112] | 1/4 | 0.916 | −0.852 | [−1.421; −0.293] | descriptive |
| MNQ 30' | 2.6 % | −0.167 | [−0.788; +0.468] | 3/4 | 0.782 | −0.878 | [−1.778; +0.096] | descriptive |
| MNQ 60' | 0.2 % | −0.862 | [−2.159; +0.431] | 1/4 | 0.910 | −0.524 | [−2.353; +1.296] | descriptive |
| MNQ 120' | 0.0 % | not estimated | — | — | 1 | — | — | excluded before the data |
| MGC 5' | 100.0 % | −0.003 | [−0.037; +0.033] | 3/5 | 0.516 | −2.085 | [−2.174; −1.993] | FALSIFIED |
| MGC 15' | 100.0 % | +0.140 | [+0.016; +0.255] | 5/5 | 0.019 | −1.821 | [−2.077; −1.567] | FALSIFIED |
| MGC 30' | 100.0 % | −0.039 | [−0.282; +0.209] | 2/5 | 0.517 | −2.022 | [−2.505; −1.515] | FALSIFIED |
| MGC 60' | 80.2 % | +0.007 | [−0.508; +0.505] | 3/5 | 0.408 | −2.032 | [−2.930; −1.174] | FALSIFIED |
| MGC 120' | 7.7 % | +0.375 | [−0.732; +1.504] | 4/5 | 0.167 | −1.501 | [−3.178; +0.130] | descriptive |

The round-trip cost frozen in the plan is 0.88 bps for MNQ and 2.04-2.05 bps for MGC. The gross of the trades kept by D
covers between 1 % and 40 % of it.

- **MGC 15'** is the only cell with D minus B positive and an interval above zero, in 5 folds out of 5. It is an
  uncorrected nominal difference, not an edge: it is the cell with the lowest p of nine, so it is read after the fact;
  p1 = 0.019 passes neither the Holm of the family of 20 (rank-1 threshold 0.0025) nor the cumulative Holm on gold
  (2 404 trials, threshold 2.08·10⁻⁵); the estimate is 6.9 % of the cost (2.04 bps), and even the upper bound, +0.255 bps,
  is about one eighth of it.
- **Multiple-testing correction.** None of the 20 p-values passes the Holm of the family or the cumulative Holm on the
  ledger (Nasdaq: 1 384 trials, threshold 3.61·10⁻⁵).
- **The descriptive cells** have no verdict by design. There too the upper bound of D minus B lies below the cost.
- **The strategy without filter (B)** has a negative net in every cell except MNQ 60' (+0.337, CI −0.888 / +1.575,
  power 0.2 %): a descriptive row, not an edge. The simple rule A has a negative net everywhere, MES included.

**Canary E.** The third model trained on shuffled labels beats B in no cell: the difference E minus B has |z| at most
1.49 in all nine measured cells (green below 3.29). The canary says only that the method does not create gains out of
nothing; there is no test of D against E. D does not behave like E: it keeps between 38 % and 91 % of the trades
depending on the fold (nominal 50 %), while E stays close to 50 %.

**Checks.** The `validator` rebuilt 1 194 870 trades one by one from the prices with its own code: 1 306 comparisons with
the results of the run, no difference. It replayed B and D on 23 folds (MNQ 5' and 60', MGC 5', 15' and 60') and got them
back bit for bit. Every trade enters at the bar after the decision. The exam period was not read. Four minor deviations
from the plan, none of which changes an outcome, are in the errata (I.6).

## I.4 Order flow (phase 2)

The sealed rule (§7.3 of the plan) says «worth buying the order-flow data» if the filter comes close to the costs in at
least one cell, or if the order flow would have power. Neither holds:
- the gross of the trades kept by D covers at most 40 % of the cost, below the 75 % required, in every cell;
- the power of the order flow, computed before the data with the effect from the literature, is about 0 (at most
  1.5·10⁻⁹) on every MNQ horizon. An older calculation, with the order flow as direction on the Nasdaq at 30 minutes, gave
  54.8 % on 2019-2023: also below 60 % (line C6-T1 of the map, appendix H).

**Outcome of the rule: not worth it.** The Databento price list read on 6/12/2026 (CME Standard plan, 199 $ a month)
covers only the last 12 months, which fall in the closed confirmation period. The 2019-2023 history is bought pay as you
go and its rate is not published; an internal estimate, not a quote, gives about 980-1 960 $ for MNQ, MES and MGC
together. 

**The author's decision (6/12/2026): do not buy.** In the author's words: «if all the analyses gave negative results, yes, that
is fine». Phase 2 was not run and nothing was bought. The high-frequency research is therefore closed by this decision,
taken on the recommendation of the sealed rule, and not by the phase kill, which did not trigger (I.3), nor by the outcome
of a test of the order flow, which did not take place.

## I.5 What changes in the conclusions

Nothing. Section 13 holds. Where the measurement has the power to say so, a third model that filters the trades of the
complete strategy rules out a gain equal to the round-trip cost: the difference it adds is hundredths or tenths of a basis
point against costs of 0.9-2 basis points. Where power is lacking the question stays undecided, with the estimated net
negative all the same. The bottleneck remains the direction (AUC 0.52-0.54), not the «when». The order flow was not
measured.

The coverage map of appendix H stays as it was at the closure of 27/11/2026 (112 lines). The extension adds two lines,
which are listed here and do not change the counts of appendix H:

| id | line | state | reason |
|---|---|---|---|
| HF-1 | Third model that filters the trades of the complete strategy (MNQ, MGC; 5-120 minutes) | proved | Falsified where measurable (5 cells FALSIFIED), undecided in the 4 descriptive cells, 1 cell excluded before the data; estimated net of D negative in 9 cells out of 9 |
| HF-2 | Order flow as an input of the filter (MNQ) | not examinable | Power about 0 with the effect from the literature; sealed rule «not worth it», nothing bought |

The point of section 13.2 holds here too: on other data (the full order book), other costs or other capital the answer
may differ.

## I.6 Ledger and errata

- **Ledger.** Phase 1 adds 65 rows to the single private ledger (campaign «Estensione HF · Fase 1 filtro D»): 20 with a
  p-value (the two tests of D in the ten cells; the two of MNQ 120' with p = 1 by the author's decision) and 45
  descriptive (A, B, C, E; MNQ 30, MGC 30, MES 5). Their public copy is the separate file
  `ledger/ledger_hf_extension_2026-12.csv`, made with the same script and the same rules as `ledger/ledger.csv`.
  `ledger/ledger.csv` stays as in version 2.1 (7 394 rows), so the counts of the report and of the paper remain
  recomputable; the README of the ledger explains the two files.
- **Cumulative N** after phase 1, with the plan's perimeters: Nasdaq 1 384 trials, gold (broad) 2 404, S&P 500 1 013. None
  of the 20 p-values passes the cumulative Holm.
- **Errata.** Entry 90 (`errata/ERRATA.md`) lists thirteen declared deviations, four found by the validator and nine by
  the end-of-stage critical review. None changes an outcome.
