# Structure of the new pipeline (goal_train)

> English translation of the Italian original, [`STRUTTURA_PIPELINE.md`](STRUTTURA_PIPELINE.md); where the two differ, the Italian text prevails.

> Original internal document (in Italian), copied as it was on 2026-11-14 except for a personal path removed; the
> English description and the paths of this repository are in `pipeline/README.md`.
>
> Updated on 2026-11-14 (Stages 3, 4 and 5 integrated, goal_train up to 5v; on 13/11 the intraday line was closed, Stages 6-10 closed without
> being run: `docs/RAPPORTO_FINALE_GOAL_TRAIN_20261113.md`). First part: how it is today, read from the code, **after the move** into the
> staged structure. Second part: the structure approved on 25/10 by Dennis, with stages numbered as in the plan, with
> four additions.
> The check that the steps run from scratch and reproduce is Stage 0 of the plan (`PIANO_PROGETTO.md`, in the private archive).

## In brief

- **goal_train exists since 26/10 (step 0.5)**: `-m pipeline goal-train --asset GC [ES NQ] --da 2017-01-01 --a 2025-09-26
  [--fino-a 1.2|1.3|2|2v|1.4|1.4v|3|3v|4|4v|5|5v] [--livello rapido|completo|esteso] [--repliche N] [--prova]` calls the stages in order of dependency
  (1.2 → 1.3 → 2 → 2v → 1.4 → 1.4v → **3 → 3v from 02/11/2026** → **4 → 4v from 06/11/2026** → **5 → 5v from 10/11/2026**; stage 1.4, the former step 3, reads the outputs of stage 2), passes to each one the label (7-digit commit or "prova")
  of the previous output and **skips the stage if its stage manifest (`stadio_<id>.json`: fingerprint of the inputs,
  fingerprint of the code, parameters, commit) says that nothing has changed**. The three earlier commands (`dati`, `input`, `prep`)
  and their checks remain, with the same name.
- Steps 1-3 cover stages 1 and 2 of the plan, plus a preparation of prices and costs. **The labels are stage 3, integrated since 02/11/2026**
  (`pipeline/s03_etichette/`, the frozen functions of the research are in the core package `pipeline/s03_etichette/congelato/`); the "when" model
  (stage 4, C1) is integrated in `pipeline/s04_quando/` and active since 06/11/2026 (`STADIO_4_ATTIVO=True`, section below); stage 5 ("how much" and "which way") is
  integrated since 10/11/2026 (section below); stages 6-10 do not exist and are closed without being run (Dennis 13/11).
- **Layers** (`config/layers.json`, measured by `tests/test_layer_boundaries.py`): `pipeline` and all its stages, `s03_etichette` and `s03_etichette/congelato` included, are
  `core` (they import only `core`); `research` imports `core`. The research code imports from the `congelato` package, never the other way round.
- **Assets.** The pipeline studies the full-size contracts GC (gold), ES (S&P 500) and NQ (Nasdaq), that is the continuous
  Databento series at 1 minute, and uses the micros MGC, MES and MNQ for quotes and costs (the "traded contract"). Also configured:
  CL, BTC, NG, ZN and 6E (`pipeline/config/asset/*.json`).
- The data schema today is written inside the outputs (`catalogo.json` of step 2, `interfaccia.json` of step 3), not in
  a schema file per stage.

## How it is today

Single command: `python -m pipeline <comando>` (from the root of the repository)
(`pipeline/__main__.py`). Official runs require a clean git tree and overwrite nothing. Before starting,
each step checks the fingerprints of the config and cost files (`pipeline/sigilli.json`).

