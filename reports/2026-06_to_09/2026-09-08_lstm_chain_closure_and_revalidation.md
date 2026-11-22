---
ledger_campaigns: ["gold_prediction registry · senza famiglia", "gold_prediction registry · LSTM_REVAL", "gold_prediction registry · KEEP_W", "gold_prediction registry · catena P-ROLL + uscita graduata"]
period: 2026-08-31..2026-09-10
instruments: [MGC, MBT, XAU/USD spot]
verdict: "LSTM CLOSED / FALSIFIED — 14 techniques: 0 CONFIRMED, 9 FALSIFIED, 3 INCONCLUSIVE, 2 INVALID; chain certificates INVALID; keep/W FALSIFIED (economic) / INCONCLUSIVE (informational); LSTM entries archived"
original_report: gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md
original_verdict: "inside the report; closure gold_prediction/docs/lstm_final/LSTM_FINAL_VERDICT.md; certificate retraction gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md"
sealed_plan: "gold_prediction/docs/lstm_final/LSTM_FINAL_TEST_SPEC.md (frozen 2026-09-08T04:45Z, sha256 prefix 076c341e6919 as quoted in gold_prediction/docs/lstm_final/LSTM_FINAL_VERDICT.md:10-11, :50-51); the 2026-09-10 re-validation re-used existing techniques and had no seal of its own"
---

# The LSTM chain: entry-price look-ahead, retraction of the certificates, and the final re-validation

## Question

From June to August 2026 the project's main system was a chain on 1-minute bars: a multitask LSTM on 34 curated
features, followed by a "P-ROLL" keep/W filter and a GBM-graded exit, replayed with measured costs
(`gold_prediction/docs/archivio_lstm.md:27-29`). It ran on MGC (COMEX micro gold) and MBT (CME micro bitcoin), with
an older gold-spot system alongside (`gold_prediction/docs/archivio_lstm.md:31-33`). The re-validation of
2026-09-10 asked one thing: is there, inside the LSTM work already developed, any causally valid way of using the
signal that yields a monetisable edge on the assets already studied
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:8-9`)?

## Pre-registration

The chain itself (June-August) had no pre-registration in the later sense; the gates of that period are described
in `EARLY_WORK_NOT_IN_LEDGER.md`. Two later steps were frozen before any number:
- the definitive test of 2026-09-08 (`LSTM_FINAL_TEST_SPEC.md`), with allowed outcomes EDGE CONFIRMED / EDGE
  FALSIFIED / INSUFFICIENT EVIDENCE per head (`gold_prediction/docs/lstm_final/LSTM_FINAL_VERDICT.md:50-52`);
- the re-validation of 2026-09-10 bound itself to no new features, architectures, seeds or timeframes and no
  parameter changed after seeing results (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:11-14`).
  The economic break-even was stated as an accuracy threshold acc* = 0.5 + c/(2·E|r|): 51.930 % on MGC and
  54.239 % on MBT (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:105, :375-376`).

## What was run

1. **Discovery of the defect (2026-08-31).** The replay engine chose the entry bar by looking at its close and
   bought at its open, 59 seconds before that close existed, on every trade
   (`gold_prediction/docs/archivio_lstm.md:130-133`). The full account is in the study report, section 9.
2. **Retraction (2026-09-08).** An integrity audit made the missing entry mode a hard error and added four gates
   (G1 entry mode declared, G2 labelling fingerprint, G3 declared vs effective sizing, G4 causality)
   (`gold_prediction/docs/archivio_lstm.md:107-118`). It censused 18 namespaces of certificates
   (`gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:98`) and audited the keep/W selection with a null of
   the whole selection process (100 replicas × 400 replays) (`gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:22-27`).
3. **Re-validation (2026-09-10)** of 14 techniques with the framework `strategy_lab/validation/` (economic anchors,
   power declared first, typed nulls, non-zero benchmarks, exposure attribution, causality canaries), on the only
   two causally reconstructible test beds, about 865 000 bars of causal out-of-sample, MGC and MBT, 2025-05 → 2026-08
   (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:101-111, :361-364`).

## Result

- **Size of the look-ahead.** The defect was worth 0.020 % per trade against a net edge of 0.010 %; the 13-month
  gold certificate went from +24.06 to −14.22 with a causal limit entry (`gold_prediction/docs/archivio_lstm.md:134-135`).
  Across namespaces it was 0.0176-0.0200 % per trade, larger than the round-trip cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b], in 16 of 18 namespaces
  (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:316`).
- **Certificates.** Only 2 of 18 namespaces were reconstructible as causal evidence, and they are the two negatives:
  −40.5271 (gold) and −74.7160 (bitcoin); every positive total lives in a namespace without a declared entry mode
  (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:80-81, :95-96`). The production certificates (+36.4229 gold, +20.9157 bitcoin)
  were declared INVALID; 197 + 131 trades had counted as zero in the published sums
  (`gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:16-19, :611-612`).
