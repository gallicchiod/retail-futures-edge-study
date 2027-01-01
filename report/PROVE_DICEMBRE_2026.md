# Appendice K. Prove di dicembre 2026 dopo la chiusura

*Versione 2.3.0. Questa appendice non cambia nessun numero delle sezioni 1-13 e delle appendici A-J; le
correzioni di quei testi sono nelle errata 95-102.
Traduzione inglese: [`DECEMBER_2026_TRIALS.md`](DECEMBER_2026_TRIALS.md). In caso di differenze prevale questo testo.*

## K.0 Che cosa è successo, e come leggere

Lo studio si è chiuso il 27/11/2026 con una clausola sigillata: si riapre solo con un dato nuovo mai usato o con un
cambiamento di costi documentato (sezione 8.11). Fra l'8 e il 24/12/2026 l'autore ha fatto lo stesso altre prove sui
micro future, in gran parte su anni di dati già in casa e già letti. Per queste la clausola non è stata rispettata
(errata 92). La conferma del «quando» (punto 9) e i rigiochi dell'agente (punto 7) hanno usato invece dati che lo studio
non aveva ancora letto. Questa appendice riporta tutte le campagne, comprese quelle fermate, mai partite o non decise; le
letture che non hanno una riga nel registro sono elencate in K.4.

L'unica regola certificata dello studio, una posizione lunga sull'S&P 500 scalata su una volatilità bersaglio, non è
toccata da queste prove. Passa il suo criterio, ma è esposizione al mercato e rende meno del semplice restare lunghi: non
è il guadagno costante che si cercava.

**Parole usate.**

- **R**: il risultato diviso per il rischio dell'operazione (la distanza dello stop). **Centesimo di giornata media**: un
  centesimo del movimento medio di una giornata di quel mercato. **bps**: centesimi di punto percentuale.
- **± x**: errore standard. Gli altri intervalli sono scritti con il loro livello. **σ**: la deviazione standard del
  risultato di un'operazione. **Sharpe**: rendimento medio diviso per la sua variabilità, su base annua.
- **Potenza**: la probabilità che la prova veda un effetto della grandezza scritta, se c'è davvero. **p**: la probabilità
  di un risultato almeno così buono per solo caso.
- **Futilità**: arresto scritto prima nel piano, quando andare avanti non può più cambiare l'esito. **Riapribile**: la forma
  provata non è passata, ma altre forme della stessa idea non sono state provate.
- **Operazione**, **evento**: un ingresso e la sua uscita; un comunicato programmato (inflazione, lavoro, prezzi alla
  produzione, decisione della banca centrale americana, scorte settimanali di petrolio).
- **«Quando»**: il momento in cui lo studio prevede un movimento ampio nell'ora successiva, senza dirne il verso
  (sezioni 8.7 e 8.9).
- **Validator**: un agente di intelligenza artificiale separato che ricalcola i numeri con codice proprio ed emette il
  verdetto. È un controllo interno, non una revisione esterna.
- **Esiti**: «provata, no» (bocciata secondo il criterio del suo piano), «non decisa» (la prova non distingue),
  «non giudicata» (nessun verdetto del validator), «non eseguita».
- **Numeri gonfiati**: un numero scelto guardando gli stessi dati su cui è misurato è più alto del vero. Qui è sempre
  detto.
- Tutti i risultati sono **dopo i costi** dei micro, dal file dei listini ufficiali (sezione 5b), salvo dove è scritto.
  Non si pubblicano coppie lordo e netto della stessa cella, né prezzi o spread.
- Le sigle dei mercati (MES, GC, 6E...) sono nel glossario del [rapporto](RAPPORTO_DI_RICERCA.md).

## K.1 Tabella

