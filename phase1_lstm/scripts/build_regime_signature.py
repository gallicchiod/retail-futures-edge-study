#!/usr/bin/env python
"""Costruttore causale della firma di regime (firma_trail).

Pre-registrazione vincolante: ``docs/PREREG_REGIME_DIREZIONE_20260811.md`` §2
(congelata il 2026-08-11). Questo file: creato il 2026-08-13.

Definizione (dalla pre-registrazione, §2)::

    firma_trail(t, lato, H, K) = media della deriva firmata del prezzo
    post-evento a orizzonte H barre, calcolata SOLO sugli eventi del lato
    dato i cui H bar sono GIA' CHIUSI a t (lag esplicito: un evento entra
    nella firma solo H barre dopo il proprio timestamp), dentro una
    finestra degli ultimi K giorni di calendario.

Deriva firmata = ``(close[t_evento + H barre] - close[t_evento]) / close[t_evento]``,
SENZA moltiplicare per il lato (convenzione del progetto: per i SELL una
deriva negativa e' favorevole).

Sorgenti per run (``storage/runs_<asset>/<train_id>/``):

* eventi: ``4_lstm_events.csv`` (colonne usate: ``timestamp``, ``signal`` ±1,
  ``close``);
* prezzi per i forward return: il CSV di mercato pulito. La specifica
  preferisce ``oos/gold_data_oos_upto_now.csv`` con fallback ``1_raw.csv``.

**Adattamento documentato ai dati reali** (verificato su
``runs_btc/train_20250701_000000``): ``4_lstm_events.csv`` copre la finestra
di TRAINING (es. 2025-03 → 2025-06), mentre il frame OOS copre il solo mese
OOS (es. 2025-07): sovrapposizione ZERO. La preferenza della specifica viene
quindi resa *condizionata alla copertura*: si usa il frame OOS solo se
contiene TUTTI i timestamp degli eventi, altrimenti si passa a ``1_raw.csv``;
se nessuna sorgente copre tutti gli eventi → errore duro (niente fallback
silenziosi). La scelta effettiva viene loggata.

Convenzioni di calcolo (dichiarate, deterministiche):

* nessun lookup di timestamp per posizione fra file diversi: gli eventi sono
  agganciati al frame di mercato con un merge esatto su timestamp ordinati e
  unici (``validate='one_to_one'``). L'orizzonte "H barre" e' per definizione
  uno shift posizionale DENTRO il singolo frame di mercato ordinato;
* un evento matura alla chiusura della barra ``t_evento + H``: entra nella
  firma per ogni ``t >= timestamp(barra t_evento + H)``;
* finestra K: eventi con ``timestamp > t - K giorni`` (semiaperta a sinistra,
  chiusa a destra su ``t``);
* eventi il cui orizzonte non e' ancora chiuso alla fine del frame NON
  entrano MAI (vengono scartati prima del calcolo);
* la colonna ``close`` del file eventi e' usata solo come check di coerenza:
  entrambe le estremita' della deriva vengono dal frame di mercato (unica
  sorgente prezzi);
* output: una riga per OGNI barra del frame di mercato scelto, colonne
  ``timestamp, firma_trail_buy, firma_trail_sell, n_eventi_buy,
  n_eventi_sell`` (firma NaN e conteggio 0 quando la finestra e' vuota).

Test di causalita' integrato (``--self-test``): per un campione
deterministico di timestamp ``t`` (inclusi i bordi esatti di maturazione dei
primi eventi), la firma viene ricalcolata con la STESSA funzione pura dopo
aver troncato mercato ed eventi a ``t`` (nessuna barra futura); il valore
deve essere identico bit-a-bit a quello del calcolo sul dataset intero.
Mismatch → exit code 1.

**Modalità sorgente-OOS** (``--from-oos-frames``, aggiunta 2026-08-13 per la
prereg ``docs/PREREG_REGIME_DIREZIONE_20260811.md`` §4-ter punto 4): gli
eventi sono le righe con ``signal != 0`` del frame OOS ANNOTATO del run
(stessa popolazione dei certificati), caricato via
``sweep_atr_params_mgc.load_oos_frame`` — NON ``4_lstm_events.csv`` (che
copre la finestra di TRAINING). Il frame di mercato per i forward return è lo
STESSO frame OOS (unica sorgente prezzi); la logica di calcolo è identica
(:func:`compute_signature` invariata). In questa modalità il self-test di
causalità è OBBLIGATORIO: viene forzato anche senza ``--self-test``. Output:
``firma_trail_oos_<train_id>_h<H>_k<K>d.csv`` (prefisso distinto per non
collidere con la modalità training-window). Gli eventi il cui orizzonte H non
chiude dentro il frame vengono scartati come sempre — in coda al mese la
firma resta quindi cieca sugli ultimi ~H bar di eventi, per costruzione.

Uso (mai ``python3`` nudo)::

    venv/bin/python scripts/build_regime_signature.py \
        --asset btc --train-id train_20250701_000000 --self-test

    venv/bin/python scripts/build_regime_signature.py --asset gold_mgc --all-runs

    venv/bin/python scripts/build_regime_signature.py \
        --asset btc --all-runs --from-oos-frames
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_H = 240
DEFAULT_K_DAYS = 5
DEFAULT_SELF_TEST_SAMPLES = 24
RUN_RE = re.compile(r'^train_\d{8}_\d{6}$')
EVENTS_FILENAME = '4_lstm_events.csv'
MARKET_CANDIDATES = ('oos/gold_data_oos_upto_now.csv', '1_raw.csv')
# Tolleranza SOLO per il check di coerenza close eventi vs close mercato
# (non entra nel calcolo della firma).
CLOSE_CHECK_RTOL = 1e-9

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
log = logging.getLogger('build_regime_signature')


# ---------------------------------------------------------------------------
# I/O
# ---------------------------------------------------------------------------

def _read_csv(path: Path, usecols: list[str]) -> pd.DataFrame:
    """Legge un CSV con le sole colonne richieste; errore duro con contesto."""
    try:
        return pd.read_csv(path, usecols=usecols)
    except (OSError, ValueError) as exc:
        raise RuntimeError(f'lettura fallita {path}: {exc}') from exc


def load_events(run_dir: Path) -> pd.DataFrame:
    """Carica gli eventi LSTM del run: timestamp (UTC), signal ±1, close.

    Errore duro su: file assente, timestamp duplicati, valori di ``signal``
    fuori da {-1, 0, +1}. Le righe con ``signal == 0`` (non-eventi, se
    presenti) vengono scartate esplicitamente con log.
    """
    path = run_dir / EVENTS_FILENAME
    if not path.is_file():
        raise FileNotFoundError(f'file eventi assente: {path}')
    df = _read_csv(path, usecols=['timestamp', 'signal', 'close'])
    df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
    bad = set(df['signal'].unique()) - {-1, 0, 1}
    if bad:
        raise ValueError(f'{path}: valori signal inattesi {sorted(bad)}')
    n_zero = int((df['signal'] == 0).sum())
    if n_zero:
        log.info('%s: scartate %d righe con signal=0 (non-eventi)', path.name, n_zero)
        df = df[df['signal'] != 0]
    if df['timestamp'].duplicated().any():
        raise ValueError(f'{path}: timestamp evento duplicati')
    df = df.sort_values('timestamp', kind='mergesort').reset_index(drop=True)
    log.info('%s: %d eventi (%d BUY, %d SELL), %s → %s', path.name, len(df),
             int((df['signal'] == 1).sum()), int((df['signal'] == -1).sum()),
             df['timestamp'].iloc[0], df['timestamp'].iloc[-1])
    return df


def load_market(path: Path) -> pd.DataFrame:
    """Carica il frame di mercato: timestamp (UTC) e close, ordinati e unici."""
    df = _read_csv(path, usecols=['timestamp', 'close'])
    df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
    if df['timestamp'].duplicated().any():
        raise ValueError(f'{path}: timestamp di mercato duplicati')
    df = df.sort_values('timestamp', kind='mergesort').reset_index(drop=True)
    df['close'] = df['close'].astype(np.float64)
    return df


def load_events_market_from_oos(run_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Sorgente-OOS (prereg §4-ter punto 4, 2026-08-13): eventi e prezzi dal
    frame OOS annotato del run.

    Carica il frame via ``sweep_atr_params_mgc.load_oos_frame`` (che
    fallisce DURO se il frame non porta le probabilità LSTM o è assente —
    nessun fallback). Eventi = righe con ``signal != 0``; mercato = tutte le
    barre del frame (``timestamp``, ``close``). Stessa validazione della
    modalità training-window: signal fuori da {-1, 0, 1} o timestamp
    duplicati = errore duro.

    :return: ``(events, market, etichetta_sorgente)`` — l'etichetta dice
        quale file (.csv/.zip) è stato letto, da loggare sempre.
    """
    scripts_dir = str(ROOT / 'scripts')
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from sweep_atr_params_mgc import load_oos_frame

    df, src = load_oos_frame(run_dir)
    needed = ['timestamp', 'signal', 'close']
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise RuntimeError(f'{run_dir.name}: frame OOS senza colonne {missing}')
    frame = df[needed].copy()
    frame['timestamp'] = pd.to_datetime(frame['timestamp'], utc=True)
    if frame['timestamp'].duplicated().any():
        raise ValueError(f'{run_dir.name}: timestamp duplicati nel frame OOS')
    frame = frame.sort_values('timestamp', kind='mergesort').reset_index(drop=True)
    frame['close'] = frame['close'].astype(np.float64)
    sig = pd.to_numeric(frame['signal'], errors='coerce').fillna(0)
    bad = set(sig.unique()) - {-1.0, 0.0, 1.0}
    if bad:
        raise ValueError(f'{run_dir.name}: valori signal inattesi nel frame OOS: {sorted(bad)}')
    events = frame.loc[sig != 0, needed].copy()
    events['signal'] = sig.loc[sig != 0].astype(int)
    events = events.reset_index(drop=True)
    if not len(events):
        log.warning('%s: frame OOS senza eventi (signal != 0): firma tutta NaN',
                    run_dir.name)
    else:
        log.info('%s [OOS %s]: %d eventi (%d BUY, %d SELL), %s → %s',
                 run_dir.name, src, len(events),
                 int((events['signal'] == 1).sum()),
                 int((events['signal'] == -1).sum()),
                 events['timestamp'].iloc[0], events['timestamp'].iloc[-1])
    market = frame[['timestamp', 'close']].copy()
    return events, market, src


