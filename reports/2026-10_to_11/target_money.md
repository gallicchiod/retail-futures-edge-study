---
ledger_campaigns: ["quadro_ricerca · target_soldi (esplorazione < 2023-09-28)", "quadro_ricerca · target_soldi conferma (2023-09-28 → 2025-09-28)"]
period: 2026-10-02..2026-10-02
instruments: [BTC (CME micro future MBT), ETH (CME micro future MET)]
verdict: "exploration: 13 of 25 pass stage 2 (5 valid on BTC, 8 on ETH void for a cost error); confirmation: 2 valid candidates, 0 passed"
original_report: quadro_ricerca/risultati/target_soldi/ESITO.md; quadro_ricerca/risultati/target_soldi/CONFERMA.md
original_verdict: inside the report
sealed_plan: "quadro_ricerca/PREREG_TARGET_SOLDI.md sha256 a07fe2b76a671ecd3bf45f7ae99fd7cdd12b57eff22eedb9f8e557a37a79fb99 (commit 1fa388f); two-stage amendment quadro_ricerca/PREREG_TARGET_SOLDI_EMENDAMENTO.md sha256 afbed55b614dee456bd99b72da3733d3acc4e567c64a68dadbfb2330fa5327d7 (commit 2c8e1ae)"
---

# Targets that count money (BTC and ETH micro futures, 15 minutes to 4 hours)

## Question

Earlier rounds found intraday direction on BTC/ETH that was predictable but not monetisable (the model was right on
small moves). If the training target itself counts money (sign weighted by |r|, return regression with Huber loss,
cost-aware targets), does a net margin appear, and does it hold out of sample?

## What was pre-registered

- Parent plan and two-stage amendment, both sealed before execution; exploration before 2023-09-28
  (`quadro_ricerca/risultati/target_soldi/ESITO.md:3-4`).
- Stage 1: 40 cells screened with a cheap model, discard rule fixed before: break-even cost ≥ 2.0 bps; a declared filter
  of at least 50 round trips a year (`ESITO.md:36-41`).
- Stage 2: full treatment (GBM, CME hours) on the survivors, Holm over 25, four criteria (`ESITO.md:47-50`).
- Power: a planted spy with known gross of 5 and 10 bps per round trip must be recovered at ≥ 0.60 (`ESITO.md:72-76`).
- Confirmation on 2023-09-28 → 2025-09-28: the two cells with the lowest Holm p among those passing all criteria
  (`quadro_ricerca/risultati/target_soldi/CONFERMA.md:3-5`). Interpretation written before: if nothing passes and the
  break-even is between 1 and 6 bps, report venue and capital needed **without declaring a strategy**
  (`CONFERMA.md:41-45`).

## What was run

40 stage-1 cells (all run), 25 stage-2 cells, four confirmation reads (`ESITO.md:38`, `:49`; `CONFERMA.md:7-14`). The
ledger has 40 exploration rows (stage 2 inside `metrics`) and 4 confirmation rows.

## Result

- Stage 1: 25 of 40 pass the break-even screen; target W4 never enters on any asset (inert by construction, not
  falsified) (`ESITO.md:38-45`).
- Stage 2: 13 of 25 pass all four criteria, 5 on BTC (valid) and 8 on ETH (void, see errata) (`ESITO.md:49-50`). The
  best valid cell, BTC 30-minute W1: net positive with 95 % CI above zero, Holm p 0.00000 (`ESITO.md:56`).
- Spy gate: 9 of 10 runs pass; W3 recovers 0.57 at 5 bps, just below the threshold (`ESITO.md:78-90`).
- Confirmation, two valid candidates (`CONFERMA.md:22-35`):

  | | BTC 30m W1 | BTC 1h W1 |
  |---|---:|---:|
  | net, exploration | positive ¹ | positive ¹ |
  | net, confirmation | about 10 % of exploration ¹ | about 10 % of exploration ¹ |
  | 95 % CI, confirmation | contains zero ¹ | contains zero ¹ |
  | net > 0 / beats null / 2 of 3 thirds | no / no / yes | no / no / yes |

  ¹ Values in bps omitted: next to the gross per trade of the ledger they give the cost [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b].

  The net falls by about 90 % out of sample; the break-even in confirmation falls inside the 1-6 bps band, so by the
  pre-written rule no strategy is declared (`CONFERMA.md:37-49`).
- Size: one MBT contract needs 36 937 USD of capital to stay at 20 % volatility; at 10 000 USD none of these cells is
  executable as is (`ESITO.md:109-111`).

## Verdict and by whom

"2 candidati validi, 0 passati" (2 valid candidates, 0 passed) (`CONFERMA.md:1`), written by the executing session
against the sealed rule. No separate validator verdict; model and effort not recorded. Holdout closed (`CONFERMA.md:56`).

## Errata affecting it

- **ETH was costed with the BTC contract's cost** (nineteen times too low): a
  BTC-only cost dictionary was used for both assets in the stage-2 and confirmation scripts. Found after the
  confirmation had been spent. It voids all ETH cells of stages 1 and 2 and the first two confirmation reads; with the
  true cost and the same positions the eight ETH "passes" all become negative
  (`ESITO.md:6-34`). The ledger keeps those rows, marked invalidated in `metrics`
  (`pipeline_pulita/research/ledger_riconciliazione.md:397`).
- **Four confirmation reads instead of one per candidate**: two were spent on the void ETH candidates; declared openly
  (`CONFERMA.md:16-20`; `ESITO.md:113-124`).
- **The spy gate was run after the campaign**, not before as the plan required: it confirms measurability a posteriori,
  it did not authorise the cells (`ESITO.md:99-101`).
- **Cost recheck with official IBKR fees (2026-10-09)**: the MBT round-trip cost became about 1.7 times higher; the 5 valid BTC exploration
  cells become 0/5 (estimate), confirmation stays 0/2 (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md`, row "Target
  sui soldi"; detail in its row 2).
- Count note: 27 cells pass stage 1 by the flag, 25 go to stage 2 (two ETH W4 cells removed by the 50-trades filter)
  (`pipeline_pulita/research/ledger_riconciliazione.md:325-326`).

## What it does and does not show

- It shows the gap between exploration and confirmation directly: 13 stage-2 passes, eleven with Holm p 0.00000, and none
  out of sample (`CONFERMA.md:51-54`).
- It concerns BTC and ETH micro futures at 15 minutes to 4 hours only. ETH was never correctly evaluated: a correct ETH
  run would need retraining 13 cells, not done because the upper bound already decides (`ESITO.md:28-32`).
- The report calls the confirmation window "never used by any choice" (`CONFERMA.md:3`); the same window had however been
  read by earlier direction rounds with other horizons and models (`quadro_ricerca/risultati/esplorazione_larga/CONFERMA.md:58-63`),
  so it is out of sample with respect to this exploration, not virgin.
