---
ledger_campaigns: ["quadro_ricerca · exchange_20261004 (esplorazione)", "quadro_ricerca · exchange_20261004 (conferma)", "quadro_ricerca · exchange_20261004 (conferma carry)"]
period: 2026-10-04..2026-10-04
instruments: [crypto perpetual futures on non-IBKR exchanges (alt/BTC pairs, BTC and ETH funding carry), BTC spot + CME MBT (basis)]
verdict: "Nessuna strategia di questa delega passa (no strategy of this delegation passes): N a) fails confirmation; carry fails confirmation (excess over T-bill +0.03 %/year); N b) and basis fail exploration"
original_report: quadro_ricerca/risultati/exchange_20261004/RAPPORTO_EXCHANGE.md; quadro_ricerca/risultati/exchange_20261004/DECISIONE.md
original_verdict: inside the report (quadro_ricerca/risultati/exchange_20261004/DECISIONE.md; quadro_ricerca/risultati/exchange_20261004/CONFERMA_CARRY.md)
sealed_plan: "quadro_ricerca/PREREG_EXCHANGE.md sha256 3cb5625eb405df244c1cbfab415ed9678c73674c8cbc7dc85115486e1ababecc (commit 43a7e5b); carry amendment quadro_ricerca/PREREG_EXCHANGE_EMENDAMENTO_CARRY.md sha256 8ebc8f25b3bd127297027815c06592da3d6be1bc4680b2375918566c47eb682b (commit 84fd17c)"
---

# Crypto on exchanges and on IBKR: pair momentum, funding carry, CME basis

## Question

Can crypto strategies that need shorting or perpetual futures, which a Swiss retail client cannot trade at IB UK, give a
net margin: (N a) alt/BTC pair momentum on perpetuals, (N b) spot plus margin short, the funding-rate carry on BTC and
ETH, and the CME basis (BTC spot long + MBT short)?

## What was pre-registered

- Plan sealed before any test (`quadro_ricerca/risultati/exchange_20261004/DECISIONE.md:3`). Six criteria per test
  (net and 95 % CI, null, correlation with long, stability by year, robustness, a liquidation/risk criterion c6), Holm
  over the tests (`quadro_ricerca/risultati/exchange_20261004/RAPPORTO_EXCHANGE.md:39-49`).
- Costs from a separate cost file for the exchanges (perpetual taker 6 bps, the most expensive among verified venues,
  plus measured half spread with a 1-tick floor before 2023-06; spot 10 bps); IBKR side Paxos and MBT
  (`RAPPORTO_EXCHANGE.md:56-64`). These exchange fees are outside the project's single IBKR cost file; the official-fee
  recheck says the non-IBKR venues stay outside that rule and are declared as such
  (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md`, row "Exchange").
- Carry amendment, sealed before the single read of its confirmation window: verdict on the venue with the **lowest**
  average funding (`quadro_ricerca/risultati/exchange_20261004/CONFERMA_CARRY.md:3-11`).

## What was run

Four exploration tests, one confirmation of N a) on 2022-2025 read once, and one confirmation of the carry on
2023-09-28 → 2025-09-27 read once (`RAPPORTO_EXCHANGE.md:3-4`, `:43-49`; `CONFERMA_CARRY.md:3-5`). Ledger: 4 + 1 + 1 rows.

## Result

| test | window | net per year | 95 % CI | p | outcome |
|---|---|---:|---|---:|---|
| N a) pairs on perpetuals | exploration 2020-2021 | +23.9 % | [+4.9; +48.0] | 0.002 | passes exploration |
| N a) | confirmation 2022-2025 | +6.3 % | [−6.0; +18.2] | 0.080 | fails c1, c2 |
| N b) spot + margin short | exploration 2018-2021 | +13.9 % | [−1.4; +29.3] | 0.001 | fails c1 |
| funding carry | exploration 2020-2023 | +10.5 % | [+7.0; +14.7] | 0.001 | fails c6 only |
| CME basis | exploration 2017-2021 | −0.3 % | [−2.6; +1.8] | 0.001 | fails |

(all from `RAPPORTO_EXCHANGE.md:43-49`; `DECISIONE.md:27-29` gives N a) confirmation CI [−6.0; +18.2] and N b) +14.2 %
[−0.6; +30.3], small differences with the criteria table, unexplained in the files.)

- The carry's only failure in exploration was one ETH liquidation under the sealed rule (last-price hourly maximum);
  under the venue's mark-price rule it would not have happened (`DECISIONE.md:33-41`). The amendment changed the rule
  and read the confirmation once.
- Carry confirmation on the verdict venue (Deribit): net +4.75 % against a T-bill of +4.72 %, excess +0.03 % a year,
  95 % CI [−1.59; +1.94]; criterion 1 fails (`CONFERMA_CARRY.md:9-17`). Only the highest-funding venue beats the T-bill
  with a CI above zero, but it is not the sealed verdict venue and choosing it after seeing results is excluded
  (`CONFERMA_CARRY.md:41-44`).
- IB UK offers a Swiss retail client no crypto futures and no crypto short or margin; basis and CME SOL/XRP futures
  would need Professional classification (`DECISIONE.md:72-74`).

## Verdict and by whom

"Il carry NON passa" and "Nessuna strategia di questa delega passa" (the carry does not pass; no strategy of this
delegation passes) (`DECISIONE.md:11-14`; `CONFERMA_CARRY.md:9`). Written by the executing session against the sealed
criteria; the decision document gives no recommendation (`DECISIONE.md:4`). No separate validator verdict; model and
effort not recorded.

## Errata affecting it

- Execution-delay discrepancy found: the earlier N replica executed at the signal close, while the sealed F2 family
  requires a one-day delay; with the sealed delay the gross was higher (+27.5 %), so the discrepancy did not inflate
  results; this delegation uses the sealed delay (`RAPPORTO_EXCHANGE.md:31-33`).
- The carry rule was amended after the exploration failure had been seen; declared, sealed before the confirmation read
  (`DECISIONE.md:40-41`; `CONFERMA_CARRY.md:3-5`).
- Official-fee recheck (2026-10-09): MBT corrected, outcome unchanged (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md`,
  row "Exchange").

## What it does and does not show

- In 2023-2025 the funding carry earned essentially the risk-free rate on the prudent venue; it is not an excess return
  after costs there (`CONFERMA_CARRY.md:36-40`).
- The tested strategies are not executable by a Swiss retail client at IB UK; they would need unregulated (no FINMA
  licence) exchanges with counterparty risk (`DECISIONE.md:72-78`). This is outside the study's main perimeter (IB UK
  retail futures) and is reported for completeness.
- N a) "not detected" in confirmation (CI spans zero), not disproved.
