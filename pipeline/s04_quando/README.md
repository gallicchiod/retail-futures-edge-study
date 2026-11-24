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

- AUC of C1, mean of the five test years 2019-2023: 0.864 on the Nasdaq, 0.853 on the S&P 500, 0.839 on gold
  [N14] [N187] (to the third decimal the same for the frozen code in this folder and for the model with the two
  partner columns made causal, erratum 83); in the 10 % of moments where it is most confident, the large move arrives 91-97 times out of 100, against 42 %
  on average [N83].
- It is almost all clock and volatility: the technical indicators add +0.001 to +0.0025 of AUC, below the +0.015
  written in advance, so stage 4 on the indicators is falsified [N84].
- Up to the closure no naive reference of clock alone was measured as an AUC; with zero-day options the *when* does
  not beat "time of day plus five-day volatility" (+0.06 % on the S&P 500, interval -4.2 to +4.9, p 0.49) [N85] [N147].
- Up to the closure it was never tested on new data. On 24/11, after the closure, a separate sealed trial (not part of
  the code in this folder) trained it on 2017-2023, with the two `x_rv1380` partner columns made causal
  (errata, entry 83), and measured it on the 2024-2025 exam period against a time-of-day table (R1) and an
  hour-plus-volatility rule (R2): AUC 0.8858 / 0.8951 / 0.8146 (Nasdaq / S&P 500 / gold; H1 confirmed on Nasdaq and
  S&P 500, not decided on gold); against R2 only +0.0029 and +0.0046 on Nasdaq and S&P 500, below the useful margin of
  0.01 (falsified), +0.0135 on gold; outcome negative
  (report, section 8.9) [N178] [N179]. The frozen code here still has the two columns as they were.
- `goal_train` rebuilt stage 4v from scratch to the bit on GC, ES and NQ, validator confirmed (plan, stage 4).
