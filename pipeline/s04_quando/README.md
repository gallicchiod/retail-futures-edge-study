# Stage 4: the model of *when* (`stadio.py`, output folder `s04_quando`; verification `verifica.py`)

Part of the staged pre-registered pipeline (`../README.md`).

**In.** Official outputs of stages 1.2 (the asset and its two partner markets), 2, 1.4 and 3 (guard of
`comune/definitivi.py`), the sealed parameters `config/s04_quando.json`, the exchange calendar.

**What it computes.** Model **C1**: a gradient-boosting classifier (scikit-learn `HistGradientBoostingClassifier`,
single-threaded) on 59 columns of volatility, clock and calendar known in advance (`congelato/colonne_base.py`),
predicting the stage-3 label `Q_h30_k075`: does a move of at least 0.75 typical units arrive in the next 30 minutes,
whatever its direction. Walk-forward folds with test years 2019 to 2023; in each fold the cell of the grid (quick 1,
full 16, extended 86 cells) is chosen on an internal validation, and the probabilities are calibrated (isotonic or
Platt, by a counting rule) on data before the test year. The functions are those of the research run B3, moved
unchanged into `congelato/` and bit-identical to it.

**Out.** Per fold `uscite/F<year>/C1.parquet` (out-of-sample probabilities for stage 5), `soglie.json`,
`calibratori.json`, `selezione.json`, `shap_top.json`; `misure.json` (test AUC, calibration, share of large moves in the
10 % and 20 % most confident rows, per fold); with `--repliche`, `caso.json` (the chance scale, by permutation of whole
sessions, `caso.py`); the manifest. Schema: `../schemi/s04_quando.json`.

**Checks.** The definitive-input guard; one thread for every fit, checked at run time (`comune/thread.py`); the
cost check at the head of the run (`RFES_COSTS_CHECK`); `verifica.py` re-runs the stage and compares it to the bit
with the research run `B3_f8d85f4` (it must be on disk under the output root).

## Results

Quoted from the study report (section 8.2) and the project plan.

- AUC of C1, mean of the five test years 2019-2023: 0.8642 on the Nasdaq, 0.8527 on the S&P 500, 0.8387 on gold
  [N14]; in the 10 % of moments where it is most confident, the large move arrives 91-97 times out of 100, against 42 %
  on average [N83].
- It is almost all clock and volatility: the technical indicators add +0.001 to +0.0025 of AUC, below the +0.015
  written in advance, so stage 4 on the indicators is falsified [N84].
- No naive reference of clock alone was measured as an AUC; with zero-day options the *when* does not beat "time of
  day plus five-day volatility" (+0.06 % on the S&P 500, interval -4.2 to +4.9, p 0.49) [N85] [N147].
- It was never tested on new data: the 2024-2025 exam was never opened.
- `goal_train` rebuilt stage 4v from scratch to the bit on GC, ES and NQ, validator confirmed (plan, stage 4).