| # | domanda | mercati | periodo | operazioni | risultato dopo i costi | potenza | esito | dati consumati |
|---|---|---|---|---|---|---|---|---|
| 1 | Seguire il verso dei primi 5 minuti dopo un evento | MES, MNQ, ZN, MGC, M6E, MCL | 2017 → 26/9/2025 | 2 187 | −0,20 R per operazione (95 %: da −0,28 a −0,12) | non calcolata | descrittiva, nessun verdetto di esistenza | 2017 → 26/9/2025 |
| 2 | Struttura d'ingresso sugli eventi scelta anno per anno (23 modi di entrare) | gli stessi | prove 2020 → 26/9/2025 | 0 ammesse | nessun modo ammesso: la regola scelta è «non operare» | molto bassa, dichiarata | non decisa (piano descrittivo); stima ≤ 0 | 2017 → 26/9/2025 |
| 3 | Ingresso fatto scattare dal movimento del prezzo | gli stessi | 2020 → 26/9/2025 | 0 ammesse | zero operazioni di prova | non calcolata | provata, no (arresto per futilità) | 2017 → 26/9/2025 |
| 4 | 108 regole «di logica» sugli eventi | MES, MNQ, ZN, MGC, M6E, MCL | 2017-2022 | — | nessuna cella batte il non operare (p minimo 0,205) | sotto il 60 % | non decisa; fermata per futilità | 2017-2022 |
| 5 | 655 regole sugli eventi, da scegliere sul 2017-2022 e verificare dopo | MES, MNQ, ZN, MGC, M6E, MCL | 2017-2022 | 93 769 (332 celle, una senza operazioni) | media delle medie di cella −0,077 R per evento; nessuna delle 332 celle con p < 0,05 | 0,5 % contro +0,12 R | fermata a un controllo (BLOCKED), non decisa | 2017-2022 |
| 6 | 353 modi di entrare nei 90 minuti dopo una notizia, scelti ogni anno sul passato | MES, MNQ, ZN, MGC, M6E, MCL | 2019 → 26/9/2025 | 1 337 | −0,12 R per operazione | per un «sì»: 60 % (20 % e 1 % con la correzione) | provata, no per 4 famiglie; 2 riapribili; parte «adattata» non giudicata | 2017 → 26/9/2025 |
| 7 | Un agente di intelligenza artificiale che decide se operare sugli eventi (rigioco) | micro degli eventi | 21/10 → 16/12/2026, 17 eventi | 9 (la regola di base 47) | agente +0,67 R in tutto, base −11,34 R; differenza per evento +0,71 R (90 %: da −0,18 a +1,63) | circa 21 % | non decisa | il tratto rigiocato |
| 8 | Volume e trend a 12 mesi come conferme di quattro regole | 20 future | 2011-2022 | 17 719 | miglioramento +0,014 σ (90 %: da −0,014 a +0,044), p 0,23; il livello delle operazioni confermate è −0,030 σ | circa 52-54 % | non distinguibile | 2011-2022 |
| 9 | Conferma del «quando» su file mai aperti prima | GC, CL, NG, 6E, ES, NQ, ZN | 28/9/2025 → 16/10/2026 | 398-622 segnali per mercato | solo l'ampiezza: nessun verso, nessun guadagno | — | confermata su CL, NG, GC, 6E; non confermata su NQ, ES, ZN | il periodo di conferma, letto una volta per questa prova |
| 10 | Se ai momenti del «quando» si possano aggiungere verso, entrata e uscita | GC, CL, NG, 6E, ES, NQ, ZN | 2017-2021 | 17 912 segnali | nessuna regola candidata; su Nasdaq non dimostrato né sì né no | bassa su un solo mercato | la conclusione «regge in parte» (meno per i segnali rari su petrolio e S&P 500) | 2017-2021 |
| 11 | Tenute da 2 ore a 20 giorni | vari future | costruzione | — | — | — | **non giudicata** | 2017-2021 e storie lunghe |
| 12 | Regola sugli indici: seguire un movimento forte fra le 10 e le 14 di New York e uscire a fine seduta | ES, NQ (micro) | verifica 3/1/2022 → 26/9/2025 | 442 (269 giornate) | −4,6 ± 6,5 bps per giornata operata, p 0,76 | 19 % per un effetto di 5 bps | non decisa, di segno contrario | 2011-2021 (costruzione), 2022 → 26/9/2025 (letto una volta da questa regola; gli stessi anni erano già stati letti da altre prove) |
| 13 | «Falsa rottura»: verifica su anni e mercati mai visti dalla regola | 19 future | 2010-2016 e, per alcuni, 2017-2021 | 6 930 | −4,20 centesimi (95 %: da −5,50 a −2,90), −6,96 bps | — | provata, no | 2010-2021 su quei mercati |
| 14 | Tecniche pubblicate dentro la giornata (87 varianti) | ES, NQ, GC, CL, NG, 6E | 2017-2021 | 208 212 | la migliore di sei tecniche +0,06 ± 0,60 centesimi (4 214 operazioni) | sotto il 60 % | 5 tecniche provate, no (2 solo ai costi misurati), 1 non decisa | 2017-2021 |
| 15 | Il verso del Nasdaq entro un'ora nei momenti del «quando» (modello a 15 misure) | MNQ | costruzione 2017-2021 (esiti 2018-2021) | 1 158 (cella migliore) | +1,23 ± 1,48 bps (cella migliore di sei) | 5-35 % con un vero netto di 2 bps | non decisa (a 120 minuti, operando a ogni segnale: provata, no) | 2017-2021 |
| 16 | Sei segnali messi insieme più il «quando» | 11 micro (MES, MNQ, M2K, MGC, MHG, MCL, MNG, M6E, M6B, MJY, MSF) | 2017-2021 | 1 130 | −1,1 ± 4,2 centesimi per operazione | 34 % (Sharpe 0,4) | non decisa | 2017-2021 |

