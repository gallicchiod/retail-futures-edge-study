# phase1_lstm: the first system, and the look-ahead that undid it

**Historical code, switched off, kept as evidence. Do not use it to trade.** This is the code of the first phase of the
study (up to the end of August 2026): an LSTM chain on one-minute bars of micro gold (MGC) and micro bitcoin (MBT). Its
results looked positive and were certified internally. On 31/08/2026 a look-ahead on the entry price was found in its
historical simulator; once corrected, the gain disappeared. That error is the central lesson of the study, and the rule
that came out of it shaped everything after (the staged pipeline in `../pipeline/` is built around it).

Numbers below are quoted from the study report (section 9 and section 2.3, with its labels) and from the archive note
of the chain in the private repository (`docs/archivio_lstm.md`). None is new.

## What it did

- **Model**: a multitask LSTM on one-minute bars, 34 curated features (`config/lstm_feature_whitelist.json`), retrained
  every month on a rolling window of 120 days, about four months, ending at the end of the previous month, and tested
  on the following month (`gold_train.py`, `training.fetch_days`, with `algorithm/lstm/`). The steps of the chain and
  what was swept at each one are in [`../docs/ANALYSES.md`](../docs/ANALYSES.md).
- **Chain**: the network's signals went through a chain of filters ("P-ROLL") and a graded exit with a
  gradient-boosting model (`algorithm/engine/`, `algorithm/policy/`, `algorithm/sweep/`), then through a canonical
  replay with costs (`algorithm/engine/canonical_replay.py`) that produced the monthly certificates.
- **Markets**: `gold_mgc` (future MGC, COMEX) and `btc` (future MBT, CME); `gold` spot was an earlier system; `sp500`
  was a no-go (archive note).
- **Scripts** (`scripts/`): the full chain per asset (`run_full_pipeline.py`), sweeps, freezes, checks such as
  `verify_fixed_point.py` and `preflight_chain.py`.

## What it seemed to give

Internally published gains, before withdrawal, from +34.4 % to +88.8 % depending on the asset [N107]. The June
certificate, replayed to the bit over its 13 months, gave +24.06 %, with 11 positive months out of 13 [N100].

## The error (31/08/2026)

The historical simulator chose the entry bar by looking at its **close** and then bought at its **open**. In a
one-minute bar the open comes 59 seconds before the close: the simulator paid a price that, at the moment it should
have been paid, was chosen with information that did not exist yet. It happened on every trade. On a certified June
trade the signal arose at 13:53, the confirmation came from the close of 13:54, and the entry was at the open of 13:54
(report section 9.1 [N100]). The function is `_find_delay_entry` in `algorithm/engine/canonical_replay.py`; the comment
block at the top of that file describes the defect.

What it was worth, on the 13 months of the certificate replayed to the bit (report section 9.2 [N100]):

| entry variant | total | positive months out of 13 |
|---|---|---|
| the certificate's (with the look-ahead) | +24.06 % | 11 |
| immediate, as the live system did | -13.16 % | 6 |
| causal, bar after the confirmation | -21.84 % | 4 |
| limit order at the threshold (causal and executable) | -14.22 % | 5 |

The execution advantage was worth about 0.020 % per trade against a net margin of 0.010 %: twice the whole gain.
Retuning the exits did not recover it: over 36 combinations of target, stop and maximum time the best causal one
stayed at -14.22 % [N100]. A later adversarial check measured the defect at +0.01998 % per trade on 2 095 trades
against a net margin of +0.01148 %, 1.74 times the whole margin [N104]. With the official costs of 09/10 the total with
the look-ahead became +19.27 % and the limit-order variant -19.0 % [N102].

Why no check had seen it (report section 9.3): the parity check between the live system and the simulator compared
only the minute and the side of the trades, with one minute of tolerance, never the prices or the gain: it passed 197
times out of 197 while the entries differed by 1.3-2.5 points [N101]; the "fixed point" check, two independent roads to
the same number, passed because the look-ahead was in both; the causality tests covered the selection filters, not the
entry bar. The defect explained why the live system, which does not have future bars, diverged from the simulator.

## The correction

