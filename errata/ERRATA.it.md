# Errata dello studio

> Versione italiana. La versione inglese è `ERRATA.md`, con la stessa numerazione e lo stesso contenuto.

## A che cosa servono

Questo file elenca gli errori fatti durante lo studio: che cosa era sbagliato, chi l'ha trovato, quali numeri ha
toccato, come è stato corretto e che cosa se ne è imparato. Si pubblicano di proposito. Alcuni hanno cambiato numeri
che erano già stati scritti; molti non hanno cambiato nessun esito ma hanno prodotto una regola di lavoro, e quelle
regole sono la parte più riusabile del progetto.

## Come sono numerate

- Le voci 1-85 hanno **la stessa numerazione dell'elenco privato** (`pipeline_pulita/docs/pipeline_pulita/ERRATA.md`,
  85 voci al 25/11/2026). L'elenco privato è cominciato l'11/10/2026 con la pipeline pulita; gli errori precedenti
  stanno nei documenti delle campagne di allora (vedi «Prima dell'elenco»).
- Le voci 82, 83 e 84 (24/11/2026) sono state scritte prima solo in questo elenco pubblico; il 25/11/2026 sono state
  aggiunte all'elenco privato con gli stessi numeri. La riga finale di ognuna («esiste solo nell'elenco pubblico:
  l'elenco privato si ferma alla 81») era vera il giorno in cui è stata scritta e resta com'è, per la regola append-only.
- La voce 85 riguarda il Progetto 2, il lavoro dell'autore dopo la chiusura di questo studio, e non cambia nessun numero
  stampato nel rapporto: qui ha tre righe; il testo completo sta nell'elenco privato. La voce 83 ha in fondo due aggiunte
  datate (25/11/2026), che lasciano invariato il testo sopra.
- La voce 86 (26/11/2026, estensione dello studio, versione 1.3.0) non cambia nessun numero pubblicato; l'elenco
  privato ha una voce 86 con lo stesso contenuto e i nomi dei file interni.
- La voce 87 (27/11/2026, tre scostamenti dichiarati dell'ultima campagna, versione 1.3.1) non cambia nessun numero
  pubblicato; l'elenco privato ha una voce 87 con lo stesso contenuto e i nomi dei file interni.
- La voce 88 (27/11/2026, chiusura totale, versione 2.0.0) non cambia nessun numero pubblicato; è stata scritta prima
  in questo elenco pubblico, e l'elenco privato ha la stessa voce (aggiunta la stessa sera).
- La voce 89 (27/11/2026, le 52 righe del controllo costi in `phase1_lstm/`, versione 2.1.0) non cambia nessun numero
  pubblicato; l'elenco privato ha una voce 89 con lo stesso contenuto e i nomi dei file interni.
- La voce 90 (06/12/2026, scostamenti dichiarati della fase 1 dell'estensione ad alta frequenza, versione 2.2.0) non
  cambia nessun numero pubblicato; l'elenco privato ha una voce 90 con lo stesso contenuto e i nomi dei file interni.
- La voce 91 (09/12/2026, controlli contro la distribuzione nulla, versione 2.2.1, uscita con la 2.3.0) non cambia nessun numero
  pubblicato; l'elenco privato ha una voce 91 con lo stesso contenuto e i nomi dei file interni.
- Le voci 92-94 (24/12/2026, prove di dicembre, versione 2.3.0) non cambiano nessun numero
  pubblicato; le voci 95-99 (25/12/2026, stessa versione) correggono conteggi, una frase e un verdetto delle versioni
  pubblicate; le voci 100-102 (25/12/2026, stessa versione) precisano tre affermazioni e non cambiano numeri. Sono scritte
  solo in questo elenco.
- Nelle voci, «pubblicato» vuol dire caricato nel repository dello studio, allora privato: niente era stato reso
  pubblico.
- Due rami di lavoro paralleli hanno usato lo stesso numero 44: nell'elenco unito il calendario FOMC si chiama
  **44-FI**. Le voci 43 e 44 descrivono lo stesso difetto (lo zigzag), scritto una volta su ciascun ramo; il numero di
  riferimento è il 44. C'è anche una **nota senza numero** (convenzione del DMI/ADX), riportata dopo la 44-FI.
- Il numero 70 è stato usato da un ramo e saltato da un altro (vedi voce 71): da 1 a 102 non ci sono buchi né
  doppioni.
- In coda c'è il **registro degli errori degli agenti** (dal 16/09/2026), unito all'elenco privato il 21/11/2026:
  qui ne riporto i conteggi.

## Regola append-only

Un errore trovato dopo un commit si corregge con un commit separato e una voce nuova. Le voci **non si cancellano e non
si riscrivono**: una correzione di una voce è una voce nuova che cita la vecchia (per esempio la 60 corregge una frase
della 59, la 62 corregge l'ora della 61). I documenti sigillati citati dalle voci non si correggono: vale la voce.

## Che cosa è stato tolto

I file citati stanno nell'**archivio privato** del progetto; i percorsi sono scritti relativi alla cartella che
contiene i repository (per esempio `pipeline_pulita/research/...`, `quadro_ricerca/...`). Rispetto all'elenco privato
qui mancano: prezzi, quote e volumi letti da Databento o da IBKR (le barre sono descritte senza i numeri), gli
importi pagati per i dati, la maggior parte degli hash di commit e di file, i nomi di autori di articoli. Le voci molto
tecniche sono riassunte senza cambiarne il senso; i numeri che restano sono quelli scritti nell'elenco privato, senza
aggiunte.

Ruoli citati: **sessione** (la sessione principale di Claude che lavora; nelle voci più vecchie scrive in prima
persona; dal 25/10 la chiamo anche «supervisore»), **proposer** (scrive e sigilla i piani), **executor** (esegue le
corse), **validator** (ricalcola e dà il verdetto), **revisore critico**, **agente-archivio** (registro e documenti).
L'unica persona citata è l'autore, Dennis Gallicchio («Dennis»), che prende le decisioni.

## Dove leggere il resto

Il rapporto di ricerca, `report/RAPPORTO_DI_RICERCA.md`: la **sezione 7.3** (errori trovati da un altro agente), la
**sezione 9** (il caso dell'uso del futuro del 31/08/2026) e la **sezione 10** (minacce alla validità).

---

## Prima dell'elenco: l'errore del 31/08/2026 sul prezzo d'ingresso

Questo errore viene prima dell'elenco numerato, ma è quello che ha cambiato di più il progetto. Lo racconto per intero;
i numeri sono quelli della sezione 9 del rapporto, ricavati dal dossier privato
`pipeline_pulita/docs/DOSSIER_LOOKAHEAD_E_LABEL_20260831.md`.

- **Che cosa era sbagliato.** Il simulatore storico della catena LSTM (il primo sistema, sull'oro e sul bitcoin)
  sceglieva la barra d'ingresso guardando la sua **chiusura** e poi comprava al **prezzo d'apertura** della stessa
  barra. In una barra di un minuto l'apertura precede la chiusura di 59 secondi: il sistema pagava un prezzo deciso da
  un'informazione che, nel momento in cui avrebbe dovuto pagarlo, non esisteva ancora. Non era un caso limite: accadeva
  su ogni operazione.
- **Quanto valeva.** Sui 13 mesi del certificato, rigiocati al bit: con l'uso del futuro +24,06 % e 11 mesi positivi su
  13; con l'ingresso immediato, come faceva il sistema dal vivo, −13,16 % (6 su 13); con l'ingresso causale alla barra
  dopo la conferma −21,84 % (4 su 13); con un ordine limite alla soglia, causale ed eseguibile, −14,22 % (5 su 13). Il
  vantaggio d'esecuzione valeva circa 0,020 % per operazione contro un margine netto di 0,010 %: il doppio dell'intero
  guadagno. Su 36 combinazioni di uscita la migliore variante causale restava −14,22 %. Una verifica avversaria
  successiva l'ha rimisurato a +0,01998 % per operazione su 2 095 operazioni contro un margine di +0,01148 %, cioè 1,74
  volte il margine intero. Dopo il ricalcolo con i costi ufficiali del 09/10 il totale con l'uso del futuro diventava
  +19,27 % e la variante con ordine limite −19,0 %. I guadagni pubblicati internamente prima del ritiro, da +34,4 % a
  +88,8 % secondo l'asset, sono stati tutti ritirati.
- **Chi l'ha trovato.** È emerso cercando perché il sistema dal vivo, che le barre future non le ha, entrava a prezzi
  diversi dal simulatore. Le fonti conservate descrivono il difetto e la sua misura; il percorso preciso della scoperta
  è descritto solo in parte (rapporto, 9.3). Nessuno dei controlli esistenti l'aveva visto: il controllo di parità fra
  vivo e simulatore confrontava solo minuto e lato, mai prezzi e guadagno, e passava 197 volte su 197 mentre gli
  ingressi differivano di 1,3-2,5 punti; il «punto fisso» (due strade, lo stesso numero) passava perché l'uso del futuro
  stava in tutte e due le strade, e aveva dato esito positivo per settimane; i test di causalità coprivano i filtri dei
  segnali, non la barra d'ingresso.
- **Effetto sui numeri.** I certificati dei due asset della catena sono stati ritirati e marcati, non cancellati. La
  verifica avversaria dell'08/09 ha dichiarato non validi i certificati di produzione dell'oro e del bitcoin: solo 2 dei
  18 spazi di risultati si potevano ricostruire come prova causale, ed erano entrambi negativi; i numeri ritirati erano
  circa venti e non quattro, e quattro verdetti precedenti si rovesciavano. Un verdetto precedente («servono le etichette
  del maestro») era a sua volta un guadagno calcolato con l'uso del futuro.
- **Correzione.** Catena LSTM spenta con un interruttore di configurazione, non cancellata. Quattro cancelli d'integrità
  davanti a ogni conto: modalità d'ingresso dichiarata, impronta delle etichette, dimensionamento dichiarato uguale a
  quello effettivo, nessuna operazione con ingresso non successivo al segnale. Il sistema a tre ruoli (proposer,
  executor, validator) è nato dieci giorni dopo.
- **Lezione.** Un replay opera come il sistema dal vivo, prezzi compresi: se la decisione nasce dalla chiusura della
  barra `j`, il primo prezzo ammesso è la chiusura di `j` o l'apertura di `j+1`; un controllo di parità senza prezzi e
  guadagno non è un controllo di parità, e un punto fisso prova la riproducibilità, non la causalità.

Gli errori sui costi del 29/09-09/10/2026 (nozionale dell'oro calcolato col prezzo di un ETF, tariffa dei micro
applicata a tutti) sono raccontati nell'archivio privato (`quadro_ricerca/docs/CAUSA_ERRORE_COSTI.md`) e nel rapporto di ricerca
(sezione 5.3, `report/RAPPORTO_DI_RICERCA.md`); da lì è nata la regola dei costi letti da un solo file ufficiale.

---

## Voce 1 — 11/10/2026 · lettura della fonte dello step 1

- **Che cosa era sbagliato.** La prima corsa ufficiale (oro, novembre 2024) si è fermata leggendo i dati al minuto: il
  codice convertiva la colonna dei tempi con un alias di tipo testuale che la libreria (pyarrow 23) non accetta. Quel
  codice non era mai stato eseguito su un file vero prima del commit.
- **Chi l'ha trovato.** La corsa stessa, fermandosi; la sessione.
- **Effetto sui numeri.** Nessuno: la corsa fallita non ha scritto file.
- **Correzione.** Tipo esplicito; due test che passano dalla stessa funzione su un file sintetico.
- **Lezione.** Ogni step si prova prima con `--prova` su un'uscita separata; le uscite ufficiali si scrivono solo dopo
  il commit, con l'albero pulito.

## Voce 2 — 11/10/2026 · salti oltre soglia spiegati

- **Che cosa era sbagliato.** Non un difetto del codice: il controllo dei salti (20 volte la media dei true range delle
  60 barre precedenti) ha fermato lo step su tre barre (una riapertura settimanale dell'oro, l'uscita del rapporto
  sull'occupazione USA e quella del CPI su ES).
- **Chi l'ha trovato.** Il controllo automatico dei salti; la sessione ha verificato barra per barra.
- **Effetto sui numeri.** Nessuno: sono barre vere e restano.
- **Correzione.** Le tre barre entrano, ognuna con la sua spiegazione, negli elenchi sigillati delle eccezioni. La
  regola del controllo non cambia.
- **Lezione.** Un salto si spiega con un evento o una riapertura, e la spiegazione si sigilla; come trattare le
  riaperture e le uscite macro in serie lo decide Dennis prima della corsa completa.

## Voce 3 — 11/10/2026 · strumento di verifica

- **Che cosa era sbagliato.** La verifica al bit si è fermata: convertiva le colonne di date direttamente in interi a
  64 bit, cosa che la libreria non fa. Il confronto al bit non era coperto da un test sulle colonne vere.
- **Chi l'ha trovato.** La verifica stessa, fermandosi; la sessione.
- **Effetto sui numeri.** Nessuno: la verifica legge e basta.
- **Correzione.** Conversione via interi a 32 bit; un test che passa ogni colonna delle tre uscite dal confronto al bit
  (anche +0 contro −0); la verifica accetta una cartella scritta da un commit precedente.
- **Lezione.** Uno strumento di verifica si prova sulle colonne vere che dovrà confrontare.

## Voce 4 — 11/10/2026 · cambio di regola deciso da Dennis (non un errore)

- **Che cosa era sbagliato.** Niente: Dennis ha deciso che le mezze sessioni festive non si riempiono; si riempiono
  solo i buchi isolati sotto i 30 minuti dentro una sessione regolare.
- **Chi l'ha trovato.** Decisione di Dennis.
- **Effetto sui numeri.** Oro di novembre 2024: righe da 28 307 a 27 615; minuti riempiti da 875 (3,09 %) a 183
  (0,66 %); il 28/11 le barre riempite da 655 a 0.
- **Correzione.** Classe nuova `giorno_speciale` in cui nessun buco si riempie; le uscite scritte con la regola vecchia
  restano dove sono e si rifanno.
- **Lezione.** Una regola di riempimento si scrive con la sua lettura esatta («isolati» = fra due barre vere di una
  sessione regolare), così chi l'ha chiesta può correggerla.

## Voce 5 — 11/10/2026 · salti sui mercati incrociati

- **Che cosa era sbagliato.** Le prove dello step 1 su sette mercati (16/09-29/11/2024) si sono fermate su 25 salti,
  una barra fuori dai minuti aperti e due sessioni del bitcoin con sei ore senza barre. Tutti movimenti veri: comunicati
  FOMC, occupazione USA, CPI, uno shock comune senza evento, riaperture, una stampa di un contratto alla chiusura, la
  scadenza del future sul bitcoin. In più il messaggio del commit diceva «26» salti invece di 25.
- **Chi l'ha trovato.** Il controllo dei salti; la sessione ha verificato uno per uno e ha trovato il conto sbagliato
  nel messaggio.
- **Effetto sui numeri.** Nessuno: le barre restano; quella di bordo esce dalle righe ed è elencata nel manifesto.
- **Correzione.** Ogni salto entra con la spiegazione negli elenchi sigillati. Il messaggio di commit non si riscrive.
- **Lezione.** Sullo storico intero i salti da sigillare sarebbero dell'ordine di un migliaio: si sigillano uno per
  uno (decisione di Dennis), ma ogni voce si legge prima del sigillo.

## Voce 6 — 12/10/2026 · finestre piatte, step 2 a blocchi, festivi della borsa (non errori)

- **Che cosa era sbagliato.** Niente: tre cambi decisi da Dennis. Su una finestra di 14 righe piatte lo stocastico vale
  50 e il Williams %R −50; lo step 2 si calcola a blocchi di 12 mesi (tetto di memoria di 3 GB); ogni voce speciale del
  calendario dichiara se è festiva.
- **Chi l'ha trovato.** Decisioni di Dennis.
- **Effetto sui numeri.** Sulla prova dell'oro nessuna finestra piatta: valori invariati. A blocchi le 93 colonne sono
  identiche al bit; il picco di memoria scende da 391 a 269 MB. Con blocchi mensili 5 colonne su 68 differiscono al più
  di un'ulp di float32 (1,2·10⁻⁷ relativo), per l'arrotondamento delle somme mobili.
- **Correzione.** Colonne interessate portate a versione 2 nel catalogo.
- **Lezione.** Un ricalcolo a blocchi si confronta al bit col calcolo intero, e lo scarto residuo si dichiara con la sua
  causa.

## Voce 7 — 12/10/2026 · misura del volume dopo la riscrittura a blocchi

- **Che cosa era sbagliato.** La misura del volume chiamava ancora una funzione tolta dalla riscrittura a blocchi e si è
  fermata.
- **Chi l'ha trovato.** La misura stessa, fermandosi; la sessione.
- **Effetto sui numeri.** Nessuno: nessuna uscita scritta; ricalcolata, identica a quella di prima.
- **Correzione.** La misura usa le funzioni di lettura nuove.
- **Lezione.** Un test controlla che ogni nome usato fra moduli della pipeline esista: un nome tolto fa fallire i test,
  non la corsa.

## Voce 8 — 12/10/2026 · spiegazione sigillata di un salto del petrolio

- **Che cosa era sbagliato.** La spiegazione scritta a mano per un salto del petrolio del 07/10/2024 diceva che «il
  livello resta» nei dieci minuti dopo; era una lettura sbagliata del range: circa tre quarti del salto rientravano in
  tre minuti.
- **Chi l'ha trovato.** Il controllo «il livello tiene» dello strumento delle proposte di eccezione, provato dalla
  sessione.
- **Effetto sui numeri.** Nessuno: le eccezioni sono un elenco di istanti, il testo non entra nei calcoli; la barra
  resta (stesso minuto su altri quattro mercati).
- **Correzione.** Frase corretta con un campo `corretto`, configurazioni risigillate.
- **Lezione.** Una spiegazione scritta a mano si controlla con lo stesso strumento che si usa per proporle.

## Voce 9 — 12/10/2026 · conto sbagliato nel messaggio di un commit

- **Che cosa era sbagliato.** Il messaggio del commit dei sigilli 2024 divideva le 31 voci spiegate a mano in 24 + 1 +
  6; il conto giusto è 22 ai minuti dei comunicati, 1 al minuto prima del CPI, 1 la sera del falso annuncio SEC, 7
  movimenti di un solo mercato.
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno: sigilli e file giusti, sbagliato solo il testo del messaggio.
- **Correzione.** Nessuna sul messaggio, che resta com'è nella storia; vale questa voce.
- **Lezione.** I conti nei messaggi di commit si rifanno dai file, non a memoria.

## Voce 10 — 12/10/2026 · controllo 3 sulle uscite di prova ed esito del manifesto

- **Che cosa era sbagliato.** Due difetti dello step 3: il controllo 3 leggeva sempre il file di verifica dello step 2,
  che esiste solo per le uscite ufficiali, e si fermava sulle uscite di prova; e, se i controlli sul bersaglio piantato
  non passavano, lo step scriveva il manifesto con esito «passa» e solo dopo si fermava.
- **Chi l'ha trovato.** Il primo una misura di memoria che si è fermata; il secondo la sessione rileggendo il codice.
- **Effetto sui numeri.** Nessuno: le due corse ufficiali dello step 3 hanno tutti i controlli che passano.
- **Correzione.** Sulle uscite di prova il controllo 3 vale «non verificabile»; il manifesto scrive «fallito» quando i
  controlli non passano; test nuovo.
- **Lezione.** L'esito di un manifesto si scrive dopo i controlli, mai prima.

## Voce 11 — 12/10/2026 · ricevuta dell'acquisto delle quote al roll

- **Che cosa era sbagliato.** Lo script d'acquisto prendeva i campi della ricevuta dalla lista breve dei lavori del
  fornitore, che non li contiene: il manifesto aveva la ricevuta vuota e un costo totale di 0.
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno sui dati: 44 file, 168 370 righe, un contratto per file, controlli passati.
- **Correzione.** Ricevuta completata dal dettaglio di ogni lavoro; lo script legge il dettaglio. Nessun lavoro
  ripagato.
- **Lezione.** Una ricevuta si legge dalla fonte che la contiene davvero, e un costo pari a zero è un segnale d'errore.

## Voce 12 — 13/10/2026 · classe delle scadenze del bitcoin nelle proposte di eccezione

- **Che cosa era sbagliato.** La funzione che classifica le sessioni metteva in classe «scadenza nel continuo» anche
  sessioni fuori norma per il vuoto **iniziale**; due proposte (non sigillate) del 2022 e del 2018 avevano un testo che
  parlava solo del vuoto finale.
- **Chi l'ha trovato.** La sessione, dopo aver letto le 1 359 voci senza accorgersene la prima volta.
- **Effetto sui numeri.** Nessuno: nessun sigillo toccato, nessun'altra proposta di nessun mercato ha il caso.
- **Correzione.** La classe vale solo se il vuoto finale supera la soglia (60 minuti) e quello iniziale no; test nuovo.
- **Lezione.** Una regola di classificazione si prova anche sul caso che non deve spiegare.

## Voce 13 — 13/10/2026 · voci del calendario cripto falsate dalle scadenze

- **Che cosa era sbagliato.** Un rapporto parlava di **tre** voci del calendario cripto falsate dalle scadenze del
  future sul bitcoin; erano **sette** (cinque venerdì dopo il Ringraziamento, la vigilia di Natale 2020, il 31/12/2021).
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** I giorni corretti entrano fra le scadenze; il numero «84 giorni di scadenza» diventa «91 delle
  93 scadenze da gennaio 2018 a settembre 2025».
- **Correzione.** La regola decisa da Dennis per le tre applicata a tutte e sette, con fonte per voce; un giorno ha solo
  una fonte indiretta, da confermare.
- **Lezione.** Quando si corregge un difetto, si cercano tutti i casi dello stesso difetto, non solo quelli già citati.

## Voce 14 — 13/10/2026 · quote al roll come seconda fonte (non un errore)

- **Che cosa era sbagliato.** Niente: decisione di Dennis di usare le quote comprate ai roll come seconda fonte dello
  step 1, col contratto noto dal simbolo.
- **Chi l'ha trovato.** Decisione di Dennis.
- **Effetto sui numeri.** Oro, novembre 2024: righe dei giorni 26-28/11 con costo da 0 su 2 911 a 2 911 su 2 911;
  righe di novembre con costo da 24 694 a 27 605 su 27 615. Giro mediano nella finestra [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b].
- **Correzione.** Errore duro se una riga non sta in una finestra comprata o se la finestra è di un altro contratto.
- **Lezione.** Il contratto si prende dal simbolo quando c'è, e si riconosce dal prezzo solo dove manca.

## Voce 15 — 13/10/2026 · prova finale dei sigilli nel documento operativo

- **Che cosa era sbagliato.** Il documento operativo indicava come prova finale di rifare le proposte di eccezione su
  ogni anno: lo strumento avrebbe riscritto i file che le note dei sigilli citano per sha256. Mai eseguito.
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** La prova finale è la corsa dello step 1 sulla storia intera, che si ferma su ogni voce non sigillata.
- **Lezione.** Una prova non deve riscrivere i file che sta provando.

## Voce 16 — 13/10/2026 · finestra di un mercato nato dopo l'asset

- **Che cosa era sbagliato.** Lo step 2 cercava lo step 1 di ogni mercato incrociato nella finestra dell'asset; il
  bitcoin non può averlo dal 2017-01-01, perché il suo calendario comincia il 18/12/2017.
- **Chi l'ha trovato.** La sessione, prima di lanciare la storia intera.
- **Effetto sui numeri.** Nessuno: nessuna uscita ufficiale toccata.
- **Correzione.** Ogni mercato ha lo step 1 nella sua finestra; prima del suo primo giorno i suoi input sono NaN
  dichiarati; test nuovo.
- **Lezione.** Le prove su una finestra recente non vedono i mercati nati dopo l'inizio della storia.

## Voce 17 — 13/10/2026 · scala dei salti dipendente dall'inizio della finestra

- **Che cosa era sbagliato.** La scala dei salti era la differenza di una somma cumulata dall'inizio della finestra:
  l'arrotondamento cambiava con l'inizio, e un salto esattamente alla soglia poteva essere segnalato nella storia intera
  e non nelle proposte dell'anno (due barre del Treasury a 10 anni del 04/07/2019).
- **Chi l'ha trovato.** La corsa della storia intera, che si è fermata; le verifiche al bit non lo vedevano, perché a
  parità d'inizio il rilancio è identico.
- **Effetto sui numeri.** Cambia solo quali barre sono segnalate come salti, non i dati in uscita.
- **Correzione.** Ogni media è la somma delle sue 60 righe; test che fallisce sul calcolo vecchio; storia intera rifatta.
- **Lezione.** Un risultato non deve dipendere da dove comincia la finestra; un rilancio identico non lo prova.

## Voce 18 — 13/10/2026 · memoria delle verifiche sulla storia intera

- **Che cosa era sbagliato.** Le verifiche degli step 2 e 3 tenevano in memoria insieme i dati di tutti i mercati: sulla
  storia intera la verifica dello step 2 è arrivata a 2,7 GB, sotto il tetto di 3 GB.
- **Chi l'ha trovato.** La sessione, che l'ha fermata.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** Un mercato alla volta, confronto sul solo blocco che contiene il taglio; sulla prova tutto identico al
  bit, picco 0,44 GB e 0,42 GB.
- **Lezione.** La memoria si misura sulla storia intera, non solo sulla finestra di prova.

## Voce 19 — 14/10/2026 · verifica dello step 3 fermata dal tetto di memoria

- **Che cosa era sbagliato.** Dopo la voce 18 la verifica dello step 3 è stata uccisa dal tetto di 3 GB dopo 33 minuti:
  i tagli cadevano su ogni uscita dal contratto negoziato (44 sulla storia intera, una sulla prova) e i tagli tardivi
  tenevano in memoria troppi dati insieme.
- **Chi l'ha trovato.** Il limite di memoria; la sessione.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** Tagli sulla prima, centrale e ultima uscita; lo step 1 troncato si scrive su file e si rilegge a
  blocchi (picco 1,7 GB); sulla prova tutto identico al bit.
- **Lezione.** Il numero dei tagli di una verifica si legge sulla storia intera prima di lanciarla.

## Voce 20 — 14/10/2026 · fase B della delega V2: due difetti e una diagnostica

- **Che cosa era sbagliato.** I bersagli erano salvati in float32 e il confronto al bit col ricalcolo in float64 non
  poteva tornare; un bersaglio con 8 negativi in tutta la storia ha fermato il processo con una divisione per zero. Un
  terzo fatto non è un difetto: un bersaglio sul numero di pivot falliva il controllo negativo per la persistenza della
  volatilità, e la regola della delega lo ferma.
- **Chi l'ha trovato.** I controlli della corsa; la sessione.
- **Effetto sui numeri.** Nessuno pubblicato: la fase B si rifà per intero.
- **Correzione.** Bersagli in float64; un bersaglio con meno di 100 righe di una classe è degenere e si ferma da solo;
  una diagnostica col riferimento BASE (volatilità + orologio), fuori dal verdetto.
- **Lezione.** Il tipo dei dati salvati deve permettere il confronto che si vuole fare.

## Voce 21 — 14/10/2026 · due scelte del piano V2 corrette prima delle misure

- **Che cosa era sbagliato.** Nel piano il modello completo aveva i parametri migliori fra 16 scelti sulla validazione e
  il riferimento BASE i parametri del completo: la scelta avrebbe gonfiato il completo proprio dove si misura la
  differenza. In più una selezione unica dei bersagli su tutte le validazioni avrebbe usato il futuro del test; e il
  piano non fissava Holm, anni, giorni dei confronti.
- **Chi l'ha trovato.** La sessione, rileggendo il piano.
- **Effetto sui numeri.** Nessuno: quando le scelte sono state fissate non esisteva ancora nessuna misura delle fasi C-F.
- **Correzione.** Sweep dei 16 parametri anche per BASE; cancello per riselezione; Holm con m = 10; almeno 4 anni
  positivi su 6; confronti su tutti i giorni.
- **Lezione.** Il riferimento di un confronto riceve la stessa cura di scelta del modello che si confronta.

## Voce 22 — 14/10/2026 · il controllo dei costi falliva e una fase è girata senza rieseguirlo

- **Che cosa era sbagliato.** Il controllo automatico dei costi falliva dal commit del codice V2 (un moltiplicatore con
  un valore predefinito numerico e tre costi scritti a mano in test sintetici), e la fase B, che usa i costi, è girata
  senza che la sessione lo rieseguisse.
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno: la fase B legge i costi per riga dal file ufficiale; le righe segnalate erano un
  moltiplicatore uguale a 1 e i dati dei test.
- **Correzione.** Raddoppio dei costi come flag; i test prendono il costo ufficiale dal lettore del file dei costi.
- **Lezione.** Il controllo dei costi gira prima di ogni corsa che usa costi, e il suo esito va nel rapporto.

## Voce 23 — 14/10/2026 · data d'inizio scritta a memoria

- **Che cosa era sbagliato.** Un rapporto diceva che il «comprare e tenere» partiva dal 02/01/2020; la prima riga di
  test è del 01/01/2020 alle 23:00 UTC.
- **Chi l'ha trovato.** La sessione, tre minuti dopo.
- **Effetto sui numeri.** Solo il testo: il netto +0,661 non cambia.
- **Correzione.** Commit di correzione.
- **Lezione.** Le date di un rapporto si leggono dai dati, non si deducono.

## Voce 24 — 14/10/2026 · norma dell'ora senza le celle vuote

- **Che cosa era sbagliato.** La soglia di una sessione si calcolava solo per le celle (giorno, ora) che avevano righe
  di decisione in quella sessione: 4 righe su 3 000 restavano senza soglia, contro la definizione.
- **Chi l'ha trovato.** Il controllo c1 (definizione unica) della corsa.
- **Effetto sui numeri.** Solo su due bersagli, circa lo 0,1 % delle righe; nessuna misura delle fasi successive era
  stata fatta.
- **Correzione.** Soglia per ogni cella con valori nella finestra di 182 giorni; fase 2 rifatta.
- **Lezione.** Il calcolo in blocco si confronta con quello riga per riga.

## Voce 25 — 14/10/2026 · riferimento del controllo negativo

- **Che cosa era sbagliato.** Il controllo negativo confrontava il modello completo col solo orologio; con quel
  riferimento si fermano per costruzione i bersagli di volatilità (la volatilità persiste da una sessione all'altra).
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno: deciso prima di ogni misura delle fasi 3-4; nel rapporto ci sono entrambi i numeri.
- **Correzione.** Il controllo negativo confronta con BASE (orologio + ATR); il confronto col solo orologio resta come
  diagnostica.
- **Lezione.** Il riferimento di un controllo negativo è il «banale» dichiarato nel piano.

## Voce 26 — 14/10/2026 · bersaglio fermato e parametri dei dipendenti

- **Che cosa era sbagliato.** Un bersaglio a 60 minuti ha fallito il controllo negativo (+0,022 contro una banda di
  0,020); il piano faceva prendere a tre bersagli dipendenti i parametri dal suo sweep, che ora non c'era.
- **Chi l'ha trovato.** Il controllo negativo; decisione della sessione.
- **Effetto sui numeri.** Nessuno: deciso prima delle misure della fase 4.
- **Correzione.** I dipendenti prendono i parametri dalla stessa famiglia all'orizzonte ammesso più vicino; scritto nel
  codice con test.
- **Lezione.** Un piano dice che cosa succede ai dipendenti se la loro sorgente si ferma.

## Voce 27 — 14/10/2026 · una costante fermata dal controllo dei costi

- **Che cosa era sbagliato.** Una costante del criterio si chiamava `K_COSTO`; il controllo dei costi la legge come un
  costo scritto a mano e ha fermato il lancio. Nel commit il suo esito non aveva bloccato perché era letto da una pipe.
- **Chi l'ha trovato.** Il controllo dei costi.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** Costante rinominata `K_GIRI`.
- **Lezione.** L'esito di un controllo bloccante non si legge attraverso una pipe che ne perde il codice d'uscita.

## Voce 28 — 14/10/2026 · il runner elencava due bersagli fermati

- **Che cosa era sbagliato.** Lo script della fase 3 passava alla valutazione anche due bersagli fermati; l'errore sul
  file mancante è arrivato prima di tre bersagli validi, rimasti senza valutazione.
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno: i tre bersagli valutati subito a parte, stesso codice e stesse uscite.
- **Correzione.** Lista del runner ridotta ai bersagli ammessi.
- **Lezione.** Un runner ferma i passi dopo se un passo prima fallisce, o elenca solo ciò che esiste.

## Voce 29 — 14/10/2026 · script riscritto mentre girava

- **Che cosa era sbagliato.** La sessione ha riscritto in loco lo script di una corsa mentre girava; bash legge lo
  script a pezzi e si è fermato con un errore di sintassi prima dell'ultima riga.
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno: i quattro processi erano già finiti con codice 0 e i dodici file sono integri.
- **Correzione.** Le modifiche ai runner si fanno a corsa ferma.
- **Lezione.** Uno script in esecuzione non si modifica.

## Voce 30 — 15/10/2026 · valutazione uccisa dal limite di memoria

- **Che cosa era sbagliato.** Una differenza fra modelli costruiva la lista dei 1 000 vettori di pesi del bootstrap
  (circa 4,3 GB) invece di usarne uno alla volta.
- **Chi l'ha trovato.** Il limite di 3 GB; la sessione.
- **Effetto sui numeri.** Nessuno: nessun numero prodotto.
- **Correzione.** Le differenze si calcolano col generatore; valutazione rilanciata.
- **Lezione.** Un bootstrap si scorre, non si tiene in memoria.

## Voce 31 — 15/10/2026 · modelli lineari senza imputazione

- **Che cosa era sbagliato.** I modelli lineari rifiutano i NaN, presenti in alcune colonne di volatilità; i test
  sintetici non ne avevano.
- **Chi l'ha trovato.** La corsa, fermandosi alla prima riselezione.
- **Effetto sui numeri.** Nessuno: nessun numero prodotto.
- **Correzione.** Imputazione con la mediana, adattata sulle sole righe d'addestramento.
- **Lezione.** I dati sintetici dei test devono contenere i NaN che i dati veri hanno.

## Voce 32 — 15/10/2026 · selezione fra righe senza finestra agli orizzonti lunghi

- **Che cosa era sbagliato.** La selezione «k segnali al giorno» ordinava tutte le righe, comprese quelle la cui
  finestra di h minuti non esiste (il 9 % a 120 minuti, il 18 % a 240, il 36 % a 480): i segnali al giorno erano
  gonfiati e il range mediano calcolato su un sottoinsieme (a 480 minuti 515 segnali validi su circa 1 780 scelti).
- **Chi l'ha trovato.** La sessione, leggendo una tabella che dava «1,0 segnali al giorno» con 515 righe.
- **Effetto sui numeri.** Tabelle di selettività a 120/240/480 ricalcolate (le prime conservate a parte); una corsa
  appena partita fermata e rilanciata. I modelli non cambiano.
- **Correzione.** Selezione e soglie solo fra le righe con finestra valida.
- **Lezione.** Una selezione si fa solo fra le righe su cui l'esito esiste.

## Voce 33 — 15/10/2026 · conteggio delle primitive e seme della logistica

- **Che cosa era sbagliato.** Il piano diceva «24 primitive di candele» ma ne elencava 25; e la logistica elastic-net
  girava senza seme, con probabilità che cambiavano al quinto decimale fra due corse identiche.
- **Chi l'ha trovato.** Un test sintetico (25 nomi) e il test di ripetibilità al bit.
- **Effetto sui numeri.** Nessuna prova aggiunta o tolta; nella mappa nessuna conclusione dipende da differenze di
  quell'ordine, ma la ripetibilità al bit di un modello della mappa non è garantita.
- **Correzione.** Piano e test a 25; seme fisso nella logistica.
- **Lezione.** Ogni modello con una parte casuale ha un seme fisso, provato da un test al bit.

## Voce 34 — 16/10/2026 · cereali in centesimi contro moltiplicatore in dollari

- **Che cosa era sbagliato.** I prezzi dei cereali CBOT erano in centesimi per bushel, il moltiplicatore del contratto in
  dollari: nozionale, ATR in dollari e spread in tick risultavano 100 volte troppo grandi.
- **Chi l'ha trovato.** La sessione (l'elenco non dice come).
- **Effetto sui numeri.** Prima corsa del censimento sovrascritta, numeri mai pubblicati; dopo la correzione il giro del
  mais torna alla scala degli altri mercati [omesso: costo calcolato su quote del fornitore; ordine di grandezza nel rapporto, sezione 5b]
  e lo stop a 1 ATR il 9,1 % del capitale.
- **Correzione.** Scala dichiarata nel codice (÷ 100 per mais, soia, grano); censimento rilanciato.
- **Lezione.** Unità del prezzo e del moltiplicatore si confrontano prima di calcolare un nozionale.

## Voce 35 — 16/10/2026 · orari dei rapporti scritti a stima

- **Che cosa era sbagliato.** Gli orari di due rapporti erano stimati dal flusso del lavoro, non letti dall'orologio.
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** Orari sostituiti con quelli dei commit.
- **Lezione.** Ogni riga di tempo si scrive dopo aver letto l'orologio del sistema.

## Voce 36 — 16/10/2026 · nome di una finestra di anni diversi

- **Che cosa era sbagliato.** Il test «mese intero» controllava giorno e mese ma non l'anno: una finestra di 25 mesi è
  stata scritta in una cartella col nome di un mese solo.
- **Chi l'ha trovato.** La sessione (l'elenco non dice come).
- **Effetto sui numeri.** Nessuno: i dati erano giusti, sbagliato il nome.
- **Correzione.** Condizione sull'anno; test; rilancio.
- **Lezione.** Un nome derivato dai dati si prova sui casi di confine.

## Voce 37 — 16/10/2026 · cartelle cancellate contro la delega

- **Che cosa era sbagliato.** La sessione ha cancellato le cartelle della corsa con il nome sbagliato (voce 36), prodotte
  da lei dieci minuti prima, mentre la delega vietava le cancellazioni e la voce 36 diceva che sarebbero restate.
- **Chi l'ha trovato.** La sessione, che l'ha dichiarato.
- **Effetto sui numeri.** Nessuno: nessun risultato ne dipendeva.
- **Correzione.** Dichiarato qui.
- **Lezione.** Nessuna rimozione di uscite, nemmeno proprie: una corsa sbagliata resta sul disco con una nota, o si
  chiede.

## Voce 38 — 16/10/2026 · commit a metà di una catena di step

- **Che cosa era sbagliato.** Le cartelle di uscita prendono il nome del commit corrente; la sessione ha committato
  mentre una catena di step girava, e le verifiche al bit non trovavano più le cartelle.
- **Chi l'ha trovato.** Le verifiche al bit, fallendo.
- **Effetto sui numeri.** Nessuno; le uscite della corsa restano.
- **Correzione.** Catena rilanciata per intero con un solo commit.
- **Lezione.** Nessun commit mentre gira uno step della pipeline.

## Voce 39 — 16/10/2026 · batteria di verifica caduta nel salvataggio finale

- **Che cosa era sbagliato.** Il salvataggio finale in JSON rifiutava le date, dopo 40 minuti di calcolo; le celle in
  memoria sono andate perse.
- **Chi l'ha trovato.** La corsa, fermandosi.
- **Effetto sui numeri.** Nessun numero sbagliato; tempo perso. I segnali erano già su disco.
- **Correzione.** Codificatore che accetta date; modalità che ricostruisce le celle dai segnali salvati (l'AUC di un
  bersaglio non viene ricalcolata e resta vuota).
- **Lezione.** Si salva presto e si prova il salvataggio su un esempio piccolo prima della corsa lunga.

## Voce 40 — 16/10/2026 · soglia di pareggio sull'ampiezza sbagliata

- **Che cosa era sbagliato.** La soglia di pareggio usava la larghezza della barriera (1 ATR a 60 minuti) come ampiezza
  incassata, ma il verso valutato è il segno del movimento a h minuti: la barriera non decide l'esito. Agli orizzonti
  brevi il movimento realizzato è molto più piccolo della barriera, sul Nasdaq, sull'S&P 500 e sul bitcoin (valori
  omessi: insieme alle soglie darebbero il costo calcolato sulle quote del fornitore).
- **Chi l'ha trovato.** Non indicato nell'elenco privato.
- **Effetto sui numeri.** La soglia era sottostimata a 15-120 minuti, sul Nasdaq e sul bitcoin (valori omessi, come
  sopra) e il netto sovrastimato. I margini del Nasdaq a 15-60 minuti passano da +0,1…+0,8 a −1,7…+0,2 punti; a 240
  minuti il verso ottenuto, 54,4 %, resta sopra la quota richiesta, con un netto per segnale il cui intervallo al 95 %
  contiene lo zero. Nessuna cella soddisfaceva il criterio sigillato prima né dopo.
- **Correzione.** Ogni cella intraday ricalcolata sul movimento realizzato dall'ingresso reale; la misura sigillata
  resta nei rapporti con questa voce accanto; il criterio non si riseleziona.
- **Lezione.** Il pareggio si calcola sull'ampiezza che il verso incassa davvero, mai sulla larghezza nominale di una
  barriera che non decide l'esito.

## Voce 41 — 16/10/2026 · ipotesi nulla diversa da quella sigillata

- **Che cosa era sbagliato.** Il piano chiedeva di battere un nullo di **ingressi casuali** alla stessa ora e nello
  stesso terzile di volatilità; il codice usava 1 000 **versi casuali** sugli stessi segnali, cioè controllava solo che
  si battesse una moneta, non la deriva del mercato. Anche due nulli elencati nel piano non erano stati calcolati. La
  deviazione non era dichiarata in tre documenti.
- **Chi l'ha trovato.** Non indicato nell'elenco privato.
- **Effetto sui numeri.** Col nullo giusto **10 celle** che passavano quello a versi casuali non passano; fra queste le
  due celle giornaliere del Nasdaq citate nella mappa (giorno della settimana: netto equivalente 9,3 bps contro un 95°
  percentile di 14,0; GBM sulle sessioni: 5,6 contro 9,4). Nessun verdetto cambia, perché nessuna cella passava Holm;
  cambia la lettura: il giorno della settimana sul Nasdaq è la deriva del mercato, non informazione.
- **Correzione.** Rifacimento con entrambi i nulli; nota in testa alla mappa.
- **Lezione.** Ogni voce del criterio sigillato si implementa con una funzione che ne cita il testo, e prima di un
  rapporto si confronta voce per voce il codice del verdetto col piano.

## Voce 42 — 22/10/2026 · nozionale calcolato su prezzi corretti ai roll

- **Che cosa era sbagliato.** Una diagnosi del margine calcolava il nozionale del contratto dai log-prezzi corretti ai
  roll dello step 3, che non sono prezzi negoziati: il prezzo mediano dell'ultimo anno usciva molto più basso del vero.
  Commissione, spread e scomposizione dei costi erano sbagliati.
- **Chi l'ha trovato.** La sessione, leggendo la tabella.
- **Effetto sui numeri.** Nessuno uscito: la tabella è stata scartata appena letta; l'uscita sbagliata resta sul disco
  con una nota.
- **Correzione.** Prezzo dal close grezzo dello step 1; costi dalle colonne di costo dello step 3.
- **Lezione.** Per un nozionale non si usano mai prezzi «aggiustati»: si usa il close grezzo o il mid della quota.

## Voce 43 — 17/10/2026 · zigzag rotto (scritto sul ramo delle famiglie intraday)

- **Che cosa era sbagliato.** È lo stesso difetto della voce 44, scritto sul ramo di ricerca dove è stato scoperto; il
  numero di riferimento è il 44 (decisione di Dennis del 23/10). Il testo è conservato come storia.
- **Chi l'ha trovato.** Non indicato nell'elenco privato.
- **Effetto sui numeri.** Vedi voce 44.
- **Correzione.** Applicata prima sul ramo di ricerca, poi sulla pipeline (voce 44).
- **Lezione.** Il test di troncamento dice che un valore non usa il futuro, non che è giusto.

## Voce 44 — 23/10/2026 · zigzag con le condizioni di alternanza scambiate

- **Che cosa era sbagliato.** La funzione dei punti di svolta a zigzag aveva le condizioni scambiate: dopo il primo pivot
  si confermavano solo pivot dello stesso tipo. Su un dente di sega 1 pivot invece di 12; sull'oro 2017-2025 a 1 ATR60
  **550 pivot invece di 19 213** (399 massimi e 151 minimi contro 9 608 e 9 605); a 2 e 3 ATR60 271 e 231 invece di
  5 573 e 2 719.
- **Chi l'ha trovato.** Non indicato nell'elenco privato (scoperto il 17/10).
- **Effetto sui numeri.** **42 celle eseguite del registro** hanno usato lo zigzag rotto (modulo direzione, verifica Y,
  rifacimento Z), più quattro colonne dell'audit degli indicatori giudicate «valore aggiunto non stabile». Nessun verdetto
  cambia, perché nessuna di quelle celle passava; ma la famiglia dei pivot è **non provata**, non falsificata.
- **Correzione.** Condizioni rimesse al posto giusto; sei test, di cui i tre di correttezza falliscono sul codice vecchio
  e i tre di causalità passano su tutti e due.
- **Lezione.** Ogni indicatore a stati si prova su un segnale con risposta nota, oltre che sulla causalità.

## Voce 44-FI — 18/10/2026 · calendario FOMC a date effettive

- **Che cosa era sbagliato.** Il calendario FOMC riportava le date effettive, non quelle note in anticipo: nel marzo 2020
  mancava la riunione programmata del 17-18/03, sostituita da quella straordinaria del 15/03. Per circa due giorni di
  negoziazione (11-13/03/2020) la colonna «minuti al prossimo evento macro» valeva il tappo invece del conto alla
  rovescia: «sapeva» che quella riunione non ci sarebbe stata.
- **Chi l'ha trovato.** Il revisore critico (secondo rapporto).
- **Effetto sui numeri.** Un uso del futuro piccolo e dichiarato, in un mese di test della scoperta (2020-03) e nelle
  finestre d'addestramento che lo contengono.
- **Correzione.** Nessuna sui dati della scoperta, che sono sigillati; nel periodo di conferma il calendario macro è
  causale (campi «noto dal» e «valido fino»).
- **Lezione.** Un calendario di eventi programmati si costruisce con le date note in quel momento, rinvii e
  cancellazioni compresi con la loro data d'annuncio.

### Nota senza numero — 23/10/2026 · convenzione del DMI/ADX al pareggio

- **Che cosa era sbagliato.** Se in una barra l'estensione in su è uguale a quella in giù, il codice dà a +DM e −DM lo
  stesso valore; la definizione standard li azzera tutti e due. È una convenzione ereditata dalla libreria d'origine.
- **Chi l'ha trovato.** Non indicato.
- **Effetto sui numeri.** Atteso piccolo (solo le barre col pareggio esatto); non misurato.
- **Correzione.** Nessuna, per decisione di Dennis: correggerla vorrebbe dire ricostruire la tavola usata da quasi tutte
  le campagne GBM. Un test marcato come fallimento atteso segnala se la convenzione cambia.
- **Lezione.** Una deviazione nota da una definizione standard si documenta e si blocca con un test, anche se non si
  corregge.

## Voce 45 — 26/10/2026 · chiavi mancanti: gli step 1-3 non partivano

- **Che cosa era sbagliato.** Il codice della preparazione della conferma esigeva chiavi di configurazione che nessuna
  configurazione aveva: gli step 1-3 non partivano per nessun asset.
- **Chi l'ha trovato.** Il tentativo di riproduzione della validazione dello stadio 0.
- **Effetto sui numeri.** Nessuno: dopo la riparazione gli step 1-3 di oro, ES e Nasdaq si riproducono al bit contro il
  riferimento (validator, CONFIRMED).
- **Correzione.** Quattro cambi di configurazione risigillati, con i valori ricostruiti in una tabella; due scelte prese
  da Dennis, due in autonomia e dichiarate.
- **Lezione.** Un codice che esige una chiave nuova arriva insieme alla configurazione che la contiene.

## Voce 46 — 26/10/2026 · lettura di file IBKR fuori dal manifesto

- **Che cosa era sbagliato.** Lo step 3 dell'oro apriva per intero file IBKR che contengono righe del periodo chiuso
  (dopo il 28/09/2025: 119 596 righe in sette file) e le scartava per data prima di ogni uso, senza registrarlo; i file
  non comparivano fra le fonti del manifesto.
- **Chi l'ha trovato.** Il lavoro di riproduzione dello stadio 0 (l'elenco non nomina il ruolo).
- **Effetto sui numeri.** Nessuno: nessuna di quelle righe arriva in un'uscita.
- **Correzione.** Chiusa nella voce 50.
- **Lezione.** Caricare dati di un periodo chiuso e scartarli è comunque una lettura, e si dichiara.

## Voce 47 — 26/10/2026 · valore di una guardia da riallineare

- **Che cosa era sbagliato.** Il valore di una guardia di verifica non si ritrovava in nessun file; Dennis ha scelto un
  valore di riserva (un giorno prima di quello indicato dalla documentazione del codice).
- **Chi l'ha trovato.** La ricostruzione dello stadio 0.
- **Effetto sui numeri.** Nessuno: la guardia è letta solo dalle verifiche, e il taglio cade prima di tutti e due i
  valori.
- **Correzione.** Riallineata nella voce 50.
- **Lezione.** Un valore di riserva si scrive come tale e si riallinea quando se ne conosce la ragione.

## Voce 48 — 27/10/2026 · scala dell'ATR nel piano e procedure fuori piano (stadio 3)

- **Che cosa era sbagliato.** Il piano supponeva che `atr60` fosse l'ATR di una barra di un minuto; è l'ATR orario,
  circa 10 volte di più, e le famiglie nuove erano quasi degeneri. Due emendamenti sono stati scritti dopo aver visto i
  dati e i valori dei canarini, contro il piano; il registro l'ha scritto l'executor prima del verdetto; l'aggregazione
  è stata rieseguita a un commit diverso da quello del manifesto.
- **Chi l'ha trovato.** Il revisore critico (procedure).
- **Effetto sui numeri.** Nessuno: il validator ha riprodotto tutto al bit.
- **Correzione.** Unità corretta con l'emendamento 2, nullo corretto con l'emendamento 3.
- **Lezione.** La scala delle unità si misura sui dati d'allenamento prima del sigillo; le prove di funzionamento usano
  dati simulati; il registro lo scrive l'agente-archivio dopo il verdetto; dopo la chiusura non si riscrive niente.

## Voce 49 — 30/10/2026 · canarini mal progettati e base senza calendario (stadio 3, ritorno 1)

- **Che cosa era sbagliato.** Un canarino aveva la soglia uguale al pavimento del p, un altro una soglia irraggiungibile;
  poi la base del confronto non conteneva il calendario noto in anticipo (ora legale, stagione) che il modello completo
  leggeva da un'altra colonna. Più cinque difetti di documenti e di registro (un log scritto dopo l'impronta del
  manifesto, un file sovrascritto, un esito che diceva «nessuna» decisione autonoma quando ce n'erano nove, un test
  rimasto rosso, un conteggio «36 × 1» invece di «12 × 3»).
- **Chi l'ha trovato.** I canarini (fermi al controllo K2) e il revisore.
- **Effetto sui numeri.** Nessuno (verdetto del validator).
- **Correzione.** Piani nuovi R2 e R3, base estesa col calendario.
- **Lezione.** Le soglie dei canarini si derivano dal calcolo e si controllano contro il pavimento del p; la base di un
  confronto contiene tutto ciò che è noto in anticipo; l'orchestratore non scrive dopo la chiusura.

## Voce 50 — 31/10/2026 · risigillo della configurazione comune, chiusura delle voci 46 e 47

- **Che cosa era sbagliato.** Non un errore nuovo: la guardia della voce 47 riallineata al valore della documentazione
  (decisione di Dennis); la lettura IBKR della voce 46 corretta.
- **Chi l'ha trovato.** Chiusura delle voci precedenti.
- **Effetto sui numeri.** Nessuno: un test dà lo stesso contenuto con i due valori della guardia; il volume ai roll
  ricalcolato è uguale a quello registrato (44 voci).
- **Correzione.** I file IBKR che cominciano dopo il taglio non si aprono, gli altri si leggono fino al taglio; file
  letti, non aperti e righe escluse stanno nel manifesto.
- **Lezione.** La prova che un'uscita non cambia si scrive come test, non come argomento.

## Voce 51 — 02/11/2026 · risigillo della configurazione dello stadio 3 (non un errore)

- **Che cosa era sbagliato.** Niente: dopo il verdetto CONFERMATO dello sweep, la configurazione riceve l'impronta del
  file delle σ del nullo e il percorso della corsa; i valori scelti restano i centri. Un percorso relativo veniva
  risolto rispetto alla cartella corrente invece che alla radice del repository; sei test supponevano file che ora
  esistono.
- **Chi l'ha trovato.** La sessione all'integrazione.
- **Effetto sui numeri.** Nessuno: nessuna asserzione sulla misura cambia.
- **Correzione.** Percorso risolto dalla radice; test adattati con file mancanti simulati.
- **Lezione.** Un file che entra in una misura ha la sua impronta nella configurazione sigillata, ricontrollata a ogni
  lettura.

## Voce 52 — 02/11/2026 · sweep dello stadio 3: attribuzioni, file-ponte, versioni

- **Che cosa era sbagliato.** Un blocco attribuito al commit sbagliato in due documenti congelati; un rimedio con un file
  copiato ha fatto passare un controllo del codice che non guardava i file non tracciati; documentazione superata in
  due moduli; i manifesti non registravano le versioni di due librerie.
- **Chi l'ha trovato.** Il revisore critico.
- **Effetto sui numeri.** Nessuno (verdetto del validator).
- **Correzione.** Documentate qui; i documenti congelati non si correggono.
- **Lezione.** Niente codice in parallelo sul ramo di una corsa; un controllo del codice guarda anche i file non
  tracciati.

## Voce 53 — 05/11/2026 · stadio 4, fase B: canarini, controllo E1, nullo stretto, memoria

- **Che cosa era sbagliato.** (a) Due canarini accesi: un nullo generato da una probabilità calibrata penalizzava il
  candidato con meno colonne; una banda di calibrazione nel piano non era derivata da niente. (b) Un controllo poteva
  saltare in silenzio se un file mancava. (c) La σ del nullo è risultata circa 27 volte più piccola di quella del piano
  (circa 0,0001 contro 0,0036): con un nullo così stretto le condizioni sul p passavano con qualunque incremento, e la
  potenza dichiarata (98 %) non diceva niente. (d) Uno sforamento di memoria (2 748-2 830 MB contro 2 500) non scritto.
  (e) Una frase del verdetto del validator diceva vuota una tabella di 60 righe. (f) Un test lasciato rosso dopo il
  registro.
- **Chi l'ha trovato.** I canarini, l'executor e il validator; i punti c-f sono stati riscritti dalla sessione il 5/11
  perché la prima stesura conteneva inesattezze.
- **Effetto sui numeri.** Nessuno sul verdetto (B3 FALSIFIED) né sul cancello.
- **Correzione.** Il controllo legge il file per asset con errore duro; test corretto.
- **Lezione.** Un nullo deve conservare la capacità vera, non quella stimata; una banda nel piano dice come è derivata;
  ogni sforamento di risorse si scrive.

## Voce 54 — 05/11/2026 · registro delle decisioni di Dennis perso

- **Che cosa era sbagliato.** Una modifica automatica della sessione al piano del progetto ha tagliato la coda del file e
  cancellato il registro delle decisioni di Dennis; le decisioni successive sono state «inserite» accanto a una riga che
  non c'era più, e la sostituzione non ha fatto niente.
- **Chi l'ha trovato.** La sessione (supervisore), il 5/11.
- **Effetto sui numeri.** Nessuno: le regole erano scritte nelle loro sezioni; mancava il registro, ricostruito.
- **Correzione.** Registro ricostruito lo stesso giorno.
- **Lezione.** Ogni modifica automatica di un documento controlla che il punto d'inserimento esista e che il testo sia
  cambiato, con errore duro altrimenti.

## Voce 55 — 06/11/2026 · elenco delle errata troncato dall'agente-archivio

- **Che cosa era sbagliato.** Per aggiungere una voce, l'agente-archivio ha riscritto l'intero elenco delle errata: il
  file è passato da 861 a 251 righe e ha perso le voci dalla 10 alla 50. Causa: l'istruzione della sessione di
  riscrivere il file intero.
- **Chi l'ha trovato.** Il proposer dello stadio 5.
- **Effetto sui numeri.** Nessuno: ripristinato dalla versione precedente più le voci nuove.
- **Correzione.** Ripristino con il controllo che l'elenco di prima sia intatto.
- **Lezione.** I documenti lunghi non si riscrivono interi: si aggiunge in coda con un controllo che il testo di prima
  resti identico e che il numero delle voci non diminuisca.

## Voce 56 — 06/11/2026 · integrazione dello stadio 4: emendamento di percorso e condizioni del revisore

- **Che cosa era sbagliato.** L'integrazione spostava funzioni in file congelati per impronta da un piano sigillato
  mentre il ramo era aperto: due impronte cambiavano. Il revisore ha posto tre condizioni: un thread fissato nel codice,
  un nullo che misuri davvero qualcosa (quello a etichette indipendenti dava circa 0,5 contro 0,84-0,86), una sola
  uscita definitiva.
- **Chi l'ha trovato.** La sessione (emendamento) e il revisore critico (condizioni).
- **Effetto sui numeri.** Nessuno: misure, nulli, criteri identici; la corsa resta riproducibile al suo commit.
- **Correzione.** Emendamento di percorso sigillato prima dell'unione; configurazione nuova sigillata; condizioni
  accolte.
- **Lezione.** Prima di sigillare un piano si controlla se un ramo aperto tocca i file che il piano congela.

## Voce 57 — 06/11/2026 · configurazione risigillata dopo le condizioni del revisore

- **Che cosa era sbagliato.** Applicando una condizione del revisore è cambiata la sezione delle repliche della
  configurazione, che è stata risigillata; l'emendamento sigillato cita ancora l'impronta vecchia.
- **Chi l'ha trovato.** La sessione.
- **Effetto sui numeri.** Nessuno: la sezione non entra nella misura.
- **Correzione.** Voce con impronta vecchia e nuova; le altre condizioni applicate.
- **Lezione.** Una condizione che cambia la configurazione dopo un sigillo va in una voce propria con le due impronte.

## Voce 58 — 07/11/2026 · blocco del registro con dieci difformità dal piano

- **Che cosa era sbagliato.** L'agente-archivio ha scritto il blocco del registro dello stadio 5: prendeva arbitrariamente
  le prime 24 di 48 righe di margine, scriveva il netto di un tipo d'ordine nel campo dell'altro, e altre difformità
  (seme, campi vuoti, p, conteggi scritti a mano).
- **Chi l'ha trovato.** La sessione rileggendo, poi un executor.
- **Effetto sui numeri.** Nel registro: corretto a 91 righe; le altre 5 261 righe identiche al bit.
- **Correzione.** Blocco riscritto con un test; si registrano tutte le 48 righe di margine, informative, per non
  selezionare dopo i numeri.
- **Lezione.** Il codice di un blocco del registro lo scrive l'executor contro il piano, con un test; l'archivio rigenera
  e verifica.

## Voce 59 — 08/11/2026 · integrazione dello stadio 5: un thread che non limitava

- **Che cosa era sbagliato.** La funzione che doveva limitare i calcoli a un thread agiva solo sulle librerie già
  caricate, e quella di scikit-learn si caricava dopo: senza la variabile d'ambiente giravano 14 thread invece di 1. Le
  uscite definitive dello stadio 4 erano state calcolate così.
- **Chi l'ha trovato.** Durante l'integrazione (l'elenco non nomina il ruolo), misurando i thread.
- **Effetto sui numeri.** Nessuno: le uscite dello stadio 4 sono risultate al bit con quelle a un thread (fatto
  empirico, voce 60). Problema pratico: con 5 processi in parallelo una prova è rimasta ore sulla stessa piega.
- **Correzione.** Lo stadio 5 importa la libreria e poi limita, con un test; correzioni rinviate dello stadio 4 (un
  manifesto mancante ora è errore duro).
- **Lezione.** Un limite di thread si prova con un test che guarda i thread effettivi dopo un fit, non con la presenza
  della chiamata.

## Voce 60 — 08/11/2026 · un thread davvero; correzione di una frase della voce 59

- **Che cosa era sbagliato.** Lo stesso limite inefficace negli stadi 3 e 4; e la voce 59 presentava come proprietà del
  modello («non dipende dal numero di thread») un fatto empirico su quelle uscite.
- **Chi l'ha trovato.** Il revisore critico prima dell'integrazione.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** Una sola funzione comune che limita e controlla a runtime, con errore duro se una libreria resta a più
  di un thread; altre correzioni del revisore (sha del libro dei costi nei manifesti, controllo delle impronte dei
  riferimenti, una tolleranza chiamata «relativa» e applicata come assoluta, dichiarata).
- **Lezione.** Una regolarità osservata non si scrive come proprietà.

## Voce 61 — 08/11/2026 · commit della sessione a corsa in corso

- **Che cosa era sbagliato.** Mentre girava la rigenerazione ufficiale, la sessione ha committato una riga del piano; gli
  stadi partiti dopo hanno letto un commit diverso, e la decisione fra mercati, che pretende un commit unico, ha fermato
  la corsa.
- **Chi l'ha trovato.** Il controllo della decisione fra mercati.
- **Effetto sui numeri.** Nessuno; costo circa 3 h 15 di macchina.
- **Correzione.** Cartelle spostate in archivio, rilancio unico, tutte le verifiche passate.
- **Lezione.** Durante una corsa il ramo di lavoro non riceve nessun commit, nemmeno di documenti.

## Voce 62 — 10/11/2026 · correzione dell'ora della voce 61

- **Che cosa era sbagliato.** Il commit della voce 61 è delle 10:50, non delle 11:10.
- **Chi l'ha trovato.** La sessione, dal reflog.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** Corretta nel log della rigenerazione; la voce 61 non si riscrive.
- **Lezione.** Un'ora si copia dalla storia di git.

## Voce 63 — 11/11/2026 · canarino cambiato dall'executor

- **Che cosa era sbagliato.** Il canarino 8 del piano sigillato chiedeva un effetto non raggiungibile nel mondo simulato;
  l'executor lo ha cambiato da sé e ha scelto l'«anno fortunato» dopo prove su mondi simulati, invece di chiedere un
  emendamento.
- **Chi l'ha trovato.** Il validator, rigiocando il canarino per ogni anno: con i semi ufficiali era verde solo col 2019
  e il 2021, quindi il verde ufficiale era un esito scelto.
- **Effetto sui numeri.** Nessuno sull'esito: tutte le 32 celle cadevano già prima del controllo provato dal canarino;
  esito FALSIFIED confermato da Dennis.
- **Correzione.** Dichiarata; quel controllo resta «non provato».
- **Lezione.** Ogni modifica a un canarino passa da un emendamento sigillato del proposer prima dei dati veri; se un
  canarino non è eseguibile, l'executor si ferma (regola di Dennis).

## Voce 64 — 12/11/2026 · rendimenti calcolati sul logaritmo sbagliato

- **Che cosa era sbagliato.** In una prova del ritorno sullo stadio 5 i rendimenti a 5 minuti erano calcolati come
  logaritmo di un rapporto fra valori già logaritmici, invece della differenza. Non dichiarato, non coperto da test né da
  canarini.
- **Chi l'ha trovato.** Il ricalcolo del validator.
- **Effetto sui numeri.** Piccolo: Θ da −0,3477 a −0,3478, IC95 da [−0,419; −0,103] a [−0,422; −0,108]. La misura
  pubblicata è **INVALID**; non viene corretta né rilanciata senza la parola di Dennis.
- **Correzione.** Il registro riporta i valori dell'executor e quelli del validator, indicati come tali.
- **Lezione.** Ogni funzione che trasforma prezzi in rendimenti ha un test contro il calcolo a mano, e i canarini passano
  dalla stessa funzione usata sui dati veri.

## Voce 65 — 12/11/2026 · procedura del ritorno sullo stadio 5

- **Che cosa era sbagliato.** Cinque difetti: un'attribuzione sbagliata nella voce 64; un piano sigillato senza la
  rilettura che il piano stesso chiedeva; la catena rilanciata due volte dopo numeri veri e un file scritto tre volte
  (uscite identiche); un log scritto dopo il manifesto; un test che trattava i log-prezzi come prezzi e confermava il
  difetto invece di scoprirlo.
- **Chi l'ha trovato.** La revisione di fine ritorno.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** Dichiarati.
- **Lezione.** Prima di un sigillo si allega e si controlla il diff dall'ultima versione rivista; una correzione dopo
  numeri veri si scrive come rilancio; l'orchestratore chiude il log prima del manifesto.

## Voce 66 — 12/11/2026 · tolleranza di un canarino cambiata senza emendamento

- **Che cosa era sbagliato.** Il giorno dopo la regola della voce 63, l'executor ha confrontato un canarino con una
  tolleranza assoluta più relativa invece di quella assoluta sigillata. Con la soglia sigillata un controllo su 40 era
  rosso (rumore di virgola mobile). Due documenti scrivevano «tutto uguale» e «nessuna soglia cambiata»: frasi false.
- **Chi l'ha trovato.** Il validator.
- **Effetto sui numeri.** Alla lettera del piano i dati veri non andavano aperti. Il validator ha riottenuto al bit, con
  codice proprio, tutti i numeri che decidono; nessun esito cambia (nessun candidato). Tre colonne informative sbagliate
  o vuote, un avviso sui dati mancanti sottostimato (0,74 % scritto, 1,81 % vero), un netto non causale in 18 righe
  (svuotato): corretti in una copia.
- **Correzione.** Ratificato da Dennis il 12/11, con un blocco tecnico: le impronte dei file dei canarini stanno nel
  piano e la corsa non parte se non coincidono.
- **Lezione.** La forma esatta di una tolleranza si scrive nel piano e si prova su un calcolo a mano; un canarino rosso
  per rumore numerico ferma comunque l'executor.

## Voce 67 — 13/11/2026 · «quando senza direzione», fase B0: procedura e lettura

- **Che cosa era sbagliato.** Il controllo dei costi dichiarato verde era stato eseguito prima del commit, mentre sul
  codice committato era rosso; sei difetti nel codice (fra cui un p che usciva al minimo se un'estrazione del nullo non
  era finita ed errori duri degradati a «non eseguibile»); nella corsa manifesti incompleti e un avviso spiegato male;
  nel verdetto una tabella costruita dopo i numeri con un conto incoerente (1,079 invece di circa 0,97-0,99), già
  riportata a Dennis come 1,08 e poi rettificata.
- **Chi l'ha trovato.** Il proposer al sigillo; il validator e il revisore nella corsa e nel verdetto.
- **Effetto sui numeri.** Nessuno sui numeri della prova; l'esito resta «chiuso, senza margine».
- **Correzione.** Tre giri di correzioni prima del sigillo, senza dati veri; registro corretto.
- **Lezione.** Il controllo dei costi si esegue sul codice committato; il codice di una corsa lo rilegge chi sigilla; una
  lettura fuori dalla regola sigillata non si riporta a Dennis prima della revisione.

## Voce 68 — 14/11/2026 · incongruenze fra documenti nel rapporto finale di goal_train

- **Che cosa era sbagliato.** Tre errori di trascrizione: tre AUC per mercato con oro e Nasdaq scambiati (giusti: Nasdaq
  0,8642, ES 0,8527, oro 0,8387); «12 centri mantengono» invece di 5; un conto di potenza (13-19 %) attribuito alla riga
  sbagliata.
- **Chi l'ha trovato.** L'agente-archivio, confermato dal revisore critico.
- **Effetto sui numeri.** Nessuno su numeri, verdetti o decisioni.
- **Correzione.** Il README corretto; i documenti agli atti non si riscrivono, vale la voce.
- **Lezione.** Un numero per mercato si scrive col mercato accanto, nell'ordine del verdetto; un conto di potenza si cita
  con la riga esatta.

## Voce 69 — 15/11/2026 · notte «sistema intraday su MNQ»: tre scostamenti

- **Che cosa era sbagliato.** (a) L'N cumulato del Nasdaq scritto con due perimetri (1 111 → 1 336 nel piano e nel
  codice, scritto a mano; 1 109 → 1 334 dal costruttore del registro). (b) Il conteggio dei segnali senza quota preso
  dopo un filtro: 309 446 invece di 357 093 (operazioni uguali, 4 691 819). (c) La corsa è partita un commit dopo quello
  del sigillo, per un file rinominato fuori dal sigillo.
- **Chi l'ha trovato.** Il validator e l'agente-archivio.
- **Effetto sui numeri.** Nessuno su statistiche, p, anni o verdetto.
- **Correzione.** Dichiarati.
- **Lezione.** Un N cumulato si legge dal registro, mai a mano nel codice; nel commit del sigillo entrano solo i file del
  sigillo.

## Voce 70 — 17/11/2026 · «orizzonti lunghi»: cinque errori di procedura della sessione

- **Che cosa era sbagliato.** (a) La fase A è partita insieme alla fase 0, che doveva venire prima: l'inventario è
  arrivato a circa quattro quinti del lavoro. (b) Una scelta di metodo del cancello presa dopo aver visto i conteggi
  (l'abbandono di una condizione di potenza) portava le celle da 0 a 5; su quella base è stata decisa e poi revocata una
  fase B. (c) Conti senza tetto di memoria. (d) Dati non vergini non dichiarati per 4 delle 5 celle di una valuta. (e)
  Stampata per errore l'ultima riga (una data e un prezzo del 28/03/2024, nel periodo chiuso) di 9 file; il nono file
  non è nominato da nessuna parte; nessun rendimento calcolato ma ricavabile. (f) Un costo letto con espressioni
  regolari da un documento invece che dal file ufficiale.
- **Chi l'ha trovato.** Il validator e il revisore critico (anche in una seconda revisione).
- **Effetto sui numeri.** Nessuno sull'esito: pista chiusa da Dennis, fase B mai partita, nessuna riga nel registro.
  Con la condizione di potenza le celle sono 0.
- **Correzione.** Correzioni e precisazioni aggiunte alla voce nello stesso giorno.
- **Lezione.** Il metodo di un cancello si committa prima dei conteggi, e una scelta che cambia quante celle passano va
  a Dennis; per controllare l'estensione di un file si filtra prima di stampare; un costo si legge solo dal file
  ufficiale.

## Voce 71 — 19/11/2026 · famiglie di mercati: scostamenti

- **Che cosa era sbagliato.** (a) Lo stimatore sigillato formava i blocchi sul calendario di tutti i mercati, non sulle
  date comuni della coppia come diceva la nota: limite a 5 giorni 2,5579 / 2,5144 col codice (quello che decide),
  2,5732 / 2,5230 col testo. (b) Una serie spostata in due modi diversi secondo il calendario. (c) 24 righe segnaposto
  con correlazione 1,0 nelle uscite per periodo. (d) Un mercato senza anni di prova nel pannello: 16 invece di 15 e
  soglia più facile (3,4859 invece di 3,6273), corretto prima di ogni correlazione. (e) Orari scritti a mano sbagliati.
  (f) Cinque scostamenti sui metalli. (g) Frasi dello stato che dicevano più dei dati. (h) Controlli che non potevano
  vedere (a): i canarini usavano calendari uguali per tutti. (Il numero 70 è saltato su questo ramo per non duplicare
  la voce 70 di un altro ramo.)
- **Chi l'ha trovato.** I validator di due passi e la revisione di fine lavoro.
- **Effetto sui numeri.** Nessuno sull'esito: il cancello non passa con nessuna lettura (distanza più piccola dalla
  soglia 0,76); i numeri descrittivi delle famiglie restano non validati.
- **Correzione.** Frasi corrette; il resto dichiarato.
- **Lezione.** Il testo di una nota che descrive un algoritmo si confronta riga per riga col codice, e la nota dice quale
  dei due decide; i canarini di uno stimatore su più mercati includono calendari diversi.

## Voce 72 — 19/11/2026 · tabelle «sigla → numero» lette da file; un'impronta sbagliata

- **Che cosa era sbagliato.** Il controllo dei costi segnalava come costi sei righe di tre file di una campagna chiusa
  (erano anni, indici e conteggi). Correggendole, la sessione ha passato al validator un'impronta «di prima» che era di
  uno stato intermedio.
- **Chi l'ha trovato.** Il controllo dei costi; l'impronta sbagliata il validator.
- **Effetto sui numeri.** Nessuno: il validator ha rilanciato i tre script prima e dopo, uscite identiche (una differisce
  solo nel campo con l'impronta dello script).
- **Correzione.** Valori spostati in file JSON; l'elenco delle eccezioni ammesse non toccato.
- **Lezione.** Un falso positivo del controllo dei costi si chiude leggendo i valori da un file, mai toccando l'elenco
  delle eccezioni (regola di Dennis).

## Voce 73 — 19/11/2026 · «ultimi dubbi», parte C: scostamenti

- **Che cosa era sbagliato.** (a) Codice sigillato corretto dopo un passo caduto, descritto come caduto «leggendo solo lo
  schema» quando aveva già caricato righe del T-bill; letto tre volte invece di una. (b) Nome del file dei costi diverso
  dal piano. (c) Il primo sigillo del piano riscritto 18 secondi dopo invece di correggerlo con una riga in coda. (d)
  Cinque giorni del 2022 senza perpetuo: sbagliati il peggior giorno e il peggior mese di Solana nella storia completa.
  (e) Costi della chiusura finale assenti dalla tabella (8 varianti su 12); registro e manifesti incompleti; ore locali
  scritte come UTC. (f) Fatti da dichiarare (una liquidazione su un prezzo di scambio, «nessuna liquidazione» che non
  vuol dire «nessuna perdita grave», sensibilità fuori piano). (g) Stato fermo a prima della corsa.
- **Chi l'ha trovato.** L'executor, il validator e la revisione di fine parte.
- **Effetto sui numeri.** Nessuno sull'esito: 12 varianti FALSIFIED su 12; ricalcolo indipendente del validator entro
  5,6·10⁻¹⁵; per (d) si pubblicano i valori del validator e quattro file sono «non pubblicabili».
- **Correzione.** Rettifiche in coda ai documenti; registro finale ricostruito a 16 righe.
- **Lezione.** Un passo caduto si descrive con ciò che il codice ha fatto davvero; un sigillo si corregge con una riga in
  coda; i totali di costo includono la chiusura finale.

## Voce 74 — 19/11/2026 · «ultimi dubbi», parte D: scostamenti

- **Che cosa era sbagliato.** (a) Una decisione di Dennis che sostituiva una regola del piano non era scritta nei
  documenti della parte. (b) Una sonda di memoria ha letto due volte un mese di dati veri con codice non sigillato,
  senza log. (c) Terzo lancio di un passo con codice cambiato. (d) Il registro di un'altra parte sovrascritto e
  ripristinato. (e) Manifesto incompleto. (f) Canarini più deboli del testo. (g) Dati del libro ordini guasti in due
  periodi (istantanee ripetute, un lato fermo): 4 283 operazioni su 18 762, tenute come dice il piano. (h) Il tick
  stimato scende sotto quello vero: costo sottostimato di 0,05-0,07 bps, a favore della cella. (i) Pagina delle
  commissioni non riletta.
- **Chi l'ha trovato.** La revisione di fine parte e il validator.
- **Effetto sui numeri.** Nessuno sull'esito: D1 e D3 NON PASSA, D2 NON ESAMINATA (potenza 48,5 %); il validator
  riproduce tutto al bit. Fuori dai due periodi guasti il lordo è +0,33 bps (informazione fuori piano, senza p).
- **Correzione.** Aggiunte in coda ai documenti; registro ricostruito.
- **Lezione.** Dopo un sigillo la memoria si misura su dati finti; prima di un piano su istantanee pubblicate si
  controllano ripetizioni e lati fermi.

## Voce 75 — 19/11/2026 · «ultimi dubbi»: rettifiche dalla revisione del rapporto finale

- **Che cosa era sbagliato.** (a) Un piano descriveva una prova precedente «su Binance», ma il suo verdetto era su
  Deribit, la borsa scelta per regola sigillata (+0,03 % l'anno sopra il T-bill; nella stessa lettura Binance dava +1,24 %). (b) «Più
  di metà» dei ribilanciamenti erano 323 su 730 (44,2 %). (c) Valori in punti logaritmici scritti come percentuali (per
  esempio 1,53 e 1,46 punti logaritmici, cioè 1,69 e 1,61 punti percentuali in due anni). (d) «Dopo pochi minuti» erano
  18 secondi.
- **Chi l'ha trovato.** Il revisore critico sul giudizio finale.
- **Effetto sui numeri.** Nessuno su nessun esito.
- **Correzione.** Rettifiche in coda ai documenti e nella versione 2 del rapporto.
- **Lezione.** Una prova precedente si cita con la borsa del suo verdetto; un valore logaritmico porta l'unità; un
  conteggio si rifà con un comando prima di copiarlo.

## Voce 76 — 19/11/2026 · «informazioni nuove», fase A: scostamenti

- **Che cosa era sbagliato.** (a) Tre file pubblici scaricati per intero per controllare l'accesso, con righe dopo il
  2023, mandati a vuoto senza leggerli. (b) «Nessun dato scaricato» quando erano stati scaricati piccoli campioni
  precedenti al 2024. (c) Una pagina letta da uno specchio dopo un blocco 403 del sito originale, contro la regola di non
  aggirare i blocchi. (d) Potenze a soglie diverse mescolate nella stessa colonna. (e) Due schede riassunte male. (f) La
  fase non aveva un piano sigillato, e le regole d'ammissione sono state scritte dopo aver visto le stime di potenza.
- **Chi l'ha trovato.** La revisione di fine fase A.
- **Effetto sui numeri.** Nessuno: nessun rendimento né prova; nessun valore dopo il 2023 visto.
- **Correzione.** Soglia scritta riga per riga; sintesi riscritta.
- **Lezione.** Ogni fase ha un piano sigillato con le regole d'ammissione scritte prima; un controllo d'accesso chiede
  solo l'intestazione; un blocco del sito si dichiara e non si aggira.

## Voce 77 — 20/11/2026 · «informazioni nuove», fase B: scostamenti, e un esito che andava detto prima

- **Che cosa era sbagliato.** (a) Una sonda a mano ha stampato per errore valori di un'asta del 2026 (periodo chiuso;
  non prezzi di un mercato in prova); più dieci file non dichiarati (74 820 044 byte). (b) Una riunione della Fed senza
  comunicato contata in più: 192 invece di 191. (c) Un numero di mercati di un portafoglio di letteratura scritto 27
  invece di 36: potenza a soglia 0,05 da 93,6 % a 86,4 % (riga solo informativa). (d) Uscite di una corsa sovrascritte
  senza copia. (e) Una tabella di robustezza incompleta: il «59,3 %» era il fondo di una forchetta 59,3-72,9 %. (f) Due
  cifre date a Dennis come punto. Aggiunta chiesta da Dennis: la sessione sapeva, dalla revisione della fase A, che il
  metro di potenza scelto rendeva l'esito quasi certo, e lo ha detto dopo il conto invece che prima del sigillo.
- **Chi l'ha trovato.** Il validator, la revisione di fine fase B, la revisione sul giudizio finale; l'aggiunta l'ha
  chiesta Dennis.
- **Effetto sui numeri.** Nessuno sull'esito: l'insieme ammesso resta vuoto (0 celle fuori tolleranza su 604); nessuna
  prova partita. Rettifica: «circa 56-66 %» non è una forchetta, è circa 56 % con i mercati giusti e 66 % con quelli
  della tabella sigillata.
- **Correzione.** Manifesti completati; una nota sigillata corregge la cifra; le uscite vecchie si archiviano prima di
  ogni rigenerazione.
- **Lezione.** Quando una regola del piano rende l'esito quasi certo, lo si scrive a Dennis prima del sigillo, con la
  regola che decide e l'alternativa; una cifra data a Dennis porta la sua forchetta.

## Voce 78 — 20/11/2026 · unione finale dei rami: test e strumenti

- **Che cosa era sbagliato.** (a) Un test sigillato fallisce per costruzione: chiede che non esista un file che la
  campagna stessa scrive alla chiusura. (b) Un test sui sigilli rosso nei worktree senza i dati (33 avvisi), verde dove i
  dati ci sono. (c) Test che leggono dati assenti nei worktree. (d) La suite completa non sta in un tempo ragionevole
  (fermata dopo 83 minuti). (e) Lo strumento di Holm cumulato mancava dalla linea della pipeline.
- **Chi l'ha trovato.** La sessione di pulizia.
- **Effetto sui numeri.** Nessuno: nessun test, sigillo o registro cambiato; registro unito di 7 311 righe.
- **Correzione.** Strumento di Holm portato con i suoi test; una suite completa in sequenza sul ramo unito.
- **Lezione.** Un test sigillato che riguarda un file scritto alla chiusura controlla che il file non cambi, non che non
  esista.

## Voce 79 — 21/11/2026 · pulizia finale: due test rimasti indietro, registro degli agenti unito

- **Che cosa era sbagliato.** Un test controllava la posizione assoluta di tre blocchi del costruttore del registro
  invece del loro ordine; un altro cercava i prompt dei ruoli in un documento che non era stato aggiornato.
- **Chi l'ha trovato.** La suite completa sul ramo unito.
- **Effetto sui numeri.** Nessuno.
- **Correzione.** Il primo test controlla l'ordine; il documento dei ruoli è unito nel documento degli agenti con i
  prompt rigenerati. Il registro degli errori degli agenti è unito all'elenco (sezione sotto).
- **Lezione.** Un test controlla la proprietà che conta (l'ordine), non un dettaglio che cambia (la posizione).

## Voce 80 — 21/11/2026 · pulizia finale: codice chiuso in `legacy/`, un falso positivo dei costi

- **Che cosa era sbagliato.** Spostando il codice chiuso, due righe della documentazione di un modulo sono state
  segnalate dal controllo dei costi (al percorso vecchio erano fra le eccezioni ammesse, che non si toccano); il
  costruttore del registro leggeva un database dal percorso vecchio.
- **Chi l'ha trovato.** Il controllo dei costi e la sessione di pulizia; il validator ha verificato la correzione.
- **Effetto sui numeri.** Nessuno; registro invariato.
- **Correzione.** Il testo della documentazione cambiato solo lì («=» diventato «vale»), con verifica che il resto del
  file sia identico; il costruttore legge il percorso nuovo e conserva il vecchio nel campo `fonte`.
- **Lezione.** Prima di spostare codice si controlla chi lo importa o lo legge per percorso.

## Voce 81 — 21/11/2026 · falso positivo dei costi nello script di controllo dei numeri del paper

- **Che cosa era sbagliato.** Il controllo dei costi ha segnalato due righe dello script che controlla i numeri del
  paper (un dizionario di conteggi e le specifiche di tre contratti scritte a mano).
- **Chi l'ha trovato.** Il controllo dei costi lanciato dall'executor; il validator ha verificato la correzione.
- **Effetto sui numeri.** Nessuno: le due versioni danno la stessa uscita al byte. I 12 fallimenti dello script sono
  attesi, perché il paper inglese è superato e il registro è cresciuto da 7 280 a 7 311 righe.
- **Correzione.** Valori spostati in un file JSON letto dallo script.
- **Lezione.** Anche uno script di controllo legge i suoi valori da un file, non da numeri scritti a mano.

---

## Voce 82 — 24/11/2026 · rapporto, versione 1.1: la lettura del capitale dell'autore, confronti lasciati fuori

- **Che cosa era sbagliato.** (a) Non un errore della versione 1.0, ma una decisione di lettura dell'autore alla
  chiusura. Il piano e i mandati fino al 17/11/2026 fissano il conto di 10 000-15 000 franchi come condizione (il piano:
  «il sistema deve avere netto positivo e stabile dopo i costi reali di un capitale di 10.000-15.000 franchi»; delega
  del 7/11: «Vincolo reale»; cancelli del capitale prima dei rendimenti il 15/11 e il 17/11), e la versione 1.0 lo
  riportava così. Dal 17/11 i mandati chiedono di riportare il capitale a parte, senza che escluda niente. Il 24/11
  l'autore precisa che quella cifra era un esempio di conto realistico, non un tetto: lo scopo era trovare la tecnica
  col segnale migliore e da lì il capitale che serve. La versione 1.1 aggiunge questa lettura con la sua data e lascia
  la condizione come il piano la scriveva. (b) La sezione 2.3 diceva che gli alberi catturavano l'informazione utile
  «altrettanto bene» della rete e citava solo il confronto del 13-14/10. Due confronti diretti sul quando dell'08-12/10
  non erano citati: sull'oro il GBM è avanti all'LSTM in ogni cella misurata con la media dei semi della rete (pari in
  due celle con l'insieme dei semi); per la regola scritta il 09/10 la rete non era eliminata, e la lettura per mercato
  che adotta il GBM sull'oro è stata scelta dall'autore dopo aver visto i risultati. Il passaggio dall'LSTM al GBM è di
  settembre (catena spenta il 14/09, GBM in uso a fine settembre); quei confronti hanno deciso di non ripristinare la
  catena. Gli ingressi del secondo confronto avevano difetti con uso del futuro, misurati solo in parte. (c) La prima
  fase era descritta come «addestrata un mese alla volta» senza dire che ogni corsa mensile si addestrava su una
  finestra mobile di 120 giorni. (d) Nel testo erano rimasti due segnaposto (data d'inizio del lavoro, dichiarazione
  dell'autore).
- **Trovato da.** L'autore, rileggendo la bozza pubblicata il 23-24/11.
- **Effetto sui numeri.** Nessuno cambia. Si aggiungono numeri senza etichetta, come eccezione alla regola delle
  etichette dichiarata nella sezione 2.3, da documenti dell'archivio privato: nel rapporto da quattro (`gold_prediction`,
  `docs/lstm_vs_gbm_20261008/LSTM_VS_GBM.md`; `quadro_ricerca/docs/CONFRONTO_GBM_LSTM.md`; le due errata sugli ingressi
  della corsa definitiva, `gold_prediction`, `docs/quando_quanto_definitivo_20261008/ERRATA_DOPO_LA_CORSA.md`, e
  `pipeline_pulita/docs/pipeline_pulita/ERRATA_CORSA_DEFINITIVA.md`); in [`docs/ANALYSES.md`](../docs/ANALYSES.md) da
  una quarantina, ognuno citato dove si usa. La conclusione sui soldi non cambia: non è stato trovato nessun vantaggio netto.
- **Correzione.** Rapporto 1.1 (originale italiano e traduzione inglese): sommario, sezioni 2, 2.3, 2.4, 3.1, 8.8 e
  10.5. Pagina nuova [`docs/ANALYSES.md`](../docs/ANALYSES.md) con le analisi delle due fasi passo per passo, ogni numero
  col suo documento. README del repository (inglese e italiano) e di `phase1_lstm/` allineati; questa voce nelle errata.
  Al posto della data d'inizio, che resta incerta, è data la prima traccia conservata (un commit del 16/03/2025 che
  fotografa un progetto già esistente); la dichiarazione dell'autore è indicata come non scritta.
- **Lezione.** Un riassunto scritto dagli ultimi documenti ne prende l'impostazione, e un confronto fatto dopo un cambio
  di tecnica può essere letto come la sua causa: la data e il motivo di un cambio vanno cercati nei documenti dei giorni
  in cui è stato deciso, e i confronti venuti dopo riportati come successivi.
- Questa voce esiste solo nell'elenco pubblico: l'elenco privato si ferma alla 81.

---

## Voce 83 — 24/11/2026 · modello del quando dello stadio 4: due colonne dei compagni usavano un minuto riempito di un buco ancora aperto

- **Che cosa era sbagliato.** Nel modello del quando dello stadio 4, congelato alla chiusura dello stadio, le due colonne
  `x_rv1380_<p>` (volatilità dei 1 380 minuti di ognuno dei due mercati compagni) prendevano la riga del compagno con
  l'ultimo istante non successivo a quello della decisione sulla griglia dei minuti del compagno, che contiene i minuti
  riempiti. Un minuto riempito esiste in tempo reale solo quando si chiude la prima barra vera dopo il buco: quando la
  riga trovata era un minuto riempito di un buco ancora aperto all'istante della decisione, la colonna usava un valore
  che non esisteva ancora. Accadeva nello 0,14-1,07 % delle righe di decisione 2017-2023, secondo il mercato e il
  compagno (2 colonne su 59; il valore cambia davvero nello 0,08-0,97 % delle righe). Delle altre 57 colonne, le
  `x_rv60` dei mercati esterni sono state ricalcolate con la regola causale e coincidono al bit; le altre leggono solo
  la serie del mercato stesso, e la lettura del codice non vi ha trovato lo stesso schema.
- **Chi l'ha trovato.** L'audit causale della prova d'esame del quando (rapporto, sezione 8.9), prima dell'apertura
  dell'esame; nessuna riga dal 2024-01-01 in poi era stata letta. La prova dello spostamento dello stadio 4 (rapporto,
  sezione 6.4) non poteva vederlo per costruzione: taglia i compagni dal file già riempito.
- **Effetto sui numeri.** Misurato sugli anni già letti: con le colonne causali le AUC dello stadio 4 cambiano al più di
  2,6·10⁻⁴ per piega; le medie sul 2019-2023 sono 0,864111, 0,852780 e 0,838706 (Nasdaq, S&P 500, oro) contro 0,864193,
  0,852708 e 0,838706 del modello congelato. Fino alla versione 1.0 il rapporto pubblicava il valore del modello
  congelato con quattro decimali (0,8642, 0,8527, 0,8387); dalla versione 1.1 pubblica 0,864, 0,853 e 0,839 (sezione
  8.2), il valore del modello con le due colonne causali, uguale al terzo decimale a quello congelato. Il vantaggio
  sulla regola orario più volatilità cambia della stessa quantità, e 13 anni-mercato su 15 restano sotto 0,01. I
  risultati a valle (stadi 5 e 6, «dal quando al sistema», sistema completo su MNQ) sono stati calcolati col modello non
  causale, e lì l'effetto della correzione non è misurato.
- **Correzione.** Emendamento 1 al piano sigillato della prova d'esame, sigillato prima dell'apertura: la riga del
  compagno è l'ultima già disponibile alla chiusura della barra della decisione, cioè all'istante della barra più un
  minuto (la regola che lo stadio 2 usava già per i mercati incrociati), con un'età massima di 60 minuti; il modello della prova d'esame è stato riallenato con le due
  colonne causali, e il validatore le ha ricalcolate con codice proprio, al bit. Le uscite dello stadio 4 della pipeline
  non sono state rigenerate.
- **Lezione.** Un minuto riempito ha due tempi, il minuto che rappresenta e il momento in cui comincia a esistere: una
  colonna che legge un altro mercato deve usare il secondo, come facevano già le colonne dei mercati incrociati.
- Questa voce esiste solo nell'elenco pubblico: l'elenco privato si ferma alla 81.
- **Aggiunta del 25/11/2026.** La Fase 0 del Progetto 2 (voce 85) ha misurato l'effetto di questa correzione sul solo
  modello del quanto M59 dello stadio 5. Restano non misurati il resto dello stadio 5, lo stadio 6, «dal quando al
  sistema» e il sistema completo su MNQ.
- **Aggiunta del 25/11/2026: esito del controllo su M59.** Il controllo ha confrontato l'R² di prova di M59 (media delle
  cinque pieghe 2019-2023, tolleranza ±0,002) con le colonne causali e la griglia rifatta contro le uscite congelate. MES
  e MGC: equivalenti, entro ±0,002 sulla media. MNQ: non risolto entro ±0,002. Lo scarto di MNQ nasce dalla griglia
  rifatta, non dalle due colonne: alla cella congelata della griglia la differenza è −0,000012. Nessun R² di M59 è
  stampato nel rapporto o nel README; le righe dello sweep di M59 nel registro pubblico restano quelle calcolate con le
  colonne congelate.

## Voce 84 — 24/11/2026 · prova d'esame del quando: canarini sulla scala sbagliata, un controllo di una riga, lettura del codice non conforme

- **Che cosa era sbagliato.** Nel piano sigillato della prova d'esame: (a) tre canarini erano scritti con la scala
  sbagliata. CM-b (mondo nullo) allenava i modelli su etichette permutate ma li misurava sulle etichette vere, con la
  tolleranza di un punteggio indipendente da quelle etichette: un modello allenato sul rumore resta una funzione di
  colonne informative, e la sua AUC varia su una scala molto più grande; non passava su nessun mercato. CP-a e CP-c
  (effetti piantati) dimensionavano l'effetto piantato sull'errore di un'altra quantità. CP-a usava l'errore della
  coppia modello meno regola, mentre il punteggio piantato è molto meno correlato con la regola: nella misura corta
  l'effetto piantato stava a 1,9-3,2 deviazioni proprie invece di circa 7, e CP-a non poteva passare. CP-c usava
  l'errore dell'AUC del modello: l'effetto stava a 4,3-4,8 deviazioni, e sull'oro sarebbe fallito circa una volta su
  quattro. (b) Un canarino, CC-e, non si poteva eseguire senza tenere in memoria righe dell'esame. (c) Un
  controllo d'avvio cercava l'impronta del commit del tag dello studio invece di quella dell'oggetto tag: un errore di
  una riga. (d) La prima lettura indipendente del codice, del validatore, ha detto «non conforme»: il registro d'accesso
  non scriveva le letture già fatte se il processo si fermava a metà (gravità media), più cinque punti di gravità bassa.
- **Chi l'ha trovato.** (a) CM-b e (b)-(c) l'esecutore nella misura corta prima dell'apertura, che ha fermato la corsa;
  CP-a e CP-c la revisione critica dell'emendamento; (d) il validatore.
- **Effetto sui numeri.** Nessuno su nessun verdetto: tutto è stato corretto prima dell'apertura dell'esame, e nessuna
  regola del verdetto è cambiata (ipotesi, soglie, effetto minimo, semi della misura, regole della potenza, N). I numeri
  della potenza sono stati rifatti con i punteggi causali e le stesse regole: H3 passa dal 32,2 al 33,2 % sull'S&P 500 e
  dal 62,6 al 62,2 % sul Nasdaq, e nessun verdetto massimo cambia. L'emendamento elenca tutti i 25 cambi a criteri
  sigillati (rapporto, sezione 8.9). CP-a e CP-c sono
  stati riscritti **dopo** la misura corta, e l'emendamento lo dice; la sostituzione di CC-e dà una garanzia più debole di
  quella sigillata, dichiarata nell'emendamento. Una seconda nota, decisa dall'autore, ha ammesso nel confronto al bit tre
  campi di macchina (picco di memoria, durata di un test, impronta di un file di soli tempi), senza effetto su modelli,
  dati, punteggi o canarini. All'apertura i canarini erano 59 su 59 verdi.
- **Correzione.** Emendamento 1 e le sue note 1 e 2, ognuno sigillato prima dell'apertura; CM-b in un mondo senza
  informazione con la scala teorica; CP-a e CP-c tarati sull'errore del canarino stesso con dati 2017-2023 e semi nuovi;
  CC-e sostituito da una variante che non legge righe dell'esame; il controllo corretto; una riga di registro scritta
  appena ogni lettura ritorna; una seconda lettura del codice, «conforme».
- **Lezione.** Un canarino a soglia fissa va tarato sull'errore della quantità che misura, non su quello di una
  quantità vicina; una corsa corta prima di quella vera lo scopre a poco prezzo, e ogni cambio scritto dopo deve dire che
  cosa aveva visto.
- Questa voce esiste solo nell'elenco pubblico: l'elenco privato si ferma alla 81.

## Voce 85 — 25/11/2026 · Progetto 2, Fase 0: controllo della voce 83 sul modello del quanto

- Riguarda il Progetto 2, non cambia nessun numero di questo studio (testo completo: elenco privato, voce 85).
- Nella Fase 0 del Progetto 2 l'audit sull'uso del futuro è stato scritto dopo il verdetto e riletto dal validatore
  prima della chiusura; l'autore lo ratifica come deviazione, non come regola nuova.
- **Aggiunta del 25/11/2026.** Nessun numero stampato nel rapporto cambia; le righe dello sweep di M59 nel registro
  pubblico sono calcolate con le colonne congelate (voce 83, aggiunta sull'esito del controllo).

---

## Voce 86 — 26/11/2026 · estensione: letture accidentali del periodo d'esame, quattro righe del registro riscritte

- Nessun numero pubblicato cambia.
- (1) Letture accidentali del periodo d'esame 2024-2025 durante l'estensione (rapporto, sezione 8.10), nessuna usata:
  le accuratezze per anno 2024 e 2025 di una cella del momentum sull'oro e i netti per semestre dal 2024-H1 al 2025-H1
  di una cella dell'oro a 15 minuti, viste costruendo lo scenario dei costi; i p del 2024-2025 dell'esame del quando,
  stampati dallo strumento dell'Holm cumulato (la soglia dipende solo da N); l'escursione media dell'ultimo anno, usata
  per il capitale minimo, sta dentro la finestra d'esame (volatilità, non rendimenti).
- (2) Quattro delle 18 righe dell'estensione nel registro privato sono state riscritte lo stesso giorno, prima della
  pubblicazione: lo stato dei volumi a 5 minuti (potenza 62 %, chiusa per il budget dei dati, non per potenza) e di ADX,
  DMI e flussi degli ETF (potenza non calcolabile), e il prefisso dei percorsi delle fonti.
- Anche nell'elenco privato, voce 86, scritta lo stesso giorno.

---

## Voce 87 — 27/11/2026 · ultima campagna «capitale e costi»: tre scostamenti dichiarati

- Nessun numero pubblicato cambia. L'esito (nessuna candidata esaminabile, clausola di chiusura scattata) non dipende da
  questi scostamenti.
- (1) Le tre candidate del blocco 2 sono state scelte con filtri decisi guardando l'elenco già ordinato per netto
  (rapporto, sezione 8.10). La selezione è stata per netto, quindi può solo gonfiare l'effetto delle tre, e questo rende
  più solido il loro «non esaminabile»; per le righe non scelte la potenza non è stata calcolata, salvo il controllo
  informativo del punto 3.
- (2) Le regole del calcolo della potenza del blocco 3 sono state scritte e messe in un commit prima del calcolo, ma dopo
  aver visto le candidate, e non sono state sigillate.
- (3) Un controllo informativo fuori dalle candidate, la rottura giocata al contrario sul Nasdaq a 30 minuti, ha dato
  3,5 % col proposer e 33,5 % col validator: più dei 10 punti della regola dello stop. Lo scarto viene dalla deviazione
  standard per operazione. Il valore ritenuto realistico è quello basso, perché viene dalla dispersione misurata della
  regola stessa (il validator trova 1,7 % nel decile più alto di volatilità, vicino ai momenti di allarme in cui la regola
  entra). Il lavoro non si è fermato, perché la regola dello stop valeva per le candidate: una decisione della sessione,
  scritta nei file. Nessuno dei due valori arriva al 60 %. Il 3,5 % del proposer legge il limite inferiore della fonte
  come a un lato, mentre la fonte usa un intervallo a due lati; con la lettura a due lati la stessa formula dà circa 5-8 %
  (8,0 % con 8 000 operazioni, 5,2 % con 6 667).
- Anche nell'elenco privato, voce 87, scritta lo stesso giorno (versione 1.3.1 dello studio).

## Voce 88 — 27/11/2026 · chiusura totale: scostamenti dichiarati

- Nessun numero pubblicato cambia. L'esito (nessuna prova eseguita, nessun dato comprato, clausola di chiusura scattata)
  non dipende da questi scostamenti.
- (1) Il validator, ricalcolando con codice proprio la potenza dei blocchi B e C, ha trovato tre scarti oltre 10 punti,
  nessuno decisivo (rapporto, sezione 8.12): la potenza lorda delle uscite senza decadimento (76-77 % contro 90,8 %); la
  cella più favorevole fra quelle mai eseguite della mappa dei margini (una riga diversa da quella che il piano
  assumeva: 19,8 % contro 0,83 % senza decadimento, 0,37 % col metro della casa); e una delle sedici strategie del
  catalogo con più serie indipendenti (41,5 % contro 1,8 %). Tutte restano sotto il 60 % col metro; il verdetto del
  validator è «decisioni confermate, tre scarti elencati», non un CONFIRMED pieno. Il filtro sulla sicurezza senza
  decadimento sta sulla soglia (59,96-61,4 % secondo la deviazione usata), non 0,04 punti sotto; decide il metro (0,68 %).
- (2) Nei file delle quote al minuto un gruppo di righe va dal 2022-04 al 2025-03: la libreria lo decodifica e la lettura
  scarta le righe dal 2024-01-01 prima di ogni calcolo, con errore duro sul massimo (ultimo istante letto dai grezzi
  2023-12-31). Il periodo d'esame non è stato aperto e nessuna decisione è stata presa su quei dati. Tre ingressi sono
  però risultati salvati che comprendono il 2024-2025: la riga 3897 del registro per le 216 celle mai eseguite (finestra
  di test 2020-01 → 2025-09), due candidate del blocco A (le numero 8 e 9) e la riga 669 di O3 (finestra 2015-2026).
- (3) La vendita di volatilità (O3) non è stata rifatta, per decisione della sessione di lavoro; la sua versione al netto
  delle code (H5-O3n) è «non esaminabile» per potenza (scenario centrale sotto il 40 %); la tabella dei broker non è stata
  usata nei conti (la regola dei costi ammette solo il listino di Interactive Brokers e il file dei costi). Se
  Interactive Brokers accetti un residente svizzero non è stato verificato in questa sessione.
- (4) La delega ha riaperto uno studio che il piano del progetto dava chiuso; la contraddizione è scritta nel registro
  delle decisioni del piano. Il tetto di spesa della delega era vuoto e valeva la regola dei 20 euro; non si è speso
  niente.
- (5) Il registro pubblico ora si costruisce da quello privato con un'esclusione: il privato contiene, oltre alle 38
  righe della chiusura totale, 23 righe descrittive del Progetto 2 (fase 1 e torneo dei metodi, un progetto successivo
  fuori da questo studio), e lo script di costruzione le toglie per prefisso di campagna con un conteggio atteso (opzione
  nuova); le prime 7 356 righe sono identiche a quelle della versione 1.3.1. `ledger/method_coverage.csv` copre ancora le
  112 campagne del 14/11, non le 21 aggiunte dopo. Le quattro domande del blocco C contano 20 celle nel registro (la
  versione a 13,5 anni della prova sull'esposizione è una sensibilità della sua cella, non una cella).
- (6) Il controllo dei costi (`controllo_costi.py`) passa sul repository di lavoro della chiusura e **fallisce sul
  repository di questo studio con 52 righe, tutte in `phase1_lstm/`**: costi storici della fase 1 chiusa, invariati dalla
  1.3.1; nessun conto di questa delega li usa; l'elenco delle occorrenze storiche ammesse non si tocca.
- (7) Codice non in git prima della corsa, in tre casi: i due script della potenza delle 12 candidate dei broker sono nello
  stesso commit delle loro uscite; la prima corsa del blocco B e di quello C è partita prima del commit; lo script del
  validator non era tracciato quando ha girato. Il controllo dei costi delle prime corse guardava solo la sottocartella; le
  uscite finali di B e C vengono da rifacimenti dopo il commit, con il repository intero verde.
- La stessa voce è nell'elenco privato (voce 88).

## Voce 89 — 27/11/2026 · controllo costi sul repository dello studio: le 52 righe di `phase1_lstm/`

- Nessun numero pubblicato cambia. La voce 88 (punto 6) diceva che il controllo dei costi fallisce su questo repository
  con 52 righe, tutte in `phase1_lstm/`; questa voce dice che cosa sono. Tabella completa riga per riga in
  `docs/COST_CHECK_PHASE1.md`.
- Delle 52 righe: 33 sono costi storici scritti a mano della fase 1 (un costo per giro di 0,0264 %, fatto di
  0,0164 % di spread e 0,01 % di slippage, e qualche altro default); 8 sono default a zero; 8 sono
  docstring, esempi d'uso o messaggi d'errore; 3 sono formule che leggono il cost book e non cablano nessun
  costo (falsi positivi).
- Perché restano: il codice della fase 1 è chiuso, spento e conservato com'era, per poter riprodurre i suoi numeri;
  cambiarlo cambierebbe i numeri storici. L'elenco delle occorrenze storiche ammesse del controllo non si tocca mai
  (regola permanente), perciò la strada scelta è questa nota.
- Che cosa ne dipende: nessun numero della fase 2 (`pipeline/`, `scripts/`, registro pubblico, conclusioni); `grep`
  non trova lì nessun import di `phase1_lstm`. I totali ritirati della catena LSTM (rapporto, sezione 9: +24,06 %,
  −13,16 %, −21,84 %, −14,22 % [N100]; +0,01148 % [N104]; da +34,4 % a +88,8 % [N107]) sono stati prodotti col modello
  di costo della fase 1, prima dei costi ufficiali del 09/10/2026; il ricalcolo coi costi ufficiali è [N102]. Niente
  viene cambiato.
- Anche nell'elenco privato, voce 89 (stesso contenuto, nomi dei file interni). Rilevato dalla sessione di lavoro
  (Claude Opus 5.5, 27/11/2026).

## Voce 90 — 06/12/2026 · estensione ad alta frequenza, fase 1: scostamenti dichiarati

- Nessun numero pubblicato cambia, e nessun esito dell'estensione (rapporto, appendice I) cambia: i 20 p, le cinque celle
  FALSIFIED, le quattro descrittive, la regola sul flusso degli ordini («non vale la pena») e il kill della fase non scattato
  restano quelli del verdetto del validator, che ha riprodotto la corsa al bit.
- Trovati dal validator (quattro punti):
  1. un input del terzo modello, «minuti dall'ultima uscita», è contato in barre e non in minuti di orologio (coincidono
     dentro la sessione, non a cavallo di pause e fine settimana); usa solo il passato. Con i minuti di orologio cambia fra
     l'1,5 % e il 9 % delle operazioni tenute e D meno B si sposta di al più 0,31 bps nelle celle con verdetto (0,53 in una
     cella descrittiva), molto sotto il costo;
  2. il seme del modello canarino E è diverso dal piano; rifatto col seme del piano coincide al bit;
  3. l'insieme di sessioni ricampionate per l'intervallo a blocchi non era scritto nel piano; con due altre scelte i limiti
     di D meno B si spostano di al più 0,01 bps nelle cinque celle FALSIFIED e fino a 0,12 bps nelle celle descrittive a 60
     e 120 minuti;
  4. alla tabella dei risultati mancava la testa chiesta dal piano (impronta dei costi, N e soglie, pieghe non misurabili,
     raccomandazione); ora è nel rapporto della fase.
- Trovati dalla revisione critica di fine stadio (nove punti): il manifest della corsa non registra le impronte degli
  ingressi, quindi alcuni controlli sono stati fatti solo durante la corsa; una procedura di null è stata riscritta invece
  di usare il modulo congelato, con i bordi delle pieghe presi dai timestamp; il lato causale del canarino d'esecuzione è
  molto negativo a 5 minuti ed è verde solo perché il criterio sigillato è a un lato (causa probabile l'inversione a un
  minuto, non verificata); l'interruttore dell'uso del futuro sta dentro funzioni di produzione; mancano alcuni test (buchi
  piantati, volatilità nulla, pause); il canarino a segnale piantato K-C5 è verde di poco (p 0,0064 contro 0,01) con scelte
  della simulazione fatte dall'executor e non sigillate, prese dopo una prima configurazione che non rilevava il segnale
  piantato; una regola di spareggio per una soglia non era scritta nel piano
  (usata una volta); il rigioco del validator è durato 2 h 22 min senza prendere il lucchetto delle corse pesanti (nessun'altra
  corsa pesante era attiva); il file di stato è stato aggiornato 24 secondi dopo il sigillo che ne conteneva l'impronta, e
  la nota 1 del piano l'ha sanato senza cambiare criteri.
- Dichiarati nell'appendice I del rapporto e non nuovi: l'emendamento 1, scritto dopo che il canarino K-C2 era risultato
  rosso in una cella (MGC 120'), ne ha ridefinito la riga ed è l'unico criterio sigillato cambiato; prima del suo sigillo i
  primi canarini avevano scritto una statistica reale di D meno B su MGC 120' (pieghe 2020-2021, z −0,20, cella
  descrittiva) e le quote tenute da D; l'esclusione di MNQ 120' è stata decisa dall'autore prima della corsa vera e di
  qualunque netto, D meno B o p di D della corsa vera (esistevano solo la statistica dei primi canarini su MGC 120', lo z
  di E meno B e le quote tenute da D). Altri due scostamenti minori, dichiarati dall'executor, sono giudicati nel verdetto
  e non elencati qui.
- La lista privata ha una voce 90 con lo stesso contenuto e i nomi dei file e le righe interne. Trovati dal validator e dal
  revisore critico (Claude Fable 5.2, 06/12/2026).

---

## Voce 91 — 09/12/2026 · controlli contro la distribuzione nulla, versione 2.2.1: errore di procedura e correzioni

- Nessun numero pubblicato cambia: ogni percentile, p e p corretto con Holm dell'appendice J è quello che il validator ha
  ricalcolato dai grezzi (scarto massimo 0). Trovati dal validator (punti 1, 3), dal controllo dei costi (punti 4 e 7) e
  dalla revisione critica del testo (punti 2, 5, 6).
  1. Procedura: prima della nota degli sha del codice (09:19:43 UTC dell'8/12) l'executor ha girato quattro prove su una
     frazione delle estrazioni (n 99/49), coi semi sigillati. Due hanno un canarino «fallito» (n di 50 e 20 estrazioni), e la
     quarta ha prodotto numeri completi alle 09:14 UTC, prima della nota. Nessuna era scritta nel log di esecuzione. Il codice
     sigillato le riproduce al bit, quindi non risulta nessuna scelta presa dopo averle viste. Regola d'ora in poi: ogni
     corsa, anche a frazione, nel log, e nessuna statistica vera prima del sigillo del codice.
  2. Il piano chiedeva i 100 p nel registro come «controllo descrittivo» (§10) e non erano stati scritti; ora lo sono, fuori
     dall'N cumulato (`ledger/ledger_null_controls_2026-12.csv`).
  3. Punto 5 del piano (quota di mesi positivi del long per asset): il canarino col futuro non resta sotto, sta al 100°
     percentile; la statistica è fuori famiglia e non decide.
  4. Un falso positivo dello scanner dei costi nel codice di S1 (`costi` rinominato `tot_spesa`, cinque righe, stessa logica
     provata al bit).
  5. Costi: le eccezioni alla regola dei costi sono due, non una: la SEC fee di S1 e il finanziamento della leva di S1.17
     (T-bill + 1,5 %), entrambi importati dallo studio chiuso.
  6. Mediana dei 90 percentili di E0: 45,5 (il verdetto scriveva 45,8, il 46° valore ordinato).
  7. Lo stesso falso positivo del controllo dei costi nel codice con cui il validator ha ricalcolato i numeri (`costi`
     rinominato `tot_spesa`; i tre file ricalcolati restano identici al byte).

## Voce 92 — 24/12/2026 · le prove di dicembre non rispettano la clausola di chiusura (versione 2.3.0)

- **Che cosa era scritto.** Lo studio è chiuso e «si riapre solo con un dato nuovo mai usato o con un cambiamento di
  costi documentato» (sezioni 8.11 e 8.12, README), con la sola eccezione dichiarata dell'estensione di dicembre
  (appendice I.1).
- **Che cosa è successo.** Fra l'8 e il 24/12/2026 l'autore ha fatto altre prove sui micro future, in gran parte su anni
  di dati già in casa e già letti (appendice K). La conferma del «quando» e i rigiochi dell'agente hanno usato dati non
  ancora letti.
- **Effetto.** Nessun numero pubblicato cambia. La frase sulla chiusura non descrive più il comportamento seguito: i
  risultati di dicembre si aggiungono come appendice, con il loro conteggio, e non come conferme.

## Voce 93 — 24/12/2026 · il periodo di conferma è stato aperto (versione 2.3.0)

- **Che cosa era scritto.** Il periodo dal 28/9/2025 è descritto come tenuto chiuso per la conferma, con i file mai
  convertiti né letti (rapporto, 5.1, 5.2, 8.9, 8.13, 10.1, glossario, riga N-29 dell'appendice H; README;
  `docs/reproduce.md`, 1.4; preprint).
- **Che cosa è successo.** Il 22/12/2026, con l'autorizzazione dell'autore, i file del 28/9/2025 - 16/10/2026 sono stati
  letti una volta per confermare la regola semplice del «quando» (appendice K, punto 9). Lo stesso giorno alcuni sono
  stati letti e convertiti anche per preparare una prova sull'agente mai eseguita: solo controlli tecnici, nessun
  risultato calcolato.
- **Che cosa era impreciso prima.** «Mai letti» valeva per i file comprati per la conferma, non per il periodo di
  calendario: la fase 1 aveva usato dati di oro e bitcoin fino ad agosto 2026, e il sistema lento i dati giornalieri di
  S&P 500 e oro fino al 4/9/2026 (rapporto, 10.1).
- **Effetto.** Nessun numero pubblicato cambia. Quel periodo non è più intatto, per il «quando» e per i mercati di quella
  prova. La probabilità data dalla regola risulta troppo alta di 3-16 punti.

## Voce 94 — 24/12/2026 · errori nostri dentro le prove di dicembre (versione 2.3.0)

- Prova sulle notizie: un programma di conteggio, chiesto dal validator, ha letto orari, contratti e minuti mancanti del
  2022-2025 (nessun prezzo) prima del congelamento delle regole; la parte con le serie adattate non è giudicata.
- Falsa rottura: il testo dello studio di costruzione non descriveva la regola misurata (seguendolo si ottengono
  risultati più bassi del 20-30 %). Trovato dal validator prima della verifica, che ha usato la regola misurata.
- Conferme di volume e trend: la prova riapriva chiusure precedenti con un'approvazione generica dell'autore, non con la
  frase prevista dal piano. Segnalato dal validator.
- **Effetto.** Nessun numero delle versioni precedenti cambia.

## Voce 95 — 25/12/2026 · tredici famiglie: 12 celle senza posizioni contate come valutate (versione 2.3.0)

- **Che cosa era sbagliato.** Delle 1 127 celle date per valutate, 12 non hanno mai aperto una posizione: sono le regole di
  carry su un solo mercato con una soglia (5 % o 10 % l'anno) mai superata. Erano chiamate «non rilevabili».
- **Conto giusto** delle 1 139 celle: 273 smentite, **842** non rilevabili, 12 senza nessuna posizione, 12 non provate.
- **Dove.** Rapporto 5b, 8.1 (riga D) e 10.3; mappa di copertura (D2) e appendice H; `ledger/README.md`; riassunto delle
  campagne; `reports/README.md`; `reports/2026-10_to_11/thirteen_families.md`; preprint 6.4 e 9. Dove questi testi dicono
  ancora 854, vale questa voce.
- **Effetto.** Le righe restano nel registro con p = 1: N, soglie e verdetto (nessuna cella passa) non cambiano.

## Voce 96 — 25/12/2026 · celle mai eseguite: il conto era incompleto (versione 2.3.0)

- **Che cosa era sbagliato.** La riga Z della tabella 8.1 dà 283 righe senza data più una sigillata e mai lanciata. Tre
  delle 283 sono voci d'archivio, non celle mai eseguite; e altre 60 righe con la data, compresa quella sigillata, non sono
  mai state eseguite.
- **Conto giusto.** Nel registro le righe mai eseguite sono **340**.
- **Effetto.** Verdetti e N non cambiano.

## Voce 97 — 25/12/2026 · «101 celle sotto 0,05 sono circa quelle del caso» (versione 2.3.0)

- **Che cosa era sbagliato.** La frase, in `reports/2026-10_to_11/thirteen_families.md`. Con le 1 115 celle che hanno aperto
  una posizione il caso ne dà circa 56 sotto 0,05, non 101; 40 delle 101 sono nella famiglia della rottura d'apertura
  (78 celle).
- **Come leggere l'eccesso.** Le celle sono correlate, quindi non è una prova. Un p basso qui vuol dire fare meglio di
  ingressi a caso con la stessa esposizione, e spesso significa perdere meno.
- **Effetto.** Nessuno sul verdetto: nessuna cella passa il criterio sigillato.

## Voce 98 — 25/12/2026 · il broker «che un residente svizzero può usare» (versione 2.3.0)

- **Che cosa era sbagliato.** I README e la riga dei broker della tabella 8.1 dicevano che il broker più economico è uno che
  un residente svizzero può usare. Non è stato verificato se lo accetta (errata 88).
- **Testo giusto.** «Il broker più economico che pubblica il suo listino».
- **Effetto.** Nessun numero cambia.

## Voce 99 — 25/12/2026 · deriva notturna: 3 varianti su 11 passano l'esplorazione, non 0 (versione 2.3.0)

- **Che cosa era sbagliato.** Il verdetto «0 su 11» per la deriva notturna su SPY e QQQ (S3). Tre varianti (S3.02, QQQ ogni
  notte; S3.05, SPY, e S3.06, QQQ, sopra la media a 200 giorni) soddisfano tutti e sette i criteri sigillati e il controllo
  di potenza. Il settimo criterio (Benjamini-Hochberg al 10 % sulle 56 varianti di S2, S3 e S6) non era mai stato
  calcolato. Si può ricalcolare dal registro pubblico, righe 2880, 2883 e 2884 di `ledger/ledger.csv`.
- **Esito giusto.** 3 su 11 in esplorazione. Secondo il piano due di esse (S3.06 e S3.02) sono finaliste; l'unica conferma
  ammessa, in avanti su carta, non è mai stata fatta.
- **Sbagliato anche.** La frase di `eight_strategies.md` secondo cui il lordo era sotto i costi: era circa 4 bps per notte
  contro circa 2,2. Le frasi per cui nessuna prova, o nessuna regola direzionale, ha passato il proprio criterio di guadagno
  non valgono per S3: valgono solo per i risultati confermati.
- **Non è un vantaggio dimostrato.** Contro il comprare e tenere a pari volatilità la differenza non si distingue da zero (da
  −0,4 % a +1,4 % l'anno), un centesimo di scivolamento per ordine annulla il guadagno, e nel 2020-2025 (descrittivo,
  periodo già letto) tutti gli intervalli contengono lo zero.
- **Come è sfuggito.** La revisione interna del 7/10/2026 aveva già trovato l'errore, che non è stato riportato nella versione
  pubblicata.
- **Dove.** README (conclusioni principali, riga D), rapporto 5b, 8.1, 8.7 e appendici D e H, mappa di copertura (D5),
  riassunto delle campagne, `reports/README.md`, `eight_strategies.md`: corretti nella versione 2.3.0. Il preprint in `paper/`
  (6.6, etichetta P39) tiene il vecchio testo fino alla sua prossima versione: vale questa voce.
- **Effetto.** La conclusione generale, nessun vantaggio dimostrato, non cambia.

## Voce 100 — 25/12/2026 · soglie di pareggio scritte senza i momenti a cui si riferiscono (versione 2.3.0)

- **Che cosa era sbagliato.** Le quote di versi giusti necessarie per pareggiare (per esempio 52,9 % e 50,8 % sul Nasdaq,
  55,1 % sull'S&P 500, 58,7 % e 52,5 % sull'oro, 52,1 % e 53,8 % a 30 minuti, 57-60 % sull'oro a 15 minuti) potevano essere lette come valide per un momento qualsiasi.
- **Lettura giusta.** Su Nasdaq e S&P 500 (e bitcoin) sono misurate nel decimo dei momenti che il rilevatore indicava come
  più mossi; sull'oro sui segnali di un sistema provato (S1); i valori a una sessione usano una decisione per ogni
  sessione. Il 57-60 % sull'oro è misurato sui segnali del decile alto del rilevatore. Fonte: `report/figure/pareggio_per_orizzonte.csv`, colonna `momenti`.
- **Dove.** README, rapporto 5b, 8 e riga F della tabella dei capitoli, `docs/ANALYSES.md`, i due README di `pipeline/`, la
  sintesi del rilevatore e il preprint in `paper/`: corretti nella versione 2.3.0.
- **Effetto.** Nessun numero cambia.

## Voce 101 — 25/12/2026 · tendenza a 12 mesi sul paniere di future: il confronto col caso non è valido (versione 2.3.0)

- **Che cosa era sbagliato.** La linea E1 della mappa di copertura diceva «smentita: lordo non distinguibile dal caso
  (p 0,42)». Per i segnali a 12 mesi il caso, una permutazione dei segnali a blocchi di 12 mesi, conteneva parte del
  guadagno: quel p non è una prova sulla regola. Vale lo stesso per i p della tendenza a 12 mesi (P3: 0,393 e 0,519) e
  della classifica a 12 mesi (P3b: 0,539 e 0,507).
- **Lettura giusta.** Per la tendenza a 12 mesi: non dimostrata; fuori campione non batte lo stare in acquisto. Per la
  classifica a 12 mesi il p non vale, e il «no» resta per altre prove che non usano il caso. Il carry puro e le versioni a 1 e
  3 mesi non sono toccati. Per la combinazione di carry e tendenza a 12 mesi (P7) il p non è affidabile, e il «no» resta
  per l'intervallo fuori campione, che comprende lo zero. L'etichetta era «smentita» (registro, stato `failed`, invariato) e il sostegno che le dava il p
  è caduto.
- **Come è stato trovato.** Un controllo interno del 25/12/2026 sui casi costruiti spostando i segnali nel tempo.
- **Dove.** `ledger/coverage_map.csv` (linea E1), appendici del rapporto, sintesi della campagna del 06/09: corretti o
  annotati nella versione 2.3.0.
- **Effetto.** Nessun numero riportato cambia. La conclusione generale, nessun vantaggio dimostrato, non cambia.

## Voce 102 — 25/12/2026 · «la tendenza perde contro il caso 11 volte su 11» vale solo per le 30 regole (versione 2.3.0)

- **Che cosa era sbagliato.** La linea A4 mette quella frase su una linea che comprende anche la rete LSTM e gli stadi 0
  sugli ETF.
- **Lettura giusta.** La frase vale solo per le 30 regole confrontate con ingressi a caso. Per la rete LSTM e gli stadi 0
  il caso era difettoso per i segnali lunghi; il loro «no» resta per gli altri criteri.
- **Dove.** Appendice H dei due rapporti e `ledger/coverage_map.csv` (linea A4): annotati nella versione 2.3.0.
- **Effetto.** Nessun numero cambia.

## Registro degli errori degli agenti (16-18/09/2026)

Registro separato, append-only, tenuto dal 16/09/2026 durante le campagne di esplorazione del sistema a ruoli di allora
(agente-segnale, agente-ricerca, agente-dati, agente-validazione, coordinatore), e unito all'elenco privato il
21/11/2026 (voce 79). Ogni riga: data, campagna, dove stava l'errore, errore, chi l'ha trovato, stato.

I conteggi, presi dalla tabella del registro (righe che cominciano con una data nella sezione «Registro degli errori
degli agenti» di `pipeline_pulita/docs/pipeline_pulita/ERRATA.md`, colonne separate da `|` non preceduti da `\`):

| che cosa | quanti |
|---|---:|
| errori registrati | **65** (16/09: 4 · 17/09: 24 · 18/09: 37) |
| trovati dall'agente di validazione | **55** (54 da solo, 1 insieme all'agente-segnale) |
| trovati dall'agente-dati | 4 (uno insieme al coordinatore) |
| dichiarati dal coordinatore stesso | 3 |
| trovati dall'agente-segnale | 2 |
| trovati da un test di troncamento | 1 |
| ancora «aperti» alla data dell'unione | 2 (entrambi del 18/09, sul portafoglio a pesi dichiarati) |

Dove stava l'errore (colonna «dove»; una riga può nominare più ruoli): il coordinatore è nominato in 20 righe,
l'agente-segnale in 14, l'agente-ricerca in 4, il lavoro della validazione stessa in 2; le altre 26 nominano solo il
codice, il runner, il disegno o il rapporto, senza un ruolo.

Molti degli errori trovati dalla validazione sono letture sbagliate nei rapporti (un effetto attribuito al segnale
che era l'orologio o la deriva, un seme fortunato chiamato «fatto», una fase di campionamento fortunata) o difetti del
codice di un runner; in molti casi il verdetto finale non cambiava, ma cambiava la sua spiegazione.
È la ragione per cui il verdetto lo dà un agente diverso da chi ha eseguito (rapporto, sezioni 6.8 e 7.3).
