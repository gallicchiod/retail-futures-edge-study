---
ledger_campaigns: ["pipeline_pulita · milestone quando→sistema 12/11 · ESPLORATIVA, fuori dagli stadi · B1-B5 su S20 di C1, h 60/120/240/CH, K1 R=49 999 con selezione nel null, N 506"]
period: 2026-11-12..2026-11-12
instruments: [MNQ, MES, MGC]
verdict: "numbers CONFIRMED (bit-identical), table PARZIALE [partial] on three informative columns; reading «Nessun candidato» [no candidate] confirmed — exploratory, no pass/fail verdict"
original_report: pipeline_pulita/research/milestone_quando_sistema/RAPPORTO_MILESTONE.md
original_verdict: pipeline_pulita/research/milestone_quando_sistema/B_validator/VERDICT.md
sealed_plan: "pipeline_pulita/research/milestone_quando_sistema/A_PIANO.md v3, sha256 435b654c658573387596e1a7a8b9c7442df77f78b9c342816dfda062c8b0385a (seal file pipeline_pulita/docs/prereg_seals/milestone_quando_sistema__A_PIANO.sha256, sealed 2026-11-12T09:28:40Z); trial family A_FAMIGLIA_506.json sha256 273083f7c24ca79928bf55a6555c365fa90105529a4845db502f40af0ee1c1c8"
---

# Milestone "from the *when* to the intraday system: horizon, exit, cost" (2026-11-12)

## Question

After the 30-minute direction ("verso") on the Nasdaq micro future had been closed by the Stage 5 return, the author's
delegation of 2026-11-12 (`pipeline_pulita/docs/DELEGA_MILESTONE_QUANDO_SISTEMA_20261112.md`) asked an exploratory question,
outside the goal_train stages: starting from the moments chosen by the Stage 4 "when" model (C1, a volatility-based GBM),
does any direction rule, exit or limit-order entry reach break-even after Interactive Brokers costs at longer horizons
(60, 120, 240 minutes and until the session close, "CH")? The milestone was meant to select 2-3 candidates for a later
single test; it gives no pass verdict, consumes no stage return and integrates nothing into goal_train.

## What was pre-registered

Plan v3 (`A_PIANO.md`, opening lines 72-89), written by the proposer before any number of the milestone and sealed on
**Opus 5.5** as the delegation requested (seal file, text). Revised twice by the revisore-critico before sealing
(`RAPPORTO_MILESTONE.md:98`).

- **Markets and data**: MNQ (NQ bars), MES (ES bars), MGC (GC bars), test years 2019-2023 with the five folds of
  Stages 4-6; 1-minute OHLC bars and bbo-1m quotes already on disk; no row from 2024-01-01 on (`A_PIANO.md:72-89`, items 1, 13, 15).
