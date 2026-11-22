#!/usr/bin/env python
"""PIPELINE COMPLETA PER-ASSET — un solo comando, dall'inizio alla fine.

    venv/bin/python scripts/run_full_pipeline.py --asset gold_mgc
    venv/bin/python scripts/run_full_pipeline.py --asset btc

Esegue TUTTI gli stadi nell'ordine corretto, senza saltarne nessuno, e alla
fine stampa il risultato definitivo per ogni train_id. Ogni decisione la
prende la pipeline coi suoi cancelli: nessun parametro va scelto a mano.

STADI
  1  cost book               (errore duro se mancano i dati BID_ASK)
  2  frame OOS               (CSV di mercato puliti per ogni run)
  3  soglie orchestrator     (bootstrap dagli eventi IS)
  4  annotazione frame       (inferenza → zip; punto fisso per-run)
  5  soglie definitive + ri-annotazione (convergenza)
  6  sweep selezione keep/W  (criteri pre-registrati, no bordi, totale > 0)
  7  seed P-ROLL             (stato causale per-run)
  8  accensione selezione    (config SSOT, X3 ancora spenta)
  9  certificati selezione   (il ledger su cui il GBM verrà giudicato)
 10  VERDETTO GBM            (uscita graduata e dimensionamento: sì/no coi null)
 11  se uscita adottata: training X3 per-run INTERLACCIATO + accensione + certificati
 12  dimensionamento         (acceso solo se il verdetto è sì)
 13  stop catastrofico       (livello + invariante + annotazione nei trade)
 14  punto fisso da zero     (ricostruzione bit-identica, inferenza inclusa)
 15  preflight completo      (17 check)
 16  TABELLA FINALE          (per train_id, con e senza dimensionamento)

Idempotente: gli stadi già soddisfatti vengono saltati (--force li rifà).
Fail-loud: il primo stadio che fallisce ferma tutto e stampa la coda del log.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = str(ROOT / "venv/bin/python")


def _declare_entry_mode(asset: str) -> None:
    """D0 (04/09/2026): la modalita' del prezzo d'ingresso e' un campo del
    config dell'asset (``execution.entry_mode``), dichiarato UNA volta qui e
    ereditato da ogni stadio via ambiente. Campo assente = ERRORE DURO
    (FAIL CLOSED, 08/09/2026): nessun default viene assunto."""
    import os
    ov = ROOT / "config" / "assets" / f"{asset}.json"
    mode = None
    if ov.exists():
        mode = ((json.loads(ov.read_text()).get("execution") or {})
                .get("entry_mode"))
    # FAIL CLOSED (mandato PIPELINE REPAIR 08/09/2026 §1A): campo assente =
    # errore duro. Il default storico e' RIMOSSO dal motore.
    if not mode:
        raise SystemExit(
            f"{asset}: `execution.entry_mode` assente in {ov.name}. FAIL CLOSED: "
            f"nessun default viene assunto. Il default storico open_of_entry_bar "
            f"conteneva look-ahead su ogni trade. Dichiarare "
            f"'limit_at_threshold' (causale) oppure 'open_of_entry_bar' "
            f"(look-ahead, solo per confronti dichiarati in storage/research/).")
    if mode not in ("open_of_entry_bar", "limit_at_threshold"):
        raise SystemExit(f"execution.entry_mode={mode!r} non valido in {ov.name}")
    os.environ["GOLD_ENTRY_PRICE_MODE"] = mode
    print(f"ENTRY MODE (da {ov.name}): {mode}"
          + ("  — CAUSALE: questa e' la SSOT" if mode == "limit_at_threshold"
             else "  — ⚠️  LOOK-AHEAD DICHIARATO: i numeri non sono ottenibili"),
          flush=True)


def sh(cmd: list[str], label: str, allow_fail: bool = False) -> tuple[bool, str]:
    t0 = time.time()
    print(f"  → {label} …", flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    out = (r.stdout or "") + (r.stderr or "")
    tail = "\n".join(l for l in out.strip().splitlines()
                     if not any(x in l for x in ("cudart", "tensorflow", "oneDNN",
                                                 "MessageFactory", "absl", "AVX",
                                                 "cuInit", "cuDNN", "cuBLAS")))[-1500:]
    ok = r.returncode == 0
    print(f"    {'OK' if ok else 'FALLITO'} ({time.time()-t0:.0f}s)", flush=True)
    if not ok and not allow_fail:
        print(tail)
    return ok, tail


def runs_root_for(asset: str) -> Path:
    return ROOT / ("storage/runs" if asset == "gold" else f"storage/runs_{asset}")


def n_runs_with(root: Path, rel: str) -> int:
    return sum(1 for d in root.glob("train_*") if (d / rel).exists())


def main() -> int:
    sys.path.insert(0, str(ROOT))  # solo per l'interruttore: il driver lavora via subprocess
    from algorithm.chain_switch import assert_lstm_chain_enabled  # interruttore: config/system_mode.json
    assert_lstm_chain_enabled('run_full_pipeline.py')
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--force", action="store_true",
                    help="rifà anche gli stadi già soddisfatti")
    ap.add_argument("--from-step", type=int, default=1)
    args = ap.parse_args()
    root = runs_root_for(args.asset)
    n_total = len(list(root.glob("train_*")))
    if not n_total:
        raise SystemExit(f"nessun run sotto {root}: prima serve il training "
                         f"(gold_train.py --asset {args.asset})")
    print("=" * 70)
    print(f"PIPELINE COMPLETA — {args.asset} ({n_total} run)")
    print("=" * 70)
    _declare_entry_mode(args.asset)
    S = args.from_step

    # 1 — cost book
    if S <= 1:
        print("\n[1] LIBRO DEI COSTI")
        cb = ROOT / f"config/costs/cost_book_{args.asset}.json"
        if cb.exists() and not args.force:
            print("    già presente — salto")
        else:
            ok, t = sh([PY, "core/scripts/build_cost_book.py", "--asset", args.asset],
                       "build_cost_book")
            if not ok:
                return 2

    # 2 — frame OOS
    if S <= 2:
        print("\n[2] FRAME OOS")
        have = n_runs_with(root, "oos/gold_data_oos_upto_now.csv")
        if have >= n_total - 1 and not args.force:
            print(f"    {have} frame già presenti — salto")
        else:
            ok, _ = sh([PY, "scripts/build_mgc_oos_frames.py", "--asset", args.asset],
                       "build_mgc_oos_frames")
            if not ok:
                return 2

    # 3 — soglie orchestrator (bootstrap)
    if S <= 3:
        print("\n[3] SOGLIE ORCHESTRATOR (bootstrap IS)")
        sh([PY, "scripts/freeze_orchestrator_thresholds.py",
            "--runs-root", str(root), "--asset", args.asset], "freeze_orchestrator (bootstrap)",
           allow_fail=True)

    # 4 — annotazione
    if S <= 4:
        print("\n[4] ANNOTAZIONE FRAME (punto fisso per-run)")
        have = n_runs_with(root, "oos/gold_data_oos_upto_now.zip")
        if have >= n_total - 1 and not args.force:
            print(f"    {have} frame annotati — salto")
        else:
            ok, _ = sh([PY, "scripts/annotate_oos_frames.py", "--asset", args.asset],
                       "annotate_oos_frames")
            if not ok:
                return 2

    # 5 — soglie definitive + ri-annotazione
    if S <= 5:
        print("\n[5] SOGLIE DEFINITIVE + RI-ANNOTAZIONE")
        sh([PY, "scripts/freeze_orchestrator_thresholds.py", "--runs-root",
            str(root), "--force", "--asset", args.asset], "freeze_orchestrator (frame veri)",
           allow_fail=True)
        ok, _ = sh([PY, "scripts/annotate_oos_frames.py", "--asset", args.asset,
                    "--force"], "annotate (definitiva)")
        if not ok:
            return 2

    # 6 — selezione (keep/W)
    if S <= 6:
        print("\n[6] SELEZIONE (keep/W)")
        sw = ROOT / f"storage/research/policy_sweep/{args.asset}/policy_sweep.json"
        cfg0 = json.loads(next(root.glob("train_*/config/global_config.json")).read_text())
        frozen_keep = float((cfg0.get("edge_filters") or {}).get("score_roll_keep_frac") or 0.0)
        frozen_w = int((cfg0.get("edge_filters") or {}).get("score_roll_w") or 0)
        if sw.exists() and not args.force:
            print("    sweep già presente — salto (usa --force per rifarlo)")
        elif frozen_keep > 0 and not args.force:
            # La selezione è già congelata nei config di questo asset. Rifare lo
            # sweep sugli stessi mesi sarebbe una ritaratura post-hoc del
            # parametro che quei mesi hanno già validato — la stessa ragione per
            # cui policy_sweep.py rifiuta di partire a catena accesa. Si dichiara
            # e si usa: è il caso normale di una pipeline rieseguita su un asset
            # già portato a regime, non un fallback.
            print(f"    selezione GIÀ CONGELATA nei config: keep={frozen_keep} "
                  f"W={frozen_w}")
            print("    lo sweep NON viene rifatto (sarebbe ritaratura post-hoc "
                  "sugli stessi mesi). Per rideriverla davvero: --force.")
        else:
            # Griglia keep/W: se l'overlay dell'asset dichiara `policy_grid`
            # (es. braccio-teacher, emendamento §3-bis: bordo doppio sulla
            # griglia di default), si usa QUELLA — dichiarata e versionata,
            # niente estensioni a mano a run fermo (2026-08-16).
            _ov = ROOT / "config" / "assets" / f"{args.asset}.json"
            _pg = (json.loads(_ov.read_text()).get("policy_grid")
                   if _ov.exists() else None) or {}
            _cmd = [PY, "scripts/policy_sweep.py", "--asset", args.asset]
            if _pg.get("keeps"):
                _cmd += ["--keeps", ",".join(str(x) for x in _pg["keeps"])]
            if _pg.get("ws"):
                _cmd += ["--ws", ",".join(str(x) for x in _pg["ws"])]
            ok, t = sh(_cmd, "policy_sweep", allow_fail=True)
            if not ok:
                print(t[-800:])
                return 2
        if sw.exists():
            v = json.loads(sw.read_text())["verdict"]
            if not v.get("adoptable"):
                print(f"\n⛔ SELEZIONE NON ADOTTABILE per {args.asset}: {v}")
                print("   La pipeline si ferma qui: nessuna configurazione supera "
                      "i criteri (totale positivo, mesi positivi, peggiore, no bordi).")
                print("   Estendere la griglia consapevolmente o dichiarare NO-GO.")
                return 3
            keep, w = float(v["keep"]), int(v["w"])
            print(f"    ADOTTATI dallo sweep: keep={keep} W={w} "
                  f"(totale {v['total']:+.3f})")
        elif frozen_keep > 0:
            keep, w = frozen_keep, frozen_w
        else:
            print(f"\n⛔ {args.asset}: nessuno sweep e nessuna selezione nei "
                  f"config — non c'è nulla da adottare.")
            return 3
    else:
        sw = ROOT / f"storage/research/policy_sweep/{args.asset}/policy_sweep.json"
        cfg0 = json.loads(next(root.glob("train_*/config/global_config.json")).read_text())
        keep = float((cfg0.get("edge_filters") or {}).get("score_roll_keep_frac") or 0)
        w = int((cfg0.get("edge_filters") or {}).get("score_roll_w") or 0)
        print(f"\n[6] selezione dai config: keep={keep} W={w}")

    # 7-9 — seed, accensione selezione, certificati
    if S <= 9:
        print("\n[7-9] SEED · ACCENSIONE SELEZIONE · CERTIFICATI")
        for cmd, lbl in (
            ([PY, "scripts/freeze_proll_state.py", "--asset", args.asset,
              "--w", str(w)], "freeze_proll_state"),
            ([PY, "scripts/enable_signal_chain.py", "--asset", args.asset,
              "--keep", str(keep), "--w", str(w), "--no-x3"], "enable (solo selezione)"),
            ([PY, "scripts/regenerate_chain_certificates.py", "--asset", args.asset],
             "certificati selezione"),
        ):
            ok, _ = sh(cmd, lbl)
            if not ok:
                return 2

    # 10 — verdetto GBM, uso 1: uscita graduata
    # Si valuta sul ledger della SOLA selezione, che è ciò che l'uscita modifica.
    # Il dimensionamento viene dopo (stadio 12): il suo dataset si costruisce dal
    # ledger FINALE della catena, che l'uscita ha già cambiato.
    print("\n[10] VERDETTO GBM — USCITA GRADUATA")
    # Se l'exit stage (policy_sweep --stage exit) ha un candidato che ha
    # battuto il proprio null, è QUELLO da validare qui: senza questo passo lo
    # stadio ritesterebbe per sempre i tier di default (trovato 2026-08-13:
    # candidato gold q=0.3 K=6 ignorato dallo stadio).
    exit_cmd = [PY, "scripts/validate_gbm_uses.py", "--asset", args.asset,
                "--only", "exit"]
    _es_p = (ROOT / "storage/research/policy_sweep" / args.asset /
             "exit_stage.json")
    if _es_p.exists():
        _es_v = json.loads(_es_p.read_text())
        _cand = (_es_v.get("verdict") or {}).get("adopt")
        # REQUISITO (AUDIT §6-ter, 2026-08-13): un candidato da harness è
        # consumabile SOLO se confermato dal null DI RICERCA (max-di-griglia),
        # non dal null per-cella che lo stage exit calcola da solo. Senza
        # questo campo la pipeline ri-adottava un candidato che il null di
        # ricerca aveva ucciso (quasi successo su gold, 13/08 sera: salvata
        # da un crash fortuito allo stadio 11).
        _nr = (_es_v.get("null_ricerca")
               or (_es_v.get("verdict") or {}).get("null_ricerca") or {})
        if _cand and _nr.get("battuto") is True:
            exit_cmd += ["--tiers", f"{_cand['q']}:{_cand['k']}"]
            print(f"    tiers candidati dall'exit stage: "
                  f"{_cand['q']}:{_cand['k']} (null di ricerca: battuto, "
                  f"p95 {_nr.get('p95')})")
        elif _cand:
            print("    candidato exit stage IGNORATO: manca la conferma del "
                  "null di ricerca (null_ricerca.battuto=true) — si validano "
                  "i tier di default")
    ok, tail = sh(exit_cmd, "validate_gbm_uses (uscita)")
    if not ok:
        print(tail[-800:])
        return 2
    gv = json.loads((root / "gbm_validation.json").read_text())
    exit_ok = bool(gv["exit_escalation"]["adopt"])
    tiers = gv["exit_escalation"]["tiers"]
    print(f"    USCITA GRADUATA: {'SÌ' if exit_ok else 'NO'}")

    # POLITICA D'USCITA DICHIARATA NELL'OVERLAY (2026-08-19). Se l'asset
    # dichiara `exit_policy.x3 = "disabled"`, il verdetto per-run NON viene
    # consumato: la regola d'uscita è UNA SOLA (time-stop dichiarato) e non
    # cambia da un'estrazione all'altra. Senza questo, lo stadio 11
    # riaccenderebbe l'X3 ogni volta che il cancello la adotta, rimettendo
    # dentro la lotteria da 15 punti che la politica esiste per togliere
    # (verbale docs/VERBALE_TIMESTOP_20260819.md). Il verdetto resta scritto
    # in gbm_validation.json come informazione, ma non governa la catena.
    _ovp = ROOT / "config" / "assets" / f"{args.asset}.json"
    _expol = (json.loads(_ovp.read_text()).get("exit_policy")
              if _ovp.exists() else None) or {}
    if str(_expol.get("x3", "")).lower() == "disabled":
        if exit_ok:
            print(f"    ⚠️  il cancello adotterebbe l'X3, ma la POLITICA "
                  f"DICHIARATA dell'asset è x3=disabled "
                  f"(time_stop={_expol.get('time_stop_bars')}): non si "
                  f"consuma il verdetto per-run.")
        else:
            print(f"    politica dichiarata x3=disabled "
                  f"(time_stop={_expol.get('time_stop_bars')}): coerente col "
                  f"verdetto del cancello.")
        exit_ok, tiers = False, None

    # 11 — X3 interlacciato se adottata
    print("\n[11] CATENA FINALE")
    if exit_ok:
        # L'accensione pretende gli artefatti X3 congelati per OGNI run
        # (sequenza di promozione: freeze_x3_state PRIMA di enable —
        # docs/PIPELINE.md). Sul percorso X3-adottata di un asset nuovo non
        # esistono ancora: si congelano QUI, non a mano (2026-08-16, lezione
        # del primo giro labAw fermo a questo stadio).
        _da_congelare = [r.name for r in sorted(root.glob("train_*"))
                         if not (r / "calibration" / "x3_state.json").exists()]
        for _tid in _da_congelare:
            ok, _ = sh([PY, "scripts/freeze_x3_state.py", "--asset", args.asset,
                        "--train-id", _tid, "--mode", "train"],
                       f"freeze_x3_state {_tid}")
            if not ok:
                return 2
        if _da_congelare:
            print(f"    x3_state congelato per {len(_da_congelare)} run")
        ok, _ = sh([PY, "scripts/enable_signal_chain.py", "--asset", args.asset,
                    "--keep", str(keep), "--w", str(w),
                    "--tiers", ",".join(f"{q}:{k}" for q, k in tiers)],
                   "accensione uscita graduata")
        if not ok:
            return 2
        ok, _ = sh([PY, "scripts/rebuild_chain_interleaved.py", "--asset", args.asset],
                   "ricostruzione interlacciata (X3 + certificati)")
        if not ok:
            return 2
    else:
        ok, _ = sh([PY, "scripts/enable_signal_chain.py", "--asset", args.asset,
                    "--keep", str(keep), "--w", str(w), "--no-x3"],
                   "uscita graduata NON adottata → catena di sola selezione")
        if not ok:
            return 2
        # Uscita graduata NON adottata → l'artefatto X3 non lo consuma nessuno:
        # va RIMOSSO, non lasciato dormiente. È la stessa dottrina dello stadio
        # 12 col dimensionamento («un certificato dichiara la politica
        # adottata») e la ragione è concreta: un x3_state congelato oggi con
        # X3=NO è ciò che un futuro flip di `x3_enabled` consumerebbe stantio e
        # in silenzio — il pattern `time_stop_override` che ha già ritirato due
        # numeri. Concordata fra le due sessioni il 2026-08-13.
        _rimossi = 0
        for _run in sorted(root.glob("train_*")):
            _cal = _run / "calibration"
            _xs = _cal / "x3_state.json"
            if _xs.exists():
                _xs.unlink()
                _rimossi += 1
            _xm = _cal / "x3_models"
            if _xm.is_dir():
                for _f in _xm.glob("seed_*.txt"):
                    _f.unlink()
                try:
                    _xm.rmdir()
                except OSError:
                    pass
        print(f"    X3 non adottata → rimosso x3_state da {_rimossi} run "
              f"(niente stato che nessuna decisione consuma)")

    # 12 — dimensionamento, sui dati DI QUESTO ASSET
    #
    # L'ordine qui è causale e non è negoziabile:
    #   a) il dataset del net-GBM si costruisce dal ledger FINALE della catena
    #      (quello che l'uscita graduata ha appena prodotto), e finisce in un file
    #      PER ASSET. Prima era un unico file globale: un asset che non lo
    #      rigenerava ereditava in silenzio il modello di gold, allenato su un
    #      altro strumento;
    #   b) si annota in OMBRA (moltiplicatori scritti, size invariata);
    #   c) si valuta;
    #   d) solo se adottato si accende e si applica il P&L dimensionato.
    print("\n[12] DIMENSIONAMENTO")
    ds_path = f"storage/research/gbm_dynamic/sizing_dataset_{args.asset}.csv"
    if args.asset == "gold":
        ds_path = "storage/research/gbm_dynamic/sizing_dataset_native.csv"

    def _write_sizing(block: dict) -> int:
        n = 0
        for cp in sorted(root.glob("train_*/config/global_config.json")):
            c = json.loads(cp.read_text())
            c["sizing"] = dict(block)
            tmp = cp.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(c, indent=2))
            tmp.replace(cp)
            n += 1
        return n

    ok, t = sh([PY, "scripts/build_sizing_dataset.py", "--asset", args.asset],
               f"dataset di dimensionamento dell'asset → {Path(ds_path).name}")
    if not ok:
        print(t[-800:])
        return 2
    _write_sizing({"enabled": False, "shadow": True, "scheme": "med",
                   "dataset": ds_path,
                   "_comment": "passata in OMBRA: annota i moltiplicatori senza "
                               "toccare la size, per poterli valutare"})
    ok, _ = sh([PY, "scripts/regenerate_chain_certificates.py", "--asset", args.asset],
               "annotazione dei moltiplicatori (ombra)")
    if not ok:
        return 2
    ok, t = sh([PY, "scripts/validate_gbm_uses.py", "--asset", args.asset,
                "--only", "sizing"], "validate_gbm_uses (dimensionamento)")
    if not ok:
        print(t[-800:])
        return 2
    gv = json.loads((root / "gbm_validation.json").read_text())
    size_ok = bool(gv["sizing"]["adopt"])
    print(f"    DIMENSIONAMENTO: {'SÌ' if size_ok else 'NO'}")
    # `shadow` NON si cabla (2026-08-13): era scritto `not size_ok` per ogni
    # asset, cioè True su btc, mentre la policy dichiarata dice che su btc il
    # dimensionamento è «spento del tutto» e solo su gold_mgc «resta in ombra»
    # (.claude/rules/pipeline.md §GBM). Il codice decideva una cosa che il
    # documento attribuisce a una scelta per-asset. Ora la scelta si legge
    # dall'overlay; assente = spento del tutto, che è il default prudente.
    # Lettura diretta dell'overlay: `run_full_pipeline` non ha ROOT in sys.path,
    # quindi `from algorithm...` qui esplode con ModuleNotFoundError e ferma la
    # pipeline a metà stadio 12 — successo il 2026-08-13, lasciando i certificati
    # senza le chiavi dello stop catastrofico (le scrive lo stadio 13, mai
    # raggiunto). L'overlay è un JSON semplice: non serve importare nulla.
    _ov_p = ROOT / f"config/assets/{args.asset}.json"
    _acfg_sz = json.loads(_ov_p.read_text()) if _ov_p.exists() else {}
    _shadow = bool(_acfg_sz.get("sizing_shadow", False)) and not size_ok
    n = _write_sizing({"enabled": bool(size_ok), "shadow": _shadow,
                       "scheme": "med", "dataset": ds_path,
                       "_comment": "verdetto di validate_gbm_uses sui dati di "
                                   "questo asset — non ereditato da altri; "
                                   "`shadow` dalla policy dell'overlay "
                                   "(sizing_shadow), non cablato"})
    print(f"    sizing.enabled={size_ok} shadow={_shadow} scritto in {n} config")
    if size_ok:
        ok, _ = sh([PY, "scripts/apply_sizing_to_certificates.py",
                    "--asset", args.asset], "annotazione P&L dimensionato")
        if not ok:
            return 2
    else:
        # Il dimensionamento NON è adottato su questo asset: i certificati non
        # devono conservare annotazioni di una passata in ombra precedente,
        # altrimenti la tabella finale e la UI leggono un P&L dimensionato che
        # nessuna politica produce. Un certificato dichiara la politica adottata.
        SZ = ("pnl_pct_sized", "sizing_mult", "sizing_applied", "sizing_scheme",
              "sizing_quintile",
              # 2026-08-13: aggiunte le PREDIZIONI della passata in ombra. Non
              # erano nella lista, e restavano nei certificati dopo un verdetto
              # NO (btc 1562/2058 trade, gold_mgc 757/1211). Il criterio, che
              # vale per ogni chiave futura: nel certificato solo ciò che serve
              # a leggere la politica ADOTTATA e i suoi effetti; ciò che serve a
              # GIUSTIFICARE un verdetto vive nella research. `sizing_pred` è
              # l'input di una valutazione, non un attributo del trade eseguito
              # (a differenza di `catastrophe_stop_price`, che resta).
              "sizing_pred", "sizing_pred_signal_bar")
        # Anche l'INTESTAZIONE va ripulita, non solo i trade: i `net_sized`
        # rimasti negli header di gold_mgc sommavano +46,4476, cioè esattamente
        # il livello ritirato il 2026-08-02. Un totale che nessuna politica
        # produce non deve poter essere riletto da nessuna parte.
        SZ_HDR = ("net_sized", "sizing_note")
        # L'evidenza non si butta: prima di rimuoverla dai certificati la si
        # archivia dove vive la ricerca, così il verdetto resta ricostruibile.
        _ev_dir = ROOT / "storage/research/gbm_dynamic" / args.asset
        _ev_dir.mkdir(parents=True, exist_ok=True)
        _ev: dict[str, list] = {}
        for tp in sorted(root.glob("train_*/oos/trades.json")):
            _d0 = json.loads(tp.read_text())
            _tr0 = _d0.get("trades", _d0) if isinstance(_d0, dict) else _d0
            _rows = [{"entry_time": t.get("entry_time"),
                      "sizing_pred": t.get("sizing_pred"),
                      "sizing_pred_signal_bar": t.get("sizing_pred_signal_bar")}
                     for t in _tr0 if "sizing_pred" in t]
            if _rows:
                _ev[tp.parents[1].name] = _rows
        if _ev:
            _ev_p = _ev_dir / "sizing_pred_shadow.json"
            _ev_p.write_text(json.dumps(
                {"asset": args.asset, "verdetto": "adopt=False",
                 "_comment": "predizioni della passata in ombra, archiviate qui "
                             "prima di essere rimosse dai certificati: "
                             "l'evidenza di un verdetto vive nella research",
                 "per_run": _ev}, indent=1))
            print(f"    evidenza in ombra archiviata: "
                  f"{_ev_p.relative_to(ROOT)} ({sum(len(v) for v in _ev.values())} trade)")

        stripped = headers = 0
        for tp in sorted(root.glob("train_*/oos/trades.json")):
            d = json.loads(tp.read_text())
            tr = d.get("trades", d) if isinstance(d, dict) else d
            hit = [t for t in tr if any(k in t for k in SZ)]
            hdr_hit = isinstance(d, dict) and any(k in d for k in SZ_HDR)
            if not hit and not hdr_hit:
                continue
            for t in hit:
                for k in SZ:
                    t.pop(k, None)
            if hdr_hit:
                for k in SZ_HDR:
                    d.pop(k, None)
                headers += 1
            tmp = tp.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(d, indent=1))
            tmp.replace(tp)
            stripped += len(hit)
        print(f"    dimensionamento non adottato → rimosse annotazioni "
              f"residue da {stripped} trade e da {headers} intestazioni")

    # 13-15 — stop catastrofico, punto fisso, preflight
    print("\n[13-15] STOP CATASTROFICO · PUNTO FISSO · PREFLIGHT")
    for cmd, lbl in (
        ([PY, "scripts/freeze_catastrophe_stop.py", "--asset", args.asset],
         "stop catastrofico"),
        ([PY, "scripts/verify_fixed_point.py", "--asset", args.asset],
         "punto fisso da zero"),
        ([PY, "scripts/preflight_chain.py", "--asset", args.asset, "--full"],
         "preflight completo"),
    ):
        ok, tail = sh(cmd, lbl)
        if not ok:
            print(tail[-600:])
            return 2

    # 16 — tabella finale
    print("\n[16] RISULTATO DEFINITIVO")
    rows, tot_e, tot_s = [], 0.0, 0.0
    for p in sorted(root.glob("train_*/oos/trades.json")):
        d = json.loads(p.read_text())
        tr = d.get("trades", d) if isinstance(d, dict) else d
        if not tr:
            continue
        e = sum(float(t.get("pnl_pct_net", 0)) for t in tr)
        # colonna dimensionata SOLO se il verdetto l'ha adottata su questo asset
        s = (sum(float(t.get("pnl_pct_sized", t.get("pnl_pct_net", 0))) for t in tr)
             if size_ok else e)
        rows.append((p.parent.parent.name[6:12], len(tr), e, s))
        tot_e += e
        tot_s += s
    _sz_hdr = "+dimension." if size_ok else "(dim. NO)"
    print(f"\n{'mese':>8} | {'trade':>6} | {'catena':>9} | {_sz_hdr:>11}")
    print("-" * 44)
    for m, n_, e, s in rows:
        print(f"{m:>8} | {n_:6d} | {e:+9.3f} | {s:+11.3f}")
    print("-" * 44)
    print(f"{'TOTALE':>8} | {sum(r[1] for r in rows):6d} | {tot_e:+9.3f} | {tot_s:+11.3f}")
    print(f"\nmesi positivi: {sum(1 for r in rows if r[2] > 0)}/{len(rows)} "
          f"(dimensionato {sum(1 for r in rows if r[3] > 0)}/{len(rows)}) · "
          f"peggiore {min(r[2] for r in rows):+.3f}")
    print(f"\nCATENA {args.asset.upper()}: selezione keep={keep} W={w} · "
          f"uscita graduata {'SÌ ' + str(tiers) if exit_ok else 'NO'} · "
          f"dimensionamento {'SÌ' if size_ok else 'NO'}")
    print("=" * 70)

    # 17 — STATISTICHE UI (2026-08-19, richiesta utente): se l'overlay
    # dichiara `ui_stats.enabled`, a ogni rigenerazione dei certificati si
    # rigenerano ANCHE il walk-forward delle barriere e il dual ledger, così
    # la web UI (entrambe le modalità, trade con soglie TP/SL e stop di
    # sicurezza) resta allineata al mese nuovo senza passi manuali. Un
    # fallimento è VISIBILE ma non blocca la catena (la UI è a valle).
    _ui = (json.loads((ROOT / "config" / "assets" / f"{args.asset}.json")
                      .read_text()).get("ui_stats") or {})
    if _ui.get("enabled"):
        print("\n[17] STATISTICHE UI (walk-forward barriere + dual ledger)")
        _c = str(_ui.get("costo_pct", 0.0076))
        _rr = f"storage/runs_{args.asset}"
        ok, _t = sh([PY, "scripts/research/app_barriere_walkforward.py",
                     "--asset", args.asset, "--runs-root", _rr,
                     "--costo-pct", _c], "walk-forward barriere",
                    allow_fail=True)
        if ok:
            ok, _t = sh([PY, "scripts/research/dual_ledger.py",
                         "--asset", args.asset, "--runs-root", _rr,
                         "--costo-pct", _c], "dual ledger", allow_fail=True)
        if not ok:
            print("    ⚠️  statistiche UI NON aggiornate — la catena resta "
                  "valida; rilanciare a mano i due script di ui_stats")
    return 0


if __name__ == "__main__":
    sys.exit(main())
