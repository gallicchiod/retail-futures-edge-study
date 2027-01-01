# pipeline: the staged pre-registered pipeline

This folder holds the code of the last and most careful system built in the study: a pipeline that goes from raw
one-minute futures bars to labels, to a model of *when* a large move arrives, to models of *how large* and *which way*.
Internally, and in every original document, it is called **goal_train**. That is the name of its single command
(`python -m pipeline goal-train`) and of the plan it implemented. The public name is **staged pre-registered pipeline**:
each stage was planned and sealed before its numbers were read, and the whole pipeline can be rebuilt from scratch.

> **Without the paid data, this code does not reproduce the study.** The inputs were bought from a market-data vendor
> (Databento: CME Globex one-minute bars and one-minute best bid/offer quotes) or downloaded from the broker (IBKR
> volume files). Their licence does not allow redistribution, so none of them is here, and neither are the outputs
> built from them. What you can run without them: the unit tests (synthetic data) and the synthetic example in
> `examples/synthetic/`, which only shows that the code runs.

The research question, the method and the results are in the study report (`RESEARCH_REPORT.md`, Italian original `RAPPORTO_DI_RICERCA.md`, of the study
repository; section numbers below refer to it). This README describes the code.

## What the stages do

| stage | module | output folder | what it does |
|---|---|---|---|
| 1.2 | `s01_dati/s1_2_continui.py` | `1_dati` | one-minute continuous series on the exchange calendar grid: gaps, rolls, quotes of the traded micro contract |
| 1.3 | `s01_dati/s1_3_controlli.py` | (checks) | bit-identical re-run and the shift test (data available up to an instant give the same rows) |
| 2 | `s02_ingressi/step2_input.py` | `2_input` | the causal input columns, 93 of them (report section 2.2 [N42]): technical indicators, clock, known-in-advance calendar, COT, cross markets |
| 2v | `s02_ingressi/verifica2.py` | (checks) | verification of the inputs, with an independent count (`tools/conferma/conteggio_d55.py`) |
| 1.4 | `s01_dati/s1_4_prezzi_costi.py` | `3_prep` | tradable prices and cost per side (broker fee + exchange fees + half spread, spread floor one tick) |
| 1.4v | `s01_dati/verifica3.py` | (checks) | verification of prices and costs |
| 3 | `s03_etichette/stadio.py` | `s03_etichette` | labels: what to predict (when, how much, which way), their checks and the plateau rule |
| 3v | `s03_etichette/verifica.py` | (checks) | verification of the labels against the research sweep |
| 4 | `s04_quando/stadio.py` | `s04_quando` | the *when* model C1: gradient boosting on 59 columns of volatility, clock and calendar, calibrated |
| 4v | `s04_quando/verifica.py` | (checks) | verification against the research run |
| 5 | `s05_quanto_verso/stadio.py` | `s05_quanto_verso` | *how much* (regression, three markets) and *which way* (three classes, Nasdaq and gold only) |
| 5v | `s05_quanto_verso/verifica.py` | (checks) | verification against the research sweep |

The stage numbers follow the plan of ten stages (report section 2.2). Stages 6 (trade selection) to 10 (final
judgement) are not here: stage 6 was run in research and falsified (0 admissible cells out of 32, report section 8.2
[N116]), and stages 7-10 were closed without being run. Each stage folder has its own README with inputs, outputs,
checks and results.

`goal_train.py` calls the stages in dependency order (stage 1.4 reads the output of stage 2, which is why the order
is 1.2 → 1.3 → 2 → 2v → 1.4 → 1.4v → 3 → 3v → 4 → 4v → 5 → 5v) and skips a stage when its manifest says that nothing
changed. `__main__.py` is the command line; `comune/` holds what every stage shares.

## How it is built, and why

- **One configuration file per subject, no defaults in the code.** `config/comune.json` (common parameters),
  `config/asset/<ASSET>.json`, the exchange calendar `config/calendario/cme.json`, the list of explained data
  exceptions `config/eccezioni/<ASSET>.json`, and one file per stage from stage 3 on. A key that the code reads and the
  file does not have is a hard error (`comune/config.py`, class `Nodo`). Reason: a silent default once changed results
  without anyone noticing.
- **Seals.** Before computing, every stage checks the sha256 of each configuration file it reads against
  `sigilli.json`. A changed file must be resealed (`python -m pipeline sigilla`), which is a visible act in the history.
