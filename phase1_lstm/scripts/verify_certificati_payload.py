"""Impronta dei certificati al netto delle chiavi volatili — verifica indipendente.

Perche' esiste (2026-08-13): alcune procedure di ricerca MUTANO temporaneamente i
certificati di un asset e li ripristinano a fine giro (es. lo sweep del quantile).
Il ripristino pero' vive dentro quel processo: se muore a meta' — e in questa
settimana ne sono morti tre, due per l'update di VS Code e uno per OOM — l'asset
resta alterato e nessuno se ne accorge finche' non lo confronta con qualcosa.

`sha256sum` sul file intero NON serve: dopo un ripristino corretto i certificati
vengono comunque rigenerati e `generated_utc` cambia, quindi darebbe mismatch su
tutti i mesi per costruzione. Cio' che deve restare identico e' il PAYLOAD: i
trade e i loro numeri. Questo script impronta quello, ignorando le chiavi che
cambiano a ogni rigenerazione.

    venv/bin/python scripts/verify_certificati_payload.py --asset btc --write
    venv/bin/python scripts/verify_certificati_payload.py --asset btc --check <file>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Cambiano a ogni rigenerazione anche quando il contenuto e' identico.
VOLATILI = {"generated_utc"}


def impronta(p: Path) -> tuple[str, int, float]:
    d = json.loads(p.read_text())
    if isinstance(d, dict):
        d = {k: v for k, v in d.items() if k not in VOLATILI}
        trades = d.get("trades") or []
    else:
        trades = d
        d = {"trades": trades}
    canon = json.dumps(d, sort_keys=True, separators=(",", ":"))
    tot = sum(float(t.get("pnl_pct_sized",
                          t.get("pnl_pct_net", t.get("pnl_pct", 0))) or 0)
              for t in trades)
    return hashlib.sha256(canon.encode()).hexdigest(), len(trades), tot


def raccogli(asset: str) -> dict[str, list]:
    root = ROOT / ("storage/runs" if asset == "gold" else f"storage/runs_{asset}")
    out = {}
    for p in sorted(root.glob("train_*/oos/trades.json")):
        h, n, tot = impronta(p)
        out[p.parents[1].name] = [h, n, round(tot, 6)]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--write", metavar="FILE", default=None,
                    help="scrive l'impronta corrente")
    ap.add_argument("--check", metavar="FILE", default=None,
                    help="confronta l'impronta corrente con quella salvata")
    # DUE DOMANDE DIVERSE, DUE COMPARATORI DIVERSI (2026-08-13).
    #   «il ripristino ha rimesso i byte originali?»  → confronto ESATTO (hash):
    #      qualunque differenza è un difetto, non c'è ricalcolo di mezzo.
    #   «la rigenerazione riproduce la baseline?»      → confronto NUMERICO con
    #      tolleranza: il replay ricalcola in virgola mobile e differenze
    #      dell'ordine di 1e-16 sono attese (il punto fisso stesso dichiara
    #      maxΔp 1,1e-16 come PASS). Un hash su quei float flagga un match reale.
    # Usare l'hash per la seconda domanda è la firma di un falso allarme su
    # tutti i mesi — che è il sintomo visto dal cancello 0 dello sweep quantile.
    ap.add_argument("--tolleranza", type=float, default=None, metavar="EPS",
                    help="confronto NUMERICO per-trade con tolleranza EPS "
                         "(es. 1e-9) invece dell'hash esatto: per verificare una "
                         "RIPRODUZIONE, non un ripristino")
    args = ap.parse_args()

    cur = raccogli(args.asset)
    tot = sum(v[2] for v in cur.values())
    print(f"{args.asset}: {len(cur)} certificati · totale {tot:+.4f}%")

    if args.write:
        Path(args.write).write_text(json.dumps(
            {"asset": args.asset, "totale": round(tot, 6), "certificati": cur},
            indent=2))
        print(f"impronta scritta: {args.write}")
        return 0

    if args.check:
        old = json.loads(Path(args.check).read_text())
        prev = old["certificati"]
        bad = []
        for tid in sorted(set(prev) | set(cur)):
            a, b = prev.get(tid), cur.get(tid)
            if a is None or b is None:
                bad.append(f"{tid}: {'assente ora' if b is None else 'nuovo'}")
            elif args.tolleranza is not None:
                # Riproduzione: contano numero di trade e totale entro EPS.
                if a[1] != b[1]:
                    bad.append(f"{tid}: {a[1]}→{b[1]} trade")
                elif abs(a[2] - b[2]) > args.tolleranza:
                    bad.append(f"{tid}: totale {a[2]:+.10f}→{b[2]:+.10f} "
                               f"(Δ {abs(a[2] - b[2]):.2e} > {args.tolleranza:.0e})")
            elif a[0] != b[0]:
                bad.append(f"{tid}: payload DIVERSO "
                           f"({a[1]}→{b[1]} trade, {a[2]:+.4f}→{b[2]:+.4f})")
        if bad:
            print(f"\n❌ {len(bad)} certificati col payload cambiato:")
            for b in bad:
                print(f"   {b}")
            print(f"\n   totale salvato {old['totale']:+.4f} → ora {tot:+.4f}")
            return 1
        print(f"✅ payload IDENTICO su tutti i {len(cur)} certificati "
              f"(le chiavi volatili {sorted(VOLATILI)} sono ignorate)")
        return 0

    print("serve --write FILE oppure --check FILE")
    return 2


if __name__ == "__main__":
    sys.exit(main())
