#!/usr/bin/env python
"""Runner S4 v1 — uscita modulata dal regime (firma trailing), SOLO struttura.

Specifica CONGELATA: ``docs/PREREG_REGIME_DIREZIONE_20260811.md`` §4-ter
punto 6 (2026-08-13) + soglie di verdetto §4.4. Questo file: 2026-08-13.

Esperimento dichiarato (unico, v1):
    time-stop condizionato al quantile della firma trailing RELATIVA AL LATO
    del segnale — contro-regime → K breve dalla griglia {3, 4, 5}; pro-regime
    → baseline (time_stop del config, 360). Soglie firma per quantile
    {q33, q50}; firma con H=240 barre e finestra K=5 giorni (dalla griglia
    §2, MAI fuori griglia). Baseline: catena certificata SOLA SELEZIONE
    (stesso valutatore: ``gbm_elite_lab.eval_variant`` con ``exit_spec=None``
    su ProdHarness — lezione della baseline sbagliata del 2026-08-02).

Null di ricerca (pattern VALIDO, §6-ter di docs/AUDIT_SWEEP_POLICY_20260812.md):
    a ogni giro si permuta la firma fra i segnali del mese e si RIESEGUE
    l'intera selezione della variante sulla griglia completa (mai testare solo
    la vincente); 20 semi. Nota sul pattern ``m7_gbm_elite_campaign.py:179-185``
    («K permutati fra i bersagli»): con celle a K singolo la permutazione della
    firma permuta già i bersagli e la permutazione dei K fra loro è degenere
    (tutti uguali) — se la griglia acquisisse mai celle multi-K, i K vanno
    permutati esplicitamente fra i bersagli come nel pattern citato.

Verdetto (§4.4, congelato): PASS solo se TUTTE e quattro:
    delta ≥ +5,0 sui 13 mesi ∧ delta > p95 del massimo-di-procedura sotto
    null ∧ mese peggiore non peggiorato di oltre 1,0 ∧ IC95 block-bootstrap
    mensile (1000 resample, seed 42) esclude lo 0.
    Scritto in ``storage/research/regime_s4/<asset>/verdict.json``.

STATO DI QUESTA BUILD: struttura + dry-run + sblocco ESPLICITO. Senza flag
il runner stampa «esecuzione reale non abilitata in questa build» ed esce 2;
l'esecuzione reale richiede ENTRAMBI ``--enable-real`` e ``--reason "<testo>"``
(provenienza dell'abilitazione — reason, data, commit hash e trigger prereg
finiscono in ``verdict.json``). Il dry-run verifica le dipendenze e stampa il
piano SENZA calcolare nulla; esce 0 quando il rapporto è completo (la
prontezza è dichiarata nel rapporto stesso, riga «PRONTO»).

CANCELLO-0 (AUDIT §6-ter, terzo pattern — «mai misurare varianti con un
harness che non ha prima riprodotto l'invariante»): la PRIMA valutazione
(baseline sola-selezione) viene confrontata coi certificati correnti
(``storage/runs_<asset>/train_*/oos/trades.json``): n_trade ESATTO per mese +
totale entro eps 1e-9. Il confronto è read-only e sui soli n/totali — le
POSTPROC_KEYS (``catastrophe_*``) sono per definizione fuori dal confronto
replay-nudo-vs-certificato (§6-ter, chiavi degli stadi 12-13 che il replay
non produce; le ombre sizing non esistono più nei certificati). Mismatch →
STOP, exit 1, NESSUN candidato misurato.

Decisioni implementative DICHIARATE (dentro i vincoli della specifica):
  * firma relativa al lato: ``rel = firma_trail_buy`` per i BUY,
    ``rel = −firma_trail_sell`` per i SELL (rel > 0 = pro-regime,
    rel < 0 = contro-regime; convenzione della deriva firmata di
    ``build_regime_signature.py``).
  * soglia causale del quantile q: quantile dei ``rel`` dei segnali del MESE
    PRECEDENTE (pattern della soglia q30 X3 in ``eval_chain``), minimo 30
    valori (pattern MIN_PREV_P); sotto il minimo (o primo mese) nessun
    override (baseline) — la specifica non fissava la popolazione del
    quantile: questa è la scelta walk-forward più aderente al pattern di
    catena esistente.
  * segnali con firma NaN (finestra vuota / eventi non maturi): trattati
    pro-regime (nessun override) — mai un default silenzioso su K.
  * selezione interna della procedura (identica su osservato e su ogni giro
    del null): cella ammissibile se ``total > baseline.total`` e
    ``worst ≥ baseline.worst − 1,0``; vincitore = massimo ``total``; nessuna
    cella ammissibile → la procedura consegna la baseline.
  * regola del bordo (§2): K vincente a bordo griglia {3,5} → allarme
    dichiarato nel verdetto (la griglia q ha 2 punti: la regola del bordo
    non vi è applicabile, deviazione documentata).
  * la firma entra nei frame con merge ESATTO su timestamp e ``lag_bars=0``:
    AMMESSO perché la sorgente è già causale di suo (lag H integrato in
    ``build_regime_signature.py``, self-test bit-identico obbligatorio in
    modalità ``--from-oos-frames``).

MIGRAZIONE A PRODHARNESS (2026-08-14, roadmap passo 5 — «select una volta,
replay delle varianti»): il valutatore è ``gbm_elite_lab.eval_variant`` su
``gbm_elite_harness.ProdHarness`` (ancorato bit-identico ai certificati,
13/13, seed P-ROLL per-mese — commit 1b87d530). Il ``VariantHarness`` non è
ancorato (AUDIT §6-ter) e la sua cache in ``policy_sweep/<asset>/
unfiltered_frames`` è della catena RITIRATA (12/13 pickle del 30/07): non si
usa più qui. La leva S4 entra da ``eval_variant(override_fn=...)`` — fuori
dal guard dei p-value, perché S4 gira a sola selezione senza GBM.

Uso (mai ``python3`` nudo)::

    venv/bin/python scripts/s4_regime_exit_experiment.py --asset btc --dry-run
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
# ROOT in sys.path PRIMA di ogni import `algorithm.*`: senza, il percorso
# reale muore di ModuleNotFoundError mentre il dry-run (che non importa
# algorithm) passa — stessa trappola del sizing-fix del 13/08. Non "pulire".
for _p in (str(ROOT), str(ROOT / 'scripts')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# ── costanti CONGELATE (prereg §4-ter punto 6 + §4.4 — non toccare) ────────
H_BARS = 240                    # orizzonte firma (griglia §2)
K_WINDOW_DAYS = 5               # finestra trailing firma (griglia §2)
K_SHORT_GRID: tuple[int, ...] = (3, 4, 5)     # K breve contro-regime
Q_GRID: tuple[float, ...] = (0.33, 0.50)      # quantili soglia firma
N_NULL_SEEDS = 20               # giri del null di ricerca
MIN_PREV_SIG = 30               # minimo segnali del mese prima per la soglia
PASS_MIN_DELTA = 5.0            # §4.4: delta ≥ +5,0 sui 13 mesi
WORST_TOLERANCE = 1.0           # §4.4: peggiore non peggiorato oltre 1,0
BOOTSTRAP_N = 1000              # §5 audit: block-bootstrap mensile
BOOTSTRAP_SEED = 42
EXPECTED_MONTHS: tuple[str, ...] = (
    '202507', '202508', '202509', '202510', '202511', '202512',
    '202601', '202602', '202603', '202604', '202605', '202606', '202607')

# stima dichiarata del costo di un replay mensile (esperienza campagne
# 2026-08: eval_chain ~2-6 s/mese frame in RAM) — SOLO per la stima dry-run.
EST_SEC_PER_MONTH = (2.0, 6.0)

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
log = logging.getLogger('s4_regime_exit')

KFn = Callable[[pd.DataFrame, object, object], np.ndarray]


# ───────────────────────────────────────────────────────────────────────────
# percorsi
# ───────────────────────────────────────────────────────────────────────────

def runs_root(asset: str) -> Path:
    """Radice dei run dell'asset (asset in catena)."""
    return ROOT / f'storage/runs_{asset}'


