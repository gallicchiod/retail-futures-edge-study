# How to reproduce

> Updated on 2026-11-22 to this repository as published. The numbers of the study are in
> [`report/RAPPORTO_DI_RICERCA.md`](../report/RAPPORTO_DI_RICERCA.md) (English: [`report/RESEARCH_REPORT.md`](../report/RESEARCH_REPORT.md)); this page lists the data and the steps.

This repository contains **no market data**, raw or derived. The code of the two main phases is public: the first
phase in `phase1_lstm/` and the staged pre-registered pipeline (goal_train) in `pipeline/`, with its configuration in
`pipeline/config/`. This page says what data to buy again, from whom, for which symbols and dates; what the
computations need; in which order the pipeline ran; and, honestly, what cannot be reproduced from this repository
alone. Paths in backticks that start with a folder of this repository (`pipeline/`, `phase1_lstm/`, `data/`,
`ledger/`, `report/`, `errata/`) point here; the others point into the private archive of the project, from which
manifest names, symbol lists, date ranges, row counts and file hashes are cited (contents are not).

## 1. Market data to buy again

All market data of the goal_train pipeline come from **Databento**, dataset **`GLBX.MDP3`** (CME Globex). Each file was
requested in the DBN format, converted to Parquet, and both files' sha256 were recorded. The cutoff of every request is
**2025-09-28, exclusive** (field `fine_esclusa`). Continuous symbols use Databento's symbology: `XX.v.0` is the front
contract chosen by volume, `XX.c.0` and `XX.c.1` the first and second calendar contracts.

### 1.1 One-minute bars (schema `ohlcv-1m`)

Manifest: `quadro_ricerca/dati_famiglie/databento/manifest_minuto.json`. Start 2017-01-01 for all.

| symbol | rows | sha256 of the DBN file |
|---|---|---|
| `GC.v.0` (gold) | 3 048 047 | `bb2473f165eac4d69fcfc9781c9479e6cbb9436ad561d35de6bee8aee2d49ded` |
| `ES.v.0` (S&P 500) | 3 070 518 | `9ee03f4e65ae61913262c02200550c51996522a97b152dfd215057d1c058805d` |
| `NQ.v.0` (Nasdaq-100) | 3 067 386 | `2f109da013e55a6a8beb03bce7a30639a12b082a410c106268b5cbe572e112df` |
| `CL.v.0` (crude oil) | 3 061 919 | `263224728a261af4ca36ee6e7e31d3b1b38e7e955bbc2ce1fdcff7febf441769` |
| `NG.v.0` (natural gas) | 2 732 139 | `0af2a73f80a830f6f17e89c3b9981b1a865593a7eab830fe527fd7c6195c1dbc` |
| `ZN.v.0` (10-year note) | 2 876 887 | `3d9491c98afd8d0f861410431eb87afb98c7054595df5303a80d48b709275009` |
| `6E.v.0` (euro FX) | 3 036 909 | `87a5ef88358eda47ce916e3ad8058f81fa8770205c7724e587b54be293b37a3f` |
| `BTC.v.0` (CME Bitcoin) | 1 636 115 | `47d7ab39447873840e007fb72830c7155d0d97dae85935bfa8f9dc0ebebf7628` |

GC, ES and NQ are the research series of goal_train; CL, ZN, 6E and BTC are its cross markets
(`pipeline_pulita/research/s00_validazione/RAPPORTO_STADIO0.md`, "In breve").

### 1.2 One-minute best bid/offer quotes (schema `bbo-1m`)

Manifest: `quadro_ricerca/dati_famiglie/bbo/manifest_bbo.json` (39 files). The three traded micro contracts:

| symbol | requested range | rows | sha256 of the DBN file |
|---|---|---|---|
| `MNQ.v.0` | 2010-06-06 to 2025-09-28 (data start in May 2019) | 2 278 004 | `4b06f4850787540da2d893027da7e4d71f9608d4c55a0651e31f31fd1ff1ae47` |
| `MES.v.0` | same (data start in May 2019) | 2 281 049 | `0e32066ec2a54ff88656ed58e383448ceb1716dda16bdabc467f6560d3d7fb2a` |
| `MGC.v.0` | 2010-06-06 to 2025-09-28 | 5 141 909 | `6159a6dbdeb8f47cc335e1c190d0091f8c4467cfca0d3beef6a3dd0044ed6c08` |

The same manifest lists quotes of the large contracts for the years before the micros (`ES.v.0` and `NQ.v.0` 2010-06-06
to 2019-01-02, plus 2019-01-02 to 2019-05-05), and quotes of other instruments used by earlier campaigns.

**Quotes of individual contracts around the rolls.** For the roll days, 44 Databento jobs of `bbo-1m` on individual MGC
contracts (for example `MGCJ3`, `MGCM4`), each a few days around a roll, 2017-2025: 168 370 records in total
(`pipeline_pulita/docs/pipeline_pulita/dati/manifest_bbo_roll.json`, field `righe_totali`). The contract list and the
windows are in the manifest; how step 1.2 uses them is in `pipeline/s01_dati/README.md` and in
`pipeline/config/asset/GC.json`, key `negoziato.quote_roll`.

