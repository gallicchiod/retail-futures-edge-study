"""Lettura delle fonti Databento in sola lettura, dal loro percorso (delega, regola 2: i dati non si copiano).

Ogni file si controlla prima di leggerlo: sha256 uguale al manifesto di quadro_ricerca, istante massimo (dal piè di
pagina) prima del taglio. Si leggono solo le righe della finestra richiesta, con i filtri di pyarrow.

Ogni sorgente (barre a 1 minuto, quote del contratto negoziato, mappa del continuo dall'intestazione del DBN, codici dei
contratti, simbologia del continuo delle quote, seconda fonte di quote ai roll) ha due forme di config (nota di
chiarimento del 18/10/2026, B5 a):

* file unico, la forma di sempre: un file, le chiavi di oggi, cartella e manifesto in ``comune.json → fonti``;
* segmenti: la chiave ``segmenti`` del nodo della sorgente è una lista ordinata di segmenti contigui [da, a) in UTC,
  ciascuno con TUTTE le chiavi del file unico della propria sorgente (cartella, manifesto, file, campo dello sha, DBN,
  simbolo del continuo, mappa dei codici, secondo i casi): il periodo nuovo si aggiunge in file nuovi senza toccare i
  file vecchi né i loro manifesti. ``segmenti`` e le chiavi del file unico nello stesso nodo sono un errore.

Esempio, ``ricerca.minuto`` di un asset a due segmenti (le altre sorgenti hanno la stessa forma)::

    "minuto": {"segmenti": [
        {"da": "2010-06-06", "a": "2025-09-28", "cartella": "…/databento", "manifest": "manifest_minuto.json",
         "sha256_manifest": "<sha256 del manifesto>", "campo_sha": "sha256_parquet", "campo_sha_dbn": "sha256_dbn",
         "file": "minuto_GC.parquet", "chiave_manifest": "minuto_GC", "dbn": "minuto_GC.dbn.zst", "continuo": "GC.v.0"},
        {"da": "2025-09-28", "a": "2026-10-17", "cartella": "…/conferma", "manifest": "manifest_conferma.json",
         "sha256_manifest": "<sha256 del manifesto>", "campo_sha": "sha256_parquet", "campo_sha_dbn": "sha256_dbn",
         "file": "minuto_GC.parquet", "chiave_manifest": "minuto_GC", "dbn": "minuto_GC.dbn.zst", "continuo": "GC.v.0"}]}

Nella forma a segmenti ogni manifesto di quadro_ricerca (barre, quote, mappa del continuo) è sigillato in config:
``sha256_manifest`` del segmento, obbligatoria, controllata prima di leggere le voci del manifesto
(``verifica_manifest_del_segmento``); e ogni mappa dei codici dei contratti (``ricerca.simboli``) ha il suo ``sha256``,
obbligatorio e controllato prima della lettura (come la simbologia della seconda fonte). La forma a file unico non ha
queste chiavi e non cambia.

``da`` e ``a`` sono date UTC («2025-09-28», mezzanotte UTC) o istanti ISO con fuso a mezzanotte UTC, come
``taglio_utc``; ``a`` è escluso. Un segmento si legge con gli stessi controlli del file unico (sha contro il proprio
manifesto, massimo del piè di pagina contro il taglio) più uno: tutte le righe del file stanno nel suo intervallo
dichiarato. Si legge solo se tocca la finestra richiesta, e solo l'intersezione; i risultati si concatenano in ordine.
Segmenti sovrapposti, fuori ordine o con un buco fra le date dichiarate sono un errore. Fino al taglio la finestra deve
stare nei segmenti; prima del primo, come per un file che comincia dopo, la storia comincia dopo. Con la forma a file
unico niente di tutto questo si applica: il codice è lo stesso di prima, e le uscite restano identiche al bit.

Quote assenti (nota di chiarimento del 18/10/2026, B5 d; NOTA2 D6 punto 4). Nella sola sorgente delle quote del
contratto negoziato (``negoziato.quote``) un segmento può dichiarare che per il suo intervallo le quote NON ESISTONO
(mercato incrociato di cui non si sono comprate), invece del silenzio di un file che finisce prima::

    {"da": "2025-09-28", "a": "2026-10-17", "assente": true, "motivo": "quote bbo non comprate per il periodo di conferma"}

Il segmento assente porta SOLO ``da``, ``a``, ``assente`` (vero) e ``motivo`` (testo non vuoto): nessuna chiave di file;
in nessun'altra sorgente (barre, continuo della ricerca, codici, seconda fonte ai roll, simbologia) ``assente`` è
ammesso. Non si legge niente; il manifesto elenca il segmento con ``assente`` e il ``motivo`` (una voce per la lettura
delle quote e una per la mappa del continuo). ``Quote.assenti`` porta gli intervalli allo step 1, che a una riga dentro
l'assenza non lascia l'ultima quota di prima (con un file che finisce prima quella quota resterebbe, solo sempre più
vecchia). Una finestra tutta dentro segmenti assenti dà quote vuote e un continuo vuoto che porta il simbolo dichiarato
dagli altri segmenti. Le righe prima dell'intervallo restano identiche al bit a quelle di un file unico con le stesse
righe. Una sorgente con tutti i segmenti assenti è un errore: un mercato senza quote si dichiara con ``negoziato`` nullo.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune import taglio as T
from pipeline.comune.config import RADICE_REPO, Config, ConfigError, Nodo, sha256_file

NS_GIORNO = 86_400 * 1_000_000_000

# Chiavi della forma a file unico di ciascuna sorgente (nel nodo dell'asset e in ``comune.json → fonti``):
# ``segmenti`` nello stesso nodo è ambiguo, quindi un errore.
CHIAVI_FILE_UNICO_FONTE = ("file", "chiave_manifest", "dbn", "continuo", "cartella", "manifest", "campo_sha",
                           "campo_sha_dbn")
CHIAVI_FILE_UNICO_SIMBOLI = ("file", "chiave", "cartella")
CHIAVI_FILE_UNICO_SIMBOLOGIA = ("file", "sha256", "chiave")
CHIAVI_FILE_UNICO_QUOTE_ROLL = ("cartella", "manifest", "sha256_manifest", "schema", "file", "campo_sha")


@dataclass(frozen=True)
class Barre:
    """Barre a 1 minuto del contratto di ricerca: istante d'inizio (ns UTC), OHLC non corretti, volume, contratto."""

    ts: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    inst: np.ndarray


