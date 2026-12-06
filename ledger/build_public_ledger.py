"""Build the public copy of the trial ledger from the private one.

Usage (from any directory):

    <python> build_public_ledger.py \
        --source <archive>/pipeline_pulita/research/ledger.csv \
        --archive-root <archive> \
        --out ledger/ledger.csv \
        [--expect-sha256 <sha256 of the private ledger>]

``<archive>`` is the folder that holds the private repositories (``pipeline_pulita``,
``gold_prediction``, ``quadro_ricerca``, ...). Paths inside the ledger that start with
``<archive>/`` are rewritten as paths relative to it; nothing else is changed.

What the script does, in order, and where it stops (every check fails hard):

1. reads the private ledger and, if given, checks its sha256;
2. checks the header is the expected 14 Italian column names;
3. renames the columns to English (mapping in ``COLUMN_MAP``); values are kept as they are;
4. replaces the archive-root prefix in every cell by nothing, so ``<archive>/x/y`` becomes ``x/y``;
5. removes from the JSON cells of ``parametri`` and ``metrica`` every key that holds a cost or a
   quantity from which a cost can be recovered (rules in ``REDACTED_KEY_RULES``,
   ``REDACTED_KEYS_EXACT`` and ``REDACTED_KEYS_BY_CAMPAIGN``, documented in ``ledger/README.md``):
   a key is removed if its value holds a number or is null (a boolean or a text without digits
   stays, because it does not carry a magnitude); the cell is re-serialised with the
   separators it had, so a cell without such keys stays byte for byte;
6. asserts that no cell other than the rewritten ones changed, that row count and order are the same;
7. asserts that no cell contains an absolute path, an e-mail address, a credential-looking key or a
   long hexadecimal/base64 token that is not a sha256 data fingerprint;
8. asserts that no JSON cell contains a numeric array of 12 or more values or a dictionary with 6
   or more date keys (the shape a price or per-day series would have), and that no key matching the
   redaction rules is left with a number;
9. writes the public file (UTF-8, LF line endings, minimal quoting) and prints row count, number of
   cleaned cells per column, the removed keys with their counts and sha256 of the output.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

COLUMN_MAP: dict[str, str] = {
    "data": "date",
    "campagna": "campaign",
    "strumento": "instrument",
    "rilevatore": "detector",
    "direzione": "direction",
    "variante": "variant",
    "parametri": "parameters",
    "seed": "seed",
    "hash_dati": "data_hash",
    "metrica": "metrics",
    "p_value": "p_value",
    "modello": "model",
    "effort": "effort",
    "fonte": "source",
}

FORBIDDEN: dict[str, re.Pattern[str]] = {
    "unix_home_path": re.compile(r"/home/|/Users/|/root/"),
    "home_tilde_path": re.compile(r"(^|[\s\"'(])~/"),
    "tmp_path": re.compile(r"/tmp/"),
    "windows_path": re.compile(r"[A-Za-z]:\\\\"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}"),
    "credential_key": re.compile(r"(?i)\"(api_key|apikey|bot_token|chat_id|password|secret|access_token|vapid)\""),
    "telegram_token": re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b"),
    "hex32_not_sha256": re.compile(r"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])"),
    "pem_block": re.compile(r"-----BEGIN [A-Z ]*KEY-----"),
}

DATE_KEY = re.compile(r"^\d{4}-\d{2}(-\d{2})?")

# Keys removed from the JSON cells of `parameters` and `metrics` (decision of 2026-11-22: nothing in the public
# ledger may allow the vendor's prices, quotes or spreads to be recovered, and a cost per trade together with the fee
# schedule would). Rule: cost, spread, notional, net result (in bps, in dollars or annualised), break-even threshold
# and every quantity from which one of them follows by arithmetic go; gross result, right directions, counts and
# p-values stay. A key is removed when its value holds a number or is null (an outcome flag or a text without digits
# stays). Matching is on the key name, case-insensitive.
REDACTED_KEY_RULES: dict[str, tuple[str, re.Pattern[str]]] = {
    "cost": ("cost per side or per trade, and quantities scaled by it", re.compile(r"cost(?!ant)", re.I)),
    "spread": ("measured spread", re.compile(r"spread", re.I)),
    "notional": ("notional value (vendor price x multiplier)", re.compile(r"nozional|notional", re.I)),
    "net": ("net result (gross minus cost), in any unit", re.compile(r"nett|(^|_)net(_|$)", re.I)),
    "break_even": ("break-even threshold", re.compile(r"pareggio|break_?even", re.I)),
    "round_trip": ("cost of a round trip (giro) and ratios to it", re.compile(r"(^|_)giro(_|$)", re.I)),
    "fee": ("fee per side next to a price or a notional", re.compile(r"tariff|commission|(^|_)fees?(_|$)", re.I)),
    "price": ("vendor price", re.compile(r"prezzo|price", re.I)),
    "usd": ("result in dollars (net of cost)", re.compile(r"(^|_)usd(_|$)", re.I)),
    "bps": ("result in bps that is not the gross (net, benchmark, null quantiles, cost components)",
            re.compile(r"bps", re.I)),
    "excess": ("net excess over a benchmark", re.compile(r"eccesso", re.I)),
    "benchmark": ("net result of the always-long / always-short / long-short benchmark",
                  re.compile(r"sempre_lung|sempre_long|sempre_cort|long_short", re.I)),
    "execution": ("cost components of the execution (adverse selection, price improvement, penetration, funding)",
                  re.compile(r"selezione_avversa|miglioramento_prezzo|penetrazione|dal_mercato|dalla_regola|funding",
                             re.I)),
}
# Kept although the name matches a rule: gross quantities, volatility and power in bps, p-values of cost scenarios,
# counts, cost-file fingerprints.
KEPT_BPS = re.compile(r"lordo|sigma|mde", re.I)
KEPT_KEYS: dict[str, str] = {
    "anni_netti_positivi_su5": "count of years",
    "ipotetico_2bps": "p-value of a hypothetical-cost scenario",
    "ipotetico_4bps": "p-value of a hypothetical-cost scenario",
    "ipotetico_6bps": "p-value of a hypothetical-cost scenario",
    "quota_righe_con_costo": "share of rows that have a cost (a count)",
}
KEPT_PREFIX = re.compile(r"^sha", re.I)          # sha256 of the cost file: a fingerprint, not a cost
REDACTED_KEYS_EXACT: dict[str, str] = {
    "a_star": "break-even share of right directions a* = 1/2 + c / (2 E|r|)",
    "p_star": "break-even share of right directions",
    "manca_ad_a_star_punti": "distance to the break-even share",
    "margine": "share of right directions minus the break-even share",
    "margine_ic95": "interval of the same",
    "delta_pp": "right directions minus the break-even share, in points",
    "S10_delta_pp": "right directions minus the break-even share, in points",
    "quota_dalla_regola": "ratio of two cost components",
    "min_nt10": "minimum net result in bps over the folds",
}
REDACTED_KEYS_BY_CAMPAIGN: dict[str, dict[str, str]] = {
    "notte sistema intraday MNQ 14/11": {
        "S": "net dollars of the system", "S_L": "net dollars of the always-long benchmark",
        "T": "net dollars", "anni": "net dollars per year",
    },
    "sistema adattivo 24-25/10": {"boot_p5": "bootstrap 5th percentile of the net result in bps"},
    "research_office (state.db": {"nota": "cost per round trip and cost share measured on broker quotes"},
}
# p-values that, read as one-sided normal tests together with a published interval and gross result, would give back
# the net result and hence the cost: written with one decimal (decision of 2026-12-06, after the critical review of
# version 2.2.0). Key: campaign fragment -> (prefix of `variante`, decimals).
P_VALUE_ROUNDING: dict[str, tuple[str, int]] = {
    "Estensione HF · Fase 1 filtro D": ("p2 D netto > 0", 1),
}
# Identifier columns that carry a net result: the number is replaced, the rest of the identifier stays (the
# replacement keeps every identifier distinct; checked below).
IDENTIFIER_REDACTIONS: dict[str, tuple[str, re.Pattern[str], str]] = {
    "sistema adattivo 24-25/10": ("variante", re.compile(r"T=-?\d+(?:\.\d+)?(?:e-?\d+)? bps"), "T=[omesso] bps"),
}


def has_number(obj: Any) -> bool:
    """True if a JSON value carries a number: a number, a text with a digit, or a container holding one."""
    if isinstance(obj, bool) or obj is None:
        return False
    if isinstance(obj, (int, float)):
        return True
    if isinstance(obj, str):
        return bool(re.search(r"\d", obj))
    if isinstance(obj, dict):
        return any(has_number(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_number(v) for v in obj)
    return False


def redaction_reason(key: str, campaign: str) -> str | None:
    """The rule that removes ``key`` in a row of ``campaign``, or None if the key stays."""
    if key in KEPT_KEYS or KEPT_PREFIX.match(key):
        return None
    if key in REDACTED_KEYS_EXACT:
        return "exact"
    for fragment, keys in REDACTED_KEYS_BY_CAMPAIGN.items():
        if fragment in campaign and key in keys:
            return "campaign"
    for name, (_, pattern) in REDACTED_KEY_RULES.items():
        if pattern.search(key):
            if name == "bps" and KEPT_BPS.search(key):
                continue
            return name
    return None


def redact(obj: Any, campaign: str, removed: dict[str, int]) -> Any:
    """Copy of a JSON value without the keys that the rules remove (recursively)."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if redaction_reason(k, campaign) is not None and (v is None or has_number(v)):
                removed[k] = removed.get(k, 0) + 1
                continue
            out[k] = redact(v, campaign, removed)
        return out
    if isinstance(obj, list):
        return [redact(v, campaign, removed) for v in obj]
    return obj


