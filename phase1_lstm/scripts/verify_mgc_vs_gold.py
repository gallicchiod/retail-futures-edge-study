#!/usr/bin/env python
"""Verifica di parita' di un asset portato contro il RIFERIMENTO gold, stadio per stadio.

Nasce da un errore preciso (2026-07-28): le label MGC erano state verificate contro
sé stesse — "identiche alla rigenerazione precedente" — invece che contro
`storage/runs/`. Erano infatti deterministiche E diverse dal riferimento: 222 pivot
contro 398, perche' il labeling MGC usava parametri di uno sweep bayesiano
(atr_period=5, min_bars=30, sensitivity=1.5) mentre gold usa 7 / 18 / 3.8.
Due giorni di diagnosi su costo, soglie e ATR poggiavano su quel confronto sbagliato.

REGOLA DI QUESTO SCRIPT: ogni confronto e' l'asset **contro gold**, mai contro sé stesso.

Stadi verificati, in ordine di dipendenza (uno sbagliato invalida tutti i successivi):
  1. config       — ogni chiave; le differenze legittime sono ESATTAMENTE quelle che
                    l'overlay dell'asset produce, calcolate applicandolo (non un
                    filtro a sottostringa)
  2. dati grezzi  — righe, intervallo, presenza (assenti = errore duro)
  3. feature      — presenza delle 34 in whitelist
  4. label        — pivot, densita' per testa, e i parametri di labeling in chiaro
  5. costo        — il costo per trade risolto deve coincidere, ora per ora
  6. codice       — le modifiche non alterano il percorso gold

Esce con codice != 0 se qualcosa diverge senza essere dichiarato atteso.

Uso:
    venv/bin/python scripts/verify_mgc_vs_gold.py --train-id train_20251001_000000
    venv/bin/python scripts/verify_mgc_vs_gold.py --self-check
    venv/bin/python scripts/verify_mgc_vs_gold.py --asset btc --train-id ...
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
GOLD = ROOT / "storage/runs"

# Chiavi che differiscono per IDENTITA' DEL RUN, non per asset: puntano al run
# stesso o dichiarano da dove sono arrivati i dati. Lista ESATTA e chiusa: ogni
# altra differenza va spiegata dall'overlay o e' un blocco.
# (Il vecchio filtro a sottostringa silenziava 53 chiavi su 586, fra cui
#  `models.lstm_multitask.v3_direction_max_dist` — colpita da "_dir" dentro
#  "direction" — e `dual_engine.*.min_directional_edge`: iperparametri di
#  comportamento resi invisibili da un filtro pensato per i percorsi.)
RUN_IDENTITY_KEYS = frozenset({
    "training.active_train_id",
    "training.end_date",
    "api.key",
    "api.api_key",
})

# Percorsi che il TRAINING scrive dopo aver salvato il modello. Differiscono per
# forza — puntano al namespace dell'asset — ma non si possono whitelistare in bianco:
# un percorso di modello che punta dentro `storage/runs/` sarebbe il travaso della
# rete di gold sotto l'etichetta di un altro asset, cioe' la collisione che ha
# invalidato la campagna sp500. Sono quindi ammessi SOLO se il valore sta dentro la
# radice run dell'asset. (Comparsi al CANCELLO B: nella fase dati il training non
# gira, quindi restano vuoti e il cancello A non li vede.)
ARTIFACT_PATH_KEYS = frozenset({
    "models.lstm.artifact_base_path",
    "models.lstm.model_path",
    "models.lstm.checkpoint.path",
    "models.lstm.checkpoint.final_model_path",
})

# Interruttori che decidono QUALI stadi girano, non COME calcolano. La fase dati
# della ricostruzione ne spegne cinque, quindi il suo snapshot di config differisce
# per forza da quello di gold (che e' di una pipeline completa). Lista ESATTA e
# chiusa: `training.pipeline.sweep_labeling` in particolare NON e' qui dentro —
# accenderlo rifarebbe lo sweep bayesiano delle label, cioe' il difetto M4-bis
# (222 pivot invece di 398), e deve restare un blocco.
STAGE_KEYS = frozenset({
    "training.pipeline.fetch_data",
    "training.pipeline.sweep_lstm_pre",
    "training.pipeline.train_lstm",
    "training.pipeline.generate_lstm_predictions",
    "training.pipeline.generate_signals",
    "training.pipeline.run_backtest",
    # Deprecazione 2026-07-29 (decisione esplicita: UN SOLO GBM, quello di sizing):
    # i run nuovi hanno il confidence-GBM spento, i run gold storici di riferimento
    # lo avevano acceso. Divergenza attesa e motivata, non drift.
    "models.gbm_confidence.enabled",
})

# Interruttori che devono valere questo, su ENTRAMBI i lati, sempre.
PIPELINE_INVARIANTS = {
    "training.pipeline.sweep_labeling": False,
    "training.pipeline.auto_promote_to_active": False,
    "training.pipeline.strict_run_artifacts": True,
}

# Esiti del pre-sweep LSTM: variano fra i mesi di gold (learning_rate 1e-4..1e-3,
# v3_direction_max_dist 1,5/2,0/3,0) perche' li' li ha scelti la ricerca, e l'asset
# portato esegue la PROPRIA ricerca. Copiarli da gold significherebbe trapiantare il
# risultato di uno sweep fatto su un'altra serie di prezzi.
SWEEP_KEYS = frozenset({
    "models.lstm.learning_rate",
    "models.lstm_multitask.v3_direction_max_dist",
})

# I parametri di labeling NON sono costanti: i 13 run del certificato li hanno
# diversi mese per mese (atr_period 5-14, min_bars 18-32, ampiezza 0,5-1,5). Il
# riferimento e' quindi il run gold DELLO STESSO MESE, letto a runtime — non una
# costante, che sarebbe giusta per un mese solo (era ottobre 2025) e sbagliata per
# gli altri dodici. Il blocco `labelling` deve coincidere chiave per chiave.
LABELING_PREFIX = "labelling."

FAIL: list[str] = []
WARN: list[str] = []


def hdr(t: str) -> None:
    print(f"\n{'='*74}\n{t}\n{'='*74}")


def flat(d, p=""):
    o = {}
    for k, v in (d.items() if isinstance(d, dict) else []):
        if k.startswith("_"):
            continue
        if isinstance(v, dict):
            o.update(flat(v, p + k + "."))
        elif isinstance(v, list):
            o[p + k] = json.dumps(v)
        else:
            o[p + k] = v
    return o


def overlay_keys(asset: str, gold_cfg: dict) -> set[str]:
    """Chiavi che l'overlay dell'asset cambia, applicandolo al config di gold.

    E' la definizione operativa di "differenza legittima": tutto e solo cio' che
    la dichiarazione dell'asset produce. Se l'overlay cresce, cresce con lui; se
    qualcuno cambia un iperparametro a mano, resta scoperto.
    """
    from algorithm.assets.asset_config import apply_asset_overlay, load_asset_config
    acfg = load_asset_config(asset)
    after = apply_asset_overlay(copy.deepcopy(gold_cfg), acfg)
    fa, fb = flat(after), flat(gold_cfg)
    return {k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)}


def check_config(tid: str, asset: str, mgc_root: Path) -> None:
    hdr("1. CONFIG — ogni chiave, asset contro gold")
    gp = GOLD / tid / "config/global_config.json"
    mp = mgc_root / tid / "config/global_config.json"
    if not gp.exists() or not mp.exists():
        FAIL.append(f"config assente (gold={gp.exists()}, {asset}={mp.exists()})")
        print("  config mancante — impossibile confrontare")
        return
    gold_cfg = json.loads(gp.read_text())
    g, m = flat(gold_cfg), flat(json.loads(mp.read_text()))

    allowed = overlay_keys(asset, gold_cfg) | RUN_IDENTITY_KEYS | STAGE_KEYS | SWEEP_KEYS

    # Pick del FULL SWEEP dell'asset (2026-07-29): divergenze di labeling ATTESE,
    # ma solo su quelle chiavi e solo con ESATTAMENTE quei valori. La mappa e la
    # provenienza sono le stesse del generatore: un solo posto, nessuna copia.
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
    from make_asset_run_config import PICK_MAP, load_label_picks
    _pick = (load_label_picks(asset) or {}).get(tid) or {}
    expected_picks: dict[str, object] = {}
    for _pk, _flats in PICK_MAP.items():
        if _pk in _pick:
            for _fk in _flats:
                expected_picks[_fk] = _pick[_pk]

    keys = sorted(set(g) | set(m))
    diff = [(k, g.get(k), m.get(k)) for k in keys if g.get(k) != m.get(k)]
    # una divergenza di pick col valore GIUSTO e' dichiarata; col valore sbagliato
    # resta un errore duro (drift travestito da pick).
    pick_ok = {k for k, a, b in diff if k in expected_picks and b == expected_picks[k]}
    if pick_ok:
        print(f"  pick dal full sweep dell'asset: {len(pick_ok)} chiavi di labeling "
              f"divergono da gold COME DICHIARATO in config/assets/label_picks/{asset}.json")
    allowed = allowed | pick_ok

    # I percorsi degli artefatti del modello sono ammessi solo se puntano DENTRO la
    # radice run dell'asset: uno che puntasse a storage/runs/ sarebbe la rete di gold
    # riusata sotto un'altra etichetta.
    root = str(mgc_root)
    leaks = [(k, a, b) for k, a, b in diff
             if k in ARTIFACT_PATH_KEYS and b not in (None, "") and root not in str(b)]
    ok_paths = {k for k, a, b in diff
                if k in ARTIFACT_PATH_KEYS and (b in (None, "") or root in str(b))}
    allowed = allowed | ok_paths

    silenced = [d for d in diff if d[0] in allowed]
    unexp = [d for d in diff if d[0] not in allowed]
    if leaks:
        for k, a, b in leaks:
            print(f"     ❌ {k} punta FUORI dal namespace di {asset}: {b}")
        FAIL.append(f"{len(leaks)} percorsi di artefatto del modello puntano fuori da "
                    f"{root}: sarebbe il modello di un altro asset riusato sotto questa "
                    f"etichetta ({', '.join(k for k, *_ in leaks)})")

    print(f"  chiavi confrontate   : {len(keys)}")
    print(f"  differenze totali    : {len(diff)}")
    print(f"  spiegate dall'overlay: {len(silenced)}")
    print(f"  NON attese           : {len(unexp)}")
    # nulla di silenziato resta invisibile: si stampa comunque
    for k, a, b in silenced:
        print(f"     · {k}: gold={str(a)[:44]} → {asset}={str(b)[:44]}")
    for k, a, b in unexp:
        print(f"     ❌ {k}\n        gold={a}\n        {asset:4}={b}")
    if unexp:
        FAIL.append(f"{len(unexp)} chiavi di config divergono senza motivo dichiarato")

    # Il blocco di labeling in chiaro, contro il run gold DELLO STESSO MESE. Il
    # confronto per differenza lo coprirebbe gia' (nessuna chiave `labelling.` e'
    # in allowlist), ma va stampato: e' il parametro il cui scambio ha prodotto 222
    # pivot invece di 398, e non deve poter passare inosservato.
    lab_keys = sorted(k for k in set(g) | set(m) if k.startswith(LABELING_PREFIX))
    lab_diff = [k for k in lab_keys if g.get(k) != m.get(k) and k not in pick_ok]
    print(f"\n  labeling: {len(lab_keys)} chiavi confrontate col run gold di questo mese"
          f" — {len(lab_diff)} diverse")
    for k in ("labelling.atr_period", "labelling.min_bars_between_pivots",
              "labelling.sensitivity", "labelling.min_swing_amplitude_atr",
              "labelling.multiscale.sg_windows.small"):
        gv, mv = g.get(k), m.get(k)
        print(f"     {'✓' if gv == mv else '❌'} {k:46} gold={gv!r:12} {asset}={mv!r}")
    for k in lab_diff:
        print(f"     ❌ {k}: gold={g.get(k)!r} {asset}={m.get(k)!r}")
    if lab_diff:
        FAIL.append(f"{len(lab_diff)} parametri di labeling diversi da quelli del run "
                    f"gold di questo mese: i target non sono lo stesso problema. "
                    f"Rigenerare il config con scripts/make_asset_run_config.py")

    # Invarianti di pipeline: costanti vere, su ENTRAMBI i lati.
    print(f"\n  invarianti di pipeline:")
    for k, want in PIPELINE_INVARIANTS.items():
        gv, mv = g.get(k), m.get(k)
        ok = gv == want and mv == want
        print(f"     {'✓' if ok else '❌'} {k:46} gold={gv!r:12} {asset}={mv!r}")
        if gv != want:
            FAIL.append(f"il RIFERIMENTO gold ha {k}={gv!r}, atteso {want!r}: "
                        f"il certificato non e' quello che questo script assume")
        elif mv != want:
            FAIL.append(f"{asset} ha {k}={mv!r} invece di {want!r}")


def check_cost(tid: str, asset: str, mgc_root: Path) -> None:
    """Il costo applicato per trade deve coincidere, ora per ora.

    Il confronto non e' fra chiavi ma fra il valore che il motore usa davvero:
    `resolve_cost_pct` (commissione + slippage) piu' la curva oraria installata
    dall'overlay. Un confronto a costo diverso non isola piu' la sorgente dati.
    """
    hdr("5. COSTO — quello che il motore applica davvero")
    from algorithm.assets.asset_config import install_asset_cost_from_config
    from algorithm.policy.unified_edge_policy import (
        MGC_COST_BY_HOUR, clear_active_asset_cost_model, cost_for_hour,
        resolve_cost_pct,
    )
    gp = GOLD / tid / "config/global_config.json"
    mp = mgc_root / tid / "config/global_config.json"
    if not gp.exists() or not mp.exists():
        FAIL.append("costo non verificabile: config mancante")
        return
    gcfg, mcfg = json.loads(gp.read_text()), json.loads(mp.read_text())

    # ── Riferimento asset-aware (2026-07-29) ──────────────────────────────────
    # Questo check nacque per la REPLICA gold_mgc, il cui overlay deve riprodurre
    # ESATTAMENTE il costo di gold (altrimenti il confronto non isola la sorgente
    # dati). Un asset DIVERSO (btc/MBT, sp500/MES) dichiara legittimamente il SUO
    # costo nell'overlay: confrontarlo con quello di gold bocciava BTC su 24/24 ore
    # per costruzione (misurato: fase 1 btc 2026-07-29, 13 mesi "non allineati").
    # Il riferimento giusto e': la curva che l'OVERLAY dell'asset dichiara. Per
    # gold_mgc l'overlay riproduce la curva di gold → comportamento invariato.
    from algorithm.assets.asset_config import load_asset_config
    _overlay_cfg = {"cost_model": (load_asset_config(asset) or {}).get("cost_model")} \
        if asset != "gold_mgc" else None

    gc = resolve_cost_pct(gcfg)
    mc = resolve_cost_pct(mcfg)
    if _overlay_cfg is None:
        print(f"  resolve_cost_pct     : gold={gc:.6f}%   {asset}={mc:.6f}%")
        if abs(gc - mc) > 1e-12:
            FAIL.append(f"costo per trade diverso: gold {gc} contro {asset} {mc} — "
                        f"il confronto non isolerebbe piu' la sorgente dati")
        clear_active_asset_cost_model()
        ref_curve = {h: cost_for_hour(h) for h in range(24)}
        ref_label = "gold (replica 1:1)"
    else:
        print(f"  resolve_cost_pct     : overlay {asset}={mc:.6f}%  (gold={gc:.6f}%, "
              f"non vincolante: asset diverso)")
        clear_active_asset_cost_model()
        install_asset_cost_from_config(_overlay_cfg)
        ref_curve = {h: cost_for_hour(h) for h in range(24)}
        clear_active_asset_cost_model()
        ref_label = f"overlay config/assets/{asset}.json"

    install_asset_cost_from_config(mcfg)
    asset_curve = {h: cost_for_hour(h) for h in range(24)}
    clear_active_asset_cost_model()
    bad = {h: (ref_curve[h], asset_curve[h]) for h in range(24)
           if abs(ref_curve[h] - asset_curve[h]) > 1e-12}
    if bad:
        FAIL.append(f"curva oraria del run diversa dal riferimento ({ref_label}) "
                    f"su {len(bad)} ore: {bad}")
        print(f"  ❌ curva oraria: {len(bad)} ore diverse dal riferimento ({ref_label})")
    else:
        print(f"  ✓  curva oraria      : 24/24 ore = riferimento ({ref_label})")


def _read_cols(p: Path) -> list[str] | None:
    if not p.exists():
        return None
    return list(pd.read_csv(p, nrows=1).columns)


def check_raw(tid: str, asset: str, mgc_root: Path) -> None:
    hdr("2. DATI GREZZI")
    for name, base in (("gold", GOLD), (asset, mgc_root)):
        p = base / tid / "1_raw.csv"
        if not p.exists():
            # artefatto assente = errore duro: un run morto a meta' passava il
            # cancello con "nessuna divergenza" (2026-07-28)
            FAIL.append(f"{name}: 1_raw.csv assente ({p})")
            print(f"  ❌ {name}: 1_raw.csv assente")
            continue
        d = pd.read_csv(p, usecols=["timestamp"], low_memory=False)
        t = pd.to_datetime(d["timestamp"], utc=True, errors="coerce").dropna()
        if t.empty:
            FAIL.append(f"{name}: 1_raw.csv senza timestamp validi")
            print(f"  ❌ {name}: nessun timestamp valido")
            continue
        print(f"  {name:9}: {len(t):>8,} righe   {t.min()} → {t.max()}")


def check_features(tid: str, asset: str, mgc_root: Path) -> None:
    hdr("3. FEATURE — le 34 della whitelist devono esserci in ENTRAMBI")
    wl = json.loads((ROOT / "config/lstm_feature_whitelist.json").read_text())
    feats = wl if isinstance(wl, list) else wl.get("features", [])
    gc = _read_cols(GOLD / tid / "2_features.csv")
    mc = _read_cols(mgc_root / tid / "2_features.csv")
    if gc is None:
        FAIL.append("gold: 2_features.csv assente — riferimento incompleto")
        print("  ❌ gold: 2_features.csv assente")
    if mc is None:
        FAIL.append(f"{asset}: 2_features.csv assente")
        print(f"  ❌ {asset}: 2_features.csv assente")
    if gc is None or mc is None:
        return
    gm = [f for f in feats if f not in gc]
    mm = [f for f in feats if f not in mc]
    print(f"  whitelist            : {len(feats)} feature")
    print(f"  mancanti in gold     : {gm or 'nessuna'}")
    print(f"  mancanti in {asset:9}: {mm or 'nessuna'}")
    print(f"  colonne gold / {asset}: {len(gc)} / {len(mc)}")
    if gm:
        FAIL.append(f"il riferimento gold non ha {len(gm)} feature della whitelist: {gm}")
    if mm:
        FAIL.append(f"{asset} non ha {len(mm)} feature della whitelist: {mm}")
    if gm or mm:
        return

    # Presenza non basta: una feature puo' essere COSTANTE da un lato e informativa
    # dall'altro, e allora lo spazio di input non e' lo stesso problema. E' il caso
    # noto del volume — XAU/USD e' OTC e il suo volume vale 0 identicamente, mentre
    # sul future e' reale. Va dichiarato qui, non scoperto a valle.
    present = [f for f in feats if f in gc and f in mc]
    gdf = pd.read_csv(GOLD / tid / "2_features.csv", usecols=present, low_memory=False)
    mdf = pd.read_csv(mgc_root / tid / "2_features.csv", usecols=present, low_memory=False)
    flips, shifted, nanned = [], [], []
    for f in present:
        gs = pd.to_numeric(gdf[f], errors="coerce")
        ms = pd.to_numeric(mdf[f], errors="coerce")
        g_const, m_const = gs.nunique(dropna=True) <= 1, ms.nunique(dropna=True) <= 1
        if g_const != m_const:
            flips.append((f, "costante su gold, informativa" if g_const
                          else "informativa su gold, costante"))
            continue
        if g_const:
            continue
        # Presenza e non-degenerazione non bastano: una feature puo' misurare una
        # GRANDEZZA DIVERSA sui due asset. `vwap_dist_pct` e' il caso reale: senza
        # volume il vwap ricade sul typical price e la feature e' intrabar (std 0,012,
        # ac(1) 0,13); col volume vero diventa l'ancora di sessione (std 0,50, ac(1)
        # 0,997). Stessa colonna, informazione diversa: va DICHIARATO.
        gsd, msd = float(gs.std()), float(ms.std())
        if gsd > 0 and msd > 0 and (max(gsd, msd) / min(gsd, msd)) > 5.0:
            gac, mac = float(gs.autocorr(1) or 0), float(ms.autocorr(1) or 0)
            shifted.append((f, gsd, msd, gac, mac))
        # NaN SPARSI (dopo il primo valore valido) = righe che il dataset builder LSTM
        # elimina in silenzio, saldando le finestre da 60 barre sopra il buco: la sua
        # guardia spezza solo oltre le 2h, quindi un minuto mancante e' invisibile.
        # I NaN di WARMUP (in testa, finestra dell'indicatore incompleta) sono
        # legittimi e identici sui due asset: non spezzano nulla in mezzo alla serie.
        def _sparsi(s: pd.Series) -> int:
            first = s.first_valid_index()
            if first is None:
                return int(s.isna().sum())
            return int(s.loc[first:].isna().sum())
        mn, gn = _sparsi(ms), _sparsi(gs)
        if mn > gn:
            nanned.append((f, mn, gn))

    if flips:
        print(f"  feature che cambiano natura (costante ↔ informativa): {len(flips)}")
        for f, how in flips:
            print(f"     ⚠ {f}: {how} su {asset}")
        WARN.append(f"{len(flips)} feature costanti da un lato e informative dall'altro "
                    f"({', '.join(f for f, _ in flips)}): l'LSTM di {asset} riceve un input "
                    f"che il certificato non aveva — differenza attesa, dichiarata")
    if shifted:
        print(f"  feature che cambiano GRANDEZZA MISURATA: {len(shifted)}")
        for f, gsd, msd, gac, mac in shifted:
            print(f"     ⚠ {f}: std {gsd:.4f}→{msd:.4f} ({msd/gsd:.0f}×), "
                  f"ac(1) {gac:.3f}→{mac:.3f}")
        WARN.append(f"{len(shifted)} feature con scala e persistenza molto diverse "
                    f"({', '.join(f for f, *_ in shifted)}): stessa colonna, informazione "
                    f"diversa dal certificato — il confronto NON e' 1:1 su queste")
    if nanned:
        print(f"  feature con NaN SPARSI (fuori dal warmup) su {asset}: {len(nanned)}")
        for f, mn, gn in nanned:
            print(f"     ❌ {f}: {mn:,} sparsi ({asset}) contro {gn:,} (gold)")
        FAIL.append(f"{len(nanned)} feature con NaN sparsi che gold non ha "
                    f"({', '.join(f for f, *_ in nanned)}): il dataset builder LSTM li "
                    f"elimina in silenzio e le finestre da 60 barre si saldano sul buco. "
                    f"Un valore degenere e' uno STATO, non un dato mancante: va emesso "
                    f"il suo valore neutro, non NaN")
    if not (flips or shifted or nanned):
        print(f"  ✓  nessuna feature cambia natura, scala o completezza")


# Le densita' di label si confrontano PER GIORNO DI CALENDARIO, non per barra.
# Verificato il 2026-07-28: la frazione di barre di weekend nel training di gold
# cresce da 5,8% (lug-2025) a 29,1% (giu-2026) — 1440 barre al minuto su un sabato,
# cioe' una griglia 24/7 riempita, su un mercato spot che il sabato e' chiuso. Il
# denominatore "barre" di gold e' quindi gonfiato fino al 26%, e una percentuale
# per barra misura quella differenza, non quella dei target. MGC resta all'1-2%
# (solo la domenica sera: il CME apre alle 22 UTC), come deve un future.
#
# La garanzia forte che i target siano lo stesso problema e' altrove ed e' esatta:
# le 107 chiavi di `labelling.*` devono coincidere col run gold dello stesso mese.
# Qui si intercetta solo la SOTTO-rilevazione grossolana, che e' il modo in cui il
# labeling fallisce davvero (M4-bis: 222 pivot contro 398, cioe' 0,56). Piu' pivot
# su uno strumento con barre ~1,6x piu' larghe e' atteso e va dichiarato.
PIVOT_UNDER_DETECTION = 0.65   # sotto = errore duro
PIVOT_OVER_DECLARE = 1.50      # sopra = dichiarato


def check_labels(tid: str, asset: str, mgc_root: Path) -> None:
    hdr("4. LABEL — densita' per giorno di calendario, non per barra")
    cols = ["timestamp", "pivot_within_N_binary", "direction_mask",
            "pivot_quality_tier", "label_numeric"]
    out = {}
    for name, base in (("gold", GOLD), (asset, mgc_root)):
        p = base / tid / "3_labels.csv"
        if not p.exists():
            FAIL.append(f"{name}: 3_labels.csv assente ({p})")
            print(f"  ❌ {name}: 3_labels.csv assente")
            return
        d = pd.read_csv(p, usecols=lambda c: c in cols, low_memory=False)
        missing = [c for c in cols if c not in d.columns]
        if missing:
            FAIL.append(f"{name}: 3_labels.csv senza colonne {missing}")
            print(f"  ❌ {name}: mancano {missing}")
            return
        ts = pd.to_datetime(d["timestamp"], utc=True, errors="coerce")
        days = max(int(ts.dt.date.nunique()), 1)
        out[name] = {
            "barre": len(d),
            "giorni": days,
            "barre/giorno": round(len(d) / days, 0),
            "weekend %": round(float((ts.dt.dayofweek >= 5).mean() * 100), 1),
            "pivot/giorno": round(float((d["label_numeric"].fillna(0) != 0).sum()) / days, 2),
            "within_N/giorno": round(float((d["pivot_within_N_binary"].fillna(0) > 0.5).sum()) / days, 1),
            "dir_mask/giorno": round(float((d["direction_mask"].fillna(0) > 0.5).sum()) / days, 1),
            "tier>0/giorno": round(float((d["pivot_quality_tier"].fillna(0) > 0).sum()) / days, 2),
        }
    print(f"  {'metrica':22}{'gold':>13}{asset:>13}{'scarto':>11}")
    for k in out["gold"]:
        a, b = out["gold"][k], out[asset][k]
        rel = f"{(b - a) / a * 100:+.0f}%" if a else "—"
        print(f"  {k:22}{a:>13}{b:>13}{rel:>11}")

    we_g, we_m = out["gold"]["weekend %"], out[asset]["weekend %"]
    if we_g > 5.0:
        WARN.append(f"il RIFERIMENTO gold ha il {we_g}% di barre nel weekend in questo "
                    f"mese (mercato spot chiuso): il suo denominatore e' gonfiato, e il "
                    f"modello del certificato si e' allenato anche su quelle barre")

    g, m = out["gold"]["pivot/giorno"], out[asset]["pivot/giorno"]
    ratio = m / g if g else float("nan")
    if g and ratio < PIVOT_UNDER_DETECTION:
        FAIL.append(f"pivot/giorno: {asset} {m} contro gold {g} (x{ratio:.2f}, minimo "
                    f"x{PIVOT_UNDER_DETECTION}) — sotto-rilevazione: e' il modo in cui il "
                    f"labeling fallisce davvero (M4-bis fu x0,56)")
    elif g and ratio > PIVOT_OVER_DECLARE:
        WARN.append(f"pivot/giorno: {asset} {m} contro gold {g} (x{ratio:.2f}) — piu' "
                    f"pivot del riferimento; atteso su barre piu' larghe, ma va letto "
                    f"nel confronto finale")


def check_code() -> None:
    hdr("6. CODICE — le modifiche non devono alterare il percorso gold")
    from algorithm.engine.dual_engine_config import load_frozen_dual_engine_configs
    b, s = load_frozen_dual_engine_configs()
    ok = (b.cost_pct == 0.0264 and s.cost_pct == 0.0264
          and b.hourly_cost is False and s.hourly_cost is False)
    print(f"  dual_engine gold   : cost_pct={b.cost_pct} hourly_cost={b.hourly_cost} "
          f"→ {'invariato' if ok else 'ALTERATO'}")
    if not ok:
        FAIL.append("i config dual_engine di gold sono cambiati")
    # gbm_confidence_stage.py rimosso il 2026-08-05: era uno stub che usciva, e il
    # confidence-GBM e' deprecato dal 2026-07-29 (misurava un peek causale di 1-4 min).
    for s_ in ("scripts/build_sizing_dataset.py",
               "scripts/freeze_orchestrator_thresholds.py"):
        txt = (ROOT / s_).read_text()
        has = "--runs-root" in txt
        dflt = "storage/runs'" in txt or 'storage" / "runs"' in txt or "storage/runs\"" in txt
        print(f"  {Path(s_).name:36} --runs-root={has}  default gold={dflt}")
        if has and not dflt:
            FAIL.append(f"{s_}: --runs-root senza default su storage/runs")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-id", default="train_20251001_000000")
    ap.add_argument("--asset", default="gold_mgc",
                    help="asset portato da confrontare col riferimento gold")
    ap.add_argument("--self-check", action="store_true",
                    help="confronta GOLD con SE' STESSO: deve dare zero differenze. "
                         "Se ne trova, il comparatore e' rotto e ogni suo verdetto "
                         "e' inaffidabile.")
    args = ap.parse_args()

    asset = args.asset
    if args.self_check:
        # gold contro gold: nessun overlay, nessuna differenza ammessa
        mgc_root, asset = GOLD, "gold"
    else:
        acfg = json.loads((ROOT / "config/assets" / f"{asset}.json").read_text())
        mgc_root = ROOT / ((acfg.get("paths") or {})["runs_root"])

    print(f"VERIFICA {asset.upper()} ↔ GOLD — run {args.train_id}")
    print(f"  riferimento: {GOLD}")
    print(f"  asset      : {mgc_root}")
    check_config(args.train_id, asset, mgc_root)
    check_raw(args.train_id, asset, mgc_root)
    check_features(args.train_id, asset, mgc_root)
    check_labels(args.train_id, asset, mgc_root)
    check_cost(args.train_id, asset, mgc_root)
    check_code()

    hdr("ESITO")
    for w in WARN:
        print(f"  ⚠️  {w}")
    if FAIL:
        for f in FAIL:
            print(f"  ❌ {f}")
        print(f"\n  {len(FAIL)} BLOCCHI — non lanciare il run finche' non sono risolti.")
        return 1
    print("  ✅ nessuna divergenza non dichiarata. Si puo' procedere.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
