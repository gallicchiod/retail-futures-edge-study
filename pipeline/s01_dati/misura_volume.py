"""Misura del volume: contratto di ricerca (GC, quello degli input) contro contratto negoziato (MGC, grezzi IBKR).

Solo una misura (allegato §5.5): il volume degli input resta quello del contratto di ricerca, dichiarato. Per ogni
riga dello step 1 si prende la barra IBKR TRADES del contratto negoziato con la STESSA consegna del contratto di
ricerca della riga (radice negoziata + mese e anno del codice di ricerca), dai file grezzi per contratto. Il manifesto
IBKR non porta gli sha dei file: si registrano quelli dei byte letti. Le righe ≥ taglio non si leggono (decisione di
Dennis del 31/10): i file la cui finestra comincia dopo il taglio non si aprono, gli altri si leggono riga per riga
fermandosi alla prima riga ≥ taglio; i file non aperti e le righe escluse si dichiarano.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from pipeline.s02_ingressi import step2_input as S2
from pipeline.comune import taglio as T
from pipeline.comune.config import ConfigError, carica, sha256_file
from pipeline.s02_ingressi.input import fe, propri
from pipeline.s02_ingressi.input.serie import Serie

_LUNG_ISO = len("2025-09-28T00:00:00+00:00")
# I file IBKR TRADES portano nel nome l'ultimo giorno della loro finestra (osservato sui 89 file prima del taglio: da 16 a 22
# giorni, 20 di solito, un file ogni 14). Un file con data − 28 giorni ≥ giorno del taglio comincia certamente dopo il taglio
# e non si apre; l'ipotesi (finestra ≤ 28 giorni) si controlla su ogni file aperto.
FINESTRA_FILE_GIORNI_MAX = 28


def _sha_e_righe_fino_al_taglio(p: Path, taglio_iso: bytes) -> tuple[bytes, dict]:
    """Legge un file IBKR TRADES riga per riga in binario e si ferma alla prima riga con istante ≥ taglio.

    Restituisce i byte tenuti (intestazione e righe prima del taglio) e le misure della lettura. L'istante si confronta
    come testo (formato ISO uniforme «AAAA-MM-GGTHH:MM:SS+00:00», verificato su ogni riga letta): nessun istante ≥ taglio
    viene interpretato né entra in un calcolo; la riga che fa fermare è contata in ``righe_oltre_il_taglio`` e non
    contribuisce allo sha256. Le righe tenute devono essere in ordine di tempo (altrimenti errore duro: le righe dopo
    l'arresto non si possono controllare)."""
    h = hashlib.sha256()
    tenute: list[bytes] = []
    ultimo = b""
    righe = oltre = 0
    with open(p, "rb") as f:
        intestazione = f.readline()
        if not intestazione.startswith(b"timestamp,"):
            raise ConfigError(f"{p.name}: intestazione inattesa (la prima colonna deve essere «timestamp»)")
        tenute.append(intestazione)
        h.update(intestazione)
        arrivato_in_fondo = True
        for riga in f:
            ts = riga[:_LUNG_ISO]
            if len(ts) != _LUNG_ISO or ts[10:11] != b"T" or ts[19:] != b"+00:00":
                raise ConfigError(f"{p.name}: istante in un formato diverso da AAAA-MM-GGTHH:MM:SS+00:00 alla riga "
                                  f"{righe + 2}")
            righe += 1
            if ts >= taglio_iso:
                oltre += 1
                arrivato_in_fondo = False
                break
            if ts < ultimo:
                raise ConfigError(f"{p.name}: righe non in ordine di tempo alla riga {righe + 1}: la lettura che si "
                                  "ferma al taglio non è valida")
            ultimo = ts
            h.update(riga)
            tenute.append(riga)
    return b"".join(tenute), {"righe_lette": righe, "righe_oltre_il_taglio": oltre, "byte_tenuti": sum(map(len, tenute)),
                              "sha256_byte_tenuti": h.hexdigest(), "letto_per_intero": arrivato_in_fondo}


def _data_nel_nome(p: Path, codice: str) -> dt.date | None:
    """Data (ultimo giorno della finestra del file) dal nome ``<codice>_AAAAMMGG.csv``, o None se il nome non la porta."""
    m = re.fullmatch(re.escape(codice) + r"_(\d{8})\.csv", p.name)
    if m is None:
        return None
    try:
        return dt.datetime.strptime(m.group(1), "%Y%m%d").date()
    except ValueError:
        return None


def _leggi_contratto(cartella: Path, codice: str, taglio: int) -> tuple[pd.Series, list[dict], dict]:
    """Volume per minuto (indice ns UTC) di un contratto, da tutti i suoi file; controllo dei doppioni.

    Le righe ≥ taglio non si leggono (Dennis, 31/10: il periodo chiuso dal 28/09/2025 non si legge). Due regole:

    * un file con la data nel nome (``<codice>_AAAAMMGG.csv``, ultimo giorno della finestra di 20 giorni) la cui finestra
      comincia certamente dopo il taglio (data − ``FINESTRA_FILE_GIORNI_MAX`` ≥ giorno del taglio) non si apre: è
      elencato in ``file_non_aperti_per_nome``;
    * ogni altro file si legge riga per riga e ci si ferma alla prima riga ≥ taglio (``_sha_e_righe_fino_al_taglio``).
      L'ipotesi sulla finestra si controlla su ogni file aperto: la sua prima riga non può precedere la data del nome di
      più di ``FINESTRA_FILE_GIORNI_MAX`` giorni."""
    file = sorted(cartella.glob(f"{codice}_*.csv"))
    if not file:
        raise ConfigError(f"nessun file IBKR per {codice} in {cartella}")
    taglio_ts = pd.Timestamp(taglio, tz="UTC", unit="ns")
    taglio_iso = taglio_ts.strftime("%Y-%m-%dT%H:%M:%S+00:00").encode("ascii")
    giorno_taglio = taglio_ts.date()
    parti, letti, non_aperti, oltre = [], [], [], 0
    for p in file:
        giorno_file = _data_nel_nome(p, codice)
        if giorno_file is not None and giorno_file - dt.timedelta(days=FINESTRA_FILE_GIORNI_MAX) >= giorno_taglio:
            non_aperti.append({"file": str(p), "motivo": f"data nel nome {giorno_file} − {FINESTRA_FILE_GIORNI_MAX} "
                                                         f"giorni ≥ giorno del taglio {giorno_taglio}: il file non si apre"})
            continue
        try:
            testo, info = _sha_e_righe_fino_al_taglio(p, taglio_iso)
            d = pd.read_csv(io.BytesIO(testo), usecols=["timestamp", "volume", "contract"])
        except (OSError, ValueError) as e:
            raise ConfigError(f"{p}: non leggibile ({e})") from e
        if set(d["contract"].unique()) - {codice}:
            raise ConfigError(f"{p.name}: righe di un altro contratto")
        ts = pd.to_datetime(d["timestamp"], utc=True).astype("int64").to_numpy()
        if giorno_file is not None and ts.size and \
                (giorno_file - pd.Timestamp(int(ts[0]), tz="UTC").date()).days > FINESTRA_FILE_GIORNI_MAX:
            raise ConfigError(f"{p.name}: la prima riga ({pd.Timestamp(int(ts[0]), tz='UTC')}) precede la data del nome di "
                              f"più di {FINESTRA_FILE_GIORNI_MAX} giorni: l'ipotesi sulla finestra dei file è falsa")
        oltre += info["righe_oltre_il_taglio"]
        parti.append(pd.DataFrame({"ts": ts, "volume": d["volume"].to_numpy(np.float64)}))
        letti.append({"file": str(p), "sha256": info["sha256_byte_tenuti"], "righe": info["righe_lette"],
                      "righe_oltre_il_taglio": info["righe_oltre_il_taglio"], "letto_per_intero": info["letto_per_intero"],
                      "byte_tenuti": info["byte_tenuti"]})
    if not parti:
        raise ConfigError(f"nessun file IBKR per {codice} da aprire prima del taglio {taglio_ts} in {cartella}")
    tutte = pd.concat(parti, ignore_index=True)
    doppioni = tutte.groupby("ts")["volume"].nunique()
    conflitti = int((doppioni > 1).sum())
    unica = tutte.drop_duplicates("ts", keep="last").set_index("ts")["volume"].sort_index()
    T.verifica(unica.index.to_numpy(), taglio, f"IBKR {codice}")
    in_piu_file = int((tutte.groupby("ts").size() > 1).sum())
    return unica, letti, {"righe_oltre_il_taglio_escluse": oltre, "minuti_in_piu_file": in_piu_file,
                          "minuti_con_volumi_diversi_fra_file": conflitti, "file_non_aperti_per_nome": non_aperti}


def _corr(x: np.ndarray, y: np.ndarray) -> float | None:
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3 or np.std(x[ok]) == 0 or np.std(y[ok]) == 0:
        return None
    return float(np.corrcoef(x[ok], y[ok])[0, 1])


def misura(asset: str, cartella_input: Path, dati: str, d0, d1, da: str, a: str) -> dict:
    """Confronto sulle righe con ts in [da, a); le finestre degli input si calcolano su tutta la finestra d0…d1."""
    cfg = carica(asset)
    desc = cfg.attivo["input"]["confronto_volume"]
    taglio = T.taglio_ns(cfg.comune["taglio_utc"])
    info = S2.controlla_step1(S2.cartella_step1(cfg, asset, d0, d1, dati), ufficiale=False)
    s = Serie.da_tabella(S2.leggi_righe(Path(info["percorso"]), d0, d1))
    r_ric, r_neg = desc["radice_ricerca"], desc["radice_negoziato"]
    if not all(str(c).startswith(r_ric) for c in s.contratto):
        raise ConfigError(f"codici del contratto di ricerca che non iniziano con {r_ric}")
    cod_neg = np.array([r_neg + str(c)[len(r_ric):] for c in s.contratto], dtype=object)
    cartella = Path(desc["cartella"])
    vol_n = np.full(s.n, np.nan)
    letti, per_contratto = [], {}
    for codice in sorted(set(cod_neg)):
        serie, l_, info_c = _leggi_contratto(cartella, codice, taglio)
        letti += l_
        righe = np.flatnonzero(cod_neg == codice)
        pos = np.searchsorted(serie.index.to_numpy(), s.ts[righe])
        pos_c = np.clip(pos, 0, max(serie.size - 1, 0))
        trovato = (pos < serie.size) & (serie.index.to_numpy()[pos_c] == s.ts[righe])
        vol_n[righe] = np.where(trovato, serie.to_numpy()[pos_c], 0.0)
        per_contratto[codice] = {**info_c, "righe_della_griglia": int(righe.size),
                                 "righe_senza_barra_ibkr": int((~trovato).sum()),
                                 "di_cui_minuti_veri_della_ricerca": int((~trovato & ~s.riempito[righe]).sum())}
    p_fe, p_pr = cfg.comune["input"]["fe"], cfg.comune["input"]["propri"]
    noi = pq.read_table(cartella_input / "input.parquet", columns=["ts", "volume_rel_log", "l1_volrel_mod",
                                                                      "o_mod_et"])
    if not np.array_equal(noi.column("ts").cast("int64").to_numpy(), s.ts):
        raise ConfigError("la griglia di input.parquet non coincide con lo step 1 letto")
    chiave = noi.column("o_mod_et").to_numpy().astype(np.int64)
    vrl_n = fe.volume_relativo(vol_n, int(p_fe["volume_mediana_righe"]), int(p_fe["volume_mediana_min"]),
                               float(p_fe["volume_clip"]))
    vmod_n = propri.volume_relativo_al_minuto(vol_n, chiave, int(p_pr["volrel_occorrenze"]), int(p_pr["volrel_min"]))
    m = (s.ts >= pd.Timestamp(da, tz="UTC").value) & (s.ts < pd.Timestamp(a, tz="UTC").value)
    g, n_ = s.volume[m], vol_n[m]
    vere = m & ~s.riempito
    both = (g > 0) & (n_ > 0)
    return {
        "asset": asset, "intervallo_utc": [da, a], "contratti": per_contratto, "file_ibkr_letti": letti,
        "nota": "il manifesto IBKR (manifest_TRADES.json) non ha gli sha dei file: quelli sopra sono calcolati alla lettura",
        "righe": int(m.sum()), "righe_vere_della_ricerca": int(vere.sum()),
        "righe_con_volume_ricerca_positivo": int((g > 0).sum()), "righe_con_volume_negoziato_positivo": int((n_ > 0).sum()),
        "correlazione_log1p_volumi_tutte": _corr(np.log1p(g), np.log1p(n_)),
        "correlazione_log1p_volumi_entrambi_positivi": _corr(np.log1p(g[both]), np.log1p(n_[both])),
        "rapporto_volumi_totali_negoziato_su_ricerca": float(n_.sum() / g.sum()) if g.sum() > 0 else None,
        "rapporto_mediano_minuti_entrambi_positivi": float(np.median(n_[both] / g[both])) if both.any() else None,
        "volume_rel_log": {"correlazione": _corr(noi.column("volume_rel_log").to_numpy()[m], vrl_n[m]),
                           "media_ricerca": float(np.nanmean(noi.column("volume_rel_log").to_numpy()[m])),
                           "media_negoziato": float(np.nanmean(vrl_n[m]))},
        "l1_volrel_mod": {"correlazione": _corr(noi.column("l1_volrel_mod").to_numpy()[m], vmod_n[m]),
                          "media_ricerca": float(np.nanmean(noi.column("l1_volrel_mod").to_numpy()[m])),
                          "media_negoziato": float(np.nanmean(vmod_n[m]))},
        "step_1": info,
    }
