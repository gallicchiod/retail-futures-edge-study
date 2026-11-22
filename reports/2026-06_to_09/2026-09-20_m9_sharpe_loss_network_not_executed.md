---
ledger_campaigns: ["gold_prediction registry · M9_GOLD_TRAIN_SHARPE_LOSS"]
period: 2026-09-19..2026-09-20
instruments: [GC, ES, BTC]
verdict: none -- sealed but never executed (registry status research, verdict null)
original_report: gold_prediction/research/sharpe_loss_dmn/README.md
original_verdict: none (VERDETTO.md not writable without execution: gold_prediction/research/sharpe_loss_dmn/README.md:144-145)
sealed_plan: gold_prediction/research/proposals/20260919_gold_train_sharpe_loss_dmn.md, sha256 c4f1654aa57fa29bd080e9d7310881d98ba0a2d14f3cd16a568c52e87e1b8d0c (gold_prediction/docs/prereg_seals/proposal__20260919_gold_train_sharpe_loss_dmn.sha256, sealed 2026-09-19T22:23:12 UTC); verdict protocol gold_prediction/research/sharpe_loss_dmn/PROTOCOLLO_VERDETTO.md, sha256 16139abaf48736ce1c692aacd362b8f6ec66d412328d47131928a6a6840f604d (gold_prediction/docs/prereg_seals/protocol__verdetto_gold_train_sharpe_loss_20260920.sha256); rev. 2 written but declared not sealable
---

# Mandate 9: a network trained on net Sharpe against the long system (pre-registered, not run)

## Question

Could a network with a tanh position output, trained directly on **net** Sharpe (costs, turnover and the worst
sub-periods inside the loss, in the style of Deep Momentum Networks), modulate the certified long-per-asset exposure on
a daily GC/ES/BTC panel and beat it? (gold_prediction/research/proposals/20260919_gold_train_sharpe_loss_dmn.md:1-4, :12)

## Pre-registration

Sealed prereg, mandate 9, gate type "confirmation" (…20260919_gold_train_sharpe_loss_dmn.md:11-17).
- Benchmark / null value: the certified volatility-targeted long position (X = 1); the network can only modulate it in
  [-1, 1] (…:76-81).
- Cells: 23 closed cells (heads A Sharpe loss, B MSE, C sign BCE; three aggregations; three cost weights; two feature
  sets; one MACD ablation); one configuration chosen on validation goes out of sample (…:95).
- p-values: 3 (one primary: delta-Sharpe vs X = 1; two secondary: A vs B, A vs C), BH at 10 % (…:44-48, :98-100).
- Null: circular shift of out-of-sample positions by blocks of 63 days, 1 000 draws, exposure preserved (…:37-43).
- Effect sought +0.5 annualised net Sharpe -- declared the most favourable reading of the literature for a 3-asset
  universe; MDE80 0.63; power 61.2 % with walk-forward test years 2013-2022 (…:18-22).
- Windows: first train 2010-06-08 to 2012-12-31, out-of-sample 2013-01-01 to 2023-05-31, holdout from 2023-06-01
  encrypted and readable once (…:25-30).
- Kills include four dry-run checks (DEGEN-1, NULL-0, LEAK-1, GRAD-1) that block before any real run, discipline kills
  (cells, seeds, holdout, selection) and merit kills (p, stability >= 6/10 years, causal canary) (…:49-62).

## What was run

No training on real data. The infrastructure was built and dry-run tested (synthetic runs, conformity tests). From the
package README (gold_prediction/research/sharpe_loss_dmn/README.md):
- Dry-run check B2: on 200 replicas, X = 1 obtains +1.12 +/- 0.09 (seed drift kept by the block shuffle) against the
  network's +0.10; without drift the network gives -0.07 +/- 0.09 and X = 1 +0.14 +/- 0.09, so the NULL-0 residual is
  drift and NULL-0 is clean; a resampler defect (tail beyond the last block never shuffled) was found and fixed (:139).
- DEGEN-1 is tautological: the pipeline uses the certified engine's loader and replay, so X = 1 reproduces by
  construction (registry note `note_degen1`, gold_prediction/config/strategies/registry.json).
- Execution of the verdict protocol: **not executed** -- kill A: the off-machine second copy of the seals (M0) could
  not be closed (no external disk, no credential for a push); "no number exists" (:138, :144).
- Repair delegation (rev. 2): the measured correlations gave a strategy rho of 0.138 across 43 proxies; power on the
  repaired windows **51 %** (core/extended, 8 out-of-sample years) and **46 %** (MACD, 7 years), below the 60 % floor;
  60 % would need 10 out-of-sample years the data on disk do not give; rev. 2 written in full and declared not
  sealable (kill 2) (:156, :158-159, :166-168).

## Result

No performance number exists for this hypothesis. The only measured quantities are dry-run checks and power
estimates listed above.

## Verdict

None. Registry status `research`, verdict null, pipeline state `sealed` (gold_prediction/config/strategies/registry.json,
strategy `20260919_gold_train_sharpe_loss_dmn`). The two exits written in the protocol: a wider universe (6-16 markets
with at least 10-15 years and measured rho) or closing the line (README.md:166-168).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Open issue recorded in the registry: the GC front-month spread
could not be measured on disk, so the GC cost row is an upper bound with an MGC proxy -- it would not have blocked
execution but would block certification (`open_issue_gc_front_spread`, gold_prediction/config/strategies/registry.json;
prereg …:106-108).

## What it shows and what it does not

- Shows: a carefully pre-registered design of a Sharpe-loss network on three daily assets does not reach 60 % power
  once the correlations are measured; the honest outcome was to not run it.
- Shows the value of dry-run checks: B2 exposed that a block-shuffled null keeps drift, and the resampler had a defect.
- Does not show anything about whether such a network works: it was never trained on real data and the holdout was
  never opened. Not a negative result: not tested.