- **Manifests.** Next to its outputs every stage writes `stadio_<id>.json`: the fingerprint of its inputs (sha256 of the
  upstream outputs and of the configuration files), of its code (sha256 of every Python file reachable from the stage
  module, found by reading the imports with `ast`), its parameters and the commit. `goal_train` recomputes a stage only
  if that fingerprint changed. A manifest that does not match its files is a hard error, never a silent re-run.
- **Schemas.** `schemi/s0N_*.json` fix the columns and types of the outputs of stages 3, 4 and 5; stages 1 and 2
  write their schema inside their outputs (`catalogo.json`, `interfaccia.json`).
- **Definitive inputs only.** Stages 3, 4 and 5 refuse an input that was not produced by an official `goal_train`
  run (not `--prova`), at the expected level, with its verification passed, with the current sealed code and
  configuration (`comune/definitivi.py`).
- **Bit-identical regeneration.** After every integration the whole pipeline was rebuilt from scratch on gold (GC),
  S&P 500 (ES) and Nasdaq 100 (NQ), and the outputs had to be identical to the bit to the research runs; the stages
  after read only those definitive outputs (report section 6.1 [N30]). The verifications 3v, 4v and 5v compare with
  the research runs, which is why they need those runs on disk (`RFES_OUTPUT_ROOT`, below).
- **Causality, prices included.** No decision uses data that did not exist at the moment of the action: features,
  labels and also the entry and exit prices (report section 6.4). One defect got through: in stage 4 two partner
  columns (`x_rv1380_<p>`) could read a filled minute of a gap still open at the decision instant, and the stage's
  shift test could not see it, because it cuts the partners from the already-filled file; it was found after the
  closure and is corrected only in the exam trial, not in the code here (erratum 83). The cut-off `taglio_utc` (2025-09-28) is enforced by
  `comune/taglio.py` on every read; stage 3 and later never see a row from `esame_dal` (2024-01-01) on, the closed
  2024-2025 exam that the pipeline never opened (a separate trial opened it once on 24/11 for the stage 4 model
  only: report, section 8.9); from `conferma.oscura_prezzi_dal` on no price is printed in a manifest or
  an error message (the confirmation period).
- **Costs from one file.** Fees come only from the official broker and exchange schedules, through one reader
  (`comune/costi.py`); spreads only from measured quotes of the exact traded contract, with a floor of one tick (report
  section 5.3). Research is done on the large contracts (GC, ES, NQ); every trade is costed on the micro (MGC, MES, MNQ).
- **One thread.** Every model fit runs single-threaded (`comune/thread.py`) so that the outputs do not depend on the
  machine.

## What it made it possible to find out

Results are quoted from the study report, with its labels; nothing here is new.

- The early steps reproduce to the bit from scratch on GC, ES and NQ (stage 0, confirmed by the validator; report
  section 6.1 [N30]).
- The *when* is measured, but modest and almost all clock and volatility: the stage-4 model predicts whether a move of at least 0.75 typical ranges arrives in
  the next 30 minutes with an AUC of 0.864 on the Nasdaq, 0.853 on the S&P 500 and 0.839 on gold, mean of five test
  years 2019-2023 [N14] [N187]; to the third decimal it is the same for the frozen code and for the model with the two
  partner columns made causal (erratum 83). It is almost all clock and volatility: the technical indicators add +0.001 to +0.0025 of AUC,
  below the +0.015 written in advance, so stage 4 on the indicators is falsified [N84] (report section 8.2).
- The *which way* exists in places but does not pay the cost: stage 5 confirmed, on the same years, a direction at 30
  minutes in 3 cells out of 7 (Nasdaq and gold), with an AUC between 0.53 and 0.56 [N130], against a break-even of
  52.1 % right directions on the Nasdaq at the most moving moments [C98]; trade selection (stage 6) found no admissible cell out of 32 [N116]
  (report section 8.2).
- Because the pipeline is rebuilt at every change, a number in a report can always be traced to the code, the
  configuration and the input files that produced it.

## Paths and environment variables

The original configuration held absolute paths of the author's machine. In this release every path in the
configuration is a placeholder `${NAME}`, replaced when the value is read (`comune/config.py`, `espandi`). An unset
variable is a hard error; there is no default.

