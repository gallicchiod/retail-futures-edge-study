---
ledger_campaigns: []
period: 2026-09-10..2026-09-13
instruments: [GC/MGC, SI, BTC, MES, MNQ, US equities (blocked), futures universe (blocked)]
verdict: "system note (no verdict of its own); first week: 5 INVALID, 4 FALSIFIED, 1 INCONCLUSIVE, 3 BLOCKED"
original_report: gold_prediction/docs/AGENT_SYSTEM.md
original_verdict: "gold_prediction/docs/research_reports/WEEKLY_2026-W37.md (weekly report generated from the registry)"
sealed_plan: "not applicable (infrastructure); delegation text gold_prediction/docs/DELEGA_SISTEMA_TRE_AGENTI_20260910.md"
---

# The three-role research system (proposer, executor, validator), September 2026

This is a note on the research infrastructure introduced on 2026-09-10, not a campaign. It has no ledger rows of
its own. The campaigns it ran in its first week have their own summaries (listed below); the LSTM re-validation of
the same day, which used the validation framework but not the three roles, is in
`2026-09-08_lstm_chain_closure_and_revalidation.md`.

## Question

The delegation of 2026-09-10 stated that the lab already had pre-registration, nulls, FDR and a registry that denies
live trading, but that the same agent proposed, executed and partly re-read its own work. The goal was to separate
the three roles into contexts that share no memory and communicate only through versioned files, "to explore more
hypotheses without increasing self-deception" (`gold_prediction/docs/DELEGA_SISTEMA_TRE_AGENTI_20260910.md:3-4`).
The delegation also stated in advance that the system "does not change the answer on gold: it would find it faster"
(`gold_prediction/docs/DELEGA_SISTEMA_TRE_AGENTI_20260910.md:5`).

## Pre-registration

Not applicable. The rules of the system are the pre-registration rules every later campaign had to meet:
eleven mandatory fields, power MDE80 < 60 % ⇒ INVALID by construction, a null with enough draws for the BH threshold
of the family, the exact number of p-values, seal checked at start and end, holdout masked, a two-sided causality
canary, attribution limits, costs from a measured book or fail closed, independent recomputation, global BH 10 %
at every verdict (`gold_prediction/docs/AGENT_SYSTEM.md:18-38`).

## What was built

- **Proposer** sees only the registry, the data catalogue and the mandate; never results. **Executor** sees only the
  sealed plan, hashed data and the library; on any defect it writes `BLOCKED.md` and stops. **Validator** sees only
  files on disk, recomputes metrics with its own code and issues CONFIRMED / FALSIFIED / INCONCLUSIVE / INVALID with
  the field "missing for CONFIRMED" always filled (`gold_prediction/docs/DELEGA_SISTEMA_TRE_AGENTI_20260910.md:8-14`).
- Which rules are enforced by code and which only by context construction is tabulated; the declared limit is that
  the blindness of proposer and executor is imposed by fresh context and a read allowlist, and only *detected* by
  code afterwards (`gold_prediction/docs/AGENT_SYSTEM.md:18-46`).
- Registry states: CONFIRMED → `research` (never `certified`, which is the author's), FALSIFIED → `failed`,
  INCONCLUSIVE → `exploratory`, INVALID → `invalid` (`gold_prediction/docs/AGENT_SYSTEM.md:76-79`).
- **Backfill.** 62 historical entries of the September campaigns were written into the registry on 2026-09-10 so the
  proposer could check duplicates (`gold_prediction/docs/AGENT_SYSTEM.md:80-82`). By script on
  `gold_prediction/docs/research_reports/REGISTRY_BACKFILL_20260910.json#entries`: 36 FALSIFIED, 12 INCONCLUSIVE,
  10 NOT_EXECUTED, 4 INVALID. These are the ledger rows dated 2026-09-10 (P0, P1, P2, P4, PHASE1, PHASE1B, RG, USV,
  R3_TICK, OPZIONI_ORO, LSTM_REVAL, KEEP_W, P3b); the backfill transcribed earlier verdicts, it did not re-run them.
- Budget rules were changed after the first days: per-mandate counters and BH families, and blocked proposals no
  longer counted against the weekly cap (`gold_prediction/docs/AGENT_SYSTEM.md:101-111`).

## Result (first week, W37)

From the weekly report generated from the registry (`gold_prediction/docs/research_reports/WEEKLY_2026-W37.md:14-41`):
5 INVALID (USV_C ensemble and the four M2 runs), 4 FALSIFIED (rule factory lots 1-2, M5), 1 INCONCLUSIVE (M1),
3 BLOCKED for missing data (Q1-Q3). In the global BH table the only surviving p is 0.0190 (M1, test T4), whose
verdict is nevertheless INCONCLUSIVE (`gold_prediction/docs/research_reports/WEEKLY_2026-W37.md:63-65`).

A retroactive power audit (2026-09-12, validator in a fresh context) re-read 24 pre-registrations and 85 registry
entries for overlapping holding windows: 10 cells or families at risk, 3 readings changed, no economic verdict
reversed (`gold_prediction/docs/validation_system/AUDIT_POTENZA_RETROATTIVO.md:15-23`). The three changes: an AUC
called "real" in `usv_b2lite_gbm_whitelist` came from an iid bootstrap on overlapping bars and is not supported
(it was the effect anchor of two sealed plans); a recorded power correction for a blocked run was itself not
reproducible (USV_C ensemble); and the favourable p of the naked short straddle lacked the resolution it claimed
(`gold_prediction/docs/validation_system/AUDIT_POTENZA_RETROATTIVO.md:120, :141, :199, :330-336`).

Campaigns run through the system and summarised separately: `2026-09-11_usv_c_five_seed_ensemble_gold.md`,
`2026-09-11_m2_b2_bar_granularity_lstm_gold.md`, `2026-09-11_m2_i_causal_filters_and_hidden_state_gold.md`,
`2026-09-11_m2_h_transfer_gold_model_to_mes_mnq.md`, `2026-09-11_q1_q3_blocked_for_missing_data.md`,
`2026-09-12_m3_rule_factory_gold_silver_bitcoin.md`, `2026-09-13_m1_three_premia_portfolio_overlays.md`,
`2026-09-13_m5_long_flat_short_regime_filter.md`, `2026-09-16_m6_ml_sizing_long_system.md`,
`2026-09-20_m9_sharpe_loss_network_not_executed.md`.

## Verdict

None of its own. The validator role later received a terminal veto on certification (2026-10-16): a candidate
judged INVALID or FALSIFIED enters no certification and no later plan as a candidate, and only the author can
reopen it (`gold_prediction/docs/AGENT_SYSTEM.md:421-424`).

## Errata affecting it

Failure modes of the AI agents in this period are recorded in `pipeline_pulita/docs/log_errori_agenti.md` and
discussed in the study report, section 7.4. The delegation's two budgets (≤ 30 p-values per week and about 95 p-values
in one week for mandate 2) could not hold together; the code applied the stricter weekly cap and did not raise it by
itself (`gold_prediction/docs/AGENT_SYSTEM.md:113-121`).

## What it shows and what it does not

It shows a working separation of proposal, execution and validation with machine-checked seals, power floors and
global FDR, and that in its first week it mostly produced INVALID and BLOCKED outcomes, i.e. it stopped defective
or unfunded tests before any number. It does not make an agent unable to cheat: it makes cheating leave a trace in
the versioned disk (`gold_prediction/docs/AGENT_SYSTEM.md:43-46`). It did not change the answer on gold.
