---
ledger_campaigns: ["gold_prediction registry · EXT_LSTM_MAGNITUDE_CAPTURE", "gold_prediction registry · EXT_VWAP_MOMENTUM_VOL_GATE"]
period: 2026-09-13..2026-09-13
instruments: [MGC, MBT]
verdict: "FALSIFIED (bracket OCO + meta-labeler; ATR-and-clock rule on gold; VWAP family on bitcoin); INCONCLUSIVE (LSTM-gated VWAP momentum on gold)"
original_report: gold_prediction/docs/audit/AUDIT_AGENTI_ESTERNI_LSTM_POLICY_20260913.md
original_verdict: inside the report
sealed_plan: not pre-registered (audit of claims made by two external analyses)
---

# Audit of two external analyses of the LSTM output files (gold and bitcoin)

## Question

Two analyses produced outside the project by other AI agents, on hand-off files of LSTM outputs for MGC and MBT,
claimed respectively (agent 1) that an OCO bracket on LSTM events and an XGBoost meta-labeler do not work, and
(agent 2) that an LSTM volatility gate plus session-VWAP momentum at a fixed 40-minute horizon earned money on gold
(gold_prediction/docs/audit/AUDIT_AGENTI_ESTERNI_LSTM_POLICY_20260913.md:3-5, :20-34). The audit re-checked every
claim with an engine written from scratch, sharing no code with either agent (line 6-7).

## Pre-registration

Not pre-registered: this is a verification of published claims. Conventions declared at the top of the audit:
DEV 2025-07 to 2026-05 (11 months); TEST 2026-06 to 2026-08, the project holdout, already "burned" by both external
agents and used here only to verify their figures; PRE 2024-06 to 2025-06 (13 months of certified 1-minute MGC)
never seen by either analysis, the only virgin out-of-sample block (lines 9-12). Costs: measured half-spread per UTC
hour plus the per-leg fee [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] (line 13). Results are sums of
per-trade returns at size 1 (line 14). The re-selection null: 500 weekly-block permutations of the gate, re-running
all 48 cells of the family and taking the maximum (lines 60-66).

## What was run

Independent re-implementations of the bracket engine (with honest fills) and of the VWAP engine; the null with
re-selection; a walk-forward inside DEV; a model-free version of the gate tested on PRE; a bitcoin replica.

## Result

All from gold_prediction/docs/audit/AUDIT_AGENTI_ESTERNI_LSTM_POLICY_20260913.md:

- Bracket OCO on LSTM events, honest entry and exit fills: gross slightly negative, net -41.97 on gold, PF 0.832, 0 of 11
  months positive; bitcoin net -113.95, PF 0.736, 0 of 11 (line 79). The whole 12-cell grid is negative on both
  (line 83). All of the earlier positive gross came from the optimistic fill at the level (lines 89-91).
- Meta-labeler on honest trades: net improves only as exposure shrinks; all thresholds negative on gold (lines 98-105).
- The production replay did not carry the same fill bug: it had been fixed on 2026-07-29; earlier published
  numbers had that exit bias and were already retracted (lines 24, 109-129).
- LSTM gate + VWAP momentum on gold, DEV: +20.40, 870 trades, PF 1.155, an exact replica of agent 2 (line 25,
  137); agent 1's figures for this family are not reproducible (lines 26, 145-148).
- Null with re-selection on the declared 48-cell family: p = 0.088; the near-zero p of the fixed cell is
  select-then-test and not valid (lines 28, 154-156). Selection alone among 24-48 cells is worth +13.6 to +14.4
  points over 11 months (line 159).
- Walk-forward inside DEV: +8.13, null p = 0.192; per trade t = 1.31; two months contribute +13.43 and +7.48,
  the other nine sum to -0.51 (lines 167-173).
- What the gate does: Spearman rho between the LSTM pivot probability and `atr_pct` 0.849 (line 183); an ATR
  percentile plus the clock (13-14 UTC) replicates the gate on DEV (lines 186-188). On TEST the pure ATR gate
  (+14.67) beats the LSTM gate (+12.31) (line 200-201).
- Model-free rule frozen on DEV (ATR q90 & 13-14 UTC & VWAP momentum, H = 40) on the 13 unseen PRE months: -5.32,
  PF 0.925, t per trade -0.73, null p = 0.966 (lines 221-223). DEV profit came from four months: a regime artefact
  (lines 225-226).
- Bitcoin: LSTM gate DEV -8.08; best of the 48-cell family +6.89 with null p = 0.544; ATR & 13-14 on PRE -34.01,
  t = -2.37 (lines 236-240).
- LSTM direction head on gold-gate bars right 49.7 % of the time; economic test negative in 12 of 12 cells (line 248-251).

## Verdict

Issued by the audit session itself (not the three-role validator), and written into the registry the same day
(line 282): `ext_bracket_oco_lstm_event_meta` FALSIFIED, `ext_vwap_momentum_atr_session_mgc` FALSIFIED,
`ext_vwap_momentum_vol_gate_btc` FALSIFIED, `ext_vwap_momentum_lstm_gate_mgc` INCONCLUSIVE (exploratory)
(gold_prediction/config/strategies/registry.json#strategies.ext_*). Recommendation: implement nothing on either asset
(line 40-43). Re-opening gold would need a sealed plan with one frozen cell measured on data after 2026-08; with
+2.35 bp per trade and 53 bp standard deviation about 2 000 trades (about 26 months) would be needed for t = 2
(lines 265-269).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Two facts recorded in the audit and relevant to later work:
(1) the project holdout 2026-06 to 2026-08 was inspected by both external agents and is no longer a holdout for this
family (lines 9-10, 206-209); (2) results produced before 2026-07-29 carried an exit-fill bias, already retracted
elsewhere (lines 126-129).

## What it shows and what it does not

- Shows: the external positive claim (+20.40 on gold) is arithmetically correct but does not survive a null with
  re-selection, a walk-forward, or an unseen block; the LSTM gate behaves like a volatility percentile plus the US
  open clock.
- Does not show: that no intraday gold regime filter exists; the audit leaves open a different question, whether a
  causal filter can predict "directional months" in advance (lines 272-275). INCONCLUSIVE here means not detected.