### 1.3 Daily bars (schema `ohlcv-1d`)

Manifest: `quadro_ricerca/dati_famiglie/databento/manifest_giorno.json`. 20 roots, each with `v.0`, `c.0` and `c.1`,
2010-06-06 to 2025-09-28: CL, BZ, NG, RB, HO, GC, SI, HG, ES, NQ, RTY, ZN, ZB, 6E, 6J, 6S, 6B, ZC, ZS, ZW.

The certified long system uses a separate daily file of Databento continuous `v.0`/`v.1` series 2010-2026 whose sha256 is
`0c434781928875dbd932506fc322ea25f3124fac463c8fb1b929bd548ecb37d9`
(`gold_prediction/storage/research/long_per_asset/certified_window_v3_20261009_costi_ibkr.json` (private, not under version control), key `info.sha256`).

### 1.4 Data that were bought but never opened

The confirmation set: 18 Databento files for 2025-09-28 to 2026-10-16 (`ohlcv-1m` of GC, ES, NQ, CL, ZN, 6E, BTC; `bbo-1m`
of `MGC.v.0` and of individual MGC contracts around the rolls), never decoded
(`pipeline_pulita/docs/pipeline_pulita/famiglie_intraday/manifest_conferma.json`, fields `file` and `non_aperti`). Anyone repeating the study can buy the same range and use it as genuinely unseen data, which the project
itself never did.

### 1.5 What it cost

The amounts paid for the data are not published here: they are the vendor's prices for these requests. There is no
invoice on disk; the private archive keeps the vendor's cost estimates (`get_cost`) next to each manifest. Vendor
prices change; ask the vendor for a quote before buying.

### 1.6 Free public data

- **CFTC Commitments of Traders**, futures-only, from the CFTC Public Reporting Environment
  (`https://publicreporting.cftc.gov/resource/<id>.json`): Disaggregated (`72hh-3qpy`), Traders in Financial Futures
  (`gpe5-46if`) and Legacy (`6dca-aqww`), filtered server-side to report dates up to 2025-09-27; macro and energy
  calendars read from public pages and filtered before writing; cost zero
  (`quadro_ricerca/dati_famiglie/FONTI_COT_CALENDARI.md`, sections 0-1; hashes in `MANIFEST_COT_CALENDARI.json`).
- **CME holiday and session rules**: from CME notices, encoded in the calendar configuration
  `pipeline/config/calendario/cme.json`, generated by `pipeline/tools/calendario/genera_cme.py`
  (`pipeline_pulita/docs/pipeline_pulita/RAPPORTO_STEP1.md`, section "Decisions for the author" (private title in Italian, line 145), point 3).
- **Costs**: the IBKR and exchange pages listed per instrument in `data/costs_ibkr_public.json`, with consultation dates;
  see the report, section 5.3, and `data/costs_ibkr_public.json`.

### 1.7 Data used only by earlier campaigns

The frozen base `quadro_dati` (gold and eight crypto assets) was built from IBKR historical bars, Binance and Coinbase
data and COT (`quadro_dati/config/assets/`, `quadro_dati/FREEZE.md`); some earlier work used TwelveData, Cboe and options
data. Those sources are not needed to reproduce goal_train and the last campaigns. IBKR does not serve futures contracts
that expired more than a year ago, so the IBKR minute files used for one volume check at step 3 of GC cannot be
re-downloaded for old contracts (`pipeline_pulita/docs/pipeline_pulita/RAPPORTO_STEP3.md`, line 106).

## 2. Software environment

The runs recorded these versions in their manifests: Python 3.12.3, numpy 1.26.4, pandas 2.2.2, pyarrow 23.0.1,
scikit-learn 1.4.2, shap 0.44.1 (`pipeline_pulita/research/notte_sistema_mnq/N_RISULTATI/nsm_aggrega_MNQ/manifest_nsm_aggrega_MNQ.json`,
lines 36-42). The private environment also had the Databento client 0.86.0, LightGBM 4.3.0 and PyTorch 2.14.0 (CPU), read
with `pip list` on 2026-11-17, not from a manifest. Operating system: Linux. Every model runs with one thread enforced and
verified (scikit-learn under `threadpoolctl`), which is what makes outputs identical bit for bit across runs
(`pipeline_pulita/docs/STRUTTURA_PIPELINE.md`, stage 5, "Un thread davvero"). Long runs were launched as transient
systemd user units with memory limits (`pipeline_pulita/docs/pipeline_pulita/PIANO_PIPELINE.md`, "Memoria").

## 3. The order of the pipeline

goal_train calls the stages in dependency order and skips any stage whose manifest says nothing changed
(`pipeline_pulita/docs/STRUTTURA_PIPELINE.md`, "In breve"):

1. **1.2 continuous data**: Databento one-minute bars → session grid, short gaps filled, roll corrections, sessions,
   quotes of the micro contract, second quote source at the rolls.
