"""Build the public file of the net results of the December 2026 trials.

Usage::

    <python> build_december_net_results.py --events <private events ledger.csv> \
        --rules <private ledger.csv that holds the combined-rules rows> \
        --trials ledger_december_trials_2026-12.csv --out ledger_december_net_results_2026-12.csv

One or more lines for every row of ``ledger_december_trials_2026-12.csv``, in the same order. ``trial_row`` is the
line number of the trial in that file (the header is line 1). A trial measured on several horizons or rules has one line
for each of them (``part``). No trial is left out: when no number is given, ``status`` and ``reason`` say why.

Only the result **after costs** is written. Gross results, costs, prices and spreads never are. In the two construction
studies most rules have a gross result close to zero, so that their net results, taken together, would give back the cost
of each market: for them only the sign and a wide class of ``t`` are written (``status`` = ``class only``). Elsewhere a
number is withheld, leaving only its sign, when together with another published one it would give back the cost:

* the mirror of a trial already published (same moments, opposite direction);
* the same trial computed again with another cost level.

``check_cost_leaks`` then compares all published pairs with the private gross results and stops the build if two trials
with equal or opposite gross result have different published net results.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from build_december_ledger import EVENTS, PRIVATE_NAMES, RULES, clean, public_campaign, select
from build_public_ledger import COLUMN_MAP, FORBIDDEN, sha256_file

FIELDS = ["trial_row", "campaign", "part", "status", "net_result", "unit", "standard_error", "t_net", "t_class", "interval_low",
          "interval_high", "interval_level", "n", "sign", "caution", "reason"]
R_UNIT, R_TRADE = "R per event", "R per trade"
CENT, SIGMA = "cents of an average day, per trade", "sigma per trade"
UNITS = {"cg": CENT, "bps": "bps per trade", "cg per operazione": CENT, "bps per operazione": "bps per trade",
         "sigma per operazione": SIGMA, "centesimi": CENT, "bps per giornata": "bps per day",
         "centesimi di G al giorno per mercato": "cents of an average day, per day and market",
         "centesimi di G per operazione": CENT}
DECIMALS = {R_UNIT: 3, R_TRADE: 2, SIGMA: 3, "annual Sharpe": 2, "annual Sharpe of the difference": 2}
BUILD_YEARS = "measured on the years used to build the rules"
CHOSEN = "chosen after seeing the results on the same data: inflated"
NOT_JUDGED = "not judged by a validator"
REFERENCE = "reference, not a rule"
DIFFERENCE = "difference between two measures, not the result of a rule"
MIRROR = "mirror of a published trial: the pair would give back the cost"
COST_LEVEL = "same trial at another cost level: the pair would give back the cost"
Trial = dict[str, object]


def load(value: str) -> dict:
    """JSON object of a ledger cell, or an empty one."""
    return json.loads(value) if value[:1] == "{" else {}


def line(net: float | None = None, unit: str = "", *, gross: float | None = None, se: float | None = None,
         t: float | None = None, n: object = "", part: str = "", caution: str = "", reason: str = "",
         status: str = "", interval: tuple[float, float, str] | None = None, alternative_cost: bool = False,
         class_only: bool = False) -> Trial:
    """One result; ``gross`` serves the checks and is never written."""
    return {"net": net, "unit": unit, "gross": gross, "se": se, "t": t, "n": n, "part": part, "caution": caution,
            "reason": reason, "status": status or ("no number" if net is None else "class only" if class_only else "reported"),
            "interval": interval, "alternative_cost": alternative_cost}


def study(params: dict, m: dict, variant: str, long_holds: bool) -> list[Trial]:
    """Rows of the two construction studies (moments of "when"; holding periods of up to 20 days)."""
    nature, state = params["natura"], m.get("esito", "")
    net, gross = (m.get("sh_netto"), m.get("sh_lordo")) if long_holds else (m.get("netto"), m.get("lordo"))
    n = m.get("sedute", "") if long_holds else m.get("n", "")
    if "valore superato" in state:
        return [line(n=n, reason="superseded: the value held an error, corrected in another row")]
    if "a sorte" in variant or "senza direzione" in variant and not variant.startswith("APPAIATA"):
        return [line(n=n, reason="no direction or random direction: the net result is only the cost")]
    if "usa il futuro" in nature:
        return [line(n=n, reason="reference with perfect direction (uses the future): not a result")]
    if "prima dei costi" in variant or (long_holds and "lordo | scelta fuori piega" in variant):
        return [line(n=n, reason="measured before costs only")]
    if "tutti zero" in nature:
        return [line(n=n, reason="comparison of a rule with itself: no measure")]
    if net is None:
        return [line(n=n, reason="measured before costs only")]
    cautions = [{"fuori": "chosen on other years or markets than those measured, all already read",
                 "lasciati da parte": "years or market left out of the construction"}.get(params["piega"], BUILD_YEARS)]
    if "migliore a posteriori" in variant:
        cautions = [CHOSEN]
    if nature.startswith("riassunto di celle"):
        cautions.append("summary of many cells")
    if nature.startswith("differenza") or variant.startswith("APPAIATA"):
        cautions.append(DIFFERENCE)
    if nature == "riferimento" or variant.startswith(("sempre lungo", "sempre corto")):
        cautions.append(REFERENCE)
    if long_holds or "non riletta" in state:
        cautions.append(NOT_JUDGED)
    if long_holds:
        unit = UNITS.get(params.get("unita") or "", "annual Sharpe")
        if nature.startswith("differenza"):
            unit = "annual Sharpe of the difference"
    else:
        unit = UNITS[params["unita"]]
    return [line(net, unit, gross=gross, se=m.get("errore"), t=m.get("t"), n=n, caution="; ".join(cautions),
                 class_only=True, reason="the numbers of this study, taken together, would give back the cost")]


def false_breakout(m: dict, variant: str) -> list[Trial]:
    """Rows of the construction of the false breakout: one result, or one for each horizon or rule."""
    caution = BUILD_YEARS + "; many variants tried on the same data"
    if "livello finto" in variant:
        caution = BUILD_YEARS + "; " + REFERENCE + " (invented level)"
    if "media_netta" in m:
        parts = {"": m}
    else:
        parts = m.get("orizzonti") or m.get("regole") or {}
    names = {"u60": "60 minutes", "u240": "240 minutes", "uF": "end of session"}
    out = [line(v["media_netta"], CENT, t=v.get("t"), se=v.get("es"), n=v.get("n", ""),
                alternative_cost="stop peggiore di" in variant,
                caution=CHOSEN if k == "E" and "livello finto" not in variant else caution,
                part=names.get(k, f"rule {k}" if k else "")) for k, v in parts.items() if v.get("media_netta") is not None]
    return out or [line(reason="no net result in the private ledger")]


def convert(row: dict[str, str]) -> list[Trial]:
    """Net results of one private row."""
    camp, m, params, variant = (public_campaign(row["campagna"]), load(row["metrica"]), load(row["parametri"]),
                                row["variante"])
    if camp.startswith("E5"):
        return [line(-0.20, R_TRADE, interval=(-0.28, -0.12, "95 %"), n=2187,
                     caution="descriptive; number taken from table K.1, point 1: the ledger row holds none")]
    if camp.startswith(("Eventi F1-V", "Eventi EV-LOGICA")):
        return [line(reason="stopped for futility: no net result was recorded")]
    if camp.startswith(("Eventi EV-S1", "ev_1b_riaperta")):
        if m.get("m") is None:
            why = {"1-B BLOCKED": "not calculated: the trial was stopped at a check",
                   "nessuna candidata": "not run: no candidate reached this test",
                   "non usata": "place reserved in the plan and not used",
                   "serie B guasta": "not measured: the data series was faulty"}
            state = f"{m.get('stato')} {m.get('nota')}"
            if not any(k in state for k in why):
                sys.exit(f"missing number without a known reason: {state}")
            return [line(reason=next(v for k, v in why.items() if k in state))]
        if m["operazioni"] == 0:
            return [line(n=0, reason="no trade: not measurable")]
        caution = "one of many cells, no correction, not a candidate"
        if params.get("serie", "").startswith("A-"):
            caution = "way chosen each year on past data, outcome in table K.1, point 6"
            if "verso a caso" in row["rilevatore"]:
                caution += "; same result as the row against zero, compared with chance"
        return [line(m["m"], R_UNIT, n=m["eventi"],
                     caution=caution + "; mean over all events, those without a trade count as zero")]
    if camp.startswith("Falsa rottura · costruzione"):
        return false_breakout(m, variant)
    if camp.startswith(("Falsa rottura E", "Algoritmo indici")):
        if m.get("media") is None:
            return [line(reason="technical check without a result in money")]
        caution = "tested, no" if camp.startswith("Falsa") else "not decided"
        if "ricostruzione" in camp:
            caution = CHOSEN if "2017-2021" in camp else "earlier years, no outcome: not a verification"
        elif not variant.startswith("P "):
            caution += "; secondary reading"
        if "media_del_caso" in m or "media_finta" in m or "moneta" in variant:
            caution += "; same result as the main trial, compared with chance"
        if "meno sempre lungo" in variant:
            caution += "; " + DIFFERENCE
        unit = "bps per trade" if m["unita"] == "bps" else UNITS[m["unita"]]
        return [line(m["media"], unit, se=m.get("es"), n=m["n"], caution=caution)]
    if camp.startswith("Candidata 2"):
        net = m.get("netto")
        if isinstance(net, dict):
            x = net["per_operazione"]
            reading = "sensitivity reading, not a candidate" if "letture" in camp else "one of 6 cells"
            caution = f"{BUILD_YEARS}; {reading}"
            if variant == "sopra mediana|60":
                caution = CHOSEN
            return [line(x["media"], "bps per trade", se=x["es_giornata"], n=m["operazioni"], caution=caution,
                         gross=m["lordo"]["per_operazione"]["media"])]
        if isinstance(net, (int, float)):
            return [line(net, "bps per trade", gross=m["lordo"], caution=f"{BUILD_YEARS}; {REFERENCE}")]
        if "netto_bps_costo_studio_minimo_quote" in m:
            return [line(m["netto_bps_costo_studio_minimo_quote"][0], "bps per trade", n=m["casi"], caution=CHOSEN)]
        return [line(reason="net result not reported by the validator")]
    if camp.startswith("Studio di costruzione"):
        return study(params, m, variant, "tenute" in camp)
    if camp.startswith("tecniche_1"):
        return [line(m["netto"], CENT, gross=m["lordo"], se=m["es"], t=m["t"], n=m["operazioni"],
                     caution=CHOSEN if m["netto"] > 0 else f"{BUILD_YEARS}; one of 87 variants tried")]
    if camp.startswith("combinate_1"):
        net = m.get("netto", m.get("netto_cent"))
        if net is None:
            return [line(reason="verification closed before reading any data")]
        caution = CHOSEN if "gonfiato" in str(m.get("nota", "")) else BUILD_YEARS
        if variant.startswith("sempre lungo"):
            caution = f"{BUILD_YEARS}; {REFERENCE}"
        return [line(net, UNITS[m["unita"]], gross=m.get("lordo", m.get("lordo_cent")), se=m.get("es"),
                     n=m.get("operazioni", ""), caution=caution)]
    if camp.startswith("Regole combinate"):
        if "D" in m:
            return [line(m["D"], SIGMA, interval=(*m["D_5_95"], "90 %"), n=m["operazioni"],
                         caution="descriptive; difference against the base rule, not the result of a rule")]
        kind = {"L": "result of the confirmed trades", "pendenza sul numero di conferme": "slope, for each confirmation"}
        what = kind.get(variant, "difference against the base rule, not the result of a rule")
        return [line(m["valore"], SIGMA, interval=(*m["intervallo_90"], "90 %"), caution="descriptive; " + what)]
    sys.exit(f"campaign without a rule: {camp}")


def same_size(a: float, b: float) -> bool:
    """True if two gross results have the same size, up to the rounding of the private ledger."""
    return abs(abs(a) - abs(b)) <= max(2e-4 * abs(a), 1.1e-5)


def groups(trials: list[tuple[dict[str, str], Trial]]) -> dict[tuple, list[Trial]]:
    """Published results that a reader could pair: same campaign, market, unit and number of trades."""
    out: dict[tuple, list[Trial]] = defaultdict(list)
    for row, x in trials:
        if x["status"] == "reported" and x["gross"] is not None:
            out[(row["campagna"], row["strumento"], x["unit"], x["n"])].append(x)
    return out


def withhold(trials: list[tuple[dict[str, str], Trial]]) -> None:
    """Withhold the numbers that would give back a cost; the first of a pair stays, whatever its result."""
    for _, x in trials:
        if x["alternative_cost"]:
            x.update(status="withheld", reason=COST_LEVEL)
    seen: set[tuple] = set()
    for row, x in trials:  # published techniques tried in both directions: near mirrors
        params = load(row["parametri"])
        if row["campagna"].startswith("tecniche_1") and "verso" in params:
            params.pop("verso")
            key = (row["strumento"], row["variante"].split("|")[0], json.dumps(params, sort_keys=True))
            if key in seen:
                x.update(status="withheld", reason=MIRROR)
            seen.add(key)
    for members in groups(trials).values():
        kept: list[Trial] = []
        for x in members:
            if any(same_size(x["gross"], k["gross"]) and round(x["net"], 6) != round(k["net"], 6) for k in kept):
                x.update(status="withheld", reason=MIRROR)
            else:
                kept.append(x)


def check_cost_leaks(trials: list[tuple[dict[str, str], Trial]]) -> list[str]:
    """Published pairs from which a cost could be computed (must be empty)."""
    bad = []
    for key, members in groups(trials).items():
        members.sort(key=lambda x: abs(x["gross"]))
        for a, b in zip(members, members[1:]):
            if same_size(a["gross"], b["gross"]) and round(a["net"], 6) != round(b["net"], 6):
                bad.append(f"cost leak: {key}")
    return bad


def render(number: int, camp: str, x: Trial) -> dict[str, object]:
    """Public line of one result."""
    out: dict[str, object] = dict.fromkeys(FIELDS, "")
    out.update(trial_row=number, campaign=camp, part=x["part"], status=x["status"], n=x["n"], reason=x["reason"],
               caution=x["caution"])
    net = x["net"]
    if net is not None:
        out["sign"] = "positive" if net > 0 else "negative" if net < 0 else "zero"
        out["unit"] = x["unit"]
    if x["status"] == "class only":
        t = x["t"]
        out["t_class"] = ("not available" if t is None else "below -2" if t < -2 else "-2 to 0" if t < 0
                          else "0 to 2" if t <= 2 else "above 2")
        out["unit"] = ""
    if x["status"] == "reported":
        d = DECIMALS.get(x["unit"], 2)
        if net and not round(net, d):
            d = 3
        out["net_result"] = f"{net:.{d}f}"
        out["standard_error"] = "" if x["se"] is None else f"{x['se']:.{d}f}"
        out["t_net"] = "" if x["t"] is None else f"{x['t']:.2f}"
        if x["interval"]:
            low, high, level = x["interval"]
            out.update(interval_low=f"{low:.{d}f}", interval_high=f"{high:.{d}f}", interval_level=level)
    return out


def main() -> int:
    """Build, check and write the file. Returns the process exit code."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--events", "--rules", "--trials", "--out"):
        parser.add_argument(name, required=True, type=Path)
    parser.add_argument("--forbid", default=None, help="extra regular expression of private names (not published here)")
    args = parser.parse_args()
    csv.field_size_limit(10**9)
    rows = select(args.events, EVENTS) + select(args.rules, RULES)
    with args.trials.open(newline="", encoding="utf-8") as fh:
        public = list(csv.DictReader(fh))
    if [list(r.values()) for r in public] != [[clean(r)[c] for c in COLUMN_MAP] for r in rows]:
        sys.exit("the trials file does not match the private ledgers")

    numbered = [(i + 2, row, x) for i, row in enumerate(rows) for x in convert(row)]
    trials = [(row, x) for _, row, x in numbered]
    withhold(trials)
    lines = [render(i, public_campaign(row["campagna"]), x) for i, row, x in numbered]

    private = [PRIVATE_NAMES] + ([re.compile(args.forbid, re.I)] if args.forbid else [])
    problems = check_cost_leaks(trials)
    if {x["trial_row"] for x in lines} != set(range(2, len(rows) + 2)):
        problems.append("a trial has no line")
    for x in lines:
        if x["status"] != "reported" and not x["reason"]:
            problems.append(f"row {x['trial_row']}: no number and no reason")
        text = " | ".join(str(v) for v in x.values())
        problems.extend(f"row {x['trial_row']}: {name}" for name, p in FORBIDDEN.items() if p.search(text))
        problems.extend(f"row {x['trial_row']}: private name" for p in private if p.search(text))
    if problems:
        sys.exit("checks failed:\n" + "\n".join(problems[:40]))

    with args.out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(lines)

    print(f"trials: {len(rows)}; lines: {len(lines)}; {dict(Counter(x['status'] for x in lines))}; "
          f"signs of reported: {dict(Counter(x['sign'] for x in lines if x['status'] == 'reported'))}")
    for camp in dict.fromkeys(x["campaign"] for x in lines):
        c = [x for x in lines if x["campaign"] == camp]
        good = [x for x in c if x["status"] == "reported"]
        print(f"  {len({x['trial_row'] for x in c}):5d} {len(c):5d} {len(good):5d} "
              f"{sum(x['sign'] == 'positive' for x in good):4d} "
              f"{dict(Counter(x['t_class'] for x in c if x['t_class'])) or ''} {camp}")
    for reason, k in Counter(x["reason"] for x in lines if x["reason"]).most_common():
        print(f"  {k:5d} {reason}")
    print(f"public sha256: {sha256_file(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
