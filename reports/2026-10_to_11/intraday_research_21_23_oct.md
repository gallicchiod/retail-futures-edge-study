---
ledger_campaigns: ["diagnosi del margine 22/10 · ESPLORATIVA · solo validazione", "notte 23/10 · parte C · ESPLORATIVA · solo validazione", "margine 23/10 · fase 4 cripto · ESPLORATIVA · solo validazione"]
period: 2026-10-22..2026-10-23
instruments: [GC, MGC, ES, MES, NQ, MNQ, SOLUSDT, DOGEUSDT]
verdict: exploratory, no formal verdict; advancement rule not met by any cell (47/47 margin diagnosis "non passa", 0/10 candidates in the night, 0/12 crypto cells examined for lack of power)
original_report: pipeline_pulita/docs/pipeline_pulita/diagnosi_margine/RAPPORTO_DIAGNOSI_MARGINE.md; pipeline_pulita/docs/pipeline_pulita/notte_20261023/RAPPORTO_NOTTE_20261023.md; pipeline_pulita/docs/pipeline_pulita/margine_mercati/RAPPORTO_MARGINE_MERCATI_20261023.md
original_verdict: inside the reports
sealed_plan: no pre-registration (exploratory), but the advancement rule and the three sets of readings were hashed before the numbers (seal files gold_prediction/docs/prereg_seals/regola_avanzamento__diagnosi_margine__20261022.sha256, letture__diagnosi_margine__20261022.sha256, letture__notte_parte_C__20261023.sha256, letture__margine_mercati__20261023.sha256). Rules recorded before the numbers: gold_prediction/research/proposals/20261022_regola_avanzamento_diagnosi_margine.md; gold_prediction/research/proposals/20261023_letture_notte_parte_C.md (sha 5e0ff008…); gold_prediction/research/proposals/20261023_letture_margine_mercati.md (sha 8aa603f9…)
---

# Intraday research, 21-23 October 2026: margin diagnosis, zigzag night, where the margin is

Three short exploratory deliveries that followed the falsification of the gold intraday families rev2. All three used
**validation data only** (no test period, no confirmation period), recorded their reading rules before looking at any
number, and enter the ledger as exploratory rows without p-values (counted with p = 1 in cumulative Holm)
(`pipeline_pulita/research/ledger_riconciliazione.md`, sections "Aggiunta del 22/10" and the two "Aggiunta del 23/10").

## Question

1. **Margin diagnosis (22/10).** What does a round trip cost per contract, micro against full-size; do the cells
   closest to zero become positive with full-size costs; does fading a range breakout work; and where did the "56 %"
   accuracy figure quoted in earlier campaigns come from?
2. **Night of 23/10, part C.** After fixing the zigzag indicator (errata 44), do ten new price/calendar ideas on gold
   (and one on the S&P 500) give a net edge on validation?
3. **Where is the margin (23/10).** Which markets have the smallest cost relative to their 15-minute move, and can
   free crypto order-flow data be tested with enough power?

## What was pre-registered

