#!/usr/bin/env python
"""Costruisce i run GOLD su MGC (dati IBKR) — step 1→3: raw, features, labels.

Deliverable di M3/M5. Rigenera da zero, per ogni mese, gli artefatti che l'analisi
dei target e il retrain LSTM consumeranno:

    storage/runs_gold_mgc/<train_id>/1_raw.csv        raw OHLCV + volume/bar_count/wap
                                    2_features.csv    +65 colonne (34 whitelist incluse)
                                    3_labels.csv      pivot, direzione, target multitask

**Non tocca `storage/runs/`.** Quello è il certificato — 13 run, 3.881 trade, z=+9,06 —
ed è il metro contro cui il sistema nuovo va giudicato. Scriverci dentro cancellerebbe
il confronto. L'overlay `config/assets/gold_mgc.json` instrada `runs_root` altrove e
`load_asset_config` alza un errore duro se qualcuno lo riporta su `storage/runs`.

**Sorgente**: `storage/data/gold_ibkr/mgc_1min_stitched.csv` — 831k barre, 29 mesi, 11
contratti cuciti con roll dal volume e test di continuità superato. Nessuna rete: il
fetch remoto è stato rimosso il 2026-07-26.

**Perché solo fino alle label**: i target LSTM sono da ridefinire (M4-bis) e le feature
nuove da `bar_count`/`wap` sono da validare (M4). Addestrare adesso significherebbe
buttare il lavoro appena quei due passi cambiano gli input. Le label invece non
dipendono da nessuno dei due, quindi sono già definitive.

Uso::

    venv/bin/python scripts/build_gold_mgc_runs.py --dry-run     # piano, non scrive
    venv/bin/python scripts/build_gold_mgc_runs.py               # riprende i mancanti
    venv/bin/python scripts/build_gold_mgc_runs.py --fresh       # azzera e rifà tutto
"""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LOG = logging.getLogger("build_mgc")
ROOT = Path(__file__).resolve().parents[1]
VENV_PY = ROOT / "venv/bin/python"
# 01/09/2026: reso GENERICO. Era cablato su gold_mgc (asset, radice, sorgente e
# lista mesi costanti): per un asset nuovo si sarebbe dovuto copiare lo script,
# che e' il modo in cui nascono due strade per la stessa cosa. Ora asset,
# radice e sorgente vengono dall'overlay, e i mesi si derivano dai dati.
import json as _json_cfg
import sys as _sys_cfg
_ASSET_CLI = "gold_mgc"
for _i, _a in enumerate(_sys_cfg.argv):
    if _a == "--asset" and _i + 1 < len(_sys_cfg.argv):
        _ASSET_CLI = _sys_cfg.argv[_i + 1]
ASSET = _ASSET_CLI
_OV = ROOT / f"config/assets/{ASSET}.json"
if not _OV.exists():
    raise SystemExit(f"overlay assente: {_OV} — un asset senza overlay non si costruisce")
_OVJ = _json_cfg.loads(_OV.read_text())
RUNS_ROOT = ROOT / _OVJ["paths"]["runs_root"]
SOURCE_CSV = ROOT / _OVJ["paths"]["data_csv"]
CFG_DIR = ROOT / "config/runs"
TEMPLATE = ROOT / "storage/runs/train_20260601_000000/config/global_config.json"
LOG_DIR = RUNS_ROOT / "_logs"

# Gli stessi mesi del certificato, così il confronto è diretto e non serve
# riallineare finestre. La serie MGC ne coprirebbe di più (dal 2024-07), ma mesi
# senza controparte certificata non sono confrontabili.
TRAIN_IDS = [
    "train_20250701_000000", "train_20250801_000000", "train_20250901_000000",
    "train_20251001_000000", "train_20251101_000000", "train_20251201_000000",
    "train_20260101_000000", "train_20260201_000000", "train_20260301_000000",
    "train_20260401_000000", "train_20260501_000000", "train_20260601_000000",
    "train_20260701_000000",
]

