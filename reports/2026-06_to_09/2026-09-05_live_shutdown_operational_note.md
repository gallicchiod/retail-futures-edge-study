---
ledger_campaigns: []
period: 2026-09-02..2026-09-05
instruments: [MGC (paper account)]
verdict: "operational: paper live switched off on 2026-09-05; never restarted"
original_report: gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md
original_verdict: "inside the report"
sealed_plan: "not applicable (operational note)"
---

# Operational note: the paper live of the MGC chain was switched off on 2026-09-05

This is not a research campaign and has no ledger rows. It records why the only live process the project ever ran
(paper trading of the LSTM chain on MGC through Interactive Brokers) was stopped, because the reasons are part of
the study's lessons. No configuration, process identifier or account detail is reproduced here.

## Question

Should the paper live of the gold chain keep running? The author ordered it switched off on the morning of
2026-09-05 to move the work to options on gold; it was done with the market closed
(`gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md:3-4`).

## Pre-registration

Not applicable.

## What was done

The user-level services of the live stack (UI refresh loop, bar feeder, broker-API sentinel, order "automate"
companion, live run with engine and backend) were stopped in order; at shutdown there was no open position and no
fill since 2026-08-31 (`gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md:6-22`).

## Result (facts verified on 05/09, confirmed by a second independent agent except where noted)

1. **No edge to exercise.** The causal expected value of the chain was −13.24 over 14 months
   (`gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md:34-36`, from `gold_prediction/docs/VERDETTO_FINALE_MGC_LINEARE.md`).
2. **The live was blind for 15 h 43′ on 2026-09-04.** The broker API stopped answering, the feeder timed out, the
   stitched bar series froze, and the engine cycled 867 times on a frozen frame without a single alert. When bars came
   back in a block, the canonical replay "discovered" three trades already over and wrote open and close 250 ms apart:
   simulation numbers after the fact, not fills. A similar 25-hour gap had occurred on 02-03/09. The staleness guard
   exited immediately because the data source had been in deterministic mode since 26/07, so it was inert in
   production (`gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md:37-45`).
3. **No fill reached the broker since 31/08.** Of 37 open signals, 28 were discarded as stale, 2 orders reached the
   broker and were both rejected for margin (the fixed size of 2 contracts required more margin than the paper
   account held), 6 were blocked by a net-position desync gate (a rejected order had been recorded as submitted before
   the broker's answer), and 1 was lost on the socket. The companion's socket had been a "ghost" since 02/09: the
   connection flag only updates while the event loop runs, and the polling loop used a blocking sleep, so
   auto-reconnect never fired (`gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md:46-55`).
4. **Unusable feeder diagnostics**: the log was truncated each cycle and the error file wrote the same line for
   three different causes (`gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md:56-59`).
5. Minor: unrotated backups of the position-event file, a polling interval silently ignored, a "temporary" stale
   limit never restored (`gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md:60-62`).

## Verdict

Switched off by the author. The conditions written for any restart: fix the staleness guard so it also works in
deterministic mode, record a submission only after broker acceptance, pump the event loop in the polling cycle, make
margin consistent with size — and, before all of that, a positive expected value under a causal gate, "which today
it is not" (`gold_prediction/docs/SPEGNIMENTO_LIVE_20260905.md:64-71`). It was never restarted; today no live
process runs and no order leaves the project (`gold_prediction/CLAUDE.md`, section "Stato al 2026-10-16").

## Errata affecting it

The chain itself was invalidated: entry-price look-ahead (found 2026-08-31) and certificate retraction (2026-09-08),
see `2026-09-08_lstm_chain_closure_and_revalidation.md`. The difference between live and simulated entries was the
symptom that led to the look-ahead (`gold_prediction/docs/archivio_lstm.md:135-136`). The broker-entitlement lesson
(delayed versus real-time data) stays in the private archive.

## What it shows and what it does not

It shows that a paper live can look "alive" while being blind for hours, that simulated trades written after a data
gap are not fills, and that connection flags and pre-acceptance bookkeeping can silently block every order. It does
not measure any strategy: the live produced no broker fill in its last days and no live performance number exists
for the chain (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:324-325`).