| variable | what it points to |
|---|---|
| `RFES_DATA_ROOT` | the input data (layout below) |
| `RFES_OUTPUT_ROOT` | where the stages write (`<root>/<asset>/<stage folder>/...`), and where the research reference runs for 3v, 4v, 5v and the stage-3 input `audit_indicatori/cluster.json` live |
| `RFES_COSTS_FILE`, `RFES_COSTS_READER` | the cost file and its reader (next section) |
| `RFES_PRICE_RANGE_FILE` | only with the public cost reader: minimum and maximum of your own price history per contract |
| `RFES_COSTS_CHECK` | command line of the external cost checker that stages 3-5 run first (fail closed) |

Layout of `RFES_DATA_ROOT` expected by the configuration (it mirrors the private archive):

| path under the data root | content |
|---|---|
| `databento/` + `manifest_minuto.json` | one-minute bars (Databento GLBX `ohlcv-1m`, parquet converted from DBN, with the DBN sha256) |
| `bbo/` + `manifest_bbo.json` | one-minute best bid/offer of the micro contracts (`bbo-1m`) |
| `bbo_MGC_roll/`, `misure/preventivo_quote_roll_MGC_2017_2025.json` | second source of MGC quotes around the rolls, and its symbology |
| `MANIFEST_COT_CALENDARI.json`, `cot/`, `calendari/` | CFTC positions and the macro calendars (FOMC, CPI, NFP, EIA) |
| `ibkr/raw/TRADES/`, `ibkr/manifest_TRADES.json` | IBKR one-minute volume files used to check the roll volume |
| `def_reference/` | the reference table of the earlier feature set, used only by the comparison `confronta-def` on GC |

## Costs in this release

The study read its costs from the private `COSTI_IBKR.json` through the private `costi_ibkr.py`. They stay private
because the file also holds vendor prices. `sigilli.json` → `costi_ammessi` declares two admitted pairs of cost file
and reader:

- **private**: the pair the study used (`COSTI_IBKR.json` sha256 `31e1fc0f…`, reader `316e9d96…`). With the private
  data and these two files every stage computes what it computed in the study;
- **public**: `data/costs_ibkr_public.json` of this repository (the public extract of the same file, version
  2026-10-09, built by `scripts/make_public_costs.py` of the study repository: IBKR commission, exchange and
  regulatory fees, multiplier and tick, each with source URL and date; vendor prices removed) read by
  `comune/costs_public_reader.py`. The pipeline also needs a plausible price band per contract (it refuses a price
  outside it); the public file does not carry it, so the public reader derives it from `RFES_PRICE_RANGE_FILE` (your
  own minimum and maximum) with the same rules as the private generator.

The spread is never in the cost file: stage 1.4 measures it from the quotes of the exact contract, with a floor of one
tick. Without measured quotes the floor of one tick is what remains, and it must be declared as such (the synthetic
example does). No cost is written in the code.

## Tests and example

```
pip install -r requirements.txt
python -m pytest            # from the repository root
python pipeline/examples/synthetic/run_example.py --out /tmp/example_out
```

The tests (`tests/`) run on synthetic data. Those that need the vendor data or the real outputs skip with the reason
(`RFES_DATA_ROOT` or `RFES_OUTPUT_ROOT` not set); those that write a real stage manifest skip until the repository has a
commit. `tests/conftest.py` points the cost variables to the public pair and to the round test price ranges of
`tests/data/price_ranges_test.json` (a test fixture, not market data). The example is described in
`examples/synthetic/README.md`.

## What changed with respect to the private code

The logic of the stages is unchanged. On the same data, with the private cost pair, the numbers that a stage writes
are the same by construction. What differs is metadata: the sha256 of the configuration files (paths replaced, see
`sigilli.json` → `origine` for the original seals) and of the code (the code fingerprint of a stage covers every
Python file it imports, so the changes below change it). A manifest written by the private code is therefore not
accepted as definitive by this code: outputs must be regenerated, which is what the pipeline is built for.

File by file:

- `comune/config.py`: `${NAME}` placeholders in string values are replaced on read from the declared environment
  variables, unset = hard error (`VARIABILI_AMBIENTE`, `variabile`, `espandi`, used by `Nodo.__getitem__`); the two
  external cost files are checked as a pair against `sigilli.json` → `costi_ammessi` instead of by absolute path
  (`verifica_sigilli`, `RUOLI_COSTI`, `coppia_pubblica`); `scrivi_sigilli` keeps `costi_ammessi` and `origine` and
  recomputes the public pair; the cost check that stages 3-5 ran with a hard-coded interpreter and script is now one
  function, `controlla_costi`, whose command comes from `RFES_COSTS_CHECK`.
