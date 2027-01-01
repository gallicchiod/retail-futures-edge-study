# Stage 5: *how much* and *which way* (`stadio.py`, output folder `s05_quanto_verso`; verification `verifica.py`)

Part of the staged pre-registered pipeline (`../README.md`).

**In.** Official outputs of stages 1.2 (the asset and its two partner markets), 2, 1.4, 3 and 4 (guard of
`comune/definitivi.py`), the sealed parameters `config/s05_quanto_verso.json`.

**What it computes.** Two models, walk-forward on the same five folds as stage 4 (test years 2019-2023), the cell of
each chosen on an internal validation of each fold, the five folds in five single-threaded processes:

- **how much, M59**: a gradient-boosting regressor on the 59 columns of the stage-4 base, with the 0.10, 0.50 and
  0.90 quantiles, for the three markets;
- **which way, d2**: a three-class gradient-boosting classifier (down / nothing / up) on 132 columns, with +-1 from the
  stage-3 label `V_h30_k100` and 0 where the *when* label is 0, for the Nasdaq (MNQ) and gold (MGC) only; no direction
  model on the S&P 500 (MES), by the decision recorded in the plan. A base-direction model on the 59 columns is kept as
  the reference of the measure.

The functions are those of the research sweep, moved unchanged into `congelato/` and bit-identical to it.

**Out.** Per fold `uscite/F<year>/quanto.parquet`, `calibratori.json`, `selezione.json`, `shap_top.json`, and for MNQ and
MGC `V_d2.parquet`, `V_base.parquet`, `soglie_s.json`; `verso.json` (whether a direction model exists and why),
`misure.json` (test measures per fold and the synchronisation table), the manifest. Schema:
`../schemi/s05_quanto_verso.json`.

**Checks.** The definitive-input guard; one thread per fit, checked at run time; the cost check at the head of the run;
`--repliche` is a declared hard error (no sealed plan defines a null for d2); `verifica.py` re-runs the chosen cell and
compares it to the bit with the research sweep `SWEEP_f920494` (it must be on disk under the output root).

## Results

Quoted from the study report (section 8.2) and the project plan.

- On 2019-2023 stage 5 confirmed, as a discovery, a direction at 30 minutes in 3 cells out of 7 (Nasdaq and gold),
  with an AUC between 0.53 and 0.56 and about 1.3-2.1 points more right directions on the large moves than the most
  frequent direction [N130].
- It does not pay the cost: at 30 minutes, at the most moving moments, the break-even asks for 52.1 % right directions on the Nasdaq and 53.8 % on
  the S&P 500 [C98] [C113]; in size, on the Nasdaq the direction chosen by stage 5 earns 0.015 range units per trade
  (95 % interval -0.12 to +0.15, not distinguishable from zero) against a cost of about 0.26 units [N49].
- A return on stage 5 (11-12/11/2026) closed the 30-minute direction on the Nasdaq without further variants (plan,
  stage 5). Trade selection, stage 6, found no admissible cell out of 32 [N116], and the staged line was closed on
  13/11/2026.
- `goal_train` rebuilt stage 5v from scratch on GC, ES and NQ; definitive outputs at commit `bc63fc2`, validator
  confirmed (plan, stage 5).