| stage | code (`pipeline/…`) | what it does | output (`storage/pipeline_pulita/<asset>/…`) | check |
|---|---|---|---|---|
| 1.1 raw | `comune/fonti.py` (stays in comune: moving it split files apart) | reading of the Databento files with sha256 | | |
| 1.2 continuous | `s01_dati/s1_2_continui.py` (formerly `step1_dati.py`), `comune/` (sources, calendar, expiries, cut), `s01_dati/eccezioni.py` | from Databento 1-minute bars: grid of session minutes, gaps of 1 to 29 minutes filled, rolls corrected with cumulative adjustment, sessions, quotes of the micro, second source of quotes at the rolls | `1_dati/<finestra>/<commit7>/` · `minuto.parquet`, `buchi.parquet`, `sessioni.parquet`, `manifest.json`, `verifica.json` | 1.3 `s01_dati/s1_3_controlli.py` (formerly `verifica1.py`, command `verifica-dati`): bit-identical re-run and shift test |
| 2 inputs | `s02_ingressi/step2_input.py`, `s02_ingressi/input/` (`fe.py` 31 columns, `propri.py` 25, `orologio.py`, `incrociati.py`, `esterni.py` COT and calendars, `catalogo.py`), `s02_ingressi/confronto_def.py` | 93 causal float32 columns | `2_input/<finestra>/<commit7>/` · `input.parquet`, `catalogo.json` (the schema), `manifest.json` | `s02_ingressi/verifica2.py` (`verifica-input`): identical re-run, shift test, negative control with a column that looks ahead |
| 1.4 prices and costs | `s01_dati/s1_4_prezzi_costi.py` (formerly `step3_prep.py`), `s01_dati/prep/`, `s01_dati/misura_volume.py` | adjusted log prices, ATR, traded contract, average quotes, multiplier, tick, cost and half spread per side | `3_prep/<finestra>/<commit7>/` · `prep.parquet`, `interfaccia.json`, `controlli.json`, `manifest.json` | `s01_dati/verifica3.py` (`verifica-prep`), seven checks with a planted target |
| goal-train | `goal_train.py` | chain of the stages, skipping those that have not changed | next to the outputs: `stadio_<id>.json` | the tests `tests/test_pipeline_goal_train.py` |

The output folders are not renamed (`1_dati`, `2_input`, `3_prep`). Actual order of dependency: 1.2 (asset and
cross markets) → 1.3 → 2 → 2v → 1.4 → 1.4v; stage 1.4 reads `input.parquet` and `catalogo.json` of stage 2 and
the check of stage 2. The non-integrated V2 (families T1-T10, GBM engine) is outside `pipeline/`:
`research/s03_etichette/bersagli_v2/`, `research/s04_quando/modello_v2/`. Old → new map with every file:
`research/s00_validazione/passo_05/mappa_vecchio_nuovo.json`.
**Update of 02/11/2026:** of the paths in this section, the files of `bersagli_v2/` (`famiglie.py`, `dati.py`), of `modello_v2/` (`gbm.py`, `soldi.py`) and of `research/target_sistema/`
(`famiglie.py`, `esiti.py`, `modello.py`, `nb.py`) have moved to `pipeline/s03_etichette/congelato/` (table in `research/s03_etichette/spostamento/SPOSTAMENTO_TABELLA.md`).

Runs present: GC, ES and NQ, window `2017-01-01_2025-09-26`, steps 1-3 (commits `ac53b3e`, `267a9b2`). Tests:
`tests/test_pipeline_*.py`.

Research code that the later stages will need (today it is **not** a stage):

| for stage | where | what is there |
|---|---|---|
| 2 inputs (selection) | `research/audit_indicatori/`, `docs/pipeline_pulita/audit_indicatori/` | causality audit: 87 columns bit-identical over 36 cuts; 61 candidates reduced to 42 representatives |
| 3 labels | `research/s03_etichette/bersagli_v2/` (families T1-T10, V2 mandate), `research/target_sistema/` (50 configurations, GBM contest, LSTM labels redone in `ls.py`) | the contest of the 168 labels of 24/10 |
| 3 labels (zigzag) | `research/direzione/tecniche.py` (`pivot_zigzag`), `tests/test_zigzag_errata44.py` | corrected zigzag (erratum 44) |
| 4-5 models | `research/s04_quando/modello_v2/` (`gbm.py`, `passi.py` walk-forward windows, `soldi.py`) | GBM HistGradientBoosting, AUC with block bootstrap |
| 9 adaptivity | `research/target_sistema/adattivo/` | campaign of 24-25/10, stopped by Dennis as premature |

## Stage 3 (labels): integrated and active (02/11/2026)

Code in `pipeline/s03_etichette/` (layer `core`); the frozen functions of the research are in `pipeline/s03_etichette/congelato/` (layer `core`),
moved from `research/` with `git mv`, without bridge files and without changes of logic according to `research/s03_etichette/EMENDAMENTO_PERCORSO_SPOSTAMENTO.md`
(table of old → new path and sha, AST comparison, diff and tests in `research/s03_etichette/spostamento/`). Decisions of the integration:
`research/s03_etichette/INTEGRAZIONE_DECISIONI_AUTONOME.md`; log of the definitive goal_train: `research/s03_etichette/DEFINITIVO_LOG.md`.

