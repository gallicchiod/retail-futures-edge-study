---
ledger_campaigns: ["gold_prediction registry · LONG_PER_ASSET_VOL_TARGET"]
period: 2026-09-13..2026-10-09
instruments: [ES/MES, GC/MGC, BTC/MBT (withdrawn)]
verdict: "certified, deployable=false — ES passes; GC borderline (positive months exactly 50.0 %); BTC failed and withdrawn on 2026-10-09"
original_report: gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md
original_verdict: "inside the report (two errata of 2026-10-09 at its top); robustness gold_prediction/docs/VERIFICA_ROBUSTEZZA_LONG_PER_ASSET_20260914.md; frozen parameters gold_prediction/config/long_asset.json"
sealed_plan: "not pre-registered through the three-role system; rule frozen in the report (§2) before the single holdout read; certified numbers sha256 35d5a7b4ab67910ddc8eb94c165862d76b5ec39e0b62c1cc00cb8e864277b65b (gold_prediction/config/long_asset.json#certificate.sha256_numeri)"
---

# Long per asset at controlled risk (Track A): the only certified system

> Same ledger campaign, second summary: the recomputation with the official IBKR cost file of 2026-10-09 is in
> [`../2026-10_to_11/long_per_asset_ibkr_costs.md`](../2026-10_to_11/long_per_asset_ibkr_costs.md).

## Question

After a year in which every timing rule tested failed to beat simply holding the asset, the author's delegation of
2026-09-13 asked for the baseline that the data had passed to be written down and made executable: hold each asset
long, sized on its own recent volatility, and certify whether it meets a simple criterion
(`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:58-61`). It is explicitly **not an edge**: no forecast,
no timing; "deployable" means executable and documented, not an advantage found in the market (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:59-61`).
In the same delegation Track C was the long/flat/short regime filter (summarised in
`2026-09-13_m5_long_flat_short_regime_filter.md`; `gold_prediction/research/proposals/20260913_m5_regime_lungo_long_flat_short.md:3-4`).

## Pre-registration

Not pre-registered through the proposer/executor/validator system. The criterion was set by the author:
net of measured costs > 0 **and** at least half of the months positive
(`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:72-73`). The rule was frozen in the report before the
holdout was read (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:75-89`): exposure e_t = min(1.5; σ_target / σ_60,t), σ_60 the annualised standard deviation of
the last 60 daily returns; σ_target 10 % for ES and GC, 40 % for BTC; decision at the last close of the month,
position active one full day later; costs from the measured cost book on every exposure change plus rolls
(`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:80-85`). No power calculation: it is a certification of a property, not a test against a null.

## What was run

- Certified window: ES and GC from 2010-06 to 2026-05-29 (192 months), BTC from 2014-09 (141 months), holdout
  (≥ 2026-06-01) excluded (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:91-104`).
- One single holdout read on 2026-09-13, 70 trading days 2026-06-01 → 2026-09-04, rule untouched (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:131-136`).
- Robustness on 2026-09-14 without touching anything: two-year sub-periods, rolling 24-month windows, a 15-cell
  grid of σ_target × cap, costs ×1/×2/×3, bit-identity of the live decision function
  (`gold_prediction/docs/VERIFICA_ROBUSTEZZA_LONG_PER_ASSET_20260914.md:3-7, :42-77`).
- Recertification on 2026-10-09 with the official IBKR costs (see Errata).

## Result

Current certified numbers (official costs, full window, vol-target), from the second erratum of 2026-10-09
(`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:36-41`):

| asset | net cumulative | CAGR | Sharpe | positive months | cost per year |
|---|---|---|---|---|---|
| ES full | +246.76 % | 7.86 % | 0.696 | 66.7 % | 0.078 % |
| GC full | +108.16 % | 4.56 % | 0.450 | 50.0 % | 0.080 % |

The same outcome is stated in the configuration: ES "PASSA — netto +246,8 %, mesi positivi 66,7 %"; GC "AL LIMITE
(50,0 %) … il criterio «≥ 50 %» è toccato, non superato con margine"
(`gold_prediction/config/long_asset.json#certificate.esito`). Drawdowns at the 13/09 certification: ES −24.2 %,
GC −36.4 % (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:98, :100`).

- **Holdout (read once):** ES +0.7 %, GC −1.0 %, BTC +4.2 % over four months, one of them four days long
  (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:140-142`); 70 days neither confirm nor refute a monthly criterion (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:146-150`).
- **Robustness:** ES holds (7 of 8 two-year periods positive, 92 % of 24-month windows positive); GC holds to
  parameters and costs but is fragile in time (two consecutive negative two-year periods 2012-15, 37 % of 24-month
  windows negative, exactly 50.0 % positive months in every grid cell: one more negative month makes it fail)
  (`gold_prediction/docs/VERIFICA_ROBUSTEZZA_LONG_PER_ASSET_20260914.md:13-14`). Grid 15/15 on every asset; positive
  months invariant to σ_target (`gold_prediction/docs/VERIFICA_ROBUSTEZZA_LONG_PER_ASSET_20260914.md:44-51`).
- **Live decision function vs backtest:** maximum discrepancy 2.3·10⁻¹⁴ over every month end (`gold_prediction/docs/VERIFICA_ROBUSTEZZA_LONG_PER_ASSET_20260914.md:69-73`).
- **Capital:** with whole contracts, at 10 000 USD the rule is not executable as certified (the notional of one MES
  contract is larger than the account; the figure is computed from a vendor reference price and is not quoted;
  positive months would fall to 36 % for ES and 25 % for GC)
  (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:51-53`).

## Verdict

Registry entries `long_vol_target_es` and `long_vol_target_gc`: status `certified`, `deployable: false`;
`long_vol_target_btc`: `failed` (`gold_prediction/config/strategies/registry.json`, those keys). Certification
is the author's decision, not a validator verdict; `deployable` stays false until his written go-ahead, and
no live adapter exists (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:152-159`;
`gold_prediction/CLAUDE.md`, section "Stato al 2026-10-16"). The registry note for every entry repeats that the
certificate is a documented baseline, not an edge (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:157-159`).

## Errata affecting it

1. **BTC withdrawn (2026-10-09).** With the official MBT fee (2.01 USD per side instead of the 0.47 USD of the old
   cost book), positive months fall from 52.5 % to 48.2 %, below the criterion; net cumulative +2 664 % → +202 %,
   Sharpe 0.83 → 0.43. The window was not narrowed to the MBT era after the fact; MBT is also not available to retail
   clients of IB UK (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:3-13`;
   `gold_prediction/config/long_asset.json#ritirati.BTC`).
2. **ES and GC recertified (2026-10-09 evening)** with fees only from the single cost file, converted to a percentage
   with the unadjusted price of the contract actually held and the official multiplier, plus a half-tick floor on the
   spread; back-adjusted continuous series are no longer used for any notional
   (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:21-31`). The table above shows the effect: small for both.
3. The holdout record was not re-read to recompute its costs (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:54`). The 13/09 numbers file is kept byte-intact;
   each recertification is a new file with its sha in the config (`gold_prediction/config/long_asset.json#certificate`).

## What it shows and what it does not

It shows that holding ES or GC long with monthly volatility targeting, net of IB UK retail costs, met the criterion
on 2010-06 → 2026-05 for ES with margin and for GC exactly at the threshold. It does not show any predictive edge:
every timing rule tested was benchmarked against it and none beat it
(`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md:115-129`). GC is not a "pass": it touches the threshold.
The system is not deployable, has never traded, and is not executable as certified with small capital.