STEPS_ON = ["fetch_data", "calculate_features", "generate_labels"]
# --solo-grezzi: semina le run-dir con raw+feature. Le label e il loro sweep
# li fa la fase dati, una volta sola e senza timeout.
STEPS_ON_SOLO_GREZZI = ["fetch_data"]
# Sweep dei parametri di labeling. E' il metodo con cui gold stesso ha prodotto le sue
# label — "swept + frozen per run" (config/assets/gold.json) — quindi un asset nuovo lo
# rifa'. full = 280 trial bayesiani per mese; extended=150, auto=80, quick=15.
# ATTENZIONE — il commento qui sotto e' SUPERATO (verificato 01/09/2026).
# Diceva "DISATTIVATO" mentre la riga `SWEEP_LABELS = True` diceva il contrario:
# il codice contraddiceva il proprio commento. E la ragione addotta non vale
# piu': dall'08/08/2026 i pick dello sweep vengono applicati al config DEL RUN
# tramite `algorithm/labelling/label_picks.apply_picks`, e `auto_apply` governa
# solo la scrittura sulla config CONDIVISA di gold spot. Lo sweep quindi NON si
# butta piu'. Il commento resta come storia, marcato per quello che e'.
#
# [SUPERATO] DISATTIVATO 2026-07-27 — misurato inutile per un asset non-gold.
# gold_train.py:156 forza `auto_apply = False` quando asset != 'gold', per impedire che
# un run non-gold scriva nel config/global_config.json condiviso (gia' successo: SP500
# sovrascrisse gli orari di gold). Ma auto_apply governa TUTTA l'applicazione del
# risultato, non solo la scrittura condivisa: lo sweep calcola 300 trial e li scarta.
# Prova: 6 mesi su 6 hanno densita' pivot IDENTICA al terzo decimale fra la corsa con
# sweep e quella senza (0,531 / 0,517 / 0,264 / 0,386 / 0,499 / 0,576). Costo: ~50 min
# a mese per zero effetto. Riattivare solo dopo aver reso il best config run-scoped.
SWEEP_LABELS = True
SWEEP_LABELS_MODE = "full"
STEPS_OFF = [ "sweep_lstm_pre", "train_lstm", "generate_lstm_predictions",
    "sweep_lstm_threshold", "raw_signals", "filtered_signals", "sweep_signals",
    "generate_signals", "run_backtest", "gbm_dataset", "gbm_labels",
    "sweep_gbm_pre", "gbm", "gbm_predictions", "sweep_gbm_post",
]
ARTIFACTS = ["1_raw.csv", "2_features.csv", "3_labels.csv"]
# In semina (--solo-grezzi) le label non si producono: pretenderle qui
# dichiarerebbe FALLITO un mese riuscito.
ARTIFACTS_SOLO_GREZZI = ["1_raw.csv"]

# Banda del gate di qualità label, ritarata sull'inviluppo che i 13 run di riferimento
# hanno prodotto SU BARRE REALI (0,411%-1,718%). L'originale 0,65-1,20 misurava serie
# spot diluite da barre di weekend fabbricate in frazione crescente (5,0% -> 29,7%):
# su dati reali nemmeno lo spot la rispetterebbe. Avviso, non blocco (strict=false).
GATE_A_LO, GATE_A_HI = 0.41, 1.72


def preflight() -> None:
    """Errore duro su tutto ciò che renderebbe il run non riproducibile."""
    if not VENV_PY.exists():
        raise FileNotFoundError(f"venv assente: {VENV_PY} — mai usare python3 nudo")
    if not SOURCE_CSV.exists():
        raise FileNotFoundError(
            f"sorgente storica assente: {SOURCE_CSV}\n"
            "  generarla con: fetch_ibkr_historical.py --what TRADES && stitch_ibkr_contracts.py")
    if not TEMPLATE.exists():
        raise FileNotFoundError(f"template config assente: {TEMPLATE}")
    overlay = ROOT / f"config/assets/{ASSET}.json"
    if not overlay.exists():
        raise FileNotFoundError(f"overlay asset assente: {overlay}")
    runs_root = json.loads(overlay.read_text()).get("paths", {}).get("runs_root", "")
    if runs_root.rstrip("/") == "storage/runs":
        raise ValueError(
            f"{overlay} ha runs_root='storage/runs': scriverebbe sul CERTIFICATO. "
            "Usare un namespace dedicato.")
    LOG.info("preflight OK — sorgente %s, runs_root %s", SOURCE_CSV.name, runs_root)


def month_start(train_id: str) -> str:
    """train_20260501_000000 -> 2026-05-01 (inizio OOS, l'IS finisce il giorno prima)."""
    return f"{train_id[6:10]}-{train_id[10:12]}-01"