## K.2 Le campagne, una per una

**1. Primi 5 minuti dopo un evento.** Regola fissa: si segue il verso dei primi cinque minuti. 835 eventi. Piano
descrittivo, senza ipotesi: il validator ha riprodotto i numeri e la riga non entra nel conteggio cumulato. Contata per
evento invece che per operazione la perdita è −0,12 R (95 %: da −0,23 a +0,02), un intervallo che comprende lo zero. Tutti i
tipi di evento sono negativi; anche le scorte di petrolio, il meno negativo (−0,02 R). Una correzione dichiarata di
procedura: un controllo interno ritoccato a corsa già scritta, senza effetto sui numeri.

**2. Struttura sugli eventi, anno per anno.** In nessuno dei sei anni di prova (2020-2025) uno dei 23 modi di entrare
supera l'addestramento sugli anni precedenti, quindi il piano dice «non operare». La regola del punto 1, ricalcolata
nello stesso motore sul 2020-2025, perde 0,21 R per evento. **Limite:** poiché nessun ingresso ha passato il primo passo, stop più
larghi, stop che seguono il prezzo e combinazioni non sono mai stati provati. Il «no» vale per quella procedura.

**3. Ingresso sul movimento.** La regola di scelta, scritta prima, non ha ammesso nessuna configurazione in nessun anno:
le operazioni di prova sono zero, e il piano fissava per questo caso l'arresto. Il «no» dice che niente ha superato
l'addestramento, non che è stato misurato un guadagno negativo sugli anni di prova.

**4. Regole di logica sugli eventi.** Fermata dopo la prima fase perché nessuna delle 108 celle batteva il non operare.
La seconda fase non è stata eseguita e il 2023 → 26/9/2025 non è stato aperto da questa prova.

**5. Stadio 1 sugli eventi.** La prima parte ha misurato 332 celle; 29 hanno media positiva, ma sono le migliori di 332
senza correzione e non sono candidate. La seconda parte (la scelta delle celle) si è fermata a un controllo (una corsa
con zero decisioni), con il rischio accettato prima: **BLOCKED**, nessuna candidata, nessuno stadio 2.

**6. Notizie.** Lasciando scegliere ogni anno le regole migliori del passato si perde; dal 2022 al 26/9/2025 sono −0,15
R su 624 operazioni. Anche senza costi si perderebbe. 0 celle su 353 con p < 0,05, quando per solo caso se ne
aspetterebbero circa 18: la perdita è diffusa. Quattro famiglie (entrata a 2-30 minuti dal dato, rottura del range di
reazione, falsa rottura, tenuta del movimento a 15 minuti) sono «provata, no»: un guadagno medio di 0,12 R per
operazione è escluso (non uno di 0,01-0,02 R). Due (ritorno sul livello rotto, concordanza fra mercati) sono state
provate in una forma sola e restano riapribili. **Errore nostro:** la parte con le serie adattate a mano non è
giudicata, perché un programma di conteggio, chiesto dal validator, ha letto orari, contratti e minuti mancanti del
2022-2025 (nessun prezzo) prima del congelamento delle regole.

