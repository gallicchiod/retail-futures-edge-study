# Stage 2: inputs (`step2_input.py`, output folder `2_input`; verification `verifica2.py`)

Part of the staged pre-registered pipeline (`../README.md`).

**In.** `minuto.parquet` of stage 1.2 of the asset and of its cross markets (`input.incrociati` of the asset
configuration), the CFTC positions (COT) of the asset, the macro calendars (FOMC, CPI, NFP, EIA), all from the data
root with the sha256 of their manifest (`input/esterni.py`).

**Out.** `input.parquet`: the causal input columns, 93 of them (report section 2.2 [N42]), one row per row of stage 1.2;
`catalogo.json` (the list of columns and their groups: the schema of this stage); the manifest. Columns, by module:

| module | columns |
|---|---|
| `input/fe.py` | technical indicators with the default windows of the earlier feature set (moving averages, RSI, Bollinger, MACD, ATR, stochastic, Williams, ADX, ...) |
| `input/propri.py` | the asset's own returns and ranges over several windows |
| `input/orologio.py` | clock in New York time (minute of the day, day of the week) |
| `input/incrociati.py` | returns of the cross markets, aligned without looking ahead |
| `input/esterni.py` | calendar known in advance (distance to the next and from the last scheduled event) and COT with its publication latency |
| `input/serie.py` | the two price series every column uses: P (roll and reopening jumps removed) and R (roll jump removed) |

Windows count rows of the stage-1 grid, so pauses and long gaps are skipped, never turned into NaN. Computation runs in
monthly blocks with a warm-up (`input.blocchi`), and a test checks that blocks give the same bits as one block.

**Checks.** Rows sorted and unique, prices positive, every column inside its declared range; the **shift test**
(columns computed with data up to an instant equal the full computation on those rows); a scan of the source code
that forbids the forward-looking operations (backfill, negative shift, centred windows, quantile or rank over the
whole series: `tests/test_pipeline_step2.py`); a negative control of the shift test, which plants a forward column and
must see the test fail. `verifica2.py` re-runs the stage to the bit, repeats the shift test, and checks the
calendar columns with an independent count written without importing the pipeline
(`../tools/conferma/conteggio_d55.py`). `confronto_def.py` compares, on GC, the columns with the reference table of the
earlier feature set.

**Known limits** (from the plan of the project): the macro calendars of the development period were rebuilt after
the facts and carry no "known from" date, so the negative calendar control is off on that period; the +DM/-DM tie
convention inherited from the earlier feature set is documented and not corrected.

## Results

Quoted from the study report. The inputs were judged by causality and by how much they raise the prediction of the
chosen targets: in the stage-4 model of *when*, the technical indicators add only +0.001 to +0.0025 of AUC over
volatility and clock, below the +0.015 written in advance, so stage 4 on the indicators is falsified (report section
8.2 [N84]).
