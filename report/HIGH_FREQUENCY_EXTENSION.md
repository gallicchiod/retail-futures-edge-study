# Appendix I. The high-frequency extension (December 2026)

> DRAFT, prepared on 6/12/2026 on the local branch `lavoro/v2.2-estensione-hf`, before the verdict. Every `⟦…⟧` is filled
> only from the verdict of the `validator` of the extension (state file `estensione_hf/research/estensione_hf/STATO.md`
> in the private archive). Before the tag, `grep -rn "⟦" .` must print nothing. The Italian original is
> `ESTENSIONE_ALTA_FREQUENZA.md`; this is its translation.

## I.1 Why the study was reopened

The study closed on 27/11/2026 (section 8.12). On 2/12/2026 the author reopened it in a limited way, for two things never
tried: a third model that learns from the net results of the single trades of the complete strategy which trades to
take (a final filter), and the order flow (trades with the aggressor side) as an extra input. Everything else stayed
closed. The reopening line is in the plan of the pipeline; the ledger remains one, and the cumulative correction counts
every earlier trial.

## I.2 Plan

- Sealed plan `F1_PIANO.md` (sha256 `ee22091d…bb75`, 2026-12-05T21:04:46Z), with note 1 and amendment 1, both sealed
  before any result of the strategy was read.
- Markets: MNQ (data NQ) and MGC (data GC); MES only as a descriptive variant A. Horizons: 5, 15, 30, 60, 120 minutes.
  Development years 2019-2023; the 2024-2025 exam period stays closed ⟦unless opened by the author once: say so here⟧.
- Variants on the same horizons and years: A simple rule without trees; B the two GBMs without filter; C the simple
  filter; D the two GBMs with the third model; E the canary (third model on shuffled labels).
- Family of 20 p-values (2 markets × 5 horizons × {D minus B, D net > 0}). Power computed before the data
  (`P0_POTENZA.json`): ⟦cells with a possible verdict and cells only descriptive⟧.
- Declared before the seal: «D net > 0» has power equal to α by construction (the gross of B is about zero), so phase 1
  cannot say «pays the costs» with a verdict.
- Decision of the author of 6/12/2026, written before any result of D or E: the cell MNQ 120' is excluded (p = 1) after
  the look-ahead canary K-C2.D stayed red there (z 2.03 < 3); `F1_DECISIONE_DENNIS_20261206.md`.

## I.3 Results

⟦table per market and horizon: trades, right direction, gross and net per trade for A-E; D minus B with interval;
cumulative Holm; power⟧

⟦canary E: does the shuffled third model lose its edge?⟧

## I.4 Order flow (phase 2)

⟦recommendation «worth buying Databento» / «not worth it», with the quote; the author's decision with its date; if
bought, the result with and without flow⟧

## I.5 What changes in the conclusions

⟦one paragraph: the conclusion of section 13 holds / changes, and why; the coverage map gets ⟦n⟧ new rows⟧

## I.6 Ledger and errata

⟦ledger rows added (campaign, range of rows, new total); erratum 90 and later, if any⟧