| piece | file | what it does |
|---|---|---|
| 3.1 parameters | `pipeline/config/s03_etichette.json` (sealed), `parametri.py` | grid declared FIXED (rapido 39, completo 81, esteso 205 cells, equal to SWEEP_PIANO 2.2) and `valore_scelto` per label (a pointer inside the grid; today the centres `Q_h30_k075`, `M_h30`, `V_h30_k100`, `RVF_h30`, `TB_u1_H30` MGC only); façade parameters equal to the frozen constants |
| 3.2 labels | `etichette.py`, `dati.py` | the SAME frozen functions (`congelato/famiglie.py` `calcola`, `congelato/b_etichette.py` `calcola_b2`); prices from `prep.parquet` (1.4) with the mask of the exam period |
| 3.3 check | `controlli.py`, `schema.py`, `pipeline/schemi/s03_etichette.json` | coverage, NaN rule, classes per fold, embargo, no window outside the session or across a roll (independent recomputation); hard error |
| measurement | `ingressi.py`, `misura.py` | 68 columns (from the 93 of stage 2 + zigzag + calendar), Δ = full AUC − base AUC only in r = 0, SHAP on the final cells (esteso, check) |
| plateau | `plateau.py`, `riferimento.py` | rule of SWEEP_PIANO 7 (`congelato/regola_plateau.py`) with σ from `pipeline/config/s03_sigma_null.json` (sha256 in the config; missing or different: hard error); decision across the markets after the last asset |
| stage | `stadio.py` | `esegui`, manifest, fingerprint of the code (the closure lies entirely within `pipeline/`), clean tree |
| 3v | `verifica.py` | identical re-run of labels and Δ, shift test, negative control (column that looks ahead), schema, bit-identical comparison with the SWEEP run (`plateau.uscita_sweep` = `SWEEP_6642aef`) |

Package `congelato/` (no new logic): `famiglie.py`, `esiti.py`, `modello.py`, `nb.py` (from `research/target_sistema/`), `b_etichette.py`, `b_modello.py`,
`regola_plateau.py` (formerly `sw_regola`), `misura_pieghe.py` (formerly `r1_modello`), `griglia.py` (formerly `sw_griglia`), `shap_pieno.py` (formerly `sw_shap`), `barriere.py` and `barriere_dati.py`
(formerly `bersagli_v2/famiglie.py` and `dati.py`), `gbm.py` and `soldi.py` (from `research/s04_quando/modello_v2/`) and the extractions `zigzag.py`, `catalogo_b2.py`, `ingressi_misura.py`,
`costanti.py` (nodes copied byte for byte from `tecniche.py`, `b_comune.py`, `r1_comune.py`, `sw_comune.py`, which import them back). The shas of these files are those of the table of the move
and a test checks them (`test_gli_sha_del_pacchetto_congelato_...`).

Output: `<radice_uscite>/<asset>/s03_etichette/<finestra>/<commit7|prova>/` with `etichette/<cella>.parquet`, `controlli.json`,
`misura.json`, `plateau.json`, `finali.json`, `shap.json` (esteso only), `manifest.json`. **goal_train** has the rows `3` and `3v`
in `STADI`/`ORDINE`, imports the stage directly (no `importlib`), the parameter `--livello` (in goal_train the esteso level is used; rapido and completo only with `--prova`) and the step
"after the last asset" (`stadio.controlla_decisione`: it needs the output of the three markets; a launch with a single asset ends with exit code 1 at this step, after completing the stages).
`STADIO_3_ATTIVO = True`: the default chain goes up to 3v. **First definitive run (02/11/2026, commit `6948a23`):** GC, ES, NQ, esteso, 205 cells bit-identical to the
SWEEP run, decision `MANTIENI` for all labels, second launch that skips all stages. From 10/11 the definitive outputs of all stages are those regenerated with Stage 5 at commit `bc63fc2` (`53c721c`, of 06/11, and `6948a23` are no longer definitive under the guard `pipeline/comune/definitivi.py`).