**7. Agente di intelligenza artificiale.** Un primo rigioco (15 eventi, dal 21/10 al 10/12/2026): l'agente ha scartato
tutti i 42 candidati; la regola di base da sola faceva −13,85 R. Il testo di istruzioni diceva all'agente che il
generatore in media perde, cosa che probabilmente ha guidato lo scarto totale. Un secondo (17 eventi, tabella): il
vantaggio viene soprattutto dall'essersi astenuto su due decisioni della banca centrale; il verso dell'agente non si
distingue da una moneta (p 0,23). Un rigioco sul passato non è una prova: il modello può conoscere ciò che è successo.
Non sono mai stati eseguiti: un confronto più lungo su eventi del 2025, l'agente che sceglie fra le 332 regole del punto
5, un percorso completo a finestre successive e un catalogo di 46 combinazioni di tecniche (piani scritti, alcuni
sigillati, nessun risultato).

**8. Conferme di volume e trend.** La domanda era se due conferme insieme migliorino quattro regole di base che, tutte e
quattro, perdono dopo i costi. Il miglioramento non si distingue da zero e il livello delle operazioni confermate resta
negativo. Le operazioni sono 17 719, compresi i giorni ambigui di una
delle quattro regole; quelle che entrano nella misura sono 17 672. Quel livello è però stimato troppo basso: in 540 operazioni su 17 672 il costo supera l'1 % del prezzo, in
parte per quote senza senso accettate dal codice; mettendo un tetto al costo il livello sale a −0,023 o a −0,009 σ
secondo il tetto, e l'esito non cambia. **Scostamenti:** la prova riapriva chiusure precedenti e l'approvazione
dell'autore è arrivata in forma generica, non con la frase prevista dal piano; il validator l'ha segnalato.

**9. Conferma del «quando».** I file comprati per la conferma, dal 28/9/2025, non erano mai stati aperti (quello del gas
è stato comprato il 21/12/2026). Altre campagne dello studio avevano però usato altri dati dello stesso periodo di
calendario: l'oro e il bitcoin nella fase 1, i dati giornalieri di S&P 500 e oro fino al 4/9/2026. Il 22/12/2026, con
l'autorizzazione dell'autore, i file sono stati letti una volta per questa prova. Lo stesso giorno alcuni file di quel
periodo sono stati letti anche per preparare una prova sull'agente mai eseguita: controlli tecnici, nessun risultato
calcolato. **Non** è il modello GBM delle sezioni 8.7 e 8.9: è la regola semplice «ora del giorno più volatilità
recente», che dà una probabilità. Il movimento ampio (almeno due volte la mediana recente) è da 2,1 a 3,3 volte più
frequente dopo il segnale, su tutti e sette i mercati. NQ, ES e ZN non sono confermati per un solo criterio dei tre: il
movimento arriva meno spesso di quanto promesso, di oltre 10 punti. Ma:

- la probabilità mostrata è **troppo alta di 3-16 punti**;
- anche dopo il segnale il movimento ampio arriva solo nel 22-45 % dei casi;
- sui mercati confermati GC ed euro sono al limite (con 3 segnali riusciti in meno non passavano);
- non dice il verso e non dice niente sul guadagno. Gli eventi programmati sono esclusi;
- la regola è fatta di ora e volatilità recente: quanto di questo un operatore sappia già senza la regola non è misurato.

**10. Verso, entrata e uscita nei momenti del «quando».** Studio di costruzione sugli anni 2017-2021, con 3 178 righe di
varianti, senza valori p. Per le regole provate il verso non si ricava su oro, gas, euro e Treasury; su Nasdaq non è
dimostrato né in un senso né nell'altro (potenza insufficiente). Su petrolio e S&P 500 il «no» vale per i segnali
frequenti, meno per quelli rari. Un modello lineare sul Nasdaq è positivo prima dei costi
e non si distingue da zero dopo. Su euro e Treasury c'è un piccolo ritorno indietro reale, sotto anche il costo minimo.

**11. Tenute lunghe.** 2 814 righe di varianti. Il validator non le ha rilette: **non giudicata**, nessun numero
in questa tabella; segno e fascia di ogni riga sono nel secondo file di K.4. Ne è uscita la regola del punto 12.

**12. Regola sugli indici.** Costruita guardando il 2017-2021 (+13,1 ± 5,6 bps per giornata, **gonfiato**) e ricalcolata
sul 2011-2016 (+3,3 ± 4,0, non distinguibile da zero e sotto il comprare sempre). La lettura unica del 2022 → 26/9/2025
dà −4,6 ± 6,5; comprare sempre negli stessi giorni, −2,7. Non è «provata, no» perché il caso buono arriva a +6 bps, e la
prova vedeva poco. Dal 24/12 la regola è raccolta in avanti su carta (nessun ordine); non ha ancora niente da giudicare.

