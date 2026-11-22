#!/usr/bin/env bash
# Gold OOS parity harness (multi-asset refactor safety net).
#
# Re-runs the deterministic OOS replay for a reference gold run and bit-diffs the
# regenerated trades against the frozen certified baseline in storage/_parity_baseline/.
# Pattern: snapshot oos/ -> run replay -> diff trades.json vs baseline -> restore oos/.
# The frozen baseline (chmod a-w) is the ultimate reference and is never written.
#
# Usage:  scripts/parity_gold_oos.sh <train_id>
# Exit 0 = PASS (bit-identical), 1 = FAIL (regression), 2 = setup error.
set -uo pipefail
cd "$(dirname "$0")/.."
TID="${1:?usage: parity_gold_oos.sh <train_id>}"
RUN="storage/runs/${TID}"
BASE="storage/_parity_baseline/${TID}_trades.json"
PY="venv/bin/python"

[[ -d "$RUN" ]]  || { echo "❌ run dir missing: $RUN"; exit 2; }
[[ -f "$BASE" ]] || { echo "❌ frozen baseline missing: $BASE"; exit 2; }

SNAP="$(mktemp -d)/oos_snapshot"
echo "[parity] snapshot $RUN/oos -> $SNAP"
cp -r "$RUN/oos" "$SNAP"

restore() { rm -rf "$RUN/oos"; mv "$SNAP" "$RUN/oos"; echo "[parity] oos/ restored"; }
trap restore EXIT

echo "[parity] replay: $PY legacy_lstm/gold_live.py --simulator --train-id $TID --speed 0"
$PY legacy_lstm/gold_live.py --simulator --train-id "$TID" --speed 0 >/tmp/parity_${TID}.log 2>&1
RC=$?
echo "[parity] replay exit=$RC (log: /tmp/parity_${TID}.log)"
[[ $RC -eq 0 ]] || { echo "❌ replay failed"; tail -20 /tmp/parity_${TID}.log; exit 2; }

NEW="$RUN/oos/trades.json"
[[ -f "$NEW" ]] || { echo "❌ replay produced no trades.json"; exit 2; }

# Content-normalized diff (ignore volatile run metadata; compare the trade ledger).
$PY - "$BASE" "$NEW" <<'PYEOF'
import json, sys
base, new = (json.load(open(p)) for p in sys.argv[1:3])
def norm(t):
    if isinstance(t, dict) and 'trades' in t: t = t['trades']
    return t
b, n = norm(base), norm(new)
if b == n:
    print(f"✅ PARITY PASS — trades bit-identical ({len(b)} trades)"); sys.exit(0)
print(f"❌ PARITY FAIL — baseline={len(b)} new={len(n)} trades")
# first diverging trade
for i,(x,y) in enumerate(zip(b,n)):
    if x != y:
        print(f"  first diff at trade #{i}:")
        kx = set(x)|set(y) if isinstance(x,dict) else []
        for k in sorted(kx):
            if x.get(k)!=y.get(k): print(f"    {k}: base={x.get(k)!r} new={y.get(k)!r}")
        break
sys.exit(1)
PYEOF
