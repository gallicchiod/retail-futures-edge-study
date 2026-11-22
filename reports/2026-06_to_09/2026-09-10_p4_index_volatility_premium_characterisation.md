---
ledger_campaigns: ["gold_prediction registry · P4"]
period: 2026-09-08..2026-09-10
instruments: [CBOE benchmark indices PUT, BXM, BXMD, PUTY, CNDR, BFLY, CMBO, WPUT, CLL, BXN; VIX family; SPX total return]
verdict: "exploratory / INCONCLUSIVE (unconditional premium alpha); failed (defined-risk condor/butterfly live); exploratory, not executed (conditional VRP)"
original_report: gold_prediction/docs/audit/P4_M0_VRP_CARATTERIZZAZIONE.md
original_verdict: inside the report
sealed_plan: not pre-registered (declared descriptive stage M0; the document specifies what a later prereg must contain, §12.4)
---

# P4 — The structural volatility risk premium on US equity indices: an M0 characterisation

## Question
Before spending money on option chains: does the index volatility risk premium (VRP) exist in free public data,
does it translate into returns beyond equity beta, does a defined-risk version survive live, and could a
retail account of 20-100 thousand USD access it?
(gold_prediction/docs/audit/P4_M0_VRP_CARATTERIZZAZIONE.md:1-14, :17-27)

## Pre-registration
Not pre-registered. The document states plainly that it is descriptive, declares no edge and passes no gate; any
claim of edge would need a prereg written after it (P4_M0_VRP_CARATTERIZZAZIONE.md:5-10). Its §12.4 lists what that
prereg must contain. No campaign-level null or multiple-testing family.

## What was run
Free daily data for ten CBOE option-strategy benchmark indices (which *are* the strategies, not proxies), the VIX
term structure, VVIX, SKEW, S&P 500 total return and T-bills; data-quality audit (two defects would have been fatal:
corrupted index data from one public source on tail days, and a sparse pre-2007 file from the index provider);
performance, crisis behaviour, alpha/beta regressions with Newey-West errors, bootstrap power, live versus
back-filled history (P4_M0_VRP_CARATTERIZZAZIONE.md:39-172, :345-472, :511-545).

## Result
- The premium exists as an implied-minus-realised spread: +4.05 volatility points on average, positive on 85.3 %
  of days over 36 years (P4_M0_VRP_CARATTERIZZAZIONE.md:21).
- It is mostly equity beta: PUT excess 6.29 %/year, of which 75.8 % beta; alpha +1.36 %/year with CI [-0.94, +3.66]
  (P4_M0_VRP_CARATTERIZZAZIONE.md:22, :353, :367-376). Zero of 9 series have an alpha CI excluding zero
  (P4_M0_VRP_CARATTERIZZAZIONE.md:363-365).
- A passive mix 0.577 S&P total return + 0.423 T-bill gives Sharpe 0.503 against 0.527 for PUT, with a better
  drawdown; paired bootstrap over 30 years, Sharpe difference +0.020, CI [-0.196, +0.275]
  (P4_M0_VRP_CARATTERIZZAZIONE.md:23, :591-593).
- Live versus back-filled history: the defined-risk condor (CNDR) has Sharpe -0.035 over 11.7 live years (+0.444 in
  the back-fill) and the butterfly (BFLY) -0.299 (+0.271 back-filled) (P4_M0_VRP_CARATTERIZZAZIONE.md:521-522, :531-533).
- Power: for a true Sharpe of 0.5, 25 years give 68 % power; at Sharpe 0.3, 50 years give 54 %
  (P4_M0_VRP_CARATTERIZZAZIONE.md:461-462).

## Verdict
"P4 moves from INSUFFICIENT EVIDENCE to CHARACTERISED WITH LOW PRIOR"; recommendation not to buy option chains for
ES, and one open question left for free data: a conditional VRP rule on VIX term structure, VVIX and SKEW
(P4_M0_VRP_CARATTERIZZAZIONE.md:615-629). Written by the research session (no validator). Registry: unconditional
alpha `exploratory` / INCONCLUSIVE; CNDR/BFLY defined-risk live `failed`; conditional VRP `exploratory`, not executed
(pipeline_pulita/research/ledger.csv:668-670). The conditional test was not run within this campaign.

## Errata affecting it
- Data defects found and corrected before conclusions: corrupted public index prices on tail days, a sparse
  pre-2007 provider file that a rows-per-year check did not detect, a permanent level break in CLL, an isolated print
  in BFLY (P4_M0_VRP_CARATTERIZZAZIONE.md:95-160). CLL conclusions are excluded as defective (:610).
- No costs from COSTI_IBKR.json are involved (index total returns; ETF tracking gaps measured separately).
- No entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns this campaign.

## What it shows and what it does not
On 30-40 years of public index data, selling index volatility earned a large raw premium that is mostly
compensated equity beta; net of beta its alpha is not distinguishable from zero, and the two defined-risk index
designs lost money once they were live. It does not show that the premium is dead, that no conditional rule works
(none was tested), or anything about strikes other than the benchmarks (no option-chain data)
(P4_M0_VRP_CARATTERIZZAZIONE.md:600-611). It concerns US equity indices, not gold.
