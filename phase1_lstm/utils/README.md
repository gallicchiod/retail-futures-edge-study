# utils

> Historical LSTM chain, switched off (`config/system_mode.json` → `lstm_chain.enabled = false`). Kept as evidence,
> not to be used. The story, the look-ahead found on 31/08/2026 and what remained: [`../README.md`](../README.md).

| file | what it does |
|---|---|
| `determinism.py` | fixes the seeds (Python, numpy, and torch if installed; the TensorFlow part is commented out) and refuses to start without `PYTHONHASHSEED` and `OMP_NUM_THREADS=1` |
| `diagnostica_det.py` | separates the causes for which two identical trainings give different models |