def write_run_config(train_id: str, solo_grezzi: bool = False) -> Path:
    """Config run-scoped: mai lanciare gold_train.py senza (rischio auto-promote)."""
    cfg = json.loads(TEMPLATE.read_text())
    cfg["_comment"] = (
        f"Run config GOLD su MGC (IBKR) — generato da build_gold_mgc_runs.py. "
        f"Step 1-3 soltanto. runs_root namespacato via --asset {ASSET}: "
        f"storage/runs (il certificato) non viene toccato.")
    tr = cfg.setdefault("training", {})
    tr["active_train_id"] = train_id
    tr["freeze"] = False
    pl = tr.setdefault("pipeline", {})
    for k in (STEPS_ON_SOLO_GREZZI if solo_grezzi else STEPS_ON):
        pl[k] = True
    for k in STEPS_OFF:
        pl[k] = False
    if solo_grezzi:
        pl["generate_labels"] = False
    pl["sweep_labeling"] = False if solo_grezzi else SWEEP_LABELS
    pl["sweep_labeling_mode"] = SWEEP_LABELS_MODE
    pl["auto_promote_to_active"] = False
    ga = cfg.setdefault("labelling", {}).setdefault("multiscale", {}).setdefault("gate_a", {})
    ga["density_lo"], ga["density_hi"] = GATE_A_LO, GATE_A_HI
    ga["_comment_recalibrated"] = (
        "Banda su BARRE REALI. L'originale 0,65-1,20 era misurata su serie spot diluite "
        "da barre fabbricate; le label MGC hanno potere discriminante identico "
        "(4,30x vs 4,28x contro entrate casuali). Avviso, non blocco.")
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    p = CFG_DIR / f"{ASSET}_{train_id}.json"
    p.write_text(json.dumps(cfg, indent=2))
    return p


def is_complete(train_id: str, solo_grezzi: bool = False) -> bool:
    d = RUNS_ROOT / train_id
    attesi = ARTIFACTS_SOLO_GREZZI if solo_grezzi else ARTIFACTS
    return all((d / a).exists() and (d / a).stat().st_size > 0 for a in attesi)


def run_one(train_id: str, timeout_s: int, solo_grezzi: bool = False) -> dict[str, Any]:
    cfg = write_run_config(train_id, solo_grezzi=solo_grezzi)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / f"{train_id}.log"
    cmd = [str(VENV_PY), "-u", "legacy_lstm/gold_train.py", "--asset", ASSET,
           "--config", str(cfg.relative_to(ROOT)), "--train-id", train_id,
           "--end-date", month_start(train_id), "--fetch-data", "--verbose"]
    t0 = time.time()
    with log_path.open("w") as fh:
        rc = subprocess.call(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT,
                             timeout=timeout_s)
    dt = time.time() - t0
    ok = rc == 0 and is_complete(train_id, solo_grezzi=solo_grezzi)
    sizes = {a: (RUNS_ROOT / train_id / a).stat().st_size
             for a in ARTIFACTS if (RUNS_ROOT / train_id / a).exists()}
    return {"train_id": train_id, "rc": rc, "ok": ok, "seconds": round(dt, 1),
            "artifacts": sizes, "log": str(log_path.relative_to(ROOT))}