@dataclass(frozen=True)
class Quote:
    """Quote bbo-1m del contratto negoziato: istante di campionamento ts_recv (ns UTC), bid, ask, contratto.

    ``assenti``: gli intervalli [da, a) in ns UTC che la config dichiara senza quote (segmenti ``assente``) e che toccano
    la finestra letta; vuoto per un file unico o per segmenti tutti con i dati. Le righe che cominciano dentro un
    intervallo non hanno quota, e nemmeno quelle dopo, finché non esce una quota nuova (``calcola`` dello step 1)."""

    ts: np.ndarray
    bid: np.ndarray
    ask: np.ndarray
    inst: np.ndarray
    assenti: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True)
class Fonte:
    """Un file letto, con quanto serve al manifesto."""

    ruolo: str
    percorso: str
    sha256: str
    sha256_atteso: str
    righe_lette: int
    ts_min_letto: str
    ts_max_letto: str
    ts_max_file: str


def _voce_manifest(cartella: Path, manifest: str, chiave: str) -> dict:
    """Voce di un file nel manifesto di quadro_ricerca."""
    p = cartella / manifest
    try:
        dati = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"manifesto non leggibile: {p} ({e})") from e
    if chiave not in dati.get("file", {}):
        raise ConfigError(f"{p.name}: nessuna voce «{chiave}»")
    return dati["file"][chiave]


def _verifica_sha(percorso: Path, atteso: str, nome: str) -> str:
    """sha256 del file uguale a quello del manifesto, altrimenti errore."""
    trovato = sha256_file(percorso)
    if trovato != atteso:
        raise ConfigError(f"{nome}: sha256 {trovato[:12]}… diverso dal manifesto {atteso[:12]}…")
    return trovato


def _iso(ns: int) -> str:
    return str(pd.Timestamp(int(ns), tz="UTC"))


# ------------------------------------------------------------------------------------------------ segmenti
CHIAVI_SEGMENTO_ASSENTE = frozenset({"da", "a", "assente", "motivo"})


