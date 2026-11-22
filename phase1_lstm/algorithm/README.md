# algorithm

> Historical LSTM chain, switched off (`config/system_mode.json` → `lstm_chain.enabled = false`). Kept as evidence,
> not to be used. The story, the look-ahead found on 31/08/2026 and what remained: [`../README.md`](../README.md).

The package of the chain: features, labels, the LSTM and the gradient-boosting models of the exit, signal policies,
sizing, simulated execution (`execution/`, no broker), the canonical replay (`engine/canonical_replay.py`, where the
look-ahead on the entry price lived) and the sweeps. `gold_train.py` and the scripts import it.
