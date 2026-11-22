"""Contratto negoziato, quote e costi per riga (step 3).

Principio di Dennis (12/10/2026): lo spread si misura sul contratto più liquido e negoziabile, non su quello in
scadenza. Tre passi, tutti causali:

1. **Contratto negoziato della riga t**: fra i mesi attivi della config (quelli per cui passa il continuo a volume del
   vendor), il più vicino il cui roll non è ancora passato. Roll = ``N`` giorni lavorativi della borsa prima del first
   notice day, alle 00:00 UTC (regola di quadro_dati, decisione di Dennis del 28/09). È un calendario fissato in
   anticipo dalle specifiche del contratto: non guarda i prezzi.
2. **Consegna dell'instrument delle quote**: le quote bbo-1m stanno sul continuo v.0 del contratto negoziato, che
   cambia contratto quando cambia il volume, non quando cambia il nostro roll. I metadati non danno il codice del
   contratto, quindi la consegna si riconosce dal prezzo: alla riga t, mediana degli scarti (mid − close del contratto
   di ricerca della stessa riga)/tick sulle ultime righe dello stesso instrument e dello stesso contratto di ricerca;
   se è entro la tolleranza, l'instrument ha la consegna del contratto di ricerca. Una consegna diversa vale centinaia
   di tick (lo spread fra mesi): l'errore non è possibile entro la tolleranza. Riconosciuto una volta, il codice resta.
   Nei giorni dei roll coperti dalla seconda fonte (quote comprate per contratto, decisione di Dennis del 12/10/2026
   sera) il codice è noto dal simbolo, scritto dallo step 1 in ``q_contratto``: quelle righe non passano dal
   riconoscimento per prezzo e non lo alimentano; un instrument riconosciuto dal prezzo con un codice diverso dal suo
   simbolo ferma lo step.
3. **Quota usabile**: tutti i controlli dello step 1 (ordine, griglia, banda, spread, età) e codice delle quote uguale
   al contratto negoziato. Altrimenti niente costo, col motivo scritto riga per riga.

Costi per lato, in frazione del nozionale del contratto negoziato (REGOLA_COSTI): tariffa = costi_ibkr.costo_lato al
mid della quota; mezzo spread = max(ask − bid, 1 tick) / 2 / mid. Un'esecuzione decisa alla chiusura della riga t
avviene all'open della riga t+1 e paga i costi della riga t (l'ultima quota uscita entro la chiusura di t).
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from pipeline.comune.calendario import Calendario
from pipeline.comune.config import ConfigError
from pipeline.comune import scadenze as S

MOTIVI = ("", "quota_assente", "quota_non_valida", "codice_quota_non_ancora_riconosciuto",
          "quota_su_un_altro_contratto")


def segue_il_contratto_di_ricerca(radice: str, radice_ricerca: str, codici: np.ndarray, ts: np.ndarray) -> list[dict]:
    """Regola «segue_il_contratto_di_ricerca» (delega multi-asset, 16/10/2026): il contratto negoziato ha la stessa
    consegna del contratto di ricerca della riga (il continuo a volume del vendor, che cambia alle 00:00 UTC della data
    di cambio dei metadati, step 1) e cambia nello stesso istante. Vale per i micro degli indici azionari, dell'energia
    e delle valute, che hanno le stesse scadenze dello standard. Uscita di ogni contratto = ts della prima riga del
    contratto successivo; l'ultimo non ha uscita. Nessun first notice day."""
    codici = np.asarray(codici).astype(str)
    if codici.size == 0:
        raise ConfigError("nessuna riga: il contratto negoziato non si può seguire")
    cambi = np.flatnonzero(np.r_[True, codici[1:] != codici[:-1]])
    out = []
    for k, i in enumerate(cambi):
        ric = str(codici[i])
        if not ric.startswith(radice_ricerca):
            raise ConfigError(f"codice di ricerca {ric} senza la radice {radice_ricerca}")
        suff = ric[len(radice_ricerca):]
        prossimo = int(ts[cambi[k + 1]]) if k + 1 < cambi.size else None
        giorno = str(pd.Timestamp(prossimo, tz="UTC").date()) if prossimo is not None else None
        anno, mese = S.consegna(ric, radice_ricerca, int(pd.Timestamp(int(ts[i]), tz="UTC").year))
        out.append({"contratto": radice + suff, "consegna": f"{anno}-{mese:02d}",
                    "first_notice_day": None, "data_roll": giorno, "uscita_ns": prossimo,
                    "nota": "segue il contratto di ricerca (stessa consegna, stesso istante di cambio)" if prossimo is not None
                    else "ultimo contratto della finestra: uscita non calcolata"})
    visti = [c["contratto"] for c in out]
    if len(set(visti)) != len(visti):
        raise ConfigError(f"il contratto di ricerca torna su un codice già usato: {visti}")
    return out