**13. Falsa rottura.** La regola, costruita su 7 mercati nel 2017-2021 (+3,54 centesimi su 1 839 operazioni, numero
scelto sugli stessi dati), perde su anni e mercati mai visti dalla regola (altre prove dello studio li avevano già
usati). Lo stesso motore sui 7 mercati di costruzione dà ancora un positivo (+4,12): il guadagno era della scelta.
**Errore nostro:** il testo dello studio di costruzione non descriveva la regola davvero misurata (seguendo il testo si
ottengono risultati più bassi del 20-30 %); il validator l'ha trovato prima della verifica, che ha usato la regola
misurata. La costruzione ha 646 righe nel registro, senza p.

**14. Tecniche pubblicate.** Una sola tecnica, la «zona di rumore», ha passato l'ammissione alla verifica. Con la
variante scelta su dati diversi da quelli misurati fa +0,06 ± 0,60 centesimi su 4 214 operazioni, cioè niente di
distinguibile da zero dopo i costi; la variante poi congelata fa +0,71 ± 0,89 sull'intero campione, numero gonfiato dalla
scelta. Il guadagno che c'è viene solo da S&P e Nasdaq (gli altri mercati perdono), negli stessi giorni della regola del
punto 12 (una non conferma l'altra). Le altre scelte perdono fra −0,8 e −3,9
centesimi. La verifica 2022-2025 non è stata aperta.

**15. Nasdaq entro un'ora.** La migliore di sei celle è +1,23 ± 1,48 bps (gonfiata dalla scelta). Senza marzo 2020 il
netto è circa zero o sotto zero; comprare sempre negli stessi momenti batte il modello in 6 casi su 6; il risultato
dipende da quali momenti del 2017 lo addestrano.

**16. Sei segnali insieme.** Con la scelta fatta su anni diversi da quelli misurati il netto è −1,1 ± 4,2. La variante
«congelata» fa +3,9 ± 5,1, ma è la migliore di otto sugli stessi anni: non è un risultato. Stare sempre lunghi negli
stessi momenti avrebbe reso di più (+5,9 ± 4,6). I guadagni vengono solo dagli indici. La verifica su altri anni non è
stata aperta. Scostamenti dichiarati: una corsa di circa 30 secondi senza il blocco della macchina e un difetto del
codice sul cambio di contratto, corretto dopo, senza effetto sul verdetto.

## K.3 Errori e scostamenti che toccano la validità

- Le prove di questo mese usano in gran parte anni già letti dallo studio: non sono dati nuovi (errata 92).
- Il periodo di conferma (dal 28/9/2025) non è più intatto: è stato letto una volta per il «quando», e in parte per una
  preparazione tecnica senza risultati (errata 93).
- Il 2022 → 26/9/2025 è stato letto in dicembre da più prove (punti 1, 2, 3, 6 e 12), e il 2024-2025 già dall'esame del
  24/11: non è un periodo nuovo per nessuna prova futura su questi mercati.
- Notizie: una parte non è giudicata per un errore di procedura nostro (punto 6).
- Falsa rottura: la regola descritta nel primo rapporto non era quella misurata (punto 13).
- Conferme di volume e trend: approvazione in forma non prevista dal piano (punto 8).
- Molte prove avevano poca potenza: «non decisa» non vuol dire «non c'è».
- Diverse campagne di costruzione non hanno valori p e non hanno correzione per le prove multiple: i loro numeri non
  sono risultati.

## K.4 Il registro

Le righe di queste prove sono in un file a parte, [`ledger/ledger_december_trials_2026-12.csv`](../ledger/ledger_december_trials_2026-12.csv),
con le stesse 14 colonne di `ledger.csv`: **8 199 righe** in 25 campagne, di cui 1 367 con un valore p; 540 di queste
hanno p = 1 per regola (prove non eseguite o non decise, contate lo stesso). Di questi 1 367 p, uno solo è sotto 0,05 (un altro è fra
le righe mancanti elencate in «Lacuna»): è la
ricostruzione 2017-2021 della regola del punto 12, cioè sugli anni su cui è stata costruita. La riga del punto 1 è fuori
dal conteggio cumulato. Nel file non ci sono risultati in denaro, in bps, in centesimi o in R: solo conteggi, quota di
versi giusti (`giuste`, nelle righe degli studi di costruzione), etichette, stati e p. Le colonne con i nomi di file
privati sono ridotte all'impronta.

**I risultati netti, anche quelli negativi,** sono in un secondo file,
[`ledger/ledger_december_net_results_2026-12.csv`](../ledger/ledger_december_net_results_2026-12.csv): almeno una riga per
ognuna delle 8 199 prove (8 276 righe, perché alcune sono misurate su più durate o regole).

| che cosa c'è | righe |
|---|---|
| il risultato dopo i costi, con unità ed errore dove c'è | 1 591 (1 515 prove): 1 122 negative, 467 positive, 2 zero |
| solo il segno e una fascia di t (il risultato diviso per il suo errore) | 5 745, i due studi dei punti 10 e 11: sotto −2 3 495, da −2 a 0 1 400, da 0 a 2 713, sopra 2 104, fascia non disponibile 33 |
| solo il segno | 15 |
| nessun numero, col motivo scritto | 925 |

**Perché non tutti i numeri.** Nei due studi dei punti 10 e 11 il risultato prima dei costi è spesso vicino a zero:
i numeri netti, messi insieme, darebbero il costo di ogni mercato e quindi lo spread, che non si può pubblicare. Per lo
stesso motivo 15 righe hanno solo il segno: sono la prova speculare di un'altra già scritta, o la stessa prova con un altro
livello di costo.

I risultati positivi non sono la prova di un guadagno: molti vengono dagli anni su cui le regole sono state costruite, gli
altri sono celle positive fra centinaia senza correzione, letture secondarie o differenze fra due misure. La colonna `caution` lo dice riga per
riga. I conteggi sono di righe, non di misure distinte: lo stesso risultato compare più volte quando è confrontato con
riferimenti diversi. Nel punto 6 il file dà la media **per evento**: ogni evento conta una volta,
con la media delle sue operazioni, e zero se non ce ne sono (per tutte le famiglie insieme −0,05 R su 643 eventi), la tabella K.1 la media **per operazione** (−0,12 R su 1 337). Valgono gli
esiti di K.1.

Il totale delle righe pubbliche diventa: 7 394 (registro) + 65 (estensione ad alta frequenza) + 8 199 (dicembre) =
15 658 righe di prova, più le 100 righe descrittive dell'appendice J, fuori dal conteggio: 15 758 righe in quattro file.

**Lacuna:** la struttura sugli eventi anno per anno (punto 2), i rigiochi dell'agente (punto 7) e la conferma del
«quando» (punto 9) non hanno righe in questi file, e le loro prove non sono nei totali qui sopra. Mancano anche: circa
5 700 celle guardate a metà strada nello studio su entrata e uscita e riassunte in 4 righe (punto 10), circa 630 varianti
ricalcolate dal validator sulla costruzione della falsa rottura (punto 13), 170 del primo passo dello studio sulle tenute
lunghe (punto 11), 48 varianti di dimensione della posizione, 12 p delle tecniche pubblicate (punto 14;
descrittivi; uno è sotto 0,05: la zona di rumore contro ingressi a caso, p 0,010, mentre contro il guadagno zero il suo p è
0,46) e 9 letture delle
conferme (punto 8). Mancano anche le righe di questi risultati principali: −1,1 ± 4,2 (punto 16),
+0,06 ± 0,60 (punto 14), +3,54 e +4,12 (punto 13; nel file c'è il ricalcolo del validator, 3,48 su 1 840 operazioni). In tutto circa 6 600 letture senza riga. I totali sono quindi un minimo: righe di registro, non tutte
le prove fatte.

## K.5 Che cosa non è qui

- **Lavori su azioni e aziende** dello stesso autore (un progetto successivo): non sono micro future e non fanno parte di
  questo studio.
- **Raccolte in avanti su carta** ancora in corso (la regola sugli indici, l'osservazione sugli eventi, un registro di
  otto regole da giudicare verso la fine del 2027): non giudicate.
- **Una scheda descrittiva su 24 venerdì di scadenza tripla** (ES e NQ): nessuna regola, nessun costo, nessun esito.
- **Sistemi di collegamento al broker e pagine**: lavoro di ingegneria, non prove.