def main() -> int:
    ap = argparse.ArgumentParser(description="Costruisce i run GOLD/MGC, step 1-3")
    ap.add_argument("--fresh", action="store_true",
                    help="azzera storage/runs_gold_mgc e rifà tutto da zero")
    ap.add_argument("--dry-run", action="store_true", help="stampa il piano, non scrive")
    ap.add_argument("--train-ids", nargs="*", default=None,
                    help="default: i mesi ricavati dalla sorgente (primo mese escluso: "
                         "serve come storia per il mese successivo)")
    ap.add_argument("--asset", default=ASSET, help="asset con overlay in config/assets/")
    ap.add_argument("--timeout", type=int, default=5400, help="secondi per run")
    ap.add_argument("--solo-grezzi", action="store_true",
                    help="ferma a raw+feature: nessuna label, nessuno sweep "
                         "(uso: semina delle run-dir)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    # Mesi: se non dichiarati, si derivano dalla SORGENTE dell'asset. Il primo
    # mese non diventa un run — serve come storia al mese successivo (le feature
    # a finestra lunga non esistono sulle prime barre). Errore duro se la
    # sorgente non c'e': un asset senza dati non si costruisce a mano.
    if not args.train_ids:
        import pandas as _pd_ids
        if not SOURCE_CSV.exists():
            raise SystemExit(f"sorgente assente: {SOURCE_CSV}")
        _ts = _pd_ids.to_datetime(
            _pd_ids.read_csv(SOURCE_CSV, usecols=["timestamp"], low_memory=False)["timestamp"],
            utc=True, errors="coerce").dropna()
        # Un run non ha bisogno solo del proprio mese: il training guarda
        # indietro `training.fetch_days` (120). I mesi la cui finestra non e'
        # coperta dalla sorgente NON sono costruibili — misurato su SIL, dove
        # i dati partono dal 21/04/2025 e il primo run tentato chiedeva il
        # 31/12/2024. Si parte dal primo mese interamente coperto.
        import json as _json_fd
        _fd = 120
        try:
            _tpl = _json_fd.loads(TEMPLATE.read_text())
            _fd = int((_tpl.get("training") or {}).get("fetch_days", 120))
        except Exception:
            pass
        _inizio = _ts.min() + _pd_ids.Timedelta(days=_fd)
        _mesi = [m for m in sorted(_ts.dt.strftime("%Y%m").unique())
                 if _pd_ids.Timestamp(f"{m[:4]}-{m[4:]}-01", tz="UTC") >= _inizio]
        if not _mesi:
            raise SystemExit(
                f"sorgente troppo corta: servono almeno {_fd} giorni di storia prima "
                f"del primo mese costruibile (dati da {_ts.min():%Y-%m-%d})")
        args.train_ids = [f"train_{m}01_000000" for m in _mesi]
        logging.info("mesi costruibili: %d (%s -> %s) — esclusi i primi %d giorni "
                     "di storia richiesti dal training",
                     len(args.train_ids), args.train_ids[0][6:12], args.train_ids[-1][6:12], _fd)

    preflight()

    if args.fresh and not args.dry_run:
        if RUNS_ROOT.exists():
            LOG.warning("--fresh: rimuovo %s (%s)", RUNS_ROOT,
                        f"{sum(f.stat().st_size for f in RUNS_ROOT.rglob('*') if f.is_file()) / 1e9:.1f} GB")
            shutil.rmtree(RUNS_ROOT)
        RUNS_ROOT.mkdir(parents=True, exist_ok=True)

    def _fatto(t: str) -> bool:
        # In semina basta il grezzo: le label le fa la fase dati, e pretendere
        # qui `3_labels.csv` rifarebbe ogni mese a ogni ripresa.
        return is_complete(t, solo_grezzi=args.solo_grezzi)

    todo = [t for t in args.train_ids if args.fresh or not _fatto(t)]
    done = [t for t in args.train_ids if t not in todo]
    LOG.info("%d run totali · %d già completi · %d da fare",
             len(args.train_ids), len(done), len(todo))
    if args.dry_run:
        for t in todo:
            LOG.info("  [dry] %s  end-date=%s", t, month_start(t))
        return 0
    if not todo:
        LOG.info("niente da fare")
        return 0

    results = []
    for i, t in enumerate(todo, 1):
        LOG.info("[%d/%d] %s — avvio (end-date %s)", i, len(todo), t, month_start(t))
        try:
            r = run_one(t, args.timeout, solo_grezzi=args.solo_grezzi)
        except subprocess.TimeoutExpired:
            r = {"train_id": t, "rc": -1, "ok": False, "seconds": args.timeout,
                 "artifacts": {}, "log": str(LOG_DIR / f"{t}.log")}
            LOG.error("[%d/%d] %s — TIMEOUT dopo %ds", i, len(todo), t, args.timeout)
        results.append(r)
        if r["ok"]:
            mb = {k: f"{v/1e6:.0f}MB" for k, v in r["artifacts"].items()}
            LOG.info("[%d/%d] %s — OK in %.0fs  %s", i, len(todo), t, r["seconds"], mb)
        else:
            LOG.error("[%d/%d] %s — FALLITO (rc=%s) — log: %s",
                      i, len(todo), t, r["rc"], r["log"])

    ok = [r for r in results if r["ok"]]
    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "asset": ASSET,
        "source": str(SOURCE_CSV.relative_to(ROOT)),
        "runs_root": str(RUNS_ROOT.relative_to(ROOT)),
        "steps": STEPS_ON,
        "gate_a_band": [GATE_A_LO, GATE_A_HI],
        "requested": len(args.train_ids),
        "succeeded": len(ok),
        "failed": [r["train_id"] for r in results if not r["ok"]],
        "runs": results,
    }
    out = RUNS_ROOT / "build_summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2))

    print(f"\n{'train_id':<26} {'esito':>7} {'sec':>7} {'3_labels':>10}")
    for r in results:
        lab = r["artifacts"].get("3_labels.csv")
        print(f"{r['train_id']:<26} {'OK' if r['ok'] else 'FALLITO':>7} {r['seconds']:>7.0f} "
              f"{(f'{lab/1e6:.0f}MB' if lab else '-'):>10}")
    print(f"\n{len(ok)}/{len(results)} completati · riepilogo: {out.relative_to(ROOT)}")
    return 0 if len(ok) == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
