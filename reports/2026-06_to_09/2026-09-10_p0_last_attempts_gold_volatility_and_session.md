---
ledger_campaigns: ["gold_prediction registry · P0"]
period: 2026-09-05..2026-09-08
instruments: [GC options, MGC, SIL, MBT]
verdict: "failed (H1 butterfly, H2 session structure, H5 1-sigma butterfly, H6 lead-lag); invalid (H4 calendar spread); exploratory (H1 naked straddle reference, H3 combination not executed, H7 passive market making)"
original_report: gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md
original_verdict: inside the report; re-read in gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md §9
sealed_plan: gold_prediction/docs/ULTIMI_TENTATIVI_20260905.md, sha256 2c8b968ecd94a70fb2c076a1c5104307f27f5096fb70709186951eab9668bc5a (H1-H3) and dc087e41e3205174d1e0aa50f01f01d36dfcd83f9345291dc740bc474b35a671 (addendum 2, H4-H7) (gold_prediction/docs/prereg_seals/ultimi__PREREG_ULTIMI.sha256)
---

# P0 — "Last attempts": selling gold volatility at model events, session structure, lead-lag, passive quoting

## Question
After the options purchase test failed (see the options feasibility summary), can the two true pieces of
information of the gold LSTM signal — *when* a move happens and its *size*, both already priced — be monetised
by **selling** the volatility premium where it is over-priced, or by model-free structure of the gold session?
(gold_prediction/docs/ULTIMI_TENTATIVI_20260905.md:9-17)

## Pre-registration
- H1: iron butterfly on GC options at the model's events, entry at the first quote after the decision, exits at
  expiry and at end of day; matched null on 1 500 instants by hour and IV decile, 500 draws; gate = mean > 0 with
  CI excluding zero, p below BH, >= 8/13 positive months, 5th percentile above 80 % of the maximum loss; family of
  6 p. The naked short straddle is a reference "without right to a verdict"
  (ULTIMI_TENTATIVI_20260905.md:19-43).
- H2: mean return by UTC hour and weekday on MGC 1-minute, discovery on the first 60 % of days and confirmation on
  the last 40 %; gate = mean > 2 x cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] in both, BH 10 % on 29 p
  (ULTIMI_TENTATIVI_20260905.md:45-53). H3: combination, only if H1 or H2 survives (same file, :55-60).
- Addendum 2 (sealed before measuring): H4 calendar spread, H5 butterfly with wings at about 1 sigma, H6 1-minute
  lead-lag silver/bitcoin to gold, H7 passive limit orders at events; separate family of 10 p, BH 10 %
  (ULTIMI_TENTATIVI_20260905.md:70-104).
- Holdout 202606-08 sealed. No power calculation in the plan.

## What was run
All of H1, H2, H4-H7 on the 13-month selection window of the causal LSTM event bench; H3 not applicable.
Databento option quotes (bbo); about 110 USD of credits in total (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:129).

## Result
(per contract = 100 oz; aggregated means only)
- H1: 0 of 6 cells survived BH; every cell negative with 0/13 positive months, e.g. T1 at expiry -444 USD/contract
  [-461, -426], p 1.000 (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:23-32). The design was
  declared degenerate: wings at K plus or minus 5 are in effect at the money (same file, :17-21).
- Naked short straddle reference at events: -98 USD/contract, CI [-357, +140], 8/13 positive months
  (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:32-35).
- H2: 29 cells, minimum p 0.020 against a BH threshold of 0.0034: none survived; signs reversed in confirmation
  (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:50-53).
- H4 calendar: -1 914 USD/contract after the four legs' spread, p 1.000; positive at mid (values omitted: with the figure after the spread they give the spread [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]),
  10/13 months (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:90-95).
- H6 lead-lag: silver to gold nothing; bitcoin to gold real but small (+0.0022 % at k = 5 in confirmation,
  p 0.032), below the round-trip cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:97-103).
- H7 passive quoting: p = 1.000, -16.7 and -14.8 USD/contract at k = 2 and 4 ticks
  (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:105-112).
- H5 1-sigma butterfly: -567 USD/contract at expiry [-762, -372], null -477, p 0.850
  (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:114-120). Family H4-H7: zero survivors (same file, :122).

## Verdict
The running session wrote "nothing monetisable" and recommended closing the LSTM-gold programme as a
monetisation engine (gold_prediction/docs/VERDETTO_ULTIMI_TENTATIVI_20260905.md:10-13, :82-84). The adversarial audit of 2026-09-08
re-read P0 as **INSUFFICIENT EVIDENCE** on "selling vol at events" and on H2, **KILL** on the ATM butterfly and
on silver lead-lag, and "cost verdicts" for the rest (gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:38,
:748-753). Registry states per variant: pipeline_pulita/research/ledger.csv:653-660.

## Errata affecting it
Found by the 2026-09-08 audit (VERDICT_FAMILIES_SEP2026.md):
- The naked straddle — the one cell that measures "sell vol at events" — never had its matched null computed;
  computed in audit it gives p 0.052 as published and 0.004 without the wing filter (:695-708), while its absolute
  level stays negative (:714-715).
- H4: sign-flip against zero on a P&L dominated by a deterministic cost gives p = 1.000 by construction (:719-723);
  registry state `invalid` (pipeline_pulita/research/ledger.csv:657).
- H7 discards 63.3 % of events (both limits crossed in the same bar), i.e. the branch where a market maker earns
  (:728-731).
- A post-hoc wing filter removed 15.8 % of rows, not the 1.5 % declared; a persistence bug in H5 lost 645 rows
  already paid for (:733-738).
- Costs: 0.47 USD per side on the micro legs (ULTIMI_TENTATIVI_20260905.md:98); the cost recheck of 2026-10-09
  does not list P0 explicitly.
- No entry of pipeline_pulita/docs/pipeline_pulita/ERRATA.md concerns this campaign.

## What it shows and what it does not
On GC options over 13 months of model events (one high-volatility regime), every short-volatility structure with
defined risk lost, and the model-free session cells did not replicate. It does not decide whether selling gold
volatility at events pays: that question needed about 13 years of events at the observed dispersion
(gold_prediction/docs/audit/VERDICT_FAMILIES_SEP2026.md:697-701). The bitcoin-to-gold lead-lag is real information worth about a third of a
trading cost; it was never tested as an execution component.
