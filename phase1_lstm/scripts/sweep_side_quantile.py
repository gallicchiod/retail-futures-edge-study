#!/usr/bin/env python
"""sweep_side_quantile.py — Sweep P1-bis del LIVELLO di quantile delle soglie per-lato.

⚠️  AVVERTENZA OPERATIVA (leggere prima di lanciare)
    Questo script MUTA TEMPORANEAMENTE artefatti di catena:
      - <run>/calibration/orchestrator_thresholds.json   (riscritto per ogni candidato)
      - <run>/oos/gold_data_oos_upto_now.zip             (ri-annotato)
      - <run>/oos/trades.json                            (IL CERTIFICATO, rigiocato)
    e come effetto collaterale dichiarato dell'annotazione riscrive
    gold_stats.json e il sidecar fingerprint del frame. Va eseguito SOLO a
    pipeline FERME (nessun gold_live, run_full_pipeline, gold_train,
    rebuild_asset_from_scratch attivo) e mai durante il live. Al termine
    ripristina gli incumbent e VERIFICA che i certificati siano identici a
    prima (al netto del solo campo volatile `generated_utc`): se non lo sono
    esce 1 con CONTAMINAZIONE, ripristinando i byte originali dai backup.

PROTOCOLLO (vincolante, congelato PRIMA di ogni risultato):
    docs/AUDIT_SWEEP_POLICY_20260812.md §5 «P1-bis — livello di quantile»
    (scritto 2026-08-12 sera) + lezione §6-bis (null-di-ricerca).
    Data di questo script: 2026-08-13.

    - Griglia: side_quantile ∈ {0,01 · 0,02 · 0,03 · 0,05}, incumbent 0,02.
    - Meccanica: ricongelare orchestrator_thresholds.json di ogni run col
      quantile candidato (stessa popolazione e stessa funzione canonica di
      freeze_orchestrator_thresholds: compute_side_thresholds) e rigiocare
      il replay walk-forward della catena.
    - Null: block-bootstrap MENSILE del margine candidato−incumbent,
      1000 resample, seed 42.
    - Adozione SOLO se: margine ≥ +5,0/13 mesi ∧ IC95 bootstrap esclude 0 ∧
      vincitore NON al bordo della griglia.
    - Regola anti-overfit dichiarata: una scelta per-lato (BUY≠SELL) vale 2
      parametri. Questa v1 valuta SOLO il quantile UNICO per entrambi i lati;
      la regola resta registrata nel verdetto per le versioni future.
    - IN PIÙ (lezione §6-bis, classe d'errore del GBM-regime ritirato): il
      margine del vincitore va confrontato col p95 del MASSIMO-DI-GRIGLIA
      sotto bootstrap (delta mensili centrati per cella, stessi resample per
      tutte le celle), non col p95 della sola cella già selezionata.

    Prerequisiti §5 (responsabilità dell'operatore, non verificabili da qui):
    (a) verdetto pre-registrato del run unico chiuso; (b) ricerca
    regime/direzione completata; (c) bonifica P3c applicata; (d) motivo
    scritto = il documento di audit.

MECCANICA (fasi, per asset):
    a.  BACKUP — orchestrator_thresholds.json → .incumbent_backup affiancato
        (errore duro se esiste già: run precedente non ripulito). In più,
        protettivi e necessari al confronto/ripristino: proll_state.json
        (riscritto da freeze_proll_state!), oos/trades.json e il frame .zip
        → .incumbent_backup.
    a2. CANCELLO 0 (riproduzione baseline, «verificare RIGENERANDO, mai
        dedurre»): con gli incumbent ancora al loro posto si esegue UNA volta
        la strada annotazione+seed+replay; se non riproduce i certificati
        correnti il harness non è quello che li ha prodotti → ripristino byte
        e stop PRIMA di misurare qualunque candidato.
    b.  Per ogni candidato q ≠ incumbent: riscrittura dell'artefatto soglie
        per-run (compute_side_thresholds(quantile=q) sulla STESSA popolazione
        dell'incumbent), poi in subprocess la SEQUENZA CANONICA della fase 4
        (run_full_pipeline stadi 5 → 7 → 9; l'ordine è confermato dal codice,
        e il seed P-ROLL va ricongelato perché lo stream dei segnali cambia
        col quantile):
            venv/bin/python scripts/annotate_oos_frames.py --asset <A> --force
            venv/bin/python scripts/freeze_proll_state.py --asset <A> --w <W>
            venv/bin/python scripts/regenerate_chain_certificates.py --asset <A>
        (W = edge_filters.score_roll_w dei config dei run, verificato
        uniforme; enable_signal_chain NON serve: riscrive i config, che lo
        sweep non tocca — keep/W restano quelli congelati) e raccolta dei
        totali mensili in
        storage/research/quantile_sweep/<asset>/results_q<q>.json.
        NOTA DICHIARATA: la fase 3 di rebuild_asset_from_scratch.sh usa
        build_mgc_oos_frames + freeze + gold_live --simulator (doppio
        passaggio di COSTRUZIONE del frame); la sequenza che consuma
        l'artefatto FIX F — quella che serve qui — è quella della fase 4.
    c.  RESTORE — i backup di soglie e seed P-ROLL tornano al loro posto, si
        ri-annota/ricongela/rigioca, e i certificati risultanti DEVONO
        riprodurre quelli salvati in fase (a) col comparatore di
        RIPRODUZIONE (sotto). Non riprodotti → exit 1 CONTAMINAZIONE
        (+ ripristino byte dai backup). A verifica superata lo stato finale
        su disco viene riportato ai BYTE originali di fase (a) (certificati
        e zip: la rigenerazione ricalcola float e timestamp interni allo
        zip, i byte originali sono l'unico stato davvero identico) e la
        parità byte-per-byte viene verificata col comparatore ESATTO.
        Il check di riproduzione si salta SOLO con --skip-restore-check
        esplicito (i backup restano su disco, rimozione a mano).
    d.  VERDETTO — protocollo §5 + null-di-ricerca §6-bis, scritto completo
        (griglia, vincitore, null, adopt sì/no con motivo) in
        storage/research/quantile_sweep/<asset>/verdict.json.

DUE COMPARATORI PER DUE DOMANDE (dottrina 2026-08-13, dopo il falso allarme
del cancello 0 al primo run reale — vedi anche verify_certificati_payload.py):
    «il ripristino ha rimesso i byte originali?» → confronto ESATTO
        (byte-per-byte): lì non c'è ricalcolo, ogni differenza è un difetto.
    «la rigenerazione riproduce la baseline?» → confronto NUMERICO con
        tolleranza: la strada annotate→replay RIFÀ l'inferenza LSTM e il
        replay in virgola mobile; differenze ~1e-16 sono ATTESE (il punto
        fisso stesso dichiara PASS a maxΔp 1,1e-16). Regola: n_trade e campi
        strutturali (lato, tempi, barre, exit_reason) ESATTI; ogni campo
        numerico e i totali entro EPS=1e-9; in caso di scarto si stampa il
        Δ massimo per mese in notazione scientifica (1e-16 = rumore di
        ricalcolo, 1e-2 = difetto vero). Mai uguaglianza esatta su float
        ricalcolati.
    DIAGNOSI MISURATA del falso allarme (ricalcolo read-only 13/13 mesi btc):
        ogni campo numerico condiviso Δ=0.000e+00, ogni campo strutturale
        identico — la causa NON era il rumore float ma le CHIAVI DI
        POST-PROCESSING: i certificati su disco = replay + stadio 12 (strip
        delle annotazioni ombra quando il sizing non è adottato) + stadio 13
        (annotazione dello stop catastrofico); il replay nudo del harness
        non le riproduce per costruzione. Quindi il confronto di
        riproduzione ESCLUDE le POSTPROC_KEYS (elenco e motivo accanto alla
        costante) — e i totali dei candidati usano pnl_pct_net.

USO (unica esecuzione ammessa in questa consegna: il dry-run):
    venv/bin/python scripts/sweep_side_quantile.py --asset btc --dry-run
    venv/bin/python scripts/sweep_side_quantile.py --asset btc          # reale

Runtime reale stimato: (1 cancello 0 + n_candidati + 1 restore) passate di
annotazione+replay ≈ 30-60 min ciascuna sui 13 mesi. Il dry-run non tocca
nulla: stampa il piano ed esegue solo verifiche in sola lettura.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from algorithm.policy.unified_edge_policy import (  # noqa: E402
    compute_side_thresholds, select_side_event_probs,
)
# Riuso della logica di caricamento CANONICA (import, nessuna modifica):
# _is_event_probs (popolazione di bootstrap IS) e il guard L10 sul fingerprint
# del modello sono esattamente quelli di freeze_orchestrator_thresholds.
import freeze_orchestrator_thresholds as _fot  # noqa: E402

log = logging.getLogger("sweep_side_quantile")

PY = str(ROOT / "venv" / "bin" / "python")
ARTIFACT_REL = Path("calibration") / "orchestrator_thresholds.json"
PROLL_REL = Path("calibration") / "proll_state.json"
CERT_REL = Path("oos") / "trades.json"
ZIP_REL = Path("oos") / "gold_data_oos_upto_now.zip"
FRAME_REL = Path("oos") / "gold_data_oos_upto_now.csv"
BACKUP_SUFFIX = ".incumbent_backup"

# Tolleranza del comparatore di RIPRODUZIONE (mai usato per il ripristino
# byte, che è esatto). 1e-9 sta 7 ordini sopra il rumore di ricalcolo
# dichiarato dal punto fisso (1,1e-16) e 7 sotto il più piccolo effetto reale.
EPS_REPRO = 1e-9
# Campi per-trade che DEVONO essere esatti (identità del trade set: se uno di
# questi cambia, è un altro trade, non rumore di ricalcolo).
STRUCT_KEYS = ("side", "entry_time", "exit_time", "exit_reason",
               "entry_bar", "exit_bar", "signal_bar", "duration_bars")
# Chiavi di POST-PROCESSING, escluse dal confronto di riproduzione (misurato
# 2026-08-13 sul primo run reale: 13/13 mesi btc con Δ=0.000e+00 su OGNI campo
# numerico condiviso e diverse SOLO in queste chiavi — era questa, non il
# rumore float, la causa del falso CONTAMINAZIONE del cancello 0):
#   - catastrophe_stop_price / catastrophe_stop_level_atr: annotate nei
#     certificati DALLO STADIO 13 (freeze_catastrophe_stop.py,
#     run_full_pipeline.py:373) DOPO il replay — il replay nudo non le produce;
#   - sizing_applied / sizing_mult / sizing_scheme / sizing_quintile /
#     pnl_pct_sized: scritte dal replay quando `sizing.shadow` è attivo nei
#     config e RIMOSSE dallo stadio 12 quando il sizing non è adottato — il
#     harness dello sweep le riscrive, i certificati su disco non le hanno.
# NOTA: sizing_pred / sizing_pred_signal_bar restano CONFRONTATE — il loro
# annotatore è deterministico (seed 42) e la riproduzione è Δ=0 misurata.
POSTPROC_KEYS = frozenset({
    "catastrophe_stop_price", "catastrophe_stop_level_atr",
    "sizing_applied", "sizing_mult", "sizing_scheme", "sizing_quintile",
    "pnl_pct_sized",
})

GRID_DEFAULT = "0.01,0.02,0.03,0.05"   # §5 P1-bis, incumbent 0,02 compreso
MARGIN_MIN_ADOPT = 5.0                 # §5: margine ≥ +5,0 / 13 mesi
N_BOOT = 1000                          # §5: 1000 resample
BOOT_SEED = 42                         # §5: seed 42
PROTOCOL_REF = ("docs/AUDIT_SWEEP_POLICY_20260812.md §5 P1-bis (congelato "
                "2026-08-12) + §6-bis null-di-ricerca")

# Processi la cui presenza rende l'esecuzione reale VIETATA (pipeline non ferme).
_FORBIDDEN_PROCS = (r"gold_live\.py", r"run_full_pipeline\.py",
                    r"gold_train\.py", r"rebuild_asset_from_scratch",
                    r"gold_live_run\.py")


# ───────────────────────────── util I/O ─────────────────────────────────────

def _read_json(path: Path) -> Dict[str, Any]:
    """Legge un JSON con errore duro parlante (mai fallback silenzioso)."""
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"JSON illeggibile: {path}: {exc}") from exc


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    """Scrittura atomica tmp → fsync → rename (convenzione di progetto)."""
    tmp = path.parent / (path.name + ".tmp")
    try:
        with tmp.open("w") as f:
            json.dump(payload, f, indent=1)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"scrittura fallita: {path}: {exc}") from exc


def _month_of(train_id: str) -> str:
    """train_20250701_000000 → '2025-07'."""
    return f"{train_id[6:10]}-{train_id[10:12]}"


def _flat(d: Dict[str, Any], pfx: str = "") -> Dict[str, Any]:
    """Appiattisce dict annidati (es. entry_metrics) in chiavi puntate."""
    out: Dict[str, Any] = {}
    for k, v in d.items():
        kk = f"{pfx}{k}"
        if isinstance(v, dict):
            out.update(_flat(v, kk + "."))
        else:
            out[kk] = v
    return out


def _repro_diff_month(cur: Dict[str, Any], ref: Dict[str, Any],
                      eps: float = EPS_REPRO) -> Tuple[bool, str]:
    """Comparatore di RIPRODUZIONE per un certificato (vedi dottrina in testa).

    Ritorna (ok, riga di tabella). Esatti: n_trade e campi strutturali
    (STRUCT_KEYS: se cambiano è un altro trade set, non rumore). Numerici
    (pnl, prezzi, prob, score, entry_metrics, annotazioni ombra) e totale:
    entro ``eps``. La riga riporta sempre il Δ massimo in notazione
    scientifica: ~1e-16 è rumore di ricalcolo, ordini sopra eps è un difetto.
    """
    # POSTPROC_KEYS escluse da ENTRAMBI i lati: sono il delta dichiarato fra
    # il replay nudo del harness e il certificato post-processato (stadi
    # 12/13) — vedi la costante per l'elenco motivato.
    tc = cur.get("trades", cur) if isinstance(cur, dict) else cur
    tr = ref.get("trades", ref) if isinstance(ref, dict) else ref
    if len(tc) != len(tr):
        return False, f"n_trade {len(tr)}→{len(tc)} ESATTO VIOLATO"
    max_d, max_f, kdiff, n_ignored = 0.0, "-", 0, 0
    for i, (a, b) in enumerate(zip(tr, tc)):
        for k in STRUCT_KEYS:
            if a.get(k) != b.get(k):
                return False, (f"trade {i}: campo strutturale {k} "
                               f"{a.get(k)!r}→{b.get(k)!r} ESATTO VIOLATO")
        fa = {k: v for k, v in _flat(a).items() if k not in POSTPROC_KEYS}
        fb = {k: v for k, v in _flat(b).items() if k not in POSTPROC_KEYS}
        n_ignored += (len(_flat(a)) - len(fa)) + (len(_flat(b)) - len(fb))
        kdiff += len(set(fa) ^ set(fb))
        for k in set(fa) & set(fb):
            va, vb = fa[k], fb[k]
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                d = abs(float(va) - float(vb))
                if d > max_d:
                    max_d, max_f = d, f"{k}@t{i}"
            elif va != vb:
                return False, f"trade {i}: campo {k} {va!r}→{vb!r} DIVERSO"
    d_net = abs(sum(float(t.get("pnl_pct_net", 0.0)) for t in tr)
                - sum(float(t.get("pnl_pct_net", 0.0)) for t in tc))
    ok = (max_d <= eps) and (d_net <= eps) and (kdiff == 0)
    row = (f"n={len(tr)} Δnet={d_net:.3e} maxΔcampo={max_d:.3e} ({max_f})"
           + (f" chiavi±={kdiff}" if kdiff else "")
           + (f" postproc-ignorate={n_ignored}" if n_ignored else ""))
    return ok, row


def _net_of_cert(payload: Dict[str, Any]) -> Tuple[float, int]:
    """(totale, n_trade) del certificato, su ``pnl_pct_net``.

    Deliberatamente NON la convenzione sized-fallback-net di preflight_live:
    il harness dello sweep rigioca col sizing in ombra, che potrebbe lasciare
    chiavi sized nei payload intermedi, e lo sweep RIFIUTA gli asset col
    sizing adottato (guard in main) — quindi il confronto onesto fra
    incumbent e candidati è sul P&L non dimensionato, sempre."""
    trades = payload.get("trades", payload) if isinstance(payload, dict) else payload
    tot = sum(float(t.get("pnl_pct_net", 0.0)) for t in trades)
    return tot, len(trades)


def _active_forbidden_procs() -> List[str]:
    """Processi di pipeline attivi che vietano l'esecuzione reale."""
    found: List[str] = []
    for pat in _FORBIDDEN_PROCS:
        try:
            out = subprocess.run(["pgrep", "-af", pat], capture_output=True,
                                 text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if out.returncode == 0 and out.stdout.strip():
            found.extend(line for line in out.stdout.strip().splitlines()
                         if "sweep_side_quantile" not in line)
    return found


# ───────────────────────────── contesto run ─────────────────────────────────

@dataclass
class RunCtx:
    """Stato per-run: artefatto incumbent + popolazione di calibrazione."""
    run_dir: Path
    tid: str
    month: str
    artifact: Dict[str, Any]
    q_cfg: float
    target: Optional[int]
    bp: pd.Series
    sp: pd.Series
    source: str                      # 'oos_frame' | 'is_events_bootstrap'
    frame_last_bar: Optional[str]
    reproduces_incumbent: bool = field(default=False)

    @property
    def art_path(self) -> Path:
        return self.run_dir / ARTIFACT_REL

    @property
    def proll_path(self) -> Path:
        return self.run_dir / PROLL_REL

    @property
    def cert_path(self) -> Path:
        return self.run_dir / CERT_REL

    @property
    def zip_path(self) -> Path:
        return self.run_dir / ZIP_REL


def _resolve_runs_root(asset: str) -> Path:
    """Radice dei run dall'overlay asset (pattern di policy_sweep.py)."""
    from algorithm.assets.asset_config import load_asset_config
    from algorithm.storage.artifact_resolver import set_active_runs_root
    acfg = load_asset_config(asset)
    rel = (acfg.get("paths") or {}).get("runs_root")
    if not rel:
        raise RuntimeError(f"{asset}: overlay senza paths.runs_root")
    set_active_runs_root(rel)
    root = ROOT / rel
    if not root.is_dir():
        raise RuntimeError(f"{asset}: runs_root inesistente: {root}")
    if str(rel).rstrip("/") == "storage/runs":
        raise RuntimeError("runs_root=storage/runs è la SSOT di gold spot — "
                           "questo sweep è per gli asset in catena")
    return root


def _load_run_ctx(run_dir: Path) -> RunCtx:
    """Replica ESATTA della logica di caricamento di freeze_run (non modificata):
    stesso ordine di preferenza (frame OOS con prob del modello corrente →
    bootstrap dagli eventi IS), stessi guard, stessa funzione canonica a valle.
    """
    cfg = _read_json(run_dir / "config" / "global_config.json")
    cal = cfg.get("oos_calibrated_thresholds") or {}
    if not cal.get("enabled", False):
        raise RuntimeError(f"{run_dir.name}: oos_calibrated_thresholds "
                           f"disabilitato — run fuori dalla semantica FIX F, "
                           f"lo sweep non lo può trattare")
    art_path = run_dir / ARTIFACT_REL
    if not art_path.exists():
        raise RuntimeError(f"{run_dir.name}: manca {ARTIFACT_REL} — FIX F lo "
                           f"esige (assente = errore duro), catena incoerente")
    artifact = _read_json(art_path)
    q_cfg = float(cal.get("orchestrator_quantile", cal.get("side_quantile", 0.70)))
    target = cal.get("target_signals_per_side", None)

    frame_path = run_dir / FRAME_REL
    df = None
    if frame_path.exists():
        try:
            df = pd.read_csv(frame_path)
        except (OSError, pd.errors.ParserError) as exc:
            raise RuntimeError(f"{run_dir.name}: frame OOS illeggibile: {exc}") from exc
    have_probs = (df is not None and
                  all(c in df.columns for c in ("lstm_buy_prob", "lstm_sell_prob")))
    probs_current = (_fot._stored_probs_are_from_current_model(run_dir)
                     if have_probs else False)
    if have_probs and probs_current:
        bp, sp = select_side_event_probs(df)
        source = "oos_frame"
    else:
        bp, sp = _fot._is_event_probs(run_dir)   # assente = errore duro (canonico)
        source = "is_events_bootstrap"
    last_bar = (str(df["timestamp"].iloc[-1])
                if df is not None and "timestamp" in df else None)

    ctx = RunCtx(run_dir=run_dir, tid=run_dir.name, month=_month_of(run_dir.name),
                 artifact=artifact, q_cfg=q_cfg, target=target,
                 bp=bp, sp=sp, source=source, frame_last_bar=last_bar)

    # Cancello di popolazione: la stessa strada, al quantile incumbent, DEVE
    # riprodurre l'artefatto sul disco (buy/sell_conf e taglie identici).
    # Se non lo fa, la popolazione è driftata e ogni margine sarebbe
    # mele-contro-arance: errore, non warning.
    thr = compute_side_thresholds(bp, sp, quantile=float(artifact["quantile"]),
                                  target_per_side=target)
    ctx.reproduces_incumbent = (
        thr.get("buy_conf") == artifact.get("buy_conf")
        and thr.get("sell_conf") == artifact.get("sell_conf")
        and int(len(bp)) == int((artifact.get("population") or {}).get("n_buy", -1))
        and int(len(sp)) == int((artifact.get("population") or {}).get("n_sell", -1))
        and source == (artifact.get("provenance") or {}).get("population_source"))
    return ctx


def _discover_runs(root: Path) -> List[Path]:
    """Run del replay: quelli con frame OOS — stessa selezione di
    regenerate_chain_certificates (csv O zip), con guardia di coerenza:
    l'annotazione ri-esegue solo i run col CSV, quindi un run zip-only
    mischierebbe annotazioni vecchie e nuove → errore duro."""
    runs = sorted(d for d in root.glob("train_*")
                  if d.is_dir() and _fot.RUN_RE.match(d.name)
                  and ((d / FRAME_REL).exists() or (d / ZIP_REL).exists()))
    zip_only = [d.name for d in runs if not (d / FRAME_REL).exists()]
    if zip_only:
        raise RuntimeError(
            f"run con zip ma senza CSV pulito (non ri-annotabili, il replay "
            f"mischierebbe soglie diverse): {zip_only}")
    if not runs:
        raise RuntimeError(f"nessun run con frame OOS sotto {root}")
    return runs


# ───────────────────────── artefatto candidato ──────────────────────────────

def _candidate_payload(ctx: RunCtx, q: float) -> Dict[str, Any]:
    """Artefatto soglie per il quantile candidato — stesso schema v1 di
    freeze_orchestrator_thresholds, provenienza marcata TEMPORANEA."""
    thr = compute_side_thresholds(ctx.bp, ctx.sp, quantile=q,
                                  target_per_side=ctx.target)
    return {
        "schema": "orchestrator_thresholds_v1",
        "train_id": ctx.tid,
        "buy_conf": thr.get("buy_conf"),
        "sell_conf": thr.get("sell_conf"),
        "quantile": q,
        "target_per_side": ctx.target,
        "population": {"n_buy": int(len(ctx.bp)), "n_sell": int(len(ctx.sp))},
        "provisional": True,
        "provenance": {
            "population_source": ctx.source,
            "source_frame": (str(ctx.run_dir / "4_lstm_events_thresholded.csv")
                             if ctx.source == "is_events_bootstrap"
                             else str(ctx.run_dir / FRAME_REL)),
            "frame_last_bar": ctx.frame_last_bar,
            "frozen_at": datetime.now(timezone.utc).isoformat(),
            "note": (f"TEMPORANEO — sweep P1-bis side_quantile q={q} "
                     f"(sweep_side_quantile.py, {PROTOCOL_REF}). L'incumbent "
                     f"è nel file affiancato {BACKUP_SUFFIX} e va ripristinato "
                     f"dalla fase RESTORE dello sweep."),
        },
    }


# ───────────────────────────── subprocess ───────────────────────────────────

def _annotate_freeze_replay(asset: str, w: int, log_dir: Path, tag: str) -> None:
    """La sequenza canonica della fase 4 (run_full_pipeline stadi 5 → 7 → 9):
    annota (consuma l'artefatto soglie corrente), RICONGELA il seed P-ROLL
    sullo stream annotato (freeze_proll_state riscrive proll_state.json:
    senza, il replay di un candidato userebbe il seed di un'altra
    annotazione), rigioca i certificati oos/trades.json."""
    for name, cmd in (
        (f"{tag}_annotate",
         [PY, "scripts/annotate_oos_frames.py", "--asset", asset, "--force"]),
        (f"{tag}_freeze_proll",
         [PY, "scripts/freeze_proll_state.py", "--asset", asset,
          "--w", str(w)]),
        (f"{tag}_replay",
         [PY, "scripts/regenerate_chain_certificates.py", "--asset", asset]),
    ):
        log_path = log_dir / f"{name}.log"
        log.info("  → %s (log: %s)", " ".join(cmd[1:]), log_path)
        try:
            with log_path.open("w") as f:
                rc = subprocess.run(cmd, cwd=ROOT, stdout=f,
                                    stderr=subprocess.STDOUT).returncode
        except OSError as exc:
            raise RuntimeError(f"{name}: impossibile eseguire {cmd}: {exc}") from exc
        if rc != 0:
            tail = ""
            try:
                tail = "\n".join(log_path.read_text().splitlines()[-8:])
            except OSError:
                pass
            raise RuntimeError(f"{name} FALLITO (rc={rc}) — {log_path}\n{tail}")


def _collect_certs(runs: List[RunCtx]) -> Dict[str, Dict[str, Any]]:
    """Totali mensili dai certificati correnti (convenzione pnl_pct_sized →
    fallback pnl_pct_net, come preflight_live)."""
    out: Dict[str, Dict[str, Any]] = {}
    for ctx in runs:
        payload = _read_json(ctx.cert_path)
        net, n = _net_of_cert(payload)
        out[ctx.month] = {"net": round(net, 6), "n_trades": n}
    return out


# ───────────────────────────── fasi a / c ───────────────────────────────────

def _backup_paths(ctx: RunCtx) -> Dict[str, Tuple[Path, Path]]:
    """(originale, backup) per i tre artefatti protetti del run."""
    return {
        "thresholds": (ctx.art_path, ctx.art_path.parent /
                       (ctx.art_path.name + BACKUP_SUFFIX)),
        "proll": (ctx.proll_path, ctx.proll_path.parent /
                  (ctx.proll_path.name + BACKUP_SUFFIX)),
        "cert": (ctx.cert_path, ctx.cert_path.parent /
                 (ctx.cert_path.name + BACKUP_SUFFIX)),
        "zip": (ctx.zip_path, ctx.zip_path.parent /
                (ctx.zip_path.name + BACKUP_SUFFIX)),
    }


def phase_backup(runs: List[RunCtx]) -> None:
    """Fase (a): backup affiancati. Un backup preesistente = run precedente
    non ripulito → errore duro PRIMA di toccare qualsiasi cosa."""
    stale = [str(b) for ctx in runs
             for _, b in _backup_paths(ctx).values() if b.exists()]
    if stale:
        raise RuntimeError(
            "backup già presenti (run precedente non ripulito — ripristinare "
            "o rimuovere a mano prima di rilanciare):\n  " + "\n  ".join(stale))
    for ctx in runs:
        for kind, (orig, bak) in _backup_paths(ctx).items():
            if not orig.exists():
                raise RuntimeError(f"{ctx.tid}: manca {orig} — catena incompleta, "
                                   f"niente sweep")
            try:
                shutil.copy2(orig, bak)
            except OSError as exc:
                raise RuntimeError(f"{ctx.tid}: backup {kind} fallito: {exc}") from exc
        log.info("  backup ✅ %s (soglie + certificato + zip)", ctx.tid)


def _restore_bytes_from_backups(runs: List[RunCtx]) -> None:
    """Ripristino d'emergenza: rimette i BYTE originali (soglie, certificato,
    zip) dai backup, senza rimuovere i backup."""
    for ctx in runs:
        for kind, (orig, bak) in _backup_paths(ctx).items():
            if bak.exists():
                try:
                    shutil.copy2(bak, orig)
                except OSError as exc:
                    log.error("%s: ripristino %s FALLITO: %s — copia a mano "
                              "%s → %s", ctx.tid, kind, exc, bak, orig)


def _compare_certs_to_backup(runs: List[RunCtx]) -> Tuple[List[str], List[str]]:
    """Comparatore di RIPRODUZIONE contro i backup di fase (a).

    Ritorna (run non riprodotti, tabella per-mese dei Δ in notazione
    scientifica). n_trade e campi strutturali esatti; numerici entro
    EPS_REPRO (dottrina in testa: MAI uguaglianza esatta su float
    ricalcolati — il falso allarme 13/13 del primo run reale)."""
    bad: List[str] = []
    table: List[str] = []
    for ctx in runs:
        bak = ctx.cert_path.parent / (ctx.cert_path.name + BACKUP_SUFFIX)
        ok, row = _repro_diff_month(_read_json(ctx.cert_path), _read_json(bak))
        table.append(f"  {ctx.month}: {row} → "
                     f"{'riprodotto ✅' if ok else '❌ NON riprodotto'}")
        if not ok:
            bad.append(ctx.tid)
    return bad, table


def _byte_identical(a: Path, b: Path) -> bool:
    """Confronto ESATTO byte-per-byte (per il ripristino: zero ricalcolo)."""
    try:
        return a.read_bytes() == b.read_bytes()
    except OSError as exc:
        raise RuntimeError(f"confronto byte fallito {a} vs {b}: {exc}") from exc


def phase_restore(asset: str, w: int, runs: List[RunCtx], log_dir: Path,
                  skip_check: bool) -> None:
    """Fase (c): soglie e seed P-ROLL incumbent al loro posto, ri-annotazione
    + ricongelamento + replay, verifica di RIPRODUZIONE contro i backup di
    fase (a), poi ritorno ai BYTE originali (certificati e zip) con verifica
    ESATTA — due comparatori, due domande."""
    for ctx in runs:
        for kind in ("thresholds", "proll"):
            orig, bak = _backup_paths(ctx)[kind]
            if not bak.exists():
                raise RuntimeError(f"{ctx.tid}: backup {kind} sparito ({bak}) — "
                                   f"stato irrecuperabile automaticamente")
            os.replace(bak, orig)
    log.info("soglie + seed P-ROLL incumbent ripristinati su %d run — "
             "ri-annotazione di verifica", len(runs))
    _annotate_freeze_replay(asset, w, log_dir, "restore")

    if not skip_check:
        bad, table = _compare_certs_to_backup(runs)
        log.info("riproduzione post-restore (Δ in notazione scientifica, "
                 "eps=%.0e):\n%s", EPS_REPRO, "\n".join(table))
        if bad:
            _restore_bytes_from_backups(runs)
            raise SystemExit(
                "CONTAMINAZIONE: dopo il ripristino degli incumbent la "
                f"rigenerazione NON riproduce i certificati di partenza "
                f"(eps={EPS_REPRO:.0e}) sui run: {bad}. I byte originali sono "
                f"stati rimessi al loro posto dai backup ({BACKUP_SUFFIX}, "
                "lasciati su disco per l'indagine). La catena NON va "
                "considerata valida finché verify_fixed_point e "
                "preflight_chain non ripassano. Exit 1.")
    else:
        log.warning("--skip-restore-check: VERIFICA DI RIPRODUZIONE SALTATA "
                    "su richiesta esplicita.")

    # Stato finale = BYTE originali di fase (a): la rigenerazione di verifica
    # ricalcola float (e lo zip porta timestamp interni) — l'unico stato
    # davvero identico al pre-sweep sono i byte salvati. Comparatore ESATTO.
    for ctx in runs:
        for kind in ("cert", "zip"):
            orig, bak = _backup_paths(ctx)[kind]
            if not bak.exists():
                raise RuntimeError(f"{ctx.tid}: backup {kind} sparito ({bak})")
            shutil.copy2(bak, orig)
            if not _byte_identical(orig, bak):
                raise SystemExit(f"ripristino byte NON riuscito su {orig} — "
                                 f"backup lasciati su disco. Exit 1.")
    if skip_check:
        log.warning("byte originali rimessi al loro posto; i backup restano "
                    "su disco (%s): verificarli e rimuoverli A MANO.",
                    BACKUP_SUFFIX)
        return
    for ctx in runs:
        for kind in ("cert", "zip"):
            _, bak = _backup_paths(ctx)[kind]
            bak.unlink(missing_ok=True)
    log.info("RESTORE ✅ riproduzione entro eps su %d/%d run, byte originali "
             "ripristinati e verificati ESATTI — backup ripuliti",
             len(runs), len(runs))


# ───────────────────────────── verdetto §5 ──────────────────────────────────

def _bootstrap_verdict(months: List[str], inc_by_month: Dict[str, float],
                       cand_by_month: Dict[float, Dict[str, float]],
                       grid: List[float], q_inc: float) -> Dict[str, Any]:
    """Protocollo §5 P1-bis + null-di-ricerca §6-bis.

    - margine osservato per cella = Σ_mesi (candidato − incumbent);
    - IC95: block-bootstrap mensile del margine del vincitore
      (N_BOOT resample, seed BOOT_SEED, blocchi = mesi con reinserimento);
    - null-di-ricerca (§6-bis): sugli STESSI resample, delta mensili CENTRATI
      per cella (media della cella sottratta → nessun edge per costruzione,
      varianza e correlazione di griglia preservate), statistica = MASSIMO
      di griglia; il margine osservato del vincitore deve superare il p95 di
      quel massimo — non il p95 della sola cella già selezionata.
    """
    n_m = len(months)
    cands = [q for q in grid if q != q_inc]
    deltas = {q: np.array([cand_by_month[q][m] - inc_by_month[m] for m in months],
                          dtype=np.float64) for q in cands}
    margins = {q: float(d.sum()) for q, d in deltas.items()}
    totals = {q: float(sum(cand_by_month[q][m] for m in months)) for q in cands}
    totals[q_inc] = float(sum(inc_by_month[m] for m in months))

    winner_q = max(totals, key=lambda q: totals[q])
    verdict: Dict[str, Any] = {
        "grid": grid, "incumbent_q": q_inc, "months": months,
        "n_months": n_m,
        "totals": {f"{q:g}": round(t, 4) for q, t in sorted(totals.items())},
        "margins_vs_incumbent": {f"{q:g}": round(m, 4)
                                 for q, m in sorted(margins.items())},
        "winner_q": winner_q,
        "bootstrap": {"n_resamples": N_BOOT, "seed": BOOT_SEED,
                      "block": "month"},
        "per_side_rule": ("§5: una scelta per-lato (BUY≠SELL) vale 2 parametri "
                          "— questa v1 valuta SOLO il quantile unico per "
                          "entrambi i lati, la regola non è esercitata"),
        "protocol": PROTOCOL_REF,
    }
    if n_m != 13:
        verdict["note_months"] = (f"protocollo congelato su 13 mesi, misurati "
                                  f"{n_m}: soglia economica {MARGIN_MIN_ADOPT} "
                                  f"applicata invariata")
    if winner_q == q_inc:
        verdict.update({"adopt": False,
                        "reason": "l'incumbent è il massimo della griglia: "
                                  "nessun candidato lo batte"})
        return verdict

    rng = np.random.default_rng(BOOT_SEED)
    idx = rng.integers(0, n_m, size=(N_BOOT, n_m))
    d_w = deltas[winner_q]
    boot_w = d_w[idx].sum(axis=1)
    ic95 = [float(np.percentile(boot_w, 2.5)), float(np.percentile(boot_w, 97.5))]

    centered = np.stack([deltas[q] - deltas[q].mean() for q in cands])
    null_max = centered[:, idx].sum(axis=2).max(axis=0)   # max di griglia per resample
    null_p95 = float(np.percentile(null_max, 95.0))

    margin_w = margins[winner_q]
    grid_sorted = sorted(grid)
    checks = {
        "margin_ge_5": bool(margin_w >= MARGIN_MIN_ADOPT),
        "ic95_excludes_zero": bool(ic95[0] > 0.0),
        "winner_not_on_border": bool(winner_q not in (grid_sorted[0],
                                                      grid_sorted[-1])),
        "beats_search_null_p95": bool(margin_w > null_p95),
    }
    adopt = all(checks.values())
    reasons = {
        "margin_ge_5": f"margine {margin_w:+.4f} < {MARGIN_MIN_ADOPT} (§5)",
        "ic95_excludes_zero": f"IC95 {ic95} include lo 0 (§5)",
        "winner_not_on_border": f"vincitore q={winner_q:g} al bordo della "
                                f"griglia (§5)",
        "beats_search_null_p95": f"margine {margin_w:+.4f} ≤ p95 del "
                                 f"massimo-di-griglia {null_p95:+.4f} (§6-bis)",
    }
    verdict.update({
        "winner_margin": round(margin_w, 4),
        "winner_ic95": [round(x, 4) for x in ic95],
        "search_null": {
            "stat": "massimo-di-griglia su delta mensili centrati per cella, "
                    "stessi resample di ogni cella",
            "p95": round(null_p95, 4),
            "median": round(float(np.median(null_max)), 4),
        },
        "checks": checks,
        "adopt": adopt,
        "reason": ("tutti i cancelli §5 + null-di-ricerca §6-bis superati"
                   if adopt else
                   "; ".join(reasons[k] for k, ok in checks.items() if not ok)),
    })
    return verdict


# ───────────────────────────── dry-run plan ─────────────────────────────────

def _print_plan(asset: str, root: Path, runs: List[RunCtx], grid: List[float],
                q_inc: float, out_dir: Path, keep_frozen: float,
                w: int) -> None:
    """Piano completo dell'esecuzione reale, senza toccare nulla."""
    cands = [q for q in grid if q != q_inc]
    rel = out_dir.relative_to(ROOT)
    print("═" * 74)
    print(f"PIANO SWEEP side_quantile — asset {asset}  [DRY-RUN: nessuna scrittura]")
    print("═" * 74)
    print(f"protocollo : {PROTOCOL_REF}")
    print(f"runs_root  : {root.relative_to(ROOT)}")
    print(f"griglia    : {', '.join(f'{q:g}' for q in grid)}   "
          f"(incumbent {q_inc:g}, non risimulato: baseline = certificati attuali)")
    print(f"candidati  : {', '.join(f'{q:g}' for q in cands)}")
    print(f"P-ROLL     : keep={keep_frozen:g} W={w} (config congelati, "
          f"uniformi: W passato a freeze_proll_state)")
    print(f"adozione   : margine ≥ +{MARGIN_MIN_ADOPT}/{len(runs)} mesi ∧ IC95 "
          f"block-bootstrap mensile ({N_BOOT} resample, seed {BOOT_SEED}) "
          f"esclude 0 ∧ non-bordo ∧ > p95 del massimo-di-griglia (§6-bis)")
    print(f"comparatori: riproduzione = NUMERICO (n_trade e campi strutturali "
          f"esatti, numerici entro eps={EPS_REPRO:.0e}, Δ stampati in "
          f"notazione scientifica) · ripristino = ESATTO byte-per-byte")
    print(f"\nrun coinvolti ({len(runs)}):")
    for ctx in runs:
        a = ctx.artifact
        print(f"  {ctx.tid}  ({ctx.month})  q_art={a.get('quantile')}  "
              f"buy={a.get('buy_conf'):.4f} sell={a.get('sell_conf'):.4f}  "
              f"pop={ctx.source}  "
              f"riproduzione incumbent {'✅' if ctx.reproduces_incumbent else '❌ BLOCCANTE'}")
    print("\n[a] BACKUP — file che verrebbero creati (errore duro se già presenti):")
    for kind, suffix in (("soglie", ARTIFACT_REL), ("seed P-ROLL", PROLL_REL),
                         ("certificato", CERT_REL), ("zip annotato", ZIP_REL)):
        print(f"  <run>/{suffix}{BACKUP_SUFFIX}   ({kind}, {len(runs)} run)")
    print("\n[a2] CANCELLO 0 — riproduzione baseline (incumbent al loro posto),")
    print("     sequenza canonica fase 4 stadi 5 → 7 → 9:")
    print(f"  {PY} scripts/annotate_oos_frames.py --asset {asset} --force")
    print(f"  {PY} scripts/freeze_proll_state.py --asset {asset} --w {w}")
    print(f"  {PY} scripts/regenerate_chain_certificates.py --asset {asset}")
    print(f"  confronto di RIPRODUZIONE certificati vs backup (eps={EPS_REPRO:.0e}); "
          f"non riprodotti → ripristino byte + exit 1")
    print("\n[b] per ogni candidato q ∈ {" + ", ".join(f"{q:g}" for q in cands) + "}:")
    print(f"  1. riscrittura <run>/{ARTIFACT_REL} con "
          f"compute_side_thresholds(quantile=q) sulla popolazione incumbent "
          f"({len(runs)} run, scrittura atomica)")
    print(f"  2. {PY} scripts/annotate_oos_frames.py --asset {asset} --force")
    print(f"  3. {PY} scripts/freeze_proll_state.py --asset {asset} --w {w}")
    print(f"  4. {PY} scripts/regenerate_chain_certificates.py --asset {asset}")
    print(f"  5. raccolta totali mensili → {rel}/results_q<q>.json")
    print("\n[c] RESTORE:")
    print("  backup soglie + seed P-ROLL → al loro posto (rename), poi di "
          "nuovo la sequenza 5 → 7 → 9")
    print(f"  VERIFICA di riproduzione vs fase (a) (eps={EPS_REPRO:.0e}, "
          f"Δ per mese in notazione scientifica)")
    print("  non riprodotti → exit 1 CONTAMINAZIONE (ripristino byte dai backup)")
    print("  a verifica superata: certificati e zip riportati ai BYTE "
          "originali di fase (a), parità verificata ESATTA, backup rimossi")
    print("  la sola verifica di riproduzione è saltabile con "
          "--skip-restore-check esplicito (backup lasciati su disco)")
    print("\n[d] VERDETTO §5 + §6-bis:")
    print(f"  → {rel}/verdict.json  (griglia, vincitore, IC95, null "
          f"massimo-di-griglia, adopt sì/no con motivo)")
    print(f"  → {rel}/results_q{q_inc:g}.json  (incumbent, dai certificati "
          f"di fase (a))")
    print(f"\nlog subprocess: {rel}/logs/<timestamp>/")
    print("side effect dichiarati dell'annotazione (non ripristinati): "
          "gold_stats.json, sidecar fingerprint del frame")
    procs = _active_forbidden_procs()
    if procs:
        print("\n⚠️  PROCESSI DI PIPELINE ATTIVI (l'esecuzione reale li "
              "rifiuterebbe con errore duro):")
        for p in procs[:6]:
            print(f"    {p}")
    else:
        print("\npipeline ferme: nessun processo vietato attivo ✅")
    bad = [c.tid for c in runs if not c.reproduces_incumbent]
    if bad:
        print(f"\n❌ BLOCCANTE in esecuzione reale: la popolazione non "
              f"riproduce l'artefatto incumbent su: {bad}")
        print("   (drift di popolazione: ogni margine sarebbe mele-contro-arance)")
    else:
        print(f"\nverifica popolazione (read-only): {len(runs)}/{len(runs)} run "
              f"riproducono ESATTAMENTE l'artefatto incumbent al quantile "
              f"incumbent ✅")
    print("\nDRY-RUN: nessun file toccato. Esecuzione reale:")
    print(f"  venv/bin/python scripts/sweep_side_quantile.py --asset {asset}")


# ───────────────────────────── main ─────────────────────────────────────────

def main() -> int:
    """Entry point. Ritorna 0 (verdetto scritto o dry-run), 1 (CONTAMINAZIONE /
    harness non riproduce la baseline), 2 (stato o argomenti invalidi)."""
    ap = argparse.ArgumentParser(
        description="Sweep P1-bis del livello di quantile delle soglie per-lato "
                    "(protocollo congelato: " + PROTOCOL_REF + ")",
        epilog="Esempio: venv/bin/python scripts/sweep_side_quantile.py "
               "--asset btc --dry-run")
    ap.add_argument("--asset", required=True,
                    help="asset in catena (gold_mgc, btc — NON gold spot)")
    ap.add_argument("--quantiles", default=GRID_DEFAULT,
                    help=f"griglia side_quantile, default {GRID_DEFAULT} (§5)")
    ap.add_argument("--dry-run", action="store_true",
                    help="stampa il piano completo senza toccare nulla")
    ap.add_argument("--skip-restore-check", action="store_true", default=False,
                    help="salta la SOLA verifica di identità post-restore "
                         "(esplicito e sconsigliato: i backup restano su disco)")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.asset == "gold":
        log.error("gold spot ha il suo meccanismo (buy/sell_config, storage/runs) "
                  "— questo sweep è per gli asset in catena")
        return 2
    try:
        grid = sorted({round(float(x), 6) for x in args.quantiles.split(",")})
    except ValueError as exc:
        log.error("--quantiles non parsabile: %s", exc)
        return 2
    if any(not (0.0 < q < 1.0) for q in grid):
        log.error("quantili fuori da (0,1): %s", grid)
        return 2

    try:
        root = _resolve_runs_root(args.asset)
        run_dirs = _discover_runs(root)
        runs = [_load_run_ctx(d) for d in run_dirs]
    except (RuntimeError, FileNotFoundError, ValueError) as exc:
        log.error("%s", exc)
        return 2

    # Limiti dichiarati del harness v1 (rifiuto esplicito, mai misura sbagliata):
    #  - sizing ADOTTATO: i certificati porterebbero pnl_pct_sized applicato,
    #    che il replay nudo non riproduce e il confronto/totali non trattano;
    #  - X3 ADOTTATO: x3_state.json è congelato sul ledger della catena
    #    incumbent; per un candidato andrebbe ricongelato in ordine
    #    cronologico (rebuild_chain_interleaved) — stessa specie del seed
    #    P-ROLL, ma il harness v1 non lo implementa.
    gv_path = root / "gbm_validation.json"
    if gv_path.exists():
        gv = _read_json(gv_path)
        if (gv.get("sizing") or {}).get("adopt"):
            log.error("%s: sizing ADOTTATO (%s) — harness v1 non supportato, "
                      "vedi limite dichiarato nel docstring", args.asset, gv_path)
            return 2
    x3_on = [c.tid for c in runs
             if (_read_json(c.run_dir / "config" / "global_config.json")
                 .get("exit_rules") or {}).get("x3_enabled")]
    if x3_on:
        log.error("%s: X3 acceso nei config di %s — per i candidati "
                  "x3_state.json andrebbe ricongelato via "
                  "rebuild_chain_interleaved (harness v1 non lo implementa). "
                  "Rifiuto esplicito.", args.asset, x3_on)
        return 2

    # incumbent: unico e uniforme (config ≡ artefatto, stesso valore ovunque)
    q_set = {round(c.q_cfg, 6) for c in runs} | \
            {round(float(c.artifact["quantile"]), 6) for c in runs}
    if len(q_set) != 1:
        log.error("quantile incumbent NON uniforme fra run/config/artefatti: %s "
                  "— catena incoerente, sistemare prima dello sweep", sorted(q_set))
        return 2
    q_inc = q_set.pop()
    if q_inc not in grid:
        log.error("incumbent q=%g fuori dalla griglia %s: il protocollo §5 "
                  "confronta contro l'incumbent DENTRO la griglia", q_inc, grid)
        return 2
    candidates = [q for q in grid if q != q_inc]
    if not candidates:
        log.error("griglia senza candidati oltre l'incumbent: %s", grid)
        return 2

    # W della finestra P-ROLL dai config dei run (uniforme): serve a
    # freeze_proll_state (stadio 7), che va rieseguito dopo OGNI annotazione
    # perché il seed è funzione dello stream annotato. Catena spenta
    # (keep=0/W=0) = stato inatteso per uno sweep sui certificati di catena.
    try:
        kw = set()
        for ctx in runs:
            ef = (_read_json(ctx.run_dir / "config" / "global_config.json")
                  .get("edge_filters") or {})
            kw.add((float(ef.get("score_roll_keep_frac") or 0.0),
                    int(ef.get("score_roll_w") or 0)))
    except RuntimeError as exc:
        log.error("%s", exc)
        return 2
    if len(kw) != 1:
        log.error("keep/W P-ROLL NON uniformi fra i run: %s — catena "
                  "incoerente, sistemare prima dello sweep", sorted(kw))
        return 2
    keep_frozen, w = kw.pop()
    if not (0.0 < keep_frozen < 1.0) or w <= 0:
        log.error("catena P-ROLL spenta nei config (keep=%s W=%s): questo "
                  "sweep misura la catena accesa — stato inatteso",
                  keep_frozen, w)
        return 2

    out_dir = ROOT / "storage" / "research" / "quantile_sweep" / args.asset

    if args.dry_run:
        _print_plan(args.asset, root, runs, grid, q_inc, out_dir,
                    keep_frozen, w)
        return 0

    # ── esecuzione reale ────────────────────────────────────────────────────
    bad_pop = [c.tid for c in runs if not c.reproduces_incumbent]
    if bad_pop:
        log.error("la popolazione non riproduce l'artefatto incumbent su %s — "
                  "drift di popolazione, sweep NON eseguibile", bad_pop)
        return 2
    procs = _active_forbidden_procs()
    if procs:
        log.error("pipeline NON ferme — processi attivi:\n  %s\nQuesto sweep "
                  "muta artefatti di catena: fermarli (chiedendo all'utente) "
                  "prima di rilanciare.", "\n  ".join(procs[:6]))
        return 2

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = out_dir / "logs" / ts
    try:
        log_dir.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        log.error("impossibile creare %s: %s", log_dir, exc)
        return 2

    months = [c.month for c in runs]
    backups_created = False
    restore_completed = False
    try:
        log.info("[a] BACKUP incumbent (%d run)", len(runs))
        phase_backup(runs)
        backups_created = True
        inc_by_month_full = _collect_certs(runs)   # baseline = certificati attuali

        log.info("[a2] CANCELLO 0 — il harness riproduce la baseline?")
        _annotate_freeze_replay(args.asset, w, log_dir, "gate0")
        bad, table = _compare_certs_to_backup(runs)
        log.info("riproduzione baseline (Δ in notazione scientifica, "
                 "eps=%.0e):\n%s", EPS_REPRO, "\n".join(table))
        if bad:
            _restore_bytes_from_backups(runs)
            log.error("il harness annotazione+seed+replay NON riproduce i "
                      "certificati correnti (eps=%.0e) su %s (catena "
                      "costruita per un'altra strada? X3 interlacciato? "
                      "sizing?). Byte ripristinati dai backup (%s, lasciati "
                      "su disco). Sweep NON eseguibile con questo harness.",
                      EPS_REPRO, bad, BACKUP_SUFFIX)
            return 1
        log.info("cancello 0 ✅ — baseline riprodotta entro eps=%.0e",
                 EPS_REPRO)

        results_paths: Dict[float, Path] = {}
        cand_by_month: Dict[float, Dict[str, float]] = {}
        for q in candidates:
            log.info("[b] candidato q=%g — riscrittura soglie su %d run",
                     q, len(runs))
            thr_by_run: Dict[str, Dict[str, Any]] = {}
            for ctx in runs:
                payload = _candidate_payload(ctx, q)
                _atomic_write_json(ctx.art_path, payload)
                thr_by_run[ctx.tid] = {"buy_conf": payload["buy_conf"],
                                       "sell_conf": payload["sell_conf"]}
            _annotate_freeze_replay(args.asset, w, log_dir, f"q{q:g}")
            by_month = _collect_certs(runs)
            cand_by_month[q] = {m: v["net"] for m, v in by_month.items()}
            nets = list(cand_by_month[q].values())
            res = {
                "asset": args.asset, "side_quantile": q,
                "incumbent_q": q_inc, "protocol": PROTOCOL_REF,
                "by_month": by_month,
                "total": round(sum(nets), 4),
                "pos": int(sum(v > 0 for v in nets)),
                "worst": round(min(nets), 4),
                "thresholds_by_run": thr_by_run,
                "generated_utc": datetime.now(timezone.utc).isoformat(
                    timespec="seconds"),
            }
            out_dir.mkdir(parents=True, exist_ok=True)
            p = out_dir / f"results_q{q:g}.json"
            _atomic_write_json(p, res)
            results_paths[q] = p
            log.info("  q=%g: totale %+.4f · %d/%d · peggiore %+.4f → %s",
                     q, res["total"], res["pos"], len(nets), res["worst"],
                     p.relative_to(ROOT))

        log.info("[c] RESTORE incumbent + verifica di riproduzione")
        phase_restore(args.asset, w, runs, log_dir, args.skip_restore_check)
        restore_completed = True

        # incumbent nel formato dei risultati (dai certificati di fase a)
        inc_nets = {m: v["net"] for m, v in inc_by_month_full.items()}
        _atomic_write_json(out_dir / f"results_q{q_inc:g}.json", {
            "asset": args.asset, "side_quantile": q_inc, "incumbent": True,
            "protocol": PROTOCOL_REF,
            "by_month": inc_by_month_full,
            "total": round(sum(inc_nets.values()), 4),
            "pos": int(sum(v > 0 for v in inc_nets.values())),
            "worst": round(min(inc_nets.values()), 4),
            "source": "certificati correnti salvati in fase (a) — non risimulato",
            "generated_utc": datetime.now(timezone.utc).isoformat(
                timespec="seconds"),
        })

        log.info("[d] VERDETTO §5 + §6-bis")
        verdict = _bootstrap_verdict(months, inc_nets, cand_by_month, grid, q_inc)
        verdict["asset"] = args.asset
        verdict["results_files"] = {f"{q:g}": str(p.relative_to(ROOT))
                                    for q, p in results_paths.items()}
        verdict["skip_restore_check"] = bool(args.skip_restore_check)
        verdict["generated_utc"] = datetime.now(timezone.utc).isoformat(
            timespec="seconds")
        vpath = out_dir / "verdict.json"
        _atomic_write_json(vpath, verdict)
        log.info("verdetto: adopt=%s — %s → %s", verdict.get("adopt"),
                 verdict.get("reason"), vpath.relative_to(ROOT))
        log.info("promemoria: rieseguire i cancelli di catena "
                 "(verify_fixed_point --asset %s, preflight_chain --asset %s "
                 "--full) prima di considerare buona la catena.",
                 args.asset, args.asset)
        return 0
    except SystemExit:
        raise
    except (RuntimeError, OSError, KeyboardInterrupt) as exc:
        log.error("interrotto: %s", exc)
        return 1
    finally:
        if backups_created and not restore_completed:
            log.warning("uscita senza restore completato — ripristino "
                        "d'emergenza dei byte originali dai backup")
            _restore_bytes_from_backups(runs)
            log.warning("byte ripristinati; i backup %s restano su disco. "
                        "Verificare con verify_fixed_point/preflight_chain e "
                        "poi rimuoverli a mano.", BACKUP_SUFFIX)


if __name__ == "__main__":
    sys.exit(main())
