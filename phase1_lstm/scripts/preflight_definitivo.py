#!/usr/bin/env python3
"""PRE-FLIGHT del retrain definitivo — verifica OGNI invariante e stampa PASS/FAIL.

Da eseguire (e dover risultare tutto PASS) PRIMA di lanciare la campagna
retrain_all_sequential definitiva. Copre: config allineati (12), ricetta
(whitelist 34 / determinismo / seed), policy ABC, artifacts OOS, backup,
script campagna, import, spazio disco.
"""
import json, os, glob, sys, subprocess, shutil
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]   # public release: was the private repository root
os.chdir(BASE)
RESULTS = []

def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  {'✅' if ok else '❌'} {name}" + (f" — {detail}" if detail else ""))

print("=" * 70)
print("PRE-FLIGHT RETRAIN DEFINITIVO")
print("=" * 70)

# ── 1. Config: i 12 allineati sulle chiavi critiche ──────────────────────────
print("\n[1] CONFIG (global + 11 per-run)")
cfgs = ['config/global_config.json'] + sorted(glob.glob('storage/runs/train_*/config/global_config.json'))
vals = {}
for p in cfgs:
    c = json.load(open(p))
    tp = c.get('training', {}).get('pipeline', {})
    ef = c.get('edge_filters', {})
    oe = c.get('optimal_execution', {})
    ct = c.get('oos_calibrated_thresholds', {})
    sim = c.get('live', {}).get('simulator', {})
    key = (
        c.get('runtime', {}).get('seed'),
        tp.get('sweep_lstm_pre_score'),
        tp.get('sweep_signals'), tp.get('train_lstm'), tp.get('sweep_lstm_pre'),
        tp.get('calculate_features'), tp.get('generate_labels'), tp.get('sweep_labeling'),
        tuple(ef.get('bad_hours_utc', [])), tuple(ef.get('bad_days_utc', [])),
        ef.get('min_atr_percentile'), ef.get('min_conf'), ef.get('enabled'),
        oe.get('tp_atr_mult'), oe.get('sl_atr_mult'), oe.get('trail_atr_mult'), oe.get('trail_arm_atr'),
        oe.get('min_gap_bars_buy'), oe.get('min_gap_bars_sell'),
        ct.get('enabled'), ct.get('side_quantile'), ct.get('keep_forbidden_hours'),
        sim.get('cost_per_trade_pct'), sim.get('slippage_pct'),
        c.get('training', {}).get('use_canonical_replay_is'),
    )
    vals.setdefault(key, []).append(p)
check("config IDENTICI su tutte le chiavi critiche (global + per-run, >=12)", len(vals) == 1 and len(cfgs) >= 12,
      f"{len(cfgs)} config, {len(vals)} varianti")
k = list(vals.keys())[0]
check("seed = 42", k[0] == 42, f"seed={k[0]}")
check("scoring scelto (post-duello)", k[1] in ('direction_first', 'timing_first', 'pivot_time', 'pivot_prob'), f"sweep_lstm_pre_score={k[1]}")
# Riallineato 2026-07-16: sweep_labeling=False È la ricetta validata (elite 06118efd;
# campagna from-0 07-08/09 riprodotta bit-exact 12/12 con questo stato). Il labeling
# sweep NON fa parte della pipeline definitiva — deve restare OFF come sweep_signals.
check("pipeline FULL (features+labels+pre_sweep+train) + sweep_labeling OFF",
      all([k[5], k[6], k[4], k[3]]) and k[7] is False)
check("GSO/sweep_signals OFF", k[2] is False)
check("bad_hours ABC finale [4,8,9,10,11,18,19,20,21]", k[8] == (4, 8, 9, 10, 11, 18, 19, 20, 21), str(k[8]))
check("bad_days weekend [5,6]", k[9] == (5, 6), str(k[9]))
check("vol gate 0.3 + conf 0.5 + filters enabled", k[10] == 0.3 and k[11] == 0.5 and k[12] is True)
check("exec frozen (TP10/SL0.8/trail3/arm2/gap60-30)",
      (k[13], k[14], k[15], k[16], k[17], k[18]) == (10.0, 0.8, 3.0, 2.0, 60, 30))
check("calibrazione FIX F (enabled, q=0.02, no forbidden ereditati)", k[19] is True and k[20] == 0.02 and k[21] is False)
check("costi SSOT (0.0055+0.0020) + IS canonico", k[22] == 0.0055 and k[23] == 0.0020 and k[24] is True)

