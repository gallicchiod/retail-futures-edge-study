"""Build the public copy of the December 2026 rows of the private ledgers.

Usage::

    <python> build_december_ledger.py --events <private events ledger.csv> \
        --rules <private ledger.csv that holds the combined-rules rows> \
        --out ledger_december_trials_2026-12.csv

The 14 columns are those of ``ledger.csv``. Selection is by campaign name, with the exact number of rows per
campaign; any difference stops the build. Redaction is stricter than in ``build_public_ledger.py``:

* ``metrics`` keeps only the keys in ``METRIC_ALLOW`` (counts, labels, status, notes, period, unit): every
  result in money, bps, cents or risk units is dropped, so that no gross/net pair can give back a cost
  (the net results are in a separate file, built by ``build_december_net_results.py``);
* ``parameters`` goes through the same redaction as the main ledger, and loses the keys that name private files;
* ``source`` keeps only the sha256 of the private source file and the row number inside it;
* the forbidden-pattern, series and private-name checks then run on every cell.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

from build_public_ledger import COLUMN_MAP, FORBIDDEN, redact, series_like, sha256_file

EVENTS: dict[str, int] = {
    "E5 · registro ricostruito Eventi": 1,
    "Eventi F1-V · attivazione per movimento · arresto per futilità in fase 1": 6,
    "Eventi EV-LOGICA · logica sugli eventi programmati · futilità in fase 1 (K9-L)": 118,
    "Eventi EV-S1 · stadio 1 su eventi programmati (1-A eseguita, 1-B BLOCKED K3-S)": 787,
    "ev_1b_riaperta · riapertura della 1-B sugli eventi (griglia 2017-2025, verifica 2022 - 26/9/2025)": 427,
    "Falsa rottura E · verifica su dati nuovi, fase 1": 7,
    "Falsa rottura E · verifica su dati nuovi, fase 0": 1,
    "Falsa rottura · costruzione 2017-2021": 633,
    "Falsa rottura · costruzione 2017-2021 · validator": 13,
    "Algoritmo indici · verifica 2022-01-03 -> 2025-09-26, lettura unica": 8,
    "Algoritmo indici · ricostruzione 2017-2021": 1,
    "Algoritmo indici · ricostruzione 2011-2016": 1,
    "Candidata 2 · Nasdaq entro 2 ore · costruzione 2017-2021 · executor": 6,
    "Candidata 2 · Nasdaq entro 2 ore · costruzione 2017-2021 · validator · letture": 24,
    "Candidata 2 · Nasdaq entro 2 ore · costruzione 2017-2021 · validator · origine del 2017": 6,
    "Candidata 2 · Nasdaq entro 2 ore · costruzione 2017-2021 · validator · passo intermedio": 1,
    "Candidata 2 · Nasdaq entro 2 ore · costruzione 2017-2021 · validator · spostamento": 4,
    "Candidata 2 · Nasdaq entro 2 ore · costruzione 2017-2021 · validator · sempre lungo": 6,
    "Candidata 2 · Nasdaq entro 2 ore · costruzione 2017-2021 · validator · celle già guardate": 27,
    "Studio di costruzione · quando, direzione, entrata, uscita · 2017-2021": 3178,
    "Studio di costruzione · tenute da 2 ore a 20 giorni": 2814,
    "tecniche_1 · costruzione 2017-2021 (C2)": 87,
    "combinate_1 · punteggio unico a sei voti · costruzione 2017-2021": 24,
    "combinate_1 · punteggio unico a sei voti · costruzione 2017-2021 · validator · sempre lungo": 2,
}
RULES: dict[str, int] = {
    "Regole combinate V3 · volume e trend a 12 mesi come conferme insieme (descrittiva senza potenza)": 17,
}
SUFFIX = re.compile(r"^(E5 · registro ricostruito Eventi) \([^)]*\)$")  # the private name carries a repository name
METRIC_ALLOW = {
    "n", "casi", "operazioni", "giornate", "giorni", "eventi", "eventi_operati", "sedute", "n_null", "B",
    "ripetizioni", "etichetta", "etichetta_famiglia", "etichetta_tecnica", "verdetto", "stato", "nota", "esito",
    "unita", "periodo", "uso", "F1", "ammissibile", "congelata", "pieghe_in_cui_scelta", "giuste",
}
# p against chance, one decimal: with the net result and its error the exact value would give back the average cost
CHANCE = re.compile(r"verso rimescolato|verso a moneta|caso abbinato|livello finto, 200")
PARAMETER_DROP = {"script", "codice", "piano", "uscite", "commit_x", "verdetto_paragrafo"}
PRIVATE_NAMES = re.compile(r"storage/|research/|Dennis|/home|gold_prediction"
                           r"|eventi_f1|pipeline_|quadro_", re.I)


def public_campaign(name: str) -> str:
    """Campaign name without the private repository name in brackets."""
    return SUFFIX.sub(r"\1", name)


def public_source(value: str) -> str:
    """Keep the sha256 of the private source file and the row inside it, nothing else."""
    out = "private archive"
    sha = re.search(r"sha256:?\s*([0-9a-f]{64})", value)
    if sha:
        out += f", sha256 {sha.group(1)}"
    row = re.search(r"\briga (\d+)", value)
    if row:
        out += f", row {row.group(1)}"
    return out


def clean(row: dict[str, str]) -> dict[str, str]:
    """Return the public version of one private row."""
    new = dict(row)
    campaign = row["campagna"]
    new["campagna"] = public_campaign(campaign)
    new["fonte"] = public_source(row["fonte"])
    if row["metrica"][:1] == "{":
        metrics = json.loads(row["metrica"])
        new["metrica"] = json.dumps({k: v for k, v in metrics.items() if k in METRIC_ALLOW}, ensure_ascii=False)
    else:
        new["metrica"] = ""
    if row["parametri"][:1] == "{":
        removed: dict[str, int] = {}
        params = redact(json.loads(row["parametri"]), campaign, removed)
        new["parametri"] = json.dumps({k: v for k, v in params.items() if k not in PARAMETER_DROP},
                                      ensure_ascii=False)
    if row["p_value"] and CHANCE.search(row["variante"]):
        new["p_value"] = f"{float(row['p_value']):.1f}"
    if not re.fullmatch(r"(sha256:)?[0-9a-f]{64}|", row["hash_dati"]):
        new["hash_dati"] = ""
    return new


def select(path: Path, wanted: dict[str, int]) -> list[dict[str, str]]:
    """Rows of the wanted campaigns, in ledger order; stops if a count differs."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != list(COLUMN_MAP):
            sys.exit(f"{path.name}: unexpected header")
        rows = [r for r in reader if public_campaign(r["campagna"]) in wanted]
    found = Counter(public_campaign(r["campagna"]) for r in rows)
    if dict(found) != wanted:
        sys.exit(f"{path.name}: row counts differ: {dict(found)}")
    return rows


