"""Scrive `sweep_lstm_pre_score` nel config di UN run. Unica sorgente di verita'.

Uso: venv/bin/python scripts/_set_scorer.py <config.json> <scorer>
"""
import json
import sys
from pathlib import Path

if len(sys.argv) != 3:
    raise SystemExit("uso: _set_scorer.py <config.json> <scorer>")

p, sc = Path(sys.argv[1]), sys.argv[2]
if not p.exists():
    raise SystemExit(f"config assente: {p}")
if sc not in ("direction_first", "pivot_time", "pivot_prob", "timing_first"):
    raise SystemExit(f"scorer sconosciuto: {sc}")

c = json.loads(p.read_text())
c.setdefault("training", {}).setdefault("pipeline", {})["sweep_lstm_pre_score"] = sc
p.write_text(json.dumps(c, indent=2, ensure_ascii=False))
print(f"    {p.name}: sweep_lstm_pre_score={sc}")