def signature_dir(asset: str) -> Path:
    """Directory canonica delle firme (output di build_regime_signature)."""
    return ROOT / 'storage/research/regime_signature' / asset


def harness_cache(asset: str) -> Path:
    """Cache frames del ProdHarness (annotata col config vero del run).

    Va costruita/aggiornata da ``gbm_elite_harness.py --anchor --no-reuse``:
    il cancello-0 di questo runner smaschera comunque una cache stantia
    (baseline ≠ certificati), ma l'annotazione non si fa qui dentro.
    """
    return ROOT / 'storage/research/gbm_elite' / asset / 'frames'


def out_dir(asset: str) -> Path:
    """Directory dei risultati S4."""
    return ROOT / 'storage/research/regime_s4' / asset


def signature_path(asset: str, train_id: str) -> Path:
    """File firma sorgente-OOS atteso per un run (prereg §4-ter punto 4)."""
    return signature_dir(asset) / (
        f'firma_trail_oos_{train_id}_h{H_BARS}_k{K_WINDOW_DAYS}d.csv')


def chain_runs(asset: str) -> list[Path]:
    """Run con frame OOS presente — stesso criterio del VariantHarness."""
    root = runs_root(asset)
    if not root.is_dir():
        raise FileNotFoundError(f'radice run assente: {root}')
    return sorted(
        d for d in root.glob('train_*')
        if ((d / 'oos' / 'gold_data_oos_upto_now.csv').exists()
            or (d / 'oos' / 'gold_data_oos_upto_now.zip').exists()))


