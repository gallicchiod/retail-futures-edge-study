#!/usr/bin/env python
"""Verifica dei `1_raw.csv` di un asset portato: sono la base di tutto.

I raw della prima ricostruzione furono verificati a mano e poi cancellati; quelli
rigenerati entravano in feature, label e training senza che nessun controllo li
toccasse (il cancello `verify_mgc_vs_gold.py` guarda il confronto con gold, non
l'integrita' interna). Questo script chiude quel buco ed e' invocato dal driver.

Controlli, per ogni run — ognuno VINCOLANTE, non solo stampato:
  * struttura   — le colonne di gold + le 4 IBKR (bar_count, wap, contract, expiry)
  * copertura   — la finestra dura almeno quanto il riferimento gold (meno una
                  tolleranza) e arriva fino al taglio del run
  * unicita'    — nessun timestamp duplicato
  * continuita' — buchi oltre le 4 ore in giorni feriali (festivi CME a parte)
  * integrita'  — OHLC coerenti (high>=low, high>=open/close, prezzi positivi)
  * volume      — deve esistere davvero (sullo spot era 0,0000 esatto)
  * stitching   — i contratti si susseguono in blocchi, senza sovrapporsi
  * sorgente    — le barre coincidono con la serie cucita di riferimento
  * calendario  — la firma di sessione (giorni chiusi/parziali/pieni) e' omogenea
                  fra i mesi, OPPURE coincide con i regimi dichiarati in
                  `market_calendar` dell'overlay (un cambio di mercato dichiarato
                  con la sua data non e' un errore; uno non dichiarato si')

Esce != 0 se un solo controllo bloccante fallisce.

Uso:
    venv/bin/python scripts/verify_mgc_raw.py
    venv/bin/python scripts/verify_mgc_raw.py --train-id train_20251001_000000
    venv/bin/python scripts/verify_mgc_raw.py --asset btc
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "storage/runs"
IBKR_EXTRA = ("bar_count", "wap", "contract", "expiry")

# Copertura: il metro NON e' gold ma la coerenza interna dell'asset. Verificato il
# 2026-07-28: il run gold train_20250801 ha una finestra di 151 giorni contro i
# 119-122 di tutti gli altri dodici — l'anomalia e' li', non nell'asset portato, che
# a 120 giorni e' esattamente in linea col `fetch_days` della pipeline. Un mese
# molto piu' corto dei suoi fratelli e' invece troncato davvero.
MIN_SPAN_FRACTION = 0.80
# Scarto oltre il quale la differenza di finestra rispetto a gold viene DICHIARATA
# (non e' un errore: le due sorgenti hanno calendari diversi).
SPAN_VS_GOLD_TOLERANCE = 0.15
# Il raw deve arrivare al taglio del run. L'ultima barra puo' cadere prima del 1°
# del mese per il fine settimana o una festivita': tre giorni coprono entrambi.
MAX_END_LAG_DAYS = 3
# Buchi >4h in giorno feriale: qualche festivita' CME per finestra e' normale,
# una decina no.
MAX_WEEKDAY_GAPS = 12

FAIL: list[str] = []
WARN: list[str] = []


def _asset_paths(asset: str) -> tuple[Path, Path]:
    """(radice run, csv sorgente) dichiarati nell'overlay dell'asset."""
    cfg = ROOT / "config/assets" / f"{asset}.json"
    if not cfg.exists():
        raise SystemExit(f"❌ overlay asset inesistente: {cfg}")
    paths = json.loads(cfg.read_text()).get("paths") or {}
    rr, dc = paths.get("runs_root"), paths.get("data_csv")
    if not rr or not dc:
        raise SystemExit(f"❌ {cfg.name} non dichiara paths.runs_root / paths.data_csv")
    return ROOT / rr, ROOT / dc


def _cutoff(tid: str) -> pd.Timestamp:
    """Taglio del run: il primo del mese codificato nel train_id."""
    stamp = tid.split("_")[1]
    return pd.Timestamp(f"{stamp[:4]}-{stamp[4:6]}-01", tz="UTC")


def _gold_span_days(tid: str) -> int | None:
    p = GOLD / tid / "1_raw.csv"
    if not p.exists():
        return None
    t = pd.to_datetime(pd.read_csv(p, usecols=["timestamp"])["timestamp"],
                       utc=True, errors="coerce").dropna()
    return int((t.max() - t.min()).days) if len(t) else None


def check_run(run: Path, src: pd.Series | None, gold_cols: set[str] | None) -> dict:
    tid = run.name
    p = run / "1_raw.csv"
    if not p.exists():
        FAIL.append(f"{tid}: 1_raw.csv assente")
        return {"tid": tid, "assente": True}

    df = pd.read_csv(p, low_memory=False)
    cols = set(df.columns)

    if gold_cols is not None:
        missing = gold_cols - cols
        if missing:
            FAIL.append(f"{tid}: mancano {len(missing)} colonne di gold: {sorted(missing)[:5]}")
    missing_ibkr = [c for c in IBKR_EXTRA if c not in cols]
    if missing_ibkr:
        FAIL.append(f"{tid}: mancano colonne della sorgente {missing_ibkr}")

    ts_raw = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    bad_ts = int(ts_raw.isna().sum())
    if bad_ts:
        FAIL.append(f"{tid}: {bad_ts} timestamp illeggibili")
    order = ts_raw.dropna().sort_values()
    if order.empty:
        FAIL.append(f"{tid}: nessun timestamp valido")
        return {"tid": tid, "assente": True}
    df = df.loc[order.index].reset_index(drop=True)
    ts = order.reset_index(drop=True)

    dup = int(ts.duplicated().sum())
    if dup:
        FAIL.append(f"{tid}: {dup} timestamp duplicati")

    span_days = int((ts.iloc[-1] - ts.iloc[0]).days)
    end_lag = (_cutoff(tid) - ts.iloc[-1]).total_seconds() / 86400.0
    if end_lag > MAX_END_LAG_DAYS:
        FAIL.append(f"{tid}: ultima barra {ts.iloc[-1]}, {end_lag:.1f} giorni prima del "
                    f"taglio {_cutoff(tid).date()}: la finestra non arriva al run")

    gaps = ts.diff().dt.total_seconds() / 3600.0
    big = ts[gaps > 4]
    weekday_gaps = int(sum(1 for t in big if t.weekday() < 5))
    if weekday_gaps > MAX_WEEKDAY_GAPS:
        FAIL.append(f"{tid}: {weekday_gaps} buchi >4h in giorni feriali "
                    f"(massimo tollerato {MAX_WEEKDAY_GAPS}): serie discontinua")
    elif weekday_gaps:
        WARN.append(f"{tid}: {weekday_gaps} buchi >4h feriali (festivita' CME attese)")

    o, h, l, c = (pd.to_numeric(df[x], errors="coerce") for x in ("open", "high", "low", "close"))
    bad_ohlc = int(((h < l) | (h < o) | (h < c) | (l > o) | (l > c) | (c <= 0)).sum())
    if bad_ohlc:
        FAIL.append(f"{tid}: {bad_ohlc} barre con OHLC incoerente")

    vol = pd.to_numeric(df["volume"], errors="coerce")
    zero_vol = int((vol.fillna(0) == 0).sum())
    if zero_vol > 0.5 * len(df):
        FAIL.append(f"{tid}: volume nullo su {zero_vol}/{len(df)} barre — sul future non deve accadere")

    # stitching: ogni contratto deve occupare un blocco contiguo. Se gli intervalli
    # di due contratti si sovrappongono, la cucitura ha duplicato un periodo.
    ncontr = 0
    if "contract" in cols:
        spans = df.assign(_ts=ts).groupby("contract")["_ts"].agg(["min", "max"])
        ncontr = len(spans)
        spans = spans.sort_values("min")
        overlaps = [(spans.index[i], spans.index[i + 1])
                    for i in range(len(spans) - 1)
                    if spans["max"].iloc[i] >= spans["min"].iloc[i + 1]]
        if overlaps:
            FAIL.append(f"{tid}: contratti sovrapposti nella cucitura: {overlaps[:3]}")

    if src is not None:
        present = int(ts.isin(src.index).sum())
        if present < len(ts) * 0.99:
            FAIL.append(f"{tid}: solo {present}/{len(ts)} barre presenti nella serie cucita")
        else:
            ref = src.reindex(ts).to_numpy()
            got = c.to_numpy()
            both = ~(np.isnan(ref) | np.isnan(got))
            diff = float(np.max(np.abs(ref[both] - got[both]))) if both.any() else 0.0
            if diff > 1e-6:
                FAIL.append(f"{tid}: close diverso dalla sorgente (max {diff:.6f})")

    # ── PROFILO DI SESSIONE (2026-08-09) ──────────────────────────────────────
    # Quali giorni della settimana hanno barre, e con quante ore. Serve a vedere
    # un cambio di CALENDARIO del mercato, che nessun altro controllo qui intercetta:
    # colonne, copertura, duplicati, OHLC, volume, cuciture e sorgente passano tutti
    # anche quando il mercato cambia orario a meta' storia.
    # Trovato cosi' su btc il 2026-08-09: MBT non scambiava il sabato e riapriva la
    # domenica alle 22 UTC (calendario CME); dal 2026-06-06 scambia tutto il weekend.
    # Dodici mesi su un mercato a 5 giorni e due su un mercato a 7 non sono
    # confrontabili: ogni densita' per barra cambia denominatore, e su btc gli
    # ingressi nel weekend non sono bloccati (`bad_days_utc` vuoto).
    dow = ts.dt.dayofweek
    profilo = {}
    for g in range(7):
        m = dow == g
        profilo[g] = int(ts[m].dt.hour.nunique()) if bool(m.any()) else 0

    return {"tid": tid, "righe": len(df), "da": ts.iloc[0].date(), "a": ts.iloc[-1].date(),
            "gg": span_days, "dup": dup, "buchi": weekday_gaps, "vol0": zero_vol,
            "contr": ncontr, "gg_gold": _gold_span_days(tid), "profilo": profilo}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--asset", default="gold_mgc")
    ap.add_argument("--train-id", default=None, help="solo questo run (default: tutti)")
    args = ap.parse_args()

    runs_root, source = _asset_paths(args.asset)
    runs = sorted(runs_root.glob("train_*"))
    if args.train_id:
        runs = [r for r in runs if r.name == args.train_id]
    if not runs:
        print(f"❌ nessun run in {runs_root}" + (f" per {args.train_id}" if args.train_id else ""))
        return 1

    gold_cols = None
    gp = GOLD / "train_20251001_000000" / "1_raw.csv"
    if gp.exists():
        gold_cols = set(pd.read_csv(gp, nrows=1).columns)

    src = None
    if source.exists():
        s = pd.read_csv(source, usecols=["timestamp", "close"], low_memory=False)
        s["timestamp"] = pd.to_datetime(s["timestamp"], utc=True, errors="coerce")
        src = s.dropna(subset=["timestamp"]).set_index("timestamp")["close"]
        src = src[~src.index.duplicated(keep="first")]
        print(f"sorgente cucita: {len(src):,} barre ({src.index.min()} → {src.index.max()})\n")
    else:
        FAIL.append(f"sorgente cucita assente: {source}")

    print(f"{'run':16}{'righe':>9}{'inizio':>12}{'fine':>12}{'gg':>5}{'gg gold':>9}"
          f"{'dup':>5}{'buchi':>7}{'vol=0':>7}{'contr':>7}  esito")
    print("-" * 104)
    stats = []
    for run in runs:
        before = len(FAIL)
        r = check_run(run, src, gold_cols)
        r["_ok"] = len(FAIL) == before
        stats.append(r)
        if r.get("assente"):
            print(f"{r['tid'][:14]:16}{'ASSENTE':>9}{'':>58}  ❌")
            continue
        print(f"{r['tid'][:14]:16}{r['righe']:>9,}{str(r['da']):>12}{str(r['a']):>12}"
              f"{r['gg']:>5}{str(r['gg_gold'] or '—'):>9}{r['dup']:>5}{r['buchi']:>7}"
              f"{r['vol0']:>7}{r['contr']:>7}  {'✅' if r['_ok'] else '❌'}")

    print("-" * 104)

    # Copertura: si giudica sulla MEDIANA dei mesi dell'asset, non su gold. Un mese
    # molto piu' corto dei suoi fratelli e' troncato; una differenza rispetto a gold
    # e' un fatto delle due sorgenti, e va dichiarata, non bloccata.
    spans = sorted(r["gg"] for r in stats if not r.get("assente"))
    if spans:
        median = spans[len(spans) // 2]
        for r in stats:
            if r.get("assente"):
                continue
            if r["gg"] < median * MIN_SPAN_FRACTION:
                FAIL.append(f"{r['tid']}: finestra di {r['gg']} giorni contro la mediana "
                            f"di {median} dei mesi dell'asset: raw troncato")
            gs = r["gg_gold"]
            if gs and abs(r["gg"] - gs) / gs > SPAN_VS_GOLD_TOLERANCE:
                WARN.append(f"{r['tid']}: finestra {r['gg']}gg contro {gs}gg di gold "
                            f"({(r['gg']-gs)/gs*100:+.0f}%) — il riferimento allena su una "
                            f"quantita' di dati diversa per questo mese")
    # ── CANCELLO: il calendario del mercato deve essere lo stesso in tutti i mesi ──
    # 2026-08-09. Aggiunto dopo aver trovato su btc due mesi con un calendario
    # diverso dagli altri dodici: nessun controllo lo vedeva, perche' i dati sono
    # corretti in entrambi i periodi — e' il MERCATO ad essere cambiato (MBT ha
    # iniziato a scambiare nel weekend il 2026-06-06). Ma dodici mesi a 5 giorni e
    # due a 7 non sono confrontabili: la densita' per barra cambia denominatore, e
    # su btc `bad_days_utc` e' vuoto, quindi il sistema prenderebbe trade nei giorni
    # che nei mesi precedenti non esistevano.
    # Qui non si giudica quale calendario sia giusto: si pretende che sia lo STESSO,
    # e se cambia lo si dichiara invece di scoprirlo tre giri dopo.
    GIORNI = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")
    # La firma NON e' il numero esatto di ore: l'ora legale sposta di un'ora la
    # chiusura del venerdi e la riapertura della domenica, e confrontare le ore
    # esatte segnalerebbe il DST come se fosse un cambio di mercato (verificato:
    # falsi allarmi su tutti e due gli asset). Si confronta la CATEGORIA del
    # giorno — chiuso, parziale, pieno — che il DST non muove e che invece cambia
    # eccome quando il mercato apre un giorno che prima era chiuso.
    def categoria(ore: int) -> int:
        return 0 if ore == 0 else (1 if ore < 12 else 2)
    ETICHETTA = {0: "chiuso", 1: "parziale", 2: "pieno"}
    CAT = {"chiuso": 0, "parziale": 1, "pieno": 2}

    # 2026-08-09 (DELEGA §3.2): se l'overlay DICHIARA i regimi del calendario
    # (`market_calendar.regimes`, con le date del cambio), il metro non e' piu'
    # l'omogeneita' fra i mesi ma la COINCIDENZA con la dichiarazione: per ogni
    # run, la categoria osservata di ogni giorno deve stare fra il minimo e il
    # massimo dei regimi che la sua finestra interseca (l'intervallo serve ai
    # mesi a cavallo del cambio, dove le ore si accumulano su entrambe le
    # epoche). Un cambio NON dichiarato resta un errore duro esattamente come
    # prima: nessun regime lo prevede, la firma non coincide.
    overlay = json.loads((ROOT / "config/assets" / f"{args.asset}.json").read_text())
    regimes = ((overlay.get("market_calendar") or {}).get("regimes")) or None

    def _dow_in(lo: pd.Timestamp, hi: pd.Timestamp, g: int) -> bool:
        """Il giorno-della-settimana g occorre almeno una volta in [lo, hi]?"""
        if hi < lo:
            return False
        if (hi - lo).days >= 6:
            return True
        d = lo
        while d <= hi:
            if d.weekday() == g:
                return True
            d += pd.Timedelta(days=1)
        return False

    if regimes:
        print(f"  calendario dichiarato nell'overlay: {len(regimes)} regimi "
              f"({' · '.join(str(r.get('label')) for r in regimes)})")
        for r in stats:
            if r.get("assente") or "profilo" not in r:
                continue
            lo, hi = pd.Timestamp(r["da"]), pd.Timestamp(r["a"])
            for g in range(7):
                ammessi = []
                for reg in regimes:
                    r_lo = pd.Timestamp(reg["from"]) if reg.get("from") else pd.Timestamp.min
                    r_hi = pd.Timestamp(reg["until"]) if reg.get("until") else pd.Timestamp.max
                    if _dow_in(max(lo, r_lo), min(hi, r_hi), g):
                        ammessi.append(CAT[reg["dow"][g]])
                if not ammessi:
                    continue
                oss = categoria(r["profilo"][g])
                if not (min(ammessi) <= oss <= max(ammessi)):
                    FAIL.append(f"{r['tid']}: {GIORNI[g]} osservato "
                                f"'{ETICHETTA[oss]}' ma i regimi dichiarati per la "
                                f"finestra {r['da']}→{r['a']} ammettono "
                                f"{[ETICHETTA[a] for a in sorted(set(ammessi))]} — "
                                f"cambio di calendario NON dichiarato")
    else:
        profili = {}
        for r in stats:
            if r.get("assente") or "profilo" not in r:
                continue
            firma = tuple(categoria(r["profilo"][g]) for g in range(7))
            profili.setdefault(firma, []).append(r["tid"][6:12])
        if len(profili) > 1:
            maggioranza = max(profili, key=lambda k: len(profili[k]))
            print("  ❌ CALENDARIO DI MERCATO NON OMOGENEO fra i mesi (ore con dati per giorno):")
            for firma, mesi in sorted(profili.items(), key=lambda kv: -len(kv[1])):
                desc = " ".join(f"{GIORNI[g]}={ETICHETTA[firma[g]]}" for g in range(7))
                marca = "  ← maggioranza" if firma == maggioranza else ""
                print(f"       {len(mesi):>2} mesi: {desc}{marca}")
                if firma != maggioranza:
                    print(f"           mesi divergenti: {', '.join(mesi)}")
            FAIL.append("calendario di mercato non omogeneo fra i mesi e NESSUNA "
                        "dichiarazione `market_calendar` nell'overlay: o il mercato e' "
                        "cambiato e va dichiarato con la sua data, o i dati sono "
                        "sbagliati. Va deciso ed esplicitato PRIMA di etichettare e "
                        "allenare.")

    for w in WARN:
        print(f"  ⚠️  {w}")
    if FAIL:
        for f in FAIL:
            print(f"  ❌ {f}")
        print(f"\n  {len(FAIL)} problemi — 1_raw NON e' affidabile, non ricostruire sopra.")
        return 1
    print(f"  ✅ {len(runs)} run: 1_raw coerenti fra loro, con gold e con la sorgente cucita.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
