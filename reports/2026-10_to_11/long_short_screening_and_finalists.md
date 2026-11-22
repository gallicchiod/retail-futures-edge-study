---
ledger_campaigns: ["quadro_ricerca · screening_ls_20261002 (registro cf_registro → conferma_finalisti/REGISTRO_VARIANTI.md)", "quadro_ricerca · conferma_finalisti (conferma 2023-09-28 → 2025-09-28)"]
period: 2026-10-02..2026-10-02
instruments: [BTC (MBT, PAXOS spot), ETH (MET), ETH/BTC pair, MGC (gold)]
verdict: "screening: exploratory, not sealed (8 rules survive BH 10 %, 2 finalists); confirmation: F1 NON PASSA (0 of 4 criteria), F2 NON PASSA (2 of 4 criteria)"
original_report: quadro_ricerca/risultati/screening_ls_20261002/LEGGIMI.md; quadro_ricerca/risultati/conferma_finalisti/CONFERMA.md
original_verdict: inside the report (quadro_ricerca/risultati/conferma_finalisti/CONFERMA.md)
sealed_plan: "screening: none (LEGGIMI.md:1, 'NON sigillato'); confirmation: quadro_ricerca/PREREG_CONFERMA_FINALISTI.md, sha256 fc8842c050a78b12b821d5ddcdd699b29ccb0389ef9c7c01bba5aa9bbd49d5de, commit 77068dc0"
---

# Long/short screening on crypto and gold, and the confirmation of two finalists

## Question

Do simple, model-free long/short rules on BTC, ETH, the ETH/BTC pair and gold show a net margin in the exploration
window (before 2023-09-28), and do the best of them hold on the untouched 2023-09-28 → 2025-09-28 window?

## What was pre-registered

- **Screening: nothing.** It was an unsealed, uncommitted preliminary screen on the exploration window only
  (`quadro_ricerca/risultati/screening_ls_20261002/LEGGIMI.md:1-3`). Rules causal (position at close of t, paid at
  t+1), null = 300 circular shifts of the position, Benjamini-Hochberg at 10 % over 70 rules
  (`LEGGIMI.md:4-5`).
- **Confirmation: sealed** (`quadro_ricerca/PREREG_CONFERMA_FINALISTI.md`, sealed and committed in `77068dc0`, single
  read started nine seconds later: `quadro_ricerca/risultati/conferma_finalisti/CONFERMA.md:3-6`). Four criteria per
  finalist: (1) net above the 95th percentile of the null, (2) 95 % lower bound of the net > 0, (3) above always-long
  with the same costs, (4) Holm over 2 < 0.05 (`CONFERMA.md:8-21`). Interpretation written before: if neither
  passes, the two-direction strategies on this base close (`CONFERMA.md:86-89`).

## What was run

- Screening register: **192 attempts** in total — 70 rules with a null, 2 without, 48 limit-order baselines, 16
  limit-order robustness checks, 12 taker-flow correlations, 44 robustness checks of the survivors
  (`quadro_ricerca/risultati/conferma_finalisti/REGISTRO_VARIANTI.md:7-17`). All are ledger rows (192 rows, 114 with a
  p; 76 reconstructed from the grids written in the scripts, results only printed to the terminal:
  `pipeline_pulita/research/ledger_riconciliazione.md:386-389`).
- Survivors were checked on a second venue, an untouched pre-period 2015-07..2017-08 and a one-bar delay
  (`LEGGIMI.md:7`). Two finalists were chosen **after** seeing the exploration numbers (select-then-test, which the
  confirmation exists to correct: `REGISTRO_VARIANTI.md:19`): F1 = BTC 1-hour 72-hour time-series momentum, F2 = ETH/BTC
  daily 20-day momentum.

## Result

- Screening: 8 of 70 rules survive BH 10 % (`LEGGIMI.md:5`). BTC hourly reversal discarded as a venue/bounce artefact;
  limit-order fade discarded (margin from "grazing" fills); gold (GLD, COT): nothing passes BH (`LEGGIMI.md:9-14`).
- Confirmation, central cost, basis 10 % (`CONFERMA.md:10-21`):

  | | F1 BTC trend 72 h | F2 ETH/BTC 20 d |
  |---|---:|---:|
  | net per year | −19.66 % | +26.54 % |
  | 95 % CI of net | [−86.0; +41.6] | [−27.8; +80.9] |
  | raw p / Holm over 2 | 0.7153 / 0.7153 | 0.0340 / 0.0679 |
  | criteria met | 0 of 4 | 2 of 4 |

- F1 loses mainly through its short leg (−45.99 % a year gross in confirmation vs +3.32 % in exploration)
  (`CONFERMA.md:25-28`). F2 has the right sign but two years do not separate +26 % from zero (`CONFERMA.md:43-45`).
- Basis scenarios 0-15 % move F1 by 1.8 points and F2 by 0; they decide nothing (`CONFERMA.md:83-84`).
- Capital: one MBT contract needs about 16 106 USD of capital at 20 % volatility (`CONFERMA.md:67`); at 10 000 USD
  F1 wanted less than one contract 31.7 % of the hours (`CONFERMA.md:52`, `:60-61`).

## Verdict and by whom

**F1 NON PASSA, F2 NON PASSA** (does not pass), written in the confirmation report against the sealed criteria
(`CONFERMA.md:1`, `:21`). No separate validator verdict; model and effort not recorded. The holdout stayed closed
(`CONFERMA.md:93`).

## Errata affecting it

- **Cost error (2026-10-09).** The screening used a round-trip cost for MGC computed with the GLD ETF price as
  the futures notional, about eleven times too high (11.4 times: `quadro_ricerca/docs/CAUSA_ERRORE_COSTI.md:7-13`). The recheck
  with official IBKR fees leaves the screening unchanged (its null p is on the gross, so BH is unchanged) and F1/F2
  still NON PASSANO (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md`, rows "Screening L/S" and "Conferma
  finalisti F1, F2").
- The variant register says the screening CSVs were committed; they are git-ignored and exist only on disk
  (`pipeline_pulita/research/ledger_riconciliazione.md:322-324`).

## What it does and does not show

- It shows that the two selected long/short rules on BTC and ETH/BTC did not pass a sealed single-read confirmation on
  2023-09-28 → 2025-09-28, with retail costs.
- The confirmation window was not virgin: read four times by the target_soldi campaign, BTC trend already seen to 2026
  by an earlier screening, finalists chosen among 192 variants; all of this biases **towards** passing, so the "no"
  holds a fortiori (`CONFERMA.md:95-99`).
- F2 is "not detected", not disproved: its confidence interval spans zero. Gold was only screened, not confirmed.