def atomic_write_json(payload: dict, path: Path) -> None:
    """Scrittura atomica tmp → fsync → rename (pattern del progetto)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f'.tmp.{os.getpid()}')
    try:
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f'scrittura fallita {path}: {exc}') from exc


# ───────────────────────────────────────────────────────────────────────────
# k_fn — la variante S4 (contratto eval_chain: §4-ter punto 2)
# ───────────────────────────────────────────────────────────────────────────

def make_k_fn(q: float, k_short: int, null_seed: int | None = None) -> KFn:
    """Costruisce la ``k_fn`` per una cella (q, K breve) della griglia.

    Contratto (chain_variant_eval.eval_chain, §4-ter punto 2): chiamata una
    volta per mese, in ordine cronologico, con i segnali sopravvissuti alla
    selezione; ritorna un ndarray float len(sig_kept) — NaN = time_stop del
    config (baseline 360), valore = override in barre.

    Logica S4 (§4-ter punto 6): rel = firma relativa al lato; soglia = quantile
    ``q`` dei rel del mese precedente (≥ MIN_PREV_SIG valori, altrimenti
    nessun override); ``rel <= soglia`` → contro-regime → K breve. NaN →
    pro-regime (nessun override).

    Null di ricerca: con ``null_seed`` la firma viene permutata fra i segnali
    del mese (rng deterministico per seme+mese, pattern
    ``x3_null_seed * 100003 + int(m)``). La permutazione preserva il multiset
    → la soglia causale del mese successivo è identica per costruzione.

    La chiusura è STATEFUL sul mese precedente: istanziare una k_fn NUOVA per
    ogni chiamata a ``eval_chain`` (mai riusarla fra due valutazioni).
    """
    state: dict[str, np.ndarray | None] = {'prev': None}

    def k_fn(sig_kept: pd.DataFrame, pvals: object, thr: object) -> np.ndarray:
        del pvals, thr  # contratto §4-ter: presenti solo se X3 attivo — S4 non li usa
        for c in ('firma_trail_buy', 'firma_trail_sell', 'signal'):
            if c not in sig_kept.columns:
                raise RuntimeError(
                    f'colonna {c} assente dai segnali: add_bar_features non '
                    f'eseguita prima di eval_chain')
        side = pd.to_numeric(sig_kept['signal'], errors='coerce') \
            .to_numpy(dtype=np.float64)
        fb = pd.to_numeric(sig_kept['firma_trail_buy'], errors='coerce') \
            .to_numpy(dtype=np.float64)
        fs = pd.to_numeric(sig_kept['firma_trail_sell'], errors='coerce') \
            .to_numpy(dtype=np.float64)
        # rel > 0 = pro-regime, rel < 0 = contro-regime (deriva firmata)
        rel = np.where(side > 0, fb, -fs)
        if null_seed is not None:
            month = pd.Timestamp(sig_kept['timestamp'].iloc[0]).strftime('%Y%m')
            rng = np.random.default_rng(null_seed * 100003 + int(month))
            rel = rng.permutation(rel)
        tso = np.full(rel.shape, np.nan, dtype=np.float64)
        prev = state['prev']
        if prev is not None and len(prev) >= MIN_PREV_SIG:
            thr_f = float(np.quantile(prev, q))
            with np.errstate(invalid='ignore'):
                tso[rel <= thr_f] = float(k_short)   # NaN → False → baseline
        state['prev'] = rel[~np.isnan(rel)]
        return tso

    return k_fn


# ───────────────────────────────────────────────────────────────────────────
# procedura di selezione (identica su osservato e su ogni giro del null)
# ───────────────────────────────────────────────────────────────────────────

def select_best(cells: dict[tuple[float, int], dict],
                baseline: dict) -> tuple[tuple[float, int] | None, dict | None]:
    """La regola di selezione della procedura (una sola, dichiarata sopra).

    Ammissibile: ``total > baseline.total`` ∧ ``worst ≥ baseline.worst − 1,0``.
    Vincitore: massimo ``total`` fra le ammissibili; nessuna → ``(None, None)``
    (la procedura consegna la baseline).
    """
    best_key, best = None, None
    for key, v in cells.items():
        admissible = (v['total'] > baseline['total']
                      and v['worst'] >= baseline['worst'] - WORST_TOLERANCE)
        if admissible and (best is None or v['total'] > best['total']):
            best_key, best = key, v
    return best_key, best


def block_bootstrap_ci(deltas: list[float], n: int = BOOTSTRAP_N,
                       seed: int = BOOTSTRAP_SEED) -> tuple[float, float]:
    """IC95 block-bootstrap del delta totale (blocco = mese, §4.3(b)).

    Ricampiona i 13 delta mensili con reinserimento (blocco mensile),
    ``n`` resample, seed fisso; ritorna (q2.5%, q97.5%) della somma.
    """
    arr = np.asarray(deltas, dtype=np.float64)
    if not len(arr):
        raise ValueError('nessun delta mensile per il bootstrap')
    rng = np.random.default_rng(seed)
    sums = arr[rng.integers(0, len(arr), size=(n, len(arr)))].sum(axis=1)
    return float(np.quantile(sums, 0.025)), float(np.quantile(sums, 0.975))


def _strip(v: dict) -> dict:
    """Riduce un risultato di eval_chain al riassunto (senza i ledger)."""
    return {'by_month': v['by_month'], 'total': v['total'],
            'pos': v['pos'], 'worst': v['worst']}


# ───────────────────────────────────────────────────────────────────────────
# esperimento reale — implementato ma NON abilitato in questa build
# ───────────────────────────────────────────────────────────────────────────

def load_signature_features(asset: str, runs: list[Path]) -> pd.DataFrame:
    """Concatena le firme sorgente-OOS dei run, affettate al mese OOS.

    L'affettamento a [inizio mese, mese dopo) evita timestamp duplicati fra
    run contigui (i frame *upto_now* possono estendersi oltre il mese) e
    coincide con l'affettamento dei frames nel harness. Firma assente per un
    run = errore duro (nessun fallback: va generata con
    ``build_regime_signature.py --from-oos-frames``).
    """
    scripts_dir = str(ROOT / 'scripts')
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from sweep_atr_params_mgc import month_window

    parts: list[pd.DataFrame] = []
    for run in runs:
        p = signature_path(asset, run.name)
        if not p.is_file():
            raise FileNotFoundError(
                f'firma sorgente-OOS assente: {p} — generarla con '
                f'build_regime_signature.py --from-oos-frames')
        df = pd.read_csv(p, usecols=['timestamp', 'firma_trail_buy',
                                     'firma_trail_sell'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True) \
            .dt.tz_localize(None)
        start, end = month_window(run.name)
        df = df[(df['timestamp'] >= pd.Timestamp(start))
                & (df['timestamp'] < pd.Timestamp(end))]
        parts.append(df)
    feats = pd.concat(parts, ignore_index=True)
    if feats['timestamp'].duplicated().any():
        raise RuntimeError('timestamp duplicati fra le firme dei run: '
                           'sorgenti sovrapposte oltre il mese')
    return feats


def add_bar_features(h, feats: pd.DataFrame, lag_bars: int,
                     cols: list[str]) -> dict[str, float]:
    """Porta su ProdHarness del merge ESATTO di ``chain_variant_eval`` (§4-ter
    punto 3): chiavi naive-UTC, duplicati = errore duro, niente ffill, shift
    POSIZIONALE dichiarato della sorgente (0 ammesso SOLO per sorgente già
    causale — è il caso della firma). Ritorna la copertura per mese.
    """
    if lag_bars < 0:
        raise ValueError(f'lag_bars deve essere >= 0, ricevuto {lag_bars}')
    src = feats[['timestamp'] + list(cols)].copy()
    src['timestamp'] = pd.to_datetime(src['timestamp'])
    if getattr(src['timestamp'].dt, 'tz', None) is not None:
        src['timestamp'] = src['timestamp'].dt.tz_convert('UTC') \
            .dt.tz_localize(None)
    if src['timestamp'].duplicated().any():
        raise ValueError('timestamp duplicati nella sorgente: merge esatto '
                         'impossibile (niente fallback)')
    src = src.sort_values('timestamp', kind='mergesort').reset_index(drop=True)
    for c in cols:
        src[c] = pd.to_numeric(src[c], errors='coerce').shift(lag_bars)
    indexed = src.set_index('timestamp')
    copertura: dict[str, float] = {}
    for m, df in h.frames.items():
        keys = pd.to_datetime(df['timestamp'])
        if getattr(keys.dt, 'tz', None) is not None:
            keys = keys.dt.tz_convert('UTC').dt.tz_localize(None)
        for c in cols:
            df[c] = keys.map(indexed[c]).to_numpy()
        copertura[m] = round(float(pd.notna(df[cols[0]]).mean()), 4)
        log.info('  %s: firma agganciata lag=%d — copertura %.1f%%',
                 m, lag_bars, copertura[m] * 100)
    return copertura


def read_chain_keep_w(runs: list[Path]) -> tuple[float, int]:
    """keep/W della catena dai config dei run — DEVONO essere uniformi.

    Nessun parametro scelto a mano (regola 9): si leggono i valori adottati
    dal cancello (stadio 6 fase 4); run discordi = errore duro.
    """
    seen: set[tuple[float, int]] = set()
    for run in runs:
        cfg = json.loads((run / 'config' / 'global_config.json').read_text())
        ef = cfg.get('edge_filters') or {}
        seen.add((float(ef.get('score_roll_keep_frac') or 0.0),
                  int(ef.get('score_roll_w') or 0)))
    if len(seen) != 1:
        raise RuntimeError(f'keep/W non uniformi fra i run: {sorted(seen)}')
    keep, w = next(iter(seen))
    if not (0.0 < keep < 1.0) or w <= 0:
        raise RuntimeError(f'keep/W della catena non validi: {keep}/{w}')
    return keep, w


EPS_GATE0 = 1e-9


def gate0_baseline_matches_certificates(asset: str, baseline: dict) -> None:
    """CANCELLO 0 (AUDIT §6-ter): la baseline riproduce i certificati?

    Confronto per mese: n_trade ESATTO + somma dei pnl entro ``EPS_GATE0``.
    Le POSTPROC_KEYS (catastrophe_*) non entrano per costruzione: si
    confrontano solo conteggi e somme. Sui certificati la catena di lettura
    è quella del preflight (pnl_pct_sized → pnl_pct_net → pnl_pct); sul
    ledger del harness ``pnl_pct_net`` → ``pnl_pct``. Mismatch →
    RuntimeError PRIMA di misurare qualunque candidato: mai misurare
    varianti con un harness che non ha prima riprodotto l'invariante.
    """
    problems: list[str] = []
    for r in chain_runs(asset):
        m = r.name[6:12]
        cert = json.loads((r / 'oos' / 'trades.json').read_text())
        tr = cert.get('trades', cert) if isinstance(cert, dict) else cert
        n_cert = len(tr)
        tot_cert = sum(float(t.get('pnl_pct_sized',
                       t.get('pnl_pct_net', t.get('pnl_pct', 0.0))))
                       for t in tr)
        led = baseline['ledger'][m]
        n_base = len(led)
        tot_base = sum(float(t.get('pnl_pct_net', t.get('pnl_pct', 0.0)))
                       for t in led)
        if n_base != n_cert or abs(tot_base - tot_cert) > EPS_GATE0:
            problems.append(f'{m}: n {n_base} vs {n_cert} · '
                            f'Δtot {tot_base - tot_cert:+.3e}')
    if problems:
        raise RuntimeError(
            'CANCELLO 0 FALLITO — la baseline del harness non riproduce i '
            'certificati correnti: ' + '; '.join(problems)
            + ' — nessun candidato misurato (AUDIT §6-ter).')
    log.info('CANCELLO 0 ✅ baseline ≡ certificati su %d mesi '
             '(n esatto, Δtot ≤ %.0e)', len(chain_runs(asset)), EPS_GATE0)


def run_experiment(asset: str, provenance: dict | None = None) -> dict:
    """L'esperimento S4 v1 completo (§4-ter punto 6), su ProdHarness.

    Sequenza: harness ancorato (cache riusata) → firma nei frames (merge
    esatto, lag 0, sorgente già causale) → baseline sola selezione ≡
    certificati (cancello-0) → griglia 6 celle via ``override_fn`` →
    selezione → null di ricerca 20 semi (griglia COMPLETA per seme) →
    verdetto §4.4 → ``verdict.json`` atomico.
    """
    scripts_dir = str(ROOT / 'scripts')
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from gbm_elite_harness import _install_asset, ProdHarness
    from gbm_elite_lab import eval_variant
    _install_asset(asset)

    runs = chain_runs(asset)
    months = [r.name[6:12] for r in runs]
    if tuple(months) != EXPECTED_MONTHS:
        raise RuntimeError(
            f'mesi del harness {months} ≠ dataset congelato §4.1 '
            f'{list(EXPECTED_MONTHS)} — denominatore del verdetto non valido')
    missing_cache = [r.name for r in runs
                     if not (harness_cache(asset) / f'{r.name}.pkl').exists()]
    if missing_cache:
        raise RuntimeError(
            f'cache ProdHarness assente per {missing_cache}: costruirla e '
            f'ancorarla con gbm_elite_harness.py --asset {asset} --anchor '
            f'--no-reuse PRIMA di questo runner')

    keep, w = read_chain_keep_w(runs)
    h = ProdHarness(asset, reuse=True)
    if (h.keep_prod, h.w_prod) != (keep, w):
        raise RuntimeError(f'keep/W del harness ({h.keep_prod}/{h.w_prod}) ≠ '
                           f'config dei run ({keep}/{w})')
    feats = load_signature_features(asset, runs)
    copertura = add_bar_features(h, feats, lag_bars=0,
                                 cols=['firma_trail_buy', 'firma_trail_sell'])
    log.info('firma agganciata ai frames (lag_bars=0, sorgente già causale '
             'con lag H=%d)', H_BARS)

    baseline = eval_variant(h, keep=keep, w=w, exit_spec=None,
                            return_ledger=True)
    log.info('baseline sola selezione: %+0.4f · %d/%d · %+0.4f',
             baseline['total'], baseline['pos'], len(h.months),
             baseline['worst'])
    gate0_baseline_matches_certificates(asset, baseline)

    def full_grid(null_seed: int | None) -> dict[tuple[float, int], dict]:
        out: dict[tuple[float, int], dict] = {}
        for q in Q_GRID:
            for k in K_SHORT_GRID:
                k_fn = make_k_fn(q, k, null_seed=null_seed)
                v = eval_variant(h, keep=keep, w=w, exit_spec=None,
                                 override_fn=lambda sig, _f=k_fn:
                                 _f(sig, None, None))
                out[(q, k)] = _strip(v)
        return out

    cells = full_grid(null_seed=None)
    best_key, best = select_best(cells, baseline)
    observed_delta = (best['total'] - baseline['total']) if best else 0.0

    delivered: list[float] = []
    for s in range(1, N_NULL_SEEDS + 1):
        _, nb = select_best(full_grid(null_seed=s), baseline)
        d = (nb['total'] - baseline['total']) if nb else 0.0
        delivered.append(d)
        log.info('null seme %d: la procedura consegna delta %+0.4f', s, d)
    p95 = float(np.quantile(np.asarray(delivered), 0.95))

    verdict: dict = {
        'asset': asset,
        'generated_utc': datetime.now(timezone.utc).isoformat(),
        'abilitazione': provenance,
        'prereg': 'docs/PREREG_REGIME_DIREZIONE_20260811.md §4-ter punto 6 + §4.4',
        'grid': {'k_short': list(K_SHORT_GRID), 'q': list(Q_GRID),
                 'h_bars': H_BARS, 'k_window_days': K_WINDOW_DAYS},
        'chain': {'keep': keep, 'w': w, 'months': list(EXPECTED_MONTHS)},
        'baseline': _strip(baseline),
        'cells': {f'q{q}_k{k}': v for (q, k), v in cells.items()},
        'null_ricerca': {'seeds': N_NULL_SEEDS, 'delivered_delta': delivered,
                         'p95_delta': round(p95, 4)},
    }
    if best is None:
        verdict.update({'winner': None, 'verdict': 'KILL',
                        'reason': 'nessuna cella ammissibile batte la baseline'})
    else:
        q_win, k_win = best_key
        deltas = [best['by_month'][m] - baseline['by_month'][m]
                  for m in EXPECTED_MONTHS]
        ci_lo, ci_hi = block_bootstrap_ci(deltas)
        criteria = {
            'delta_ge_5': observed_delta >= PASS_MIN_DELTA,
            'beats_null_p95': observed_delta > p95,
            'worst_ok': best['worst'] >= baseline['worst'] - WORST_TOLERANCE,
            'ci95_excludes_zero': ci_lo > 0.0,
        }
        verdict.update({
            'winner': {'q': q_win, 'k_short': k_win, **best,
                       'delta': round(observed_delta, 4)},
            'bootstrap': {'n': BOOTSTRAP_N, 'seed': BOOTSTRAP_SEED,
                          'ci95': [round(ci_lo, 4), round(ci_hi, 4)]},
            'criteria': criteria,
            'border_warning': k_win in (min(K_SHORT_GRID), max(K_SHORT_GRID)),
            'verdict': 'PASS' if all(criteria.values()) else 'KILL',
        })
    atomic_write_json(verdict, out_dir(asset) / 'verdict.json')
    log.info('verdetto %s scritto in %s', verdict['verdict'],
             out_dir(asset) / 'verdict.json')
    return verdict


# ───────────────────────────────────────────────────────────────────────────
# dry-run — piano + verifica dipendenze, nessun calcolo
# ───────────────────────────────────────────────────────────────────────────

def dry_run(asset: str) -> int:
    """Stampa il piano congelato e verifica le dipendenze SENZA calcolare.

    Exit 0 = rapporto completo (la prontezza è nella riga «PRONTO»); exit 1
    solo su errore strutturale (radice run assente). Nessuna scrittura.
    """
    print('═' * 72)
    print(f'S4 v1 — DRY-RUN ({asset}) — prereg §4-ter punto 6, verdetto §4.4')
    print('═' * 72)

    n_cells = len(Q_GRID) * len(K_SHORT_GRID)
    n_evals = 1 + n_cells + N_NULL_SEEDS * n_cells
    n_month_replays = n_evals * len(EXPECTED_MONTHS)
    lo = n_month_replays * EST_SEC_PER_MONTH[0] / 60
    hi = n_month_replays * EST_SEC_PER_MONTH[1] / 60

    print(f'''
PIANO (congelato — nessun parametro a mano):
  firma:      H={H_BARS} barre, finestra K={K_WINDOW_DAYS} giorni, sorgente-OOS
              (build_regime_signature.py --from-oos-frames, self-test forzato)
  griglia:    K breve {list(K_SHORT_GRID)} × soglia quantile {list(Q_GRID)} = {n_cells} celle
  regola:     rel = firma relativa al lato; rel ≤ q(mese precedente, ≥{MIN_PREV_SIG} val.)
              → contro-regime → time_stop_override = K breve; altrimenti/NaN
              → baseline (time_stop config 360)
  baseline:   catena SOLA SELEZIONE, stesso valutatore (eval_variant su
              ProdHarness ancorato, exit_spec=None)
  cancello-0: la baseline DEVE riprodurre i certificati correnti (n_trade
              esatto per mese, somma pnl entro 1e-9, POSTPROC escluse) —
              mismatch = STOP prima di qualunque candidato (AUDIT §6-ter)
  null:       RICERCA COMPLETA per seme (firma permutata fra i segnali del
              mese, griglia intera ri-selezionata) × {N_NULL_SEEDS} semi
  verdetto:   delta ≥ +{PASS_MIN_DELTA:.1f}/13 ∧ > p95 del massimo-di-procedura ∧
              peggiore non peggiorato oltre {WORST_TOLERANCE:.1f} ∧ IC95 block-bootstrap
              (n={BOOTSTRAP_N}, seed={BOOTSTRAP_SEED}) esclude 0
  output:     {out_dir(asset).relative_to(ROOT)}/verdict.json (scrittura atomica)

VALUTAZIONI: 1 baseline + {n_cells} osservate + {N_NULL_SEEDS}×{n_cells} null = {n_evals} eval_chain
             = {n_month_replays} replay mensili
STIMA COSTO: ~{lo:.0f}-{hi:.0f} min (assunzione dichiarata: {EST_SEC_PER_MONTH[0]:.0f}-{EST_SEC_PER_MONTH[1]:.0f} s/replay mensile,
             frames in RAM da cache)''')

    print('\nDIPENDENZE:')
    ok_all = True
    try:
        runs = chain_runs(asset)
    except FileNotFoundError as exc:
        print(f'  ✗ {exc}')
        return 1
    months = [r.name[6:12] for r in runs]
    months_ok = tuple(months) == EXPECTED_MONTHS
    ok_all &= months_ok
    print(f'  {"✓" if months_ok else "✗"} frame OOS: {len(runs)} run '
          f'({months[0]}→{months[-1]})' + ('' if months_ok else
          f' — ATTESI {list(EXPECTED_MONTHS)}: denominatore §4.1 non valido'))

    cache_missing = [r.name for r in runs
                     if not (harness_cache(asset) / f'{r.name}.pkl').exists()]
    cache_ok = not cache_missing
    ok_all &= cache_ok
    print(f'  {"✓" if cache_ok else "✗"} cache ProdHarness '
          f'({harness_cache(asset).relative_to(ROOT)}): '
          + ('tutti i pickle presenti' if cache_ok else
             f'assenti {cache_missing} — costruirla con gbm_elite_harness.py '
             f'--asset {asset} --anchor --no-reuse'))

    sig_missing = [r.name for r in runs
                   if not signature_path(asset, r.name).is_file()]
    sig_ok = not sig_missing
    ok_all &= sig_ok
    print(f'  {"✓" if sig_ok else "✗"} firma sorgente-OOS '
          f'({signature_dir(asset).relative_to(ROOT)}, H={H_BARS} K={K_WINDOW_DAYS}d): '
          + ('13/13 presenti' if sig_ok else
             f'{len(runs) - len(sig_missing)}/{len(runs)} presenti — generare con '
             f'build_regime_signature.py --asset {asset} --all-runs --from-oos-frames'))

    try:
        keep, w = read_chain_keep_w(runs)
        print(f'  ✓ keep/W uniformi dai config dei run: {keep}/{w} '
              f'(adottati dal cancello, stadio 6 fase 4)')
    except (RuntimeError, OSError, json.JSONDecodeError) as exc:
        ok_all = False
        print(f'  ✗ keep/W: {exc}')

    print('\n' + '─' * 72)
    print(f'PRONTO PER L\'ESECUZIONE REALE: {"SÌ" if ok_all else "NO"}'
          + ('' if ok_all else ' — dipendenze mancanti elencate sopra'))
    print('(esecuzione reale comunque NON abilitata in questa build: '
          'trigger = verdetto del run unico chiuso, prereg §5)')
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI. Solo ``--dry-run`` è abilitato in questa build."""
    parser = argparse.ArgumentParser(
        description='Runner S4 v1 — uscita modulata dal regime '
                    '(prereg docs/PREREG_REGIME_DIREZIONE_20260811.md §4-ter)',
        epilog='Esempio: venv/bin/python scripts/s4_regime_exit_experiment.py '
               '--asset btc --dry-run')
    parser.add_argument('--asset', required=True,
                        help='asset in catena (btc, gold_mgc)')
    parser.add_argument('--dry-run', action='store_true',
                        help='piano + verifica dipendenze, nessun calcolo')
    parser.add_argument('--enable-real', action='store_true',
                        help='abilita l\'esecuzione reale; richiede --reason')
    parser.add_argument('--reason', default=None,
                        help='motivo scritto dell\'abilitazione (obbligatorio '
                             'con --enable-real; finisce in verdict.json)')
    args = parser.parse_args(argv)

    if args.dry_run:
        return dry_run(args.asset)
    if not (args.enable_real and args.reason):
        print('esecuzione reale non abilitata: servono ENTRAMBI '
              '--enable-real e --reason "<testo>" (oppure --dry-run)',
              file=sys.stderr)
        return 2
    import subprocess
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    provenance = {
        'reason': args.reason,
        'enabled_utc': datetime.now(timezone.utc).isoformat(),
        'commit': commit,
        'trigger_prereg': 'verdetto run unico chiuso 2026-08-13 '
                          '(docs/VERDETTO_RUN_UNICO_20260813.md) — prereg §5',
    }
    log.info('esecuzione reale ABILITATA: %s (commit %s)',
             args.reason, commit[:8])
    v = run_experiment(args.asset, provenance=provenance)
    return 0 if v.get('verdict') in ('PASS', 'KILL') else 1


if __name__ == '__main__':
    sys.exit(main())
