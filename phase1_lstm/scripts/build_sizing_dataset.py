"""
build_sizing_dataset.py — Builder SSOT del dataset per il net-GBM sizing (S1d).
================================================================================
Costruisce il dataset per-trade (81 feature NATIVE di pipeline + pnl_pct) joinando,
per ogni run canonico, `oos/trades.json` con il frame `oos/gold_data_oos_upto_now.csv`
al bar di entry. Nessuna feature ricostruita a mano: solo colonne native del frame
(fedeltà replay=live per costruzione — vedi docs/SIZING_STUDY_VERDICT.md).

Uso:
    venv/bin/python scripts/build_sizing_dataset.py              # build
    venv/bin/python scripts/build_sizing_dataset.py --validate   # build + validazione
                                                                 # walk-forward S1d su
                                                                 # tutti i train_id

Output: storage/research/gbm_dynamic/sizing_dataset_native.csv

Regole: fail-hard su qualsiasi run con artefatti mancanti o join incompleto
(niente fallback silenziosi). Deterministico (seed 42).
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from algorithm.sizing.gbm_net_sizing import (  # noqa: E402
    NATIVE_FEATURES, SCHEMES, fit_net_gbm, selfcal_multipliers,
)

RUNS_DIR = Path('storage/runs')  # default gold; sovrascrivibile con --runs-root
# L'output è PER ASSET. Era un unico file globale: con --runs-root di un asset
# non-gold lo sovrascriveva, e — peggio — un asset che non lo rigenerava ereditava
# in silenzio il net-GBM di gold (allenato su XAU/USD spot). Gold conserva il nome
# storico, quindi il suo percorso resta identico.
OUT_DIR = Path('storage/research/gbm_dynamic')
OUT_PATH = OUT_DIR / 'sizing_dataset_native.csv'


def out_path_for(runs_root: Path) -> Path:
    """Percorso del dataset di sizing per la radice run indicata.

    ``storage/runs`` (gold) -> ``sizing_dataset_native.csv`` (invariato).
    ``storage/runs_<asset>`` -> ``sizing_dataset_<asset>.csv``.
    """
    name = Path(runs_root).name
    if name == 'runs':
        return OUT_DIR / 'sizing_dataset_native.csv'
    if not name.startswith('runs_'):
        raise ValueError(f'radice run non riconosciuta: {runs_root}')
    return OUT_DIR / f'sizing_dataset_{name[len("runs_"):]}.csv'
RUN_RE = re.compile(r'^train_\d{8}_\d{6}$')
MIN_TRAIN_TRADES = 60

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
log = logging.getLogger('build_sizing_dataset')


def canonical_runs() -> list[Path]:
    """Run canonici ordinati (regex stretta, come gbm_confidence)."""
    runs = sorted(d for d in RUNS_DIR.iterdir() if d.is_dir() and RUN_RE.match(d.name))
    if not runs:
        raise FileNotFoundError(f'nessun run canonico in {RUNS_DIR}')
    return runs


def build_run_rows(run_dir: Path, is_latest: bool) -> pd.DataFrame:
    """Join trades del run con il frame OOS al bar di entry. Fail-hard su mismatch.

    Feature native assenti dal frame (schema di generazioni precedenti, es. Jul-Sep25
    senza meta_prob_*, Dec25 senza price_change): NaN esplicito, come nel dataset
    certificato dello studio (null-rate 1.0 sulle stesse colonne; il GBM le gestisce
    con median-fill). Sul run PIU' RECENTE — quello che il live usa — nessuna
    tolleranza: colonne mancanti = errore."""
    trades_path = run_dir / 'oos' / 'trades.json'
    # Il frame ANNOTATO (.zip) e' l'unico che porta le colonne lstm_* — il .csv
    # grezzo non le ha mai avute per gli asset della catena, e leggendolo si
    # ottenevano 27 feature a NaN, cioe' un net-GBM cieco proprio sulle variabili
    # che contano. Il .csv resta il fallback per lo schema storico di gold.
    zip_path = run_dir / 'oos' / 'gold_data_oos_upto_now.zip'
    csv_path = run_dir / 'oos' / 'gold_data_oos_upto_now.csv'
    frame_path = zip_path if zip_path.exists() else csv_path
    if not trades_path.exists():
        # Il MESE LIVE non ha ancora un certificato: non e' un run rotto, e' il
        # mese in corso. Si riconosce perche' non ha nemmeno il frame OOS. Un run
        # che il frame ce l'ha ma non ha i trade e' invece un guasto vero.
        if not zip_path.exists() and not csv_path.exists():
            log.warning('%s: mese live (nessun certificato, nessun frame) — '
                        'escluso dal dataset di sizing', run_dir.name)
            return pd.DataFrame()
        raise FileNotFoundError(
            f'{run_dir.name}: ha il frame OOS ma manca {trades_path.name}')
    if not frame_path.exists():
        raise FileNotFoundError(
            f'{run_dir.name}: manca il frame OOS (ne .zip annotato ne .csv)')
    with open(trades_path) as fh:
        trades = json.load(fh)
    if isinstance(trades, dict):          # schema {"trades": [...]} (writer --simulate)
        trades = trades.get('trades', [])
    if not trades:
        log.warning('%s: 0 trade, skip', run_dir.name)
        return pd.DataFrame()
    tr = pd.DataFrame(trades)
    tr['entry_time'] = pd.to_datetime(tr.entry_time)

    frame = pd.read_csv(frame_path, parse_dates=['timestamp'],
                        compression='zip' if frame_path.suffix == '.zip' else None)
    if frame.timestamp.dt.tz is not None:
        frame['timestamp'] = frame.timestamp.dt.tz_localize(None)
    missing_cols = [c for c in NATIVE_FEATURES if c not in frame.columns]
    if missing_cols:
        if is_latest:
            raise ValueError(f'{run_dir.name} (run corrente): feature native mancanti '
                             f'nel frame: {missing_cols}')
        log.warning('%s: %d feature assenti dal frame (schema storico) -> NaN: %s',
                    run_dir.name, len(missing_cols), missing_cols)
    fj = frame.set_index('timestamp')

    unmatched = ~tr.entry_time.isin(fj.index)
    if unmatched.any():
        raise ValueError(f'{run_dir.name}: {int(unmatched.sum())}/{len(tr)} entry_time '
                         f'senza bar nel frame')
    rows = (fj.loc[tr.entry_time].reindex(columns=NATIVE_FEATURES)
            .reset_index(drop=True))
    # Nome del campo P&L: gold storico usa `pnl_pct`, la catena `pnl_pct_net`.
    # Assente entrambi = errore duro (mai un default silenzioso sul bersaglio).
    _pnl_col = next((c for c in ('pnl_pct_net', 'pnl_pct') if c in tr.columns), None)
    if _pnl_col is None:
        raise ValueError(f'{run_dir.name}: i trade non hanno ne pnl_pct_net ne '
                         f'pnl_pct — impossibile costruire il bersaglio del sizing')
    rows['pnl'] = tr[_pnl_col].values
    rows['mo'] = tr.oos_month.values if 'oos_month' in tr else tr.entry_time.dt.strftime('%Y-%m')
    rows['entry_time'] = tr.entry_time.values
    rows['train_id'] = run_dir.name
    return rows


def build() -> pd.DataFrame:
    """Costruisce e salva il dataset completo da tutti i run canonici."""
    parts = []
    runs = canonical_runs()
    for run_dir in runs:
        rows = build_run_rows(run_dir, is_latest=(run_dir == runs[-1]))
        if len(rows):
            log.info('%s: %d trade, net %+.3f', run_dir.name, len(rows), rows.pnl.sum())
            parts.append(rows)
    ds = pd.concat(parts, ignore_index=True)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_PATH.with_suffix('.tmp')
    ds.to_csv(tmp, index=False)
    tmp.rename(OUT_PATH)
    log.info('dataset: %d trade, %d mesi, net %+.3f -> %s',
             len(ds), ds.mo.nunique(), ds.pnl.sum(), OUT_PATH)
    return ds


def validate(ds: pd.DataFrame, scheme: str = 'med', warmup: int = 25,
             quant: float | None = 0.5) -> None:
    """Validazione walk-forward S1d su TUTTI i train_id: per il mese M il GBM è
    fit solo sui trade < M; mapping auto-calibrante entro il mese. Stampa la
    tabella per-mese e le metriche aggregate."""
    months = sorted(ds.mo.unique())
    rows = []
    for m in months:
        past, cur = ds[ds.mo < m], ds[ds.mo == m]
        if len(past) < MIN_TRAIN_TRADES or not len(cur):
            rows.append(dict(mo=m, n=len(cur), equal=cur.pnl.sum(), sized=np.nan,
                             gain=np.nan, drift=np.nan, note='warmup (no sizing)'))
            continue
        model = fit_net_gbm(past, NATIVE_FEATURES)
        cur_sorted = cur.sort_values('entry_time')
        preds = model.predict_net(cur_sorted)
        w = selfcal_multipliers(preds, scheme=scheme, warmup=warmup, quant=quant)
        p = cur_sorted.pnl.values
        sized = float((w * p / w.mean()).sum())
        rows.append(dict(mo=m, n=len(cur), equal=float(p.sum()), sized=sized,
                         gain=sized - float(p.sum()), drift=float(w.mean()), note=''))
    tab = pd.DataFrame(rows).set_index('mo')
    print('\n== Validazione S1d walk-forward su tutti i train_id '
          f'(scheme={scheme}, warmup={warmup}, quant={quant}) ==')
    print(tab.round(3).to_string())
    # Anche il riferimento di validazione è per asset: col nome unico,
    # `--asset <A> --validate` sovrascriveva la tabella congelata di gold.
    ref = OUT_PATH.with_name(
        OUT_PATH.name.replace('sizing_dataset_', 'sizing_validation_reference_')
        if OUT_PATH.name != 'sizing_dataset_native.csv'
        else 'sizing_validation_reference.csv')
    tab.to_csv(ref)
    log.info('riferimento validazione congelato -> %s', ref)
    scored = tab.dropna(subset=['gain'])
    print(f"\nTOT: equal {scored.equal.sum():+.2f} -> sized {scored.sized.sum():+.2f} "
          f"| gain {scored.gain.sum():+.2f} | mesi gain+ {(scored.gain > 0).sum()}"
          f"/{len(scored)} | worst gain {scored.gain.min():+.2f} "
          f"| drift medio {scored.drift.mean():.3f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--asset', default=None,
                    help="asset di cui costruire il dataset (alternativo a "
                         "--runs-root); l'output è per asset.")
    ap.add_argument('--runs-root', default=None,
                    help="radice dei run (default storage/runs). Obbligatoria per "
                         "gli asset non-gold, es. storage/runs_gold_mgc.")
    ap.add_argument('--validate', action='store_true',
                    help='dopo il build, esegue la validazione walk-forward S1d')
    ap.add_argument('--scheme', default='med', choices=sorted(SCHEMES))
    ap.add_argument('--warmup', type=int, default=25)
    ap.add_argument('--quant', type=float, default=0.5,
                    help='passo quantizzazione moltiplicatore (0 = continuo)')
    args = ap.parse_args()
    global RUNS_DIR, OUT_PATH
    if getattr(args, 'asset', None) and getattr(args, 'runs_root', None):
        raise SystemExit('--asset e --runs-root sono alternativi')
    if getattr(args, 'asset', None):
        from algorithm.assets.asset_config import load_asset_config
        acfg = load_asset_config(args.asset)
        RUNS_DIR = Path((acfg.get('paths') or {}).get('runs_root') or 'storage/runs')
    elif getattr(args, 'runs_root', None):
        RUNS_DIR = Path(args.runs_root)
    if not RUNS_DIR.exists():
        raise FileNotFoundError(f'radice run inesistente: {RUNS_DIR}')
    OUT_PATH = out_path_for(RUNS_DIR)
    log.info('radice run: %s -> dataset: %s', RUNS_DIR, OUT_PATH)
    ds = build()
    if args.validate:
        validate(ds, scheme=args.scheme, warmup=args.warmup,
                 quant=args.quant or None)


if __name__ == '__main__':
    main()