- In the code (from 08/09/2026, archive note): the replay no longer has a default entry mode. Every replay must
  declare `execution.entry_mode`, either `open_of_entry_bar` (the historical one, kept only to reproduce the old
  certificates) or `limit_at_threshold` (causal and executable); a missing mode is a hard error. Four integrity gates
  run before any count: entry mode declared (G1), label fingerprint (G2), declared sizing equal to the effective one
  (G3), no trade with an entry bar not after its signal bar (G4).
- In the project: the certificates were withdrawn and marked, not deleted; the chain was switched off by configuration
  (`config/system_mode.json` → `lstm_chain.enabled = false`; every entry point stops with `LSTMChainDisabled`, see
  `tests/test_chain_switch.py`). The causality rule became: any price used must come after the information that chose
  it; if the decision is born from the close of bar `j`, the first admissible price is `close[j]` or `open[j+1]`, never
  `open[j]`; a parity check that does not compare prices and P&L is not a parity check; a fixed point proves
  reproducibility, not causality; causality tests cover execution too; before a number is published, replay with the
  causal entry (archive note; report section 9.4).

## What remained after the correction

- The adversarial check of 08/09 declared the production certificates of gold and bitcoin invalid: only 2 of the 18
  result spaces could be rebuilt as a causal test, and both were negative (report section 9.4 [N103]).
- The chain was revalidated technique by technique: 14 techniques, 0 confirmed, 9 falsified, 3 undecided, 2 invalid
  [N15]. The direction predicted by the network was slightly and systematically below chance (AUC between 0.490 and
  0.494 on about 2.3 million bars; below 0.50 in 66 market-months out of 70), and its ability to anticipate the
  "energy" of the move was the volatility already known [N16] [N143] (report section 2.3).
- What was not contaminated was the model upstream of the execution, and re-measured it turned out to be a volatility
  detector: after a signal the market moved about 38 % more than normal, but without a direction [N117]. It knew when,
  not which way: the same conclusion the staged pipeline reached two months later by other means (report section 9.4).

## State of this copy

- The code is the historical one. Only personal paths were removed: in `scripts/confronta_bracci.py` and
  `scripts/preflight_definitivo.py` the repository root is now `Path(__file__).resolve().parents[1]` and the author's
  backup folder is empty; in `scripts/avvia_prova_determinismo.sh`, `chiudi_asset.sh`, `completa_oro.sh`,
  `costruisci_basi_lstm.sh`, `fetch_supervisor.sh` and `recupera_label_da_sweep.sh` the `cd` to the private repository
  became `cd "$(dirname "$0")/.."`. `gold_train.py` was `legacy_lstm/gold_train.py` in the private repository.
- Left out: the broker execution (`execution/`), the app, the live entry points (`gold_live*.py`), `strategy_lab/`, the
  account and run configurations (`config/global_config.json`, `config/runs/`: the private copies held a bot token),
  the cost books, the trained models, and two scripts: `scripts/verifica_fill_vs_simulato.py` (connects to the broker)
  and `scripts/stato_mattina.sh` (status of the live system, personal paths).
- No data, no models, no run configuration: **it does not run**. It imports: in the environment the study used (the
  versions are in `requirements-phase1.txt`, on top of `../requirements.txt`), 91 of 98 modules import. The other 7 stop at import time for a missing file, as in
  the private repository without its configuration: `gold_train`, `config.config_manager`, `data.data_manager`,
  `algorithm.lstm.lstm_orchestrator` and `algorithm.lstm.train_lstm` need `config/global_config.json`;
  `algorithm.engine.production_policy_sweep` needs a cost book under `config/costs/`;
  `algorithm.policy.unified_policy_v1_0` imports a module that no longer existed in the private repository either
  (`algorithm.policy.unified_policy_v4_pivot_event`).
- The comments and messages are in Italian, as they were written.

| folder | content |
|---|---|
| `algorithm/` | the chain: features, labels, LSTM, GBM exit, policies, sizing, simulated execution, replay, sweeps |
| `gold_train.py` | training of one run (one month): model and calibration |
| `config/` | the switch `system_mode.json`, the feature whitelist, the configuration manager |
| `data/` | `data_manager.py`, the data loader of the chain |
| `tools/` | `audit_semantics.py`, imported by `gold_train.py` |
| `utils/` | seeds and diagnostics for deterministic training |
| `scripts/` | the chain's scripts (see above) |
| `tests/` | the switch test |
