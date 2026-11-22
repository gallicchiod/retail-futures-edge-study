---
ledger_campaigns: ["quadro_ricerca · sizing_long parte 1 (segnali esistenti)", "quadro_ricerca · sizing_long parte 2 (sizing mensile della letteratura)", "quadro_ricerca · sizing_long parte 3 (ingresso sui minimi)"]
period: 2026-10-06..2026-10-06
instruments: [ES, GC, BTC (hourly, part 1), US equities, world equities, gold, BTC (monthly, parts 2-3)]
verdict: "no rule passes in exploration (parts 1, 2, 3); confirmation not opened"
original_report: quadro_ricerca/risultati/sizing_long/SIZING_RAPPORTO.md · quadro_ricerca/risultati/sizing_long/INGRESSO_MINIMI_RAPPORTO.md
original_verdict: inside the report
sealed_plan: quadro_ricerca/PREREG_SIZING_LONG_P1.md (seal sha256 26587554900f349260cd04e9548eb68b3bb717c5508c0b260d87aa5d8c02805a) · quadro_ricerca/PREREG_SIZING_LONG_P23.md (seal sha256 82fa8f28eb7663b8e6a267c4d62ab280f0d1d0c3c5fa858d4fe9b4e1777cd040), both in quadro_ricerca/docs/prereg_seals/
---

# Sizing on a long base (parts 1-3), October 2026

## Question

Can the size of a long position be improved by signals? Part 1: the project's existing hourly "when"/"how much"
signals (a causal proxy of the LSTM signals chosen by the author) on ES, gold and BTC. Part 2: monthly volatility
sizing rules from the literature (Moreira-Muir, Cederburg et al. real-time version, Faber 10-month average). Part 3:
waiting for a 10 % / 20 % drop, or keeping half in reserve for VIX above 30, against fixed monthly instalments.

## What was pre-registered

- Part 1 (`quadro_ricerca/PREREG_SIZING_LONG_P1.md`): benchmarks B1 volatility target (EWMA of hourly returns, span
  480 hours), B2 clock only, B3 the rule's multipliers shuffled in 120-hour blocks, 1 000 repetitions, seed 42
  (lines 41-45). Criteria, all required, per rule and asset, Holm on 2 rules × 3 assets: (1) net Sharpe above B1 with
  the IC95 of the difference above zero; (2) p < 0.05 against B2 and B3; (3) drawdown not worse than B1 at equal
  volatility; (4) 1-3 true on at least 2 assets of 3; (5) difference still positive with doubled costs (lines 53-60).
  Exploration = first half of the hours; one confirmation read only for a rule that passes (line 62).
- Parts 2-3 (`quadro_ricerca/PREREG_SIZING_LONG_P23.md`): criteria per rule and asset: (1) net Sharpe above B1 with
  IC95 of the difference above zero; (2) p < 0.05 against B3; (3) drawdown not worse than B1; (4) 1-3 true on at least
  3 of 4 assets (V1, V2) or 2 of 4 (V3); (5) holds with doubled costs; Holm on 3 rules × 4 assets (lines 41-44). Part 3:
  A2, A3, A4 must beat A1 with the IC95 of the relative final-capital difference above zero (line 57).
- No power calculation is written in either plan.

## What was run

Ledger: part 1 6 rows (no p), part 2 12 rows (12 with p), part 3 9 rows (no p)
(`pipeline_pulita/research/ledger_riconciliazione.md:117`). Part 1 exploration: ES and gold 2017-01 → 2021-05, BTC
2017-12 → 2022-05 (`quadro_ricerca/risultati/sizing_long/SIZING_RAPPORTO.md:10-11`); parts 2-3: first half of each
asset's history (`SIZING_RAPPORTO.md:34-35`; `INGRESSO_MINIMI_RAPPORTO.md:7-9`).

## Result

**Part 1** (`SIZING_RAPPORTO.md:13-20`): every rule loses against B1 after costs. Net Sharpe difference against B1
[IC95]: Z1 ES −0.78 [−1.47; −0.09], Z3 ES −0.94 [−1.59; −0.32], Z1 gold −1.44 [−2.03; −0.89], Z3 gold −1.66
[−2.17; −1.17], Z1 BTC −1.16 [−1.68; −0.68], Z3 BTC −0.97 [−1.44; −0.56]. The multiplier changes 1 188-2 305 times a
year. Without costs, hourly volatility sizing adds nothing on ES (gross Sharpe 0.77 against 0.76 for fixed long) and
something on gold (0.78 against 0.59) (`SIZING_RAPPORTO.md:23-24`). Z2 ("how much") is not testable as a separate rule:
in the code its amplitude target is 2 × `atr_pct` (`SIZING_RAPPORTO.md:27`). At 10 000 CHF a single micro future
already exceeds 1× exposure, so the multipliers are not realisable with micro futures (`SIZING_RAPPORTO.md:28-30`).

**Part 2** (`SIZING_RAPPORTO.md:37-49`): V1 Moreira-Muir differs from B1 by +0.00 [−0.15; +0.14] (US 1982-2004),
+0.03 [−0.16; +0.21] (world 2003-2014), +0.07 [−0.21; +0.34] (BTC 2014-2020); V2 is worse than B1 almost everywhere;
V3 Faber works only on gold 1975-2000 (+0.56 [+0.18; +0.95], p against B3 0.041) and fails criterion 4.

**Part 3** (`INGRESSO_MINIMI_RAPPORTO.md:14-19`): no rule beats fixed instalments; for example A2 (wait for −10 %)
−2.0 % [−6.3; +1.1] on US 1982-2004 and −2.7 % [−7.6; +0.6] on world 2003-2014; the maximum drawdown on the invested
amount is similar for all rules (`INGRESSO_MINIMI_RAPPORTO.md:24-26`).

## Verdict and by whom

Written inside the reports: "Nessuna regola passa: la conferma non è stata aperta" [no rule passes: the confirmation
was not opened] for parts 1 and 2 (`SIZING_RAPPORTO.md:11, 35`) and part 3 (`INGRESSO_MINIMI_RAPPORTO.md:8-9`). No
separate validator verdict; no model or effort recorded (`ledger_riconciliazione.md:35-39`).

## Errata affecting it

The final audit of 2026-10-06 lists for part 1 active hours computed in UTC (daylight-saving time) and benchmarks
B0/B2 using quantiles of the whole period, which deflate Z3 and B2; not recomputed, since Z1/Z3 lose 0.8-1.7 Sharpe
against B1; for part 2 a confirmation would have lost the warm-up of V2/V3 (never opened). Verdicts unchanged
(`quadro_ricerca/risultati/finale/AUDIT_FINALE.md:53-54`).

## What it does and does not show

- It shows that in these exploration windows, with real costs, neither the project's hourly signals nor three monthly
  literature rules beat a plain volatility-target long, and waiting for drops did not beat fixed instalments.
- It does not test the second half of any history (confirmation never opened), nor the original LSTM signals
  themselves (a causal proxy was used in part 1).