- **Five blocks** (item 2-5): B1 the "when" at long horizons (move after C1's chosen rows "S20" vs. non-chosen rows);
  B2 break-even map (share of correct directions needed vs. obtained by the current direction model d2 and simple controls);
  B3 eleven direction families with fixed grids; B4 six exits on the 3 best directions per market; B5 six limit-order
  entries on the 2 best.
- **N = 506 p-values** (B1 12, B2 32, B3 372, B4 54, B5 36); Holm within the milestone (rank-1 threshold 9.88·10⁻⁵) and
  cumulative Holm per instrument (`A_PIANO.md`, item 8).
- **Null K1**: permutation of whole sessions within the test year, same permutation for all configurations in a
  replica, R = 49 999; the selection B3 → B4/B5 is redone inside every replica (`A_PIANO.md`, section 5; items 6-7).
  Paired "always long" / "always short" controls on the same rows, because K1 does not separate the own drift of the
  chosen moments.
- **Candidate rule** (no money condition): milestone Holm ≤ 0.10, at least 4 of 5 years above chance, lower bound of the
  95 % CI of (Ē − m) > 0, beats the best constant side on the same rows, C1 anticipates at that horizon, ≥ 100 trades per
  fold (`A_PIANO.md`, section 3.8; item 10).
- **Power** (computed only on 2017-2018 rows): against the reference effect d = 0.10, ≥ 80 % at 60' and ≥ 69 % at 120' in
  every family except F11 (17-45 %) and F3 (not detectable by construction); some families fall to 37-70 % at 240' and CH;
  rows below 60 % are flagged and a "no" there reads "not detectable" (`A_PIANO.md`, item 11; section 8;
  `A0_POTENZA_PROGETTO.json`).
- **Causality**: decision at the close of minute t; entry at the next bar's open or at a limit level fixed at t,
  filled only if price trades through by one tick; stop before target within a bar (`A_PIANO.md`, item 12).

## What was run

Executor on Sonnet 5.5 (medium), 27 units, 10 short canaries, R = 49 999 on all three markets; two technical
relaunches, one each (`RAPPORTO_MILESTONE.md:100-102`). Costs from the single cost file, check green; mean taker
round-trip cost measured on the S20 rows at 60' per market [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (validator,
`B_validator/VERDICT.md:6`; `RAPPORTO_MILESTONE.md:6-7`).
No call to the data vendor, nothing after 2023-12-29 (`RAPPORTO_MILESTONE.md:102`).

## Result

- **No candidate.** None of the 494 p-valued rows of blocks 2-5 passes the milestone Holm (≤ 0.10); the smallest raw p is
  0.0052 against about 2·10⁻⁴ needed (`B_validator/VERDICT.md:15`; `RAPPORTO_MILESTONE.md:18`).
- **B1, the "when" anticipates** at 60, 120 and 240 minutes on all three markets, and at CH on MES and MGC; on MNQ at CH it
  does not, at the edge (AUC 0.6816 vs 0.6820), and was retrained there (`RAPPORTO_MILESTONE.md:49-50`;
  `B_validator/VERDICT.md:15`). Ratio of the move at chosen vs. non-chosen moments, 60': MNQ 2.54, MES 2.26, MGC 2.15
  (`RAPPORTO_MILESTONE.md:43-47`).
- **B2, break-even map**: with market orders the share of correct directions needed is MNQ 51.3 % at 60' → 50.7 % at 240',
  MES 52.6 % → 51.4 %, MGC 55.3 % → 53.0 %; the current direction model d2 obtains 48.7-49.7 % (`RAPPORTO_MILESTONE.md:52-54`).
  Only "always long" controls at 240' and CH on MNQ and MES sit above break-even: the 2019-2023 market drift.
- **B3, 372 direction rows**: none passes. Best row: MNQ 60', continuation after a strong 60-minute move, 2 670 signals,
  53.4 % correct, above its break-even [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b], raw p 0.0052, does not beat the constant side (`RAPPORTO_MILESTONE.md:60`).
  Of the 372 rows, 184 have a positive gross and in 133 of those it all comes from the market, mostly from being long in
  2019-2023 (`RAPPORTO_MILESTONE.md:77-78`). 354 of 372 direction rows have insufficient power (`RAPPORTO_MILESTONE.md:29`).
- **B4, exits** move the distance from break-even without creating evidence; one row (stop 1, target 2 on the best MNQ
  row) beats the constant side in its uncorrected interval, with p 0.017 (`RAPPORTO_MILESTONE.md:70-72`).
- **B5, limit orders**: filled on 56-95 % of signals; effective cost per signal about zero [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]:
  no better than market orders (`RAPPORTO_MILESTONE.md:74-75`).
- **Max-T check**: under chance the rank-1 T of MNQ has median 2.24 and 95th percentile 3.19; the best MNQ direction
  (T 2.57) sits inside that distribution, max-T p 0.27 (`B_validator/VERDICT.md`, section 2).