def calendario_negoziato(regola, radice: str, cal: Calendario, d0: dt.date, d1: dt.date, ricerca=None) -> list[dict]:
    """Contratti negoziati che coprono [d0, d1], in ordine: dal primo mese attivo la cui uscita viene dopo d0 fino al
    primo la cui uscita viene dopo d1. Uscita = ``N`` giorni lavorativi prima del first notice day, alle 00:00 UTC.

    Se il mese del first notice day comincia dopo d1, l'uscita cade comunque dopo la finestra e non si calcola
    (decisione di Dennis del 12/10/2026: il calendario della borsa non va oltre il taglio): la voce ha ``data_roll``,
    ``first_notice_day`` e ``uscita_ns`` nulli e una nota.
    Con ``regola["regola"] == "segue_il_contratto_di_ricerca"`` serve ``ricerca = (radice_ricerca, codici, ts)`` dello
    step 1 (vedi ``segue_il_contratto_di_ricerca``)."""
    if regola["regola"] == "segue_il_contratto_di_ricerca":
        if ricerca is None:
            raise ConfigError("regola «segue_il_contratto_di_ricerca»: servono i codici di ricerca dello step 1")
        radice_ricerca, codici, ts = ricerca
        return segue_il_contratto_di_ricerca(radice, radice_ricerca, codici, ts)
    if regola["regola"] != "giorni_dalla_scadenza" or regola["riferimento"] != "first_notice_day":
        raise ConfigError(f"regola del contratto negoziato non gestita: {regola['regola']}, {regola['riferimento']}")
    n = int(regola["n_giorni_lavorativi_prima"])
    lettere = sorted(regola["mesi_attivi"], key=lambda x: S.MESE_DA_CODICE[x])
    out, anno = [], d0.year
    while anno <= d1.year + 1:
        for lettera in lettere:
            mese = S.MESE_DA_CODICE[lettera]
            mese_avviso = dt.date(anno - 1, 12, 1) if mese == 1 else dt.date(anno, mese - 1, 1)
            if mese_avviso > d1:
                out.append({"contratto": f"{radice}{lettera}{anno % 10}", "consegna": f"{anno}-{mese:02d}",
                            "first_notice_day": None, "data_roll": None, "uscita_ns": None,
                            "nota": "uscita dopo la fine della finestra: non calcolata (il mese del first notice day "
                                    "comincia dopo l'ultima sessione; il calendario non va oltre il taglio)"})
                return out
            roll = S.indietro_lavorativi(S.first_notice_day(anno, mese, cal), n, cal)
            if roll <= d0:
                continue
            out.append({"contratto": f"{radice}{lettera}{anno % 10}", "consegna": f"{anno}-{mese:02d}",
                        "first_notice_day": S.first_notice_day(anno, mese, cal).isoformat(),
                        "data_roll": roll.isoformat(), "uscita_ns": int(pd.Timestamp(roll.isoformat(), tz="UTC").value)})
            if roll > d1:
                return out
        anno += 1
    raise ConfigError(f"nessun contratto negoziato copre la fine della finestra {d1}")


def contratto_negoziato(ts: np.ndarray, contratti: list[dict]) -> np.ndarray:
    """Codice del contratto negoziato per riga: il primo della lista con uscita dopo t (l'ultimo può non avere
    un'uscita calcolata: cade dopo la finestra)."""
    if any(c["uscita_ns"] is None for c in contratti[:-1]):
        raise ConfigError("solo l'ultimo contratto negoziato può avere l'uscita non calcolata")
    uscite = np.array([c["uscita_ns"] for c in contratti[:-1]], dtype=np.int64)
    ultima = contratti[-1]["uscita_ns"]
    if ultima is not None and ts.size and int(ts.max()) >= int(ultima):
        raise ConfigError("righe oltre l'ultimo contratto negoziato del calendario: allungare l'elenco")
    j = np.searchsorted(uscite, ts, side="right")
    return np.array([c["contratto"] for c in contratti], dtype=object)[j]


