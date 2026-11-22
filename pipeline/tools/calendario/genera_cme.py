"""Genera pipeline/config/calendario/cme.json: calendario CME Globex 2017-2026 per gruppo di prodotti.

Decisione 3 di Dennis (2026-10-11): calendario dei festivi CME 2017-2025 da fonti ufficiali CME; se non scaricabili,
fonte marcata secondaria. Le pagine CME rispondono 403 agli accessi automatici e le loro condizioni d'uso li vietano
(messaggio ricevuto l'11/10/2026): ogni voce cita quindi fonti SECONDARIE (broker e fornitori che riportano gli avvisi
CME) e il dato (ultima barra osservata). Le voci senza fonte trovata sono marcate «solo dato».

Estensione al periodo di conferma (18/10/2026, NOTA2 D11): le voci dal 27/09/2025 al 16/10/2026 (copertura fino al
17/10/2026) vengono da una tabella scritta qui sotto (``VOCI_NUOVE``), una per una, dalla ricerca del 18/10/2026
(copie Wayback delle pagine CME, tabelle CME riprodotte da AMP Futures, PDF mensili di Phillip Nova, avvisi DTN):
SOLO ORARI PUBBLICATI, mai voci «solo dato» e mai un orario dedotto da una barra. Le voci fino al 26/09/2025 restano
quelle sigillate, byte per byte (``FINE_SIGILLATA``): le regole degli anni 2017-2025 non producono più niente oltre.
Le interruzioni NON programmate della borsa (per esempio il guasto del 27-28/11/2025) non sono qui: stanno
nell'elenco delle interruzioni dichiarate, ``pipeline/tools/conferma/interruzioni_dichiarate.json``.

Uso: python pipeline/tools/calendario/genera_cme.py --out pipeline/config/calendario/cme.json
Con ``--out PERCORSO`` il file si scrive in modo atomico (file temporaneo nella stessa cartella, fsync, rename), in
UTF-8 e solo a calendario finito e riletto: se il generatore si ferma (codice d'uscita 2) il file di destinazione resta
com'era. Senza ``--out`` l'uscita va su stdout (stessi byte), ma con un redirect della shell (``> cme.json``) il file
viene azzerato prima che il generatore giri, e un errore lo lascia vuoto: per scrivere cme.json si usa ``--out``.
Le regole stanno qui sotto, per esteso: festivi USA osservati da CME, orari per gruppo e periodo.

Regime di negoziazione continua (7 giorni su 7, future cripto CME dal 29/05/2026 16:00 CT): ``REGIMI_CRIPTO`` entra nel
gruppo cripto sotto la chiave ``regimi`` (la forma è quella descritta in ``pipeline/comune/calendario.py``: ``dal``,
``tipo``, ``cambio_data``, ``pause_giornaliere``, ``manutenzioni``, ``fonte``), con gli orari a larghezza fissa
(«AAAA-MM-GG HH:MM» e «HH:MM», due cifre per campo: «6:5» è un errore). Una sola strada: gli orari del regime stanno
in questo file, con la fonte, non in un file passato da fuori. Prima di scrivere il generatore rilegge TUTTI i gruppi
del calendario col caricatore reale: se qualcosa non torna esce con codice 2 e non scrive niente.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from types import ModuleType

GRUPPI = ("metalli", "energia", "equity", "tassi", "valute", "cripto")
INIZIO = {g: dt.date(2017, 1, 1) for g in GRUPPI} | {"cripto": dt.date(2017, 12, 18)}
FINE_SIGILLATA = dt.date(2025, 9, 26)         # ultima sessione del cme.json sigillato (sha256 17406380…): le sue voci non cambiano
FINE = dt.date(2026, 10, 17)                  # fine della copertura del calendario esteso (sabato; l'ultima sessione è il 16/10)

FONTI = {
    "halt_12_2017_2021": "secondaria: AMP Futures, «Holiday trading schedule US Labor Day 2019» "
                         "(https://ampfutures.com/news/holiday-trading-schedule-us-labor-day-2019: «early market HALT at "
                         "Noon CST»); stesso schema nel dato per tutti i gruppi 2017-2021",
    "halt_2022": "secondaria: DTN IQFeed, «Juneteenth 2022 Holiday Exchange Schedule» (https://iqhelp.dtn.com/?p=2750) e "
                 "investinglive (https://investinglive.com/news/monday-20-june-is-a-us-market-holiday-here-are-the-globex-"
                 "hours-20220618/): energia e metalli sosta alle 13:30 CT, cripto e valute alle 16:00 CT (giornata "
                 "intera), equity e tassi a mezzogiorno",
    "ringraziamento_2024": "secondaria: DTN, «Thanksgiving Day holiday hours 2024» (https://prophetxhelp.dtn.com/thanksgiving-"
                           "day-holiday-hours-2024/): equity e tassi sosta a mezzogiorno, energia e metalli alle 13:30 CT",
    "venerdi_ringraziamento": "secondaria: Metro Trade, «CME Group Holiday Trading Hours» (https://www.metrotrade.com/cme-"
                              "holiday-trading-hours/) e AMP Futures 2021 (https://www.ampfutures.com/news/thanksgiving-"
                              "holiday-trading-schedule-2021): chiusura anticipata 12:15 CT equity, tassi e valute; "
                              "12:45 CT energia e metalli",
    "venerdi_ringraziamento_2024": "secondaria: Phillip Nova, «Nov 2024 Holiday Schedule» (https://phillipnova.com.sg/wp-"
                                   "content/uploads/2024/10/Nov-2024-Holiday-Schedule.pdf: metalli preziosi fino alle "
                                   "03:45 ora di Pechino = 13:45 CT); nel dato 13:44 CT per metalli, energia, valute e "
                                   "cripto, 12:14 CT per equity e tassi",
    "vigilia_natale": "secondaria: AMP Futures, «Christmas holiday trading schedule» (https://www.ampfutures.com/news/"
                      "christmas-holiday-trading-schedule): equity e tassi 12:15 CT, valute, energia e metalli 12:45 CT "
                      "(2024); negli anni 2018-2020 il dato dà 12:15 CT anche per le valute",
    "vigilia_indipendenza": "secondaria: AMP Futures, «Holiday trading schedule Independence Day» (https://ampfutures.com/"
                            "news/holiday-trading-schedule-independence-day) e Phillip Nova, «Jul 2025 Holiday Schedule "
                            "Futures» (CME Group Equities: «Early Closure at 1:15am» ora di Singapore = 12:15 CT): solo "
                            "equity",
    "indipendenza_2025": "secondaria: Phillip Nova, «Jul 2025 Holiday Schedule Futures» (https://www.phillipnova.com.sg/wp-"
                         "content/uploads/2025/06/Jul-2025-Holiday-Schedule-Futures.pdf, sha256 1d9a712f…; tassi, "
                         "valute, cripto, energia, metalli: «Early Closure at 1am» ora di Singapore = 12:00 CT)",
    "venerdi_santo_2021": "secondaria: NinjaTrader, «Holiday Good Friday 2021» (https://ninjatrader.com/NTEmail/2021/"
                          "Holiday/Holiday-Good-Friday-2021-2.html): equity fino alle 08:15 CT, tassi e valute fino alle "
                          "10:15 CT (rapporto sull'occupazione)",
    "venerdi_santo_2023": "secondaria: DTN, «Good Friday holiday hours 2023» (https://iqhelp.dtn.com/good-friday-holiday-"
                          "hours-2023/) e AMP Futures (https://www.ampfutures.com/news/holiday-trading-schedule-good-friday-"
                          "2023): equity fino alle 08:15 CT, tassi fino alle 10:15 CT",
    "lutto_bush_2018": "secondaria: comunicato CME del 02/12/2018 riportato da Benzinga (https://www.benzinga.com/node/"
                       "12784217) e FIA (https://www.fia.org/fia/articles/market-information-national-day-mourning-"
                       "wednesday-december-5-2018): equity fino alle 08:30 CT, tassi chiusi, il resto regolare",
    "lutto_carter_2025": "secondaria: Optimus Futures (https://optimusfutures.com/blog/special-notice-national-day-of-"
                         "mourning-president-jimmy-carter-january-9th-2025-exchange-hours) e NinjaTrader "
                         "(https://ninjatrader.com/NTEmail/2025/Holiday/Holiday-Carter-Mourning-2025.html): equity fino alle "
                         "08:30 CT, tassi fino alle 12:15 CT, il resto regolare",
    "ringraziamento_cripto_2019": "secondaria: Yuanta Futures (Hong Kong), «NOVEMBER 2019 Holiday Schedule» "
                                  "(https://www.yuantafutures.com.hk/en/Uploads/file/20191121/1574278760128424.pdf, sha256 "
                                  "ab180646…): CME Globex Bitcoin il 29/11/2019 «Early closed 02:15(+1)» ora di Hong Kong "
                                  "= 12:15 CT",
    "ringraziamento_cripto_2020": "secondaria INDIRETTA, nessun avviso trovato con una riga Bitcoin: CFSG, «US Thanksgiving "
                                  "Trading Schedule 2020» (https://cfsg.com.hk/col/chi/letter/ThanksgivingDay2020.pdf, "
                                  "sha256 3e4209de…): il 27/11/2020 equity, valute e tassi «02:15am (Early Close)» ora di "
                                  "Hong Kong = 12:15 CT; il Bitcoin chiude come l'equity alle 12:15 CT il 29/11/2019, il "
                                  "26/11/2021 e il 24/12/2020 (Yuanta). Da confermare con l'avviso CME",
    "ringraziamento_cripto_2021": "secondaria: Yuanta Futures, «Nov 2021 Holiday Schedule» (https://www.yuantafutures.com."
                                  "hk/en/Uploads/file/20211123/1637642847787149.pdf, sha256 f4667556…): CME Globex Bitcoin "
                                  "il 26/11/2021 «02:15(+1)closed» ora di Hong Kong = 12:15 CT",
    "ringraziamento_cripto_2022": "secondaria: DTN, «Thanksgiving Day holiday hours 2022» (https://iqhelp.dtn.com/"
                                  "thanksgiving-day-holiday-hours-2022/): CME Globex il 25/11/2022 «Cryptocurrency, Energy, "
                                  "Metals: Early close at 12:45 p.m.» (CT)",
    "ringraziamento_cripto_2023": "secondaria: DTN, «Thanksgiving Day holiday hours 2023» (https://iqhelp.dtn.com/"
                                  "thanksgiving-day-holiday-hours-2023/): CME Globex il 24/11/2023 «Cryptocurrencies and "
                                  "Metals: Early close at 12:45 p.m.» (CT)",
    "vigilia_natale_cripto_2020": "secondaria: Yuanta Futures, «DECEMBER 2020 Holiday Schedule» (https://www.yuantafutures."
                                  "com.hk/en/Uploads/file/20201216/1608099823289743.pdf, sha256 10944081…): CME Globex "
                                  "Bitcoin il 24/12/2020 «2:15(+1) closed» ora di Hong Kong = 12:15 CT",
    "fine_anno_cripto_2021": "secondaria: Yuanta Futures, «Dec 2021 Holiday Schedule» (https://www.yuantafutures.com.hk/en/"
                             "Uploads/file/20211202/1638413495786628.pdf, sha256 a96e40f2…): CME Globex Bitcoin il "
                             "31/12/2021 «Normal»: sessione regolare, nessuna voce speciale",
    "chiusura": "nel dato nessuna barra in nessun mercato per questa sessione (festivo osservato); avvisi CME non "
                "scaricabili, fonte secondaria generale: Metro Trade (https://www.metrotrade.com/cme-holiday-trading-hours/)",
    "solo_dato": "SOLO DATO: orario dedotto dall'ultima barra osservata, nessuna fonte trovata (da confermare)",
    # ---- periodo di conferma, 27/09/2025 - 16/10/2026: solo orari pubblicati, fonti consultate il 18/10/2026. «CME-Wayback»:
    # le pagine cmegroup.com rispondono 403, quelle citate sono copie della Wayback Machine. Le tabelle CME sono lette dalle
    # pagine di AMP Futures che le riproducono; i PDF di Phillip Nova sono in ora di Singapore (CT = SGT − 14 h in inverno,
    # − 13 h in estate).
    "ringraziamento_2025": "secondaria, consultata il 18/10/2026: AMP Futures, «Holiday trading schedule Thanksgiving» "
                           "(https://www.ampfutures.com/news/holiday-trading-schedule-thanksgiving: tabella CME «Equities HALT "
                           "12:00 CT · Interest Rate HALT 12:00 · Energy HALT 13:30 · Metals HALT 13:30 · OPEN 17:00»; FX e "
                           "criptovalute 16:00 = pausa regolare) e Phillip Nova, «Nov 2025 Holiday Schedule» (https://www."
                           "phillipnova.com.sg/wp-content/uploads/2025/10/Nov-2025-Holiday-Schedule.pdf: «CME Equities, "
                           "Interest Rate: Early Closure at 2am», «Energy, Metals: Early Closure at 3:30am» ora di Singapore = "
                           "12:00 e 13:30 CT); CME-Wayback, avviso dei prezzi di regolamento (https://web.archive.org/web/"
                           "20250411153146/https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/thanksgiving-"
                           "holiday-settlement-times-2025.pdf: il 27/11 CME non deriva né diffonde prezzi di regolamento). "
                           "L'interruzione non programmata della sera (guasto Globex) non è nel calendario: sta nelle "
                           "interruzioni dichiarate",
    "venerdi_ringraziamento_2025": "secondaria, consultata il 18/10/2026: AMP Futures (https://www.ampfutures.com/news/holiday-"
                                   "trading-schedule-thanksgiving: «Equities CLOSE 12:15 · Interest Rate CLOSE 12:15», «Energy "
                                   "13:45 · FX 13:45 · Metals 13:45 · Cryptocurrencies 13:45 CLOSED») e Phillip Nova, «Nov 2025 "
                                   "Holiday Schedule» (https://www.phillipnova.com.sg/wp-content/uploads/2025/10/Nov-2025-"
                                   "Holiday-Schedule.pdf: «Equities, Interest Rate: Early Closure at 2:15am», «Cryptocurrencies, "
                                   "Energy, FX, Metals: Early Closure at 3:45am» ora di Singapore = 12:15 e 13:45 CT). Gli orari "
                                   "sono quelli programmati: il guasto Globex di quella notte (fermo 27/11 sera, ripresa 28/11 "
                                   "07:30 CT) sta nelle interruzioni dichiarate. Fonte scartata (revisione R1 del 20/10/2026): "
                                   "phidiaspropfirm.com dà la chiusura di Equity Index e FX alle 12:15 CT; non si usa per le "
                                   "valute perché AMP Futures e Phillip Nova, che riproducono la tabella CME, danno 13:45 CT "
                                   "per valute e criptovalute insieme a energia e metalli, come il venerdì del Ringraziamento "
                                   "2024 sigillato (29/11/2024: valute e cripto alle 13:45 CT)",
    "vigilia_natale_2025": "secondaria, consultata il 18/10/2026: AMP Futures, «Christmas holiday trading schedule» (https://www."
                           "ampfutures.com/news/christmas-holiday-trading-schedule: «Interest Rates 12:15 CLOSED · Equities 12:15 "
                           "CLOSED», «Energy 12:45 · FX 12:45 · Metals 12:45 · Cryptocurrencies 12:45 CLOSED») e Phillip Nova, «Dec "
                           "2025 Holiday Schedule Futures» (https://www.phillipnova.com.sg/wp-content/uploads/2025/11/Dec-2025-"
                           "Holiday-Schedule-Futures.pdf: «24 Dec CME Equity Index, Interest Rate: Early Closure at 2:15am», «FX, "
                           "Cryptocurrencies, Energy, Metals: Early Closure at 2:45am» ora di Singapore = 12:15 e 12:45 CT)",
    "natale_2025": "secondaria, consultata il 18/10/2026: AMP Futures (https://www.ampfutures.com/news/christmas-holiday-trading-"
                   "schedule: «Thursday, December 25, 2025 … CLOSED», preapertura 16:00 e apertura 17:00 CT) e Phillip Nova, «Dec "
                   "2025 Holiday Schedule Futures» («25 Dec CME … Full Day Closure»); CME-Wayback (https://web.archive.org/web/"
                   "20250411153205/https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/christmas-holiday-"
                   "settlement-times-2025.pdf: nessun prezzo di regolamento). Il 31/12/2025 è una sessione regolare "
                   "(AMP Futures, «New Year Holiday Trading Schedule»: «Wednesday, December 31, 2025 - Regular Trading Hours»): "
                   "nessuna voce",
    "capodanno_2026": "secondaria, consultata il 18/10/2026: AMP Futures, «New Year holiday trading schedule» (https://www."
                      "ampfutures.com/news/new-year-holiday-trading-schedule: «Thursday, January 1, 2026 … CLOSED», apertura "
                      "17:00 CT) e Phillip Nova, «Jan 2026 Holiday Schedule» (https://www.phillipnova.com.sg/wp-content/uploads/"
                      "2025/12/Jan-2026-Holiday-Schedule.pdf: «1st Jan … All Exchanges, All Contracts: Full Day Closure»); "
                      "CME-Wayback (https://web.archive.org/web/20250411153150/https://www.cmegroup.com/tools-information/"
                      "holiday-calendar/files/2025/2026-new-years-clearing-advisory.pdf: nessun prezzo di regolamento)",
    "mlk_2026": "secondaria, consultata il 18/10/2026: AMP Futures, «Holiday trading schedule Martin Luther King Day» (https://www."
                "ampfutures.com/news/holiday-trading-schedule-martin-luther-king-day: tabella CME «Equities 12:00 · Interest Rates "
                "12:00 · Energy 13:30 · Metals 13:30 · FX 16:00, OPEN 17:00»), DTN IQFeed (https://iqhelp.dtn.com/martin-luther-"
                "kind-jr-holiday-hours-2026/: «Equity, Interest Rate: Trading halt at Noon», «Energy, Metals: Trading halt at 1:30 "
                "p.m.») e Phillip Nova, «Jan 2026 Holiday Schedule» (stessi orari, ora di Singapore)",
    "presidenti_2026": "secondaria, consultata il 18/10/2026: AMP Futures, «Holiday trading schedule Presidents' Day» (https://www."
                       "ampfutures.com/news/holiday-trading-schedule-presidents-day: «Interest Rates 12:00 · Equities 12:00 · "
                       "Energy 13:30 · FX 16:00, OPEN 17:00»), DTN IQFeed (https://iqhelp.dtn.com/presidents-day-holiday-hours-"
                       "2026/) e Phillip Nova, «Feb 2026 Holiday Schedule» (https://www.phillipnova.com.sg/wp-content/uploads/"
                       "2026/01/Feb-2026-Holiday-Schedule.pdf: «CME Equity Index, Interest Rate: Early Closure at 2am», «Energy, "
                       "Metals: Early Closure at 3:30am»)",
    "venerdi_santo_2026": "secondaria, consultata il 18/10/2026: AMP Futures, «Holiday trading schedule Good Friday» (https://www."
                          "ampfutures.com/news/holiday-trading-schedule-good-friday: tabella CME «Equities 08:15 CLOSED · Interest "
                          "Rates 10:15 CLOSED · FX 10:15 CLOSED · Cryptocurrencies 10:15 CLOSED»; energia e metalli chiusi tutto il "
                          "giorno, ultima chiusura giovedì 02/04 alle 16:00 CT), Phillip Nova, "
                          "«Apr 2026 Holiday Schedule» (https://www.phillipnova.com.sg/wp-content/uploads/2026/03/Apr-2026-Holiday-"
                          "Schedule.pdf: «Equity Index: Early Closure at 9:15pm», «FX, Interest Rate: Early Closure at 11:15pm», «Agriculture, "
                          "Energy, Metals: Full Day Closure») e BLS (https://www.bls.gov/news.release/archives/empsit_04032026.htm: "
                          "rapporto sull'occupazione alle 8:30 ET del 03/04/2026); CME-Wayback (https://web.archive.org/web/"
                          "20260422060315/https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/2026-good-friday-"
                          "clearing-advisory.pdf: gli indici hanno una sessione breve ma senza prezzo di regolamento). "
                          "La riapertura di domenica 05/04/2026 non ha voce (la sessione del 06/04 è regolare): nessuna "
                          "tabella CME la riporta; la dicono solo Ironbeam (https://www.ironbeam.com/good-friday-2026-"
                          "futures-trading-hours/) e CME ClearPort",
    "memorial_2026": "secondaria, consultata il 18/10/2026: AMP Futures, «Holiday trading schedule Memorial Day» (https://www."
                     "ampfutures.com/news/holiday-trading-schedule-memorial-day: tabella CME «HALT Equities 12:00 CT · Interest Rate "
                     "12:00 CT · Energy 13:30 CT · Metals 13:30 CT · FX 16:00 CT · OPEN 17:00 CT»), DTN IQFeed (https://iqhelp.dtn."
                     "com/memorial-day-holiday-service-hours-2026/) e Phillip Nova, «May 2026 Holiday Schedule» (https://www."
                     "phillipnova.com.sg/wp-content/uploads/2026/04/May-2026-Holiday-Schedule.pdf)",
    "juneteenth_2026": "secondaria, consultata il 18/10/2026: AMP Futures, «Holiday trading schedule Juneteenth» (https://www."
                       "ampfutures.com/news/holiday-trading-schedule-juneteenth: «Friday, June 19 CLOSED 12:00 CT (Equities, Energy, FX, "
                       "Interest Rate, Metals)»), DTN IQFeed (https://iqhelp.dtn.com/juneteenth-2026-holiday-exchange-schedule/: halt "
                       "a mezzogiorno per tassi, indici, energia, valute e metalli) e Phillip Nova, «Jun 2026 Holiday Schedule» "
                       "(https://www.phillipnova.com.sg/wp-content/uploads/download/Jun-2026-Holiday-Schedule.pdf: «Early Closure at "
                       "1:00am» ora di Singapore = 12:00 CT); CME-Wayback, pagina «Holiday and Trading Hours» (https://web.archive.org/"
                       "web/20260103182546/https://www.cmegroup.com/trading-hours.html: data di negoziazione di tutte le transazioni "
                       "del 19/06/2026 = 22/06/2026). Le valute chiudono a mezzogiorno anche nel 2026 (nel 2022 alle 16:00)",
    "indipendenza_2026": "secondaria, consultata il 18/10/2026: AMP Futures, «Holiday trading schedule Independence Day» (https://www."
                         "ampfutures.com/news/holiday-trading-schedule-independence-day: «CLOSE 12:00 CT» venerdì 03/07/2026, apertura "
                         "regolare domenica 05/07 alle 17:00 CT), Phillip Nova, «Jul 2026 Holiday Schedule» (https://www.phillipnova.com."
                         "sg/wp-content/uploads/download/Jul-2026-Holiday-Schedule.pdf: «FX, Energy, Equities, Interest Rates, Metals: "
                         "Early Closure at 1:00am» = 12:00 CT) e Ironbeam (https://www.ironbeam.com/independence-day-2026-futures-"
                         "trading-schedule/); CME-Wayback (https://web.archive.org/web/20261012011850/https://www.cmegroup.com/"
                         "trading-hours.html: data di negoziazione del 03/07/2026 = 06/07/2026). Il 02/07/2026 è una sessione "
                         "regolare. Fonte scartata: DTN IQFeed (https://iqhelp.dtn.com/fourth-of-july-service-hours-2026/) mette "
                         "la sosta di mezzogiorno sotto giovedì 02/07; CME, AMP, Phillip Nova e Ironbeam dicono venerdì 03/07, e "
                         "prevale venerdì",
    "labor_2026": "secondaria, consultata il 18/10/2026: AMP Futures, «Holiday trading schedule Labor Day» (https://www.ampfutures."
                  "com/news/holiday-trading-schedule-labor-day: tabella CME, lunedì 07/09/2026 «Interest Rates 12:00 PREOPEN · Equities "
                  "12:00 · Energy 13:30 · Metals 13:30 · FX 16:00», OPEN 17:00 CT, data di negoziazione martedì 08/09) e Phillip Nova, "
                  "«Sep 2026 Holiday Schedule» (https://www.phillipnova.com.sg/wp-content/uploads/download/Sep-2026-Holiday-Schedule."
                  "pdf: «Early Closure at 1:00am» e «2:30am» ora di Singapore = 12:00 e 13:30 CT)",
    "cripto_24_7_festivo": "ufficiale e secondaria, consultata il 18/10/2026: dal 29/05/2026 i future cripto trattano 7 giorni su 7, "
                           "festivi compresi (CME-Wayback, «Cryptocurrency Futures and Options Expansion to 24/7 Trading Overview», "
                           "https://web.archive.org/web/20260521075159/https://www.cmegroup.com/globex/files/client-facing-"
                           "cryptocurrency-futures-and-options-expansion-to-24-7-trading.pdf, e wiki clienti CME, https://"
                           "cmegroupclientsite.atlassian.net/wiki/spaces/EPICSANDBOX/pages/1283194884/Cryptocurrency+Futures+and+"
                           "Options+Migration+to+24-7+Trading: «All holiday or weekend trading from Friday evening through Sunday "
                           "evening will have a trade date of the following business day»). Il giorno di festa USA non ha una "
                           "sessione sua e non è un giorno lavorativo (le sue contrattazioni portano la data del giorno lavorativo "
                           "dopo), ma la borsa è aperta: la voce è senza intervalli e NON chiude niente. Venerdì 19/06 e 03/07 la "
                           "pausa è quella del regime, 16:00-16:02 («Holiday maintenance», esempio 3 della wiki CME; DTN IQFeed, "
                           "https://iqhelp.dtn.com/juneteenth-2026-holiday-exchange-schedule/: «halts at 4:00 p.m. and resume "
                           "trading at 4:02 p.m.»). Lunedì 07/09 la tabella CME riprodotta da AMP Futures (https://www.ampfutures."
                           "com/news/holiday-trading-schedule-labor-day) mostra anche il lunedì «16:01 PREOPEN, 16:02 OPEN», quindi la "
                           "pausa delle 16:00 c'è; l'esempio 2 della wiki CME dice invece «no Monday daily maintenance»: entra la "
                           "tabella specifica della data (la differenza è di due minuti, 16:00-16:02 del 07/09/2026). Fonte "
                           "scartata: le righe cripto di Ironbeam per 19/06, 03/07 e 07/09/2026 (https://www.ironbeam.com/"
                           "juneteenth-2026-futures-trading-schedule/, https://www.ironbeam.com/independence-day-2026-futures-"
                           "trading-schedule/, https://www.ironbeam.com/labor-day-trading-schedule-2026/) mostrano il vecchio "
                           "regime a 5 giorni («Regular Close @ 16:00 CT», «Sunday Regular Open @ 17:00 CT»), in contrasto con "
                           "l'overview e la wiki CME del regime 24/7: superate",
    "cripto_24_7_regime": "ufficiale e secondaria, consultata il 18/10/2026: CME-Wayback, «Cryptocurrency Futures and Options "
                          "Expansion to 24/7 Trading Overview» (https://web.archive.org/web/20260521075159/https://www.cmegroup."
                          "com/globex/files/client-facing-cryptocurrency-futures-and-options-expansion-to-24-7-trading.pdf: «Friday, "
                          "May 29, 2026, starting at 4 p.m. CT: Production Launch»; «Monday through Friday Daily Maintenance Window "
                          "(with Trade Date roll)»: chiusura 16:00:00-16:01:00, preapertura 16:01:00-16:01:30, no-cancel 16:01:30-16:02:00, "
                          "apertura 16:02:00; «Saturday Extended Maintenance Window»: chiusura 02:00-03:45, preapertura 03:45-04:00, "
                          "apertura 04:00; «Sunday startup is no longer applicable»), wiki clienti CME (https://cmegroupclientsite."
                          "atlassian.net/wiki/spaces/EPICSANDBOX/pages/1283194884/Cryptocurrency+Futures+and+Options+Migration+to+24-7+"
                          "Trading, revisione del 22/05/2026: «Day One Extended Maintenance» e data di negoziazione del giorno "
                          "lavorativo dopo per fine settimana e festivi), avviso ClearPort del 21/05/2026 (https://web.archive.org/"
                          "web/20260609143128/https://www.cmegroup.com/notices/clearport/2026/05/20260521.html: «Saturday: Trading halt "
                          "for a maintenance window from 2:00 a.m. to 4:00 a.m. CT») e DTN (https://prophetxhelp.dtn.com/"
                          "crytpcurrency-futures-and-options-expansion-to-24-7-trading/). Pausa 16:00-16:02 lun-ven e manutenzione "
                          "sabato 02:00-04:00 (la preapertura 03:45-04:00 non abbina: il calendario porta l'apertura delle 04:00). Il "
                          "cambio di data è la pausa delle 16:00. Restano a 5 giorni i soli «Spot Quoted Futures» (fuori da BTC)",
    "cripto_primo_giorno": "ufficiale, consultata il 18/10/2026: wiki clienti CME (https://cmegroupclientsite.atlassian.net/wiki/"
                           "spaces/EPICSANDBOX/pages/1283194884/Cryptocurrency+Futures+and+Options+Migration+to+24-7+Trading, «Day One "
                           "Extended Maintenance»: «For the first day of 24/7 cryptocurrency futures and options trading (Friday, May "
                           "29, 2026) the standard daily maintenance of two minutes will be extended to 30 minutes (4:00 p.m. to "
                           "4:30:00 p.m. CT)», no-cancel 16:29:30-16:30:00, apertura 16:30) e avviso ClearPort del 21/05/2026 "
                           "(https://web.archive.org/web/20260609143128/https://www.cmegroup.com/notices/clearport/2026/05/20260521."
                           "html: «On Friday, May 29 only, a 30-minute maintenance window will occur from 4:00 p.m. to 4:30 p.m.»). "
                           "Il regime ha la pausa di 2 minuti: la manutenzione estesa del primo giorno è una voce speciale sulla "
                           "sessione del lunedì 01/06/2026, che dice per intero i suoi minuti aperti",
    "senza_voce_columbus_veterans": "consultata il 18/10/2026: Columbus Day (13/10/2025, 12/10/2026) e Veterans Day (11/11/2025) "
                                    "non hanno nessun orario speciale Globex, quindi nessuna voce: CME-Wayback, avvisi di "
                                    "compensazione (https://web.archive.org/web/20250411153145/https://www.cmegroup.com/tools-"
                                    "information/holiday-calendar/files/2025/2025-columbus-day-clearing-advisory.pdf, https://web."
                                    "archive.org/web/20250411153147/https://www.cmegroup.com/tools-information/holiday-calendar/"
                                    "files/2025/2025-veterans-day-clearing-advisory.pdf, https://web.archive.org/web/20260422042622/"
                                    "https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/2026-columbus-day-"
                                    "clearing-advisory.pdf: «Trading: GLOBEX … EOD: Normal processing», «CME Group will derive and "
                                    "disseminate settlement prices»); le righe di quei giorni nei PDF mensili di Phillip Nova non "
                                    "hanno voci CME",
}


NOTA_SCADENZE_CRIPTO = (
    "Nei giorni di scadenza del future Bitcoin (ultimo venerdì del mese, o il giorno lavorativo prima; fine della "
    "negoziazione alle 16:00 di Londra, le 10:00 CT d'inverno) il continuo v.0 resta sul contratto in scadenza e "
    "smette alle 10:00 CT. Il calendario porta la chiusura della BORSA, non quella del contratto: il buco dopo le 10:00 "
    "CT resta alla scadenza (classe scadenza_nel_continuo delle eccezioni dello step 1; decisione di Dennis del "
    "12/10/2026 sera). Fino al 12/10/2026 sette voci portavano invece l'orario del dato, 10:00 CT, marcate «solo "
    "dato»: il venerdì dopo il Ringraziamento 2019-2023 (ora 12:15 o 12:45 CT, con fonte), la vigilia di Natale 2020 "
    "(ora 12:15 CT, con fonte) e il 31/12/2021, che era una sessione regolare e non ha più voce (fonte: Yuanta, "
    "«Dec 2021 Holiday Schedule», Bitcoin «Normal»)")


def osservato(d: dt.date) -> dt.date:
    """Regola CME/USA: festivo di sabato → venerdì, di domenica → lunedì."""
    if d.weekday() == 5:
        return d - dt.timedelta(days=1)
    if d.weekday() == 6:
        return d + dt.timedelta(days=1)
    return d


def n_esimo(anno: int, mese: int, giorno_sett: int, n: int) -> dt.date:
    """n-esimo giorno della settimana del mese (n = -1: l'ultimo)."""
    giorni = [dt.date(anno, mese, g) for g in range(1, 32) if _valida(anno, mese, g) and
              dt.date(anno, mese, g).weekday() == giorno_sett]
    return giorni[n]


def _valida(anno: int, mese: int, g: int) -> bool:
    try:
        dt.date(anno, mese, g)
        return True
    except ValueError:
        return False


def pasqua(anno: int) -> dt.date:
    """Domenica di Pasqua (algoritmo anonimo gregoriano)."""
    a, b, c = anno % 19, anno // 100, anno % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mese = (h + l_ - 7 * m + 114) // 31
    giorno = (h + l_ - 7 * m + 114) % 31 + 1
    return dt.date(anno, mese, giorno)


def festivi_con_sosta(anno: int) -> list[tuple[dt.date, str]]:
    """Festivi in cui CME Globex lavora la mattina e si ferma (MLK, Presidenti, Memorial, Juneteenth, 4 luglio,
    Labor Day, Ringraziamento)."""
    out = [(n_esimo(anno, 1, 0, 2), "Martin Luther King"), (n_esimo(anno, 2, 0, 2), "Presidents' Day"),
           (n_esimo(anno, 5, 0, -1), "Memorial Day"), (osservato(dt.date(anno, 7, 4)), "Independence Day"),
           (n_esimo(anno, 9, 0, 0), "Labor Day"), (n_esimo(anno, 11, 3, 3), "Thanksgiving")]
    if anno >= 2022:
        out.append((osservato(dt.date(anno, 6, 19)), "Juneteenth"))
    return out


def chiusure(anno: int) -> list[tuple[dt.date, str]]:
    """Sessioni chiuse: Capodanno (se cade in un giorno feriale o di domenica → lunedì), Venerdì santo, Natale."""
    out = []
    capodanno = dt.date(anno, 1, 1)
    if capodanno.weekday() != 5:              # se è sabato, CME non chiude il venerdì 31/12 (nel dato: aperto)
        out.append((osservato(capodanno), "Capodanno"))
    out.append((pasqua(anno) - dt.timedelta(days=2), "Venerdì santo"))
    out.append((osservato(dt.date(anno, 12, 25)), "Natale"))
    return out


def intervallo(giorno: dt.date, chiusura: str) -> list[list[str]]:
    """Sessione dalle 17:00 del giorno prima alla chiusura indicata (HH:MM) del giorno."""
    return [[f"{giorno - dt.timedelta(days=1)} 17:00", f"{giorno} {chiusura}"]]


_TUTTI = GRUPPI
_IDX_TAS = ("equity", "tassi")
_MET_ENE = ("metalli", "energia")
_D = dt.date

# Giorni speciali dal 27/09/2025 al 16/10/2026 (ricerca del 18/10/2026): (giorno, gruppi, chiusura HH:MM o None = nessun
# minuto aperto, nota, chiave di FONTI, festivo). Una voce vale come le vecchie: la sessione del giorno va dalle 17:00 del
# giorno prima alla chiusura indicata, con l'etichetta di sempre (ora locale + 7 h): è la data del calendario, non quella
# di negoziazione di CME (il lunedì festivo con sosta alle 12:00 è «lunedì» qui, «martedì» per CME). Dove un gruppo chiude
# alle 16:00, cioè alla pausa regolare (valute e cripto a Ringraziamento, MLK, Presidenti, Memorial e Labor Day), non c'è
# nessuna voce, come per gli anni prima. Le voci cripto dopo il 29/05/2026 sono festivi dichiarati senza intervalli (il
# regime continuo li usa per l'etichetta) e non chiudono niente. Nessuna voce è «solo dato»: ogni orario ha la sua fonte.
VOCI_NUOVE: tuple[tuple[dt.date, tuple[str, ...], str | None, str, str, bool], ...] = (
    (_D(2025, 11, 27), _IDX_TAS, "12:00", "Thanksgiving: sosta alle 12:00 CT", "ringraziamento_2025", True),
    (_D(2025, 11, 27), _MET_ENE, "13:30", "Thanksgiving: sosta alle 13:30 CT", "ringraziamento_2025", True),
    (_D(2025, 11, 28), _IDX_TAS, "12:15", "venerdì dopo il Ringraziamento: chiusura alle 12:15 CT",
     "venerdi_ringraziamento_2025", False),
    (_D(2025, 11, 28), _MET_ENE + ("valute", "cripto"), "13:45", "venerdì dopo il Ringraziamento: chiusura alle 13:45 CT",
     "venerdi_ringraziamento_2025", False),
    (_D(2025, 12, 24), _IDX_TAS, "12:15", "vigilia di Natale: chiusura alle 12:15 CT", "vigilia_natale_2025", False),
    (_D(2025, 12, 24), _MET_ENE + ("valute", "cripto"), "12:45", "vigilia di Natale: chiusura alle 12:45 CT",
     "vigilia_natale_2025", False),
    (_D(2025, 12, 25), _TUTTI, None, "Natale: chiuso", "natale_2025", True),
    (_D(2026, 1, 1), _TUTTI, None, "Capodanno: chiuso", "capodanno_2026", True),
    (_D(2026, 1, 19), _IDX_TAS, "12:00", "Martin Luther King: sosta alle 12:00 CT", "mlk_2026", True),
    (_D(2026, 1, 19), _MET_ENE, "13:30", "Martin Luther King: sosta alle 13:30 CT", "mlk_2026", True),
    (_D(2026, 2, 16), _IDX_TAS, "12:00", "Presidents' Day: sosta alle 12:00 CT", "presidenti_2026", True),
    (_D(2026, 2, 16), _MET_ENE, "13:30", "Presidents' Day: sosta alle 13:30 CT", "presidenti_2026", True),
    (_D(2026, 4, 3), ("equity",), "08:15", "Venerdì santo 2026: sessione ridotta (rapporto sull'occupazione)",
     "venerdi_santo_2026", True),
    (_D(2026, 4, 3), ("tassi", "valute", "cripto"), "10:15",
     "Venerdì santo 2026: sessione ridotta (rapporto sull'occupazione)", "venerdi_santo_2026", True),
    (_D(2026, 4, 3), _MET_ENE, None, "Venerdì santo: chiuso", "venerdi_santo_2026", True),
    (_D(2026, 5, 25), _IDX_TAS, "12:00", "Memorial Day: sosta alle 12:00 CT", "memorial_2026", True),
    (_D(2026, 5, 25), _MET_ENE, "13:30", "Memorial Day: sosta alle 13:30 CT", "memorial_2026", True),
    (_D(2026, 6, 19), _IDX_TAS + _MET_ENE + ("valute",), "12:00", "Juneteenth: sosta alle 12:00 CT",
     "juneteenth_2026", True),
    (_D(2026, 6, 19), ("cripto",), None, "Juneteenth: festivo della borsa, la negoziazione continua (24/7)",
     "cripto_24_7_festivo", True),
    (_D(2026, 7, 3), _IDX_TAS + _MET_ENE + ("valute",), "12:00", "Independence Day (osservato): sosta alle 12:00 CT",
     "indipendenza_2026", True),
    (_D(2026, 7, 3), ("cripto",), None, "Independence Day (osservato): festivo della borsa, la negoziazione continua (24/7)",
     "cripto_24_7_festivo", True),
    (_D(2026, 9, 7), _IDX_TAS, "12:00", "Labor Day: sosta alle 12:00 CT", "labor_2026", True),
    (_D(2026, 9, 7), _MET_ENE, "13:30", "Labor Day: sosta alle 13:30 CT", "labor_2026", True),
    (_D(2026, 9, 7), ("cripto",), None, "Labor Day: festivo della borsa, la negoziazione continua (24/7)",
     "cripto_24_7_festivo", True),
)


def voce_primo_giorno_cripto() -> tuple[dt.date, dict]:
    """Sessione del lunedì 01/06/2026, la prima del regime continuo: va dalla riapertura del venerdì 29/05 alle 16:30 (la
    manutenzione del primo giorno dura 30 minuti, non i 2 del regime) alla chiusura del lunedì alle 16:00, meno la
    manutenzione del sabato 02:00-04:00. Una voce speciale sostituisce la sessione del suo giorno: dice per intero quali
    minuti sono aperti, e il caricatore ne controlla gli estremi con la regola d'etichetta del regime."""
    giorno = dt.date(2026, 6, 1)
    return giorno, {"intervalli": [["2026-05-29 16:30", "2026-05-30 02:00"], ["2026-05-30 04:00", "2026-06-01 16:00"]],
                    "nota": "primo giorno del regime 24/7: manutenzione di 30 minuti (16:00-16:30 del 29/05/2026) invece "
                            "dei 2 del regime; il resto della sessione è quello del regime (manutenzione del sabato "
                            "02:00-04:00)",
                    "fonte": FONTI["cripto_primo_giorno"], "festivo": False}


def voci(gruppo: str) -> dict[str, dict]:
    """Giorni speciali del gruppo con intervalli, nota e fonte."""
    out: dict[str, dict] = {}

    def metti(giorno: dt.date, chiusura: str | None, nota: str, fonte: str, festivo: bool) -> None:
        if not (INIZIO[gruppo] <= giorno <= FINE_SIGILLATA) or giorno.weekday() >= 5:      # le regole valgono per il sigillato
            return
        out[str(giorno)] = {"intervalli": [] if chiusura is None else intervallo(giorno, chiusura), "nota": nota,
                            "fonte": FONTI[fonte], "festivo": festivo}

    for anno in range(2017, 2026):
        for giorno, nome in chiusure(anno):
            eccezione = None
            if nome == "Venerdì santo" and anno in (2021, 2023):
                eccezione = {"equity": "08:15", "tassi": "10:15", "valute": "10:15",
                             "cripto": "08:15" if anno == 2021 else "10:15"}.get(gruppo)
            if eccezione:
                fonte = (f"venerdi_santo_{anno}" if gruppo in ("equity", "tassi") or (gruppo == "valute" and anno == 2021)
                         else "solo_dato")
                metti(giorno, eccezione, f"{nome} {anno}: sessione ridotta (rapporto sull'occupazione)", fonte, True)
            else:
                metti(giorno, None, f"{nome}: chiuso", "chiusura", True)
        for giorno, nome in festivi_con_sosta(anno):
            if anno <= 2021:
                metti(giorno, "12:00", f"{nome}: sosta alle 12:00 CT", "halt_12_2017_2021", True)
            elif giorno == dt.date(2025, 7, 4):
                metti(giorno, "12:00", f"{nome}: sosta alle 12:00 CT per tutti i gruppi", "indipendenza_2025", True)
            else:
                ora = {"metalli": "13:30", "energia": "13:30", "equity": "12:00", "tassi": "12:00"}.get(gruppo)
                fonte = "ringraziamento_2024" if (nome == "Thanksgiving" and anno == 2024) else "halt_2022"
                if ora:
                    metti(giorno, ora, f"{nome}: sosta alle {ora} CT", fonte, True)
            if nome == "Thanksgiving":
                venerdi = giorno + dt.timedelta(days=1)
                if anno == 2024:
                    ora = {"metalli": "13:45", "energia": "13:45", "valute": "13:45", "cripto": "13:45",
                           "equity": "12:15", "tassi": "12:15"}[gruppo]
                    metti(venerdi, ora, f"venerdì dopo il Ringraziamento: chiusura alle {ora} CT",
                          "venerdi_ringraziamento_2024", False)
                elif gruppo == "cripto":
                    # 2019-2023: il venerdì è anche la scadenza del future di novembre, che smette alle 10:00 CT; la voce
                    # porta la chiusura della borsa (decisione di Dennis del 12/10/2026 sera, NOTA_SCADENZE_CRIPTO)
                    ora, fonte = {2019: ("12:15", "ringraziamento_cripto_2019"),
                                  2020: ("12:15", "ringraziamento_cripto_2020"),
                                  2021: ("12:15", "ringraziamento_cripto_2021"),
                                  2022: ("12:45", "ringraziamento_cripto_2022"),
                                  2023: ("12:45", "ringraziamento_cripto_2023")}.get(anno, ("12:15", "venerdi_ringraziamento"))
                    nota = f"venerdì dopo il Ringraziamento: chiusura alle {ora} CT"
                    if 2019 <= anno <= 2023:
                        nota += "; è anche la scadenza del future di novembre (10:00 CT): il buco dopo è della scadenza"
                    metti(venerdi, ora, nota, fonte, False)
                else:
                    ora = "12:45" if gruppo in ("metalli", "energia") else "12:15"
                    metti(venerdi, ora, f"venerdì dopo il Ringraziamento: chiusura alle {ora} CT",
                          "venerdi_ringraziamento", False)
        vigilia = dt.date(anno, 12, 24)
        if vigilia.weekday() < 5 and vigilia != osservato(dt.date(anno, 12, 25)):
            if gruppo == "cripto":
                ora, fonte = ({2018: ("12:15", "solo_dato"), 2019: ("12:15", "solo_dato"),
                               2020: ("12:15", "vigilia_natale_cripto_2020"),
                               2024: ("12:45", "solo_dato")}).get(anno, (None, None))
                nota = f"vigilia di Natale: chiusura alle {ora} CT"
                if anno == 2020:   # il 25/12 è chiuso: la scadenza del future di dicembre passa al giovedì 24
                    nota += "; è anche la scadenza del future di dicembre (10:00 CT): il buco dopo è della scadenza"
                if ora:
                    metti(vigilia, ora, nota, fonte, False)
            else:
                ora = "12:45" if gruppo in ("metalli", "energia") or (gruppo == "valute" and anno >= 2024) else "12:15"
                metti(vigilia, ora, f"vigilia di Natale: chiusura alle {ora} CT", "vigilia_natale", False)
        tre_luglio = dt.date(anno, 7, 3)
        if tre_luglio.weekday() < 5 and tre_luglio != osservato(dt.date(anno, 7, 4)):
            if gruppo == "equity" or (gruppo == "cripto" and anno in (2018, 2019)):
                metti(tre_luglio, "12:15", "vigilia dell'Indipendenza: chiusura alle 12:15 CT",
                      "vigilia_indipendenza" if gruppo == "equity" else "solo_dato", False)
        # 31/12/2021, cripto: sessione regolare (fonte fine_anno_cripto_2021), nessuna voce; il continuo smette alle
        # 10:00 CT perché è la scadenza del future di dicembre (NOTA_SCADENZE_CRIPTO)
    if gruppo == "equity":
        metti(dt.date(2018, 12, 5), "08:30", "lutto nazionale per George H. W. Bush", "lutto_bush_2018", True)
        metti(dt.date(2025, 1, 9), "08:30", "lutto nazionale per Jimmy Carter", "lutto_carter_2025", True)
    if gruppo == "tassi":
        metti(dt.date(2018, 12, 5), None, "lutto nazionale per George H. W. Bush: tassi chiusi", "lutto_bush_2018", True)
        metti(dt.date(2025, 1, 9), "12:15", "lutto nazionale per Jimmy Carter", "lutto_carter_2025", True)
    for giorno, gruppi, chiusura, nota, fonte, festivo in VOCI_NUOVE:
        if gruppo in gruppi:
            if str(giorno) in out:
                raise ValueError(f"{gruppo}, {giorno}: voce nuova su un giorno che ha già una voce")
            out[str(giorno)] = {"intervalli": [] if chiusura is None else intervallo(giorno, chiusura), "nota": nota,
                                "fonte": FONTI[fonte], "festivo": festivo}
    if gruppo == "cripto":
        giorno, voce = voce_primo_giorno_cripto()
        if str(giorno) in out:
            raise ValueError(f"{gruppo}, {giorno}: voce del primo giorno su un giorno che ha già una voce")
        out[str(giorno)] = voce
    return dict(sorted(out.items()))


ORDINE_CHIAVI_REGIME = ("dal", "tipo", "cambio_data", "pause_giornaliere", "manutenzioni", "fonte", "nota")

DESCRIZIONE_REGIMI = (" Regime continuo (gruppo cripto, chiave «regimi»): dal suo «dal» in poi i future trattano 7 giorni su 7 "
                      "con pause giornaliere e una manutenzione settimanale; l'etichetta di sessione è il primo giorno "
                      "lavorativo dopo il cambio di data, e la sessione del lunedì comprende il fine settimana. Gli "
                      "orari sono quelli delle fonti citate nel regime.")


def regime_continuo(dal: str, cambio_data: str, pause_giornaliere: list[dict], manutenzioni: list[dict], fonte: str,
                    nota: str | None = None) -> dict:
    """Un regime di negoziazione continua nella forma che legge ``pipeline/comune/calendario.py``.

    ``dal`` «AAAA-MM-GG HH:MM» (ora locale, uguale al cambio di data), ``cambio_data`` «HH:MM» (tutti gli orari a
    larghezza fissa, due cifre per campo), ``pause_giornaliere``
    ``[{"giorni": [0, ...], "inizio": "HH:MM", "fine": "HH:MM"}]``, ``manutenzioni``
    ``[{"giorno_settimana": 5, "inizio": "HH:MM", "fine": "HH:MM"}]``, ``fonte`` testo. Nessun orario ha un valore di
    ripiego: si passano tutti, dalle fonti.
    """
    regime = {"dal": dal, "tipo": "continuo", "cambio_data": cambio_data, "pause_giornaliere": pause_giornaliere,
              "manutenzioni": manutenzioni, "fonte": fonte}
    if nota is not None:
        regime["nota"] = nota
    return regime


# Regime di negoziazione continua del gruppo cripto, dal lancio del 29/05/2026 alle 16:00 CT (fonti: «cripto_24_7_regime»).
# Gli orari sono locali di Chicago, a larghezza fissa. Pausa giornaliera 16:00-16:02 da lunedì a venerdì (chiusura 16:00-16:01,
# preapertura 16:01-16:01:30, no-cancel fino alle 16:02, apertura 16:02): è anche il cambio di data di negoziazione, quindi
# ``cambio_data`` è 16:00. Manutenzione del sabato 02:00-04:00 (chiusura 02:00-03:45, preapertura 03:45-04:00, apertura 04:00).
# Il primo giorno la pausa fu di 30 minuti (16:00-16:30): non si dice qui ma nella voce speciale del 01/06/2026.
REGIMI_CRIPTO = [
    regime_continuo(
        dal="2026-05-29 16:00", cambio_data="16:00",
        pause_giornaliere=[{"giorni": [0, 1, 2, 3, 4], "inizio": "16:00", "fine": "16:02"}],
        manutenzioni=[{"giorno_settimana": 5, "inizio": "02:00", "fine": "04:00"}],
        fonte=FONTI["cripto_24_7_regime"],
        nota="Le contrattazioni del fine settimana e dei festivi portano la data del giorno lavorativo dopo (NOTA B5 b). I "
             "festivi dopo il «dal» (19/06, 03/07, 07/09/2026) sono dichiarati con una voce senza intervalli; la manutenzione "
             "estesa del primo giorno (16:00-16:30 del 29/05/2026) è la voce speciale del 01/06/2026."),
]


def _caricatore() -> tuple[ModuleType, ModuleType]:
    """I moduli del caricatore del calendario e della config (importati qui: l'uscita di sempre non ne ha bisogno)."""
    radice = str(Path(__file__).resolve().parents[3])
    if radice not in sys.path:
        sys.path.insert(0, radice)
    from pipeline.comune import calendario as K
    from pipeline.comune import config as C
    return K, C


def controlla_regimi(regimi: object) -> list[dict]:
    """Elenco di regimi nell'ordine canonico delle chiavi, solo se il caricatore del calendario lo legge (ValueError se no)."""
    K, C = _caricatore()
    if not isinstance(regimi, list) or not regimi:
        raise ValueError("i regimi devono essere un elenco non vuoto di oggetti")
    try:
        for i, r in enumerate(regimi):
            K.Regime.da_config(r, f"regimi[{i}]")
    except C.ConfigError as e:
        raise ValueError(str(e)) from e
    return [{k: r[k] for k in ORDINE_CHIAVI_REGIME if k in r} for r in regimi]


def con_regimi(gruppo: dict, regimi: list[dict]) -> dict:
    """Copia del gruppo con il blocco ``regimi`` subito dopo ``pause_programmate``; le altre chiavi restano al loro posto.

    ValueError se il gruppo non ha ``pause_programmate`` (la chiave d'ancoraggio: senza, il blocco non avrebbe un posto e
    sparirebbe in silenzio dall'uscita) o se ha già una chiave ``regimi`` (non si sovrascrive)."""
    if "pause_programmate" not in gruppo:
        raise ValueError("gruppo senza la chiave d'ancoraggio «pause_programmate»: il blocco «regimi» non ha dove entrare")
    if "regimi" in gruppo:
        raise ValueError("il gruppo ha già una chiave «regimi»: non si sovrascrive")
    out = {}
    for chiave, valore in gruppo.items():
        out[chiave] = valore
        if chiave == "pause_programmate":
            out["regimi"] = regimi
    return out


def controlla_calendario(cal: dict, gruppi: tuple[str, ...]) -> None:
    """Rilegge il calendario come lo leggerebbe la pipeline (dal testo JSON) per i gruppi indicati e ne costruisce la
    griglia su tutta la copertura dichiarata: un festivo dimenticato o una voce che fa sovrapporre due sessioni si
    fermano qui («minuti aperti sovrapposti»), non solo nei test. ValueError se non torna."""
    K, C = _caricatore()
    nodo = C.Nodo(json.loads(json.dumps(cal, ensure_ascii=False)), "cme.json")
    try:
        for g in gruppi:
            k = K.Calendario.da_config(nodo, g)
            for da, a in k.copertura:
                k.griglia(da, a)
    except C.ConfigError as e:
        raise ValueError(str(e)) from e


def scrivi_atomico(percorso: Path, testo: str) -> None:
    """Scrive ``testo`` in UTF-8 in ``percorso`` in modo atomico: file temporaneo nella stessa cartella, fsync, rename.

    Se qualcosa va storto il file di destinazione resta com'era (o non nasce) e il temporaneo sparisce. La cartella di
    destinazione deve esistere (non si crea in silenzio); i permessi sono quelli del file che si sostituisce, 0644 se
    nuovo. OSError se non si può scrivere."""
    cartella = percorso.parent
    fd, tmp = tempfile.mkstemp(dir=cartella, prefix=f".{percorso.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(testo.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, stat.S_IMODE(percorso.stat().st_mode) if percorso.exists() else 0o644)
        os.replace(tmp, percorso)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def costruisci() -> dict:
    """Il calendario completo (dizionario del cme.json), controllato col caricatore reale: ValueError se non torna."""
    cal = {
        "descrizione": "Calendario di sessione CME Globex per gruppo di prodotti, 2017-2026 (decisioni D5 e 3 di Dennis). "
                       "Etichetta di sessione = data di negoziazione = (ora locale di Chicago + (24h - apertura)).data(), "
                       "calcolata sull'orologio locale. Orari regolari: dalle 17:00 del giorno prima (la domenica per il "
                       "lunedì) alle 16:00, pausa 16:00-17:00. Nelle sessioni speciali (festivi e chiusure anticipate) "
                       "non si riempie nessun buco (decisione 2). Gli avvisi CME ufficiali non sono scaricabili in modo "
                       "automatico (403, condizioni d'uso CME): ogni voce cita fonti secondarie e il dato; le voci «SOLO "
                       "DATO» sono da confermare. «festivo» = giorno festivo della borsa (chiusura o sosta festiva): "
                       "non è un giorno lavorativo per le scadenze (first notice day, roll del contratto negoziato); "
                       "le chiusure anticipate (venerdì del Ringraziamento, vigilie) sono giorni lavorativi. Dal 27/09/2025 "
                       "al 16/10/2026 (periodo di conferma, copertura fino al 17/10/2026) le voci sono solo orari "
                       "pubblicati, con la fonte e il giorno di consultazione (18/10/2026): nessuna voce «solo dato». "
                       "Columbus Day e Veterans Day non hanno orari speciali (nessuna voce). Le interruzioni NON "
                       "programmate della borsa (per esempio il guasto del 27-28/11/2025) non sono nel calendario: stanno "
                       "in docs/pipeline_pulita/conferma/interruzioni_dichiarate.json. Generato da "
                       "docs/pipeline_pulita/calendario/genera_cme.py." + DESCRIZIONE_REGIMI,
        "fuso": "America/Chicago", "apertura": "17:00", "chiusura": "16:00", "giorni_di_negoziazione": [0, 1, 2, 3, 4],
        "fonti": FONTI,
        "gruppi": {},
    }
    for g in GRUPPI:
        pause = []
        if g == "equity":
            pause.append({"dal": "2017-01-01", "al": "2021-06-25", "inizio": "15:15", "fine": "15:30",
                          "fonte": "osservato sul dato ES e NQ (ALLEGATO_FASE0 §1.3, ERRATA_CORSA_DEFINITIVA §2): fascia "
                                   "15:15-15:29 CT vuota nei giorni feriali fino al 25/06/2021, piena dal 28/06/2021. "
                                   "Condizione 4 di Dennis: resta un buco dichiarato, mai barre inventate"})
        completi = g not in ("valute", "cripto")
        nota_festivi = ("ogni festivo della borsa ha una voce (chiusura o sosta festiva)" if completi
                        else "dal 2022 i festivi con sessione intera (valute e cripto) non hanno voce: l'elenco dei festivi "
                             "non è completo e non serve per le scadenze")
        if g == "cripto":
            nota_festivi += ("; dal 29/05/2026 (regime continuo) l'elenco è completo: i festivi 19/06, 03/07 e 07/09/2026 "
                             "hanno una voce senza intervalli e il giorno lavorativo vale da lì")
        cal["gruppi"][g] = {"copertura": [{"da": str(INIZIO[g]), "a": str(FINE),
                                           "nota": "tutto lo storico Databento, dati di conferma compresi"}],
                            "speciali": voci(g), "pause_programmate": pause, "festivi_completi": completi,
                            "nota_festivi": nota_festivi}
        if g == "cripto":
            cal["gruppi"][g]["nota_scadenze"] = NOTA_SCADENZE_CRIPTO
            cal["gruppi"][g] = con_regimi(cal["gruppi"][g], controlla_regimi(REGIMI_CRIPTO))
    controlla_calendario(cal, GRUPPI)
    return cal


def main(argv: list[str] | None = None) -> int:
    """Scrive il calendario completo su stdout, o in ``--out PERCORSO`` in modo atomico. Ogni errore (un gruppo che il
    caricatore non rilegge, una scrittura che fallisce) esce con codice 2 senza scrivere niente."""
    ap = argparse.ArgumentParser(description="Genera pipeline/config/calendario/cme.json (su stdout, o in --out).")
    ap.add_argument("--out", type=Path, default=None, metavar="PERCORSO",
                    help="scrive qui il calendario (atomico: se il generatore si ferma il file resta com'era); "
                         "senza, l'uscita va su stdout")
    args = ap.parse_args(argv)
    try:
        cal = costruisci()
    except ValueError as e:
        ap.error(f"il calendario non si rilegge col caricatore: {e}")
    testo = json.dumps(cal, indent=1, ensure_ascii=False) + "\n"
    if args.out is None:
        sys.stdout.write(testo)
        return 0
    try:
        scrivi_atomico(args.out, testo)
    except OSError as e:
        ap.error(f"{args.out}: scrittura non riuscita ({e}); il file di destinazione è rimasto com'era")
    return 0


if __name__ == "__main__":
    sys.exit(main())
