---
ledger_campaigns: []
period: 2026-09-19..2026-09-19
instruments: []
verdict: "governance note (no verdict): four code layers with measured import boundaries, rules and gates, decision rights"
original_report: gold_prediction/docs/governance/CHARTER.md
original_verdict: "not applicable; rules gold_prediction/docs/governance/RULES.md, layer map gold_prediction/docs/governance/LAYER_MAP.md"
sealed_plan: "not applicable; founding document gold_prediction/docs/governance/00_STRUTTURA_PROGETTO_PULITO_20260919.md"
---

# Governance layers of 2026-09-19

This is not a campaign and has no ledger rows. It describes how the repository was reorganised after the LSTM
chain closed, because the structure explains why later numbers can be trusted (or not).

## Question

The founding document of 2026-09-19 observed that the project had built a strong research and validation machine
and then used it as if it were a production system; it asked to separate production/runtime, research/
experimentation and validation/governance/audit, with the principle that research code does not go live, live code
does not go into research, and validation is the filter of truth
(`gold_prediction/docs/governance/00_STRUTTURA_PROGETTO_PULITO_20260919.md:5-23`).

## Pre-registration

Not applicable.

## What was built

- **A charter.** The project is described as "a laboratory of quantitative research and validation" with one
  certified operational system (long per asset at controlled risk, `deployable=false`) and a historical LSTM chain
  "closed and falsified", kept whole but switched off; the product of the lab is the process that says verifiably
  whether a rule is true, false or inconclusive before it touches money
  (`gold_prediction/docs/governance/CHARTER.md:7-14`).
- **Layers with measured boundaries.** prod, core, research, legacy_lstm and archive, each with an allowed-import
  list (prod may import prod and core; core only core; research may import research, core, prod and legacy_lstm;
  nobody imports archive) (`gold_prediction/docs/governance/CHARTER.md:21-30`;
  `gold_prediction/docs/governance/LAYER_MAP.md:71-79`). The single source is `config/layers.json`; the test
  `tests/test_layer_boundaries.py` fails if a tracked top-level path is undeclared, reads the real imports of every
  tracked `.py` file through the syntax tree, and fails if anything outside archive imports archive
  (`gold_prediction/docs/governance/LAYER_MAP.md:5-14`). On 19/09 it covered 713 tracked `.py` files (prod 15, core 43,
  research 362, legacy_lstm 232, archive 29, tests 32) (`gold_prediction/docs/governance/CHARTER.md:32-33`).
- **Rules and gates.** Twelve base rules (among them: no idea without a sealed plan before the first number; no
  number without null, walk-forward, holdout and causality, with the null re-selecting in every replica and
  select-then-test declared invalid; no replay without a declared entry mode; nothing live without a signed
  `deployable=true`) and eleven ordered gates G0-G10 from sealed plan to verdict
  (`gold_prediction/docs/governance/RULES.md:5-34`). CONFIRMED is unreachable on P&L alone: the report object raises
  if benchmark, existence null, power or attribution is missing (`gold_prediction/docs/governance/RULES.md:36-37`).
- **Decision rights.** Real money, `deployable=true` and kill-switch thresholds belong to the author in
  writing; campaigns are opened by the proposer within weekly caps; verdicts belong to the validator with terminal
  veto; reactivating the LSTM chain for live is allowed to nobody (`gold_prediction/docs/governance/CHARTER.md:35-46`).
- **Stop criteria.** For intraday research: no new LSTM model, seed, filter or horizon without, together, a new data
  class, a written mechanism, a plan with a virgin holdout, sufficient power above cost, and a budget with a maximum
  number of attempts. For real money: no trade without paper trading over three rebalances, feed/broker parity,
  reconciliation, disconnection behaviour, kill-switch semantics and a signed `deployable=true`
  (`gold_prediction/docs/governance/CHARTER.md:68-75`).

## Result

The definition of "done" listed six items completed and three open on 19/09: an external verified backup copy, the
physical migration of packages into layer folders, and moving the Android app into its own repository
(`gold_prediction/docs/governance/CHARTER.md:54-66`). Until the physical migration, the layers are guaranteed by the
test, not by the folders (`gold_prediction/docs/governance/LAYER_MAP.md:66-69`).

## Verdict

None; the charter is binding from its merge into the main branch (`gold_prediction/docs/governance/CHARTER.md:3`).

## Errata affecting it

None found in `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`. Later changes to the operating rules (for example the
git rules and hook of October, and the single cost file of 2026-10-09) are covered in `errata/ERRATA.md`.

## What it shows and what it does not

It shows a research codebase whose production/research separation is checked by a test rather than described in
words, and written stop criteria that later campaigns had to meet. It does not by itself validate any number: the
layer test checks imports, not causality or costs, which have their own gates.
