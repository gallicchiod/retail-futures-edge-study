"""Stadio 1.4, correzione IBKR del 31/10 (Dennis): le righe dei file IBKR TRADES dal taglio (2025-09-28) in poi non si
leggono. Risposta nota su file sintetici: stesso risultato di prima (la vecchia lettura intera con maschera, copiata qui
dal commit 6642aef2), nessun file con la finestra dopo il taglio aperto, nessuna riga ≥ taglio interpretata, al più una
riga letta per file (quella che fa fermare la lettura) e dichiarata."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.comune import taglio as T
from pipeline.comune.config import ConfigError, sha256_file
from pipeline.s01_dati import misura_volume as MV

TAGLIO = "2025-09-28T00:00:00+00:00"
TAGLIO_NS = T.taglio_ns(TAGLIO)
COD = "MGCX5"


def _csv(p: Path, istanti: list[str], volume0: float = 1.0, codice: str = COD) -> None:
    righe = ["timestamp,open,high,low,close,volume,bar_count,wap,contract,expiry"]
    for i, t in enumerate(istanti):
        righe.append(f"{t},1.0,2.0,0.5,1.5,{volume0 + i},3,1.2,{codice},20251229")
    p.write_text("\n".join(righe) + "\n", encoding="utf-8")


def _minuti(inizio: str, n: int) -> list[str]:
    return [t.strftime("%Y-%m-%dT%H:%M:%S+00:00") for t in pd.date_range(inizio, periods=n, freq="min", tz="UTC")]


def _leggi_contratto_prima(cartella: Path, codice: str, taglio: int):
    """La lettura di prima (commit 6642aef2): file letti per intero, righe ≥ taglio tolte dopo."""
    file = sorted(cartella.glob(f"{codice}_*.csv"))
    parti = []
    for p in file:
        d = pd.read_csv(p, usecols=["timestamp", "volume", "contract"])
        ts = pd.to_datetime(d["timestamp"], utc=True).astype("int64").to_numpy()
        tieni = ts < taglio
        parti.append(pd.DataFrame({"ts": ts[tieni], "volume": d["volume"].to_numpy(np.float64)[tieni]}))
    tutte = pd.concat(parti, ignore_index=True)
    return tutte.drop_duplicates("ts", keep="last").set_index("ts")["volume"].sort_index()


@pytest.fixture()
def cartella(tmp_path: Path) -> Path:
    # finestra completamente prima del taglio, con data nel nome
    _csv(tmp_path / f"{COD}_20250915.csv", _minuti("2025-09-01T00:00", 300), 1.0)
    # a cavallo del taglio: 100 minuti prima (27/09 22:20 → 27/09 23:59 e oltre), il resto dopo
    _csv(tmp_path / f"{COD}_20250929.csv", _minuti("2025-09-27T22:20", 300), 1000.0)
    # senza data nel nome, a cavallo del taglio, con minuti in comune con il file precedente (volumi uguali: nessun conflitto)
    _csv(tmp_path / f"{COD}_coda.csv", _minuti("2025-09-27T23:00", 200), 1000.0 + 40)
    # finestra dopo il taglio: data − 28 giorni ≥ 28/09 → non si apre
    _csv(tmp_path / f"{COD}_20251101.csv", _minuti("2025-10-15T00:00", 50), 5000.0)
    return tmp_path


def test_stesso_risultato_di_prima_senza_aprire_il_periodo_chiuso(cartella, monkeypatch):
    aperti: list[str] = []
    vero_open = open

    def open_spia(p, *a, **k):
        aperti.append(Path(p).name)
        return vero_open(p, *a, **k)
    monkeypatch.setattr(MV, "open", open_spia, raising=False)
    testi: list[bytes] = []
    vera_read_csv = pd.read_csv

    def read_csv_spia(origine, *a, **k):
        if isinstance(origine, io.BytesIO):
            testi.append(origine.getvalue())
        return vera_read_csv(origine, *a, **k)
    monkeypatch.setattr(MV.pd, "read_csv", read_csv_spia)

    serie, letti, info = MV._leggi_contratto(cartella, COD, TAGLIO_NS)

    prima = _leggi_contratto_prima(cartella, COD, TAGLIO_NS)
    assert serie.index.equals(prima.index) and np.array_equal(serie.to_numpy(), prima.to_numpy())
    assert f"{COD}_20251101.csv" not in aperti and sorted(aperti) == sorted(
        [f"{COD}_20250915.csv", f"{COD}_20250929.csv", f"{COD}_coda.csv"])
    # nessun istante ≥ taglio è stato passato al parser
    for t in testi:
        ts = pd.to_datetime(vera_read_csv(io.BytesIO(t))["timestamp"], utc=True).astype("int64").to_numpy()
        assert ts.max() < TAGLIO_NS
    assert info["file_non_aperti_per_nome"][0]["file"].endswith(f"{COD}_20251101.csv")
    assert info["righe_oltre_il_taglio_escluse"] == 2            # una per file a cavallo, quella che ferma la lettura
    assert info["minuti_con_volumi_diversi_fra_file"] == 0
    assert int(serie.index.max()) < TAGLIO_NS


def test_sha256_e_conteggi_dei_file_letti(cartella):
    _serie, letti, _info = MV._leggi_contratto(cartella, COD, TAGLIO_NS)
    per_nome = {Path(v["file"]).name: v for v in letti}
    intero = per_nome[f"{COD}_20250915.csv"]
    assert intero["letto_per_intero"] and intero["righe_oltre_il_taglio"] == 0 and intero["righe"] == 300
    assert intero["sha256"] == sha256_file(cartella / f"{COD}_20250915.csv")
    cavallo = per_nome[f"{COD}_20250929.csv"]
    assert not cavallo["letto_per_intero"] and cavallo["righe_oltre_il_taglio"] == 1
    # 27/09 22:20 .. 27/09 23:59 = 100 righe prima del taglio, poi la riga del 28/09 00:00 che ferma la lettura
    assert cavallo["righe"] == 101
    righe_file = (cartella / f"{COD}_20250929.csv").read_bytes().splitlines(keepends=True)
    attesi = b"".join(righe_file[:1 + 100])
    assert cavallo["byte_tenuti"] == len(attesi)
    assert cavallo["sha256"] == hashlib.sha256(attesi).hexdigest() != sha256_file(cartella / f"{COD}_20250929.csv")


def test_righe_non_in_ordine_formato_diverso_e_finestra_falsa_sono_errori_duri(tmp_path):
    t = _minuti("2025-09-10T00:00", 10)
    _csv(tmp_path / f"{COD}_20250915.csv", t[:3] + [t[1]] + t[4:])
    with pytest.raises(ConfigError, match="non in ordine di tempo"):
        MV._leggi_contratto(tmp_path, COD, TAGLIO_NS)
    (tmp_path / f"{COD}_20250915.csv").unlink()
    _csv(tmp_path / f"{COD}_20250915.csv", [x.replace("+00:00", "Z") for x in t])
    with pytest.raises(ConfigError, match="formato diverso"):
        MV._leggi_contratto(tmp_path, COD, TAGLIO_NS)
    (tmp_path / f"{COD}_20250915.csv").unlink()
    # prima riga 40 giorni prima della data del nome: l'ipotesi sulla finestra è falsa
    _csv(tmp_path / f"{COD}_20250915.csv", _minuti("2025-08-01T00:00", 10))
    with pytest.raises(ConfigError, match="ipotesi sulla finestra"):
        MV._leggi_contratto(tmp_path, COD, TAGLIO_NS)


def test_un_contratto_con_soli_file_dopo_il_taglio_e_un_errore_duro(tmp_path):
    _csv(tmp_path / f"{COD}_20251201.csv", _minuti("2025-11-15T00:00", 10))
    with pytest.raises(ConfigError, match="da aprire prima del taglio"):
        MV._leggi_contratto(tmp_path, COD, TAGLIO_NS)


def test_altro_contratto_e_nessun_file_restano_errori_duri(tmp_path):
    with pytest.raises(ConfigError, match="nessun file IBKR"):
        MV._leggi_contratto(tmp_path, COD, TAGLIO_NS)
    _csv(tmp_path / f"{COD}_20250915.csv", _minuti("2025-09-10T00:00", 5), codice="MGCZ9")
    with pytest.raises(ConfigError, match="altro contratto"):
        MV._leggi_contratto(tmp_path, COD, TAGLIO_NS)