- `s03_etichette/stadio.py`, `s04_quando/stadio.py`, `s05_quanto_verso/stadio.py`: the three identical copies of
  `controlla_costi` with the machine path were removed; they import the one in `comune/config.py` (same behaviour:
  exit code 0 or the stage stops). `import subprocess`, no longer used there, removed.
- `comune/costs_public_reader.py`: new, the public reader described above.
- `s01_dati/eccezioni.py`: the folder where exception proposals are written moved from the private documentation tree
  to `eccezioni_proposte/` at the repository root (gitignored: proposals quote vendor data). `__main__.py` and a
  docstring of `s02_ingressi/verifica2.py`: the same paths in help texts.
- `config/comune.json`, `config/asset/*.json`, `config/s03_etichette.json`, `config/s04_quando.json`,
  `config/s05_quanto_verso.json`: machine paths and private-tree paths replaced by `${RFES_DATA_ROOT}`,
  `${RFES_OUTPUT_ROOT}`, `${RFES_COSTS_FILE}`, `${RFES_COSTS_READER}`. No parameter changed.
- `config/eccezioni/*.json`: redacted. The explanation texts quoted the vendor bars (open, high, low, close, volume,
  previous close, range of the following closes) and quantities derived from them; those values are replaced by
  «[omesso: dati del fornitore]», and the entries from 2024-01-01 on keep a fixed text only. Instants, sessions, border
  positions, classes and dates added are unchanged, and they are all that step 1.2 reads (`s01_dati/README.md`).
  `config/asset/GC.json`: the amount paid for the second source of MGC quotes removed from a description.
- `sigilli.json`: resealed; `costi_ammessi` and `origine` added.
- `tools/calendario/genera_cme.py`, `tools/conferma/conteggio_d55.py`, `tools/conferma/interruzioni_dichiarate.json`:
  copied from the private documentation tree (`docs/pipeline_pulita/...`), where they lived next to the pipeline;
  the generator writes `config/calendario/cme.json` (a test checks it reproduces the file to the byte), the counter is
  the independent check of stage 2v. Only usage lines in docstrings changed.
- `tests/`: the tests lived in `tests/` at the root of the private repository and now live in `pipeline/tests/`, so
  their root paths changed (`parents[1]` → `parents[2]`), the imports between tests became `pipeline.tests.*`, the
  code scans skip `tests/`, `examples/` and `tools/` (they scanned only stage code before), the tests on real files
  take their folders from `RFES_DATA_ROOT` / `RFES_OUTPUT_ROOT` and skip without them, and the tests that write a real
  manifest need a git commit (fixture `commit_git`). `conftest.py`, `data/price_ranges_test.json` and
  `test_example_synthetic.py` are new. Three private tests were left out: two test conversion scripts of the
  confirmation data that are not part of the pipeline, one tests the private list of errata.
- `docs/STRUTTURA_PIPELINE.md`: the internal structure document, in Italian, as it was; one personal path removed.
  `docs/PIPELINE_STRUCTURE.md` is its English translation (the comments inside the folder tree stay in Italian).
- `__init__.py`: the package docstring, which described the first version of the code, now describes this one.
- Stage READMEs, this README, `tools/README.md` and `examples/`: new.

## Names

The code is in Italian, as it was written. The words that recur:

| Italian | English |
|---|---|
| stadio, step | stage |
| dati, ingressi / input, etichette, quando, quanto, verso | data, inputs, labels, when, how much, which way (direction) |
| continuo, roll, contratto negoziato | continuous series, contract roll, traded contract (the micro) |
| taglio, esame, conferma, oscura | cut-off, exam (closed 2024-2025 period), confirmation period, black out |
| sigillo, manifesto, impronta | seal, manifest, fingerprint |
| controllo, verifica, passa / fallisce | check, verification, passes / fails |
| costo per lato, mezzo spread, tariffa | cost per side, half spread, fee |
| piega, livello (rapido, completo, esteso) | fold, level of the sweep (quick, full, extended) |
| congelato | frozen: research functions moved here unchanged, bit-identical to the research runs |
| prova | trial run (outputs not official) |
| riga, colonna, cella | row, column, cell (one parameter set of a label family or model) |
