---
ledger_campaigns: ["quadro_ricerca · finale B6 (anticipo del roll, esplorazione)", "quadro_ricerca · finale funding contrarian"]
period: 2026-10-06..2026-10-06
instruments: [13 CME commodity futures of the S&P GSCI (CL, RB, HO, NG, GC, SI, ZC, ZS, ZW, KE, LE, GF, HE), BTC spot (Paxos via IBKR)]
verdict: "B6: effect absent in 2011-2018, confirmation not opened; funding contrarian: passes exploration, non confermato [not confirmed]"
original_report: quadro_ricerca/risultati/finale/B6_RAPPORTO.md · quadro_ricerca/risultati/finale/BUCHI_APERTI_RAPPORTO.md
original_verdict: inside the report (audit of all verdicts in quadro_ricerca/risultati/finale/AUDIT_FINALE.md)
sealed_plan: quadro_ricerca/PREREG_FINALE.md, seal sha256 463365482ed87a3bcd92195ece6c4db17a316783c24abf5855a67b1792a37e5d (quadro_ricerca/docs/prereg_seals/PREREG_FINALE.sha256)
---

# Final delegation of 6 October: commodity roll front-running (B6) and funding contrarian on BTC

## Question

Two "open holes" left by earlier October work: (B6) does front-running the S&P GSCI roll (Mou 2010) still earn a net
return on CME commodity futures? (Funding) does a contrarian long/flat rule on BTC, driven by Binance funding rates,
survive a one-time confirmation on a window never read for that rule? The same delegation closed two other holes
without a test: ORB on natural gas (its best variant had already failed exploration) and a 20-future trend portfolio
(not executable at 10 000 CHF) (`quadro_ricerca/risultati/finale/BUCHI_APERTI_RAPPORTO.md:27-36`).

## What was pre-registered

- One sealed plan for the delegation, committed with the scripts before any return was computed; one confirmation
  read only for a rule that passes exploration; period after 2025-09-28 closed (`quadro_ricerca/PREREG_FINALE.md:3-5`).
- **B6**: Mou's parameters, no optimisation; placebo null with roll dates shifted at random by ±5-15 business days,
  1 000 repetitions, seed 42. Criteria: (1) IC95 of the net Sharpe above zero; (2) placebo p < 0.05; (3) correlation
  with the equal-weight long < 0.3; (4) net positive in at least 2 of 3 thirds and 2 of 3 sectors; (5) net positive with
  doubled costs; Holm on B6.1 and B6.2. Exploration 2011-01-01 → 2018-12-31; confirmation 2019-01-01 → 2025-09-26
  only if 1-5 pass (`PREREG_FINALE.md:33-42`).
- **Funding**: long BTC from the next day's close when the 90-day z-score of the 7-day mean Binance funding is below
  −1, flat otherwise; null of 1 000 circular shifts of the position series; criteria 1-5 as B6 with criterion 3
  "correlation with long BTC < 0.3 or excess Sharpe above long BTC". Exploration = the earlier screening window (to
  2023-09-27); confirmation 2023-09-28 → 2025-09-26, never read for this rule (BTC and funding had been read by other
  rules, declared) (`PREREG_FINALE.md:43-53`).
- No power calculation is written in the plan for either rule.

## What was run

B6.1 (10-day tranche) and B6.2 (5-day tranche) on 13 CME commodities with measured calendar spreads (1-tick floor per
leg) plus commissions (`quadro_ricerca/risultati/finale/B6_RAPPORTO.md:11-16`); funding rule at IBKR Paxos costs of
0.18 % per side (`BUCHI_APERTI_RAPPORTO.md:11-13`). Ledger: 2 rows each, all with a p-value
(`pipeline_pulita/research/ledger_riconciliazione.md:116`).

## Result

**B6, exploration 2011-2018** (`B6_RAPPORTO.md:20-30`):

| | B6.1 | B6.2 |
|---|---|---|
| gross Sharpe | −0.09 | −0.44 |
| net Sharpe [IC95] | −0.99 [−1.68; −0.34] | −1.98 [−2.74; −1.23] |
| net per year / doubled costs | −1.4 % / −2.4 % | −1.7 % / −2.7 % |
| p against the placebo | 0.15 | 0.81 |
| criteria passed | only 3 | only 3 |

Mou reports +0.31 % a month gross (Sharpe 2.75) for 2000-2010; here −0.01 % for B6.1 (`B6_RAPPORTO.md:32-35`). The
2000-2010 replication was not possible with the archived data (`B6_RAPPORTO.md:40-41`). Confirmation not opened
(`B6_RAPPORTO.md:39`).

**Funding contrarian** (`BUCHI_APERTI_RAPPORTO.md:15-25`):

| | exploration 2019-12-14 → 2023-09-27 | confirmation 2023-09-28 → 2025-09-26 (one read) |
|---|---|---|
| excess Sharpe over T-bill [IC95] | 1.12 [0.27; 1.87] | 0.22 [−0.90; 1.45] |
| long BTC, same period | 0.82 | 1.62 |
| p against the null | 0.034 | 0.77 |
| time in position | 18 % | 20 % |
| criteria 1-5 | all | only 5 |

## Verdict and by whom

Both outcomes are written inside the reports; there is no separate validator verdict and no model/effort is recorded
for these rows (`ledger_riconciliazione.md:35-39`). B6: "the effect described by Mou for 2000-2010 is no longer there
in 2011-2018" (`B6_RAPPORTO.md:3-4`). Funding: "non confermato" [not confirmed] (`BUCHI_APERTI_RAPPORTO.md:25`).

The same delegation audited all verdicts of the `quadro_ricerca` line (read-only code review on 2026-10-06 plus
reruns): no verdict moved from failed to alive, one undeclared error changed a criterion (the null of S2 weekly options
in the eight-strategies campaign: p from 0.001-0.004 to 0.16-0.51), and 10 key verdicts rerun from their commits
matched (`quadro_ricerca/risultati/finale/AUDIT_FINALE.md:3-5, 46, 59-64`).

## Errata affecting it

None specific to B6 or the funding rule is listed in the audit table; the audit's error classes and corrections are in
`AUDIT_FINALE.md:11-57`. Declared limits: the funding confirmation window is virgin for this rule only, since BTC and
funding had been read by other rules (`PREREG_FINALE.md:52-53`).

## What it does and does not show

- It shows that, with Mou's parameters and measured CME calendar-spread costs, roll front-running on these 13
  commodities lost money in 2011-2018 and its true roll dates did not beat shifted dates.
- It shows a BTC funding rule that passed a sealed exploration and then failed its single confirmation read, mainly
  because it stayed out of a rising market.
- It does not test the 2000-2010 period, the micro MCL version, or any other parameterisation of either rule.
