---
ledger_campaigns: ["gold_prediction · 20261017_m3_famiglie_intraday_oro_rev2 · famiglie intraday sull'oro, scoperta 2020-01 → 2025-09"]
period: 2026-10-21..2026-10-21
instruments: [GC, MGC]
verdict: FALSIFIED (all 8 test cells)
original_report: pipeline_pulita/docs/research_reports/RAPPORTO_FAMIGLIE_INTRADAY_SCOPERTA_20261021.md
original_verdict: pipeline_pulita/research/runs/20261017_m3_famiglie_intraday_oro_rev2/VERDICT.md
sealed_plan: pipeline_pulita/research/proposals/20261017_m3_famiglie_intraday_oro_rev2.md (sha256 96e1f291c2878d522f47f963da02fc63785ae079fb7846dc3b9a781518853e0d, sealed 2026-10-17T22:18:04 UTC, pipeline_pulita/docs/prereg_seals/proposal__20261017_m3_famiglie_intraday_oro_rev2.sha256)
---

# Intraday indicator families on gold (rev2, discovery 2020-01 → 2025-09)

## Question

Do nine indicator families never measured before in the project (41 new columns: pivots from a corrected zigzag,
phase of the swing, expected absolute move, and others), used to predict pivot, phase and expected-move targets on gold
futures bars, give an edge **net of retail Interactive Brokers costs** on MGC, intraday, at 15- and 60-minute holding
horizons? The economic rationale written in the plan is that orders clustered at well-known levels (stops and targets at
past highs/lows, classic pivots; Osler 2000, 2003, as cited in the plan) pay whoever absorbs them, and that the
expected-move target avoids paying a round trip when the expected move does not cover it
(`pipeline_pulita/research/proposals/20261017_m3_famiglie_intraday_oro_rev2.md`, section 1). The plan itself records
that the in-house prior was against the hypothesis (same file, section 1).

## What was pre-registered

- **Design split.** Every design choice (truncation, clustering, value-added screening of the columns, power sigma) on
  2017-01-01 → 2019-12-31 only; one-shot test on 2020-01-01 → 2025-09-26; a confirmation period from 2025-09-29 opened
  only for discovery candidates (plan, machine fields `discovery`, `confirmation`, and section 2).
- **Eight test cells, one p each**: C1_piv15, C2_piv60, C3_fase60 (two-sided), C4_vol15_lungo and C5_vol60_lungo (long
  only), C6-C8 (combinations). One position at a time, exit by time only at t + H, no stop, no target; entry at the open
  of the first minute after the decision (plan, section 3.5).
- **Null**: random entries from the same side, preserving UTC hour and atr60 tercile, 100 000 draws, one-sided
  (plan, section 5).
- **Criterion** (plan, section 3.6): a cell is a candidate only if ALL of (a) mean net per signal > 0; (b) the null p
  survives Holm at alpha 0.05 on the **cumulative primary N of 905**; (c) beats "always long" with a bootstrap lower
  bound > 0; (d) bootstrap 95 % lower bound of the net mean > 0; (e) still > 0 at doubled costs; (f) random-side p ≤ 0.05
  for sided cells; (g) recomputed power ≥ 60 % against +2 bps; and none of the kills K2-K4 (stability, concentration,
  exposure) fires.
- **N.** Primary 905 = 612 (PIANO_X + PIANO_Y) + 78 (PIANO_Z) + 192 (direction module) + 15 (indicator-audit S1) + 8;
  rank-1 Holm threshold 5.52e-5. Sensitivity 1: 1 340 (adds 395 value-added cells of step 0 at p = 1 and 40 cells of
  strata 2-3); sensitivity 2: 2 021 (plan, section 4, table rows "primario", "sensibilità 1", "sensibilità 2").
- **Power** against +2 bps net per signal: 99.2 % for the H15 cells and 93.7 % for the H60 cells at N 905 (plan, section
  8, discovery table).
- **Kill K5**: if none of the 8 cells passes, the hypothesis is closed on these data and strata 2-3 do not start (plan,
  stop rules).
- Six binding notes were sealed before the run (NOTA … NOTA6); changes to the sealed criteria S1, S7, K3, K4 are listed
  in `pipeline_pulita/docs/pipeline_pulita/famiglie_intraday/CAMBI_CRITERI_SIGILLATI_20261020.md` (cited in the report,
  lines 5-9).

## What was run

One discovery run, 2026-10-21, 3 h 38 min wall clock, one process
(`pipeline_pulita/docs/research_reports/RAPPORTO_FAMIGLIE_INTRADAY_SCOPERTA_20261021.md:24`). Costs from the single cost
file, cost check passing; per-row MGC cost book [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] over 2020-2025, commissions,
fees and measured spread together; the spread was measured on vendor quotes and its share is not republished (same
report, lines 10-13). No data with a session on or after 2025-09-29
was opened (report, line 25; validator, `VERDICT.md:33`).