def select_market_frame(run_dir: Path, events: pd.DataFrame) -> tuple[Path, pd.DataFrame]:
    """Sceglie il frame di mercato che COPRE tutti i timestamp degli eventi.

    Ordine di preferenza della specifica (OOS, poi 1_raw), ma condizionato
    alla copertura: vedi docstring di modulo. Nessuna copertura completa →
    errore duro con il dettaglio per candidato.
    """
    ev_ts = set(events['timestamp'])
    coverage: list[str] = []
    for rel in MARKET_CANDIDATES:
        path = run_dir / rel
        if not path.is_file():
            coverage.append(f'{rel}: assente')
            continue
        market = load_market(path)
        missing = len(ev_ts - set(market['timestamp']))
        if missing == 0:
            log.info('%s: frame di mercato = %s (%d barre, copre tutti i %d eventi)',
                     run_dir.name, rel, len(market), len(ev_ts))
            return path, market
        coverage.append(f'{rel}: {missing}/{len(ev_ts)} eventi NON coperti')
        log.warning('%s: %s scartato (%d eventi non coperti)', run_dir.name, rel, missing)
    raise RuntimeError(
        f'{run_dir}: nessun frame di mercato copre tutti gli eventi — ' + '; '.join(coverage))


def atomic_write_csv(df: pd.DataFrame, path: Path) -> None:
    """Scrittura atomica: tmp → fsync → rename (pattern del progetto)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f'.tmp.{os.getpid()}')
    try:
        with open(tmp, 'w', encoding='utf-8', newline='') as fh:
            df.to_csv(fh, index=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError as exc:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise RuntimeError(f'scrittura fallita {path}: {exc}') from exc


# ---------------------------------------------------------------------------
# Calcolo (funzione pura — la stessa usata dal self-test di causalita')
# ---------------------------------------------------------------------------

def _prepare_matured_events(market: pd.DataFrame, events: pd.DataFrame,
                            h: int) -> pd.DataFrame:
    """Aggancia gli eventi al frame di mercato e calcola deriva e maturazione.

    Merge esatto su timestamp (mai per posizione). Un evento matura alla
    chiusura della barra ``i + h`` del frame di mercato (``i`` = barra
    dell'evento); gli eventi senza barra ``i + h`` dentro il frame vengono
    scartati (orizzonte mai chiuso → non entrano MAI nella firma).
    """
    frame = market[['timestamp', 'close']].copy()
    frame['maturity_ts'] = frame['timestamp'].shift(-h)
    frame['close_fwd'] = frame['close'].shift(-h)
    merged = events.merge(frame, on='timestamp', how='left',
                          validate='one_to_one', suffixes=('_event', ''))
    if merged['close'].isna().any():
        n = int(merged['close'].isna().sum())
        raise RuntimeError(f'{n} eventi con timestamp assente dal frame di mercato')
    mismatch = (np.abs(merged['close_event'] - merged['close'])
                > CLOSE_CHECK_RTOL * np.abs(merged['close']))
    if mismatch.any():
        log.warning('close eventi ≠ close mercato su %d/%d eventi '
                    '(la deriva usa SOLO il frame di mercato)',
                    int(mismatch.sum()), len(merged))
    matured = merged[merged['maturity_ts'].notna()].copy()
    matured['drift'] = ((matured['close_fwd'] - matured['close'])
                        / matured['close'])
    if not matured['maturity_ts'].is_monotonic_increasing:
        raise RuntimeError('maturity_ts non monotona: frame di mercato incoerente')
    return matured[['timestamp', 'signal', 'maturity_ts', 'drift']]


def _side_signature(eval_ts_ns: np.ndarray, side_events: pd.DataFrame,
                    k_ns: int) -> tuple[np.ndarray, np.ndarray]:
    """Firma di un lato su ogni timestamp di valutazione.

    Per ogni ``t``: eventi con ``maturity_ts <= t`` (prefisso ``[0, hi)``)
    e ``timestamp > t - K`` (esclusione del prefisso ``[0, lo)``); i due
    prefissi sono coerenti perche' eventi e maturazioni condividono lo
    stesso ordinamento. Ritorna ``(firma, n_eventi)``; finestra vuota →
    ``(NaN, 0)``.
    """
    e_ts = side_events['timestamp'].to_numpy(dtype='datetime64[ns]').astype(np.int64)
    m_ts = side_events['maturity_ts'].to_numpy(dtype='datetime64[ns]').astype(np.int64)
    drift = side_events['drift'].to_numpy(dtype=np.float64)
    prefix = np.concatenate(([0.0], np.cumsum(drift)))
    hi = np.searchsorted(m_ts, eval_ts_ns, side='right')
    lo = np.searchsorted(e_ts, eval_ts_ns - k_ns, side='right')
    lo = np.minimum(lo, hi)
    n = hi - lo
    firma = np.full(eval_ts_ns.shape, np.nan, dtype=np.float64)
    mask = n > 0
    firma[mask] = (prefix[hi[mask]] - prefix[lo[mask]]) / n[mask]
    return firma, n.astype(np.int64)


def compute_signature(market: pd.DataFrame, events: pd.DataFrame,
                      h: int, k_days: int) -> pd.DataFrame:
    """Calcola firma_trail per ogni barra del frame di mercato.

    Funzione pura e deterministica: dipende solo dalle barre e dagli eventi
    ricevuti. E' la stessa funzione richiamata dal self-test sui dati
    troncati, quindi ogni uso di informazione futura romperebbe
    l'identita' bit-a-bit.

    :param market: frame di mercato ordinato (``timestamp``, ``close``).
    :param events: eventi LSTM (``timestamp``, ``signal`` ±1, ``close``).
    :param h: orizzonte in barre della deriva post-evento.
    :param k_days: finestra trailing in giorni di calendario.
    :return: DataFrame con ``timestamp, firma_trail_buy, firma_trail_sell,
        n_eventi_buy, n_eventi_sell`` (una riga per barra di ``market``).
    """
    if h < 1:
        raise ValueError(f'h deve essere >= 1, ricevuto {h}')
    if k_days < 1:
        raise ValueError(f'k_days deve essere >= 1, ricevuto {k_days}')
    matured = _prepare_matured_events(market, events, h)
    eval_ts_ns = market['timestamp'].to_numpy(dtype='datetime64[ns]').astype(np.int64)
    k_ns = int(pd.Timedelta(days=k_days).value)
    out = pd.DataFrame({'timestamp': market['timestamp']})
    for name, side in (('buy', 1), ('sell', -1)):
        firma, n = _side_signature(eval_ts_ns, matured[matured['signal'] == side], k_ns)
        out[f'firma_trail_{name}'] = firma
        out[f'n_eventi_{name}'] = n
    return out


# ---------------------------------------------------------------------------
# Self-test di causalita'
# ---------------------------------------------------------------------------

def _bits_equal(a: float, b: float) -> bool:
    """Uguaglianza bit-a-bit fra due float64 (NaN identico incluso)."""
    return np.float64(a).tobytes() == np.float64(b).tobytes()


def _self_test_indices(market: pd.DataFrame, events: pd.DataFrame,
                       h: int, n_samples: int) -> list[int]:
    """Campione deterministico di indici barra per il self-test.

    Copre l'intero frame (linspace) e aggiunge, per i primi eventi maturati,
    la barra ESATTA di maturazione e quella precedente: e' il bordo del lag
    esplicito, dove un errore di off-by-one si vedrebbe.
    """
    n = len(market)
    idx = set(np.linspace(0, n - 1, num=max(2, n_samples - 6), dtype=int).tolist())
    matured = _prepare_matured_events(market, events, h)
    ts_ns = market['timestamp'].to_numpy(dtype='datetime64[ns]').astype(np.int64)
    for m in matured['maturity_ts'].head(3).to_numpy(dtype='datetime64[ns]').astype(np.int64):
        pos = int(np.searchsorted(ts_ns, m, side='left'))
        idx.update(i for i in (pos - 1, pos) if 0 <= i < n)
    return sorted(idx)


def run_self_test(market: pd.DataFrame, events: pd.DataFrame, h: int, k_days: int,
                  full: pd.DataFrame, n_samples: int = DEFAULT_SELF_TEST_SAMPLES) -> bool:
    """Verifica di causalita': troncare i dati a ``t`` non cambia la firma.

    Per ogni ``t`` campionato ricalcola la firma con :func:`compute_signature`
    su mercato ed eventi troncati a ``t`` (nessuna barra futura) e confronta
    bit-a-bit l'ultima riga con la riga di ``t`` del calcolo completo.

    :return: ``True`` se tutti i campioni sono identici bit-a-bit.
    """
    cols_f = ('firma_trail_buy', 'firma_trail_sell')
    cols_n = ('n_eventi_buy', 'n_eventi_sell')
    indices = _self_test_indices(market, events, h, n_samples)
    log.info('self-test causalita: %d timestamp campionati (H=%d, K=%d giorni)',
             len(indices), h, k_days)
    for i in indices:
        t = market['timestamp'].iloc[i]
        market_trunc = market.iloc[:i + 1]
        events_trunc = events[events['timestamp'] <= t]
        recomputed = compute_signature(market_trunc, events_trunc, h, k_days).iloc[-1]
        reference = full.iloc[i]
        if recomputed['timestamp'] != reference['timestamp']:
            log.error('self-test: disallineamento timestamp a t=%s', t)
            return False
        for col in cols_f:
            if not _bits_equal(reference[col], recomputed[col]):
                log.error('self-test FALLITO a t=%s, colonna %s: intero=%r troncato=%r',
                          t, col, reference[col], recomputed[col])
                return False
        for col in cols_n:
            if int(reference[col]) != int(recomputed[col]):
                log.error('self-test FALLITO a t=%s, colonna %s: intero=%d troncato=%d',
                          t, col, int(reference[col]), int(recomputed[col]))
                return False
    log.info('self-test causalita: PASS su %d/%d timestamp (bit-identico)',
             len(indices), len(indices))
    return True


# ---------------------------------------------------------------------------
# Orchestrazione per run
# ---------------------------------------------------------------------------

def resolve_run_dirs(asset: str, train_id: str | None, all_runs: bool,
                     from_oos: bool = False) -> list[Path]:
    """Risolve le directory dei run da processare per l'asset.

    In modalità sorgente-OOS (``from_oos=True``) il criterio di presenza è il
    frame OOS (``oos/gold_data_oos_upto_now.{csv,zip}``), non
    ``4_lstm_events.csv``.
    """
    runs_root = ROOT / f'storage/runs_{asset}'
    if not runs_root.is_dir():
        raise FileNotFoundError(f'radice run assente: {runs_root}')
    if train_id is not None:
        run_dir = runs_root / train_id
        if not run_dir.is_dir():
            raise FileNotFoundError(f'run assente: {run_dir}')
        return [run_dir]
    if not all_runs:
        raise ValueError('serve --train-id oppure --all-runs')
    dirs = sorted(d for d in runs_root.iterdir() if d.is_dir() and RUN_RE.match(d.name))

    def _has_source(d: Path) -> bool:
        if from_oos:
            return ((d / 'oos' / 'gold_data_oos_upto_now.csv').is_file()
                    or (d / 'oos' / 'gold_data_oos_upto_now.zip').is_file())
        return (d / EVENTS_FILENAME).is_file()

    label = 'frame OOS' if from_oos else EVENTS_FILENAME
    with_src = [d for d in dirs if _has_source(d)]
    skipped = [d.name for d in dirs if d not in with_src]
    if skipped:
        log.warning('run senza %s, saltati: %s', label, ', '.join(skipped))
    if not with_src:
        raise RuntimeError(f'nessun run con {label} in {runs_root}')
    return with_src


def process_run(run_dir: Path, h: int, k_days: int, out_dir: Path,
                self_test: bool, self_test_samples: int,
                from_oos: bool = False) -> Path:
    """Costruisce e scrive la firma di un run; self-test opzionale.

    Con ``from_oos=True`` (prereg §4-ter punto 4) eventi e prezzi vengono dal
    frame OOS annotato e il self-test di causalità è OBBLIGATORIO (forzato).

    :raises SystemExit: exit code 1 se il self-test di causalita' fallisce.
    """
    if from_oos:
        if not self_test:
            log.info('%s: --from-oos-frames rende il self-test di causalita '
                     'OBBLIGATORIO — forzato', run_dir.name)
            self_test = True
        events, market, src = load_events_market_from_oos(run_dir)
        source_label = f'oos ({src})'
        out_name = f'firma_trail_oos_{run_dir.name}_h{h}_k{k_days}d.csv'
    else:
        events = load_events(run_dir)
        market_path, market = select_market_frame(run_dir, events)
        source_label = str(market_path.relative_to(run_dir))
        out_name = f'firma_trail_{run_dir.name}_h{h}_k{k_days}d.csv'
    signature = compute_signature(market, events, h, k_days)
    if self_test:
        if not run_self_test(market, events, h, k_days, signature,
                             n_samples=self_test_samples):
            raise SystemExit(
                f'SELF-TEST DI CAUSALITA FALLITO su {run_dir.name}: la firma '
                f'calcolata sui dati troncati NON risulta bit-identica a quella '
                f'sul dataset intero — vedi log sopra. Nessun output scritto.')
    out_path = out_dir / out_name
    atomic_write_csv(signature, out_path)
    n_val = int(signature['firma_trail_buy'].notna().sum())
    log.info('%s: firma scritta (%d righe, %d con firma BUY valorizzata, '
             'sorgente prezzi %s) → %s', run_dir.name, len(signature), n_val,
             source_label, out_path.relative_to(ROOT)
             if out_path.is_relative_to(ROOT) else out_path)
    return out_path


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI. Ritorna 0 su successo, 1 su self-test fallito."""
    parser = argparse.ArgumentParser(
        description='Costruttore causale di firma_trail '
                    '(pre-registrazione docs/PREREG_REGIME_DIREZIONE_20260811.md §2)',
        epilog='Esempio: venv/bin/python scripts/build_regime_signature.py '
               '--asset btc --train-id train_20250701_000000 --self-test')
    parser.add_argument('--asset', required=True, help='asset in catena (es. btc, gold_mgc)')
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument('--train-id', help='run singolo (es. train_20250701_000000)')
    scope.add_argument('--all-runs', action='store_true',
                       help="tutti i run canonici dell'asset con eventi disponibili")
    parser.add_argument('--h', type=int, default=DEFAULT_H,
                        help=f'orizzonte in barre (default {DEFAULT_H})')
    parser.add_argument('--k-days', type=int, default=DEFAULT_K_DAYS,
                        help=f'finestra trailing in giorni di calendario (default {DEFAULT_K_DAYS})')
    parser.add_argument('--out', type=Path, default=None,
                        help='directory di output (default storage/research/regime_signature/<asset>/)')
    parser.add_argument('--from-oos-frames', action='store_true',
                        help='sorgente-OOS (prereg §4-ter punto 4): eventi = righe '
                             'signal!=0 del frame OOS annotato del run (via '
                             'sweep_atr_params_mgc.load_oos_frame), prezzi dallo '
                             'stesso frame; self-test di causalita FORZATO; output '
                             'firma_trail_oos_*.csv')
    parser.add_argument('--self-test', action='store_true',
                        help='esegue il test di causalita integrato (troncamento a t, '
                             'confronto bit-a-bit); fallimento → exit 1')
    parser.add_argument('--self-test-samples', type=int, default=DEFAULT_SELF_TEST_SAMPLES,
                        help=f'numero di timestamp campionati dal self-test '
                             f'(default {DEFAULT_SELF_TEST_SAMPLES})')
    args = parser.parse_args(argv)

    out_dir = args.out if args.out is not None else (
        ROOT / 'storage/research/regime_signature' / args.asset)
    try:
        run_dirs = resolve_run_dirs(args.asset, args.train_id, args.all_runs,
                                    from_oos=args.from_oos_frames)
        written = [process_run(d, args.h, args.k_days, out_dir,
                               args.self_test, args.self_test_samples,
                               from_oos=args.from_oos_frames)
                   for d in run_dirs]
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f'ERRORE: {exc}', file=sys.stderr)
        return 1
    print(f'OK — {len(written)} file scritti in {out_dir}:')
    for path in written:
        print(f'  {path}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
