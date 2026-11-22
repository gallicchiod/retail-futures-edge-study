---
ledger_campaigns: ["gold_prediction registry · LONG_PER_ASSET_VOL_TARGET"]
period: 2026-10-09..2026-10-09
instruments: [ES/MES, GC/MGC, BTC/MBT (withdrawn)]
verdict: "registry status: long_vol_target_es certified (PASSA [passes]); long_vol_target_gc certified, AL LIMITE (50,0 %) [borderline]; long_vol_target_btc failed (NON PASSA [does not pass], withdrawn 2026-10-09); deployable false"
original_report: gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md (with ERRATA of 2026-10-09 and ERRATA 2) · quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md
original_verdict: gold_prediction/config/strategies/registry.json (entries long_vol_target_es, long_vol_target_gc, long_vol_target_btc) · gold_prediction/config/long_asset.json (certificate.esito, ritirati.BTC)
sealed_plan: none (rule frozen in gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md §2 before the single holdout read); certified numbers sha256 35d5a7b4ab67910ddc8eb94c165862d76b5ec39e0b62c1cc00cb8e864277b65b (gold_prediction/config/long_asset.json, certificate.sha256_numeri)
---

# The certified long-per-asset system and the official IBKR cost recomputation (9 October 2026)

> Same ledger campaign, first summary: the certification of 2026-09-13 (rule, holdout read, robustness) is in
> [`../2026-06_to_09/2026-09-13_long_per_asset_certification_track_a.md`](../2026-06_to_09/2026-09-13_long_per_asset_certification_track_a.md).

## Question

Two linked questions. (1) Does a plain long position per asset, sized monthly on its own volatility, meet the
author's criterion "net of measured costs > 0 and at least half of the months positive" on ES, gold and bitcoin?
(2) On 2026-10-09 an error in the project's cost floor was found; the author then ordered that every cost come from a
single file of official Interactive Brokers UK (IBKR Pro) and exchange fees, and that every verdict that used costs be
rechecked. Which verdicts change, and does the certified long system survive?

The registry entries were certified on 2026-09-13 and updated on 2026-10-09 (`updated_utc` of the three entries in
`gold_prediction/config/strategies/registry.json`); the ledger dates the 3 rows 2026-10-09 for that reason.

## What was pre-registered

- No sealed plan in the later sense. The rule was frozen in writing before the single holdout read
  (`gold_prediction/docs/VERDETTO_LONG_PER_ASSET_20260913.md`, §2): exposure `min(1.5; σ_target / σ_60)` with σ_60 the
  annualised 60-day daily volatility; σ_target 10 % for ES and GC, 40 % for BTC; decision at the last close of the month,
  position active from the close of the first day of the next month; measured costs on every exposure change plus 4 / 5
  / 12 rolls a year for ES / GC / MBT and a −6.5 %/year future drag for bitcoin; no filter, no signal, no threshold.
- Criterion, declared by the author: net > 0 and at least half of the months positive (`VERDETTO_LONG_PER_ASSET_20260913.md`, §1).
- No power calculation, no null: the document states it is a baseline, not an edge ("NON E' UN EDGE", registry notes;
  `VERDETTO_LONG_PER_ASSET_20260913.md`, §4).
- Holdout from 2026-06-01, read once on 2026-09-13 (`gold_prediction/config/long_asset.json`, `holdout_start`;
  `VERDETTO_LONG_PER_ASSET_20260913.md`, §5).

## What was run

- 2026-09-13: certification on the window up to 2026-05-29 (ES and GC from 2010-06, BTC from 2014-09), holdout read
  2026-06-01 → 2026-09-04, 70 trading days (`VERDETTO_LONG_PER_ASSET_20260913.md`, §3 and §5).