def main() -> int:
    """Build, check and write the December file. Returns the process exit code."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--rules", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--forbid", default=None, help="extra regular expression of private names (not published here)")
    args = parser.parse_args()
    private = [PRIVATE_NAMES] + ([re.compile(args.forbid, re.I)] if args.forbid else [])
    csv.field_size_limit(10**9)
    rows = [clean(r) for r in select(args.events, EVENTS) + select(args.rules, RULES)]

    problems: list[str] = []
    for i, row in enumerate(rows):
        for col, value in row.items():
            problems.extend(f"row {i + 2} {col}: {name}" for name, p in FORBIDDEN.items() if p.search(value))
            if any(p.search(value) for p in private):
                problems.append(f"row {i + 2} {col}: private name: {value[:120]}")
            if col in ("parametri", "metrica") and value[:1] == "{":
                found: list[str] = []
                series_like(json.loads(value), col, found)
                problems.extend(f"row {i + 2} {f}" for f in found)
    if problems:
        sys.exit("checks failed:\n" + "\n".join(problems[:40]))

    with args.out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(COLUMN_MAP.values())
        writer.writerows([row[c] for c in COLUMN_MAP] for row in rows)

    with_p = [r for r in rows if r["p_value"].strip()]
    print(f"events source sha256: {sha256_file(args.events)}")
    print(f"rules source sha256: {sha256_file(args.rules)}")
    print(f"rows: {len(rows)}; with p: {len(with_p)}; p = 1: {sum(float(r['p_value']) == 1 for r in with_p)}; "
          f"p < 0.05: {sum(float(r['p_value']) < 0.05 for r in with_p)}; campaigns: "
          f"{len({r['campagna'] for r in rows})}")
    for camp in dict.fromkeys(r["campagna"] for r in rows):
        rs = [r for r in rows if r["campagna"] == camp]
        ps = [float(r["p_value"]) for r in rs if r["p_value"].strip()]
        print(f"  {len(rs):5d} {len(ps):4d} {sum(p < 1 for p in ps):4d} {min(ps) if ps else '-'} "
              f"{sum(p < 0.05 for p in ps):3d} {camp}")
    print(f"public sha256: {sha256_file(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
