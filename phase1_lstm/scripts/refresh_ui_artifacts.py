"""LA strada unica per gli artefatti UI di un asset in catena (26/08).

Chi genera i trade genera anche la UI: questo script è chiamato in automatico
alla fine del simulatore (gold_live.py main) e dal loop live (aggiorna-ui-live).
Nessun altro percorso è ammesso — se aggiorni i trade a mano, chiami QUESTO.

Passi (tutti canonici, fail-loud):
  1. sync_oos_to_position_events  — eventi + registro backend (mese corrente);
     preserva gli eventi live_* del motore (rimpiazza solo i propri oossim_*)
  2. app_barriere_walkforward     — cella TP/SL walk-forward (saltabile nel loop)
  3. dual_ledger                  — statistiche due modalità (automate + app)

Parametri per asset nel blocco `ui_stats` dell'overlay config/assets/<A>.json:
  costo_pct (obbligatorio) · era_start (solo dove esiste un'era live).
Blocco assente = errore duro: niente default silenziosi.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(cmd: list[str], nome: str) -> None:
    """Esegue un passo canonico; fallimento = errore duro con log in chiaro."""
    print(f"[refresh-ui] {nome}: {' '.join(cmd[1:])}")
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit(f"[refresh-ui] PASSO FALLITO ({nome}, rc={r.returncode}) — "
                         "la UI NON è aggiornata: correggere prima di proseguire")


def main() -> None:
    ap = argparse.ArgumentParser(description="Artefatti UI per asset in catena — strada unica")
    ap.add_argument("--asset", required=True)
    ap.add_argument("--skip-walkforward", action="store_true",
                    help="salta il walk-forward (loop live: la cella non cambia intra-mese)")
    args = ap.parse_args()

    overlay_p = ROOT / "config" / "assets" / f"{args.asset}.json"
    if not overlay_p.exists():
        raise SystemExit(f"[refresh-ui] overlay assente: {overlay_p}")
    o = json.loads(overlay_p.read_text())
    ui = o.get("ui_stats")
    if not isinstance(ui, dict) or "costo_pct" not in ui:
        raise SystemExit(f"[refresh-ui] blocco ui_stats.costo_pct assente in {overlay_p.name}: "
                         "va dichiarato, nessun default silenzioso")
    runs_root = o["paths"]["runs_root"]
    tid = (o.get("training") or {}).get("active_train_id") or o.get("active_train_id")
    if not tid:
        raise SystemExit(f"[refresh-ui] active_train_id assente in {overlay_p.name}")
    costo = str(ui["costo_pct"])
    py = sys.executable

    sync_cmd = [py, "scripts/sync_oos_to_position_events.py",
                "--train-id", tid, "--asset", args.asset, "--apply", "--mirror-history"]
    if ui.get("era_start"):
        sync_cmd += ["--era-start", str(ui["era_start"])]
    _run(sync_cmd, "sync eventi+registro")

    if not args.skip_walkforward:
        _run([py, "scripts/research/app_barriere_walkforward.py",
              "--asset", args.asset, "--runs-root", runs_root, "--costo-pct", costo],
             "walk-forward barriere")

    _run([py, "scripts/research/dual_ledger.py",
          "--asset", args.asset, "--runs-root", runs_root, "--costo-pct", costo],
         "dual ledger (due modalità)")
    print(f"[refresh-ui] ✅ UI completa per {args.asset} (train {tid})")


if __name__ == "__main__":
    main()