# ── 2. Ricetta: whitelist + determinismo ─────────────────────────────────────
print("\n[2] RICETTA")
wl_p = Path('config/lstm_feature_whitelist.json')
wl = json.load(open(wl_p))['features'] if wl_p.exists() else []
check("whitelist file presente con 34 feature", len(wl) == 34, f"{len(wl)} feature")
check("whitelist tutte scale-free (no raw)", not [x for x in wl if x in ('atr', 'bb_lower', 'bb_upper', 'bb_middle', 'close', 'open', 'high', 'low')])
gt = open('legacy_lstm/gold_train.py').read()
gl = open('legacy_lstm/gold_live.py').read()
check("env determinismo in gold_train (pre-TF)", 'TF_ENABLE_ONEDNN_OPTS' in gt[:3000])
check("env determinismo in gold_live (pre-TF)", 'TF_ENABLE_ONEDNN_OPTS' in gl[:3000])
lm = open('algorithm/lstm/lstm_model.py').read()
check("tf seed + op_determinism in lstm_model", 'enable_op_determinism' in lm and 'set_random_seed' in lm)
check("L10 fingerprint guard in gold_live", '_current_model_fingerprint' in gl and 'fingerprint.json' in gl)
# 2026-07-04 EVIDENZA: i modelli frozen furono selezionati con direction_first
# (lstm_pre_best_config.json dei run elite, 13-14 giu: primary=val_direction_dual_w_acc).
# Lo scorer pivot_prob (commit bf15f1a5, 15 giu 23:48) è POSTERIORE alla selezione elite
# e non può girare (i trial non emettono val_pivot_within_N_*): l'etichetta pivot_prob
# nei config era postuma/errata e bloccava ogni retrain (June + 4 tentativi July).
check("scoring sweep = direction_first (ricetta reale del freeze)", k[1] == 'direction_first', f"sweep_lstm_pre_score={k[1]}")
check("auto-flip direzione presente in gold_train", 'AUTO-FLIP' in gt)
check("scoring pivot_time presente in sweep module", "== 'pivot_time'" in open('algorithm/sweep/sweep_lstm_pre_v3.py').read())

# ── 3. SSOT policy ───────────────────────────────────────────────────────────
print("\n[3] POLICY SSOT")
r = subprocess.run([sys.executable, '-c', '''
import json, sys
sys.path.insert(0, ".")
from algorithm.policy.unified_edge_policy import FROZEN_PARAMS as f, resolve_params
c = json.load(open("config/global_config.json"))
rp = resolve_params(c)
keys = ["bad_hours_utc", "bad_days_utc", "min_atr_percentile", "min_conf", "tp_atr_mult", "sl_atr_mult", "trail_atr_mult"]
bad = [k for k in keys if rp.get(k) != f.get(k)]
print("OK" if not bad else f"DIVERGE: {bad}")
'''], capture_output=True, text=True)
check("FROZEN_PARAMS == config runtime", 'OK' in r.stdout, r.stdout.strip()[:60])

# ── 4. Artifacts + backup ────────────────────────────────────────────────────
print("\n[4] ARTIFACTS & BACKUP")
tids = sorted(os.path.basename(d) for d in glob.glob('storage/runs/train_*_000000'))
# L'artefatto OOS è richiesto solo per i run con pipeline COMPLETATA (il backtest
# STEP 6 è l'ultimo artefatto): un run nuovo in preparazione/in training non lo ha
# ancora (un train fallito a metà lascia manifest/model parziali — non contarli).
trained = [t for t in tids if os.path.exists(f'storage/runs/{t}/6_backtest_results.json')]
miss_csv = [t for t in trained if not os.path.exists(f'storage/runs/{t}/oos/gold_data_oos_upto_now.csv')]
check(f"artifact OOS presenti per {len(trained)} train_id allenati (incl. JUL/AUG ricostruiti)", not miss_csv, str(miss_csv))
miss_raw = [t for t in tids if not os.path.exists(f'storage/runs/{t}/1_raw.csv') and not os.path.exists(f'storage/runs/{t}/1_raw.zip')]
check("1_raw presente per tutti (no fetch di rete)", not miss_raw, str(miss_raw))
# Pointer in /tmp (volatile, sparisce a ogni reboot) con fallback al backup noto.
_DEFAULT_SAFE = ''   # public release: the private backup folder of the author is not part of the repository
safe = open('/tmp/gold_safe_dir.txt').read().strip() if os.path.exists('/tmp/gold_safe_dir.txt') else (_DEFAULT_SAFE if os.path.isdir(_DEFAULT_SAFE) else '')
nbk = len(glob.glob(f'{safe}/frozen_v20260611/train_*/model/lstm_model.keras')) if safe else 0
check("backup modelli frozen (rollback garantito)", nbk >= 11, f"{nbk} modelli in {safe}")

