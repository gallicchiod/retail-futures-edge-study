"""Il sorgente di `lstm_orchestrator.py` e' davvero il codice che girava?

    venv/bin/python scripts/verifica_sorgente_orchestrator.py

Fino al 01/09/2026 questo modulo esisteva solo come `.pyc`: bytecode senza
sorgente, sul percorso del training e del live. Il sorgente e' stato
ricostruito, e questa verifica esiste perche' «ricostruito» non e' una cosa da
credere sulla parola.

Due domande, entrambe con risposta verificabile:

  1. **La ricostruzione e' fedele?** Il sorgente ricostruito, compilato,
     produce **byte per byte** lo stesso bytecode del `.pyc` che girava —
     tutti i blocchi di codice, non «quasi tutti».

  2. **Cosa e' cambiato dopo?** Fra il ricostruito e il modulo attivo devono
     esserci SOLO le modifiche dichiarate (la chiusura del difetto di
     determinismo). Qualunque altra differenza e' codice entrato senza
     giustificazione, e va vista.

Le evidenze stanno in `storage/evidence/ricostruzione_orchestrator/` e non si
toccano: sono il termine di paragone.
"""
from __future__ import annotations

import marshal
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
EVIDENZE = RADICE / "storage" / "evidence" / "ricostruzione_orchestrator"
BYTECODE = EVIDENZE / "lstm_orchestrator_20260516.pyc"
RICOSTRUITO = EVIDENZE / "lstm_orchestrator_ricostruito.py"
ATTIVO = RADICE / "algorithm" / "lstm" / "lstm_orchestrator.py"

# Le uniche funzioni che possono differire fra il ricostruito e il modulo
# attivo: quelle toccate dalla chiusura del difetto di determinismo
# (docs/DIFETTO_DETERMINISMO_20260901.md). Il confronto e' sul CODICE COMPILATO,
# non sul testo: commenti e documentazione non contano, e non devono contare —
# altrimenti scrivere una spiegazione farebbe fallire la verifica.
BLOCCHI_MODIFICATI = {
    # il generatore seedato ora si crea sempre (niente ramo non seedato)
    "<module>.LSTMOrchestrator._create_sequence_generator",
    # i pool si rimescolano solo con quel generatore
    "<module>.LSTMOrchestrator._create_sequence_generator._refresh_pools",
    # il corpo della classe cambia quando un metodo viene rimosso: e' una
    # conseguenza di BLOCCHI_RIMOSSI, non una modifica a se'
    "<module>.LSTMOrchestrator",
}

# Blocchi RIMOSSI dopo la ricostruzione, con la ragione. Un metodo si toglie
# solo se e' dichiarato deprecato nel codice E non ha chiamanti: entrambe le
# condizioni, verificate, non una delle due.
BLOCCHI_RIMOSSI = {
    # si dichiarava deprecato da solo ("usa _decide_and_train_if_needed") e
    # nessuno lo chiamava: 29 righe di seconda strada
    "<module>.LSTMOrchestrator._train_lstm_model",
}


def blocchi(code, prefisso: str = "") -> dict:
    """Mappa nome-qualificato -> code object, ricorsivamente."""
    nome = prefisso + code.co_name
    fuori = {nome: code}
    for costante in code.co_consts:
        if hasattr(costante, "co_code"):
            fuori.update(blocchi(costante, nome + "."))
    return fuori


def main() -> int:
    for f in (BYTECODE, RICOSTRUITO, ATTIVO):
        if not f.exists():
            raise SystemExit(f"evidenza mancante: {f}")

    print("VERIFICA DEL SORGENTE RICOSTRUITO — algorithm/lstm/lstm_orchestrator.py")
    print("=" * 72)

    # ── 1. fedelta' della ricostruzione ──────────────────────────────────────
    print("\n[1/2] Il ricostruito produce lo stesso bytecode di cio' che girava?")
    originale = blocchi(marshal.loads(BYTECODE.read_bytes()[16:]))
    # `dont_inherit=True` NON e' un dettaglio: questo file dichiara
    # `from __future__ import annotations`, e senza quel parametro il flag si
    # propagherebbe alla compilazione qui sotto, cambiando il bytecode di ogni
    # funzione annotata. La verifica direbbe «diverso» per colpa propria.
    ricostruito = blocchi(compile(RICOSTRUITO.read_text(),
                                  "algorithm/lstm/lstm_orchestrator.py", "exec",
                                  dont_inherit=True))
    comuni = set(originale) & set(ricostruito)
    identici = [k for k in comuni if originale[k].co_code == ricostruito[k].co_code]
    mancanti = set(originale) - set(ricostruito)
    problemi = []
    print(f"   blocchi: originale {len(originale)} · ricostruito {len(ricostruito)}")
    print(f"   bytecode identico: {len(identici)}/{len(comuni)}")
    if mancanti:
        problemi.append(f"{len(mancanti)} blocchi assenti dal ricostruito")
        for k in sorted(mancanti)[:5]:
            print(f"   ❌ assente: {k}")
    for k in sorted(set(comuni) - set(identici))[:5]:
        problemi.append(f"bytecode diverso in {k}")
        print(f"   ❌ diverso: {k}")
    if not problemi:
        print(f"   ✅ ricostruzione FEDELE — tutti i {len(originale)} blocchi coincidono")

    # ── 2. cosa e' cambiato dopo la ricostruzione ────────────────────────────
    print("\n[2/2] Fra il ricostruito e il modulo attivo differisce solo cio' che e' dichiarato?")
    attivo = blocchi(compile(ATTIVO.read_text(),
                             "algorithm/lstm/lstm_orchestrator.py", "exec",
                             dont_inherit=True))
    comuni2 = set(ricostruito) & set(attivo)
    cambiati = {k for k in comuni2 if ricostruito[k].co_code != attivo[k].co_code}
    nuovi = set(attivo) - set(ricostruito)
    spariti = set(ricostruito) - set(attivo)
    print(f"   blocchi con codice cambiato: {len(cambiati)} · nuovi: {len(nuovi)} · rimossi: {len(spariti)}")
    non_dichiarati = cambiati - BLOCCHI_MODIFICATI
    for k in sorted(non_dichiarati):
        problemi.append(f"codice cambiato senza dichiarazione in {k}")
        print(f"   ❌ cambiato ma non dichiarato: {k}")
    for k in sorted(spariti - BLOCCHI_RIMOSSI):
        problemi.append(f"blocco sparito senza dichiarazione: {k}")
        print(f"   ❌ sparito ma non dichiarato: {k}")
    for k in sorted(nuovi):
        problemi.append(f"blocco comparso: {k}")
        print(f"   ❌ blocco comparso: {k}")
    for k in sorted(spariti & BLOCCHI_RIMOSSI):
        print(f"   ✅ rimosso come dichiarato: {k}")
    for k in sorted(cambiati & BLOCCHI_MODIFICATI):
        print(f"   ✅ cambiato come dichiarato: {k}")
    if not (non_dichiarati or nuovi or (spariti - BLOCCHI_RIMOSSI)):
        print("   ✅ nessuna modifica oltre a quelle dichiarate")

    print("\n" + "=" * 72)
    if problemi:
        print("❌ VERIFICA FALLITA:")
        for p in problemi:
            print(f"   · {p}")
        return 1
    print("✅ Il modulo attivo E' il codice che girava, piu' le sole correzioni dichiarate.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