- **Cumulative Holm per instrument** after the milestone: NQ 1 061, ES 949, GC 2 300 trials; rank-1 thresholds
  4.71·10⁻⁵, 5.27·10⁻⁵, 2.17·10⁻⁵; only the 12 B1 rows pass (`B_validator/VERDICT.md`, section 2 table;
  `RAPPORTO_MILESTONE.md:80`).
- **Out-of-plan power note** (written after the numbers, in an appendix): for the best row by T, with a true effect half the
  observed one, about 187 months would be needed for 80 % power; the closed exam period (21 months) would give 13 % power
  (`RAPPORTO_MILESTONE.md:84-87`). ERRATA 68(c) notes that this computation is on row `B4_MNQ_rango1_X3_s050_o100`, not on
  the row the report names (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md:1104-1107`).

## Verdict and by whom

Validator on **Fable 5.2** (effort high), full independent recomputation with its own code, null replayed in full:
**CONFIRMED** for everything that decides (506 of 506 p identical, 49 999 replicas identical, Holm identical); the table
as a whole **PARZIALE** [partial] because three informative columns were wrong or empty (`B_validator/VERDICT.md:13-25`).
Reading "Nessun candidato" [no candidate] confirmed. The revisore-critico (Fable 5.2) found the corrected table
deliverable with warnings (`RAPPORTO_MILESTONE.md:20-21`). The three columns were corrected in a separate folder, the
original left untouched (`RAPPORTO_MILESTONE.md:9-12`).

## Errata affecting it

- **ERRATA 66** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md:1078-1085`): the executor ran canary K-C5 with an
  absolute-plus-relative tolerance instead of the sealed absolute one, without a sealed amendment; with the sealed
  threshold 1 check out of 40 would have been red (floating-point noise on a bps quantity). Two log sentences claiming
  "no threshold changed" were false and were rectified. Strictly by the plan the real data should not have been opened.
  The validator reproduced every deciding number bit for bit; the author **ratified K-C5 on 2026-11-12**. The validator's
  verdict refers to this defect as "ERRATA 63" (`B_validator/VERDICT.md:14`); the errata file numbers it 66 (63 is a
  Stage 6 canary item).
- Same errata entry: MGC missing-data warning at CH understated (0.74 % written, 1.81 % true).
- **ERRATA 68(c)**: the power figure in the report is attributed to the wrong row (see Result).
- **Ledger**: the 1 072 rows carry the note "K-C5 non ratificato" in `parameters`, written before the ratification and not
  regenerated (`pipeline_pulita/research/ledger_riconciliazione.md:561`). The public ledger has **503** non-empty p-values
  in this campaign against the 506 confirmed by the validator: the rows `B4_MGC_rango1_X6_chiusura`,
  `B4_MGC_rango2_X6_chiusura`, `B4_MGC_rango3_X6_chiusura` have an empty p (count on `ledger/ledger.csv`).

## What it does and does not show

- It shows that, on MNQ, MES and MGC bars 2019-2023 with IB UK retail costs, none of the 11 pre-registered direction
  families, 6 exits or 6 limit-order entries tested from C1's chosen moments produced a candidate under the sealed rule.
- It shows that the Stage 4 "when" still anticipates larger moves at 60-240 minutes.
- "No horizon" means **not detected**, not closed: most direction rows were underpowered with five years of data
  (`RAPPORTO_MILESTONE.md:29-30`). The best row is profitable in sample, not a demonstrated margin.
- It does not test other instruments, tick or order-book data, or the 2024-2025 period; the net in money is information
  only and was not recomputed by the validator (`RAPPORTO_MILESTONE.md:35`). Clock alignment of the ZN and 6E partner
  columns was verified only on frozen code, not on data (`RAPPORTO_MILESTONE.md:36-37`).
- Following this milestone the author decided that the intraday direction from prices is closed and Stages 6-10 suspended
  (`RAPPORTO_MILESTONE.md:118-120`).
