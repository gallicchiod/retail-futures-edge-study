---
ledger_campaigns: ["gold_prediction registry · M2_TRASFERIMENTO_H", "gold_prediction registry · M2_TRASFERIMENTO_H_REV2"]
period: 2026-09-11..2026-09-11
instruments: [MES, MNQ]
verdict: INVALID (both versions)
original_report: gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq/BLOCKED.md (private, not under version control); gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/BLOCKED.md (private, not under version control)
original_verdict: gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq/VERDICT.md (private, not under version control); gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md (private, not under version control)
sealed_plan: gold_prediction/research/proposals/20260911_m2_h_trasferimento_mes_mnq.md, sha256 1c7b29c47be35e2e5c14cf1d9af9d5fdf69c3993fa7d6a8802f0748d69c62ac0; gold_prediction/research/proposals/20260911_m2_h_trasferimento_mes_mnq_rev2.md, sha256 35f093b4bcaa7356b353d97ad7bb47d6da6f27da2792b8b57995ad2f5492a71e (seal files in gold_prediction/docs/prereg_seals/)
---

# Block H: does the gold LSTM's "when" head transfer to MES and MNQ?

## Question

Is the timing ("when") signal of the gold LSTM a property of gold, or of the US session clock? The plan applied
the gold model's heads unchanged to MES and MNQ (H1) and retrained the same frozen recipe on MES (H2).

## Pre-registration

First version, sealed 2026-09-11: 7 p-values (`family_fdr_n` 7,
gold_prediction/research/proposals/20260911_m2_h_trasferimento_mes_mnq.md:16), two primaries (AUC of the time
head applied as-is to MES and to MNQ), plus amplitude-head ICs and retrained direction/time heads (lines 48-52).
Effect sought 0.0157, minimum detectable effect 0.01686, power 63.6 % (lines 19-21).

Revision 2, sealed the same evening, withdraws and replaces the first: the three amplitude cells are removed
because that head does not exist and the matching column is exactly `2 x atr_pct`
(gold_prediction/research/proposals/20260911_m2_h_trasferimento_mes_mnq_rev2.md:3-14). 4 p-values
(`family_fdr_n` 4, line 29), effect sought 0.0157, minimum detectable effect 0.01559, power 71.8 % (lines 32-34).
Both: null by block permutation on the target asset, 2 000 draws; discovery 2024-05-01 to 2025-04-30, OOS
2025-05-01 to 2026-05-31, holdout from 2026-06-01; cost book `sp500` (rev2 lines 39-56). Kill: a failed canary on
any asset means no p-value (quoted in gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:30 (private, not under version control)).

## What was run

Version 1: stopped by the executor before the canary, on the missing amplitude head. Revision 2: features,
predictions and evaluation tables built; stopped at the two-sided causal canary on MES.

## Result

No p-value in either run (0 of 7, 0 of 4) (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq/VERDICT.md:10 (private, not under version control);
gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:10).

Version 1 (validator recomputation): 17 saved models of the gold namespace, all with four outputs and no
amplitude head; the prediction-side column equals `2 x atr_pct` (Pearson and Spearman 1.000000); IC difference
against `atr_pct` exactly 0.0 on 859 non-overlapping windows (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq/VERDICT.md:13-15).

Revision 2 (validator recomputation, gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:14-16):

- declared canary z on MES -4.55 against |z| < 4 (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:30);
- on MES the mean measured round-trip cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b] is a
  fixed share of the gross P&L standard deviation per window; over n = 10 951 windows cost alone produces z = -5.4154 under any signal, so the
  two-sided gate could not pass for n above 5 975 (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:14);
- gross alignment is clean: causal z +0.7310743031 on MES and -0.5759123 on MNQ; sensitive side +75.41 (MES) and
  +72.30 (MNQ) against a threshold of 3; no overlapping windows (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:16);
- on five synthetic engines a one-sided rule still rejects a true look-ahead (z +131.5, +122.6 with cost) and the
  sensitive side catches a sign-inverted engine (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:14).

## Verdict

Both INVALID, by the validator agent on 2026-09-11 (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq/VERDICT.md:3-4; gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:3-4). For revision 2 the
validator wrote that the executor obeyed the sealed gate correctly but the gate measured the wrong thing: the run
"was stopped by a broken gate, not by a defect of its own" (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:12, :16). Registry note: a new
pre-registration declaring a one-sided (or gross) canary would make it measurable with data already on disk
(gold_prediction/config/strategies/registry.json#strategies.20260911_m2_h_trasferimento_mes_mnq_rev2.note).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Three points recorded by the validator:

1. The two-sided causal canary confused a deterministic cost drift with look-ahead (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:14). The
   shared library was corrected to a one-sided rule on the same day.
2. The correction was not propagated: the validation script still judged the canary two-sided, and the same
   diagnosis had already been made on 2026-09-10 inside the LSTM re-validation script with a different remedy
   (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:20).
3. A reported net-projection z (-4.5496 MES, -2.6174 MNQ) could not be re-derived exactly by the validator
   (-4.6842, -2.6330); all versions are on the same side of every threshold (gold_prediction/storage/research/20260911_m2_h_trasferimento_mes_mnq_rev2/VERDICT.md:22).

## What it shows and what it does not

- It shows a canary design error (two-sided test on a net, costed series) and how it was diagnosed.
- It does not answer whether the gold model's timing head transfers to equity-index micros: not measured.
  No new pre-registration was sealed afterwards in the registry.
