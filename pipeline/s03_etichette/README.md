# Stage 3: labels (`stadio.py`, output folder `s03_etichette`; verification `verifica.py`)

Part of the staged pre-registered pipeline (`../README.md`).

**In.** `prep.parquet` of stage 1.4 and `input.parquet` of stage 2 (only official, definitive outputs: the guard of
`comune/definitivi.py`), every row before `esame_dal` (2024-01-01) and nothing after: the 2024-2025 exam stayed closed
(`dati.py`, `controlla_esame`). The sealed parameters `config/s03_etichette.json`, the frozen null scale
`config/s03_sigma_null.json`, and the 42 representative input columns `audit_indicatori/cluster.json` under the output
root (chosen once, without labels, on 2017-2018).

**What it computes.** Five label families, one decision every 5 minutes on a real (not filled) bar, the entry at the
open of the bar after the decision:

| family | question | chosen cell (sealed) |
|---|---|---|
| Q | *when*: does a move of at least k typical units arrive within h minutes? | `Q_h30_k075` |
| M | *how much*: size of the move within h minutes | `M_h30` |
| V | *which way*, first barrier touched | `V_h30_k100` |
| RVF | *which way*, realised return over h minutes | `RVF_h30` |
| TB | *which way*, triple barrier (gold only) | `TB_u1_H30` |

The label functions are those of the research sweep, moved unchanged into `congelato/` and bit-identical to it.
A label that would cross a roll or leave its session is a hard error, not a silent NaN.

**Out.** `etichette/<cell>.parquet` for every cell of the level (quick, full, extended), `controlli.json`,
`misura.json` (how well a fixed reference GBM, `congelato/gbm.py`, predicts each cell against chance, per fold
2019-2023), `plateau.json` (the plateau rule: the chosen cell must sit on a plateau of its neighbours, with the frozen
null scale), `finali.json` (the final labels and their sha256), `shap.json` (extended level only), the manifest.
Schema: `../schemi/s03_etichette.json`.

**Checks** (`controlli.py`): hand-counted answers on pure trend, step and saw-tooth series; equality with a naive
row-by-row definition on noise; the causal audit (a label never reads the decision bar, the entry is the open of the
next row; altering the future of a row changes only labels that may see it); NaN only where a declared rule allows it;
minimum coverage of the final labels. `verifica.py` re-runs the stage and compares it to the bit with the research
sweep run `SWEEP_6642aef` (it must be on disk under the output root).

**Known limits** (from the plan of the project): the unit of the Q label (a1 = atr60 / sqrt(60)) was redefined after
the data were opened, and the re-measurement confirmed it only as a reordering on the same years; the 42
representative columns were chosen once and not per fold; the extended level uses the null scale of the research
sweep instead of re-running the replicas.

## Results

Quoted from the study report and the project plan. Stage 3 was closed and integrated on 2/11/2026 with the cells in
the table above; the sweep was confirmed (all centres stay) and `goal_train` reproduced stage 3v to the bit on GC, ES
and NQ (plan, stage 3). The value of the labels was decided by the stages after: the *when* label is predictable,
mostly from clock and volatility (stage 4); the direction labels carry a small signal that does not pay the cost
(stage 5; report section 8.2 [N130] [N49]).