## Stage 4 (the "when" model, C1): integrated and active (06/11/2026)

**Status.** Closed on 06/11: merge `d8573189`, `STADIO_4_ATTIVO = True` (`53c721ca`), config `s04_quando.json` sealed (sha `97234569…`, ERRATA 56-57), path amendment
`research/s04_quando/EMENDAMENTO_PERCORSO_S04.md` (`ae0bf944`). Definitive regeneration from scratch on GC, ES, NQ (3 h 46 min, 4v passed, stages 1-3 and C1 bit-identical, second launch skipped in 16 s:
`research/s04_quando/spostamento/DEFINITIVO_LOG.md`); validator CONFIRMED (`research/s04_quando/DEFINITIVO_validator/VERDICT.md`). Definitive outputs in
`storage/pipeline_pulita/<GC|ES|NQ>/s04_quando/2017-01-01_2025-09-26/53c721c/` (**superseded on 10/11**: today the definitive ones are at `bc63fc2`, see Stage 5): the downstream stages read only the definitive ones, not the B3 folder of the research.

Decision of Dennis of 05/11/2026: the "when" is **C1**, the volatility-only GBM (59 columns: 26 of the R3 base, `atr60_pct`, 32 new ones), with the grid of 16 cells chosen
on the internal validation of each fold (waiver of the esteso sweep for Stage 4 only; the esteso level at 86 cells remains a parameter). Code in `pipeline/s04_quando/` (layer `core`); the pure functions
of the B3 research were **extracted** from `research/s04_quando/` into `pipeline/s04_quando/congelato/` without changes of logic (table, sha and AST comparison in
`research/s04_quando/spostamento/`; proposed path amendment in `research/s04_quando/INTEGRAZIONE_S04_PROPOSTA.md`; choices in `research/s04_quando/INTEGRAZIONE_DECISIONI_AUTONOME.md`).

| piece | file | what it does |
|---|---|---|
| 4.1 parameters | `pipeline/config/s04_quando.json` (sealed), `parametri.py` | levels (rapido 1, completo 16, esteso 86 cells; default completo), folds, blocks, calibration, replicas, check; every value repeated from the frozen constants is checked; the target (Q_h30_k075, M_h30) is the chosen value of the sealed config of Stage 3 |
| 4.2 inputs | `dati.py` | `minuto.parquet`/`sessioni.parquet` (1.2, asset and two partners), `prep.parquet` (1.4), `input.parquet` (2, the 23 columns of R3), labels of Stage 3; mask of the exam period on reading; the 59 columns with `congelato/colonne_base.py` |
| 4.3 computation | `calcolo.py` | one fold: cell chosen on the internal validation, final model, out-of-fold predictions on 5 blocks of sessions, isotonic/Platt calibration, thresholds q80/q90, SHAP as a check, test measurements |
| 4.4 outputs | `uscite.py`, `schema.py`, `pipeline/schemi/s04_quando.json` | `uscite/F<anno>/C1.parquet` (schema 3.8 of B3_PIANO) + `soglie`, `calibratori`, `selezione`, `shap_top`; `misure.json`; `caso.json` only with `--repliche` |
| 4.5 chance | `caso.py` | with `--repliche`: scale of the AUC of C1 with permutation of whole sessions (199 replicas, calendar of the market alone) |
| stage | `stadio.py` | `esegui`, manifest (fingerprints, code, blocks, versions of scikit-learn and shap), clean tree, cost check, guard on the content of the Stage 3 output |
| 4v | `verifica.py` | schema and manifest, identical re-run, shift test with cuts on the minutes, negative control (column that looks ahead, in the columns and in the model), bit-identical comparison with the B3 run (completo level) |

`goal_train`: rows `4` and `4v` in `STADI`, `STADIO_4_ATTIVO = True` (switched on on 06/11 after the reviewer, the sealed amendment and the merge). Level: `--livello` absent = the default of each stage (stage 3 esteso, stage 4
completo); `--livello esteso` also brings stage 4 to 86 cells; `--repliche` adds the comparison with chance for stage 4 (null by permutation of whole sessions, 199 replicas, calendar of the market alone; not i.i.d.: a variant of the secondary null of B3, never run on real data). Downstream only the definitive default is used. **Guard on definitive inputs** (`pipeline/comune/definitivi.py`): in the official outputs, before
starting, stages 3 and 4 check in the manifest of their inputs that they come from an official goal_train (not `--prova`), at the expected level, with the check passed, with current sealed code and config and with a commit that is an ancestor
of the current one; otherwise `IngressoNonDefinitivo`.

