"""
freeze_orchestrator_thresholds.py — Congela i gate FIX F come artefatto per-run.
================================================================================
PERCHÉ (2026-07-15): FIX F ricalcolava i gate orchestrator come quantile q della
popolazione di prob del frame corrente ("OOS-self") → il valore dipende
dall'ESTENSIONE del frame: il live (dati fino a t) e il replay EOD (giornata
intera) ottenevano soglie diverse → trade BUY borderline su bar diversi
(parity 11/16 il 15/7). La soglia diventa un ARTEFATTO FROZEN per-run:

    storage/runs/<tid>/calibration/orchestrator_thresholds.json

- Run STORICI: valore calcolato sul frame OOS completo salvato = esattamente ciò
  che la certificazione ha usato → i replay restano bit-identici al certificato.
- Run del mese LIVE: congelato al momento del freeze (provenienza documentata);
  da lì live e sim leggono lo stesso valore → parità per costruzione.
- Mesi FUTURI: generare l'artefatto alla promozione del run (questo script).

Uso (la radice e' OBBLIGATORIA — i train_id sono omonimi fra i namespace):
    venv/bin/python scripts/freeze_orchestrator_thresholds.py --runs-root storage/runs_btc
    venv/bin/python scripts/freeze_orchestrator_thresholds.py --runs-root storage/runs \
        --train-id train_YYYYMM01_000000                      # gold spot, un run solo

Deterministico; fail-hard su frame/config mancanti. Non tocca i run senza
`oos_calibrated_thresholds.enabled` nel loro config (FIX F era no-op lì).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from algorithm.policy.unified_edge_policy import (  # noqa: E402
    compute_side_thresholds, select_side_event_probs,
)

RUNS_DIR = Path('storage/runs')
RUN_RE = re.compile(r'^train_\d{8}_\d{6}$')
ARTIFACT = 'calibration/orchestrator_thresholds.json'

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
log = logging.getLogger('freeze_thresholds')


def _is_event_probs(run_dir: Path):
    """Popolazione di bootstrap dagli eventi IS, quando il frame OOS non ha ancora le prob.

    Serve a rompere la circolarita': il frame OOS acquisisce `lstm_buy_prob` /
    `lstm_sell_prob` solo dopo un passaggio del simulatore, ma il simulatore rifiuta
    di partire senza l'artefatto delle soglie. Si parte quindi dagli eventi IS
    (`4_lstm_events_thresholded.csv`, prodotto da gold_train per ogni run), si esegue
    l'OOS, e POI si ricongela sul frame OOS vero: l'artefatto definitivo ha sempre
    provenienza OOS, come su gold.

    Assente = errore duro: nessun fallback silenzioso.
    """
    ev_path = run_dir / '4_lstm_events_thresholded.csv'
    if not ev_path.exists():
        raise FileNotFoundError(
            f'{run_dir.name}: il frame OOS non ha le colonne di probabilita e manca '
            f'anche {ev_path.name} per il bootstrap — impossibile calibrare')
    ev = pd.read_csv(ev_path)
    missing = [c for c in ('lstm_buy_prob', 'lstm_sell_prob') if c not in ev.columns]
    if missing:
        raise ValueError(f'{run_dir.name}: {ev_path.name} non ha {missing}')
    bp = pd.to_numeric(ev['lstm_buy_prob'], errors='coerce')
    sp = pd.to_numeric(ev['lstm_sell_prob'], errors='coerce')
    buy_side = bp > sp
    return bp[buy_side & bp.notna()], sp[(~buy_side) & sp.notna()]


def _ensemble_cfg_for(runs_root: Path) -> dict | None:
    """Overlay `ensemble` dell'asset la cui paths.runs_root è questa radice.

    La CLI resta invariata (--runs-root): l'asset si risolve per corrispondenza
    dichiarata, mai per default — un overlay sbagliato qui significherebbe
    soglie di un altro asset (famiglia omonimia train_id, 13/08).
    """
    target = Path(runs_root).resolve()
    for p in sorted((Path('config') / 'assets').glob('*.json')):
        try:
            cfg = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        rr = (cfg.get('paths') or {}).get('runs_root')
        if rr and Path(rr).resolve() == target:
            return cfg.get('ensemble')
    return None


def _ensemble_is_probs(run_dir: Path, ens: dict):
    """Popolazione di bootstrap ENSEMBLE (design E5 22-23/08).

    Riga = unione degli eventi IS dei K seed; probabilità = MEDIA dei K sulla
    stessa riga. Con K seed identici collassa alla popolazione del singolo
    (collaudo [42×5] ≡ def). Assenze o colonne mancanti = errore duro.
    """
    seeds = ens.get('seeds') or []
    tpl = ens.get('preds_parquet')
    tpl_ev = ens.get('events_csv')
    if len(seeds) < 2 or not tpl or not tpl_ev:
        raise ValueError(f'{run_dir.name}: blocco ensemble incompleto '
                         f'(seeds={seeds}, preds_parquet={tpl!r}, '
                         f'events_csv={tpl_ev!r})')
    per_seed, eventi = [], []
    for s in seeds:
        pq = Path(tpl.format(tid=run_dir.name, S=s))
        ev = Path(tpl_ev.format(tid=run_dir.name, S=s))
        for f in (pq, ev):
            if not f.exists():
                raise FileNotFoundError(f'{run_dir.name}: artefatto ensemble '
                                        f'assente: {f}')
        d = pd.read_parquet(pq, columns=['timestamp', 'lstm_buy_prob',
                                         'lstm_sell_prob'])
        missing = [c for c in ('lstm_buy_prob', 'lstm_sell_prob')
                   if c not in d.columns]
        if missing:
            raise ValueError(f'{run_dir.name}: {pq.name} senza {missing}')
        per_seed.append(d.set_index('timestamp'))
        # La popolazione SSOT e' il file eventi POST-soglia scritto dal run del
        # seed (il flag is_event del frame e' PRE-soglia: +392 righe, collaudo
        # 23/08) — l'unione dei file veri, mai un filtro re-inventato.
        eventi.append(set(pd.read_csv(ev, usecols=['timestamp'])['timestamp']))
    unione = sorted(set().union(*eventi))
    if not unione:
        raise ValueError(f'{run_dir.name}: nessun evento IS nell\'unione dei seed')
    bp = pd.concat([pd.to_numeric(d['lstm_buy_prob'], errors='coerce')
                    .reindex(unione) for d in per_seed], axis=1).mean(axis=1)
    sp = pd.concat([pd.to_numeric(d['lstm_sell_prob'], errors='coerce')
                    .reindex(unione) for d in per_seed], axis=1).mean(axis=1)
    buy_side = bp > sp
    return bp[buy_side & bp.notna()], sp[(~buy_side) & sp.notna()]


def _stored_probs_are_from_current_model(run_dir: Path) -> bool:
    """Guard L10 lato calibrazione: le prob del frame vengono dal modello di QUESTO run?

    `gold_live` scrive un sidecar con lo sha256 del modello che ha prodotto le prob
    memorizzate e si rifiuta di riusarle dopo un retrain (`_stored_detection_probs_usable`).
    La calibrazione leggeva invece il frame senza controllare nulla: dopo un retrain il
    frame conserva le prob del modello PRECEDENTE finche' il simulatore non lo riscrive,
    e le soglie finivano calibrate su una distribuzione che non appartiene al run
    (MGC 2026-07-28: 5 mesi su 12 congelati cosi', non riproducibili).

    Stessa semantica di gold_live, per non alterare i replay certificati:
      sidecar assente  -> artefatto legacy, ci si fida (True)
      sidecar presente -> vale solo se lo sha256 coincide col modello del run
    """
    fp_path = run_dir / 'oos' / 'gold_data_oos_upto_now.fingerprint.json'
    model_path = run_dir / 'model' / 'lstm_model.keras'
    if not fp_path.exists() or not model_path.exists():
        return True
    try:
        stored = (json.loads(fp_path.read_text()) or {}).get('model_fingerprint')
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f'{run_dir.name}: sidecar fingerprint illeggibile: {exc}') from exc
    if not stored:
        return True
    h = hashlib.sha256()
    with model_path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    current = h.hexdigest()
    if stored != current:
        log.warning('%s: le prob nel frame OOS vengono da un ALTRO modello '
                    '(%s… != %s…) — non calibro su quelle', run_dir.name,
                    stored[:12], current[:12])
        return False
    return True


def freeze_run(run_dir: Path, force: bool = False) -> dict | None:
    """Calcola e salva l'artefatto soglie per un run. Ritorna il payload o None (no-op)."""
    cfg_path = run_dir / 'config' / 'global_config.json'
    if not cfg_path.exists():
        raise FileNotFoundError(f'{run_dir.name}: manca {cfg_path}')
    cfg = json.loads(cfg_path.read_text())
    cal = cfg.get('oos_calibrated_thresholds') or {}
    if not cal.get('enabled', False):
        log.info('%s: oos_calibrated_thresholds disabilitato — no-op', run_dir.name)
        return None

    out_path = run_dir / ARTIFACT
    if out_path.exists() and not force:
        log.info('%s: artefatto già presente (usa --force per rigenerare)', run_dir.name)
        return json.loads(out_path.read_text())

    frame_path = run_dir / 'oos' / 'gold_data_oos_upto_now.csv'
    # Il MESE LIVE non ha ancora un frame OOS (viene scritto dal primo
    # passaggio del simulatore): è esattamente il caso per cui esiste il
    # bootstrap dagli eventi IS. Prima qui c'era un errore duro che rendeva
    # impossibile promuovere il run del mese corrente (trovato 2026-08-02
    # preparando il live).
    df = pd.read_csv(frame_path) if frame_path.exists() else None
    if df is None:
        log.warning('%s: nessun frame OOS (mese live) — bootstrap dagli eventi IS',
                    run_dir.name)

    q = float(cal.get('orchestrator_quantile', cal.get('side_quantile', 0.70)))
    target = cal.get('target_signals_per_side', None)

    # Il frame OOS acquisisce le probabilita solo dopo un passaggio del simulatore.
    # Senza di esse `select_side_event_probs` riceve None da df.get() e muore con un
    # AttributeError incomprensibile: qui il caso viene riconosciuto e dichiarato.
    have_probs = (df is not None
                  and all(c in df.columns for c in ('lstm_buy_prob', 'lstm_sell_prob')))
    probs_are_current = _stored_probs_are_from_current_model(run_dir) if have_probs else False
    ens = _ensemble_cfg_for(run_dir.parent)
    if ens and ens.get('preds_parquet'):
        bp, sp = _ensemble_is_probs(run_dir, ens)
        source = 'ensemble_is_bootstrap'
    elif have_probs and probs_are_current:
        bp, sp = select_side_event_probs(df)
        source = 'oos_frame'
    else:
        log.warning('%s: %s — bootstrap dagli eventi IS (l\'artefatto va rigenerato '
                    'dopo il primo OOS)', run_dir.name,
                    'prob del frame di un altro modello' if have_probs
                    else 'il frame OOS non ha ancora le probabilita')
        bp, sp = _is_event_probs(run_dir)
        source = 'is_events_bootstrap'
    thr = compute_side_thresholds(bp, sp, quantile=q, target_per_side=target)

    # La provenienza dichiara il ramo davvero usato. Prima (fino al 2026-07-28) la
    # nota diceva "semantica certificata" anche sugli artefatti di bootstrap, e
    # `source_frame` puntava al frame OOS pur non essendo la popolazione impiegata:
    # chi leggeva l'artefatto per certificare un risultato veniva ingannato.
    is_bootstrap = source in ('is_events_bootstrap', 'ensemble_is_bootstrap')
    payload = {
        'schema': 'orchestrator_thresholds_v1',
        'train_id': run_dir.name,
        'buy_conf': thr.get('buy_conf'),
        'sell_conf': thr.get('sell_conf'),
        'quantile': q,
        'target_per_side': target,
        'population': {'n_buy': int(len(bp)), 'n_sell': int(len(sp))},
        'provisional': is_bootstrap,
        'provenance': {
            'population_source': source,
            'source_frame': str(run_dir / '4_lstm_events_thresholded.csv' if is_bootstrap
                                else frame_path),
            'frame_last_bar': (str(df['timestamp'].iloc[-1])
                           if df is not None and 'timestamp' in df else None),
            'frozen_at': datetime.now(timezone.utc).isoformat(),
            'note': ('PROVVISORIO: popolazione di bootstrap dagli eventi IS, serve solo '
                     'a far partire il primo OOS. Va rigenerato subito dopo, sul frame '
                     'popolato, altrimenti il run NON e\' confrontabile col certificato.'
                     if is_bootstrap else
                     'full-month OOS-self (= semantica certificata) per run storici; '
                     'freeze intra-mese per il run live corrente'),
        },
    }
    out_path.parent.mkdir(exist_ok=True)
    tmp = out_path.with_suffix('.tmp')
    tmp.write_text(json.dumps(payload, indent=2))
    tmp.rename(out_path)
    log.info('%s: BUY conf=%.4f SELL conf=%.4f (q=%g, pop %d/%d) -> %s',
             run_dir.name, payload['buy_conf'], payload['sell_conf'], q,
             len(bp), len(sp), out_path)
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--train-id', default=None, help='solo questo run (default: tutti)')
    # Obbligatoria dal 2026-08-13: il default su storage/runs era «una collisione
    # in attesa» come diceva gia' questo help — i train_id sono OMONIMI fra i tre
    # namespace, quindi la radice sbagliata non fallisce, riscrive le soglie del
    # run di gold spot con lo stesso nome. Per gold spot: --runs-root storage/runs.
    ap.add_argument('--runs-root', required=True,
                    help="radice dei run, esplicita (es. storage/runs_gold_mgc, "
                         "storage/runs_btc, oppure storage/runs per gold spot)")
    ap.add_argument('--force', action='store_true', help='rigenera anche se esiste')
    ap.add_argument('--asset', default=None,
                    help='asset esplicito: se il suo overlay dichiara `ensemble`, '
                         'il ramo ensemble è OBBLIGATORIO (errore duro se non ingaggia)')
    args = ap.parse_args()
    if args.asset:
        from algorithm.assets.asset_config import load_asset_config
        _ens_atteso = (load_asset_config(args.asset) or {}).get('ensemble')
        if _ens_atteso and not _ensemble_cfg_for(runs_root if 'runs_root' in dir() else Path(args.runs_root)):
            raise SystemExit(
                f"[25/08] l'overlay di {args.asset} dichiara `ensemble` ma la risoluzione per "
                f"percorso non lo trova per {args.runs_root}: MAI più fallback silenziosi — "
                f"è il difetto che ha invalidato le catene ensemble del 24-25/08.")
    runs_root = Path(args.runs_root)
    if not runs_root.exists():
        raise FileNotFoundError(f'radice run inesistente: {runs_root}')
    runs = sorted(d for d in runs_root.iterdir() if d.is_dir() and RUN_RE.match(d.name))
    if args.train_id:
        runs = [d for d in runs if d.name == args.train_id]
        if not runs:
            raise SystemExit(f'run non trovato: {args.train_id}')
    for r in runs:
        freeze_run(r, force=args.force)


if __name__ == '__main__':
    main()