- **Direction (T1).** AUC 0.49243 (gold) and 0.49447 (bitcoin) against economic break-evens 0.52729 and 0.55984,
  power 100 % (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:146-150`).
- **Frozen LSTM-only rule (T2).** Gross before costs −14.874 (gold) and −33.811 (bitcoin); same-frequency null
  p = 0.7416 and 0.7686; annualised alpha t −2.87 and −7.75, i.e. significantly negative
  (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:168, :172, :174, :184-187`).
- **Pivot "energy" in use (T3).** Rank IC net of `atr_pct` (one of the model's own inputs) +0.0131 and +0.0029, both
  intervals including zero (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:196, :199-200`).
- **keep/W selection (T6).** Observed argmax −10.6077, 0/25 cells meet the four pre-registered criteria;
  process null p = 0.1188; 77.2 % of the apparent gain is exposure reduction; the inferential gate had power 24.2 %
  (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:234-241`).
- **Overlay on third-party strategies (T7).** Minimum p 0.0918 against a BH rank-1 threshold 0.00833, with a gate
  that could be passed (minimum attainable p 0.001996) (`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:256-258`).
- **Size of the unpenalised search.** 93 226 configurations across labelling (89 291), LSTM hyper-parameters (3 600)
  and keep/W (335) had no null on their own selection process
  (`gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:467-469, :480-482`).

## Verdict

**0 CONFIRMED · 9 FALSIFIED · 3 INCONCLUSIVE · 2 INVALID** out of 14
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:22-30`); final line "LSTM CLOSED / FALSIFIED"
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:359`). The three INCONCLUSIVE are the never-used head `pivot_within_N` on gold (+0.0145 IC net of `atr_pct`,
interval excluding zero by two ten-thousandths, not replicating on bitcoin) and the `pivot_time_bucket` head on both
assets (AUC 0.51574 and 0.51933: a real "when" signal for which no monetisation was ever built)
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:207-226`). The two INVALID (confidence sizing, X3 graded exit) are measurable only on contaminated certificates
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:265-278`). The verdict was written by the research session applying the validation framework; it is recorded
in the registry, with keep/W `failed`, the two P-ROLL chain entries `invalid` and the three directional LSTM
entries `archived` (`gold_prediction/config/strategies/registry.json`, keys `keep_w_selezione_policy_sweep`,
`chain_proll_gold_mgc`, `chain_proll_btc`, `lstm_directional_mgc`, `lstm_directional_btc`,
`lstm_directional_gold_spot`). The chain is switched off by configuration and every entry point stops with
`LSTMChainDisabled` (`gold_prediction/CLAUDE.md`, section "Stato al 2026-10-16").

## Errata affecting it

The work *is* the erratum: entry-price look-ahead (2026-08-31), sizing switched on while documents said off, and
silent zero-contribution months (`gold_prediction/docs/research_next/PIPELINE_AND_W_AUDIT.md:16-19`). The
re-validation also corrected two of its own mistakes before reading verdicts: a canary with costs inside (which
produced z = −8.28 on bitcoin; the bare canary gives z = +0.51) and an underpowered gate treated as an error
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:113-122`). The 2026-10-09 official-cost recheck
moved the retracted look-ahead numbers again but changes no live verdict: with causal entry they were negative and
stay more negative (gold −14.2 → −19.0 %, bitcoin −46.2 → −94.7 %) (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:18-20`).
No entry in `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, which starts on 2026-10-11.

## What it shows and what it does not

It shows that, on MGC and MBT 1-minute bars from 2025-05 to 2026-08 with 34 curated features and this LSTM
architecture, the direction head is below the economic break-even with full power, and that every positive
historical total of the chain came from a non-causal entry price or from exposure reduction
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:294-295, :324-325`). No trade of the chain ever produced a broker fill
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:324-325`). It does not show that LSTMs cannot work on other inputs: the stated reopening conditions are a new
input class absent from the 34 features, a written economic hypothesis, and a powered pre-registration
(`gold_prediction/docs/lstm_final/LSTM_COMPLETE_REVALIDATION.md:373-376`). The `pivot_time_bucket` result is "not detected as a usable edge", not falsified as a signal.
