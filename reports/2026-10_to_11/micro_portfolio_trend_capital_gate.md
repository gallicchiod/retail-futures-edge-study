---
ledger_campaigns: []
period: 2026-11-15..2026-11-15
instruments: ["micro and small futures with a usable entry in the cost file (equity, metals, energy, FX, agriculture, rates)"]
verdict: "Cancello del capitale: NON PASSA [capital gate: does not pass], for both conditions; point B (sealed plan) not started"
original_report: pipeline_pulita/research/tendenza_portafoglio_micro/A_CANCELLO_CAPITALE.md
original_verdict: "inside the report (gate computed by the proposer; no validator verdict, no data run)"
sealed_plan: "none (the gate precedes any plan; script a0_cancello.py → A0_CANCELLO.json, assumptions a0_ipotesi.json)"
---

# Multi-day trend on a portfolio of micro futures: the capital gate (2026-11-15)

## Question

After accepting the NO of the MNQ night, the author's delegation of 2026-11-15
(`pipeline_pulita/docs/DELEGA_TENDENZA_PORTAFOGLIO_MICRO_20261115.md`) opened one more line: multi-day trend following,
long and short, on a portfolio of micro futures, with rate futures admitted as a third asset class. Before any return
data, a **capital gate** (point A): for 10, 15, 25 and 50 thousand CHF, how many micro contracts and how many asset classes
fit while respecting the risk per position, and what power a single system test would have with realistic correlations.
The delegation fixed the stop rule: if at 15 000 CHF power is below 60 % or fewer than 3 classes fit, stop with a
"capital needed" table.

## What was pre-registered

The gate itself was fixed by the delegation (thresholds: ≥ 3 classes and ≥ 60 % power at 15 000 CHF). The system test
it would have protected (point C, never written as a sealed plan) had five conditions: net > 0 after costs, majority of
positive years, beats always-long at equal risk, beats chance with p < 0.05, maximum drawdown within 30 % of capital
(delegation, point C).

## What was run

Only a simulation of capacity and power, no strategy return, no price row opened, no purchase
(`A_CANCELLO_CAPITALE.md:3-8`). Proposer on Opus 5.5 (effort high); cost check passed at the head of the script; 1 000
simulations per cell (400 in the grid), 176 s on 12 processes (same lines). Simulated, not historical returns; a
uniform per-instrument Sharpe; the contract size uses the cost file's reference price, a vendor price after 2024-01-01,
used without being printed — the same declared exception as the alternatives table (`A_CANCELLO_CAPITALE.md:49-52`).

## Result

At 15 000 CHF (target volatility τ 10 %), `A_CANCELLO_CAPITALE.md:10-17`:

| quantity | value | threshold |
|---|---|---|
| asset classes that fit | **2** (agriculture and FX) | ≥ 3 |
| power of the p < 0.05 condition alone, Sharpe 0.25 per instrument, correlation 0.2 / 0.3 | **17 % / 15 %** | ≥ 60 % |
| power of the whole five-condition YES, same assumptions | 12 % / 12 % | ≥ 60 % |
| most favourable case tried (Sharpe 0.35, correlation 0.1) | p 36 %, YES 26 % | ≥ 60 % |

- Robustness: at 15 000 CHF the classes stay at 1 or 2 in 204 of 216 combinations of target volatility, instrument
  volatility, exchange rate, selection rule and correlation; with zero costs power stays at 30 %; with 30 years of data
  the p alone rises to 25 % but the whole YES falls to 5 % because drawdown grows with the window
  (`A_CANCELLO_CAPITALE.md:19-23`).
- The four capitals (base case): 1 class at 10 000 CHF, 2 at 15 000 and 25 000, 3 only at 50 000 CHF; power of the p
  8 %, 17 %, 23 %, 26 % (`A_CANCELLO_CAPITALE.md:29-34`).
- Drawdown constraint: at τ 10 % the median 15-year drawdown is already about 33-37 % of capital; respecting the 30 %
  limit needs τ ≈ 6-7 % (the proposer's estimate), which shrinks every capital to about 70 % of itself
  (`A_CANCELLO_CAPITALE.md:141-148`).
- **Capital needed** (`A_CANCELLO_CAPITALE.md:161-176`): ≥ 3 classes from 30 000-40 000 CHF (20 000 CHF if the missing
  rate-future cost entries were added); power of the p ≥ 60 % with Sharpe 0.25 never reached up to 1 000 000 CHF (maximum
  52 %); power of the whole YES ≥ 80 % never.
- Initial margin is missing from the cost file for every instrument; with gross leverage below 2 the binding constraint is
  contract size, not margin (`A_CANCELLO_CAPITALE.md:38-40`).

## Verdict and by whom

**NON PASSA** [does not pass], for both conditions; **point B does not start** (`A_CANCELLO_CAPITALE.md:10`, `:25`).
Computed by the proposer; there was no validator verdict because no test ran. The three options written for the author
were: stop here (the prudent proposal), paper forward from 2026-12-01 without a statistical test (power 16-30 % at 3
years), or more capital (at least 30 000-40 000 CHF for 3 classes, but no reasonable capital brings the whole YES to 60 %
with Sharpe 0.25) (`A_CANCELLO_CAPITALE.md:237-245`). The research was closed on 2026-11-16 before a choice was taken
(`pipeline_pulita/docs/PIANO_PROGETTO.md:12`).

## Errata affecting it

None recorded in the errata file. Procedure declarations (`A_CANCELLO_CAPITALE.md:211-235`): the proposer had opened, on
2026-11-14, three files containing trend-family metrics (a September trend rule, a multi-asset carry confirmation, an
October strategy decision), and on 2026-11-15 saw a per-class carry metric while reading a requested passage; none enters
any computation here. Windows never read: before 1990 for FX, Treasuries, grains and silver; VX quotes 2020-01 → 2025-09;
the future from 2026-12-01. Everything else from 1990 to 2025-09 is consumed for the trend family.

## What it does and does not show

- It shows that, with the house test rule (a single five-condition system test at ≥ 60 % power) and the contract sizes
  of the micro futures with a usable cost entry, a trend portfolio is not examinable at 10 000-15 000 CHF: too few classes
  and power below 20 %.
- It does not test whether trend following earns anything: no return series was computed. The power figures rest on
  assumed Sharpe ratios and correlations, and the proposer notes the computation is optimistic on per-instrument Sharpe
  and on costs (`A_CANCELLO_CAPITALE.md:226-234`).
