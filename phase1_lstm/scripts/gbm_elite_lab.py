#!/usr/bin/env python
"""Laboratorio GBM sulla macchina di produzione (delega 2026-08-02).

Motore di valutazione per TUTTE le varianti della delega. Poggia su
`gbm_elite_harness.ProdHarness`, che riproduce i certificati bit per bit
(12/12 mesi) — il cancello §5.1 «baseline e leva dallo STESSO valutatore» è
soddisfatto per costruzione: ogni ramo di ogni confronto passa di qui.

Il GBM di regime è ri-allenato walk-forward DENTRO la variante
(`interleaved` per costruzione: il mese *i* si allena sul ledger della catena
dei mesi < *i* della variante stessa), quindi cambiare una leva di uscita
ri-allena coerentemente il modello che la guida.

Politiche di uscita supportate (`exit_spec`):
    None                                    nessuna uscita graduata
    {"kind":"tiers","tiers":[(q,K),…]}      scaglioni (incumbent: 0,30:3 · 0,55:4)
    {"kind":"linear","q_lo","q_hi","k_lo","k_hi"}   K continuo in p (§3.1)
    {"kind":"veto","q":q}                   salta i segnali sotto la soglia (§2.3)
    {"kind":"trail","tiers":[(q,mult),…]}   trailing condizionato (§3.3)
    {"kind":"sl","tiers":[(q,mult),…]}      stop condizionato (§2.2)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

MIN_PRIOR_MONTHS = 3
MIN_PREV_P = 30


# --------------------------------------------------- feature di catena (§3.8)
CHAIN_FEATURES = ["pos_in_month", "bars_since_prev_signal",
                  "score_minus_roll_thr", "roll_blocked_frac_50",
                  "signal_rank_in_month"]


def add_chain_features(h, keep: float, w: int) -> None:
    """Annota sui frame lo STATO DELLA CATENA al momento di ogni segnale (§3.8).

    Il GBM di regime vede solo il mercato. Queste cinque colonne sono ciò che il
    sistema sa di sé: dove sta la soglia rolling rispetto al punteggio, quanti
    candidati recenti sono stati scartati, quanto tempo è passato dal segnale
    precedente, e a che punto del mese siamo. Tutte causali per costruzione —
    ogni valore usa solo segnali già passati.

    Idempotente: se le colonne ci sono già, non ricalcola.
    """
    if all(c in h.frames[h.months[0]].columns for c in CHAIN_FEATURES):
        return
    for i, m in enumerate(h.months):
        stream = list(h.seed_scores(m))  # seed per mese (2026-08-14, cfr. eval_variant)
        df = h.frames[m]
        sig_mask = pd.to_numeric(df["signal"], errors="coerce").fillna(0) != 0
        idx = df.index[sig_mask.to_numpy()]
        ts = pd.to_datetime(df.loc[idx, "timestamp"])
        t0, t1 = ts.min(), ts.max()
        span = max((t1 - t0).total_seconds(), 1.0)
        scores = pd.to_numeric(df.loc[idx, "lstm_score"], errors="coerce").to_numpy()

        pos_in_month, dist_thr, blocked_frac, since_prev, rank = [], [], [], [], []
        recent_blocked: list[int] = []
        prev_bar = None
        for k, (bar, s) in enumerate(zip(idx, scores)):
            thr = (float(np.quantile(np.asarray(stream[-w:]), 1.0 - keep))
                   if len(stream) >= w and 0.0 < keep < 1.0 else np.nan)
            dist_thr.append(float(s) - thr if thr == thr else np.nan)
            recent_blocked.append(0 if (thr != thr or s >= thr) else 1)
            blocked_frac.append(float(np.mean(recent_blocked[-50:])))
            stream.append(float(s))
            pos_in_month.append((ts.iloc[k] - t0).total_seconds() / span)
            since_prev.append(np.nan if prev_bar is None else float(bar - prev_bar))
            prev_bar = bar
            rank.append(float(k))
        for col, vals in (("pos_in_month", pos_in_month),
                          ("bars_since_prev_signal", since_prev),
                          ("score_minus_roll_thr", dist_thr),
                          ("roll_blocked_frac_50", blocked_frac),
                          ("signal_rank_in_month", rank)):
            df[col] = np.nan
            df.loc[idx, col] = vals


# ----------------------------------------------------------------- modello
def train_regime_gbm(h, months_prior, ledger, order, seeds, target="topdecile",
                     side_filter=None):
    """5 modelli LightGBM sul ledger della CATENA dei mesi precedenti.

    Ricetta SSOT di `freeze_x3_state` (LGB_PARAMS, MKT_ORDER, target top-decile
    per mese). `target` e `side_filter` sono le leve pre-registrate della delega
    (§3.4 bersaglio diverso, §3.2 un GBM per lato).
    """
    import lightgbm as lgb
    from freeze_x3_state import _trade_features, LGB_PARAMS

    feat_list = [c for c in order if c not in ("hour", "dow", "side_num")]
    parts = []
    for pm in months_prior:
        f = _trade_features(h.frames[pm], ledger[pm], features=feat_list)
        f["month"] = pm
        if target in ("mfe_mae", "best_k"):
            f["_aux"] = [_aux_target(h, pm, t, target) for t in ledger[pm]]
        parts.append(f)
    tr = pd.concat(parts, ignore_index=True)
    if side_filter is not None:
        tr = tr[tr.side_num == int(side_filter)].reset_index(drop=True)
        if len(tr) < 100:
            return None
    if target == "topdecile":
        q90 = tr.groupby("month").pnl.transform(lambda s: s.quantile(0.9))
        y = (tr.pnl >= q90).astype(int).to_numpy()
    elif target == "positive":
        y = (tr.pnl > 0).astype(int).to_numpy()
    elif target in ("mfe_mae", "best_k"):
        q = tr.groupby("month")._aux.transform(lambda s: s.quantile(0.9))
        y = (tr._aux >= q).astype(int).to_numpy()
    else:
        raise ValueError(f"target sconosciuto: {target}")
    if y.sum() < 20 or y.sum() == len(y):
        return None
    X = tr[order].astype(float)
    return [lgb.LGBMClassifier(random_state=sd, **LGB_PARAMS).fit(X, y)
            for sd in seeds]


def _aux_target(h, month, trade, kind):
    """Bersagli alternativi (§3.4), letti dal frame del mese."""
    df = h.frames[month]
    eb, xb = int(trade["entry_bar"]), int(trade["exit_bar"])
    if xb <= eb:
        return 0.0
    seg = df.iloc[eb:xb + 1]
    ep = float(trade["entry_price"])
    long = str(trade.get("side", "")).upper() in ("BUY", "LONG")
    hi = pd.to_numeric(seg["high"], errors="coerce").max()
    lo = pd.to_numeric(seg["low"], errors="coerce").min()
    mfe = (hi - ep) if long else (ep - lo)
    mae = (ep - lo) if long else (hi - ep)
    if kind == "mfe_mae":
        return float(mfe / mae) if mae > 1e-9 else float(mfe / 1e-9)
    return float(xb - eb)


def score_signals(models, sig, order):
    from freeze_x3_state import build_signal_matrix
    Xs = build_signal_matrix(sig, order)
    return np.mean([m.predict_proba(Xs)[:, 1] for m in models], axis=0)


# ----------------------------------------------------------------- uscita
def _thr(prev_p, q):
    return float(np.quantile(np.asarray(prev_p, dtype=float), q))


def apply_exit(sig_kept, pv, prev_p, spec, rng=None):
    """Applica la politica di uscita. Ritorna (sig_kept, drop_mask).

    `drop_mask` serve solo al veto (§2.3): i segnali scartati non entrano
    nel replay. Per tutte le altre politiche è None.
    """
    if spec is None or not len(sig_kept) or prev_p is None:
        return sig_kept, None
    kind = spec["kind"]
    out = sig_kept.copy()

    if kind == "veto":
        thr = _thr(prev_p, spec["q"])
        hit = pv <= thr
        if rng is not None:
            hit = _randomize(hit, rng)
        return out.loc[~hit].copy(), hit

    if kind == "tiers":
        tso = np.full(len(out), np.nan)
        for q, k in sorted(spec["tiers"], key=lambda t: t[0]):
            hit = (pv <= _thr(prev_p, q)) & np.isnan(tso)
            if rng is not None:
                hit = _randomize(hit, rng) & np.isnan(tso)
            tso[hit] = float(k)
        out["time_stop_override"] = tso
        return out, None

    if kind == "linear":
        q_lo, q_hi = spec["q_lo"], spec["q_hi"]
        k_lo, k_hi = float(spec["k_lo"]), float(spec["k_hi"])
        t_lo, t_hi = _thr(prev_p, q_lo), _thr(prev_p, q_hi)
        tso = np.full(len(out), np.nan)
        inside = pv <= t_hi
        if t_hi > t_lo:
            frac = np.clip((pv - t_lo) / (t_hi - t_lo), 0.0, 1.0)
        else:
            frac = np.zeros(len(pv))
        tso[inside] = np.round(k_lo + frac[inside] * (k_hi - k_lo))
        out["time_stop_override"] = tso
        return out, None

    if kind in ("trail", "sl"):
        col = "trail_atr_override" if kind == "trail" else "sl_atr_override"
        vals = np.full(len(out), np.nan)
        for q, mult in sorted(spec["tiers"], key=lambda t: t[0]):
            hit = (pv <= _thr(prev_p, q)) & np.isnan(vals)
            vals[hit] = float(mult)
        out[col] = vals
        return out, None

    if kind in ("trail_high", "sl_high"):
        # Il complemento: i segnali SOPRA la soglia — quelli che l'uscita
        # graduata lascia correre col motore pieno. È lo spazio che il vecchio
        # verdetto §2.2 non poteva toccare: con K=3 e min_duration_bars=5 la
        # gamba a p bassa esce prima che lo stop sia armato, quindi condizionare
        # lo stop sui deboli è un no-op per costruzione.
        col = "trail_atr_override" if kind == "trail_high" else "sl_atr_override"
        vals = np.full(len(out), np.nan)
        vals[pv >= _thr(prev_p, spec["q"])] = float(spec["mult"])
        out[col] = vals
        return out, None

    if kind == "compound":
        drop = None
        for part in spec["parts"]:
            out, d = apply_exit(out, pv, prev_p, part, rng)
            if d is not None:
                drop = d
                pv = pv[~d]
        return out, drop

    raise ValueError(f"exit_spec sconosciuto: {kind}")


def _randomize(hit, rng):
    """NULL di assegnazione: stessa frazione colpita, bersagli casuali."""
    n = int(hit.sum())
    new = np.zeros(len(hit), dtype=bool)
    if n:
        new[rng.choice(len(hit), size=n, replace=False)] = True
    return new


# ----------------------------------------------------------------- catena
def eval_variant(h, keep=0.6, w=75, exit_spec=None, x3_mode="wf",
                 order=None, seeds=None, target="topdecile", per_side=False,
                 null_seed=None, selector=None, return_ledger=False,
                 chain_features=False, hour_ban=None, override_fn=None):
    """Valuta una variante completa della catena sulla macchina di produzione.

    Args:
        keep, w: gate P-ROLL (keep<=0 → nessuna selezione).
        exit_spec: politica di uscita (vedi modulo). None = sola selezione.
        x3_mode: 'wf' (ri-allenato dentro la variante) o 'frozen' (artefatti).
        selector: {'kind':'gbm','keep':f} o {'kind':'gbm_and_roll','keep':f}
                  — il GBM al posto della/insieme alla soglia (§2.1).
        null_seed: se non None, i bersagli dell'uscita sono casuali (null di
                   assegnazione, §5.3) a parità di frazione toccata.
        override_fn: hook S4 (2026-08-14, prereg REGIME §4-ter punto 2):
                   chiamata UNA volta per mese in ordine cronologico coi
                   segnali sopravvissuti alla selezione; ritorna ndarray
                   float len(sig_kept) da scrivere in `time_stop_override`
                   (NaN = config). Vive FUORI dal guard dei p-value: non
                   richiede GBM né exit_spec. Le chiusure stateful vanno
                   ri-istanziate a ogni chiamata di eval_variant.
    """
    from freeze_x3_state import MKT_ORDER, SEEDS
    order = list(order or MKT_ORDER)
    seeds = list(seeds or SEEDS)
    if chain_features:
        add_chain_features(h, keep, w)
        order = order + [c for c in CHAIN_FEATURES if c not in order]

    ledger: dict[str, list[dict]] = {}
    p_maps: dict[str, dict[str, float]] = {}
    needs_p = exit_spec is not None or selector is not None or hour_ban

    for i, m in enumerate(h.months):
        # Seed P-ROLL PER MESE (2026-08-14): la catena ricostruita ricongela
        # `proll_state.json` per run (stadio 7); lo stream continuo era la
        # semantica della catena vecchia (ancora 2/13 sull'attuale).
        stream = list(h.seed_scores(m))
        # §3.6 — gate orario ADATTIVO: le ore col p medio più basso del mese
        # precedente vengono vietate in questo. Il divieto agisce PRIMA della
        # selezione, come quello ereditato, così anche il flusso rolling del
        # P-ROLL vede solo i sopravvissuti strutturali. Si può solo STRINGERE:
        # le nove ore già vietate non sono nell'universo annotato, quindi
        # riaprirle richiederebbe un'altra annotazione.
        ban: set[int] = set()
        if hour_ban and i:
            pm_prev = h.months[i - 1]
            if p_maps.get(pm_prev):
                by_h: dict[int, list[float]] = {}
                for k, v in p_maps[pm_prev].items():
                    by_h.setdefault(int(k[11:13]), []).append(v)
                ranked = sorted(by_h, key=lambda hh: float(np.mean(by_h[hh])))
                ban = set(ranked[:int(hour_ban["n"])])
        sig_kept = h.select(m, keep, w, stream, ban)

        pv, prev_p = None, None
        if needs_p and len(sig_kept):
            if x3_mode == "frozen":
                pmap, thr_raw = h.x3_frozen_p(m)
                keys = sig_kept["timestamp"].dt.strftime("%Y-%m-%d %H:%M")
                if all(k in pmap for k in keys):
                    pv = np.asarray([pmap[k] for k in keys], dtype=float)
                    p_maps[m] = dict(zip(keys, pv))
            else:
                prior = [pm for pm in h.months[:i] if ledger.get(pm)]
                if len(prior) >= MIN_PRIOR_MONTHS:
                    if per_side:
                        pv = np.full(len(sig_kept), np.nan)
                        sg = pd.to_numeric(sig_kept["signal"],
                                           errors="coerce").fillna(0).astype(int)
                        for sd_num in (0, 1):
                            mask = ((sg == 1).astype(int) == sd_num).to_numpy()
                            if not mask.any():
                                continue
                            mods = train_regime_gbm(h, prior, ledger, order,
                                                    seeds, target,
                                                    side_filter=sd_num)
                            if mods is None:
                                continue
                            pv[mask] = score_signals(mods, sig_kept[mask], order)
                        if np.isnan(pv).all():
                            pv = None
                    else:
                        mods = train_regime_gbm(h, prior, ledger, order, seeds,
                                                target)
                        pv = (score_signals(mods, sig_kept, order)
                              if mods is not None else None)
                    if pv is not None:
                        keys = sig_kept["timestamp"].dt.strftime("%Y-%m-%d %H:%M")
                        p_maps[m] = dict(zip(keys, [float(x) for x in pv]))

            # soglie causali: i p dei TRADE del mese precedente
            pm_prev = h.months[i - 1] if i else None
            if pm_prev and pm_prev in p_maps and ledger.get(pm_prev):
                pf = h.frames[pm_prev]
                got = []
                for t in ledger[pm_prev]:
                    key = pd.Timestamp(
                        pf.at[int(t["signal_bar"]), "timestamp"]
                    ).strftime("%Y-%m-%d %H:%M")
                    if key in p_maps[pm_prev]:
                        got.append(p_maps[pm_prev][key])
                if len(got) >= MIN_PREV_P:
                    prev_p = got

        # selettore GBM al posto / a fianco della soglia rolling (§2.1)
        if selector is not None and pv is not None and len(sig_kept):
            frac = float(selector["keep"])
            n_keep = max(1, int(round(frac * len(sig_kept))))
            idx = np.argsort(-pv)[:n_keep]
            mask = np.zeros(len(sig_kept), dtype=bool)
            mask[idx] = True
            sig_kept = sig_kept.loc[mask].copy()
            pv = pv[mask]

        if pv is not None and prev_p is not None:
            rng = (np.random.default_rng(null_seed * 100003 + int(m))
                   if null_seed is not None else None)
            sig_kept, _ = apply_exit(sig_kept, pv, prev_p, exit_spec, rng)

        if override_fn is not None and len(sig_kept):
            tso = np.asarray(override_fn(sig_kept), dtype=np.float64)
            if tso.shape != (len(sig_kept),):
                raise RuntimeError(f"{m}: override_fn ha ritornato shape "
                                   f"{tso.shape}, attesi ({len(sig_kept)},)")
            sig_kept = sig_kept.copy()
            sig_kept["time_stop_override"] = tso

        ledger[m] = h.replay(m, sig_kept)

    from gbm_elite_harness import summarize
    res = summarize(ledger)
    if return_ledger:
        res["ledger"] = ledger
        res["p_maps"] = p_maps
    return res


def fmt(tag, r, months=12):
    return (f"{tag:44} {r['total']:+9.4f} · {r['pos']:2}/{months} · "
            f"{r['worst']:+8.4f} · {r['n_trades']:5} trade")