- **Advancement rule** (author's text, recorded before any number): a point moves to a sealed plan only if, on
  validation, the net is positive with the per-session bootstrap lower bound above zero, it is stable in at least 3 of 4
  semesters (operationalised as 9 of 12 semesters), and it beats "always long" and random same-side entries
  (`gold_prediction/research/proposals/20261022_regola_avanzamento_diagnosi_margine.md:8-15`;
  `pipeline_pulita/docs/pipeline_pulita/diagnosi_margine/RAPPORTO_DIAGNOSI_MARGINE.md:14-15`). The margin diagnosis has
  no power computation in the rule, in the readings or in its report (number check of the superseded English paper, private archive).
- **Night part C criterion**: lower bound of the micro net > 0, at least 9 positive semesters out of 12, and beat
  "always long" at the same instants; power computed beforehand, means looked at only for cells above 60 % power
  (`pipeline_pulita/docs/pipeline_pulita/notte_20261023/RAPPORTO_NOTTE_20261023.md:146-149`).
- **Crypto cells**: power computed on the train period before opening validation; criterion 1 bps net
  (`pipeline_pulita/docs/pipeline_pulita/margine_mercati/RAPPORTO_MARGINE_MERCATI_20261023.md:142-143`, `:21`); a final
  check by the validator confirmed phases 1, 2 and 4 and the ledger rows, without a verdict file (same report, line 199).
- No N or Holm family was declared for these explorations; the ledger rows are 47 + 10 + 12.

## What was run

- **Diagnosis**: costs per contract over the last year; the 8 rev2 cells rebuilt on validation (bit-identical to the
  saved validation nets, 96 comparisons out of 96) with micro and full-size costs; 39 fade-the-breakout cells on GC, ES
  and NQ (3 lookbacks × 13 market-horizon pairs); a descriptive meta-labeling pass (diagnosis report, lines 61-62,
  80-86, 112-116). Full-size costs use a 1-tick spread floor because full-size quotes were not available: an optimistic
  bound (lines 18-21).
- **Night**: corrected zigzag with six known-answer tests (6/6 pass; three fail on the old code); a bug hunt of the
  same kind over the other stateful indicators (49 known-answer tests); ten exploratory cells C1-C10 (night report,
  lines 5-20, 72-82, 119-121).
- **Margin**: ranking of 12 markets by cost/move; old validation results re-netted with taker and maker costs; free
  Binance data downloaded (20.85 GB, checksums verified); 12 crypto order-flow cells on SOLUSDT and DOGEUSDT (margin
  report, lines 80-93, 104-119, 123-127, 132-160).

## Result

- **Costs per round trip**: the diagnosis measured the median round trip of the last year for the micro and for the
  full-size contracts (per-instrument figures not republished); the full-size contracts are cheaper in basis points but
  need 62 000-114 000 CHF of capital under the PIANO_X rule (diagnosis report, lines 37-52).
- **rev2 cells on validation**: gross between 0 and +0.5 bps; micro net negative in every cell [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]; 0/12 positive semesters
  with micro costs in every cell; all 8 "non passa" even with full-size costs (diagnosis report, lines 64-78).
- **Fade the breakout**: **0 of 39 cells pass** (line 104). The two nearest cells are false friends: NQ 240 minutes
  (net positive with lower bound above zero) is beaten by "always long" at the same moments and has 8 positive semesters,
  not 9; it collects the Nasdaq's upward drift, not a rebound (lines 102, 106-108). Breakouts continue in 45-50 % of
  cases depending on market (line 113).
- **The "56 %"** was a **break-even accuracy** (the direction hit rate needed to break even at the detector's moments on
  gold), not a result; gold achieved 51.6-51.7 % against it (lines 120-127). The one achieved accuracy in that zone, NQ at
  240 minutes, 54.4 % [51.7; 56.8], fell to a margin of +0.1 when redone with the gold method (lines 129-134).
- **Zigzag**: on gold 2017-2025 the corrected code finds 19 213 pivots at 1 ATR60 against 550 with the broken code;
  42 executed ledger cells had used the broken zigzag (night report, lines 7-8, 85-89). Power for wide moves remains
  insufficient: about 28 % at 2 ATR60, 9 % at 3 ATR60 (lines 105-112).
- **Night cells**: 2 not examined for power (C8 S&P 500 VWAP, 19 %; C10 LBMA auction, 39 %); 8 measured, **0
  candidates**: gross between −0.50 and +0.46 bps per trade, micro net negative in every cell [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (night report, lines
  18-33). With the corrected zigzag, pivot columns do enter the models (1 to 4 in the top 15 at every reselection for
  C2) but do not move the gross (lines 165-168).
- **Margin ranking**: cost/move at 15 minutes is lowest for MNQ (0.037), MES (0.081) and M2K (0.120); MGC is fourth
  (0.240); best crypto SOL and DOGE (0.29-0.32) (margin report, lines 5-12). MBT is not tradable for IB UK retail
  clients (line 98).
- **Re-netted old results**: on gold 1 cell of 25 reaches +0.04 bps with maker costs; on indices many cells turn
  positive, but these are the cells that did not beat "always long" (the drift), and with last-year costs that are lower
  than over the measured period (margin report, lines 109-119).
- **Crypto cells**: **12 proposed, 0 examined**: power for 1 bps between 9 % and 28 % (margin report, lines 145-160).
  The report states this is "not measurable this way", not a "no" on order-flow information (line 167).
- **Order-flow proposal**: the margin report's single suggested next step was to buy two years of MES trades
  (2023-07 → 2025-06), quoted at 194.94 USD from Databento's free metadata (margin report, lines 23-27, 176-177). The
  night report had suggested one year of MGC trades, 27.06 USD (night report, line 35). Neither purchase was made in these
  deliveries; trade-level order flow was not measured in the project at the scale of the literature
  (the study report, section 8.4).

## Verdict and by whom

No formal verdict: exploratory work, judged against the pre-recorded rules. Outcome as written: "nessun punto passa"
(diagnosis report, line 3); "8 misurate, 0 candidate" (night report, line 20); "0 celle esaminate, 0 candidate"
(margin report, line 160). The `validator` checked the numbers of the night (no differences; night report, lines
196-198) and confirmed phases 1, 2, 4 and the ledger rows of the margin delivery, correcting four roundings and the
sentence on MES power (margin report, lines 199-200). Main session Opus 5.5, effort medium, in all three.

## Errata affecting it

- **Errata 42**: the first run of the diagnosis' fade cells used a roll-adjusted price; it was discarded and redone
  (`fade_82a1bb7` discarded, `fade_7bc6eeb` used) (diagnosis report, line 25;
  `pipeline_pulita/research/ledger_riconciliazione.md`, "Aggiunta del 22/10").
- **Errata 44**: the zigzag implementation was broken (1 pivot instead of 12 on a sawtooth test) and affected 42
  executed ledger cells (direction 9a/9b, Y verification 9a, redo Z9) plus four columns of the indicator audit. The
  report's lesson: a causality test does not detect a wrong indicator (night report, lines 72-82, 92-102).
- A DMI/ADX tie convention inherited from the source library (not Wilder's) was found and **not** corrected; its effect
  was not measured (night report, lines 128-133).
- A first night run stopped on a failing cost check that a `| tail` had hidden from the commit hook; fixed (night report,
  lines 61-63).

## What it does and does not show

- It shows that, on validation 2019-H2 → 2025-H1, the price, volume and calendar information tried on gold gives a
  gross of 0 to +0.5 bps per trade, below even the optimistic full-size round trip; and that the apparent index
  positives in these cells are explained by the drift that "always long" also captures.
- It does not test anything on the test or confirmation periods, does not measure slippage (the cost book has none),
  and does not test order flow: the crypto cells lacked power, and no trades data were bought.
