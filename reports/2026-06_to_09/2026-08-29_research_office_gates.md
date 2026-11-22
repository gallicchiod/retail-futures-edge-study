---
ledger_campaigns: ["gold_prediction research_office (state.db, 29-31/08)"]
period: 2026-08-29..2026-08-31
instruments: [MGC, MBT, SI (silver, onboarding only)]
verdict: "10 gates (3 PASS, 7 FAIL); 11 historical candidates recorded (1 PROMOTED, 10 ARCHIVED); BTC parked; silver NO_GO at the cost kill"
original_report: "gold_prediction/research_office/archive/btc/20260830_parcheggio_decisione.md; gold_prediction/research_office/onboarding/btc/DIAGNOSI_DEBOLEZZA_20260829.md"
original_verdict: "only in the database gold_prediction/research_office/state.db (tables gates, candidates, tasks, assets); no verdict document"
sealed_plan: "not pre-registered as a sealed file; each task carries a short hypothesis and kill criterion in state.db#tasks.prereg_json"
---

# The "research office" gates of 29-31 August 2026

## Question

Before the three-role system, a small multi-agent "quant office" kept a SQLite state of tasks, candidates, gates
and approvals for the LSTM chain (`gold_prediction/research_office/README.md:1-13`). In its three days of activity
it asked: can the gold chain be improved with a self-sufficient label series; why is the bitcoin book weak; is there
a third asset with a cost profile like gold's (`gold_prediction/research_office/state.db#tasks`, rows T-A001,
T-B001, T-C001).

## Pre-registration

Not pre-registered as sealed files. Each task stores a one-line hypothesis, a null type and a kill criterion in
`state.db#tasks.prereg_json` (for example T-C002: kill if the projected cost share exceeds 60 % of gross).
No power calculations were recorded.

## What was run

Ten gates were recorded (`gold_prediction/research_office/state.db#gates`, gate_id 1-10), plus eleven historical
candidates written as they stood and one task kill (T-C002). The ledger has 22 rows for this campaign, built from
those three tables (`pipeline_pulita/research/ledger_riconciliazione.md:120`).

## Result

Counts by script on `state.db#gates`: 10 gates, 3 PASS, 7 FAIL.
- A gold "demo" candidate failed both its superiority and identity checks (gates 1-2).
- The self-sufficient label candidate (`lsrc`) failed its data gate twice and passed a guard fix (gates 3, 4, 10).
- On bitcoin, the hour/day null for the E5 ensemble book failed (gate 5); a sell-only variant passed an
  assignment null (gates 6-7) but failed both regime-robustness checks (gates 8-9) and was REJECTED.
- Bitcoin was parked on 2026-08-30 by decision of the author: costs at most of the gross [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b], a flat book without sizing,
  hours/days killed at the null, sell-only failing the regime check
  (`gold_prediction/research_office/archive/btc/20260830_parcheggio_decisione.md:3-15`).
- Silver was declared NO_GO on 2026-08-31: the cost share measured from bid/ask ticks exceeded the gross per
  trade [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b], against a pre-registered kill of 60 % (`gold_prediction/research_office/state.db#assets`, asset_id `sil`;
  `#tasks`, task_id T-C002).
- Historical candidates: 1 PROMOTED (the gold E5 ensemble), the others ARCHIVED, several with the reason recorded
  (`state.db#candidates`).

## Verdict

Recorded by role agents of the office ("agente-validazione", "agente-esperimento", "sentinella-run",
"master-ufficio"; `state.db#gates.recorded_by`) and by the author for the bitcoin parking. No verdict document
exists; the database is the only record (`pipeline_pulita/docs/INVENTARIO_PUBBLICAZIONE_20261116.md:154`).

## Errata affecting it

All of this was measured on the LSTM chain **before** the entry-price look-ahead was found on 2026-08-31 and before
the certificates were retracted on 2026-09-08 (`gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:16-19`).
Every book-level number used by these gates (E5 ensemble totals, bitcoin and gold P&L by side or by hour) is
therefore contaminated and is not reported here. The silver cost share is a cost measurement, not a chain result,
and is not affected by the look-ahead; it was later superseded by the single official cost file of 2026-10-09
(see `errata/ERRATA.md` and the study report, section 5.3).

## What it shows and what it does not

It shows the gating habit already in place at the end of August (nulls on hours, side and regime; cost kills
written before measuring) and that silver was stopped on costs before any build. It does not provide any usable
performance number: the chain it gated was later shown to rest on a non-causal entry price. The office was replaced
for hypothesis research by the three-role system on 2026-09-10 (`gold_prediction/docs/AGENT_SYSTEM.md:437-443`).