SEPARATORS: tuple[tuple[str, str], ...] = ((",", ":"), (", ", ": "))


def dump_like(obj: Any, original: str, where: str) -> str:
    """Serialise ``obj`` with the separators of ``original``; hard error if neither style reproduces it."""
    parsed = json.loads(original)
    for sep in SEPARATORS:
        if json.dumps(parsed, separators=sep, ensure_ascii=False) == original:
            return json.dumps(obj, separators=sep, ensure_ascii=False)
    sys.exit(f"{where}: cannot reproduce the JSON formatting of the cell")


def sha256_file(path: Path) -> str:
    """Return the hex sha256 of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def series_like(obj: Any, path: str, found: list[str]) -> None:
    """Collect JSON locations that look like a row-level series (numeric arrays, date-keyed dicts)."""
    if isinstance(obj, dict):
        date_keys = [k for k in obj if DATE_KEY.match(str(k))]
        if len(date_keys) >= 6:
            found.append(f"{path}: dict with {len(date_keys)} date keys")
        for key, value in obj.items():
            series_like(value, f"{path}.{key}", found)
    elif isinstance(obj, list):
        numbers = [x for x in obj if isinstance(x, (int, float)) and not isinstance(x, bool)]
        if len(numbers) >= 12:
            found.append(f"{path}: numeric array of {len(numbers)} values")
        for i, value in enumerate(obj):
            series_like(value, f"{path}[{i}]", found)


def main() -> int:
    """Build, check and write the public ledger. Returns the process exit code."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, type=Path, help="private ledger.csv")
    parser.add_argument("--archive-root", required=True, help="folder that holds the private repositories")
    parser.add_argument("--out", required=True, type=Path, help="public ledger.csv to write")
    parser.add_argument("--expect-sha256", default=None, help="expected sha256 of the private ledger")
    parser.add_argument("--exclude-campaign-prefix", action="append", default=[],
                        help="drop the rows whose campaign starts with this text (a follow-up project that is not "
                             "part of the study); repeatable; needs --expect-excluded")
    parser.add_argument("--expect-excluded", type=int, default=None,
                        help="exact number of rows the exclusion must drop (the build stops otherwise)")
    args = parser.parse_args()
    if bool(args.exclude_campaign_prefix) != (args.expect_excluded is not None):
        sys.exit("--exclude-campaign-prefix and --expect-excluded go together")

    try:
        source_sha = sha256_file(args.source)
        if args.expect_sha256 and source_sha != args.expect_sha256:
            sys.exit(f"source sha256 {source_sha} != expected {args.expect_sha256}")
        with args.source.open(newline="", encoding="utf-8") as fh:
            reader = csv.reader(fh)
            header = next(reader)
            rows = list(reader)
    except OSError as exc:
        sys.exit(f"cannot read source: {exc}")

    if header != list(COLUMN_MAP):
        sys.exit(f"unexpected header: {header}")
    if args.exclude_campaign_prefix:
        i_camp = header.index("campagna")
        kept = [r for r in rows if not any(r[i_camp].startswith(x) for x in args.exclude_campaign_prefix)]
        if len(rows) - len(kept) != args.expect_excluded:
            sys.exit(f"exclusion dropped {len(rows) - len(kept)} rows, expected {args.expect_excluded}")
        rows = kept
    if any(len(r) != len(header) for r in rows):
        sys.exit("a row has the wrong number of fields")

    prefix = args.archive_root.rstrip("/") + "/"
    cleaned: dict[str, int] = {c: 0 for c in header}
    out_rows: list[list[str]] = []
    for row in rows:
        new = []
        for col, value in zip(header, row):
            if prefix in value:
                value = value.replace(prefix, "")
                cleaned[col] += 1
            new.append(value)
        out_rows.append(new)

    # 5. cost redaction in the JSON cells
    removed: dict[str, int] = {}
    redacted_cells: dict[str, int] = {"parametri": 0, "metrica": 0}
    redacted_at: set[tuple[int, str]] = set()
    i_campaign = header.index("campagna")
    for i, row in enumerate(out_rows):
        for col in ("parametri", "metrica"):
            j = header.index(col)
            value = row[j]
            if not value or value[0] not in "{[":
                continue
            try:
                obj = json.loads(value)
            except json.JSONDecodeError:
                sys.exit(f"row {i + 2} column {col}: a JSON-looking cell that does not parse")
            before = dict(removed)
            new_obj = redact(obj, row[i_campaign], removed)
            if removed != before:
                row[j] = dump_like(new_obj, value, f"row {i + 2} column {col}")
                redacted_cells[col] += 1
                redacted_at.add((i, col))
    redacted_identifiers = 0
    for fragment, (col, pattern, replacement) in IDENTIFIER_REDACTIONS.items():
        j = header.index(col)
        rows_in = [i for i, row in enumerate(out_rows) if fragment in row[i_campaign]]
        before_ids = {out_rows[i][j] for i in rows_in}
        for i in rows_in:
            new_value = pattern.sub(replacement, out_rows[i][j])
            if new_value != out_rows[i][j]:
                out_rows[i][j] = new_value
                redacted_at.add((i, col))
                redacted_identifiers += 1
        if len({out_rows[i][j] for i in rows_in}) != len(before_ids):
            sys.exit(f"identifier redaction in {fragment!r} merged two distinct {col} values")

    rounded_p = 0
    i_variant = header.index("variante")
    i_p = header.index("p_value")
    for fragment, (variant_prefix, decimals) in P_VALUE_ROUNDING.items():
        for i, row in enumerate(out_rows):
            if fragment in row[i_campaign] and row[i_variant].startswith(variant_prefix) and row[i_p].strip():
                value = f"{round(float(row[i_p]), decimals):.{decimals}f}"
                if value != row[i_p]:
                    row[i_p] = value
                    redacted_at.add((i, "p_value"))
                    rounded_p += 1
    print(f"p-values rounded: {rounded_p}")

    # 6. nothing else changed
    for i, (old, new) in enumerate(zip(rows, out_rows)):
        for col, a, b in zip(header, old, new):
            if (i, col) in redacted_at:
                continue
            if a != b and a.replace(prefix, "") != b:
                sys.exit(f"row {i + 2} column {col}: unexpected change")
    if len(out_rows) != len(rows):
        sys.exit("row count changed")

    # 6. forbidden patterns
    problems: list[str] = []
    for i, row in enumerate(out_rows):
        for col, value in zip(header, row):
            for name, pattern in FORBIDDEN.items():
                if pattern.search(value):
                    problems.append(f"row {i + 2} {COLUMN_MAP[col]}: {name}")
    # 7. series-like JSON
    for i, row in enumerate(out_rows):
        for col in ("parametri", "metrica"):
            value = row[header.index(col)]
            if value[:1] in "{[":
                try:
                    obj = json.loads(value)
                except json.JSONDecodeError:
                    continue
                found: list[str] = []
                series_like(obj, COLUMN_MAP[col], found)
                problems.extend(f"row {i + 2} {f}" for f in found)
                left: dict[str, int] = {}
                redact(obj, row[i_campaign], left)
                problems.extend(f"row {i + 2} {COLUMN_MAP[col]}: redacted key {k!r} left" for k in left)
    if problems:
        sys.exit("checks failed:\n" + "\n".join(problems[:50]))

    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh, lineterminator="\n")
            writer.writerow([COLUMN_MAP[c] for c in header])
            writer.writerows(out_rows)
    except OSError as exc:
        sys.exit(f"cannot write output: {exc}")

    print(f"source sha256: {source_sha}")
    print(f"rows: {len(out_rows)} (plus header)")
    print("cleaned cells per column: " + ", ".join(f"{COLUMN_MAP[c]}={n}" for c, n in cleaned.items() if n))
    print("cost-redacted cells per column: " + ", ".join(f"{COLUMN_MAP[c]}={n}" for c, n in redacted_cells.items()))
    print(f"identifier cells with a net result replaced: {redacted_identifiers}")
    print(f"removed keys ({len(removed)} distinct, {sum(removed.values())} occurrences): "
          + ", ".join(f"{k}={n}" for k, n in sorted(removed.items())))
    print("forbidden-pattern hits after cleaning: 0; series-like JSON cells: 0; redacted keys left: 0")
    print(f"public sha256: {sha256_file(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