- 2026-10-09: official cost file `quadro_ricerca/COSTI_IBKR.json` (sha256
  31e1fc0fe6bdcdfff176e8dd733136c9b9ca41058d30e525ee6adcf77a4b2167, 51 instruments under `strumenti`), a rule document
  (`gold_prediction/REGOLA_COSTI.md`) and a fail-closed test (`quadro_ricerca/costi/controllo_costi.py`). Every
  cost-using verdict of both research repositories was rechecked (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md`,
  "Tabella completa"). The long system was recertified twice that day: first with only the commission replaced, then
  (ERRATA 2) with commission + fee in dollars from the official file plus a half-tick floor on the measured half-spread
  (`VERDETTO_LONG_PER_ASSET_20260913.md:21-31`).

## Result

Official per-side commission + fee used by the engine: MES 0.61 USD, MGC 0.96 USD
(`VERDETTO_LONG_PER_ASSET_20260913.md:25-26`); MBT 2.01 USD (0.85 IBKR + 1.15 CME + 0.01 regulatory) instead of the
0.47 USD written by hand in the old cost book (`VERDETTO_LONG_PER_ASSET_20260913.md:5-8`).

Certified window, `vol_target`, after ERRATA 2 (`VERDETTO_LONG_PER_ASSET_20260913.md:36-40`; same figures in
`config/long_asset.json`, `certificate.esito`, for the numbers file
`gold_prediction/storage/research/long_per_asset/certified_window_v3_20261009_costi_ibkr.json` (private, not under version control), sha256 above):

| asset | net cumulative | CAGR | Sharpe | positive months | cost per year ¹ |
|---|---:|---:|---:|---:|---:|
| ES full window (2010-06 → 2026-05) | +246.76 % | 7.86 % | 0.696 | 66.7 % | [omesso] |
| GC full window (2010-06 → 2026-05) | +108.16 % | 4.56 % | 0.450 | 50.0 % | [omesso] |

¹ [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b].

- **ES passes** (66.7 % of months positive). **GC is at the limit**: exactly 50.0 % of months positive, the criterion
  "≥ 50 %" is touched, not exceeded with margin, and is not to be presented as "passes"
  (`VERDETTO_LONG_PER_ASSET_20260913.md:43-44`).
- **BTC does not pass** on the full certified window 2014-09-17 … 2026-05-29: positive months fall from 52.5 % to
  48.2 %, net cumulative from +2 664 % to +202 %, Sharpe from 0.83 to 0.43 (`VERDETTO_LONG_PER_ASSET_20260913.md:5-8`).
  The window was not redefined to the MBT era only (from 2021-05-03, where it would pass at 50.8 %): that would be a
  choice made after seeing the result (`VERDETTO_LONG_PER_ASSET_20260913.md:9-10`). MBT is not available to IB UK retail
  clients (`VERDETTO_LONG_PER_ASSET_20260913.md:11-12`). BTC was withdrawn by the author on 2026-10-09
  (`gold_prediction/config/long_asset.json`, `ritirati.BTC`).
- **Capital**: at 10 000 USD the rule is not executable as certified with whole contracts: ES is in position on 52 % of
  days and GC on 43 %, positive months 36 % and 25 % (`VERDETTO_LONG_PER_ASSET_20260913.md:49-53`). With 10 000-15 000
  CHF the ES system holds 0 contracts almost always (`pipeline_pulita/research/paper_long_asset_es/A_PIANO_PAPER_ES.md:12, 97-98`).
- **Holdout** (70 days, before the cost change): ES +0.7 %, GC −1.0 %, BTC +4.2 % net
  (`VERDETTO_LONG_PER_ASSET_20260913.md:138-142`); the holdout was not re-read to recompute its costs
  (`VERDETTO_LONG_PER_ASSET_20260913.md:54`).
- **Status**: `deployable: false` until the author gives written approval for real money; no live adapter exists
  (`gold_prediction/config/system_mode.json`, `long_per_asset.deployable` and `note`).

Other verdicts after the cost recheck (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md`, "In testa"): besides BTC,
the 5 BTC cells of the target-on-money exploration go from pass to non-pass (an estimate at unchanged positions, not an
exact rerun); a power claim of the "triangle" pilot becomes false against the floor; all other rechecked verdicts are
unchanged, and none moves from fail to pass.

## Verdict and by whom

Certification recorded in the strategy registry with `status: certified`, `parameters_frozen: true`,
`deployable: false` (`VERDETTO_LONG_PER_ASSET_20260913.md`, §6); after the recomputation the registry reads
`certified` for ES and GC (GC noted "AL LIMITE … non si presenta come «passa»") and `failed` for BTC
(`gold_prediction/config/strategies/registry.json`, `note` of each entry). BTC's withdrawal and the recertification are
written decisions of the author (`VERDETTO_LONG_PER_ASSET_20260913.md:4, 22`). No model or effort is recorded for these
rows (`pipeline_pulita/research/ledger_riconciliazione.md:35-39`).

## Errata affecting it

- **The cost error itself** (`quadro_ricerca/docs/CAUSA_ERRORE_COSTI.md`, §1-4): the sealed cost floor computed the
  notional of a micro gold future (MGC) from the price of a gold ETF share instead of the future, so the commission per
  round trip came out 11.4 times too high (`quadro_ricerca/docs/CENSIMENTO_VERDETTI_COSTI_MGC.md:3-5`); one flat
  0.95 USD micro fee was applied to all micros, 2.1 times too low for MBT and 3.1 times too high for MET
  (`CAUSA_ERRORE_COSTI.md`, §5). No test checked the commission against the contract price, and readers checked the
  sealed file's hash, which froze the error (`CAUSA_ERRORE_COSTI.md`, §4). The same section lists seven earlier cost
  mistakes between 28/07 and 07/10 with one common cause: costs written by hand or derived in each study, never read
  from one sourced table (`CAUSA_ERRORE_COSTI.md`, §6).
- **The long system's old book** used 0.47 USD per leg for all micros, with no exchange fee and no spread floor
  (`gold_prediction/config/long_asset.json`, `execution.commission_note`).
- **Bitcoin before 2021-05-03**: MBT did not exist and the notional was BTC spot × 0.1, against cost rule 3 (notional
  only from the future's own price); no IBKR cost is definable on that part (`RICONTROLLO_VERDETTI_COSTI.md`, row 1).
- The September v1 numbers file was overwritten in place on 2026-10-09 and restored byte-identical from the archive
  (`VERDETTO_LONG_PER_ASSET_20260913.md:45-48`).

## What it does and does not show

- It shows a documented, reproducible long baseline on ES that meets the author's monthly criterion after official
  IBKR UK costs, and the same baseline on gold exactly at the 50.0 % threshold.
- It does not show an edge: there is no timing and no forecast; it collects the asset premium with risk sizing, with
  the drawdowns of its tables (`VERDETTO_LONG_PER_ASSET_20260913.md`, §4).
- It does not show that the system can be run with 10-15 thousand CHF: with whole micro contracts it cannot.
- It is not deployable and was never traded.
