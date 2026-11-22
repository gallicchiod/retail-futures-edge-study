---
ledger_campaigns: ["gold_prediction registry · REGIME_GIORNALIERO"]
period: 2026-09-18..2026-09-18
instruments: [ES, GC, BTC]
verdict: FALSIFIED (registry status failed)
original_report: gold_prediction/docs/research_reports/REGIME_DAILY_LONG_ASSET_20260918.md
original_verdict: gold_prediction/docs/VERDETTO_REGIME_DAILY_LONG_ASSET_20260918.md
sealed_plan: gold_prediction/research/proposals/regime_daily_long_asset_DISEGNO.json (hashed before the run; sha256 50b6e962efa47f26bf7bdcf6ffa92dbc92f65780f18a7d80ed95b568b2f9275d computed on the current file, the verdict quotes the prefix 50b6e962)
---

# Regime filter and short leg on the long-per-asset system, daily scale, long history

## Question

Can a regime detector improve the certified long-per-asset system by stepping out (or going half, or short) in
recognised bear regimes, and can a short leg in those regimes add money? A previous mandate (5, 13/09) had tested one
detector and one response at the same scale and found FALSIFIED; this campaign widened it to 13 detectors x 3
responses x 3 assets = 117 cells (gold_prediction/docs/VERDETTO_REGIME_DAILY_LONG_ASSET_20260918.md:3-6).

## Pre-registration

Design file hashed before the run (…:6-7). Engine = the certified long-asset engine (baseline reproduced with zero
difference from the certificate). Test window = the whole history on disk up to 2024-05-31, no parameter chosen on
the data; holdout 2024-06 to 2026-05 never read (maximum timestamp in the metrics 2024-05-31, verified); data from
2026-06 never served (…:7-10). Responses: long/flat, long/half, long/short; step 4 "recognise the drawdowns" and step 5
"short leg in recognised regimes".

## What was run

117 cells on ES, GC and BTC daily, with BH at 5 000 draws per asset, a timing null and a decomposition into volatility
and timing effect. Veto by the validation agent: 117/117 cells reproduced with rewritten code, causality checked on
720/720 items (gold_prediction/research/runs/regime_daily_long_asset/VALIDAZIONE_REGIME.md, cited at …:10-11).

## Result

Source: gold_prediction/docs/VERDETTO_REGIME_DAILY_LONG_ASSET_20260918.md:13-22.

- Filter vs baseline (117 cells): 0 with 90 % CI of delta-Sharpe > 0; 0 survivors of BH per asset (minimum p 0.083).
  In 117/117 the arithmetic mean of the filter's net is below the base: every positive delta-Sharpe is volatility
  reduction, not timing. The base earns positive returns on the days the detectors call "bear" (minimum +0.003 %/day on
  ES and GC, +0.042 on BTC).
- Long/flat: FALSIFIED with power >= 0.8 at the high effect.
- Long/half: +0.25 excluded on 26/26 ES/GC cells; on BTC the best cell (moving-average cross, p 0.087) passes the
  timing null but its decomposition is 100 % volatility effect, i.e. the same information as the volatility target.
- Long/short: 39/39 below the base; upper end of the 90 % CI <= +0.53 everywhere.
- Step 4 (recognising drawdowns): with the effective exposure (month end + 2 days) no detector exits the 2020 ES
  drawdown in time; on GC 2011-15 some reduce the damage but increase it in 2020-22 through whipsaws; on BTC the short
  crashes are invisible to all detectors.
- Step 5 (short leg in recognised regimes): short-minus-flat on "bear" days < 0 in 39/39 readings, whole 90 % CI < 0 in
  14/39 -- the asset rises on the days the detector calls bear.
- Project count: 5 181 readings, 0 surviving (…:37).

## Verdict

FALSIFIED: the pure long-per-asset system remains the best measured choice (…:13). Written by the session coordinator
after the validation agent's veto; registry status `failed` for `regime_daily_long_asset_20260918`
(gold_prediction/config/strategies/registry.json).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Defects and limits recorded in the verdict (7 lines in
gold_prediction/docs/log_errori_agenti.md) (…:31-37):
- a pre-seal reading by the coordinator of 5 GC long/flat cells, declared in the design (grid unchanged, 4/5 negative);
- the delay was first measured on the daily state rather than on the effective exposure (corrected by the veto);
- "recognises" was satisfied without a transition by detectors already in bear state; the HMM bear label was inverted
  on the realised data and 37 EM fits did not converge;
- empirical standard errors above analytic ones in cells with a large bear share (32/117 below power 0.8);
- ES 2008 not on disk.

## What it shows and what it does not

- Shows: at monthly rebalancing on daily data, regime filters on ES, GC and BTC did not improve the mean return of the
  volatility-targeted long position; short bears pass before the filter acts and long bears are paid back in whipsaws
  (…:26-29).
- Does not show: results on the 2024-06 to 2026-05 holdout (never read), intramonth execution of a filter, or other
  assets. 32 of 117 cells are below power 0.8: there, "not detected" rather than absent.
