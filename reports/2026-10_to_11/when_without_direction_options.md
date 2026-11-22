---
ledger_campaigns: ["pipeline_pulita · quando senza direzione · B0 · ESPLORATIVA"]
period: 2026-11-13..2026-11-13
instruments: [MNQ, MES, MGC]
verdict: "numbers CONFIRMED (reproduced); sealed rule 3.8 wording «chiuso, senza margine» [closed, no margin] — exploratory, no pass verdict"
original_report: pipeline_pulita/research/quando_senza_direzione/RAPPORTO_FASE_C.md
original_verdict: pipeline_pulita/research/quando_senza_direzione/B0_validator/VERDICT.md
sealed_plan: "pipeline_pulita/research/quando_senza_direzione/B0_PIANO.md v3, sha256 8a39a86836ae4b318443f2f344cbc86d4cf84b438c53612003c7a82798c2702b, with B0_NOTA_SIGILLO.md and B0_FAMIGLIA_16.json (seal file pipeline_pulita/docs/prereg_seals/quando_senza_direzione__B0_PIANO.sha256, sealed 2026-11-13T09:13:00Z on Fable 5.2)"
---

# Using the *when* without a direction: options (phase B0, 2026-11-13)

## Question

The Stage 4 "when" model (C1) picks moments when price moves more, but no direction model reached break-even. The
author's delegation of 2026-11-12 (`pipeline_pulita/docs/DELEGA_QUANDO_SENZA_DIREZIONE_OPZIONI_20261112.md`) asked
whether the "when" alone could be used without a direction, mainly by buying same-day options (a straddle): at the
moments C1 chooses, does the realised move exceed the move the options market prices, and by more than a model-free rule
"same time of day plus volatility of the last 5 days"? The free test (phase B0) used only data already on disk and the
free daily volatility indices, so the option price itself was **estimated**, not observed.

## What was pre-registered

Plan v3 (`B0_PIANO.md`, opening lines 81-112), reviewed twice by the revisore-critico, sealed on Fable 5.2 before any
B0 number (seal file).

- **Markets and years**: MNQ (NQ bars), MES (ES bars), MGC (GC bars), 2019-2023, the five folds of Stages 4-6; amplitude
  |r| only, no direction; only decisions inside the options' trading hours (items 2-3).
- **Horizons**: 30', 60' and until same-day expiry (item 4).
- **Estimated implied move**: previous day's VIX (MES), VXN (MNQ), GVZ (MGC), spread over the day with an intraday variance
  profile estimated on training sessions only (item 5). The bias of this estimate in favour of the "when" was measured on
  the S&P with option quotes at 15:45 ET already on disk and corrected prudently; for NQ the S&P correction is a
  substitute; for gold it cannot be measured, so gold results are an upper bound (item 6).
- **Deciding control A** and paired comparison Δ_A = log R(C1) − log R(A); p against a per-session swap null, R = 49 999
  (items 7, 9; section 5). The "when" must also beat A′, all rows, time-of-day only (O) and B.
- **N = 16 p-values** (3 markets × 3 horizons × two row sets, minus 2 cells with power below 60 %); campaign Holm rank-1
  threshold 3.13·10⁻³; cumulative Holm per instrument after B0: NQ 1 109, ES 1 005, GC 2 342 (item 9).
- **Power** (design, fake fold 2017 → 2018) of the Δ_A p alone against a +5 % advantage: 100 % in all S20 cells (item 10).
- **Recommendation rule 3.8**: "buy the data" only if the cell MES-to-expiry (S20) is favourable on all controls and the
  corrected ratio exceeds the prudent break-even; otherwise one of three closures, among them **«chiuso, senza margine»**
  [closed, no margin] if the upper limit of R̄(C1) in that cell is below 1 + X_central (`B0_PIANO.md:482-512`).

## What was run

Executor on Sonnet 5.5 (medium): 9 units, about three and a half minutes, no relaunch; no row from 2024, no call to the
data vendor (`RAPPORTO_FASE_C.md:57`, `:94-95`). Sealing succeeded at the third attempt: the proposer stopped the first two
for a red cost check on committed code (a false positive, but blocking) and for six code defects found before any real
data (`RAPPORTO_FASE_C.md:96-98`). B0 measures the gross: no cost enters it; break-even thresholds come from the phase A
scenarios (`B0_validator/VERDICT.md:7-8`).

## Result

