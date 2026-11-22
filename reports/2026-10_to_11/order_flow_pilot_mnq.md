---
ledger_campaigns: []
period: 2026-11-15..2026-11-16
instruments: [MNQ]
verdict: "not run: draft plan v1 NOT sealed; power computed before any data (probability of YES 0 % at every horizon); superseded by the closure of the research on 2026-11-16"
original_report: pipeline_pulita/research/pilota_flusso_ordini_mnq/A_PIANO.md
original_verdict: "none (no run, no validator); power in pipeline_pulita/research/pilota_flusso_ordini_mnq/A0_POTENZA.json"
sealed_plan: "none (BOZZA v1, NON SIGILLATA [draft v1, not sealed])"
---

# Order-flow pilot on MNQ: power only, never run (2026-11-15)

## Question

Order flow (signed trade volume, order-flow imbalance, top-of-book imbalance) is a source of information the
project never had at trade level: every test used bars and top-of-book quotes at one-minute resolution (quote sizes
were tried as directional inputs in October: the study report, section 8.4). The author's delegation of
2026-11-15 (`pipeline_pulita/docs/DELEGA_PILOTA_FLUSSO_ORDINI_MNQ_20261115.md`) asked one yes/no question: do
order-flow features raise the direction accuracy on MNQ enough to beat the retail cost break-even? It authorised **one**
data purchase (MNQ, one month, cap 40 USD), only after the author reactivated the data-vendor key, and required a sealed
plan before any download.

## What was pre-registered

Nothing was sealed. The proposer (Opus 5.5, effort high) wrote a **draft v1** of the plan before any pilot data, with no
call to the data vendor, not even the free cost estimate (`A_PIANO.md:1`, `:9-12`). Its design (`A_PIANO.md`, opening
items 1-15):

- pilot month October 2023 chosen by a mechanical rule independent of returns; two pre-declared data branches
  (trades + mbp-1 if both fit in 40 USD, otherwise trades only, otherwise stop) (items 2-3);
- two arms with the same L2 logistic model: bars only vs. bars + order-flow features; day-by-day walk-forward, first 5
  days training only, 17 test days (items 4-5);
- horizons 1, 5, 15, 30, 60 minutes; non-overlapping test observations in regular hours 6 630 / 1 326 / 442 / 221 / 102
  (item 6);
- decision at a whole minute t with features from events received before t, 1 s latency, entry and exit at the first
  admissible price after t + 1 s and t + h + 1 s (item 7);
- per-horizon gate: accuracy above break-even on realised amplitude and above the bars arm, both p ≤ 0.05 / cumulative N
  (item 9); family 10 p-values; **cumulative Holm on the Nasdaq perimeter as the gate**: N 1 351 (trades branch, rank-1
  threshold 3.70·10⁻⁵) or 1 356 (with mbp-1) (item 11; `A0_POTENZA.json`, keys `rami.*.N_cumulato`, `soglia_rango_1`).
  These N start from 1 336, the plan's NQ perimeter; the ledger builder's perimeter gives 1 334 (see ERRATA 69 in the MNQ
  night summary).

## What was run

Only the power computation, before any data (`a0_potenza.py` → `A0_POTENZA.json`). No data were bought, no vendor call
was made, no pilot file exists (`A_PIANO.md:9-12`; `pipeline_pulita/docs/PIANO_PROGETTO.md:51`).

## Result (power only)

From `A0_POTENZA.json` (branch `i_trades`; the mbp-1 branch gives the same break-evens):

| horizon | break-even accuracy (`pareggio_accuratezza`) | accuracy needed for 80 % YES (`scenari.mde80_congiunto.accuratezza_flusso`) | P(YES) at the literature effect (`scenari.letteratura.P_si_pct`) |
|---|---:|---:|---:|
| 1' | 0.5621 | 0.60226 | 0.0 % |
| 5' | 0.5278 | 0.62692 | 0.0 % |
| 15' | 0.516 | 0.71983 | 0.0 % |
| 30' | 0.5113 | 0.81088 | 0.0 % |
| 60' | 0.508 | 0.95761 | 0.0 % |

The literature effect assumed is accuracy 0.51 at 1' and 0.505 at 5' (`scenari.letteratura.accuratezza_flusso`): below
break-even at every horizon, so the probability of a YES is 0 %. The proposer wrote that the pilot could give an
informative NO at 1' and 5' and that at 15'-60' one month says nothing (`A_PIANO.md:3-7`).

## Verdict and by whom

No verdict: the test never ran. The draft contradicted the house rule "power below 60 % → no plan is written", so it went
back to the author with four questions (deviation from the power rule, how to read the outcomes, reopening of the
30-minute Nasdaq horizon closed by the Stage 5 return, buying mbp-1 alone) (`A_PIANO.md:626-640`;
`pipeline_pulita/docs/PIANO_PROGETTO.md:51`). On 2026-11-16 the author closed the research: the pilot stays at the power
calculation, the draft was never sealed, no data were bought — **trade-level order flow was never measured** on MNQ, MES or MGC in this project (the small
exceptions of the record are listed in the study report, section 8.4)
(`pipeline_pulita/docs/PIANO_PROGETTO.md:12`, `:51`).

## Errata affecting it

None recorded. While preparing the cumulative Holm count the proposer found that the shared cumulative-Holm script stops
with a TypeError when two trials share the same adjusted p (it prints N and the threshold first); listed as an open
limitation to fix before any pilot (`pipeline_pulita/docs/PIANO_PROGETTO.md:254`; `A_PIANO.md:640`).

## What it does and does not show

- It shows that, under the cost structure of MNQ at IB UK retail rates and the effect sizes the draft assumed as its literature scenario (an extrapolation by the
  proposer agent, not figures reported by a cited work), a
  one-month order-flow pilot could not have produced a YES at any of the five horizons.
- It does **not** show anything about order flow itself: no trade-level order-flow data on MNQ were ever examined. Whether order-flow
  features beat the break-even on MNQ, with more data or other horizons, is untested.
