# Stage 1: data (1.2 continuous series, 1.3 checks, 1.4 prices and costs)

Part of the staged pre-registered pipeline (`../README.md`). Stage 1 has three steps that run at different points of
`goal_train`: 1.2 and 1.3 first, 1.4 after stage 2, because it reads the stage-2 output.

## 1.2 Continuous series (`s1_2_continui.py`, output folder `1_dati`)

**In.** One-minute bars of the research contract (vendor continuous series `GC.v.0`, `ES.v.0`, `NQ.v.0`, ...),
one-minute best bid/offer quotes of the traded micro contract (`MGC.v.0`, `MES.v.0`, `MNQ.v.0`), the symbology of both
continuous series, the sealed exchange calendar `config/calendario/cme.json`, the sealed exceptions
`config/eccezioni/<ASSET>.json`, and tick and plausible price band of both contracts from the cost reader
(`comune/costi.py`, `specifiche`: no fee is read here). Every input file is checked against the sha256 of its manifest
(`comune/fonti.py`); reads stop at the cut-off `taglio_utc`.

**Out.** `minuto.parquet` (one row per open session minute with data: real bars plus filled minutes; prices not
adjusted, with the roll adjustments `agg_roll` and `agg_pausa` alongside; the quote valid at the close of each minute,
its age and its checks), `buchi.parquet` (every gap, with its class), `sessioni.parquet`, and the manifest.

**Checks** (each failing check stops the step without writing outputs): bars sorted, unique and on the minute; every
bar inside an open minute of the calendar, or on a border minute listed one by one in the sealed exceptions; gaps of
1-29 minutes filled only if every missing minute is open and the session is regular (flat bars at the last close,
volume 0), a gap touching a declared closure never filled; roll = first bar of a new contract, its jump removed by a
cumulative correction anchored at the first bar (a roll after `t` changes nothing before `t`); prices on the tick grid
and inside the plausible band; jumps above 20 ATR and abnormal sessions only if explained in the sealed exceptions;
quotes: ordered, on the grid, in the band, spread at most 50 ticks, age at most 5 minutes; around the rolls a second
source of quotes bought per contract (`negoziato.quote_roll`). The data exceptions are proposed by
`eccezioni.py` (`python -m pipeline proponi-eccezioni`), read and sealed by a person (`accetta-eccezioni`,
`sigilla-a-mano`), never accepted by the code alone.

**The exception files in this release are redacted.** In the private files the explanation of each entry quoted the
vendor bar (open, high, low, close, volume, the previous close, the range of the following closes) and the quantities
derived from it (amplitude, return, scale). Here every such value is replaced by «[omesso: dati del fornitore]»
(«omitted: vendor data»), and for the entries from 2024-01-01 on (the closed 2024-2025 exam and the confirmation
period) the explanation is a fixed text: only the instant or session, the type, the border position and the class
remain. Step 1.2 uses only the instant (`ts_utc`), the session date, the border position and the presence of an
explanation and of the date it was added (`s1_2_continui.py`, `Eccezioni.da_config`): the explanation text enters no
computation, so the redacted files exclude exactly the same rows as the originals and no external copy is needed.
What changes is the sha256 of the eight files, hence the public seals (`sigilli.json` → `file`; the private ones are
in `origine`). The redaction script is not part of the pipeline.

## 1.3 Checks (`s1_3_controlli.py`)

A bit-identical re-run of 1.2, and the **shift test**: the rows computed with data available only up to an instant are
identical to the same rows computed with all the data. It is the direct test that nothing in 1.2 looks ahead.

## 1.4 Prices and costs per side (`s1_4_prezzi_costi.py`, output folder `3_prep`; verification `verifica3.py`)

**In.** `minuto.parquet` of 1.2, the stage-2 inputs (for the planted checks), the fee of the traded contract from the
cost reader (`comune/costi.py`, `tariffa`), the IBKR volume files for the volume at the roll.

**Out.** `prep.parquet`: log prices adjusted for the rolls, ATR, traded contract of each row (calendar fixed by the
contract specifications, `prep/negoziato.py`), the quote recognised causally, and for each row the **cost per side as a
fraction of the notional**: `costo_lato` = (IBKR commission + exchange fee + regulatory fee) / (price of the future x
multiplier), and `mezzo_spread` = max(ask - bid, 1 tick) / 2 / mid. Stage 3 charges `costo_lato + mezzo_spread` at
each side of a trade. Plus `interfaccia.json` (the schema) and the manifest, whose head carries the sha256 of the cost
file (cost rule, point 8).

**Checks.** Rows identical to 1.2, block by block; half spread at least half a tick; fee per side in bps inside the
expected interval of the cost file; the seven **target checks** of `prep/controlli.py`, ready for the real labels and
run here on a planted target (`prep/piantato.py`): one definition (vectorised = row by row, and a deliberately wrong
implementation with entry at the open of `t` must disagree); the look-ahead measured by perturbing the future; the
shift test; negative controls (target with permuted sessions, or shifted by one session, adds nothing over the clock);
a positive control (a planted signal of theoretical AUC 0.70 is found); real minutes in every window; executable entry
(a spike in the signal bar does not change the label, a change of the open of `t+1` does; entry cost of row `t`, exit
cost of row `t+h`). From the confirmation period on, no price or cost is printed.

## Results

Quoted from the study report, no new numbers.

- Stages 1-3 of the pipeline reproduce to the bit from scratch on GC, ES and NQ (stage 0, validator confirmed; report
  section 6.1 [N30]).
- Cost per round trip, median of the last year, as an order of magnitude: under 1 bp on MNQ and MES and on the three
  large contracts, about 1 bp on MGC (report section 5b [C34] [C23] [C12] [C45] [C56] [C67]). The exact values are not
  published: together with the fees they would reveal the vendor's price and spread.
- Slippage beyond the spread was never measured: every cost is a lower bound of the true cost (report section 5b [C10]).

## Files

`s1_2_continui.py` (1.2), `s1_3_controlli.py` (1.3), `s1_4_prezzi_costi.py` (1.4), `verifica3.py` (1.4v),
`eccezioni.py` (proposals and sealing of data exceptions), `misura_volume.py` (volume at the roll against the IBKR
files), `prep/` (traded contract, planted target, planted checks, column helpers).