## Result

From the validator table (`pipeline_pulita/research/runs/20261017_m3_famiglie_intraday_oro_rev2/VERDICT.md:18-25`):

| cell | trades | net bps/signal ¹ | gross bps | null p (executor / validator) | Holm p (N 905) |
|---|---:|---:|---:|---|---:|
| C1_piv15 | 31 727 | [omesso] | −0.039 | 0.8046 / 0.8045 | 1.0 |
| C2_piv60 | 9 488 | [omesso] | −0.565 | 0.9929 / 0.9926 | 1.0 |
| C3_fase60 | 10 346 | [omesso] | −0.220 | 0.8695 / 0.8642 | 1.0 |
| C4_vol15_lungo | 93 683 | [omesso] | +0.044 | 0.00277 / 0.00280 | 1.0 |
| C5_vol60_lungo | 33 050 | [omesso] | +0.191 | 0.3868 / 0.3893 | 1.0 |
| C6_piv15_vol15 | 26 844 | [omesso] | −0.066 | 0.6565 / 0.6591 | 1.0 |
| C7_piv60_vol60 | 8 791 | [omesso] | −0.375 | 0.9230 / 0.9230 | 1.0 |
| C8_fase60_vol60 | 10 338 | [omesso] | −0.236 | 0.8738 / 0.8731 | 1.0 |

¹ Net per signal negative in all 8 cells; the values are omitted because next to the gross they give the cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b].

- Condition (a) fails in all 8 cells; (b), (d), (e) fail in all; (c) passes only for C4 and C5; power 99.9-100 %
  (`VERDICT.md:27`).
- C4, the lowest p (0.0028), passes the local BH at q 0.1 but not Holm on 905 (threshold 5.56e-5), and still loses
  money per signal: it picks long moments that are "less bad" than random moments at the same hour and volatility
  (observed net above the null, both negative), not profitable ones (`VERDICT.md:29`).
- Cumulative Holm on all gold rows of the ledger at that date: N 1 407 (746 without p, counted as p = 1), rank-1
  threshold 3.6e-5, no trial passes (report, lines 55-59).
- Causality canaries on synthetic prices: a one-bar look-ahead is detected with z +190.1 (H15) and +43.3 (H60); shifted
  clairvoyant signals stay below |z| 4 (`VERDICT.md:36`).

## Verdict and by whom

**FALSIFIED** for all 8 cells, by the `validator` (Fable 5.1), 2026-10-21T07:06 UTC, after an independent recomputation
from the raw run outputs with its own code (0 differences beyond tolerance) (`VERDICT.md:3-4`, `:10`, `:71`). The
mechanical checks alone suggested INCONCLUSIVE (`VERDICT.md:6`); the validator wrote FALSIFIED because the measurement was
valid and powered (≥ 99.9 %) and K1 fired in all 8 cells. K5 closes the hypothesis on these data; strata 2-3 did not
start. Models in the run: executor sonnet (medium), proposer Fable 5.1 for NOTA5-NOTA6, main session Opus 5.5 (report,
lines 14-20). The ledger has 443 rows for this campaign: 8 test cells, 395 value-added cells of step 0 (no p) and 40
strata-2-3 variants not run (p = 1) (`pipeline_pulita/research/ledger_riconciliazione.md`, "Aggiunta del 21/10").

## Errata affecting it

- Defects found by the validator, none invalidating the measurement: the executor's report mislabels the
  non-admissibility reasons (the set of excluded rows is right); `research_system/validate.py` reads the wrong cost key
  (cosmetic); two mechanical checks (concentration on a single asset, exposure share undefined) fail by construction for
  a one-asset campaign (`VERDICT.md:39-45`).
- After the run, the cost-check script failed on two false positives in the committed copy of the validator's
  recomputation script; the run itself had finished with the check passing (report, lines 87-96).
- The pivot is defined by the corrected zigzag (errata 43, plan machine field on duplicates); the four pivot columns of
  the earlier indicator audit had used the broken zigzag and are "not tested, not falsified" (errata 44,
  `pipeline_pulita/docs/PIANO_PROGETTO.md`, "Limiti dichiarati").

## What it does and does not show

- It shows that, on GC bars with MGC retail costs and these eight pre-registered entry rules, the nine families do not
  produce a positive net mean per signal in 2020-01 → 2025-09: gross per trade is near zero while a round trip costs
  more [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]. With power above 99.9 % against +2 bps, this is a falsification, not a lack of data.
- It does not test other horizons, other exits (stops, targets), other instruments or order-flow data. The confirmation
  period was not opened: the plan sends only candidates to confirmation and there were none (report, lines 64-65). The
  report also records that the data preparation for the new period was stopped before the conversion of the Databento
  files, which required the author's written go-ahead (report, lines 66-71).
