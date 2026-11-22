---
ledger_campaigns: ["gold_prediction registry · EXT_OPZIONI_MAGNITUDO", "gold_prediction registry · EXT_SHORT_ANATOMIA"]
period: 2026-09-14..2026-09-14
instruments: [gold options on futures (OG) with MGC/GC events; ES, GC, BTC (daily, short leg); MGC, MBT (1-minute, intraday hours)]
verdict: "EXT_OPZIONI_MAGNITUDO FALSIFIED; EXT_SHORT_ANATOMIA INCONCLUSIVE (descriptive, no rule)"
original_report: gold_prediction/docs/DELEGA3_LSTM_MAGNITUDO_E_SHORT_VERDETTO_20260914.md
original_verdict: inside the report
sealed_plan: not pre-registered (descriptive tracks; "no p-value spent", report line 15)
---

# Delegation 3: can predicted magnitude pay for bought options? Can the rejected short leg be rescued?

## Question

Track A: is there a condition or horizon in which the magnitude predicted by the model outputs exceeds the real
cost of an at-the-money straddle on gold? Track B: the short state of the M5 regime filter had been rejected; can it be
integrated on top of the certified long by excluding regimes or hours?
(gold_prediction/docs/DELEGA3_LSTM_MAGNITUDO_E_SHORT_VERDETTO_20260914.md:10-13)

## Pre-registration

Not pre-registered. The certified long system was a fixed base: parameters, config and its holdout untouched
(lines 3-4). No p-value spent, no new parameter (line 15). Track A was run on the magnitude outputs that actually
exist, because on 2026-09-11 the LSTM "amplitude head" had been found not to exist (column equal to 2 x ATR):
a causal LightGBM quantile model of magnitude (1 997 events with prediction), `lstm_pivot_prob`, and the `atr_pct`
baseline (lines 22-26).

## What was run

- A1: economic target from measured option bid/ask quotes on 2 321 LSTM events x 2 expiries, 2025-05 to 2026-05
  (line 28).
- A2: true P&L of a straddle buyer (buy at ask, sell at bid after 60 bars), overall and by decile of each predictor
  (lines 37-52).
- B1: anatomy of the short leg alone (vol-targeted exposure, no costs, M5 window before 2024-06) on ES, GC, BTC, and
  intraday hours on certified 1-minute data 2024-06 to 2026-05 (lines 76-105).

## Result

Track A (gold_prediction/docs/DELEGA3_LSTM_MAGNITUDO_E_SHORT_VERDETTO_20260914.md):

- The round-trip bid-ask spread of the ATM straddle (T1, about 34 h to expiry; T2, about 64 h) was measured on the
  vendor's option quotes (Databento) and is not republished here, nor is the break-even move built from it (implied
  move plus spread). The break-even was larger than the median realised 60-bar move of the underlying, 0.187 % (T1)
  and 0.190 % (T2) (lines 32-33).
- Buyer's mean P&L per contract per event -1 228 USD [95 % CI -1 485; -972] (T1) and -1 139 [-1 335; -943] (T2);
  6-7 % of events positive; at mid (zero spread) not different from zero (values omitted: with the figures above they give
  the spread measured on vendor quotes) (lines 41-43).
- By decile, the top decile of every predictor loses more: -6 234 (magnitude model), -4 114 (`lstm_pivot_prob`),
  -5 609 (`atr_pct`) USD per contract, CIs excluding zero (lines 50-52). The predictors see the move (rho 0.25-0.34)
  only as much as the option market already prices it; `lstm_pivot_prob` correlates with the move less than ATR does
  (lines 55-58).

Track B (same file):

- ES: short leg P&L -14.0 % over 390 short days; the underlying rose +9.1 % in the 63 days after short entries
  (lines 78-82).
- GC: -3.9 % over 1 034 short days; +26.7 % in the 2013-15 bear market, negative in every other year (lines 85-88).
- BTC: -37.1 % over 453 short days; a pattern (young bear positive, old bear strongly negative) on only three
  episodes, not shared by ES and GC (lines 90-96).
- Intraday: zero short-state days on gold in the 1-minute window; on bitcoin the downside concentrated in 13-20 UTC
  (-5.7 bp per day gross) while opening and closing a daily MBT short costs more [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (lines 99-104).

## Verdict

Given by the session that ran the delegation (not the three-role validator), written into the registry on 2026-09-14:
`ext_lstm_magnitudo_opzioni_compratore` FALSIFIED (state `failed`), track closed at A2: "magnitude = not monetisable
with bought options" (lines 60-66); `ext_short_anatomia_b1` INCONCLUSIVE (state `exploratory`): no rule could be
pre-registered (lines 107-114, 148). Per-asset table: ES no, GC no, BTC no as an overlay (lines 139-143)
(gold_prediction/config/strategies/registry.json#strategies.ext_lstm_magnitudo_opzioni_compratore,
#strategies.ext_short_anatomia_b1).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. The plan of track A had to be changed before running
because the LSTM amplitude head did not exist (lines 22-26). The 1-minute block used for the intraday short analysis
is declared as consumed for the long/short family (line 98-99).

## What it shows and what it does not

- Shows: buying ATM straddles on gold futures options at model events loses the round-trip spread; where predicted
  magnitude is highest, implied volatility and spreads widen first, so losses grow. Short legs on ES and GC lose in
  every causal class tested.
- Does not show: anything about selling volatility at events (explicitly left open, line 67-68), nor a test of a
  "young bear" bitcoin short, which would need many more bear episodes (lines 111-114).
