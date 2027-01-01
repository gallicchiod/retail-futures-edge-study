---
ledger_campaigns: ["quadro_ricerca · famiglie_20261002 (tredici famiglie, esplorazione < 2022-01-01)"]
period: 2026-10-02..2026-10-03
instruments: [6B, 6E, 6J, 6S, BZ, CL, ES, GC, HG, HO, NG, NQ, RB, RTY, SI, ZB, ZC, ZN, ZS, ZW, BTC, crypto pairs vs BTC]
verdict: "0 PASSA; 273 FALSIFICATA (falsified), 842 NON RILEVABILE (not detectable), 12 without any position (erratum 95), 12 NON TESTATA (not tested) — cost-amendment verdict"
original_report: quadro_ricerca/risultati/famiglie_20261002/RAPPORTO_FINALE.md
original_verdict: quadro_ricerca/risultati/famiglie_20261002/costi_emendamento/MAPPA_VERDETTI.md
sealed_plan: "quadro_ricerca/PREREG_FAMIGLIE_ESPLORAZIONE.md (sha256 55bb2edbe27a78e28fb8f73f3e2d2db519b289f83c30facdf93d97ba0d9db79c, commit 9fedb36); amendments quadro_ricerca/PREREG_FAMIGLIE_EMENDAMENTO_COSTI.md (sha256 bdf68236d411c5d79d5fb36665afbdcd1257d9809a5b33c18243678afb464890, commit 62e2c87) and quadro_ricerca/PREREG_FAMIGLIE_EMENDAMENTO_ESECUZIONE.md (sha256 7d0e6ff7986a852f5b87b0dfebae995dfb909c108f62d9f51eca59659a34d69e, commit dd11172)"
---

# Thirteen families of classic long/short and selective rules (exploration before 2022)

## Question

Do the classic rule families of the literature (time-series trend, Donchian breakouts, carry, basis momentum, COT
positioning, intraday momentum, opening-range breakout, EIA announcements, calendar effects, mean reversion,
compression/breakout, spreads, cross-sectional rules) give a net margin after retail costs on CME futures and on crypto
pairs, in an exploration window ending 2021-12-31, that survives a null, the always-long benchmark and multiplicity?

## What was pre-registered

- Plan sealed before any cell on real data (`quadro_ricerca/PREREG_FAMIGLIE_ESPLORAZIONE.md:4`). Exploration from the
  start of the data to 2021-12-31; nothing after 2025-09-28 on disk (`PREREG_FAMIGLIE_ESPLORAZIONE.md:9-13`).
- Data: Databento daily continuous futures for 20 roots, 1-minute bars 2017-2025 for CL NG GC ES NQ ZN 6E BTC; crypto
  spot for the pairs; public COT and calendars (`PREREG_FAMIGLIE_ESPLORAZIONE.md:9-12`).
- Execution at the bar after the signal; costs from a single cost file per execution symbol; sizing
  min(4, 0.20 / sigma) (`PREREG_FAMIGLIE_ESPLORAZIONE.md:17-26`).
- Nulls: 1 000 random relocations of the same trades, or side-shuffled events (1 000), or 200 random rankings for the
  cross-sectional rules; always-long at equal volatility as benchmark (`PREREG_FAMIGLIE_ESPLORAZIONE.md:30-36`).
- 95 variants, 1 197 variant × asset cells, parameters taken from the literature, no variant added after the seal
  (`PREREG_FAMIGLIE_ESPLORAZIONE.md:40-42`).
- A cell PASSES only if all of: net > 0 with block-bootstrap 95 % lower bound > 0; raw null p < 0.05; beats
  always-long; Benjamini-Hochberg 10 % over all cells **and** deflated Sharpe ≥ 0.95 (trial count = cells here + 192
  earlier); stability over thirds, one-bar delay and doubled slippage (`PREREG_FAMIGLIE_ESPLORAZIONE.md:46-56`).
- Power handled per variant by a positive control on synthetic data: a failed cell is FALSIFICATA only if the positive
  control recovers the average effect in at least half of the replicas, otherwise NON RILEVABILE
  (`PREREG_FAMIGLIE_ESPLORAZIONE.md:63-71`).
- Written interpretation before data: if nothing passes, "for this base and these costs the classic rules give no
  margin"; FALSIFICATA families are closed, NON RILEVABILE ones are not (`PREREG_FAMIGLIE_ESPLORAZIONE.md:98-100`).

## What was run

1 139 cells were run on 2026-10-02/03 (ledger). Three cost versions were computed with identical rules, nulls and
criteria: hypothetical cost, measured half-spread only, and the **cost amendment** (fee + max(measured half spread,
1-2 tick floor)), sealed after the first two verdicts had been seen (both 0 passes) and declared to be the only one that
counts (`quadro_ricerca/PREREG_FAMIGLIE_EMENDAMENTO_COSTI.md:8-13`, `:59-66`). A second amendment executed daily rules
at the main-session open instead of the evening reopen and added one equal-weight portfolio test per family, Holm over
14 families (`quadro_ricerca/PREREG_FAMIGLIE_EMENDAMENTO_ESECUZIONE.md:15-50`).