2. **1.3 data controls**: re-run identical bit for bit, shift test.
3. **2 inputs**: the 93 causal columns; **2v**: re-run, shift test, negative control with a planted look-ahead column.
4. **1.4 prices and costs**: adjusted log prices, ATR, traded contract, mean quotes, multiplier, tick, cost and
   half-spread per side (reads the outputs of stage 2); **1.4v**: seven checks with a planted target.
5. **3 labels**; **3v**: identical re-run, shift test, negative control, bit-for-bit comparison with the research sweep.
6. **4 model of "when" (C1)**; **4v**: same checks plus comparison with the research run.
7. **5 models of "how much" and "direction"**; **5v**: same checks plus byte-for-byte comparison with the research sweep.

Stages 6-10 were never integrated. Window: GC, ES and NQ, 2017-01-01 to 2025-09-26, with the hard mask ts < 2024-01-01
on every measurement. Recorded times: step 1 about 35 seconds, step 2 about 1 minute, step 3 1-2 minutes per market
(`pipeline_pulita/research/s00_validazione/RAPPORTO_STADIO0.md`, "In breve"); the regeneration from zero up to stage 4
took 3 h 46 min (`STRUTTURA_PIPELINE.md`, stage 4); up to stage 5, 18 h 52 min plus 8 h 27 min of CPU
(`pipeline_pulita/docs/PIANO_PROGETTO.md`, stage 5 row). The research campaigns of stages 3-6 and the later tests ran
their own sealed code on top of these outputs; their run times are in each campaign report.

The configuration of every stage is in `pipeline/config/` (common parameters, one file per asset, the exchange
calendar, the explained data exceptions, one file per stage from stage 3 on), sealed in `pipeline/sigilli.json`; the
command is `python -m pipeline goal-train` (`pipeline/README.md`). Before every run that used costs, the cost check ran
and had to exit with code 0 (report, section 5.3). In this release stages 3-5 run the external checker named by
`RFES_COSTS_CHECK`, and the costs are read with the public reader `pipeline/comune/costs_public_reader.py` from
`data/costs_ibkr_public.json` (`pipeline/README.md`, section "Costs in this release").

## 4. What is NOT reproducible from this repository alone

Said plainly:

- **Only part of the code is public.** The code of the two phases is here (`phase1_lstm/`, `pipeline/`), with a
  public cost reader. The research code of the single campaigns, the validators' recomputation scripts, the private
  cost reader and checker and the builder of the private ledger stay private: the private repositories also contain
  live-trading configuration and credentials in their history, which is why they cannot be opened as they are. A
  generic version of the validation tooling (walk-forward, nulls, power, cumulative Holm on a ledger, cost check from a
  single source file, causal entry/exit check) is published as a separate tool, with its own synthetic example.
- **No outputs are published**: no per-bar or per-day series, no labels, no predictions, no trade lists, no `.npz`
  arrays. Every number in this repository is an aggregate cited from a private file, with the file's path, so a reader
  can check it only with access to the archive or by recomputing from scratch.
- **The private cost test cannot be run from the public cost file alone.** It needs a reference price per future to
  check the bps band and the band itself, and both were removed because they come from vendor prices (report, sections
  5.3-5.4). The public reader replaces the band with your own price range (`RFES_PRICE_RANGE_FILE`, minimum and
  maximum of your price history per contract) and applies the same rules (`pipeline/README.md`, section "Costs in this
  release"). Spreads need the purchased quotes.
- **Bit-for-bit identity with the vendor is not guaranteed.** The project verifies its inputs by sha256 against its own
  manifests. A new download of the same symbols and dates may differ (vendor corrections, changes in the continuous
  symbology, format versions); compare the hashes above, and expect to re-derive rather than to match bytes if they
  differ.
- **The agents' work is not replayable.** Plans, code and verdicts were written by AI agents in sessions whose context is
  not part of the record; what remains is the versioned files they produced (report, section 10.5).
- **The explained data exceptions are published redacted.** The session calendar and the sealed parameters of every
  stage are in `pipeline/config/` as the pipeline read them. The sealed list of explained data exceptions
  (`pipeline/config/eccezioni/`) keeps instant, session, border position, class and reason of every entry, but not the
  vendor values its explanations quoted (open, high, low, close, volume and the quantities derived from them); for the
  entries from 2024-01-01 on only a fixed text remains. Step 1.2 reads only instants, sessions and positions, so the
  redacted files exclude the same rows (`pipeline/s01_dati/README.md`); the stage manifests record the sha256 of the
  public files, not of the private ones.

What a reader can do from this repository: buy the same data (section 1), run the pipeline of `pipeline/` on them
(`pipeline/README.md`), or apply the method of the report (section 6) with the published tool or their own code; use
the public cost file for commissions and fees and the purchased quotes for spreads; and check whether they reach the
same aggregates. Agreement would be a replication; disagreement would be
informative, and the private archive is the reference for resolving it.