- **Deciding cell (MES, S20, to expiry)**: realised move / estimated priced move R(C1) = **0.809** [0.756; 0.855] against a
  central break-even of 1.0155 and a prudent one of 1.0455; Δ_A = +0.001 [−0.043; 0.048], raw p 0.49; 2 of 5 years with
  Δ_A > 0 after correction (`RAPPORTO_FASE_C.md:72`). The validator gives Δ_A = 0.0006, p = 0.48944
  (`B0_validator/VERDICT.md:22`).
- **Margin in money** for that cell, gross against the estimated premium: −36 USD per XSP straddle, −18 USD on MES;
  negative in all 16 cells (`RAPPORTO_FASE_C.md:24`).
- **At 30 minutes** the "when" beats all controls on S&P, Nasdaq and gold, but the ratio stays at 0.85-0.92 while
  break-even asks for +12 % to +64 %; no cell passes the cumulative multiple-testing correction (minimum p 0.06)
  (`RAPPORTO_FASE_C.md:27-28`). Full 9-cell S20 table: `RAPPORTO_FASE_C.md:65-75`.
- **The one real-price measurement** (S&P puts at 15:45): the estimated implied is higher than the true one by about a
  quarter (b̄_C1 = −0.288, [−0.326; −0.248]) (`B0_validator/VERDICT.md:20`); at that hour realised / true is 1.03
  (0.95-1.11) and this level does not carry over to other hours (`RAPPORTO_FASE_C.md:31-33`).
- **Realised power**: the realised error is 2.3 to 4.1 times the design error on the indices; power against +5 % falls
  below 60 % in 10 of 16 cells and is **27 %** in the deciding cell (`B0_validator/VERDICT.md:23-24`).
- **Paid test that would be needed**: option quotes for S&P same-day expiries 2019-2023, at most about 1 250 USD
  (an estimate from an old quote, `RAPPORTO_FASE_C.md:36-38`); it would detect with 80 % power only an advantage of about
  +10 % over 5 years (`RAPPORTO_FASE_C.md:39-40`). Not bought.

## Verdict and by whom

Validator on **Fable 5.2** (effort high): **numbers CONFIRMED** — all 16 cells reproduced from the sealed inputs with
its own code, nothing fails to match (`B0_validator/VERDICT.md:13-16`); run conforming to the sealed plan with four
non-blocking defects; wording of sealed rule 3.8: **«chiuso, senza margine»** [closed, no margin], the only one of the
three that applies (`B0_validator/VERDICT.md:17-19`). No pass verdict (discovery campaign). The revisore-critico (Fable
5.2, max) stopped six sentences of the verdict that go beyond the sealed rule — among them "on the true price the outcome
is not demonstrated", which describes a limit of the measurement, not a second wording (`RAPPORTO_FASE_C.md:80-90`).
On 2026-11-13 the author closed this line as the sealed rule implies; no data purchase.

## Errata affecting it

- **ERRATA 67** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md:1087-1093`): before sealing, the cost check had been run on
  the working tree, not on the committed code (red on committed code), and the proposer found six code defects, corrected
  in three rounds without real data. In the run, defects with no effect on numbers: unit manifests without input hashes, a
  table without its fixed 15 header lines, a wrongly explained warning in the log (one bootstrap mean silently on 4 folds:
  σ_B 0.031140 instead of 0.031150), cost check only in the preflight. In the verdict: a post-hoc table ("if the bias held
  both ways", R 1.079) mixed two different averages; redone consistently it gives about 0.97-0.99. In the ledger: a
  module name and a `source` path pointing to a missing file, both corrected.
- **Data handling mistake**, stated plainly: in phase A some free Cboe volatility-index CSV files were downloaded **in
  full** by mistake, including rows after 2023; they were never read beyond the first line and were moved to a
  do-not-read folder outside the repositories, pending deletion by the author (`RAPPORTO_FASE_C.md:122-124`). No such
  file is part of this study.

## What it does and does not show

- It shows that, on the free data (MNQ, MES, MGC bars 2019-2023; implied move estimated from the previous day's
  volatility index), the "when" does not beat the model-free rule at expiry, and that on the estimated denominator
  buying a same-day straddle at C1's moments shows no margin in any of the 16 cells.
- "Closed, no margin" means **no margin demonstrated with the free data**; it does not mean a margin is excluded: the
  priced move is an estimate, not an option price (`RAPPORTO_FASE_C.md:29-30`), and with 27 % realised power "does not
  beat the control" is an interval, not a full-power no (`RAPPORTO_FASE_C.md:34-35`).
- It does not test true option prices at entry, entry spreads (not measured), short-volatility structures (condors,
  butterflies) or options on other underlyings. Option commissions were not added to the cost file
  (`RAPPORTO_FASE_C.md:107-108`).