@dataclass(frozen=True)
class Segmento:
    """Un segmento di una sorgente: intervallo [da, a) in UTC (mezzanotti) e nodo di config con le sue chiavi.

    ``assente`` (solo per le quote del contratto negoziato): per l'intervallo le quote non esistono, dichiarato in config
    con il ``motivo``; il nodo non ha chiavi di file e non si legge niente."""

    nodo: Nodo
    da_ns: int
    a_ns: int
    assente: bool = False
    motivo: str = ""

    @property
    def etichetta(self) -> str:
        """«[AAAA-MM-GG, AAAA-MM-GG)», per i messaggi e per i ruoli del manifesto."""
        return f"[{_iso(self.da_ns)[:10]}, {_iso(self.a_ns)[:10]})"

    @property
    def giorno_da(self) -> np.datetime64:
        """Primo giorno UTC del segmento."""
        return np.datetime64(self.da_ns // NS_GIORNO, "D")

    @property
    def giorno_a(self) -> np.datetime64:
        """Primo giorno UTC dopo il segmento (escluso)."""
        return np.datetime64(self.a_ns // NS_GIORNO, "D")


def a_segmenti(nodo: Nodo, chiavi_file_unico: tuple[str, ...]) -> bool:
    """Vero se il nodo di una sorgente dichiara ``segmenti``, falso se ha la forma a file unico.

    Le due forme nello stesso nodo sono un errore: non si sceglie in silenzio."""
    if not isinstance(nodo, Nodo):
        raise ConfigError("sorgente non dichiarata nella config (nodo assente)")
    con = "segmenti" in nodo
    insieme = [k for k in chiavi_file_unico if k in nodo]
    if con and insieme:
        raise ConfigError(f"{nodo.percorso}: «segmenti» insieme alle chiavi del file unico {insieme}: una forma sola")
    return con


def _confine(testo: object, dove: str) -> int:
    """Confine di un segmento in ns UTC. Una data («2025-09-28») vale la mezzanotte UTC; un istante ISO vuole il fuso
    esplicito, come ``taglio_utc``. In ogni caso cade a mezzanotte UTC: i confini sono per data UTC, come la mappa del
    continuo."""
    if not isinstance(testo, str):
        raise ConfigError(f"{dove}: serve un testo, una data o un istante ISO con fuso (trovato {testo!r})")
    try:
        ts = pd.Timestamp(testo)
    except (ValueError, TypeError, OverflowError) as e:
        raise ConfigError(f"{dove}: istante non leggibile ({testo!r}: {e})") from e
    if ts is pd.NaT:
        raise ConfigError(f"{dove}: istante non leggibile ({testo!r})")
    if ts.tzinfo is None:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", testo):
            raise ConfigError(f"{dove}: istante senza fuso ({testo!r}): una data, oppure un istante con il fuso")
        ts = ts.tz_localize("UTC")
    ns = int(ts.tz_convert("UTC").value)
    if ns % NS_GIORNO:
        raise ConfigError(f"{dove}: {testo!r} non è una mezzanotte UTC (i confini dei segmenti sono per data UTC)")
    return ns


def _assenza(n: Nodo, ammessa: bool) -> tuple[bool, str]:
    """(assente, motivo) di un segmento. Senza la chiave ``assente`` il segmento ha i dati. Con la chiave: ammessa solo
    se la sorgente lo permette (le quote del contratto negoziato), vera, con un ``motivo`` e senza altre chiavi che quelle
    di un segmento assente, perché un segmento che dichiara l'assenza e insieme un file non si sa come leggerlo."""
    if "assente" not in n:
        return False, ""
    if not ammessa:
        raise ConfigError(f"{n.percorso}: «assente» non è ammesso in questa sorgente (solo le quote del contratto "
                          "negoziato possono dichiarare un periodo senza quote)")
    if n["assente"] is not True:
        raise ConfigError(f"{n.percorso}.assente: serve true (un segmento con i dati non ha la chiave), non "
                          f"{n['assente']!r}")
    ignote = sorted(set(n.dati) - CHIAVI_SEGMENTO_ASSENTE)
    if ignote:
        raise ConfigError(f"{n.percorso}: un segmento assente porta solo {sorted(CHIAVI_SEGMENTO_ASSENTE)}, non "
                          f"{ignote}")
    motivo = n["motivo"]
    if not isinstance(motivo, str) or not motivo.strip():
        raise ConfigError(f"{n.percorso}.motivo: serve il motivo dell'assenza, un testo non vuoto (trovato {motivo!r})")
    return True, motivo


def segmenti(nodo: Nodo, ammetti_assente: bool = False) -> list[Segmento]:
    """I segmenti di ``nodo["segmenti"]``: lista non vuota di oggetti con ``da`` e ``a``, in ordine cronologico e
    contigui (l'``a`` di uno è il ``da`` del successivo). Sovrapposizione, buco o intervallo vuoto sono un errore.

    Con ``ammetti_assente`` (solo le quote del contratto negoziato) un segmento può essere dichiarato ``assente``:
    almeno uno deve avere i dati, perché una sorgente tutta assente è un mercato senza quote, e si dichiara con
    ``negoziato`` nullo."""
    grezzi = nodo["segmenti"]
    if not isinstance(grezzi, list) or not grezzi:
        raise ConfigError(f"{nodo.percorso}.segmenti: serve una lista non vuota di segmenti")
    elenco: list[Segmento] = []
    for i, g in enumerate(grezzi):
        if not isinstance(g, dict):
            raise ConfigError(f"{nodo.percorso}.segmenti[{i}]: serve un oggetto con le chiavi del segmento")
        n = Nodo(g, f"{nodo.percorso}.segmenti[{i}]")
        assente, motivo = _assenza(n, ammetti_assente)
        s = Segmento(nodo=n, da_ns=_confine(n["da"], f"{n.percorso}.da"), a_ns=_confine(n["a"], f"{n.percorso}.a"),
                     assente=assente, motivo=motivo)
        if s.da_ns >= s.a_ns:
            raise ConfigError(f"{n.percorso}: intervallo vuoto o rovesciato ({n['da']} → {n['a']})")
        elenco.append(s)
    for s, t in zip(elenco, elenco[1:]):
        if t.da_ns < s.a_ns:
            raise ConfigError(f"{nodo.percorso}: segmenti sovrapposti o fuori ordine, {s.etichetta} e {t.etichetta}")
        if t.da_ns > s.a_ns:
            raise ConfigError(f"{nodo.percorso}: buco fra i segmenti {s.etichetta} e {t.etichetta}")
    if all(s.assente for s in elenco):
        raise ConfigError(f"{nodo.percorso}: tutti i segmenti sono dichiarati assenti; un mercato senza quote si dichiara "
                          "con il nodo «negoziato» nullo")
    return elenco


def _toccano(elenco: list[Segmento], da_ns: int, a_ns: int) -> list[tuple[Segmento, int, int]]:
    """I segmenti che toccano [da, a), ciascuno con la propria intersezione con la finestra (ordine della config)."""
    toccati = []
    for s in elenco:
        lo, hi = max(da_ns, s.da_ns), min(a_ns, s.a_ns)
        if lo < hi:
            toccati.append((s, lo, hi))
    return toccati


def _toccano_o_errore(nodo: Nodo, da_ns: int, a_ns: int,
                      ammetti_assente: bool = False) -> list[tuple[Segmento, int, int]]:
    """``_toccano`` sui segmenti del nodo; nessun segmento che tocchi la finestra è un errore."""
    toccati = _toccano(segmenti(nodo, ammetti_assente), da_ns, a_ns)
    if not toccati:
        raise ConfigError(f"{nodo.percorso}: nessun segmento tocca la finestra [{_iso(da_ns)}, {_iso(a_ns)})")
    return toccati


def _con_segmento(voce: dict, s: Segmento) -> dict:
    """Voce del manifesto dello step con, in coda, l'intervallo dichiarato del segmento da cui viene."""
    return {**voce, "segmento_da": _iso(s.da_ns)[:10], "segmento_a": _iso(s.a_ns)[:10]}


def _voce_assente(ruolo: str, s: Segmento) -> dict:
    """Voce del manifesto dello step per un segmento dichiarato assente: nessun file letto, nessuno sha, il motivo
    scritto in config."""
    return _con_segmento({"ruolo": f"{ruolo} {s.etichetta}", "assente": True, "motivo": s.motivo, "percorso": None,
                          "sha256": None, "righe_lette": 0}, s)


def _minimo_dal_pie_di_pagina(fonte: pq.ParquetFile, colonna: str) -> int:
    """Primo istante (ns UTC) di una colonna temporale dalle statistiche dei row group; errore se mancano."""
    md = fonte.metadata
    nomi = [md.schema.column(j).path for j in range(md.num_columns)]
    if colonna not in nomi or md.num_row_groups == 0:
        raise ConfigError(f"colonna {colonna} assente o fonte vuota: intervallo non verificabile")
    j = nomi.index(colonna)
    minimo = None
    for i in range(md.num_row_groups):
        st = md.row_group(i).column(j).statistics
        if st is None or not st.has_min_max:
            raise ConfigError(f"row group {i}: statistiche di {colonna} assenti, intervallo non verificabile")
        valore = pd.Timestamp(st.min)
        valore = valore.tz_localize("UTC") if valore.tzinfo is None else valore.tz_convert("UTC")
        minimo = valore.value if minimo is None else min(minimo, valore.value)
    return int(minimo)


def _verifica_intervallo(fonte: pq.ParquetFile, colonna: str, massimo: int, intervallo: tuple[int, int],
                         nome: str) -> None:
    """Tutte le righe del file (dal piè di pagina) stanno nell'intervallo [da, a) dichiarato del suo segmento.
    ``massimo`` è l'istante massimo già letto dal piè di pagina."""
    minimo = _minimo_dal_pie_di_pagina(fonte, colonna)
    da, a = intervallo
    if minimo < da or massimo >= a:
        raise ConfigError(f"{nome}: righe da {_iso(minimo)} a {_iso(massimo)}, fuori dall'intervallo dichiarato del "
                          f"segmento [{_iso(da)}, {_iso(a)})")


def verifica_manifest_del_segmento(s: Segmento) -> str:
    """sha256 del manifesto di quadro_ricerca di un segmento (barre, quote, mappa del continuo) uguale a quello sigillato
    nella config, chiave ``sha256_manifest`` del segmento (obbligatoria nella forma a segmenti, nessun default):
    controllato PRIMA di leggerne le voci, perché è il manifesto a dare lo sha del parquet e del DBN. Così il periodo
    nuovo, aggiunto in file e manifesti nuovi, è sigillato come la seconda fonte ai roll. La forma a file unico non ha
    questa chiave e resta quella di sempre."""
    p = Path(s.nodo["cartella"]) / s.nodo["manifest"]
    atteso = s.nodo["sha256_manifest"]
    if not isinstance(atteso, str) or not re.fullmatch(r"[0-9a-f]{64}", atteso):
        raise ConfigError(f"{s.nodo.percorso}.sha256_manifest: serve lo sha256 del manifesto (64 cifre esadecimali), non "
                          f"{atteso!r}")
    if not p.is_file():
        raise ConfigError(f"{p}: manifesto del segmento {s.etichetta} assente")
    return _verifica_sha(p, atteso, f"manifesto {p.name} del segmento {s.etichetta}")


def _concatena(parti: list[dict[str, np.ndarray]], ruolo: str) -> dict[str, np.ndarray]:
    """Colonne dei segmenti una dopo l'altra, in ordine. Stesso tipo in ogni segmento, altrimenti errore: numpy
    promuove in silenzio tipi diversi (uint64 con int64 diventa float64, e perde bit)."""
    if len(parti) == 1:
        return parti[0]
    uniti: dict[str, np.ndarray] = {}
    for c in parti[0]:
        tipi = sorted({str(p[c].dtype) for p in parti})
        if len(tipi) != 1:
            raise ConfigError(f"{ruolo}: colonna «{c}» con tipi diversi nei segmenti ({', '.join(tipi)})")
        uniti[c] = np.concatenate([p[c] for p in parti])
    return uniti


# ------------------------------------------------------------------------------------------------ barre e quote
def _leggi(fonte_cfg: Nodo, desc: Nodo, colonna_ts: str, colonne: list[str], da_ns: int, a_ns: int, taglio: int,
           ruolo: str, intervallo: tuple[int, int] | None = None) -> tuple[dict[str, np.ndarray], Fonte]:
    """Legge [da, a) di un parquet Databento dopo i controlli di sha e di taglio.

    ``intervallo`` (solo per un segmento) è l'intervallo [da, a) dichiarato in config: tutte le righe del file devono
    starci. Senza, il file è unico e non ha un intervallo dichiarato."""
    cartella = Path(fonte_cfg["cartella"])
    percorso = cartella / desc["file"]
    voce = _voce_manifest(cartella, fonte_cfg["manifest"], desc["chiave_manifest"])
    atteso = voce[fonte_cfg["campo_sha"]] if fonte_cfg["campo_sha"] in voce else None
    if atteso is None:
        raise ConfigError(f"{percorso.name}: sha assente nel manifesto")
    sha = _verifica_sha(percorso, atteso, percorso.name)
    try:
        pf = pq.ParquetFile(percorso)
    except OSError as e:
        raise ConfigError(f"{percorso}: parquet non leggibile ({e})") from e
    massimo = T.verifica_fonte(pf, colonna_ts, taglio, percorso.name)
    if intervallo is not None:
        _verifica_intervallo(pf, colonna_ts, massimo, intervallo, percorso.name)
    filtri = [(colonna_ts, ">=", pd.Timestamp(da_ns, tz="UTC")), (colonna_ts, "<", pd.Timestamp(a_ns, tz="UTC"))]
    try:
        tab = pq.read_table(percorso, columns=colonne + [colonna_ts], filters=filtri)
    except OSError as e:
        raise ConfigError(f"{percorso}: lettura fallita ({e})") from e
    ts = tab.column(colonna_ts).cast(pa.timestamp("ns", tz="UTC")).cast(pa.int64()).to_numpy()
    T.verifica(ts, taglio, ruolo)
    dati = {"ts": ts}
    for c in colonne:
        dati[c] = tab.column(c).to_numpy()
    info = Fonte(ruolo=ruolo, percorso=str(percorso), sha256=sha, sha256_atteso=atteso, righe_lette=int(ts.size),
                 ts_min_letto=_iso(ts.min()) if ts.size else "", ts_max_letto=_iso(ts.max()) if ts.size else "",
                 ts_max_file=_iso(massimo))
    return dati, info


def _leggi_a_segmenti(nodo: Nodo, colonna_ts: str, colonne: list[str], da_ns: int, a_ns: int, taglio: int,
                      ruolo: str, ammetti_assente: bool = False) -> tuple[dict[str, np.ndarray], list[dict]]:
    """Legge [da, a) di una sorgente a segmenti. Ogni segmento che tocca la finestra si legge, ristretto
    all'intersezione, con gli stessi controlli del file unico più quello dell'intervallo dichiarato; i risultati si
    concatenano in ordine.

    Fino al taglio la finestra deve stare nei segmenti (oltre l'ultimo non c'è niente da leggere, e una fonte più
    corta del dovuto non deve passare in silenzio); prima del primo segmento la storia semplicemente comincia dopo.
    Restituisce i dati e le voci del manifesto: per ogni segmento letto il suo manifesto e il file con lo sha. Con
    ``ammetti_assente`` un segmento dichiarato assente non si legge: ha la sua voce (``assente``, ``motivo``) e non dà
    righe; se tutti i segmenti toccati sono assenti i dati sono colonne vuote."""
    elenco = segmenti(nodo, ammetti_assente)
    fine = min(a_ns, taglio)
    if fine > elenco[-1].a_ns:
        raise ConfigError(f"{nodo.percorso}: la finestra arriva a {_iso(fine)}, oltre l'ultimo segmento "
                          f"{elenco[-1].etichetta}")
    toccati = _toccano(elenco, da_ns, a_ns)
    if not toccati:
        raise ConfigError(f"{nodo.percorso}: nessun segmento tocca la finestra [{_iso(da_ns)}, {_iso(a_ns)})")
    parti, voci = [], []
    for s, lo, hi in toccati:
        if s.assente:
            voci.append(_voce_assente(ruolo, s))
            continue
        sha_manifest = verifica_manifest_del_segmento(s)
        d, info = _leggi(s.nodo, s.nodo, colonna_ts, colonne, lo, hi, taglio, f"{ruolo} {s.etichetta}",
                         intervallo=(s.da_ns, s.a_ns))
        p_manifest = Path(s.nodo["cartella"]) / s.nodo["manifest"]
        voci.append(_con_segmento({"ruolo": f"manifesto {ruolo} {s.etichetta}", "percorso": str(p_manifest),
                                   "sha256": sha_manifest}, s))
        voci.append(_con_segmento(vars(info), s))
        parti.append(d)
    if not parti:     # solo segmenti assenti: nessuna riga (i tipi li fissa il chiamante con astype)
        return {"ts": np.zeros(0, np.int64), **{c: np.zeros(0) for c in colonne}}, voci
    return _concatena(parti, ruolo), voci


def leggi_barre(cfg: Config, da_ns: int, a_ns: int, taglio: int) -> tuple[Barre, list[dict]]:
    """Barre del contratto di ricerca dell'asset nella finestra [da, a), con le voci del manifesto dei file letti
    (una per file unico; per ogni segmento letto, il suo manifesto e il suo file)."""
    colonne = ["instrument_id", "open", "high", "low", "close", "volume"]
    desc = cfg.attivo["ricerca"]["minuto"]
    if a_segmenti(desc, CHIAVI_FILE_UNICO_FONTE):
        d, voci = _leggi_a_segmenti(desc, "ts_event", colonne, da_ns, a_ns, taglio, "minuto_ricerca")
    else:
        d, info = _leggi(cfg.comune["fonti"]["minuto"], desc, "ts_event", colonne, da_ns, a_ns, taglio,
                         "minuto_ricerca")
        voci = [vars(info)]
    volume = d["volume"]
    if volume.size and int(volume.max()) > np.iinfo(np.int64).max:
        raise ConfigError("volume oltre int64")
    barre = Barre(ts=d["ts"], open=d["open"].astype(np.float64), high=d["high"].astype(np.float64),
                  low=d["low"].astype(np.float64), close=d["close"].astype(np.float64),
                  volume=volume.astype(np.int64), inst=d["instrument_id"].astype(np.int64))
    return barre, voci


def leggi_quote(cfg: Config, da_ns: int, a_ns: int, taglio: int) -> tuple[Quote, list[dict]]:
    """Quote bbo-1m del contratto negoziato dell'asset nella finestra [da, a), con le voci del manifesto dei file
    letti (come ``leggi_barre``). Un segmento dichiarato ``assente`` non si legge: ha la sua voce nel manifesto e il suo
    intervallo, se tocca la finestra, sta in ``Quote.assenti``."""
    colonne = ["bid", "ask", "instrument_id"]
    desc = cfg.attivo["negoziato"]["quote"]
    assenti: tuple[tuple[int, int], ...] = ()
    if a_segmenti(desc, CHIAVI_FILE_UNICO_FONTE):
        d, voci = _leggi_a_segmenti(desc, "ts_recv", colonne, da_ns, a_ns, taglio, "quote_negoziato",
                                    ammetti_assente=True)
        assenti = tuple((s.da_ns, s.a_ns) for s, _lo, _hi in _toccano(segmenti(desc, True), da_ns, a_ns) if s.assente)
    else:
        d, info = _leggi(cfg.comune["fonti"]["quote"], desc, "ts_recv", colonne, da_ns, a_ns, taglio,
                         "quote_negoziato")
        voci = [vars(info)]
    return Quote(ts=d["ts"], bid=d["bid"].astype(np.float64), ask=d["ask"].astype(np.float64),
                 inst=d["instrument_id"].astype(np.int64), assenti=assenti), voci


# ------------------------------------------------------------------------------------------------ continuo
@dataclass(frozen=True)
class Continuo:
    """Intervalli [inizio, fine) per data UTC del contratto del continuo v.0, dai metadati del file DBN.

    ``sha256_dbn`` è la tupla degli sha dei file DBN letti, in ordine: uno solo per un file unico (o per un segmento
    letto da solo), uno per ogni segmento letto per la mappa di più segmenti."""

    simbolo: str
    inizio: np.ndarray        # datetime64[D]
    fine: np.ndarray          # datetime64[D]
    inst: np.ndarray          # int64
    sha256_dbn: tuple[str, ...]

    def contratto_del_giorno(self, giorni_utc: np.ndarray) -> np.ndarray:
        """Contratto in vigore per ogni data UTC (−1 se nessun intervallo la copre: anche per un continuo vuoto, quello
        di una finestra tutta dentro segmenti dichiarati assenti)."""
        if self.inizio.size == 0:
            return np.full(giorni_utc.shape, -1, dtype=np.int64)
        i = np.searchsorted(self.inizio, giorni_utc, side="right") - 1
        ok = (i >= 0) & (giorni_utc < self.fine[np.clip(i, 0, None)])
        return np.where(ok, self.inst[np.clip(i, 0, None)], -1)


def continuo(fonte_cfg: Nodo, desc: Nodo) -> Continuo:
    """Mappa del continuo dai metadati DBN (solo intestazione), dopo il controllo dello sha del file DBN."""
    import databento  # pacchetto del venv; legge solo i metadati in testa al file

    cartella = Path(fonte_cfg["cartella"])
    voce = _voce_manifest(cartella, fonte_cfg["manifest"], desc["chiave_manifest"])
    p = cartella / desc["dbn"]
    sha = _verifica_sha(p, voce[fonte_cfg["campo_sha_dbn"]], p.name)
    try:
        meta = databento.DBNStore.from_file(p).metadata
    except Exception as e:  # formato DBN non leggibile: errore duro
        raise ConfigError(f"{p}: metadati DBN non leggibili ({e})") from e
    simbolo = desc["continuo"]
    if simbolo not in meta.mappings:
        raise ConfigError(f"{p.name}: nessuna mappa per {simbolo}")
    righe = sorted(meta.mappings[simbolo], key=lambda r: r["start_date"])
    inizio = np.array([np.datetime64(r["start_date"], "D") for r in righe])
    fine = np.array([np.datetime64(r["end_date"], "D") for r in righe])
    inst = np.array([int(r["symbol"]) for r in righe], dtype=np.int64)
    if np.any(inizio[1:] < fine[:-1]):
        raise ConfigError(f"{p.name}: intervalli del continuo sovrapposti")
    return Continuo(simbolo=simbolo, inizio=inizio, fine=fine, inst=inst, sha256_dbn=(sha,))


def _voce_continuo(ruolo: str, cartella: str, dbn: str, sha: str) -> dict:
    """Voce del manifesto dello step per un file DBN di cui si leggono solo i metadati."""
    return {"ruolo": ruolo, "percorso": str(Path(cartella) / dbn), "sha256": sha,
            "nota": "solo metadati di simbologia"}


def _simbolo_dichiarato(nodo: Nodo, elenco: list[Segmento]) -> str:
    """Simbolo del continuo dichiarato dai segmenti con i dati (``continuo`` in config, senza leggere nessun file): è
    quello di un continuo vuoto, e deve essere lo stesso in ogni segmento con i dati."""
    simboli = sorted({str(s.nodo["continuo"]) for s in elenco if not s.assente})
    if len(simboli) != 1:
        raise ConfigError(f"{nodo.percorso}: simbolo del continuo diverso fra i segmenti ({', '.join(simboli)})")
    return simboli[0]


def _continuo_a_segmenti(nodo: Nodo, da_ns: int, a_ns: int, ruolo: str,
                         ammetti_assente: bool = False) -> tuple[Continuo, list[dict]]:
    """Mappa del continuo di una sorgente a segmenti: per ogni segmento che tocca la finestra la mappa del suo DBN
    (``continuo`` sul segmento: sha del DBN contro il suo manifesto), ristretta all'intervallo del segmento; poi le
    mappe una dopo l'altra. Se il contratto è lo stesso ai due lati del confine fra due segmenti, i due intervalli
    adiacenti sono uno solo, come in un DBN unico: il confine non è un cambio di contratto.

    La mappa copre solo i segmenti toccati dalla finestra: se la finestra non tocca il segmento prima, il primo
    intervallo comincia al confine del primo segmento toccato, anche se il contratto viene da prima (il contratto di
    ogni giorno della finestra non cambia; cambia solo l'inizio dell'intervallo, che lo step elenca fra i cambi).

    Un segmento dichiarato assente (``ammetti_assente``) non ha DBN: non dà intervalli (il contratto di quei giorni è −1,
    nessun contratto) e ha la sua voce nel manifesto. Se tutti i segmenti toccati sono assenti il continuo è vuoto, con
    il simbolo dichiarato dai segmenti con i dati."""
    simbolo: str | None = None
    righe: list[list] = []      # [inizio, fine, instrument_id] in ordine
    shas: list[str] = []
    voci: list[dict] = []
    for s, _lo, _hi in _toccano_o_errore(nodo, da_ns, a_ns, ammetti_assente):
        if s.assente:
            voci.append(_voce_assente(ruolo, s))
            continue
        verifica_manifest_del_segmento(s)
        c = continuo(s.nodo, s.nodo)
        if simbolo is not None and c.simbolo != simbolo:
            raise ConfigError(f"{nodo.percorso}: simbolo del continuo diverso fra i segmenti ({simbolo}, {c.simbolo})")
        simbolo = c.simbolo
        ini, fin = np.maximum(c.inizio, s.giorno_da), np.minimum(c.fine, s.giorno_a)
        dentro = ini < fin
        if not dentro.any():
            raise ConfigError(f"{nodo.percorso}: nessun intervallo del continuo {c.simbolo} dentro il segmento "
                              f"{s.etichetta}")
        nuove = [[a, b, int(k)] for a, b, k in zip(ini[dentro], fin[dentro], c.inst[dentro])]
        if righe and righe[-1][2] == nuove[0][2] and righe[-1][1] == nuove[0][0]:
            righe[-1][1] = nuove.pop(0)[1]
        righe += nuove
        shas.extend(c.sha256_dbn)
        voci.append(_con_segmento(_voce_continuo(f"{ruolo} {s.etichetta}", s.nodo["cartella"], s.nodo["dbn"],
                                                 c.sha256_dbn[0]), s))
    if not righe:      # solo segmenti assenti: continuo vuoto (tipi fissati a mano, un array vuoto sarebbe float64)
        vuoto = np.array([], dtype="datetime64[D]")
        return Continuo(simbolo=_simbolo_dichiarato(nodo, segmenti(nodo, ammetti_assente)), inizio=vuoto, fine=vuoto,
                        inst=np.array([], dtype=np.int64), sha256_dbn=()), voci
    cont = Continuo(simbolo=str(simbolo), inizio=np.array([r[0] for r in righe]), fine=np.array([r[1] for r in righe]),
                    inst=np.array([r[2] for r in righe], dtype=np.int64), sha256_dbn=tuple(shas))
    return cont, voci


def continuo_ricerca(cfg: Config, da_ns: int, a_ns: int) -> tuple[Continuo, list[dict]]:
    """Continuo del contratto di ricerca (file unico, o segmenti che toccano [da, a)) e voci del manifesto."""
    desc = cfg.attivo["ricerca"]["minuto"]
    if a_segmenti(desc, CHIAVI_FILE_UNICO_FONTE):
        return _continuo_a_segmenti(desc, da_ns, a_ns, "continuo_ricerca")
    fonte = cfg.comune["fonti"]["minuto"]
    c = continuo(fonte, desc)
    return c, [_voce_continuo("continuo_ricerca", fonte["cartella"], desc["dbn"], c.sha256_dbn[0])]


def continuo_negoziato(cfg: Config, da_ns: int, a_ns: int) -> tuple[Continuo, list[dict]]:
    """Continuo delle quote del contratto negoziato (file unico, o segmenti che toccano [da, a)) e voci del
    manifesto. I segmenti dichiarati ``assente`` non hanno mappa: vedi ``_continuo_a_segmenti``."""
    desc = cfg.attivo["negoziato"]["quote"]
    if a_segmenti(desc, CHIAVI_FILE_UNICO_FONTE):
        return _continuo_a_segmenti(desc, da_ns, a_ns, "continuo_negoziato", ammetti_assente=True)
    fonte = cfg.comune["fonti"]["quote"]
    c = continuo(fonte, desc)
    return c, [_voce_continuo("continuo_negoziato", fonte["cartella"], desc["dbn"], c.sha256_dbn[0])]


# ------------------------------------------------------------------------------------------------ codici dei contratti
def simboli(fonte_cfg: Nodo, desc: Nodo) -> tuple[dict[int, str], str, str]:
    """instrument_id → codice leggibile (es. GCZ4) da mappe_<R>.json; restituisce anche percorso e sha del file."""
    p = Path(fonte_cfg["cartella"]) / desc["file"]
    try:
        dati = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{p}: mappe non leggibili ({e})") from e
    righe = dati.get("mappe", {}).get(desc["chiave"])
    if not righe:
        raise ConfigError(f"{p.name}: nessuna mappa per {desc['chiave']}")
    mappa: dict[int, str] = {}
    for _d0, _d1, inst, codice in righe:
        if inst is None or codice is None:
            continue
        if int(inst) in mappa and mappa[int(inst)] != codice:
            raise ConfigError(f"{p.name}: instrument_id {inst} con due codici ({mappa[int(inst)]}, {codice})")
        mappa[int(inst)] = str(codice)
    return mappa, str(p), sha256_file(p)


def _simboli_a_segmenti(nodo: Nodo, da_ns: int, a_ns: int) -> tuple[dict[int, str], list[dict]]:
    """Codici dei contratti da una mappa per segmento (quelli che toccano [da, a)), unite: lo stesso instrument_id con
    lo stesso codice in due segmenti (il contratto sul confine) è ammesso, con due codici diversi è un errore."""
    mappa: dict[int, str] = {}
    voci = []
    for s, _lo, _hi in _toccano_o_errore(nodo, da_ns, a_ns):
        atteso = s.nodo["sha256"]          # obbligatoria nella forma a segmenti: la mappa è sigillata in config
        if not isinstance(atteso, str) or not re.fullmatch(r"[0-9a-f]{64}", atteso):
            raise ConfigError(f"{s.nodo.percorso}.sha256: serve lo sha256 della mappa dei codici (64 cifre "
                              f"esadecimali), non {atteso!r}")
        p = Path(s.nodo["cartella"]) / s.nodo["file"]
        if not p.is_file():
            raise ConfigError(f"{p}: mappa dei codici del segmento {s.etichetta} assente")
        _verifica_sha(p, atteso, f"mappa dei codici {p.name} del segmento {s.etichetta}")
        m, percorso, sha = simboli(s.nodo, s.nodo)
        if sha != atteso:                   # il file è cambiato fra il controllo e la lettura
            raise ConfigError(f"{Path(percorso).name}: sha256 {sha[:12]}… diverso da quello sigillato {atteso[:12]}…")
        for inst, codice in m.items():
            if inst in mappa and mappa[inst] != codice:
                raise ConfigError(f"{Path(percorso).name}: instrument_id {inst} con due codici nei segmenti "
                                  f"({mappa[inst]}, {codice})")
            mappa[inst] = codice
        voci.append(_con_segmento({"ruolo": f"codici_contratti {s.etichetta}", "percorso": percorso, "sha256": sha}, s))
    return mappa, voci


def codici_ricerca(cfg: Config, da_ns: int, a_ns: int) -> tuple[dict[int, str], list[dict]]:
    """instrument_id → codice dei contratti di ricerca (file unico, o segmenti che toccano [da, a)) e voci del
    manifesto. Il mercato senza mappa dei codici (``ricerca.simboli`` nullo) lo gestisce lo step: qui è un errore."""
    desc = cfg.attivo["ricerca"]["simboli"]
    if a_segmenti(desc, CHIAVI_FILE_UNICO_SIMBOLI):
        return _simboli_a_segmenti(desc, da_ns, a_ns)
    mappa, percorso, sha = simboli(cfg.comune["fonti"]["minuto"], desc)
    return mappa, [{"ruolo": "codici_contratti", "percorso": percorso, "sha256": sha}]


def giorni_utc(ts_ns: np.ndarray) -> np.ndarray:
    """Data UTC (datetime64[D]) di istanti in ns."""
    return ts_ns.astype("datetime64[ns]").astype("datetime64[D]")


# ---------------------------------------------------------------------------------- seconda fonte di quote ai roll
@dataclass(frozen=True)
class FinestraRoll:
    """Quote bbo-1m di un contratto (simbolo grezzo) comprate per i giorni UTC [inizio, fine) in cui il continuo v.0
    delle quote sta su un contratto diverso dal contratto negoziato."""

    nome: str
    simbolo: str
    inizio_ns: int
    fine_ns: int
    inst: int
    ts: np.ndarray
    bid: np.ndarray
    ask: np.ndarray


def _json_con_sha(percorso: Path, atteso: str) -> dict:
    """JSON letto dopo il controllo dello sha256 dichiarato nella config sigillata."""
    _verifica_sha(percorso, atteso, percorso.name)
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{percorso}: non leggibile ({e})") from e


def _intervalli_della_finestra(continuo_v0: Continuo, da_ns: int,
                               a_ns: int) -> list[tuple[np.datetime64, np.datetime64, int]]:
    """Gli intervalli (inizio, fine, instrument_id) del continuo che toccano le date UTC di [da, a], estremi inclusi."""
    g0, g1 = giorni_utc(np.array([da_ns], np.int64))[0], giorni_utc(np.array([a_ns], np.int64))[0]
    return [(a, b, int(k)) for a, b, k in zip(continuo_v0.inizio, continuo_v0.fine, continuo_v0.inst)
            if not (b <= g0 or a > g1)]


def _abbina_codici(nome: str, trova: Callable[[np.datetime64, np.datetime64, int], str | None],
                   continuo_v0: Continuo, da_ns: int, a_ns: int) -> dict[int, str]:
    """instrument_id → codice per gli intervalli del continuo v.0 che toccano [da, a): per ognuno
    ``trova(inizio, fine, instrument_id)`` deve dare un codice. Un instrument_id con due codici o due con lo stesso
    codice sono un errore. ``nome`` è il file della simbologia, per i messaggi."""
    codici: dict[int, str] = {}
    for a, b, k in _intervalli_della_finestra(continuo_v0, da_ns, a_ns):
        codice = trova(a, b, k)
        if not codice:
            raise ConfigError(f"{nome}: nessun codice per l'intervallo {a} → {b} (instrument_id {k}) del continuo "
                              f"{continuo_v0.simbolo}")
        if k in codici and codici[k] != codice:
            raise ConfigError(f"{nome}: instrument_id {k} con due codici")
        codici[k] = codice
    if len(set(codici.values())) != len(codici):
        raise ConfigError(f"{nome}: due instrument_id con lo stesso codice: {codici}")
    return codici


def _codici_continuo_a_segmenti(nodo: Nodo, continuo_v0: Continuo, da_ns: int,
                                a_ns: int) -> tuple[dict[int, str], list[dict]]:
    """``codici_continuo`` con una simbologia per segmento. Si leggono le simbologie dei segmenti che toccano gli
    intervalli del continuo da abbinare; le righe di ognuna si restringono all'intervallo del suo segmento (come la
    mappa del continuo). Un intervallo del continuo ha il suo codice se le righe del suo instrument_id lo coprono
    esattamente, una dopo l'altra, con un codice solo: così regge sia l'intervallo dentro un segmento sia quello che
    attraversa il confine con lo stesso contratto da una parte e dall'altra."""
    elenco = segmenti(nodo)
    considerati = _intervalli_della_finestra(continuo_v0, da_ns, a_ns)
    if not considerati:
        return {}, []
    primo, ultimo = min(a for a, _b, _k in considerati), max(b for _a, b, _k in considerati)
    righe: list[tuple[np.datetime64, np.datetime64, int, str]] = []
    voci, nomi = [], []
    for s in elenco:
        if not (s.giorno_da < ultimo and primo < s.giorno_a):
            continue
        p = RADICE_REPO / s.nodo["file"]
        grezze = _json_con_sha(p, s.nodo["sha256"]).get(s.nodo["chiave"])
        if not grezze:
            raise ConfigError(f"{p.name}: nessun intervallo «{s.nodo['chiave']}»")
        for x in grezze:
            try:
                d0 = max(np.datetime64(str(x["d0"]), "D"), s.giorno_da)
                d1 = min(np.datetime64(str(x["d1"]), "D"), s.giorno_a)
                k, codice = int(x["instrument_id"]), str(x["codice"])
            except (KeyError, ValueError, TypeError) as e:
                raise ConfigError(f"{p.name}: intervallo della simbologia non valido ({x}: {e})") from e
            if d0 < d1:
                righe.append((d0, d1, k, codice))
        voci.append(_con_segmento({"ruolo": f"quote_roll_simbologia_v0 {s.etichetta}", "percorso": str(p),
                                   "sha256": s.nodo["sha256"]}, s))
        nomi.append(p.name)
    nome = ", ".join(nomi) if nomi else nodo.percorso

    def trova(a: np.datetime64, b: np.datetime64, k: int) -> str | None:
        tessere = sorted((d0, d1, c) for d0, d1, i, c in righe if i == k and d0 < b and d1 > a)
        if (not tessere or tessere[0][0] != a or tessere[-1][1] != b
                or any(t[1] != u[0] for t, u in zip(tessere, tessere[1:]))):
            return None
        codici = {c for _d0, _d1, c in tessere}
        if len(codici) != 1:
            raise ConfigError(f"{nome}: instrument_id {k} con due codici nell'intervallo {a} → {b}: "
                              f"{sorted(codici)}")
        return codici.pop()

    return _abbina_codici(nome, trova, continuo_v0, da_ns, a_ns), voci


def codici_continuo(nodo: Nodo, continuo_v0: Continuo, da_ns: int, a_ns: int) -> tuple[dict[int, str], list[dict]]:
    """instrument_id → codice dei contratti del continuo v.0 delle quote che toccano [da, a), dalla simbologia
    Databento salvata col preventivo (sha in config; con ``segmenti`` una simbologia per segmento). Ogni intervallo del
    continuo (metadati DBN, sha controllato) deve avere nella simbologia lo stesso inizio, la stessa fine, lo stesso
    instrument_id e un codice. Restituisce anche le voci del manifesto dei file letti."""
    if a_segmenti(nodo, CHIAVI_FILE_UNICO_SIMBOLOGIA):
        return _codici_continuo_a_segmenti(nodo, continuo_v0, da_ns, a_ns)
    p = RADICE_REPO / nodo["file"]
    righe = _json_con_sha(p, nodo["sha256"]).get(nodo["chiave"])
    if not righe:
        raise ConfigError(f"{p.name}: nessun intervallo «{nodo['chiave']}»")
    noti = {(str(x["d0"]), str(x["d1"]), int(x["instrument_id"])): str(x["codice"]) for x in righe}
    codici = _abbina_codici(p.name, lambda a, b, k: noti.get((str(a), str(b), k)), continuo_v0, da_ns, a_ns)
    return codici, [{"ruolo": "quote_roll_simbologia_v0", "percorso": str(p), "sha256": nodo["sha256"]}]


def _leggi_quote_roll_a_segmenti(nodo: Nodo, da_ns: int, a_ns: int,
                                 taglio: int) -> tuple[tuple[FinestraRoll, ...], list[dict]]:
    """``leggi_quote_roll`` con un manifesto d'acquisto per segmento. Per ogni segmento che tocca la finestra: ogni
    finestra comprata dichiarata nel suo manifesto (anche fuori dalla finestra richiesta) sta nel suo intervallo; poi
    si legge, ristretto all'intersezione, con gli stessi controlli del file unico. Le finestre si concatenano in ordine
    e non si sovrappongono. Nessun segmento che tocchi la finestra vuol dire nessuna finestra comprata, come per il
    file unico: se serviva, lo ferma lo step."""
    finestre: list[FinestraRoll] = []
    fonti: list[dict] = []
    for s, lo, hi in _toccano(segmenti(nodo), da_ns, a_ns):
        p_man = RADICE_REPO / s.nodo["cartella"] / s.nodo["manifest"]
        dichiarate = _json_con_sha(p_man, s.nodo["sha256_manifest"]).get("file")
        if not isinstance(dichiarate, dict):
            raise ConfigError(f"{p_man.name}: manifesto senza l'elenco «file»")
        for nome, v in dichiarate.items():
            ini = int(pd.Timestamp(v["inizio"], tz="UTC").value)
            fin = int(pd.Timestamp(v["fine_esclusa"], tz="UTC").value)
            if ini < s.da_ns or fin > s.a_ns:
                raise ConfigError(f"{p_man.name}: la finestra {nome} ({v['inizio']} → {v['fine_esclusa']}) esce "
                                  f"dall'intervallo del segmento {s.etichetta}")
        f, voci = leggi_quote_roll(s.nodo, lo, hi, taglio)
        finestre += f
        fonti += [_con_segmento({**v, "ruolo": f"{v['ruolo']} {s.etichetta}"}, s) for v in voci]
    for f, g in zip(finestre, finestre[1:]):
        if g.inizio_ns < f.fine_ns:
            raise ConfigError(f"finestre della seconda fonte sovrapposte: {f.nome}, {g.nome}")
    return tuple(finestre), fonti


def leggi_quote_roll(nodo: Nodo, da_ns: int, a_ns: int, taglio: int) -> tuple[tuple[FinestraRoll, ...], list[dict]]:
    """Le finestre del manifesto d'acquisto che toccano [da, a), lette per intero: sha del manifesto (dichiarato in
    config) e di ogni file, un solo contratto per file (quello del manifesto), righe ordinate, dentro la finestra,
    prima del taglio e in numero uguale a quello del manifesto. Un file dichiarato e assente è un errore. Con
    ``segmenti`` un manifesto per segmento."""
    if a_segmenti(nodo, CHIAVI_FILE_UNICO_QUOTE_ROLL):
        return _leggi_quote_roll_a_segmenti(nodo, da_ns, a_ns, taglio)
    cartella = RADICE_REPO / nodo["cartella"]
    p_man = cartella / nodo["manifest"]
    man = _json_con_sha(p_man, nodo["sha256_manifest"])
    if man.get("schema") != nodo["schema"]:
        raise ConfigError(f"{p_man.name}: schema {man.get('schema')}, atteso {nodo['schema']}")
    fonte_cfg = Nodo({"cartella": str(cartella), "manifest": nodo["manifest"], "campo_sha": nodo["campo_sha"]},
                     "quote_roll")
    fonti = [{"ruolo": "quote_roll_manifesto", "percorso": str(p_man), "sha256": nodo["sha256_manifest"]}]
    finestre = []
    for nome, v in sorted(man["file"].items(), key=lambda kv: kv[1]["inizio"]):
        ini = int(pd.Timestamp(v["inizio"], tz="UTC").value)
        fin = int(pd.Timestamp(v["fine_esclusa"], tz="UTC").value)
        if fin <= da_ns or ini >= a_ns:
            continue
        if len(v["instrument_id"]) != 1:
            raise ConfigError(f"{nome}: un file della seconda fonte deve avere un solo contratto, non "
                              f"{v['instrument_id']}")
        k = int(v["instrument_id"][0])
        desc = Nodo({"file": nodo["file"].format(nome=nome), "chiave_manifest": nome}, f"quote_roll.{nome}")
        d, info = _leggi(fonte_cfg, desc, "ts_recv", ["bid", "ask", "instrument_id"], ini, min(fin, taglio), taglio,
                         f"quote_roll {nome}")
        ts = d["ts"]
        if ts.size != int(v["righe"]):
            raise ConfigError(f"{nome}: {ts.size} righe nella finestra, il manifesto ne dichiara {v['righe']}")
        if np.any(d["instrument_id"].astype(np.int64) != k):
            raise ConfigError(f"{nome}: righe di un contratto diverso da {v['simbolo']} (instrument_id {k})")
        if not np.all(np.diff(ts) > 0):
            raise ConfigError(f"{nome}: quote non ordinate o duplicate")
        finestre.append(FinestraRoll(nome=nome, simbolo=str(v["simbolo"]), inizio_ns=ini, fine_ns=fin, inst=k, ts=ts,
                                     bid=d["bid"].astype(np.float64), ask=d["ask"].astype(np.float64)))
        fonti.append(vars(info))
    for f, g in zip(finestre, finestre[1:]):
        if g.inizio_ns < f.fine_ns:
            raise ConfigError(f"finestre della seconda fonte sovrapposte: {f.nome}, {g.nome}")
    return tuple(finestre), fonti