# ── 4b. Config-file gate (engine carica questi a runtime; la pulizia li tolse) ─
print("\n[4b] CONFIG-FILE RUNTIME")
need_cfg = ['config/production_unified_policy.json', 'config/production_direct.json',
            'config/data_source_config.json', 'config/signal_extraction.json',
            'config/archive/buy_elite_frozen.json', 'config/archive/sell_elite_frozen.json']
miss_cfg = [f for f in need_cfg if not os.path.exists(f)]
check("config runtime engine presenti (elite_frozen, production_*, ...)", not miss_cfg, str(miss_cfg))

# ── 5. Script campagna ───────────────────────────────────────────────────────
print("\n[5] SCRIPT CAMPAGNA")
sc = open('scripts/retrain_all_sequential.sh').read()
check("bash -n OK", subprocess.run(['bash', '-n', 'scripts/retrain_all_sequential.sh']).returncode == 0)
# Riallineato 2026-07-16: la semantica from-0 (1ba1657c, bit-match 12/12) CANCELLA le
# cache eventi OOS per forzare la riderivazione (fix is_event stale) — l'invariante L10
# "cache preservata" è stato invertito di proposito. Il CSV master resta protetto dal
# check successivo (gold_data_oos_upto_now mai cancellato).
check("from-0: cache eventi OOS cancellate a ogni run (fix is_event stale)",
      '4_lstm_events_oos.csv' in sc and any(
          l.strip().startswith('rm') and '4_lstm_events_oos' in l for l in sc.splitlines()))
# RIPARAZIONE 2026-09-09 — il primo operando era una TAUTOLOGIA:
#   'rm' not in [<lista di righe intere>]
# cerca la stringa 'rm' come *elemento* della lista, e non lo è mai: il check
# passava sempre, cortocircuitando l'`or`. Resta la sola condizione vera.
check("NON cancella gold_data_oos_upto_now (bug fix)",
      not any(l.strip().startswith('rm') and 'gold_data_oos_upto_now' in l for l in sc.splitlines()))
check("11 END_DATES", sc.count('"202') >= 11)

# ── 6. Runtime ───────────────────────────────────────────────────────────────
print("\n[6] RUNTIME")
for mod in ('gold_train', 'gold_live'):
    r = subprocess.run([sys.executable, '-c', f'import sys; sys.path.insert(0,"."); import {mod}'],
                       capture_output=True, text=True)
    check(f"import {mod}", r.returncode == 0, (r.stderr.strip().splitlines() or [''])[-1][:60] if r.returncode else "")
du = shutil.disk_usage('.')
check("spazio disco ≥ 40GB", du.free > 40e9, f"{du.free/1e9:.0f}GB liberi")

# ── 7. Interprete UNICO (venv = quello degli originali e della campagna) ─────
print("\n[7] INTERPRETE (venv)")
r = subprocess.run(['./venv/bin/python3', '-c', 'import tqdm, tensorflow as tf; print(tf.__version__)'],
                   capture_output=True, text=True)
check("venv: tqdm + TF importabili", r.returncode == 0, f"TF {r.stdout.strip().splitlines()[-1] if r.stdout else '?'}")
r = subprocess.run(['./venv/bin/python3', '-c',
                    'import tensorflow as tf; tf.config.experimental.enable_op_determinism(); print("ok")'],
                   capture_output=True, text=True)
check("venv: enable_op_determinism disponibile", 'ok' in r.stdout)
proof = Path('logs/det_proof_venv_run1.json')
proof2 = Path('logs/det_proof_venv_run2.json')
if proof.exists() and proof2.exists():
    same = proof.read_text() == proof2.read_text()
    check("venv: prova determinismo A2 (2 run identici)", same)
else:
    check("venv: prova determinismo A2 (2 run identici)", False, "non ancora eseguita nel venv")

# ── verdetto ─────────────────────────────────────────────────────────────────
fails = [n for n, ok, _ in RESULTS if not ok]
print("\n" + "=" * 70)
if fails:
    print(f"❌ PRE-FLIGHT FALLITO — {len(fails)} problemi: {fails}")
    sys.exit(1)
print(f"🏆 PRE-FLIGHT PASS — {len(RESULTS)}/{len(RESULTS)} check OK. PRONTO PER LA CAMPAGNA DEFINITIVA.")