## Result

- Cost-amendment verdict: **1 127 cells assessed out of 1 139**; deflated-Sharpe trial count 1 319; NON RILEVABILE
  854, FALSIFICATA 273, NON TESTATA 12 (`quadro_ricerca/risultati/famiglie_20261002/costi_emendamento/MAPPA_VERDETTI.md:3-11`). Of the
  854, 12 never opened a position: 842 not detectable (erratum 95).
- Cells passing each criterion alone: c1 17, c2 101, c3 332, c4 **0**, c5 184 (`costi_emendamento/MAPPA_VERDETTI.md:15-21`).
  101 cells have a raw p < 0.05, against about 56 expected by chance among the 1 115 with a position; 40 of them are in the
  breakout family. The cells are correlated, and a low p here often means losing less than chance (erratum 97).
- No finalist, confirmation not opened (`costi_emendamento/MAPPA_VERDETTI.md:218-220`).
- Main-session execution: same states (0 / 273 / 854 / 12), c1 13, c2 98, c3 379, c4 0, c5 254
  (`quadro_ricerca/risultati/famiglie_20261002/RAPPORTO_PUNTI_1_4.md:21-24`).
- Family portfolios: **no portfolio passes** under either execution; E and G (evening) and G (main session) beat their
  null with Holm p 0.014 but with **negative** net, i.e. they lose less than chance
  (`RAPPORTO_PUNTI_1_4.md:52-72`). Example: family A trend portfolio −9.1 % a year at the evening execution, +0.1 % at
  the main-session open, Holm p 1.00 in both (`RAPPORTO_PUNTI_1_4.md:56`).
- Gross margin exists in the opening-range breakout family (positive gross per trade almost everywhere, below cost);
  the best NQ cell had +4.2 bps gross and a positive net per trade [omitted: cost computed on vendor quotes; order of magnitude in the report, section 5b] (`quadro_ricerca/risultati/famiglie_20261002/RAPPORTO_FINALE.md:45-55`;
  these per-trade figures come from the earlier cost version).

## Verdict and by whom

No PASSA cell, no finalist. The verdict is the deterministic map of the sealed states, written by the executing
session (`costi_emendamento/MAPPA_VERDETTI.md`); no separate validator verdict exists for this campaign. The model and
effort that produced it are not recorded (`pipeline_pulita/research/ledger_riconciliazione.md:35-39`).

## Errata affecting it

- **The final report quotes the superseded counts.** `RAPPORTO_FINALE.md:9-16` (1 133 assessed, 263 FALSIFICATA, 870
  NON RILEVABILE, 6 NON TESTATA) matches the hypothetical-cost file, not the cost-amendment verdict that counts
  (`pipeline_pulita/research/ledger_riconciliazione.md:316-319`). The ledger uses the amendment.
- **Family E (COT) was never tested in the earlier verdicts**: COT availability dates fall on Saturdays and the
  realignment kept 43 of 1 027 reports, so the rule never opened a position; all 114 E cells had net exactly 0. Fixed
  and recomputed in all four cost/execution versions; verdict unchanged, 0 E cells pass
  (`RAPPORTO_PUNTI_1_4.md:6-16`).
- Design issues caught before or during the run: a look-ahead in one variant removed before the seal; 2022-2025
  outcomes inside the null of event families, fixed before reading F and G; degenerate one-sided null replaced;
  positive control re-tuned on net (`RAPPORTO_FINALE.md:73-82`).
- Resolution limit: with 1 001 null draws the minimum p (0.001) is above the rank-1 BH threshold (0.000088), so
  criterion 4 was barely reachable (`RAPPORTO_FINALE.md:80-82`).
- Count mismatch: 1 197 declared cells vs 1 139 in the files (four cross-sectional variants are one portfolio cell
  each) (`pipeline_pulita/research/ledger_riconciliazione.md:313-315`).
- The official IBKR cost recheck of 2026-10-09 left the verdict unchanged (0 / 1 133)
  (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:53`).

## What it does and does not show

- It shows that, on these 20 futures roots and crypto pairs, with these execution rules and IB retail-level costs, none
  of the 95 literature variants passed the five sealed criteria before 2022.
- 273 cells are FALSIFICATA: the positive control said an average effect would have been found. 854 are NON
  RILEVABILE: an effect of the size assumed would not have been detected (short 1-minute history, few trades in slow
  trend rules); for those families the question is **not closed** (`RAPPORTO_FINALE.md:60-69`).
- The 2022-2025 window was not used and remains unread for HG, 6S, RB, HO, BZ only (`RAPPORTO_FINALE.md:70-71`).
- It does not test portfolio construction as practised by trend funds (no volatility targeting of the family
  portfolio) (`quadro_ricerca/risultati/famiglie_20261002/RAPPORTO_PUNTI_1_5_BIS.md:81`).
