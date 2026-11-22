"""Riga di comando della pipeline pulita.

    python -m pipeline sigilla --asset GC ES                     # ricalcola pipeline/sigilli.json (solo prima di un commit)
    python -m pipeline goal-train --asset GC ES --da 2017-01-01 --a 2025-09-26 [--fino-a 1.4v|3|3v|4|4v|5|5v] [--livello L] [--repliche] [--prova]
        # gli stadi in ordine (1.2 → 1.3 → 2 → 2v → 1.4 → 1.4v), saltando quelli il cui manifest di stadio dice che nulla è cambiato
    python -m pipeline dati --asset GC --mese 2024-11 [--prova]  # step 1 su un mese di etichette di sessione
    python -m pipeline dati --asset GC --da 2025-03-03 --a 2025-03-14
    python -m pipeline verifica-dati --asset GC --mese 2024-11 [--cartella …]   # rilancio al bit e spostamento
    python -m pipeline input --asset GC --da 2024-09-16 --a 2024-11-29 --dati 5b54b43 [--prova]   # step 2
    python -m pipeline verifica-input --asset GC --da … --a … --dati 5b54b43 [--cartella …]
    python -m pipeline confronta-def --asset GC --da … --a … --dati 5b54b43 --confronto 2024-11 [--cartella …]
    python -m pipeline misura-volume --asset GC --da … --a … --dati 5b54b43 --confronto 2024-11 [--cartella …]
    python -m pipeline prep --asset GC --da … --a … --dati 5b54b43 --input 4e06d32 --confronto 2024-11 [--prova]  # step 3
    python -m pipeline verifica-prep --asset GC --da … --a … --dati 5b54b43 --input 4e06d32 [--cartella …]
    python -m pipeline proponi-eccezioni --asset GC --da … --a … [--verifica]   # proposte di eccezione dello step 1
    python -m pipeline accetta-eccezioni --asset GC --file eccezioni_proposte/….json \
        --lettore "…" --letti <id del campione> …                            # sigilla le classi di calendario
    python -m pipeline accetta-eccezioni-conferma --asset GC --file eccezioni_proposte/….json \
        --accettante "…"      # periodo di conferma: sigilla in blocco le voci senza prezzi, senza lettura (NOTA2 D3)
    python -m pipeline sigilla-a-mano --asset GC --file …                    # voci «da spiegare», una per una, a mano
    python -m pipeline campione-sigilli --asset GC --da … --a … --n … --seme … --uscita …   # campione per la revisione

Le prove si lanciano con systemd-run (tetto di memoria per processo, nice 19, ionice idle): vedi PIANO_PIPELINE.md.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import logging
import sys
from pathlib import Path

from pipeline.comune.config import ConfigError, scrivi_sigilli
from pipeline.comune.taglio import TaglioViolato
from pipeline.goal_train import LIVELLI, MESE_CONTROLLI_PREDEFINITO, ORDINE as ORDINE_STADI, goal_train

LOG = logging.getLogger("pipeline")


def _finestra(a: argparse.Namespace) -> tuple[dt.date, dt.date]:
    """--mese AAAA-MM oppure --da/--a (date di sessione comprese)."""
    if a.mese:
        anno, mese = (int(x) for x in a.mese.split("-"))
        return dt.date(anno, mese, 1), dt.date(anno, mese, calendar.monthrange(anno, mese)[1])
    if a.da and a.a:
        d0, d1 = dt.date.fromisoformat(a.da), dt.date.fromisoformat(a.a)
        if d1 < d0:
            raise ConfigError(f"finestra rovesciata: {d0} → {d1}")
        return d0, d1
    raise ConfigError("serve --mese oppure --da e --a")


def main(argv: list[str] | None = None) -> int:
    """Punto d'ingresso: un comando per volta, codice d'uscita ≠ 0 a ogni errore."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    p = argparse.ArgumentParser(prog="python -m pipeline")
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("sigilla")
    s.add_argument("--asset", nargs="+", required=True)
    q = sub.add_parser("goal-train")
    q.add_argument("--asset", nargs="+", required=True)
    q.add_argument("--mese")
    q.add_argument("--da")
    q.add_argument("--a")
    q.add_argument("--fino-a", dest="fino_a", choices=list(ORDINE_STADI), help="ultimo stadio da eseguire (compreso)")
    q.add_argument("--livello", choices=list(LIVELLI), default=None,
                   help="livello dello sweep: assente = il predefinito di ogni stadio (stadio 3 esteso, stadio 4 completo, stadio 5 esteso); "
                        "esteso porta anche lo stadio 4 a 86 celle (non definitivo a valle); rapido solo con --prova")
    q.add_argument("--repliche", action="store_true",
                   help="stadio 4: aggiunge il confronto col caso (caso.json); da usare quando cambiano i dati. Con lo stadio 5 e' un errore duro")
    q.add_argument("--mese-controlli", default=MESE_CONTROLLI_PREDEFINITO,
                   help="mese dei controlli dello stadio 1.4, AAAA-MM (predefinito %(default)s, quello delle uscite di riferimento)")
    q.add_argument("--prova", action="store_true")
    q = sub.add_parser("proponi-eccezioni")
    q.add_argument("--asset", required=True)
    q.add_argument("--mese")
    q.add_argument("--da")
    q.add_argument("--a")
    q.add_argument("--verifica", action="store_true",
                   help="ignora le eccezioni già sigillate (solo per confrontare lo strumento con quelle scritte a mano)")
    q.add_argument("--riscaldamento-giorni", type=int, default=0,
                   help="giorni di calcolo prima della finestra, per la scala dei salti delle prime barre")
    q = sub.add_parser("accetta-eccezioni")
    q.add_argument("--asset", required=True)
    q.add_argument("--file", required=True)
    q.add_argument("--lettore", required=True, help="chi ha letto il campione")
    q.add_argument("--letti", nargs="*", default=[], help="id delle voci lette (tutto il campione)")
    q.add_argument("--tutte-lette", action="store_true", help="tutte le voci delle proposte sono state lette")
    q = sub.add_parser("accetta-eccezioni-conferma")
    q.add_argument("--asset", required=True)
    q.add_argument("--file", required=True)
    q.add_argument("--accettante", required=True,
                   help="chi accetta in blocco, senza lettura, le voci del periodo di conferma (resta nel sigillo)")
    q = sub.add_parser("sigilla-a-mano")
    q.add_argument("--asset", required=True)
    q.add_argument("--file", required=True, help="spiegazioni scritte a mano, una per voce")
    q = sub.add_parser("campione-sigilli")
    q.add_argument("--asset", nargs="+", required=True)
    q.add_argument("--da", required=True)
    q.add_argument("--a", required=True)
    q.add_argument("--n", type=int, required=True)
    q.add_argument("--seme", type=int, required=True)
    q.add_argument("--uscita", required=True)
    for nome in ("dati", "verifica-dati", "input", "verifica-input", "confronta-def", "misura-volume", "prep",
                 "verifica-prep"):
        q = sub.add_parser(nome)
        q.add_argument("--asset", required=True)
        q.add_argument("--mese")
        q.add_argument("--da")
        q.add_argument("--a")
        if nome in ("input", "verifica-input", "confronta-def", "misura-volume", "prep", "verifica-prep"):
            q.add_argument("--dati", required=True, help="cartella delle uscite dello step 1 (commit a 7 cifre o «prova»)")
        if nome in ("prep", "verifica-prep"):
            q.add_argument("--input", required=True, help="cartella delle uscite dello step 2 (commit a 7 cifre o «prova»)")
        if nome in ("confronta-def", "misura-volume", "prep"):
            q.add_argument("--confronto", required=True, help="mese del confronto o dei controlli, AAAA-MM")
        if nome in ("dati", "input", "prep"):
            q.add_argument("--prova", action="store_true")
        else:
            q.add_argument("--cartella", help="uscite ufficiali da verificare (predefinita: quella del commit attuale)")
    a = p.parse_args(argv)
    try:
        if a.comando == "sigilla":
            voci = scrivi_sigilli(a.asset)
            print(json.dumps(voci, indent=1, ensure_ascii=False))
            return 0
        if a.comando == "goal-train":
            d0, d1 = _finestra(a)
            rapporto = goal_train(a.asset, d0, d1, a.prova, a.fino_a, a.mese_controlli, a.livello, repliche=a.repliche)
            print(json.dumps(rapporto, indent=1, ensure_ascii=False))
            return 0
        if a.comando in ("proponi-eccezioni", "accetta-eccezioni", "accetta-eccezioni-conferma", "sigilla-a-mano",
                         "campione-sigilli"):
            from pipeline.s01_dati import eccezioni as EC
            oggi = dt.datetime.now(dt.timezone.utc).date()
            if a.comando == "proponi-eccezioni":
                d0, d1 = _finestra(a)
                print(EC.proponi(a.asset, d0, d1, a.verifica, a.riscaldamento_giorni))
                return 0
            if a.comando == "campione-sigilli":
                testo = EC.campione_per_revisione(a.asset, dt.date.fromisoformat(a.da), dt.date.fromisoformat(a.a),
                                                  a.n, a.seme)
                Path(a.uscita).write_text(testo, encoding="utf-8")
                print(a.uscita)
                return 0
            if a.comando == "sigilla-a-mano":
                esito = EC.aggiungi_a_mano(a.asset, Path(a.file), oggi)
            elif a.comando == "accetta-eccezioni-conferma":
                esito = EC.accetta_conferma(a.asset, Path(a.file), a.accettante, oggi)
            else:
                letti = a.letti
                if a.tutte_lette:   # le voci senza prezzi del periodo di conferma non si leggono: non entrano
                    letti = [v["id"] for v in json.loads(Path(a.file).read_text(encoding="utf-8"))["voci"]
                             if v["classe"] != EC.DA_SPIEGARE and not v.get("senza_prezzi")]
                esito = EC.accetta(a.asset, Path(a.file), letti, a.lettore, oggi)
            print(json.dumps(esito, indent=1, ensure_ascii=False))
            return 0
        if a.comando in ("prep", "verifica-prep"):
            from pipeline.s01_dati import s1_4_prezzi_costi as S3
            d0, d1 = _finestra(a)
            if a.comando == "prep":
                print(S3.esegui(a.asset, d0, d1, a.dati, a.input, a.confronto, a.prova))
                return 0
            from pipeline.comune.config import carica
            from pipeline.comune.manifesto import versione_codice
            from pipeline.s01_dati.verifica3 import verifica as verifica3
            cfg = carica(a.asset)
            cartella = (Path(a.cartella) if a.cartella
                        else S3.cartella(cfg, a.asset, S3.NOME_STEP, d0, d1, versione_codice()["commit"][:7]))
            esito = verifica3(a.asset, d0, d1, a.dati, a.input, cartella)
            print(json.dumps({k: v for k, v in esito.items() if k != "spostamento"}, indent=1, ensure_ascii=False))
            return 0 if esito["passa"] else 2
        if a.comando in ("input", "verifica-input", "confronta-def", "misura-volume"):
            from pipeline.s02_ingressi import step2_input as S2
            d0, d1 = _finestra(a)
            if a.comando == "input":
                print(S2.esegui(a.asset, d0, d1, a.dati, a.prova))
                return 0
            from pipeline.comune.config import carica
            from pipeline.comune.manifesto import scrivi_json, versione_codice
            cfg = carica(a.asset)
            cartella = (Path(a.cartella) if a.cartella
                        else S2.cartella_uscite(cfg, a.asset, d0, d1, versione_codice()["commit"], prova=False))
            if a.comando == "verifica-input":
                from pipeline.s02_ingressi.verifica2 import verifica as verifica2
                esito = verifica2(a.asset, d0, d1, a.dati, cartella)
                print(json.dumps({k: v for k, v in esito.items() if k != "spostamento"}, indent=1, ensure_ascii=False))
                return 0 if esito["passa"] else 2
            anno, mese = (int(x) for x in a.confronto.split("-"))
            da = f"{anno:04d}-{mese:02d}-01"
            a_ = f"{anno + (mese == 12):04d}-{mese % 12 + 1:02d}-01"
            if a.comando == "confronta-def":
                from pipeline.comune.calendario import Calendario
                from pipeline.s02_ingressi.confronto_def import confronta
                cal = Calendario.da_config(cfg.calendario, cfg.attivo["calendario"]["gruppo"])
                speciali = sorted(str(g) for g in cal.speciali if da <= str(g) < a_)
                esito = confronta(a.asset, cartella, da, a_, speciali)
                esito["commit"] = versione_codice()["commit"]
                scrivi_json(esito, cartella / f"equivalenza_def_{a.confronto}.json")
            else:
                from pipeline.s01_dati.misura_volume import misura
                esito = misura(a.asset, cartella, a.dati, d0, d1, da, a_)
                esito["commit"] = versione_codice()["commit"]
                scrivi_json(esito, cartella / f"volume_{a.confronto}.json")
            print(cartella)
            return 0
        from pipeline.s01_dati.s1_2_continui import cartella_uscite, esegui
        d0, d1 = _finestra(a)
        if a.comando == "dati":
            cartella = esegui(a.asset, d0, d1, a.prova)
            print(cartella)
            return 0
        from pipeline.comune.config import carica
        from pipeline.comune.manifesto import versione_codice
        from pipeline.s01_dati.s1_3_controlli import verifica
        cfg = carica(a.asset)
        cartella = (Path(a.cartella) if a.cartella
                    else cartella_uscite(cfg, a.asset, d0, d1, versione_codice()["commit"], prova=False))
        esito = verifica(a.asset, d0, d1, cartella)
        print(json.dumps(esito, indent=1, ensure_ascii=False))
        return 0 if esito["passa"] else 2
    except (ConfigError, TaglioViolato) as e:
        LOG.error("%s", e)
        return 1
    except Exception as e:  # ControlloFallito e ogni altro errore: lo step si ferma senza uscite
        LOG.error("%s: %s", type(e).__name__, e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