## Stage 5 ("how much" and "which way": d2 on V, "how much" M59): integrated and active (10/11/2026)

**Status.** Closed on 10/11. Merge `10a3e262` (branch `research/s05_integrazione_20261108`), `STADIO_5_ATTIVO = True` (`b8a4a3fe`), config `pipeline/config/s05_quanto_verso.json` sealed (sha `50a17363…`, ERRATA 59),
schema `pipeline/schemi/s05_quanto_verso.json`. Decision of Dennis of 07/11: direction V_h30_k100 on MNQ and MGC (no direction on MES), architecture d2 (three classes); the "how much" is the model M59 (59 volatility columns, quantiles 0.10/0.50/0.90) on the three markets.
Code in `pipeline/s05_quanto_verso/` (layer `core`, like `congelato/`): `stadio.py`, `dati.py`, `parametri.py`, `calcolo.py`, `uscite.py`, `schema.py`, `verifica.py` (5v).
Pre-integration reviewer CONFORME subject to conditions D1-D9 (`research/s05_quanto_verso/REVISIONI_REVISORE.md`).

- **Outputs** (per asset): `storage/pipeline_pulita/<GC|ES|NQ>/s05_quanto_verso/2017-01-01_2025-09-26/bc63fc2/`, with `uscite/F<anno>/` (`V_d2.parquet`, `V_base.parquet`, `quanto.parquet`, `soglie_s.json`, `calibratori.json`, `selezione.json`, `shap_top.json`), `verso.json`, `misure.json`, `manifest.json`. On ES no direction (`presente = false`).
- **Levels.** The level of Stage 5 is esteso (86 cells; the sweep gave a TIE with completo in 5 models out of 5). The official chain with Stage 5 immediately rejects (`ConfigError`) a non-default level for Stage 4 (D2).
- **`--repliche` is a hard error** in Stage 5: no plan defines a null for d2.
- **Truly one thread**: `pipeline/comune/thread.py` (`un_thread()`) imports `sklearn.ensemble`, applies `threadpool_limits(1)` and checks with `threadpool_info()` (`UnThreadNonEfficace`); Stages 3, 4 and 5 use it (ERRATA 59-60).
- **Guard**: the inputs of Stage 5 (labels of Stage 3, outputs of Stage 4) must be definitive (official goal_train, not `--prova`, expected level, check passed, current sealed code and config, ancestor commit). `pipeline/comune/riferimento.py` (`controlla_riferimento`, `RiferimentoAlterato`): 5v compares byte for byte with the sweep `SWEEP_f920494`, 4v with B3, after checking the sha of every reference file against its manifest.
- **Manifest**: fingerprints, code, `libro_costi` (path and sha of the cost book and of its reader, in Stage 4 too), library versions, clean tree, cost check.
- **Definitive regeneration** (08-10/11, `research/s05_quanto_verso/spostamento/DEFINITIVO_LOG.md`): from scratch up to 5v on GC, ES, NQ; stages 1-4 at the same shas as `53c721c`, stage 5 bit-identical with the sweep; second launch: 72 units out of 72 skipped; validator CONFIRMED (`research/s05_quanto_verso/DEFINITIVO_validator/VERDICT.md`, `97811e9f`). Outputs of stages 3, 4, 5 at `bc63fc2`; stage 1.2 and cross markets at `64d9134`; stages 2 and 1.4 of GC at `64d9134`, of ES and NQ at `bc63fc2`. **During a goal_train run the branch receives no commits** (ERRATA 61).

## Structure approved on 25/10

Stages numbered as in the plan, with four additions decided on 25/10:

**(a)** The research of each stage goes in `research/s<NN>_<nome>/` with the same numbering as the goal_train stages.
In `pipeline/` only what is integrated and approved.

**(b)** Each integrated stage saves its output with a **manifest** (fingerprint of the input data, goal_train commit,
parameters) so as to restart without recomputing what has not changed.

**(c)** Move with `git mv`, tests with a known answer before and after, bit-identical numbers, no bridge files.

