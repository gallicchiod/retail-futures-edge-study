#!/usr/bin/env python
"""Step 0 della delega «feature nuove + dataschema» (17/09/2026): congelamento PRIMA di toccare qualunque cosa.

Tre archivi in sola lettura sotto storage/archive/ (regola di progetto: dati e modelli sotto storage/):
  lstm_pre_20260917/    modelli LSTM di OGNI namespace storage/runs* (pesi, config, calibrazione, manifest, sweep, x3_models,
                        registry/gbm_validation/catastrophe_stop del namespace) — non i CSV di stadio (1_raw…5_signals, oos),
                        che non vengono toccati da questa delega e restano dove sono;
  models_pre_20260917/  campagne ML/GBM (ml_signed, sizing_ml, long_per_asset, l2_gbm, gbm_dynamic, gbm_elite, btc_gbm_diagnosis,
                        metodi alternativi, esplorazioni QUANDO/DOVE) + prereg (research/proposals) + sigilli (docs/prereg_seals)
                        + registry delle strategie + research/runs;
  csv_pre_20260917/     ogni *_1min_stitched.csv con stitch_report.json, i libri dei costi, il certificato datasets_puliti.json.
Ogni file copiato e' verificato sha256 contro l'originale; il manifest e' scritto nell'archivio; poi chmod a-w ricorsivo.
Idempotente: se l'archivio esiste gia' con manifest, rifa' solo la verifica.
"""
from __future__ import annotations

import hashlib, json, shutil, stat, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCH = ROOT / "storage/archive"
DATE = "20260917"
RUN_KEEP_DIRS = ("model", "config", "calibration", "sweep", "label_sweep", "scorecard", "pre_sweep_lstm_v3", "direction_diagnostics")
RUN_KEEP_FILES = ("calibration.json", "manifest.json", "config_snapshot.json", "lstm_pre_best_config.json", "thresholds_by_regime.json",
                  "6_backtest_results.json", "7_audit_result.json")
NS_KEEP_FILES = ("registry.json", "gbm_validation.json", "catastrophe_stop.json", "build_summary.json", "CERTIFICATI_RITIRATI.json")
RESEARCH_DIRS = ("20260915_m6_ml_signed_oro_btc", "sizing_ml", "long_per_asset", "l2_gbm", "gbm_dynamic", "gbm_elite", "btc_gbm_diagnosis",
                 "alt_hmm_regimi", "alt_changepoint_rotture", "alt_changepoint_bocpd_bis", "alt_multiscala_haar",
                 "esplorazione_oro_quando_dove", "esplorazione_btc_quando_dove")


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_tree(src: Path, dst: Path, manifest: dict, filt=None) -> None:
    for p in sorted(src.rglob("*")):
        if not p.is_file() or (filt and not filt(p)):
            continue
        rel = p.relative_to(ROOT); out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        if not out.exists():
            shutil.copy2(p, out)
        h1, h2 = sha(p), sha(out)
        if h1 != h2:
            raise SystemExit(f"COPIA NON IDENTICA: {rel}")
        manifest[str(rel)] = {"sha256": h1, "bytes": p.stat().st_size}


def lstm_filter(p: Path) -> bool:
    parts = p.relative_to(ROOT).parts   # storage / runs_x / train_id / ...
    if len(parts) == 3:
        return parts[2] in NS_KEEP_FILES
    if len(parts) >= 4 and parts[2].startswith("train_"):
        return parts[3] in RUN_KEEP_DIRS or (len(parts) == 4 and parts[3] in RUN_KEEP_FILES)
    return False


def build(name: str, sources: list[tuple[Path, object]]) -> Path:
    dst = ARCH / f"{name}_pre_{DATE}"; mpath = dst / "MANIFEST.sha256.json"
    if mpath.exists():
        m = json.loads(mpath.read_text()); bad = [k for k, v in m["files"].items() if not (dst / k).exists() or sha(dst / k) != v["sha256"]]
        print(f"[{name}] archivio esistente: {len(m['files'])} file, {len(bad)} non verificati")
        if bad:
            raise SystemExit(bad[:5])
        return dst
    manifest: dict = {}
    for src, filt in sources:
        if src.is_dir():
            copy_tree(src, dst, manifest, filt)
        elif src.is_file():
            copy_tree(src.parent, dst, manifest, lambda p, s=src: p == s)
    meta = {"archivio": name, "data": DATE, "generato_utc": datetime.now(timezone.utc).isoformat(), "root": str(ROOT), "n_file": len(manifest),
            "bytes": sum(v["bytes"] for v in manifest.values()), "files": manifest, "sola_lettura": True,
            "nota": "copie bit-identiche (sha256 verificato alla copia); originali NON toccati; l'archivio e' chmod a-w"}
    mpath.write_text(json.dumps(meta, indent=1))
    for p in [*dst.rglob("*"), dst]:
        p.chmod(p.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
    print(f"[{name}] {len(manifest)} file, {meta['bytes']/1e6:.1f} MB → {dst}")
    return dst


def main() -> int:
    ns = sorted(p for p in (ROOT / "storage").glob("runs*") if p.is_dir())
    build("lstm", [(p, lstm_filter) for p in ns])
    research = [(ROOT / "storage/research" / d, None) for d in RESEARCH_DIRS if (ROOT / "storage/research" / d).exists()]
    build("models", research + [(ROOT / "research/proposals", None), (ROOT / "docs/prereg_seals", None), (ROOT / "config/strategies", None),
                                (ROOT / "research/runs", None)])
    csvs = [(p, None) for p in sorted((ROOT / "storage/data").glob("*_ibkr/*_1min_stitched.csv"))]
    reports = [(p, None) for p in sorted((ROOT / "storage/data").glob("*_ibkr/stitch_report.json"))]
    build("csv", csvs + reports + [(ROOT / "config/costs", None), (ROOT / "config/datasets_puliti.json", None), (ROOT / "config/assets", None)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