def riconosci_quote(q_inst: np.ndarray, valida: np.ndarray, mid: np.ndarray, close_ricerca: np.ndarray,
                    codice_ricerca: np.ndarray, radice_ricerca: str, radice_negoziato: str, tick: float,
                    par) -> np.ndarray:
    """Codice del contratto delle quote per riga, riconosciuto in modo causale (vedi docstring del modulo) sulle sole
    quote che passano i controlli dello step 1. ``""`` dove l'instrument non è ancora riconosciuto alla riga t."""
    tol, w, minimo = float(par["tolleranza_tick"]), int(par["righe_finestra"]), int(par["righe_minime"])
    n = q_inst.size
    scarto = (mid - close_ricerca) / tick
    df = pd.DataFrame({"inst": q_inst, "ric": codice_ricerca.astype(str), "s": scarto})
    ok = valida & (q_inst >= 0) & np.isfinite(scarto)
    df.loc[~ok, "s"] = np.nan
    med = df.groupby(["inst", "ric"], sort=False)["s"].transform(
        lambda x: x.rolling(w, min_periods=minimo).median()).to_numpy()
    riconosciuto = ok & np.isfinite(med) & (np.abs(med) <= tol)
    codice = np.full(n, "", dtype=object)
    primo: dict[int, tuple[int, str]] = {}
    assegnati: set[str] = set()
    for i in np.flatnonzero(riconosciuto):
        k = int(q_inst[i])
        if k not in primo:
            ric = str(codice_ricerca[i])
            if not ric.startswith(radice_ricerca):
                raise ConfigError(f"codice di ricerca {ric} senza la radice {radice_ricerca}")
            c = radice_negoziato + ric[len(radice_ricerca):]
            if c in assegnati:
                # un codice già assegnato a un altro instrument non si riassegna: l'instrument nuovo è un contratto
                # successivo il cui prezzo, vicino alla scadenza, sta entro la tolleranza del contratto di ricerca
                # (spread fra mesi piccolo sugli indici azionari); lo si riconosce quando il contratto di ricerca cambia
                continue
            primo[k] = (int(i), c)
            assegnati.add(c)
    for k, (i0, c) in primo.items():
        sel = (q_inst == k) & (np.arange(n) >= i0)
        codice[sel] = c
    # un instrument non può avere due codici, né due instrument lo stesso codice
    codici = [c for _i, c in primo.values()]
    if len(set(codici)) != len(codici):
        raise ConfigError(f"due instrument delle quote riconosciuti con lo stesso codice: {primo}")
    return codice


def costi_per_riga(contratto: np.ndarray, codice_quote: np.ndarray, ha_quota: np.ndarray, quota_ok: np.ndarray,
                   bid: np.ndarray, ask: np.ndarray, tick: float) -> dict[str, np.ndarray]:
    """Quota usabile, motivo, mid, spread e mezzo spread in frazione del nozionale (pavimento 1 tick)."""
    stesso = codice_quote == contratto
    usabile = ha_quota & quota_ok & stesso
    motivo = np.where(~ha_quota, MOTIVI[1], np.where(~quota_ok, MOTIVI[2], np.where(
        codice_quote == "", MOTIVI[3], np.where(~stesso, MOTIVI[4], MOTIVI[0]))))
    mid = np.where(usabile, (bid + ask) / 2.0, np.nan)
    spread = np.where(usabile, ask - bid, np.nan)
    mezzo = np.where(usabile, np.maximum(spread, tick) / 2.0 / mid, np.nan)
    return {"quota_usabile": usabile, "motivo_senza_costo": motivo.astype(object), "mid": mid, "spread": spread,
            "mezzo_spread": mezzo}


def con_codici_noti(riconosciuto: np.ndarray, noto: np.ndarray, q_inst: np.ndarray) -> np.ndarray:
    """Codice delle quote per riga: quello noto dal simbolo dove c'è (seconda fonte ai roll), altrimenti quello
    riconosciuto dal prezzo. Un instrument ha un codice solo e due instrument non hanno lo stesso codice: un
    riconoscimento per prezzo che contraddice un simbolo è un errore, non una scelta."""
    s = noto != ""
    noti: dict[int, str] = {}
    for k, c in sorted(set(zip(q_inst[s & (q_inst >= 0)].tolist(), noto[s & (q_inst >= 0)].tolist()))):
        if k in noti and noti[k] != c:
            raise ConfigError(f"instrument {k} della seconda fonte con due simboli: {noti[k]}, {c}")
        noti[k] = c
    if len(set(noti.values())) != len(noti):
        raise ConfigError(f"due instrument della seconda fonte con lo stesso simbolo: {noti}")
    dal_prezzo = ~s & (riconosciuto != "")
    for k, c in noti.items():
        contro = dal_prezzo & (q_inst == k) & (riconosciuto != c)
        if contro.any():
            raise ConfigError(f"instrument {k}: simbolo {c} nella seconda fonte, riconosciuto dal prezzo come "
                              f"{riconosciuto[contro][0]}")
        altro = dal_prezzo & (q_inst != k) & (riconosciuto == c)
        if altro.any():
            raise ConfigError(f"codice {c}: simbolo dell'instrument {k} nella seconda fonte, riconosciuto dal prezzo "
                              f"sull'instrument {int(q_inst[altro][0])}")
    return np.where(s, noto, riconosciuto).astype(object)