**(d)** What does not go into the new stages goes into `research/archivio/` with the date (e.g. `research/archivio/target_sistema_20261025/`).

**Approved order of integration:** Stage 0 (validation and bit-identical check), then Stage 0.5 (git mv of the structure: done on 26/10).

```
research/
  s00_validazione/        # stadio 0: chiuso il 26/10
  s01_dati/               # prove per lo stadio 1: dati grezzi e continui
    risultati_<data>.parquet
    manifesto_<date>.json
  s02_ingressi/           # prove per lo stadio 2: selezione e ingegneria
  s03_etichette/          # prove per lo stadio 3: etichette e loro misure
  …
  archivio/               # codice e risultati superati, con la data
    target_sistema_20261025/
    adattivo_20261025/    # campagna adattiva del 25/10, interrotta

pipeline/
  goal_train.py          # -m pipeline goal-train --asset GC --fino-a 3: chiama gli stadi in ordine,
                         # passa a ognuno il commit dell'uscita prima, si ferma con errore se uno schema non torna
  schemi/                # uno schema per stadio: colonne, tipi, chiavi, regola dei NaN, disponibilità nel tempo
    s01_dati.json  s02_ingressi.json  s03_etichette.json  …
  s01_dati/
    s1_1_grezzi.py       # lettura Databento con sha256 (oggi in comune/fonti.py)
    s1_2_continui.py     # griglia, buchi, roll corretti, quote del micro (oggi step1_dati.py)
    s1_3_controlli.py    # controlli di qualità ed eccezioni (oggi verifica1.py ed eccezioni.py)
    s1_4_prezzi_costi.py # prezzi negoziabili e costi per lato (oggi step3_prep.py)
  s02_ingressi/          # oggi step2_input.py + input/ + verifica2.py
  s03_etichette/         # 3.1 pre-sweep, 3.2 calcolo, 3.3 post-filtro e controllo
  s04_quando/  s05_quanto_verso/  s06_selezione/  s07_entrata_uscita/  s08_sizing/  s09_adattivita/
  s10_giudizio/          # soldi sul sistema intero, una volta sola
                         # s06-s10: mai fatti in pipeline/, chiusi senza esecuzione il 13/11
  comune/                # come oggi: config, calendario, costi, manifest
```

**Status after step 0.5 (26/10) and Stage 3 (02/11):** done `pipeline/s01_dati/` (1.2, 1.3, 1.4), `pipeline/s02_ingressi/`, `pipeline/s03_etichette/` (with `congelato/`) and
`pipeline/goal_train.py`. Not yet done: `s1_1_grezzi.py` (the reading of the raw files stays in `comune/fonti.py`),
`pipeline/schemi/` for stages 1 and 2 (the schema stays inside `catalogo.json` and `interfaccia.json`; stage 3 has its own in `pipeline/schemi/s03_etichette.json`) ; also done `pipeline/s04_quando/` (06/11) and `pipeline/s05_quanto_verso/` (10/11); stages 6-10 will not be done (Dennis 13/11).
In `research/s03_etichette/bersagli_v2/` there remain `__init__.py` and `controlli.py`, in `research/s04_quando/modello_v2/` `__init__.py` and `passi.py`; the rest of V2 has moved to `pipeline/s03_etichette/congelato/`.

Choices to be confirmed:

1. **The preparation of prices and costs (today step 3) becomes sub-stage 1.4** of the data, because it contains no
   labels: this way stage 3 remains the labels stage, as in the plan.
2. **The output folders are not renamed** (`1_dati`, `2_input`, `3_prep`): the manifests and seals already made
   cite them. goal_train keeps a table from stage to folder. The new outputs will use the new names
   (`s03_etichette/…`).
3. **The move is done in a single commit** with `git mv`, and afterwards all the tests `tests/test_pipeline_*` must pass
   and the outputs already produced must reproduce bit-identically. The research code (`research/…`) does not move: only
   what is chosen in phase C and integrated in phase D becomes a stage.

Comparison with the old LSTM pipeline (`gold_prediction/scripts/run_full_pipeline.py`, 16 stages with `--from-step N`):
the single command, the resume from a stage, idempotence and the hard error are kept. Not kept are the things that
gave rise to the causality rule: an entry price chosen with hindsight and a fixed point taken as proof
of causality.
