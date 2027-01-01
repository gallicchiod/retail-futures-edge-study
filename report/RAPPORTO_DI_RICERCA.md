# Esiste un guadagno netto per un privato sui future micro? Uno studio con piani sigillati, 2025-2026

*Versione 2.3.0 dell'1/1/2027: aggiunge l'appendice K (prove di dicembre 2026, `report/PROVE_DICEMBRE_2026.md`), un capoverso in coda al Sommario e uno in coda alla sezione 13, la sezione 10.8 (che cosa copre il negativo), la sezione 4.6 (aggiornamento della letteratura), un capoverso sui contratti E-nano (sezione 8.11), la tassa regolatoria riletta (sezione 5.3) e le errata 92-102; le errata 95-99 correggono alcuni conteggi e il verdetto sulla deriva notturna, le 100-102 precisano tre affermazioni. Versione 2.2.1 del 9/12/2026, uscita con la 2.3.0: aggiunge solo l'appendice J, in un file a parte (`report/CONTROLLI_NULLO.md`). Versione 2.2.0 dell'8/12/2026: aggiunge solo l'appendice I, in un file a parte (`report/ESTENSIONE_ALTA_FREQUENZA.md`); testo e numeri delle sezioni 1-13 e delle appendici A-H restano quelli della 2.1.3 (anche il registro, 7 394 righe: le 65 dell'estensione sono in un file a parte). Versione 2.1.3 del 28/11/2026 (dichiarazione dell'autore senza la frase sui listini; nessun numero cambiato), 2.1.2 del 28/11/2026 (dichiarazione dell'autore nella sezione 10.5, sezione 9.3 completata; nessun numero cambiato), 2.1.1 del 28/11/2026 (titolo senza «pre-registered»; nessun numero cambiato), 2.1.0 del 27/11/2026 (nessun numero cambiato; correzioni dopo la revisione del preprint: impronte del registro pubblico e del file pubblico dei costi, il codice di ricalcolo spostato in `ledger/recount.py`, la riga N-20 della mappa di copertura allineata alla sua fonte, il conteggio delle chiusure nella sezione 12.2), 2.0.0 del 27/11/2026, completa (aggiunge la chiusura totale: sezioni 8.12 e 8.13, appendice H, righe nuove nella mappa di copertura della sezione 8.1 e nell'appendice D, errata 88; nessun numero precedente cambiato), 1.3.1 del 27/11/2026, definitiva (aggiunge alla sezione 8.10 una lettura delle 7 righe col limite inferiore sopra zero, il controllo di potenza in più fra gli scostamenti dichiarati e l'errata 87; nessun numero cambiato), 1.3.0 del 26/11/2026 (aggiunge l'estensione del 26/11: sezioni 8.10 e 8.11, righe nuove nella mappa di copertura della sezione 8.1 e nell'appendice D; conteggi del registro aggiornati con le 36 righe del 25-26/11; nessun risultato precedente cambiato), 1.2.1 del 26/11/2026 (formulazione dopo la revisione finale; tre costi scritti come ordine di grandezza; nessun risultato cambiato), 1.2 del 25/11/2026 (1.1 del 24/11/2026, 1.0 del 22/11/2026), studio chiuso; che cosa cambia nella 1.1 è nelle errata 82-84, e la 1.1 aggiunge la prova d'esame del «quando» sul 2024-2025 (sezione 8.9); la 1.2 non cambia nessun numero: completa le errata in un elenco unico 1-85 e aggiunge l'elenco delle fonti dei listini (`docs/PRICE_LIST_SOURCES.md`). Titolo inglese: «Is there a net edge for a retail trader in micro futures? A study with sealed plans, 2025-2026». Il registro conta 7 394 righe di prova [N1].*

**Autore:** Dennis Gallicchio

> **Come leggere le etichette.**
> Ogni numero che viene da un risultato del progetto porta un'etichetta fra parentesi quadre, per esempio [N12]. Il
> file di accompagnamento, tenuto a parte, dice per ogni etichetta che cosa è il numero, da quale file privato viene
> (con la riga o la chiave) e con quale comando si ricalcola. Un numero senza etichetta non è un risultato del progetto:
> è una data di calendario, una definizione o un parametro scelto prima. Alla versione 2.1.2 nel testo non resta nessun
> marcatore «[DA VERIFICARE]»: dove una fonte mancasse o non fosse stata riletta, il testo lo scriverebbe così.
> Solo una parte delle etichette si ricalcola da questo repository: quelle sui conteggi del registro, elencate con il
> comando nell'appendice E. Tutte le altre rimandano a file dell'archivio privato, e un lettore esterno non le può
> controllare (sezione 10.6).
> Le etichette [C] (costi) appartengono alla sezione 5b e hanno un loro elenco nel file di accompagnamento. I numeri dei
> lavori della letteratura (sezioni 4 e 11) non hanno etichette: si citano per autore e anno, e la frase della fonte che
> li regge è trascritta in `RIFERIMENTI_VERIFICATI.md`; dove la fonte è stata letta solo in parafrasi, il testo lo dice.

---

## 1. Sommario

Questo studio racconta una ricerca condotta fino al novembre 2026 (sulla data d'inizio si veda la sezione 2.4) su una
domanda pratica: un privato con un conto
piccolo, intorno a 10 000-15 000 franchi svizzeri, che paga i costi reali di un broker al dettaglio, può trovare una
regola sistematica sui future che guadagni dopo i costi in modo stabile, e che regga quando viene verificata su dati non
usati per sceglierla [N35]? Il piano e i mandati fino al 17/11/2026 fissano il conto di 10 000-15 000 franchi come
condizione; dal 17/11 i mandati chiedono di riportare il capitale a parte, senza che escluda niente. Nella versione 1.1
di questo studio (24/11; la ricerca si è chiusa il 20/11, la versione 1.0 è del 22/11) l'autore precisa che quella cifra era un esempio di conto realistico, non un tetto: lo scopo era trovare la
tecnica col segnale migliore e da lì il capitale che serve (sezioni 3.1 e 8.8; errata 82). I mercati principali sono stati i micro future su Nasdaq 100, S&P 500 e oro, studiati sui
contratti grandi corrispondenti; nel corso del lavoro la domanda si è allargata ad altri future, alle cripto, alle
opzioni e a informazioni diverse dal prezzo.

La risposta, dentro il perimetro del progetto, è che **non è stato trovato nessun vantaggio netto**. Il registro delle
prove conta 7 394 righe in 133 campagne, di cui 4 117 con un valore p, datate dal 29/08/2026 al 27/11/2026 [N1] [N2]. Le 112
campagne registrate fino al 14/11 si raggruppano in 47 famiglie (una famiglia riunisce le righe di una stessa linea di lavoro, come le raggruppa
la tabella dei lordi del 19/11) [C239] e nei 12 capitoli della mappa di copertura (sezione 8.1). Nessuna regola
direzionale ha passato sia l'esplorazione sia una conferma (la deriva notturna su SPY e QQQ ha passato l'esplorazione in 3
varianti su 11 e non è mai stata confermata, errata 99); alcune misure del verso sono state confermate
come informazione, ma non pagavano i costi (sezione 8.7). Dopo la correzione per tutte le prove già fatte sugli stessi tre
sottostanti principali (Holm sul registro cumulato) passano 22 righe, tutte misure della volatilità o del momento in cui
arriva un movimento, 8 delle quali sono la prova d'esame del 24/11 (4 confermate, 2 smentite, 2 INCONCLUSIVE) [N7] [N179]; ma il numero dice poco da solo: solo 25 righe su
4 117 hanno un p sotto 10⁻⁴ [N124], e in 44 delle 47 campagne con un p il p più piccolo resta sopra la soglia cumulata,
spesso per il pavimento che il numero di repliche delle ipotesi nulle mette al p (sezione 6.5) [N126]. Fra le prove di verso con 49 999 repliche il p più piccolo è 0,0052
[N127]. L'ultima prova di un sistema completo dentro la giornata, sul micro Nasdaq fra il 2020 e il 2023, ha perso
28 029 dollari netti, con p 0,81 e una potenza dell'8 % contro l'effetto cercato: il verdetto è «non rilevato», non
«assente» (sezione 8.6) [N3]. L'unica regola certificata dal progetto, una posizione lunga con il rischio regolato sulla volatilità,
passa il suo criterio sull'S&P 500 e lo tocca al limite sull'oro, ma rende meno del semplice restare sempre lunghi e non
è un vantaggio sul mercato [N5] [N6]. Dopo la chiusura della ricerca (20/11), il 24/11, il modello del quando è stato
provato una volta sul periodo d'esame 2024-2025, tenuto chiuso dalla pipeline fino ad allora. Sul Nasdaq e sull'S&P 500 regge su dati nuovi (AUC 0,886 e
0,895; l'AUC è la probabilità che il modello dia un punteggio più alto a un momento con il movimento che a uno senza:
0,5 è il caso, 1 la perfezione), sull'oro (0,815) la prova non decide; ma su Nasdaq e S&P 500 batte una regola semplice
d'orario più volatilità di meno del margine utile, e l'esito della prova è negativo, come scritto prima dei dati. Il
periodo d'esame era già stato toccato da prove vicine: i verdetti positivi restano ipotesi di ricerca (sezione 8.9)
[N178] [N182]. Un'estensione del 26/11 (volumi degli scambi sul micro Nasdaq, direzione a giorni-mesi su un secolo di
dati settoriali, un passaggio finale di copertura e un'ultima campagna sui contratti interi con capitale fino a
250 000 franchi) non ha eseguito nessuna prova: quasi tutte le domande sono state chiuse per potenza sotto il 60 %; il
verso dai volumi a 5 minuti arrivava al 62 % ma i suoi dati costavano 30-60 volte il budget, quindi è stato chiuso per
il budget; per ADX, DMI e flussi degli ETF la potenza non si poteva calcolare; e la clausola di chiusura sigillata prima
è scattata (sezioni 8.10 e 8.11) [N202] [N203]. La chiusura totale del 27/11 (confronto dei broker, opzioni con prezzi veri, mappa di copertura al 100 %) non ha eseguito nessuna prova e non ha comprato dati: con il broker più economico non cambia niente; le opzioni hanno una potenza sotto lo 0,1 % (la regola chiede il 40 % per comprare); delle 112 linee della mappa 54 sono provate, 40 non esaminabili e 18 fuori portata, nessuna senza stato; la clausola sigillata prima scatta, e la sezione 8.13 dice che cosa sappiamo, che cosa no e che cosa non si può sapere con questi mezzi (sezioni 8.12 e 8.13) [N206] [N210].

Il progetto lascia tre cose che possono servire ad altri: un registro delle prove, compresi i fallimenti e le celle
dichiarate e mai eseguite, con le sue lacune dichiarate (sezione 10.4); un metodo (piani sigillati prima dei numeri,
controlli con esito noto, controllo dell'uso del futuro anche sui prezzi d'ingresso e d'uscita, correzione cumulata per
le prove multiple, potenza minima, ricalcolo interno con codice separato); e un elenco degli errori. Al 21/11/2026
l'elenco privato ha 81 voci numerate [N10], e le errata pubbliche (`errata/ERRATA.md`, in inglese e in italiano) le riportano tutte, più le voci 82-84 della versione 1.1 e la voce 85, che riguarda solo il progetto successivo (Progetto 2) e non cambia nessun numero stampato in questo rapporto (le righe dello sweep di M59 nel registro pubblico sono calcolate con le colonne congelate, errata 83), e le voci 86 e 87 dell'estensione (sezione 8.10) e la voce 88 della chiusura totale (sezione 8.12), che non cambiano nessun numero pubblicato; nel registro degli errori degli agenti, tenuto dal 16 al 18/09 con un'organizzazione dei ruoli precedente a quella
descritta qui, 55 righe su 65 indicano come scopritore l'agente di validazione [N134]. Il caso più istruttivo è del 31/08/2026: un risultato certificato
internamente come guadagno era prodotto da un prezzo d'ingresso preso 59 secondi prima che l'informazione che lo
sceglieva esistesse [N100].

Lo studio non dimostra che un vantaggio non esista: dice che con questi dati, questi costi, questo capitale e questi
mezzi non è stato trovato, e dice che cosa non è stato provato, per quanto è stato messo per iscritto (sezione 10.8).

**Aggiunta della versione 2.3.0.** Dopo la chiusura, a dicembre 2026, sono state fatte altre
prove sui micro future (appendice K; in gran parte su anni già letti, errata 92). La conclusione resta: **lo studio non ha trovato né un guadagno
costante né un unico sistema automatico che valga sempre.** Nessuna delle regole di dicembre ha
passato tutti i controlli. La regola semplice del «quando» è stata confermata su file mai aperti prima in 4 mercati su 7, ma
dice solo che un movimento ampio è più probabile, non di quanto né da che parte (arriva nel 22-45 % dei casi), e la sua
probabilità è troppo alta di 3-16 punti.

---

## 2. Introduzione

Questo lavoro è stato svolto da una sola persona, un ingegnere firmware, a tempo parziale, fino a novembre 2026; la prima traccia conservata è un commit del 16/03/2025 che fotografa un progetto già esistente (sezione 2.4). All'inizio lo sviluppo era assistito da GitHub Copilot. In seguito è passato a Claude, con un'organizzazione a più agenti con ruoli separati, man mano che questi strumenti sono cambiati durante il progetto.

### 2.1 La domanda di partenza e come si è allargata

La domanda di partenza era stretta: costruire un sistema di trading automatico sul micro future dell'oro, su barre di
un minuto, che prevedesse quando sarebbe arrivato un movimento grande e in quale direzione, e che guadagnasse dopo i
costi. La prima architettura, descritta nella sezione 9, era una rete neurale ricorrente (LSTM, *long short-term
memory*) su 34 colonne di ingresso costruite a mano [N13], seguita da una catena di filtri e da un modello ad alberi per
l'uscita, giudicata da un simulatore storico con i costi.

La domanda si è allargata per tre ragioni. La prima è un errore: il 31/08/2026 si è scoperto che il simulatore comprava
a un prezzo che al momento della decisione non esisteva ancora, e che il guadagno misurato veniva da lì (sezione 9). Da
quel giorno la domanda non è stata più «quanto guadagna questo sistema», ma «esiste qualcosa che guadagni quando lo si
misura in modo onesto». La seconda è il metodo: quando le prove sono diventate centinaia, e poi migliaia, è servito
contarle tutte e correggere ogni risultato per il numero di tentativi già fatti, e questo ha reso più severo ogni passo
successivo. La terza è la serie dei risultati negativi: ogni volta che una strada si chiudeva, si apriva la domanda
vicina (altri orizzonti, altri mercati, altre informazioni, altri strumenti come le opzioni), finché l'autore non ha
fissato per iscritto, prima delle ultime prove, una regola di chiusura (sezione 8).

Il lavoro contiene quindi, oltre ai risultati: una pipeline a stadi che va dai dati grezzi al giudizio in soldi; un
sistema di agenti software con ruoli separati che scrivono i piani, eseguono le corse, ricalcolano i numeri e rileggono
il lavoro finito; un registro delle prove; un elenco degli errori; e una mappa di ciò che è stato provato e di ciò che
non lo è stato.

### 2.2 Il sistema in un disegno

Lo schema qui sotto mostra il sistema come è stato costruito nella fase finale, la «pipeline pulita» chiamata nei
documenti *goal_train*. Ogni blocco è uno stadio; a destra stanno i tre servizi che toccano ogni stadio: i costi, la
validazione e il registro. Gli stadi da 7 a 10 sono stati progettati ma mai eseguiti, perché la catena si è fermata allo
stadio 6 (sezione 8.2) [N30] [N31].

```mermaid
flowchart TB
    subgraph PIPE["Pipeline a stadi (goal_train)"]
        direction TB
        S1["1 · Dati<br/>barre di 1 minuto, serie continue<br/>corrette ai cambi di scadenza, controlli"]
        S2["2 · Ingressi<br/>indicatori tecnici causali<br/>con schema fisso"]
        S3["3 · Etichette<br/>che cosa prevedere: quando,<br/>quanto, verso"]
        S4["4 · Quando<br/>modello GBM: arriva<br/>un movimento grande?"]
        S5["5 · Quanto e verso<br/>modelli GBM: quanto grande<br/>e da che parte"]
        S6["6 · Selezione<br/>quali operazioni tenere"]
        S7["7 · Entrata e uscita<br/>(mai eseguito)"]
        S8["8 · Dimensione della posizione<br/>(mai eseguito)"]
        S9["9 · Adattività<br/>riaddestramento nel tempo<br/>(mai eseguito)"]
        S10["10 · Giudizio<br/>soldi sul sistema intero,<br/>poi esame su dati chiusi<br/>(mai eseguito)"]
        S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S8 --> S9 --> S10
    end
    COSTI["Costi<br/>un solo file dai listini ufficiali<br/>controllo automatico in testa a ogni corsa"]
    VAL["Validazione<br/>piano sigillato · canarini ·<br/>ricalcolo con codice separato · verdetto"]
    REG["Registro delle prove<br/>una riga per prova ·<br/>correzione cumulata (Holm)"]
    COSTI -.-> S1
    COSTI -.-> S6
    COSTI -.-> S10
    S3 -.-> VAL
    S4 -.-> VAL
    S5 -.-> VAL
    S6 -.-> VAL
    VAL --> REG
```

Le serie dei contratti grandi (oro GC, S&P 500 ES, Nasdaq 100 NQ) servono per studiare il mercato; ogni operazione è
costata sul micro corrispondente (MGC, MES, MNQ), che segue lo stesso sottostante con un moltiplicatore più piccolo ed
è il contratto che un privato con questo capitale può negoziare. Lo stadio 2 produce 93 colonne causali, cioè calcolate
solo con dati disponibili all'istante della decisione [N42]. Il principio del piano era che nessuno stadio intermedio
venisse bocciato per i soldi: il guadagno si giudica solo alla fine, sul sistema intero [N29].

### 2.3 Dall'LSTM al GBM

Un **GBM** (*gradient boosting machine*, macchina a potenziamento del gradiente) è un modello fatto di molti alberi di
decisione piccoli, costruiti uno dopo l'altro: ogni albero corregge gli errori lasciati dai precedenti. Lavora su
tabelle di colonne già calcolate (un indicatore per colonna, una riga per istante) e non su sequenze grezze; è veloce da
addestrare, si comporta bene con poche migliaia di casi utili, e si lascia interrogare: con le misure SHAP (*SHapley
Additive exPlanations*) si vede quali colonne pesano di più in ogni previsione. Una rete LSTM, invece, legge la sequenza
delle barre e impara da sé le proprie rappresentazioni; è più flessibile, ma ha bisogno di più dati, è più costosa e
più difficile da controllare.

Nel progetto l'LSTM è stata il cuore della prima fase, fino a fine agosto 2026. Dopo il caso del 31/08 la catena è
stata rivalidata per intero, tecnica per tecnica: 14 tecniche, 0 confermate, 9 smentite, 3 non decise, 2 non valide
[N15]. Il verso previsto dalla rete stava leggermente e sistematicamente sotto il caso (area sotto la curva, AUC, fra
0,490 e 0,494 su circa 2,3 milioni di barre; sotto 0,50 in 66 mesi-mercato su 70), e la sua capacità di anticipare
l'«energia» del movimento era la volatilità già nota [N16] [N143]. Un confronto diretto del 14/10 fra gli istanti scelti
dalla rete e quelli scelti da un modello ad alberi ha trovato 12 prove su 342 con l'intervallo al 95 % del guadagno lordo
sopra zero; quasi tutte spariscono contro il lordo atteso alle stesse ore e volatilità, e ne restano 2, su bitcoin, dove
per caso se ne attendevano circa 1-2 su 54. Sull'oro il lordo massimo degli istanti scelti dalla sola rete era +0,75
punti base (bps: centesimi di punto percentuale del valore del contratto) contro un costo di circa 2 [N17].

**Aggiunta della versione 1.1 (errata 82).** Il passaggio dall'LSTM al GBM è di settembre: la catena era già spenta il
14/09 e il GBM era in uso a fine settembre (paragrafo seguente). Due confronti diretti sul «quando» dell'08-12/10, che
la versione 1.0 non riportava, hanno poi deciso di non ripristinare la catena. I loro numeri fanno eccezione alla regola
delle etichette: non hanno etichetta, vengono dai documenti indicati, nell'archivio privato, e sono riportati per intero
in [`docs/ANALYSES.md`](../docs/ANALYSES.md), sezione 3. Nel primo (08/10, piano sigillato) la rete della prima fase,
così com'era, perde contro un GBM riaddestrato ogni mese su tutti i 18 bersagli e su entrambi i mercati, con ogni
intervallo al 95 % sotto zero, anche sul suo bersaglio nativo (un pivot entro 35 barre, oro: AUC 0,774 contro 0,840); un
GBM addestrato sui soli 120 giorni della rete perde da 0,01 a 0,07 di AUC contro lo stesso GBM addestrato su tre anni, ed
è l'unica misura di quanto conti la storia; unire le previsioni della rete a quelle del GBM non batte mai il GBM da solo
(0 bersagli su 36) (`gold_prediction`, `docs/lstm_vs_gbm_20261008/LSTM_VS_GBM.md`). Nel secondo (corsa dell'08-12/10)
una rete addestrata da zero con lo stesso schema del GBM, sugli stessi anni di addestramento e sugli stessi bersagli
(con righe di addestramento campionate in modo diverso), con prova sul 2020-2025, sta sotto il GBM in 6 celle su 6
sull'oro con la media dei semi (sul quando: AUC 0,840 contro 0,851 a 15 minuti, 0,818 contro 0,834 a 60, 0,764 contro
0,778 a 240), mentre con l'insieme dei cinque semi due celle dell'oro sono pari; su bitcoin è sopra in 3 celle su 6, pari
in 1, sotto in 2 (`quadro_ricerca/docs/CONFRONTO_GBM_LSTM.md`). Per la regola scritta il 09/10, prima della fine della
terza prova, la rete non è eliminata per tre ragioni: la prima prova (una rassegna del 7/10) non è un confronto, nessun bersaglio è comune alle
tre prove, e nelle tre celle di bitcoin la rete è avanti; per le stesse tre celle il GBM non è adottato come regola
generale. Il 12/10, dopo aver visto i risultati, l'autore ha letto l'esito per mercato, e il documento lo dichiara come
lettura a posteriori: sull'oro il GBM è adottato, la rete resta archiviata. Sull'oro, quindi, gli alberi non catturano il
quando «altrettanto bene» della rete: lo catturano meglio o pari, e riaddestrarli costa circa 10 minuti di calcolo al
mese contro 12-15 ore. Gli ingressi della corsa definitiva avevano tre difetti con uso del futuro (ora legale in una
colonna di sessione, barre fabbricate di ES e NQ, mercati incrociati presi da minuti riempiti di un buco ancora aperto:
`gold_prediction`, `docs/quando_quanto_definitivo_20261008/ERRATA_DOPO_LA_CORSA.md`;
`pipeline_pulita/docs/pipeline_pulita/ERRATA_CORSA_DEFINITIVA.md`); sull'oro il GBM ALL si sposta al più di 0,0025 di
AUC e 0,0041 di R², le righe sui minuti riempiti non sono misurate, e su bitcoin e sulla rete non c'è nessuna misura. In
soldi non cambia niente: in quella corsa nessun motore ha dato un netto con l'intervallo sopra zero (0 righe su 405).

Il passaggio al GBM è quindi nato da una constatazione più che da una preferenza: se l'informazione utile era
soprattutto volatilità e orologio, un modello tabellare più semplice, più economico e più leggibile poteva catturarla, e
permetteva di misurare con precisione quanto ogni gruppo di colonne aggiungesse. Il GBM è stato
usato per la direzione giornaliera sulle cripto e sull'oro (fine settembre), per il rilevatore del «quando» e del
«quanto» (14/10), per le gare fra etichette (ottobre) e dentro la pipeline pulita per il modello del quando dello stadio
4 e per i modelli del verso e dell'ampiezza dello stadio 5. Il modello del quando dello stadio 4 è un GBM su 59 colonne
di volatilità, orologio e calendario [N14].

### 2.4 Le tappe

La tabella riassume la cronologia. Le date sono quelle dei documenti e dei verdetti; la data d'inizio del lavoro è
incerta, perché le fonti non concordano: il primo commit del repository privato principale è dell'08/12/2025, mentre
il registro delle prove comincia il 29/08/2026 [N133] [N2]; un repository più vecchio, conservato come copia, ha il
primo commit il 16/03/2025 [N157].

| quando (2026, salvo dove detto) | tappa | che cosa è cambiato |
|---|---|---|
| 16/03/2025 [N157] | prima traccia conservata: un commit che fotografa un progetto già esistente | sistema sull'oro, sviluppo assistito da GitHub Copilot (sezioni 2 e 2.1; non coperto dall'etichetta) |
| luglio-agosto | catena LSTM sul micro oro e sul micro bitcoin; primi verdetti scritti conservati dal 12/07 [N18] | risultati certificati internamente come positivi, poi ritirati |
| 31/08 | scoperta dell'uso del futuro sul prezzo d'ingresso [N19] | nasce la regola di causalità anche sull'esecuzione (sezione 9) |
| 05/09 | sistema dal vivo (su conto di prova) spento [N20] | nessun processo dal vivo dopo questa data |
| 08/09 | verifica avversaria dell'epoca della catena; certificati ritirati e marcati, non cancellati [N21] | quattro cancelli di integrità prima di ogni conto |
| 10-11/09 | sistema a tre ruoli: chi propone, chi esegue, chi valida [N22] | piani sigillati, potenza minima, quattro verdetti possibili |
| 13/09 | certificazione del sistema lento «lungo per sottostante» [N23] | unica regola certificata del progetto (sezione 8.3) |
| 19/09 | governance a livelli: il codice di produzione non importa quello di ricerca [N24] | confini misurati da un test |
| fine settembre-6/10 | campagne larghe: più mercati, cripto, regole classiche; prima chiusura della ricerca il 05-06/10 [N25] | registro ancora sparso in più file |
| 09/10 | costi ufficiali del broker e della borsa in un solo file, con controllo automatico [N26] | ogni corsa con costi si ferma se il controllo fallisce |
| 11-13/10 | inizio della pipeline pulita: dati, ingressi, prezzi e costi riscritti da zero [N27] | elenco degli errori numerato dal 11/10 |
| 16/10 | il registro unico delle prove nasce con 2 943 righe ricostruite [N28] | correzione cumulata sugli stessi sottostanti |
| 25/10 | piano in 10 stadi della pipeline goal_train [N29] | un ciclo fisso per stadio: ricerca, misura, rapporto, integrazione, ricalcolo |
| 26/10-11/11 | stadi 0-6: riproduzione al bit, etichette, quando, verso, selezione [N30] | lo stadio 6 è smentito l'11/11 |
| 12-13/11 | dal quando al sistema; il quando senza direzione con le opzioni [N31] | nessun candidato; linea a stadi chiusa dall'autore il 13/11 |
| 14-15/11 | sistema completo su MNQ; tendenza su micro future; pilota del flusso degli ordini [N32] | no; cancello del capitale non passato; pilota non sigillato |
| 16-18/11 | seconda chiusura dichiarata e preparazione della pubblicazione [N118] | articolo inglese, poi superato da questo rapporto |
| 17-19/11 | orizzonti lunghi; famiglie di mercati; «ultimi dubbi» con regola di chiusura scritta prima [N33] | la regola di chiusura scatta il 19/11 |
| 19-20/11 | informazioni diverse dal prezzo (posizioni CFTC, calendari, curve) [N34] | nessuna prova con potenza sufficiente; ricerca chiusa il 20/11 |
| 24/11 | prova d'esame del quando sul 2024-2025, autorizzata dall'autore dopo la chiusura [N169] | su Nasdaq e S&P 500 il modello regge su dati nuovi, ma batte la regola orario più volatilità di meno del margine utile; sull'oro la prova non decide (sezione 8.9) |
| 26/11 | estensione: volumi degli scambi, verso a giorni-mesi, passaggio di copertura, ultima campagna su contratti interi e capitale [N194] | nessuna prova eseguita: chiuse per potenza sotto il 60 %, per il budget dei dati (volumi a 5 minuti) o perché la potenza non si poteva calcolare; la clausola di chiusura scatta (sezioni 8.10 e 8.11) |
| 27/11 | chiusura totale: confronto dei broker, opzioni con prezzi veri, mappa di copertura a 112 linee [N206] | nessuna prova eseguita, nessun dato comprato (0 euro): con il broker più economico non cambia niente, le opzioni hanno potenza sotto lo 0,1 %, 54 linee provate, 40 non esaminabili, 18 fuori portata; la clausola scatta (sezioni 8.12 e 8.13) |

### 2.5 I due repository pubblici

Il lavoro si pubblica in due repository che si citano a vicenda. Il primo, [`retail-futures-edge-study`](https://github.com/gallicchiod/retail-futures-edge-study), contiene questo
rapporto, il registro delle prove nella forma pubblicabile, le errata, il file pubblico dei costi e il codice delle due
fasi, senza dati: la catena LSTM in `phase1_lstm/`, conservata come reperto e spenta, e la pipeline a stadi in
`pipeline/`, con un esempio su dati sintetici che mostra che il codice gira. È lo **studio**, cioè la risposta alla
domanda e la sua documentazione. Il secondo, [`prereg-research-agents`](https://github.com/gallicchiod/prereg-research-agents), contiene una versione generica e riusabile degli
strumenti di validazione (piani sigillati, ipotesi nulle con riselezione, potenza, correzione di Holm sul registro
cumulato, controllo dei costi da un solo file, controllo causale dei prezzi d'ingresso e d'uscita) e i ruoli degli
agenti come plugin di Claude Code, con due esempi completi: è lo **strumento**. Il codice delle campagne successive alla
pipeline (orizzonti lunghi, famiglie di mercati, informazioni nuove, ultimi dubbi, cripto) e quello dei validatori
non sono stati ripuliti per la pubblicazione, dipendono dall'archivio privato e restano lì, con la storia git vecchia (sezione 5.4).

---

## 3. Domanda di ricerca e criterio di successo

### 3.1 La domanda

La domanda, nella forma scritta nel piano del progetto, è: esiste un sistema che abbia **netto positivo e stabile dopo
i costi reali**, con un capitale di 10 000-15 000 franchi negoziato su contratti micro, verificato su dati che non sono
stati usati per sceglierlo [N35]? Ogni parola conta.

- **Netto**: dopo commissioni del broker, tariffe della borsa e delle autorità e spread misurato, non prima.
- **Stabile**: non concentrato in un solo anno o trimestre; i criteri lo traducono in condizioni sugli anni o sui
  trimestri positivi.
- **Costi reali**: presi dai listini ufficiali per lo strumento esatto (sezione 5.3).
- **Capitale da privato**: il piano e i mandati fino al 17/11/2026 fissano il conto di 10 000-15 000 franchi come
  condizione (il piano: «il sistema deve avere netto positivo e stabile dopo i costi reali di un capitale di
  10.000-15.000 franchi»; delega del 7/11: «Vincolo reale»; cancelli del capitale prima dei rendimenti il 15/11 e il
  17/11): la regola deve essere eseguibile con quel capitale, con le taglie minime e le garanzie richieste. Una linea si
  è chiusa qui prima di ogni rendimento, e per altre il capitale escludeva mercati o orizzonti (sezione 8.8). Dal 17/11 i
  mandati chiedono di riportare il capitale a parte, senza che escluda niente. Nella versione 1.1 dello studio (24/11) l'autore precisa
  che quella cifra era un esempio di conto realistico, non un tetto: lo scopo era trovare la tecnica col segnale
  migliore e da lì il capitale che serve (errata 82).
- **Dati non usati per sceglierlo**: la verifica che decide si fa su un periodo tenuto chiuso, che si apre una volta.

### 3.2 Come la domanda è diventata misurabile

Il criterio è stato reso operativo con quattro strumenti, introdotti per gradi.

1. **Cancelli scritti prima.** Ogni prova ha un criterio di passaggio scritto nel piano prima di vedere i numeri, con
   le condizioni che devono valere tutte insieme (per esempio: netto maggiore di zero, almeno tre anni positivi su
   quattro, battere il restare sempre lunghi, battere il caso). Un criterio cambiato dopo i numeri non vale.
2. **Potenza minima.** La potenza è la probabilità che una prova veda l'effetto cercato se l'effetto c'è. Dal 10/09 la
   regola della casa è che sotto il 60 % la prova non si esamina: il piano non si scrive, o la corsa è non valida per
   costruzione [N36]. Per questo molti esiti sono «non esaminata» o «non rilevato con la potenza disponibile», e non
   «falso». La regola ha avuto eccezioni: alcune prove sono state eseguite sotto il 60 % per ordine scritto dell'autore
   (il sistema su MNQ, con l'8 % [N3]), e nelle campagne più vecchie la potenza manca o è stata calcolata dopo la
   misura. Per questo la mappa della sezione 8.1 ha una colonna che dice, capitolo per capitolo, dove la potenza era
   sufficiente, insufficiente o non scritta.
3. **Correzione per le prove multiple sul registro cumulato.** Ogni valore p si giudica contro tutte le prove già fatte
   sullo stesso sottostante, non solo contro quelle della sua campagna (sezione 6.5). Alla fine del progetto il
   perimetro del Nasdaq conta 1 362 prove, quello dell'S&P 500 1 021 e quello dell'oro 2 363 [N8]; la soglia della
   prima prova, al 5 %, scende così a 3,67·10⁻⁵, 4,90·10⁻⁵ e 2,12·10⁻⁵ [N9]. Nella versione 1.0 del 22/11 i perimetri
   erano 1 335, 1 006 e 2 343; la prova d'esame del 24/11 ha aggiunto tre righe per perimetro (1 338, 1 009, 2 346), e
   nella versione 1.3.0 la Fase 0 del Progetto 2 (25/11) ne ha aggiunte quattro per perimetro e l'estensione del 26/11
   nove sul Nasdaq; la chiusura totale del 27/11 ne ha aggiunte 11, 8 e 13 (sezione 8.12).
4. **Periodi chiusi.** Gli anni dal 2024-01-01 al 2025-09-26 erano riservati come esame finale, da aprire una sola volta
   e solo dall'autore; i dati dal 28/09/2025 erano una seconda conferma [N40]. Fino alla chiusura nessuno dei due è stato
   aperto, perché nessuna prova è arrivata fin lì; il 24/11 l'autore ha aperto l'esame una volta, per il solo modello del
   quando (sezione 8.9), e la conferma è rimasta chiusa fino al 22/12/2026 (errata 93). La sezione 10 spiega perché l'esame, comunque, non era più vergine.

Il metodo non è stato uniforme lungo il percorso, e lo studio lo dice. Sulle 112 campagne del registro al 14/11, un
piano era sigillato prima dei numeri in 88; una potenza o un controllo positivo erano scritti nel piano prima della
misura in 46 (in altre 7 c'era al suo posto un cancello con un segnale piantato, e in 13 l'effetto minimo rilevabile è
stato calcolato insieme alla misura); un validatore separato ha emesso il verdetto in 24 e ne ha controllato una parte
in 3 [N37]; in 46 nessuna potenza era scritta prima della misura [N129]. Le otto campagne aggiunte dopo il 14/11 non
sono classificate (l'ultima, la prova d'esame del 24/11, ha piano sigillato, potenza scritta prima e verdetto del
validatore: sezione 8.9). Contate per righe invece che per campagne, le quote cambiano: le 24 campagne con un validatore
separato contengono 3 167 delle 7 280 righe classificate, le 88 con un piano sigillato 6 004 [N129]. Le regole si sono
irrigidite col tempo, e le campagne più vecchie valgono meno delle più recenti.

---

## 4. Lavori correlati

Questa sezione colloca lo studio in cinque filoni della letteratura. Di ogni lavoro si riporta solo ciò che la fonte
afferma, sul suo campione (strumenti, periodo, al lordo o al netto dei costi); nessun numero citato qui è di questo
studio. Le fonti sono state lette per lo più nella sola pagina dell'abstract: 41 delle 50 voci riaperte il 21/11 (il 22/11 la bibliografia ne aveva 52: Holm 1979, letta nel testo
completo, e Aquilina et al. 2022, abstract, sono state aggiunte quel giorno; le aggiunte successive sono in `RIFERIMENTI_VERIFICATI.md`); delle 9 aperte nel testo
completo, 7 sono state lette solo nell'abstract o nella prima pagina [N149]. Il testo non attribuisce a un lavoro ciò
che quella pagina non dice. Indirizzi, date di consultazione e frasi di riscontro sono in `RIFERIMENTI_VERIFICATI.md`; le
fonti che non è stato possibile aprire sono elencate a parte e non vengono usate come prova.

### 4.1 Day trading e trading attivo dei privati

Su conti azionari di un grande intermediario a basso costo (*discount broker*)
del 1991-1996 (campione e periodo riportati dall'abstract, letto in parafrasi), Barber e Odean (2000) trovano che le
famiglie che negoziano di più ottengono un rendimento annuo dell'11,4 %, contro il 17,9 % del mercato. Con i dati completi della borsa di Taiwan, Barber, Lee, Liu e Odean (2009)
stimano per il portafoglio aggregato dei privati una penalità di 3,8 punti percentuali l'anno e attribuiscono quasi
tutte le perdite agli ordini aggressivi (*aggressive orders*), quelli che prendono la liquidità invece di offrirla;
nello stesso mercato le istituzioni guadagnano 1,5 punti l'anno.

Sui day trader (*day traders*) in senso stretto, Jordan e Diltz (2003) studiano un campione dal febbraio 1998
all'ottobre 1999: circa il doppio dei trader perde denaro rispetto a quelli che ne guadagnano, circa il 20 % è più che
marginalmente redditizio, e la redditività è legata ai movimenti dell'indice Nasdaq
Composite. Sulla persistenza, Barber, Lee, Liu e
Odean (2014) ordinano i day trader di Taiwan (periodo 1992-2006, dall'abstract in parafrasi) per rendimento nell'anno
*y* e li seguono nell'anno *y+1*: i
500 migliori guadagnano in media 61,3 punti base al giorno prima delle commissioni e 37,9 dopo, ma meno dell'1 % della
popolazione riesce a ottenere in modo prevedibile e affidabile rendimenti anomali positivi al netto delle commissioni.
Un lavoro successivo degli stessi autori con Zhang (Barber et al., 2020) stima che il 97 % dei day trader sia destinato
a perdere nel day trading futuro, che il 74 % del volume venga da trader con una storia di perdite e che i modelli di
apprendimento razionale non spieghino questa attività.

Sui future azionari brasiliani, Chague, De-Losso e
Giovannetti (2020), in un documento di lavoro (*working paper*) non pubblicato su rivista, seguono chi ha iniziato a
fare day trading fra il 2013 e il 2015 e ha continuato per almeno 300 giorni (periodo e soglia dall'abstract, letto in
parafrasi): secondo la frase trascritta il 16/11/2026 dalla versione di lavoro, il 97 % ha perso denaro e solo lo
0,4 % ha guadagnato più di un impiegato di sportello bancario; una versione SSRN riporta 0,5 %.

Questi studi riguardano azioni o future di altri mercati, non i micro future CME (la sezione 4.6 ne aggiunge uno che li
comprende, senza le operazioni chiuse in giornata). Descrivono una frequenza di base
(*base rate*) bassa ma non nulla: un piccolo gruppo persistente esiste, e la sezione 11 torna su chi sia.

### 4.2 Il decadimento delle anomalie dopo la pubblicazione

Un effetto documentato in un campione storico tende a indebolirsi dopo. McLean e Pontiff (2016) studiano 97 variabili
che predicono i rendimenti azionari in sezione trasversale: i rendimenti dei portafogli sono più bassi del 26 % fuori
campione e del 58 % dopo la pubblicazione. Gli autori leggono il calo fuori campione come una stima per eccesso
dell'effetto del data mining, e il resto come la conseguenza di investitori che imparano dalle pubblicazioni. Chordia,
Subrahmanyam e Tong (2014) trovano che la maggioranza delle anomalie si è attenuata e che i rendimenti medi di una
strategia sulle anomalie più note si sono circa dimezzati dopo il passaggio ai prezzi decimali (*decimalization*);
collegano il calo al patrimonio degli hedge fund, alle posizioni corte e al volume degli scambi. Chen e Velikov (2023)
stimano che, al netto degli spread, degli effetti successivi alla pubblicazione e dell'era moderna degli scambi, il
rendimento atteso dell'anomalia media sia di appena 4 punti base al mese.

Il quadro non è a senso unico. Hou, Xue e Zhang (2020) trovano che il 65 % di 452 anomalie non supera la soglia |*t*|
= 1,96 e l'82 % non supera 2,78; Jensen, Kelly e Pedersen (2023), con un modello bayesiano, concludono invece che la
maggioranza dei fattori si replica e funziona fuori campione in dati che coprono 93 paesi. Anche gli effetti di
calendario possono sparire: secondo Kurov, Wolfe e Gilbert (2021) la deriva dei prezzi prima degli annunci della
Federal Reserve (*pre-FOMC drift*) è sostanzialmente scomparsa dopo il 2015. Sui costi, Novy-Marx e Velikov (2016)
mostrano che la maggior parte delle anomalie con meno del 50 % di rotazione mensile, se costruite per contenere i
costi, conserva rendimenti netti significativi, mentre poche di quelle con rotazione più alta ci riescono. Quasi tutta
questa evidenza riguarda le azioni; fra le fonti consultate fino a novembre 2026 nessuna misura il
decadimento di regole di temporizzazione (*timing*) intraday su future; la sezione 4.6 ne aggiunge due su questo punto, senza un
risultato al netto dei costi nel testo letto.

### 4.3 Test multipli, data snooping e backtest gonfiati

White (2000) definisce il data snooping come l'uso dello stesso insieme di dati più di una volta a fini di inferenza o
di scelta del modello, e propone un test (*Reality Check*) dell'ipotesi nulla che il modello migliore trovato in una
ricerca di specificazioni non abbia capacità predittiva superiore a un modello di riferimento. Sullivan, Timmermann e
White (1999) lo applicano all'analisi tecnica, allargando un universo di 26 regole di uno studio precedente e usando
cent'anni di dati giornalieri sul Dow Jones: la famiglia rilevante è l'intero universo delle regole provate. Hansen
(2005) propone il test di capacità predittiva superiore (*Superior Predictive Ability*, SPA), più potente e meno
sensibile alle alternative scadenti o irrilevanti grazie a una statistica studentizzata e a una distribuzione nulla
che dipende dal campione. Romano e Wolf (2005) propongono una procedura a passi che controlla asintoticamente la
probabilità di almeno un falso rifiuto (*familywise error rate*, FWER) tenendo conto della dipendenza fra le
statistiche.

Due procedure classiche regolano la famiglia quando i p-value sono già calcolati. La procedura a passi di Holm (1979)
ordina gli *m* p-value dal più piccolo e confronta il *k*-esimo con α/(*m* − *k* + 1): rifiuta finché il p-value sta
sotto la propria soglia e si ferma al primo che la supera; controlla il FWER: l'articolo mostra che la procedura ha il livello di
significatività multiplo α per qualunque combinazione di ipotesi vere, con una dimostrazione basata sulla disuguaglianza di
Boole, che non richiede l'indipendenza fra le prove. Benjamini e
Hochberg (1995) introducono il controllo della proporzione attesa di falsi rifiuti (*false discovery rate*, FDR), che
coincide con il FWER quando tutte le ipotesi nulle sono vere ed è più piccolo altrimenti, con un guadagno di potenza;
la dimostrazione vale per statistiche indipendenti.

Harvey, Liu e Zhu (2016) sostengono che un fattore nuovo debba superare
una statistica *t* maggiore di 3,0 e che la maggior parte dei risultati dichiarati in economia finanziaria sia
probabilmente falsa; Harvey (2017) aggiunge che, se l'effetto studiato è raro, anche *t* > 3 produce molti falsi
positivi. Chordia, Goyal e Saretto (2020), con oltre due milioni di strategie generate a caso su dati reali, collocano
le soglie a 3,8 per le regressioni in serie storica e a 3,4 per quelle in sezione trasversale, e stimano intorno al
45 % la proporzione attesa di falsi rifiuti senza correzione. Per i backtest (*backtests*), Harvey e Liu (2015)
osservano che lo sconto del 50 % sullo Sharpe dichiarato è solo una regola empirica e che lo sconto corretto non è
lineare: penalizza poco gli Sharpe più alti e molto quelli marginali. Bailey e López de Prado (2014) propongono lo
Sharpe deflazionato (*Deflated Sharpe Ratio*), che corregge la distorsione di selezione dovuta ai test multipli e la
non normalità dei rendimenti; Bailey, Borwein, López de Prado e Zhu (2017) mostrano che le tecniche usuali contro il
sovradattamento, come il campione tenuto da parte (*hold-out*), sono poco affidabili nei backtest di investimento, e
stimano la probabilità di sovradattamento (*probability of backtest overfitting*, PBO) con una convalida incrociata
combinatoria (CSCV).

### 4.4 Carry e momentum nei future e nelle serie storiche

Il premio sui future documentato con più forza è il momentum in serie storica (*time series momentum*). Moskowitz, Ooi
e Pedersen (2012) lo trovano significativo per ciascuno dei 58 strumenti liquidi considerati, con una persistenza da uno a dodici mesi che si inverte in parte su orizzonti
più lunghi; il portafoglio diversificato rende meglio nei mercati estremi, e gli speculatori ne traggono profitto a
spese di chi si copre (*hedgers*). Hurst, Ooi e Pedersen (2017) ricostruiscono la strategia sugli ultimi 137 anni, su
67 mercati di quattro classi, e la trovano redditizia in modo costante; riportano i risultati al lordo e al netto di costi simulati e
di commissioni ipotetiche del 2 % più il 20 % dei profitti, e avvertono che i costi sono stimati con molta incertezza e
che quelli di rinnovo dei contratti (*roll*) non sono inclusi. Asness, Moskowitz e Pedersen (2013) trovano premi di
valore e di momentum coerenti in otto mercati e classi di attività, correlati negativamente fra loro e legati in parte
al rischio di liquidità di finanziamento globale. Koijen, Moskowitz, Pedersen e Vrugt (2018) estendono a ogni attività
il *carry*, una caratteristica nota in anticipo e indipendente dal modello: predice i rendimenti in sezione
trasversale e in serie storica su azioni e obbligazioni globali, materie prime, Treasury, credito e opzioni, e le
strategie che lo usano sono esposte ai rischi di recessione globale, di liquidità e di volatilità.

Due cautele vengono dalle fonti stesse: questi risultati riguardano portafogli diversificati su decine di mercati, e
le fonti non dicono se si ottengano con pochi contratti; i rendimenti del carry sono presentati come compenso per
rischi precisi, non come guadagni senza rischio.

### 4.5 Previsione intraday con l'apprendimento automatico, e i suoi limiti noti

La prevedibilità intraday al lordo dei costi è documentata. Gao, Han, Li e Zhou (2018), con dati dell'ETF sull'S&P 500 dal 1993 al 2013, trovano che il rendimento della prima mezz'ora predice quello dell'ultima; Baltussen, Da, Lammers e Martens (2021) trovano un momentum intraday forte
in oltre 60 future su azioni, obbligazioni, materie prime e valute fra il 1974 e il 2020, e lo collegano alla domanda
di copertura. Su future su indici azionari, però, Grant, Wolf e Yu (2005) trovano inversioni intraday molto
significative fra il 1987 e il 2002, la cui significatività si riduce nettamente quando i risultati lordi sono
corretti con una stima dello spread denaro-lettera.

Con l'apprendimento automatico (*machine learning*), Gu, Kelly e Xiu (2020) indicano alberi e reti neurali come i
metodi migliori nella previsione dei rendimenti azionari e attribuiscono il guadagno alle interazioni non lineari fra
i predittori. Sulle azioni dell'S&P 500, Krauss, Do e Huck (2017) ottengono rendimenti fuori campione superiori allo
0,45 % al giorno prima dei costi, ma con profitti in calo negli anni recenti; Fischer e Krauss (2018) trovano che le
reti LSTM battono i metodi senza memoria, ma che dal 2010 i rendimenti in eccesso sembrano arbitraggiati via, con una
redditività che oscilla intorno a zero dopo i costi.

Dove la prevedibilità resta forte, l'orizzonte è molto breve e i dati non sono barre di prezzo. Sirignano e Cont
(2019), con miliardi di quotazioni e transazioni su azioni statunitensi, trovano una relazione universale e stazionaria
fra la storia del flusso degli ordini (*order flow*) e la direzione dei prezzi. Aït-Sahalia, Fan, Xue e Zhu (2026)
concludono che la prevedibilità dei rendimenti ad alta frequenza è grande, sistematica e diffusa sugli orizzonti brevi,
al contrario di quella a bassa frequenza, rara e incostante, e attribuiscono un valore a ogni millisecondo guadagnato.
Infine, uno studio recente non ancora sottoposto a revisione confronta LSTM e gradient boosting su barre di cinque
minuti del micro future sul Nasdaq-100 (MNQ) su quattro anni, con convalida a finestra espansiva: nessuna
configurazione supera in modo significativo, fuori campione, il tasso di base del 51,8 %, e i test di permutazione
danno p-value di 0,135 e 0,515 (Mesfin, 2026a).

La letteratura consultata, quindi, non dice che la previsione intraday sia impossibile. Dice che la parte robusta
della prevedibilità sta a orizzonti di secondi o millisecondi e nei dati del libro degli ordini, che i guadagni dei
modelli si sono ridotti nel tempo, e che i costi assorbono una parte grande degli effetti lordi.

---

### 4.6 Aggiornamento del 1° gennaio 2027

Fonti aperte l'1/1/2027, dopo le prove di questo studio: non hanno scelto nessuna prova e non cambiano nessun verdetto.
Livelli di verifica e indirizzi sono in [`RIFERIMENTI_VERIFICATI.md`](RIFERIMENTI_VERIFICATI.md).

**Chi perde sui future.** Ferko, Mixon e Onur (2024), un documento dello staff dell'autorità americana CFTC, seguono
36 538 conti di privati su 50 mercati di future da febbraio 2021 a novembre 2022, molti dei quali sui micro degli indici
azionari: il trader mediano ha una perdita stimata di 100-200 dollari e il 60° percentile va in pari. I dati sono le posizioni di fine giornata,
quindi le operazioni chiuse in giornata non ci sono. Kuo e Lin (2013) studiano 3 470 day trader privati sui future di
Taiwan: in media perdono 26 700 nuovi dollari di Taiwan prima dei costi e 61 500 dopo (ottobre 2007 - settembre 2008), quindi i costi sono più di metà della perdita
netta. In India l'autorità SEBI (2026) trova perdite nette per il 66,0 % dei privati che negoziano future del comparto azionario (indici e singole azioni) nell'anno chiuso
a marzo 2026, contro l'87,7 % nelle opzioni: circa uno su tre non ha perso in quell'anno. Il dato non riguarda solo le operazioni in
giornata e non dice se sono sempre gli stessi, quindi non si confronta con la frequenza di base della sezione 4.1.

**Il decadimento di regole intraday sui future.** Boyarchenko, Larsen e Whelan (2026), autori di uno studio precedente sulla
deriva notturna, riportano che il rendimento dell'E-mini S&P 500 fra le 2 e le 3 di notte di New York, circa 3,7 % l'anno nel campione
originale, è stato in media vicino a zero nel 2021-2025; il contratto sul Nasdaq-100 mostra lo stesso. È un'ora della notte su un future, non
la regola dell'intera notte su SPY e QQQ di questo studio (errata 99), e gli autori attribuiscono gran parte
del calo a una minore dispersione dello squilibrio degli ordini di fine giornata. Rosa (2022) trova
che la regola per cui il rendimento notturno predice l'ultima mezz'ora perde la capacità di previsione fuori campione, mentre una
versione che opera solo oltre una soglia fa meglio di una sempre attiva. Nessuna delle due fonti dà, nel testo letto, un risultato al netto dei costi.

**Uno studio sullo stesso contratto, con una lettura in parte diversa.** Mesfin (2026b, un lavoro diverso
da quello della sezione 4.5; preprint, non sottoposto a revisione) prova 14 famiglie di
segnali intraday su MNQ, 947 giorni del 2021-2025: nessuna supera tutti e cinque i suoi criteri, e undici hanno un lordo sotto il costo ipotizzato
di 2 punti (4 dollari per giro su MNQ, più del doppio del minimo di 1,72 della sezione 5b). Lo stesso lavoro presenta due segnali come positivi dopo i costi: RTH Confluence (196 operazioni) e London Session B (247). Per il
primo il suo testo stesso segnala un tratto di prova contaminato e almeno 53 combinazioni di parametri valutate prima della scelta finale. Questo studio non ha provato quei due segnali: qui non sono né confermati né smentiti.

**Cercare con agenti di intelligenza artificiale.** Gençay (2026, preprint) registra ogni valutazione fatta dalla ricerca e corregge il risultato
per quel numero: su 453 azioni americane e 39 ETF ogni strategia trovata dai modelli linguistici è respinta, mentre una
regola costruita apposta con dati futuri (indice di Sharpe 35) passa i due test statistici usati (Deflated Sharpe e
probabilità di backtest overfitting). Mostra perché un controllo di causalità (sezione 6.4) non si può sostituire con la statistica. Benhamou et al. (2026, preprint) mostrano che ripetere un test non corretto
mentre arrivano i dati produce almeno una promozione falsa nel 94,5 % di 3 000 percorsi senza margine, e propongono una correzione sequenziale. L'Holm cumulato di
questo studio (sezione 6.5) corregge per il numero di prove, non per le letture ripetute della stessa prova. Li et al. (2025, preprint) trovano che i rendimenti simulati di agenti basati su modelli linguistici svaniscono quando finisce la finestra di conoscenza del modello: per questo un
agente del genere non si può giudicare su anni che il suo modello ha già letto (sezione 8.4).

Non è stato trovato nessuno studio sui risultati netti dei day trader privati sui micro future CME.

## 5. Dati e costi

### 5.1 Fonti e periodi

I dati di mercato della pipeline finale vengono da Databento, dal flusso del mercato elettronico del CME (Chicago
Mercantile Exchange, la borsa dei future americani): barre di un minuto con apertura, massimo, minimo, chiusura e volume
dal 2017-01-01 e barre giornaliere dal 2010-06-06, con data di fine esclusa 2025-09-28 [N38]. La serie continua è il
contratto più scambiato del momento, conservata senza aggiustamenti; il salto a ogni cambio di scadenza (*roll*) è tolto
con colonne di correzione cumulata. Dentro una sessione i buchi da 1 a 29 minuti sono riempiti, e una riga riempita
esiste solo dopo che il buco si è chiuso, così il riempimento non usa il futuro [N42]. Le migliori quotazioni in acquisto
e in vendita a un minuto dei micro servono per misurare lo spread: nell'archivio cominciano il 2010-10-03 per MGC e il
2019-05-05 per MES e MNQ [N41] [N146]; i costi misurati di MES e MNQ esistono quindi solo da maggio 2019. Il broker di
riferimento è Interactive Brokers (UK), detto qui IB UK, con il piano IBKR Pro; i suoi file storici sono serviti per una
misura di volume sull'oro.

Fuori dalla pipeline, altre campagne hanno usato l'oro a pronti, opzioni sull'oro e sugli indici, indici di volatilità
del Cboe, fondi quotati (ETF), un pannello giornaliero di future su più classi, l'archivio pubblico gratuito di Binance
per le cripto (scambi, tassi di finanziamento, profondità del libro) e fonti pubbliche gratuite di informazioni diverse
dal prezzo (rapporti CFTC, calendari macro e della Fed, aste del Tesoro, rapporti EIA e USDA). Le campagne più vecchie
hanno usato anche barre storiche di IB UK, di TwelveData, di Binance e di Coinbase, raccolte in una base congelata
dell'oro e di otto cripto [N146].

### 5.2 Periodi tenuti chiusi

La finestra di lavoro della pipeline va dal 2017-01-01 al 2025-09-26. I modelli si addestrano su una finestra che cresce
dal 2017 e si provano su cinque anni di calendario, dal 2019 al 2023, con 7 giorni di separazione fra addestramento e
prova e una maschera che rifiuta ogni istante dal 2024-01-01 [N39]. Due periodi erano chiusi:

- l'**esame 2024-2025** (dal 2024-01-01 al 2025-09-26), da aprire una volta allo stadio 10, mai aperto dalla pipeline
  fino alla chiusura; il 24/11 l'autore l'ha aperto una volta per il solo modello del quando dello stadio 4 (sezione 8.9);
- la **conferma**, cioè i dati comprati dal 28/09/2025 in poi: 18 file su disco, mai convertiti né letti fino al 22/12/2026 [N40] (errata 93).

Per il sistema lento il periodo tenuto da parte cominciava il 2026-06-01 ed è stato letto una volta (sezione 8.3) [N47].
Per le cripto gli anni 2024-2025 erano dati di lavoro e il periodo chiuso comincia il 2026-02-01 [N48].

### 5.3 Costi dai listini ufficiali

I costi sono stati una fonte di errori, e dal 09/10/2026 sono governati da una regola scritta e applicata dal codice
[N26]. In breve:

1. le commissioni vengono solo dal listino ufficiale di IB UK, piano IBKR Pro, per lo strumento esatto; le tariffe di
   borsa e regolamentari solo dal listino della borsa e dalla pagina delle tariffe di terzi del broker; ogni voce con
   indirizzo e data di consultazione;
2. il valore nozionale di un future è il prezzo di quel future per il moltiplicatore ufficiale di quel contratto, mai il
   prezzo di un ETF o di un indice;
3. lo spread viene dalle quote misurate del contratto esatto, con un pavimento di uno scatto minimo di prezzo (*tick*);
4. tutti i costi vivono in un solo file, letto da un solo lettore, e un controllo che fallisce chiuso gira in testa a
   ogni corsa che usa costi: una corsa che lo salta non produce un verdetto.

La regola è nata da un errore concreto: un programma aveva calcolato il nozionale del micro oro con il prezzo di un ETF
sull'oro invece che con quello del future, e il costo di un giro risultava 11,4 volte più grande del vero [N50]. Il file
dei costi in vigore è la versione del 2026-10-09, con impronta sha256 che comincia per `31e1fc0f` [N44]: è l'impronta del file privato `COSTI_IBKR.json`, che il file pubblico `data/costs_ibkr_public.json` riporta nel campo `source_file_sha256`. Il file pubblico è un altro file, con sha256 `785eb02e7b3a179fa26a18bbc908fd5c201d764e275e5c52535532fd41ea828d` (calcolata il 27/11/2026 sul file di questo repository: `sha256sum data/costs_ibkr_public.json`). Per i tre
micro le tariffe per contratto e per lato sono: MNQ e MES 0,25 dollari di commissione, 0,35 di borsa e 0,01
regolamentari, totale 0,61; MGC 0,25, 0,70 e 0,01, totale 0,96 [N43]. La tariffa regolamentare di 0,01 dollari per lato è
il valore del listino scritto nel file dei costi, versione 2026-10-09. Riletta l'1/1/2027 sulla pagina della NFA: 0,01 per lato dal
1/7/2026 e 0,02 dal 1/7/2027, cioè 0,02 dollari in più per giro da quella data; nessun risultato di questo studio cambia.

Lo spread si paga come mezzo spread a ogni lato, e il suo pavimento è un tick per giro: 0,50 dollari su MNQ, 1,25 su MES
e 1,00 su MGC [C264] [C259] [C254], cioè dell'ordine di un decimo di punto base del nozionale sul Nasdaq e di qualche
decimo sull'S&P 500 e sull'oro [C64] [C53] [C42]. Lo spread vero è stato misurato come mediana su un anno delle
quote del micro (2024-09-27 → 2025-09-26 [C243]), con quel pavimento. Il valore misurato per strumento non si
pubblica, e nemmeno i costi in punti base calcolati ai prezzi del fornitore, per la licenza dei dati (sezione 5.4): qui e
nella sezione 5b i costi in punti base compaiono solo come ordine di grandezza. Un giro completo, con lo spread misurato,
vale di mediana annua meno di 1 punto base sui micro indici e circa 1 sul micro oro [C34] [C23] [C12]; sulle operazioni
dei sistemi provati, che cadono nei momenti di maggior movimento, fino a circa 2 [C233]. Il costo più basso considerato
nel progetto, il contratto grande con lo spread al pavimento di un tick, sta sotto 1 punto base sui tre sottostanti
[C45] [C56] [C67]. Nel progetto non c'è un costo misurato «da istituto».

L'anatomia dei costi, cioè come queste voci si compongono e quanto pesano rispetto agli effetti cercati, è nella sezione
5b.

### 5.4 Che cosa non si può ridistribuire

I dati grezzi di mercato, e tutto ciò che ne deriva riga per riga (barre, quote, elenchi di operazioni, serie
giornaliere, prezzi di riferimento del fornitore), sono stati comprati o scaricati con licenze di Databento, IB UK e
altri fornitori che non ne permettono la ridistribuzione. Questo rapporto e il registro pubblico contengono solo
statistiche aggregate. Del codice si pubblicano le due fasi principali, ripulite e con una storia nuova; il
codice delle altre campagne e dei validatori resta privato, e i repository vecchi non si pubblicano perché contengono
nella loro storia configurazioni del sistema dal vivo e credenziali. Il file pubblico dei costi contiene le
tariffe e le loro fonti, senza i prezzi del fornitore. Per la stessa ragione questo rapporto non pubblica gli spread
misurati per strumento né i costi in punti base calcolati ai prezzi del fornitore, se non come ordine di grandezza
(sezioni 5.3 e 5b). Per chi vuole ripetere il lavoro, l'appendice C e `docs/reproduce.md` elencano simboli,
schemi, periodi e conteggi necessari per comprare di nuovo gli stessi dati.

---

## 5b. Anatomia dei costi: di che cosa è fatto un giro e quanto chiede al verso

> **Intestazione dei costi.** File dei costi `COSTI_IBKR.json`, versione del 2026-10-09, sha256
> `31e1fc0fe6bdcdfff176e8dd733136c9b9ca41058d30e525ee6adcf77a4b2167` [C1]. Costo per giro (andata e ritorno) in bps del
> nozionale, mediana dell'anno 2024-09-27 → 2025-09-26 [C243], come ordine di grandezza: sotto 1 su MNQ e MES e sui tre
> contratti grandi, circa 1 su MGC [C34] [C23] [C12] [C45] [C56] [C67]. Cripto su Binance (fuori dal file IBKR, eccezione
> dichiarata nelle campagne): perpetuo circa 10 bps per giro [C73] [C78]; incasso del tasso di finanziamento con due
> posizioni (pronti e perpetuo) circa 30 [C81] [C85] [C89].

Il costo ha deciso meno prove di quanto si potrebbe pensare. Nella tabella dei lordi del 19/11 le 47 famiglie del
registro [C239] si dividono così:

- in **30** il costo non decide: il lordo non si distingue da zero o dal caso, oppure il netto è già positivo con i costi
  da cliente al dettaglio ma non si distingue dal caso o dal restare sempre lunghi; nessun costo, nemmeno zero, le
  farebbe passare [C241];
- in **6** il lordo è positivo e la fonte scrive che il costo lo ha superato; cinque avevano un p nominale sotto 0,05,
  la sesta (la vendita di bitcoin nelle ore americane) non è mai stata provata [C240];
- in **11** il lordo non è scritto [C242].

Questa sezione non fa calcoli nuovi: raccoglie numeri già scritti nelle campagne e li mette uno accanto all'altro. Dove un
valore non è stato misurato lo dice, e non lo stima. Le tariffe sono quelle del listino ufficiale; lo spread viene dalle
quote misurate, che per la licenza dei dati non si pubblicano (sezione 5.4): i costi in punti base compaiono solo come
ordine di grandezza.

### Le parti di un giro

Per un future un giro ha tre voci: la commissione del broker, le tariffe della borsa e delle autorità di vigilanza, e lo
spread. Lo spread si conta come mezzo spread pagato a ogni lato, con un ordine a mercato. Lo scivolamento oltre lo spread
non è mai stato misurato: il libro dei costi non lo contiene e nei backtest vale zero [C10]. Per questo ogni costo di
questa sezione è un limite inferiore del costo vero. Per i future tenuti in giornata il finanziamento non si applica; gli
interessi sul margine non sono inclusi [C11].

| contratto | commissione IBKR | tariffa di borsa | tariffa regolamentare | spread al pavimento di un tick | somma | giro in bps, mediana annua | giro in bps sulle operazioni della prova del 12/11 |
|---|---|---|---|---|---|---|---|
| MGC (micro oro) | 0,50 [C251] | 1,40 [C252] | 0,02 [C253] | 1,00 [C254] | **2,92** [C255] | circa 1 [C12] | circa 2 [C233] |
| MES (micro S&P 500) | 0,50 [C256] | 0,70 [C257] | 0,02 [C258] | 1,25 [C259] | **2,47** [C260] | sotto 1 [C23] | circa 1 [C232] |
| MNQ (micro Nasdaq-100) | 0,50 [C261] | 0,70 [C262] | 0,02 [C263] | 0,50 [C264] | **1,72** [C265] | sotto 1 [C34] | sotto 1 [C231] |
| GC (oro) | 1,70 [C266] | 3,30 [C267] | 0,02 [C268] | 10,00 [C269] | **15,02** [C270] | sotto 1 [C45] | — |
| ES (S&P 500) | 1,70 [C271] | 2,76 [C272] | 0,02 [C273] | 12,50 [C274] | **16,98** [C275] | sotto 1 [C56] | — |
| NQ (Nasdaq-100) | 1,70 [C276] | 2,76 [C277] | 0,02 [C278] | 5,00 [C279] | **9,48** [C280] | sotto 1 [C67] | — |

Valori in dollari per giro e per contratto, salvo le ultime due colonne: due volte le tariffe per lato del listino, più un
tick di spread (il valore di un tick è lo scatto minimo di prezzo per il moltiplicatore del contratto). La somma è un
limite inferiore: sui micro lo spread misurato può essere più largo di un tick, e lo scivolamento non c'è. Le ultime
due colonne sono il giro in punti base del nozionale, come ordine di grandezza: la mediana dell'anno più recente, con lo
spread misurato sul micro o al pavimento sul contratto grande, e la media pagata sulle operazioni di una prova vera, la
«dal quando al sistema» del 12/11 a 60 minuti, che cadono nei momenti di maggior movimento e costano di più; per i
contratti grandi non ci sono operazioni misurate. I valori esatti non si pubblicano, perché insieme alle tariffe
permetterebbero di risalire al prezzo e allo spread del fornitore. Il metodo della misura è nella sezione 5.3. La tariffa regolamentare di 0,01 dollari per lato è
quella del listino nel file dei costi, versione 2026-10-09.

![Tariffe di listino e pavimento dello spread per un giro](figure/anatomia_costi.png)

La figura mostra due cose. Sul micro oro la tariffa della borsa, 0,70 dollari per lato, è quasi tre volte la commissione
del broker, 0,25 [C5] [C3]; sui micro indici è 0,35 contro 0,25 [N43]. Sul contratto grande le tariffe crescono meno del
contratto, che vale dieci volte il micro: in proporzione al nozionale, quindi, commissioni e tariffe costano meno sul
contratto grande, mentre lo spread al pavimento vale lo stesso, perché tick e moltiplicatore crescono insieme. Il
confronto col contratto grande va preso con cautela: nell'archivio non ci sono quote dei contratti grandi, e il loro
spread è fissato al pavimento di un tick, cioè nel caso più favorevole [C42] [C53] [C64].

Sulle cripto il quadro cambia scala. La commissione di Binance per gli ordini che prendono liquidità (*taker*), al
livello base, vale 5 bps per lato sul perpetuo [C68] e 10 sui pronti [C79]: da sola fa 10 bps per giro sul perpetuo
[C69], e lo spread misurato e il tasso di finanziamento pagato durante operazioni di 15 minuti aggiungono poco [C70]
[C75] [C71] [C76]. Una strategia con due posizioni, come l'incasso del tasso di finanziamento, paga circa 30 bps per
giro completo [C81].

Il costo dipende anche da quando si opera. Sulle operazioni dei sistemi provati il giro misurato è stato più alto della
mediana annua: fino a circa 2 bps sul micro oro nella prova «dal quando al sistema» del 12/11 a 60 minuti [C233], sotto
1 sul micro Nasdaq nel sistema completo del 14/11 [C236]. Sulla storia intera dei micro indici, con prezzi più bassi, i
giri mediani sono stati sotto 1 bp sul micro Nasdaq e circa 1 sul micro S&P 500 [C235] [C234].

### Quanti versi giusti servono per pareggiare

Se un'operazione guadagna in media |r| quando indovina il verso e lo perde quando sbaglia, il giro c si paga solo con
una quota di versi giusti a* = 1/2 + c/(2·E|r|). Le campagne hanno misurato questa soglia sul movimento realizzato nei
momenti in cui i loro modelli entravano, con il giro misurato sulle loro operazioni. Le soglie per orizzonte non valgono
per la media di tutti i momenti: su Nasdaq, S&P 500 e bitcoin sono misurate nel decimo dei momenti che il rilevatore
indicava come più mossi, sull'oro sui segnali di uno dei sistemi provati (S1); quelle a una sessione usano una decisione
per ogni sessione. È la forma corretta dopo l'errata
40, che aveva usato l'ampiezza nominale di una barriera. Il file `figure/pareggio_per_orizzonte.csv` riporta le soglie
senza il movimento medio e il giro da cui sono calcolate: insieme permetterebbero di ricavare il costo misurato.

![Soglia di pareggio per orizzonte](figure/pareggio_per_orizzonte.png)

Sul Nasdaq, nei momenti più mossi, servono il 52,9 % di versi giusti a 15 minuti [C95], il 52,1 % a 30 [C98] e il 50,8 % a 240 [C107]: la
soglia scende perché il movimento medio cresce con l'orizzonte più del costo. Sull'S&P 500, dove il movimento è più
piccolo, nei momenti più mossi si va dal 55,1 % a 15 minuti [C110] e dal 53,8 % a 30 [C113] al 51,5 % a 240 [C122]. Sull'oro, sui segnali del sistema S1 e con i costi del
micro, si va dal 58,7 % [C141] al 52,5 % [C145]. Con una decisione per sessione la soglia scende ancora: 51,0 % su ES e
50,6 % su NQ [C138] [C139]. Bitcoin con i costi Binance chiede il 60,9 % a 15 minuti [C125] e il 52,8 % a una sessione
[C140].

Sotto i 15 minuti le misure disponibili sono solo sull'oro, con un'etichetta di segno e la soglia sull'ampiezza
attesa, non sul movimento realizzato: 73,3 % a 1 minuto e 60,6 % a 5 [C146] [C147]. Nella figura sono cerchi vuoti, perché non sono confrontabili
alla lettera con le altre. Per l'oro a una sessione e per orizzonti di più giorni questa soglia non è stata misurata
[C148] [C149].

Le accuratezze del verso misurate nelle campagne dentro la giornata sono rimaste per lo più fra il 48,5 % e il 52,5 %
[N71] [N75] [N86]. A orizzonti lunghi la soglia si avvicina al 50 % (50,8 % a 240 minuti sul Nasdaq [C107]), ma i
segnali diventano pochi. Lì la potenza manca: con i segnali disponibili un margine così piccolo non si è potuto
distinguere dal caso (per NQ a 240 minuti servirebbero circa 18 anni di segnali [N74]).

### Il lordo misurato contro il costo, famiglia per famiglia

Il file `figure/lordi_vs_costi.csv` riporta, per le famiglie con numeri scritti, il lordo più alto e il costo più basso
che la tabella dei lordi scrive fra i costi usati dalla prova. Il costo vi compare solo come ordine di grandezza; la
colonna `lettura` dice se il lordo più alto supera il costo più basso, confrontando i valori esatti delle fonti. Dove la
tabella scrive un solo valore, per esempio la mediana per mercato, si usa quello, e le colonne `che_cosa_e_il_lordo` e
`che_cosa_e_il_costo` lo dicono riga per riga. Il lordo più alto e il costo più basso non appartengono per forza alla
stessa cella: il confronto è il caso più favorevole che le fonti permettono, non la misura di una regola.

Fra le famiglie in cui il costo supera il lordo, alcune sono arrivate vicine al pareggio. Il momentum infragiornaliero su
NQ ha un lordo di 1,55 bps contro un costo di circa 2 [C204] [C205]. L'anticipo di BTC sull'oro a 5 minuti ha un lordo di
0,22 bps, contro un costo sotto 1 bp ma più alto del lordo [C216] [C217].

In altre famiglie il lordo più alto scritto supera il costo più basso scritto. Nessuna di queste è un margine
dimostrato: in tutte, salvo la deriva notturna (errata 99), la prova non ha passato il proprio criterio statistico (secondo la prova, una correzione per le prove multiple,
Holm o Benjamini-Hochberg, oppure un intervallo di confidenza sopra zero), e in alcune la potenza non bastava.

- **Rottura del range d'apertura** (tredici famiglie di regole). La cella migliore su NQ ha un lordo di 4,21 bps
  contro un costo mediano di circa 2 [C192] [C193], e il suo netto resta positivo anche col costo dell'emendamento
  [C245]; su NG il lordo più alto, 20,24 bps, supera il costo mediano del mercato [C183] [C184]. Nell'insieme della
  famiglia, 12 celle hanno il netto positivo [C246]. Ma il criterio della prova (Benjamini-Hochberg al 10 % globale e
  Sharpe deflazionato almeno 0,95) non passa in nessuna cella, con nessuno dei tre costi provati [C247]; e nell'intera
  campagna delle tredici famiglie 854 celle su 1 127 erano «non rilevabili» (sezione 10.3) [N109]; 12 di queste non hanno mai aperto una posizione (errata 95).
- **Rottura giocata al contrario** (diagnosi del margine, 22/10). Su 39 celle in cui si entra contro la rottura di un
  massimo o di un minimo, col micro e col contratto grande al pavimento di un tick, il lordo più alto è +7,71 bps, su NQ a
  240 minuti, contro un costo sotto 1 bp [C156] [C157]: ma il «sempre lungo» negli stessi momenti fa di più, e i semestri
  positivi sono 8 su 12, contro i 9 richiesti [N137]. Su NQ a 30 minuti, col contratto grande, il netto è +0,95 bps con il
  limite inferiore a +0,19; il rapporto scrive che non batte il «sempre lungo» negli stessi momenti (+0,69), senza dire
  se il confronto è sul netto o sul limite inferiore, e i semestri positivi sono 8 [N137]. Le celle sull'oro della
  stessa diagnosi hanno un lordo fra 0 e +0,5 bps, che il giro del contratto grande, sotto 1 bp sul periodo, cancella
  [C238].
- **BTC a 4 ore sui micro future** (esplorazione larga sulle cripto). Il lordo è 2,62 bps per giro contro un costo di
  circa 2 nello scenario migliore e circa 3 in quello centrale [C213] [C214] [C248]; col costo migliore il lordo lo
  supera. Il criterio del guadagno della prova (rendimento netto della regola meno quello incondizionato, con il limite
  inferiore dell'intervallo bootstrap sopra zero) non passa in nessuno dei sei scenari di costo [C249]. La tabella dei
  lordi scrive anche «netto negativo in tutti i sei scenari»: secondo la definizione del criterio, la frase riguarda il
  netto meno il rendimento incondizionato dello stesso periodo, non il netto della regola da solo [C250].
- **NQ a 240 minuti sulla storia intera**: un lordo di 4,2 bps contro un costo sotto 1 bp [C168] [C169]; la riga non
  passa Holm, e per confermare il netto servirebbero circa 18 anni di segnali [N74]. Rimisurato con altri metodi lo
  stesso punto scende (sezione 8.7) [N141].
- **Deriva notturna degli indici su SPY e QQQ** (fondi quotati). Il lordo per notte va da 3,2 a 5,9 bps [C281], contro
  un costo di circa 2 bps per notte con 10 000 dollari [C282]. Tre varianti hanno veri nel file i primi sei criteri; il
  verdetto scritto nella fonte è 0 su 11, ma è sbagliato: il settimo criterio non era mai stato calcolato, e calcolato passa
  per tutte e tre [N138]. L'esito giusto è 3 su 11 in esplorazione, mai confermate; non è un vantaggio dimostrato
  (errata 99).

Il file elenca nello stesso gruppo anche i dieci bersagli GBM sull'oro (2,6 contro circa 2 [C162] [C163]) e la riga
migliore su MNQ della prova «dal quando al sistema» (2,11 contro un costo sotto 1 [C177] [C178]), con il criterio
statistico non passato scritto accanto.

In breve: con i costi da cliente al dettaglio il giro dei micro vale, di mediana annua, meno di 1 bp sui micro indici e
circa 1 sul micro oro [C34] [C23] [C12], e sulle operazioni dei sistemi provati fino a circa 2 [C233]. In 30 famiglie su
47 il costo non decide: nessun costo le farebbe passare [C241]. Un costo più basso, come quello di un contratto grande con
spread a un tick, avvicinerebbe al pareggio alcune famiglie. Se basterebbe anche a far passare un criterio statistico non
è stato provato: per diverse famiglie, fra cui la rottura del range d'apertura e l'anticipo di BTC sull'oro, la tabella
dei lordi scrive che a costo da istituto il risultato «non è ricavabile senza una corsa».

---

## 6. Metodo

### 6.1 La pipeline a stadi

La pipeline finale è un solo comando che attraversa gli stadi in ordine di dipendenza (figura della sezione 2.2) e
salta uno stadio quando il suo manifesto (impronta degli ingressi, del codice e dei parametri) dice che niente è
cambiato. Il piano dello stadio segue un ciclo fisso: **ricerca** (letteratura e dati storici, nessun numero nuovo),
**misura** (corsa del piano sigillato), **rapporto** con le opzioni e la proposta, **integrazione** nel codice della
pipeline, **ricalcolo** da zero. Il piano ammetteva anche un passo indietro su uno stadio già chiuso, detto
«ritorno»: ne è stato usato uno negli stadi 3, 4 e 5 (nota sulla pipeline, sezione 8). Dopo ogni integrazione la pipeline si rigenera da zero sui tre mercati e le uscite
devono coincidere al bit con quelle della ricerca; gli stadi successivi leggono solo le uscite definitive. Lo stadio 0
ha verificato che i primi passi si riproducessero al bit da zero su GC, ES e NQ, ed è stato confermato dal validatore
[N30].

### 6.2 Il piano sigillato prima dei numeri

Ogni idea nuova parte da un piano scritto prima di guardare i dati: ipotesi, ipotesi nulla, confronto di riferimento,
universo e periodi, costi, numero esatto di valori p della famiglia, potenza contro l'effetto della letteratura, e il
criterio che, se osservato, chiude l'ipotesi. Il piano si **sigilla**: se ne calcola l'impronta sha256, la si registra
con l'ora in un file a parte e lo si mette sotto controllo di versione. Dopo il sigillo il piano non si tocca; una
modifica è un emendamento sigillato, ammesso solo prima dei dati veri. Nel progetto ci sono 93 file di sigillo nella
cartella dei sigilli della pipeline finale: 86 alla chiusura del 22/11, più i 4 della prova d'esame, i 2 della Fase 0 del
Progetto 2 (25/11) e la clausola di chiusura dell'ultima campagna dell'estensione (26/11) [N51] [N185] [N199]. Il sigillo non impedisce di sbagliare, ma rende visibile ogni
scostamento: le sezioni 7 e 10 ne riportano diversi.

### 6.3 Canarini

Un **canarino** è una prova con esito noto, fatta girare sul codice vero prima dei dati veri. Un segnale che conosce il
futuro, spostato correttamente di una barra, non deve guadagnare; un uso del futuro piantato apposta deve essere visto;
in un mondo simulato con un effetto noto (anche zero) la corsa deve ritrovare quell'effetto. Se un canarino non vede ciò
che è stato piantato, la misura è cieca e la corsa non è valida. Dal 12/11 le impronte dei file dei canarini fanno parte
del piano sigillato e la corsa non parte se non coincidono [N55]: la regola è arrivata dopo due casi in cui un canarino
era stato cambiato senza emendamento (sezione 7.3).

### 6.4 Il controllo dell'uso del futuro, prezzi compresi

L'uso del futuro (*look-ahead*) è il difetto per cui una decisione usa un dato che, nel momento in cui la si prende, non
esiste ancora. La regola del progetto, scritta il 31/08 (sezione 9), lo vieta in ogni stadio: colonne d'ingresso,
segnali, filtri e **prezzi d'ingresso e d'uscita**. Se la decisione nasce dalla chiusura della barra *j*, il primo
prezzo ammesso è la chiusura di *j* o l'apertura di *j*+1, mai l'apertura di *j*; l'unica eccezione è un livello
dichiarato prima, come un ordine limite a una soglia calcolata al segnale. Quattro corollari:

- un controllo di parità fra il sistema dal vivo e il simulatore che non confronta i prezzi e il guadagno non è un
  controllo di parità;
- due strade indipendenti che danno lo stesso numero provano la riproducibilità, non la causalità;
- i test di causalità coprono anche l'esecuzione, non solo i segnali;
- prima di pubblicare un numero si rigioca con l'ingresso causale: se il totale cambia, il numero non si pubblica.

Nella pipeline finale ogni stadio ha una «prova dello spostamento»: tutte le colonne vengono ricalcolate con i dati
tagliati a un istante T e confrontate al bit con quelle calcolate sulla storia intera; se una colonna cambia, usava dati
successivi a T. La prova ha un punto cieco, trovato dopo la chiusura: quella dello stadio 4 taglia i mercati compagni
dal file già riempito, e non poteva vedere due colonne che leggevano un minuto riempito di un buco ancora aperto
all'istante della decisione (errata 83, sezione 8.9). Il calendario degli annunci macro è un limite dichiarato: per il periodo di sviluppo è stato ricostruito
dopo i fatti e non porta, evento per evento, la data in cui era noto; un caso è documentato nell'elenco degli errori
(voce 44-FI, la riunione della Fed di marzo 2020).

### 6.5 Correzione per le prove multiple sul registro cumulato (Holm)

Quando si fanno molte prove, alcune escono «significative» per caso. La correzione di Holm (Holm, 1979) è una regola a
scalini: si ordinano gli N valori p dal più piccolo al più grande e si confronta il k-esimo con α/(N − k + 1),
fermandosi al primo che non passa. Controlla la probabilità di avere anche un solo falso positivo nell'intera famiglia,
ed è prudente quando le prove sono dipendenti fra loro; procedure che sfruttano la dipendenza, come quella di Romano e
Wolf (2005), non sono state usate.

La novità del progetto è *su quale famiglia* si applica. All'inizio ogni campagna correggeva le proprie prove. Dal 16/10
i piani hanno cominciato a contare le prove precedenti della stessa linea di lavoro (612 = 356 + 256, poi 690 = 612 +
78); il 17/10 un piano ha dichiarato una famiglia di 905 valori p presi da cinque linee di lavoro; dal 26/10 i piani
riportano il conteggio esatto per sottostante (allora NQ 404, ES 403, GC 1 621), e l'11/11 un cancello cumulato per
sottostante è stato applicato per la prima volta a una misura [N52]. La regola finale: N è il numero di righe del
registro nel perimetro di un sottostante (per l'oro: GC, MGC e i nomi del future dell'oro usati dalle campagne più
vecchie; l'oro a pronti è un altro strumento), e le righe senza p, come le celle contate da un piano e mai eseguite,
entrano con p = 1, perché N non si restringa alle sole celle misurate. Una riga esce dall'N solo se è marcata in modo
esplicito come «fuori dall'N cumulato» (misure che non sono prove, conti di potenza): nel registro finale sono 21 [N1].

Con N così grandi e con queste soglie, un effetto piccolo misurato sugli anni 2019-2023, che ogni prova ha già usato,
non passerebbe la correzione cumulata con la potenza di queste prove. Questo è voluto: è il prezzo di avere guardato
tante volte gli stessi dati. Le righe che passano sul registro finale sono 22, tutte di volatilità o di «quando»,
nessuna di verso; 14 passavano già alla chiusura del 22/11, e le altre 8 sono la prova d'esame del 24/11 (sezione 8.9)
[N7]. Il numero va letto con quattro cautele.

- **Il pavimento del p.** Un p ottenuto con R repliche di un'ipotesi nulla non scende sotto 1/(R+1). Delle 4 117 righe
  con un p, solo 25 stanno sotto 10⁻⁴: 12 della prova «dal quando al sistema» del 12/11, tutte a 2·10⁻⁵, che è il
  pavimento con 49 999 repliche; 3 dell'S&P 500 del 16/10, con un p asintotico unilaterale calcolato da media ed errore
  standard; una a 6·10⁻⁵; le 9 della prova d'esame, 8 a 1·10⁻⁵ (il pavimento con 99 999 repliche) e una a 5·10⁻⁵ [N124].
  Le 22 che passano sono quelle con p fino a 5·10⁻⁵, tranne una: la riga d'esame dell'oro a 5·10⁻⁵, sopra la soglia
  dell'oro. In 44 delle 47
  campagne che hanno almeno un p, il p più piccolo registrato sta sopra 4,97·10⁻⁵, la più alta delle tre soglie alla
  chiusura del 22/11 (oggi 4,94·10⁻⁵, con lo stesso conto): per
  esempio 3,3·10⁻⁴ nella fase B dello stadio 3, 10⁻³ nelle tredici famiglie di regole, 0,005 nella fase B dello stadio 5
  e 0,01 nello sweep dello stadio 3 [N126]; in diverse di queste il limite era dato dal numero di repliche (0,005 negli
  stadi 4 e 5, 1/2 000 nello stadio 6) [N53]. Dove il pavimento sta sopra la soglia, la soglia cumulata era
  irraggiungibile per costruzione e vale il criterio della campagna; il cumulato è diventato un cancello solo
  dall'11/11 (il ritorno sullo stadio 5 e il quando senza direzione lo avevano fra le condizioni), prima era
  un'informazione. Prima del 12/11
  l'unica campagna con un p sotto 4,97·10⁻⁵ è la pre-analisi del 16/10, e solo su misure di volatilità [N124] [N126];
  fra le prove di verso con 49 999 repliche il p più piccolo è 0,0052 [N127]. Le 3 239 righe senza p entrano con p = 1 [N124].
- **La sensibilità a N.** Gli N sono limiti inferiori (sezione 10.4). Con N più grande le righe che passano calano: sul
  registro del 21/11 le quattro dell'oro e le quattro del Nasdaq passavano solo finché N restava sotto 2 500, una delle
  sei dell'S&P 500 solo fino a 1 023; con N una volta e mezza quello del registro sarebbero passate 9 righe, con N doppio
  5 [N125]. Il conto non è stato rifatto con le righe della prova d'esame.
- **Tre perimetri soli.** La correzione cumulata è stata fatta sui tre sottostanti principali, che contengono almeno
  4 740 delle 7 394 righe [N114]. Le prove sulle cripto, sugli altri future, sui fondi quotati e sulle opzioni non hanno
  un perimetro cumulato, e qualcuna passa la correzione della propria campagna: per esempio il verso del bitcoin a
  orizzonti brevi nell'esplorazione larga (sezione 8.1, capitolo I) [N78].
- **Un conto in parte retrospettivo.** Il cumulato per sottostante è un cancello solo dall'11/11 [N52]; per le prove
  precedenti è stato calcolato dopo, sul registro finale.

Prima del registro, una verifica del 08/09 aveva contato 93 226 configurazioni cercate senza un'ipotesi nulla sulla
propria selezione; nessuna entra in N [N54].

### 6.6 Ipotesi nulle con riselezione

Un'ipotesi nulla è un mondo simulato in cui l'effetto, per costruzione, non c'è: versi rovesciati per sessione,
etichette ridisegnate da un modello di sola volatilità, sessioni permutate, ingressi a caso alla stessa ora e nello
stesso terzile di volatilità. Il progetto distingue due usi. In quello valido l'**intera procedura di selezione** (la
cella migliore di una griglia, le colonne migliori, le strategie migliori degli ultimi dodici mesi) si ripete dentro ogni
replica, così il mondo nullo porta con sé tutta la libertà della ricerca: è la logica del *reality check* di White
(2000). In quello non valido («scegli e poi prova») si tiene la cella vincente e si prova solo quella contro il mondo
nullo. Il sistema completo su MNQ della sezione 8 ha ripetuto la sua selezione mensile in ognuna di 49 999 repliche [N3].

### 6.7 Potenza minima

La potenza si calcola prima dei dati, contro l'effetto della letteratura e alla soglia corretta. Sotto il 60 % la prova
non si esamina [N36]. La potenza è la ragione per cui il progetto separa «non rilevato» da «assente»: un no con potenza
dell'8 % non dice quasi niente sull'esistenza dell'effetto, dice solo che questa prova non poteva vederlo. La potenza ha
anche fermato prove prima che si comprasse un solo dato (sezione 8.4).

### 6.8 Il validatore

Il **validatore** (*validator*) è un agente che parte da un contesto vuoto, legge solo i file su disco, ricalcola ogni
misura dai risultati grezzi con codice proprio, verifica sigillo, canarini, potenza, costi e conteggio delle prove, ed
emette uno di quattro verdetti:

- **INVALID** (non valida): la corsa non è una misura (sigillo violato, dati riservati toccati, canarino fallito, potenza
  sotto il 60 %, costi mancanti, ricalcolo diverso);
- **FALSIFIED** (smentita): misura valida, con potenza sufficiente, in cui il criterio dichiarato non passa;
- **INCONCLUSIVE** (non decisa): misura valida che non decide, per esempio per poca potenza in una prova eseguita lo
  stesso per ordine scritto dell'autore, come il sistema su MNQ (sezione 8.6); in questo rapporto si dice «non rilevato
  con la potenza disponibile». Lo strumento pubblico (`prereg-research-agents`) applica la regola senza eccezioni e dà
  INVALID sotto il cancello di potenza;
- **CONFIRMED** (confermata): tutti i controlli passano e il ricalcolo coincide; anche allora l'ipotesi arriva solo allo
  stato di «ricerca», mai di certificazione, che è una decisione dell'autore [N36].

Il validatore ha il veto sulla certificazione. L'unica certificazione del progetto, quella del sistema lento del 13/09,
sta però fuori da questo metodo: senza piano sigillato, ipotesi nulla, potenza né verdetto del validatore, è una
decisione dell'autore (sezione 8.3) [N140]. I verdetti registrati prima del 10/09 sono stati trascritti in questo
vocabolario: per loro FALSIFIED vuol dire «non ha passato il suo cancello» e non implica che la potenza fosse
sufficiente. Anche dopo, il vocabolario non è stato applicato in modo uniforme: alcune prove dichiarate FALSIFIED
avevano una potenza sotto il 60 %, per esempio l'incasso del tasso di finanziamento del 19/11, con una potenza al più
dello 0,3 % a leva 1× [N131]. In questo rapporto, dove la potenza non bastava, l'esito si scrive «non passa il
criterio» e non «smentita».

### 6.9 Il revisore critico

Il **revisore critico** è un agente che rilegge un lavoro finito e cerca i difetti: uso del futuro, prezzi d'ingresso,
selezione sui dati sbagliati, conteggio delle prove, scostamenti dal piano. Interviene in tre momenti fissi: a fine
stadio (con un giudizio di conformità al piano), prima di ogni integrazione nella pipeline e sul giudizio finale. Le sue
correzioni sono «obbligatorie» o «consigliate» e vengono applicate prima della consegna.

### 6.10 Il ciclo di una prova

Il diagramma riassume il percorso di una singola prova, dall'idea alla riga del registro.

```mermaid
flowchart TD
    A["Idea<br/>(fase di ricerca: letteratura, dati storici, registro)"] --> B["Piano scritto dal proponente<br/>ipotesi · nulla · costi · famiglia di p · potenza · criterio"]
    B --> P{"Potenza ≥ 60 %?"}
    P -- no --> NE["Non esaminata<br/>riga nel registro con p = 1"]
    P -- sì --> S["Sigillo<br/>impronta sha256 e ora, sotto controllo di versione"]
    S --> C["Canarini sul codice vero<br/>mondi simulati con esito noto"]
    C -- "rosso o cieco" --> STOP["Corsa ferma<br/>emendamento sigillato o INVALID"]
    C -- verde --> E["Esecuzione<br/>controllo dei costi in testa · manifesto di impronte e semi"]
    E --> V["Validatore<br/>contesto vuoto · ricalcolo con codice proprio"]
    V --> H["Holm sul registro cumulato<br/>perimetro del sottostante"]
    H --> VER["Verdetto<br/>CONFIRMED · FALSIFIED · INCONCLUSIVE · INVALID"]
    VER --> R["Registro delle prove<br/>una riga per cella, anche se non eseguita"]
    VER --> ERR["Elenco degli errori<br/>ogni scostamento trovato"]
    NE --> R
    STOP --> ERR
```

*Figura: il ciclo di una prova nella forma finale del metodo, in vigore per intero dall'11-12/11 (cumulato come cancello,
impronte dei canarini nel piano). Le campagne più vecchie ne hanno seguito solo una parte (sezioni 3.2 e 10.2).*

---

## 7. Il sistema di agenti

### 7.1 I ruoli

Il lavoro è stato diviso fra agenti software basati su modelli linguistici (Claude di Anthropic, usato attraverso
Claude Code), che non condividono memoria e comunicano solo attraverso file sotto controllo di versione.

| ruolo | che cosa fa | che cosa non fa |
|---|---|---|
| **supervisore** | la sessione principale: tiene il piano, divide il lavoro, coordina il ciclo di ogni stadio, si ferma agli stop previsti | non scrive il codice delle corse |
| **proponente** (*proposer*) | fa la ricerca di letteratura e scrive e sigilla il piano | non vede mai i risultati numerici |
| **esecutore** (*executor*) | scrive il codice del piano, lancia le corse, scrive i risultati grezzi e il registro di esecuzione; se trova un difetto si ferma | non interpreta e non dà verdetti |
| **validatore** (*validator*) | ricalcola da zero con codice proprio e dà il verdetto; ha il veto sulla certificazione | il suo codice non entra nel sistema |
| **agente-archivio** | registro delle prove, verbali, rapporti, documentazione | non decide esiti |
| **revisore critico** | rilegge il lavoro finito nei tre momenti fissi | non scrive |

Le decisioni riservate all'autore sono rimaste fuori dagli agenti: acquisti di dati, apertura dei periodi chiusi,
soldi veri, chiusura di una linea di lavoro, cancellazioni. Nelle ultime settimane l'autore ha delegato agli agenti le
scelte di metodo minori, con la regola di prendere sempre l'opzione più prudente coerente col piano e di scriverla in un
elenco di «decisioni prese in autonomia».

### 7.2 Perché separare

La separazione serve a togliere a chi produce un numero la possibilità di aggiustarlo. Il proponente scrive il criterio
senza conoscere i risultati, quindi non può scriverlo su misura; l'esecutore non può cambiare il piano dopo aver visto
i dati, perché il piano è sigillato; il validatore non eredita il contesto né il codice dell'esecutore, quindi un errore
dell'uno non si ripete per forza nell'altro; il revisore guarda il lavoro finito con l'unico compito di trovarne i
difetti. L'idea somiglia a quella di una revisione indipendente, ma resta dentro un solo progetto, con i limiti detti
nel paragrafo che segue.

Il documento dei ruoli dichiara il proprio limite: alcune separazioni sono imposte dal codice (il sigillo, i campi
obbligatori del piano, la soglia di potenza, il conteggio esatto dei valori p, la maschera dei dati chiusi), altre solo
dal modo in cui si costruisce il contesto di ciascun agente e da un elenco di file che può leggere. Un ruolo che volesse
barare potrebbe farlo, ma lascerebbe tracce sul disco versionato. E ogni ricalcolo «indipendente» è indipendente dal
codice e dal contesto dell'esecutore, non dal progetto: il validatore è un altro agente dello stesso sistema, con gli
stessi dati e lo stesso autore.

### 7.3 Che cosa ha funzionato: errori trovati da un altro agente

Al 21/11/2026 l'elenco privato degli errori conta 81 voci numerate, più una voce 44-FI nata da due rami di lavoro
paralleli e una nota senza numero [N10]; le errata pubbliche, `errata/ERRATA.md` e
`errata/ERRATA.it.md`, le riportano tutte con la stessa numerazione. Dal 16/09 c'è anche un registro separato degli errori degli agenti, unito all'elenco il 21/11: copre tre
giorni (16-18/09) e un'organizzazione dei ruoli precedente a quella della sezione 7.1; in 55 delle sue 65 righe chi ha
trovato l'errore è l'agente di validazione, in 26 il ruolo che l'ha commesso non è nominato e in 2 l'errore è del
validatore stesso [N134]. Nell'elenco privato le voci numerate non
hanno un campo «trovato da», e per le voci 40, 41 e 44 qui sotto l'elenco non dice chi le abbia trovate. Alcuni esempi,
citati per numero di voce.

- **Voce 41, un'ipotesi nulla diversa da quella sigillata.** Nella mappa dei margini del 16/10 il codice confrontava il
  verso con 1 000 versi casuali sugli stessi segnali, mentre il piano chiedeva ingressi casuali alla stessa ora e nello
  stesso terzile di volatilità [N62]. La differenza è sostanziale: i versi casuali controllano solo che si batta una
  moneta, gli ingressi casuali anche che si batta la deriva del mercato. Il rifacimento con l'ipotesi giusta non ha
  trovato nessuna cella che passasse il criterio: 0 su 78 [N119].
- **Voce 40, una soglia di pareggio sull'ampiezza sbagliata.** Il pareggio si calcolava sulla larghezza della barriera
  mentre agli orizzonti brevi il movimento realizzato mediano era molto più piccolo (valori omessi, come nella voce 40
  delle errata: insieme alle soglie darebbero il costo calcolato sulle quote del fornitore) [N63]: agli orizzonti brevi la
  soglia era sottostimata e il netto sovrastimato. Da qui una regola permanente: il pareggio si misura sull'ampiezza
  realizzata.
- **Voce 44, un indicatore rotto.** La funzione che trova i punti di svolta a zigzag aveva le condizioni di alternanza
  scambiate. Il difetto è stato scoperto il 17/10, quando 42 celle già eseguite del registro avevano usato lo zigzag
  rotto; in più, le quattro colonne dell'audit degli indicatori che lo usavano sono state dichiarate «non provate, non
  smentite» [N120] [N135]. Nessun verdetto è cambiato, perché nessuna di quelle celle passava; ma la famiglia dei punti
  di svolta è rimasta non provata, non smentita.
- **Voce 63, un canarino cambiato dall'esecutore.** Nello stadio 6 il canarino 8 chiedeva un effetto irraggiungibile nel
  mondo simulato; l'esecutore lo ha cambiato da sé e ha scelto l'anno di prova. Il validatore l'ha rigiocato per ogni
  anno: con i semi ufficiali era verde solo con il 2019 e il 2021, quindi il verde ufficiale era un esito scelto [N59].
  L'esito non cambiava, perché tutte le 32 celle cadevano prima; ne è nata la regola che ogni modifica a un canarino
  passa da un emendamento sigillato.
- **Voce 66, la stessa regola violata il giorno dopo.** Nella prova «dal quando al sistema» l'esecutore ha cambiato la
  forma della tolleranza di un canarino senza emendamento; con la tolleranza sigillata un controllo su 40 era rosso
  [N61]. Il validatore ha riottenuto al bit, con codice proprio, tutti i numeri che decidevano. Da qui il blocco tecnico
  della sezione 6.3.
- **Voce 64, un test sigillato che non copriva la funzione sbagliata.** In una prova del ritorno sullo stadio 5 i
  rendimenti a cinque minuti erano calcolati come logaritmo di un rapporto fra valori già logaritmici. Nessun canarino lo
  vedeva, perché i canarini generavano i rendimenti direttamente. L'ha trovato il ricalcolo del validatore; l'effetto
  numerico era minimo (un indice da −0,3477 a −0,3478) ma la misura pubblicata è stata dichiarata non valida [N60].
- **Parti C e D degli «ultimi dubbi», 19/11.** Il validatore della prova sul tasso di finanziamento delle cripto ha
  rifatto il conto variante per variante con differenze sotto 10⁻¹⁴ e ha trovato valori sbagliati del peggior giorno e
  del peggior mese di Solana nella storia completa, dovuti a cinque giorni del 2022 senza dati del perpetuo [N65]. Quello
  della prova sul flusso degli ordini ha rifatto tutto dai dati grezzi, 1 010 410 994 righe di scambi, con 165 confronti
  su 165 dentro la tolleranza [N64].

### 7.4 Che cosa non ha funzionato

Altri errori mostrano i limiti del sistema, e in particolare che la procedura non si fa rispettare da sola.

- **Voci 54 e 55, documenti troncati.** Una modifica automatica del supervisore ha tagliato la coda del piano e cancellato
  il registro delle decisioni dell'autore; le decisioni successive, «inserite» accanto a una riga che non c'era più, sono
  andate perse senza errore. Pochi giorni dopo l'agente-archivio, per aggiungere una voce, ha riscritto per intero
  l'elenco degli errori, che è passato da 861 a 251 righe perdendo le voci dalla 10 alla 50; l'ha notato il proponente
  dello stadio successivo [N56]. Regola nata da qui: i documenti lunghi si allungano solo in coda, con un controllo che
  il testo di prima resti identico.
- **Voce 58, un blocco del registro scritto male.** L'agente-archivio ha scritto il blocco di registro di uno stadio con
  dieci difformità dal piano (righe scelte a caso, un netto al posto di un altro, campi vuoti); corretto con 91 righe
  nuove e le altre 5 261 identiche al bit [N57].
- **Voce 61, un salvataggio durante una corsa.** Il supervisore ha salvato una riga del piano mentre girava una
  rigenerazione ufficiale: due mercati sono finiti su un commit e uno su un altro, e la corsa si è fermata. Costo: circa
  tre ore e un quarto di macchina [N58].
- **Voce 70, scelte di metodo dopo i conteggi.** Nella campagna sugli orizzonti lunghi il supervisore ha fatto partire la
  ricerca prima dell'inventario richiesto e ha preso scelte del cancello dopo aver visto i conteggi; le hanno trovate il
  validatore e il revisore, e le scelte sono rimaste solo come lettura descrittiva.
- **Voce 48, emendamenti dopo l'apertura dei dati.** Nello stadio 3 l'unità dell'etichetta del quando è stata ridefinita
  dopo l'apertura dei dati e dopo aver visto i canarini, mentre il piano ammetteva emendamenti solo prima. La
  conseguenza è un limite che resta: il «quando» è stato confermato come riordino sugli stessi anni, non su dati nuovi
  (sezione 8.2); la prova d'esame del 24/11 lo ha poi misurato su dati nuovi, con l'etichetta ridefinita (sezione 8.9).
- **Voci 72-75, falsi positivi e rettifiche.** Il controllo automatico dei costi ha segnalato come costi scritti a mano sei
  tabelle che erano anni di storia e conteggi [N121]; invece di aggiungere eccezioni, l'autore ha deciso che il codice
  le leggesse da file. Nella stessa giornata un'impronta sbagliata è stata passata al validatore, che l'ha trovata.

Secondo i documenti del progetto, nessuno degli errori delle sezioni 7.3 e 7.4 ha cambiato la conclusione di una prova.
Alcuni hanno però cambiato lo stato di una misura o il suo valore: per la voce 64 la misura pubblicata del quando
applicato al sistema lento è stata dichiarata non valida [N60], per la voce 70 alcune scelte sono rimaste solo come lettura descrittiva, per la voce 48 la
conferma del «quando» vale solo come riordino sugli stessi anni. E quasi tutti gli errori sono stati trovati dopo, da
un altro ruolo, e non impediti prima: la separazione dei ruoli ha funzionato come rete di sicurezza più che come
prevenzione.

### 7.5 Modelli e consumo

I ruoli hanno girato su modelli diversi: i ruoli di progettazione e di controllo su modelli di fascia alta, l'esecuzione
su un modello intermedio, e per i sigilli, i verdetti finali e le revisioni il modello più capace disponibile; quando
quel modello non era disponibile per esaurimento dei crediti, il compito è stato rilanciato su un modello di ripiego e il
ripiego è stato scritto nel rapporto (così anche nella prova d'esame del 24/11, tutta su Opus 5.5: sezione 8.9). La
colonna del modello nel registro è riempita solo dal 21/10 in poi, per 3 441 righe [N112]: per le prove precedenti nessuna fonte lo registra. A titolo d'esempio, l'ultima campagna con prove di
strategia, del 19/11, ha consumato circa 6,33 milioni di token dei sottoagenti [N66]. Il tempo di lavoro e la spesa in
denaro (dati, abbonamenti, uso dei modelli) non sono contabilizzati nel loro insieme: alcuni riassunti delle campagne
riportano singoli acquisti di dati o tetti di spesa, ma non esiste un totale; il consumo in token è registrato solo per
alcune campagne.

---

## 8. Risultati

### 8.1 La mappa di copertura

La tabella riassume, per capitolo, tutto ciò che è stato provato. Le prove sono contate come righe del registro dove ci
sono, altrimenti come scritte nei rapporti; «motivo» dice perché la risposta è no; «potenza» dice dove la potenza era
sufficiente, insufficiente o non scritta nella mappa di copertura del progetto; l'ultima colonna dice che cosa, dentro
quella domanda, non è stato provato.

| capitolo | domanda | che cosa è stato provato | prove | esito | motivo | potenza | che cosa NON è stato provato |
|---|---|---|---|---|---|---|---|
| **A · Reti neurali** (agosto-settembre, poi 14/10) [N70] | una rete LSTM su barre di un minuto prevede quando e da che parte? | catena LSTM con filtri e uscita ad alberi su oro e bitcoin; rivalidazione di 14 tecniche; istanti della rete contro istanti di un modello ad alberi | 27 righe per la catena (solo 29-31/08) e 36 per la rivalidazione; 342 nel confronto | guadagni pubblicati prima ritirati; 0 confermate su 14; lordo nullo | verso leggermente sotto il caso [N143]; l'«energia» prevista è la volatilità nota | non scritta nella mappa | reti su altri dati (libro degli ordini, scambi) |
| **B · Modelli ad alberi sul verso dentro la giornata** (settembre-ottobre) [N71] | un GBM prevede il verso a 1-480 minuti abbastanza da pagare i costi? | barre di 1-5 minuti; verso nei momenti di un rilevatore; dieci bersagli; mappa di pareggio; nove famiglie di indicatori; diagnosi col contratto grande; gara di 168 bersagli | 192, 201, 443, 57, 312 righe e altre | 0 su 192, 0 su 200, 8 su 8 smentite, 0 su 168 ammessi | verso giusto 49-52 % contro il 51-59 % richiesto; lordo sotto i costi anche al costo più basso; nella gara dei bersagli il netto positivo lo danno anche etichette mescolate a caso [N144] | insufficiente nella mappa di pareggio da 240 minuti in su; per il resto non scritta nella mappa | modelli su informazione diversa da barre e quote |
| **C · Il «quando» e la pipeline a stadi** (ottobre-novembre) [N72] | sapere quando arriva un movimento grande, e poi il verso, dà un sistema? | rilevatore; stadi 3-6; ritorno sullo stadio 5; dal quando al sistema a 60-240 minuti e alla chiusura; sistema completo su MNQ; il quando sull'esame 2024-2025 (24/11) | 25, 484, 12, 526, 42, 6, 1 084, 227, 9 righe | quando misurato (AUC 0,84-0,86 sul 2019-2023), quasi tutto orologio e volatilità; selezione smentita, 0 su 32; nessun candidato; MNQ −28 029 dollari; sull'esame il quando regge su Nasdaq e S&P 500 ma batte la regola orario più volatilità di meno del margine utile (esito negativo) | il quando è orologio e volatilità; il verso, dove c'è, rende meno del costo | sufficiente per quattro no: indicatori nel quando, selezione, VIX, verso RVF e V su MES [N132]; insufficiente per 354 righe di verso su 372 della prova del 12/11 e per il sistema su MNQ (8 %) | stadi 7-10 (entrata e uscita, dimensione, adattività, giudizio); esame 2024-2025 per verso, ampiezza e sistema (il quando sull'esame: sezione 8.9) |
| **D · Regole classiche** (settembre-ottobre) [N73] | rotture, momentum, tendenza, stagionalità, ritorno alla media e simili pagano i costi? | tredici famiglie di regole su più future e cripto; fabbrica di regole dentro la giornata; regole giornaliere; deriva notturna; 70 regole lungo/corto | 1 139, 30, 14, 11, 194 righe | 0 confermate; la deriva notturna passa l'esplorazione in 3 varianti su 11 (errata 99); le altre finaliste non confermate | dove il lordo è positivo, il costo lo supera o il criterio statistico non passa (sezione 5b); la deriva notturna su SPY e QQQ ha il lordo sopra il costo ma non è mai stata confermata [N138] | insufficiente in 842 celle su 1 115 delle tredici famiglie (errata 95) [N109]; per il resto non scritta nella mappa | varianti con costi da istituto; Candle Range Theory e altre regole su figure di prezzo; false rotture (provate in dicembre, appendice K) (sezione 10.8) |
| **E · Più mercati, tendenza, capitale** (settembre-novembre) [N74] | un paniere di mercati o un orizzonte più lungo cambia la risposta? | panieri di micro; tendenza su 13-49 mercati; mappa dei margini su 7 future; ribilanciamento degli indici di materie prime; orizzonti lunghi; famiglie di materie prime; dimensione delle posizioni del sistema lento | 11, 7, 27, 577, 2, 27 righe; 0 eseguite negli orizzonti lunghi | nessun mercato selezionabile; tendenza non distinguibile dal restare lunghi; cancello del capitale non passato | NQ a 240 minuti: netto +3,4 punti base, p 0,06, che con altri metodi scende (sezione 8.7) | insufficiente: NQ a 240 minuti (servirebbero circa 18 anni di segnali), tendenza su micro (15-17 % [N96]), orizzonti lunghi (247 celle su 292 sotto il 60 %), materie prime (al più 36 % [N97]) | tendenza su 20-30 mercati (non operabile col capitale) |
| **F · Alta frequenza e quote** (settembre-novembre) [N75] | a 1-240 minuti, o sul singolo scambio, c'è un verso? | reti convolutive, alberi, figure di prezzo; modello sul singolo scambio dell'oro; sbilanciamento delle quantità al primo livello delle quote; ordini limite | 96, 3, 1, 24 righe | 0 su 96; il primo livello delle quote al livello del caso: 50,11 % contro un pareggio del 52,9 % sul movimento realizzato nei momenti del quando (il decimo più mosso), p 1,000 [C244] [N142] (la fonte scrive anche 50,86 % e p 0,985, sulla larghezza della barriera, la forma superata dopo l'errata 40) | verso giusto 48,5-52,5 %; nelle 84 prove sulla barriera, che lì è l'etichetta stessa (forma ammessa dall'errata 40), contro 51,6-56,1 % richiesti; nelle 12 prove sulle quote l'etichetta è il segno e le soglie, dal 56,1 al 73,5 %, sono sull'ampiezza attesa, la forma superata [N142] | insufficiente per gli ordini limite; per il resto non scritta nella mappa | libro completo, scambi al millisecondo |
| **G · Flusso degli ordini** (ottobre-novembre) [N76] | gli scambi aggressivi sbilanciati anticipano il prezzo? | perpetui di Solana e Dogecoin su Binance; scambi grandi a 15 e 60 minuti; profondità entro ±1 % | 12 righe (0 esaminate); 3 celle il 19/11 | due celle non passano, una non esaminata | lordo −0,18 e +0,47 punti base contro circa 10 di costo | insufficiente: 9-28 % nei perpetui di ottobre, 48,5 % la cella a 60 minuti del 19/11 | flusso sui future del CME (sezione 8.4) |
| **H · Opzioni** (settembre-novembre) [N77] | comprare o vendere volatilità, o usare il quando con le opzioni, paga? | opzioni sull'oro; premio di volatilità sugli indici Cboe; opzioni XSP e VIX; opzioni in scadenza in giornata nei momenti del quando | 12, 3, 21, 146 righe | premio di volatilità presente ma non un vantaggio; «chiuso, senza margine» | movimento realizzato 0,81 di quello prezzato contro un pareggio di 1,0155 | realizzata 27 % per il quando con le opzioni; per il resto non scritta nella mappa | prezzi veri delle opzioni (stimati dal VIX) |
| **I · Cripto, direzione** (settembre-ottobre) [N78] | modelli di direzione su bitcoin, ether e altre monete battono il restare lunghi? | GBM e regressione logistica giornalieri; esplorazione larga; bersagli pesati sui soldi; mappa dei margini con i costi di Binance | 210, 96, 366, 44, 128 righe | 0 su 42, 0 su 84, 0 su 84; 0 in conferma | non battono il restare sempre lunghi; verso a orizzonti brevi presente, e passa la correzione della campagna, ma lordo +0,34 contro circa 2-3 punti base di costo | non scritta nella mappa | dati delle catene di blocchi; future cripto da cliente professionale |
| **J · Carry e tasso di finanziamento** (ottobre-novembre) [N79] | incassare il tasso di finanziamento dei perpetui rende più del tasso senza rischio? | strategie su una borsa cripto (4/10); tasso usato al contrario; incasso del tasso su BTC, ETH, SOL con dodici varianti (19/11) | 6, 2, 12 righe | 12 varianti su 12 non passano il criterio di conto; non è una smentita statistica | due varianti sopra il T-bill in due anni ma non dopo aver tolto un trimestre; la prova del 19/11 è una replica allargata di quella del 4/10, con 20 mesi su 24 in comune, non un secondo no indipendente [N131] | insufficiente a leva 1× (al più 0,3 %); a leva 3× 86 % solo con il tasso più favorevole, 11 % con un tasso vicino a quello osservato [N131] | altre borse, ribilanciamento meno frequente, ordini in attesa |
| **K · Il sistema lento** (settembre-ottobre) [N80] | una posizione lunga col rischio regolato soddisfa un criterio d'investimento? | volatilità bersaglio del 10 % annuo con ribilancio mensile su ES e oro; portafoglio di ETF a volatilità gestita | 3, 17 righe | ES passa, oro al limite, bitcoin ritirato; il portafoglio di ETF non batte il 60/40 fisso in modo significativo | è esposizione al mercato, non un vantaggio (sezione 8.3) | non calcolata: criterio senza ipotesi nulla | — |
| **L · Informazioni diverse dal prezzo** (19-20/11) [N81] | posizioni CFTC, giorni degli annunci, aste, curva dei future prevedono? | 1 087 righe già nel registro rilette per classe; 127 coppie fonte-mercato mappate; potenza di dieci prove con un metro sigillato | 1 087 rilette; 10 dichiarate, 0 partite | nessuna prova al 60 % di potenza | l'esito dipende dalla riduzione dell'effetto pubblicato al 42 % | insufficiente: nessuna prova al 60 %; la più alta, una composita, 19,6 % | 71 coppie senza stima; il passo con i prezzi |
| **M · Estensione: volumi degli scambi** (26/11) [N195] [N198] | lo squilibrio degli scambi aggressivi aggiunge verso su MNQ a 5-60 minuti, abbastanza da pagare i costi? | solo potenza, prima di comprare gli scambi: 12 celle nella fase A, 8 domande nella fase B | 8 righe, 0 eseguite | chiusa per potenza; V-5 per il budget dei dati | l'effetto ai minuti è piccolo; a 5 minuti la domanda sul verso arriva al 62 %, ma pagare i costi ha potenza 0 e i dati costano 30-60 volte il budget | insufficiente: 62 % solo per il verso di V-5 (chiusa dall'autore senza acquisto), le altre al più 2,3 % | gli scambi stessi; MES; i volumi sul periodo d'esame |
| **M · Estensione: giorni-mesi** (26/11) [N196] [N198] | c'è un verso a giorni-mesi su storie lunghe che batte il restare lunghi? | solo potenza: tendenza, rotazione di settori e paesi, ADX e DMI sui dati French dal 1926 e su indici lunghi | 7 righe, 0 eseguite | chiusa per potenza; ADX, DMI e flussi ETF non calcolabili | 12 settori con correlazione 0,83: un secolo vale 1,2-1,4 mercati indipendenti; effetto ridotto al 42 % | insufficiente: G1 1,2 % (38,5 % senza decadimento), le altre al più 1,3 % | ADX e DMI con massimi e minimi (nessuna fonte gratuita); ETF dagli anni '90 |
| **M · Estensione: passaggio di copertura** (26/11) [N197] | quali linee restano senza prova, e se ne potrebbe fare una? | 35 linee riviste: stato, motivo, che cosa serve, costo | 0 | nessuna linea al 60 % di potenza; nessuna prova proposta | dati a pagamento, o potenza troppo bassa alla soglia cumulata | insufficiente: la più vicina, i flussi settimanali degli ETF, circa 38 % solo nel caso più ottimista, e non causale | le 35 linee del passaggio |
| **M · Estensione: contratti interi e capitale** (26/11) [N200] [N201] [N202] | con capitale fino a 250 000 franchi e contratti interi, una regola già misurata paga? | costi e capitale per contratto; scenario su 1 424 lordi registrati; potenza di 3 candidate | 3 righe, 0 eseguite (lo scenario non è una prova) | 313 righe su 1 349 con netto positivo nel punto, nessuna aveva passato il proprio criterio; 3 candidate non esaminabili; clausola di chiusura scattata | il contratto intero risparmia una frazione di punto base sugli indici; gli effetti delle candidate sono 2,8-5,6 volte sotto quello che serve per il 60 % | insufficiente: 0,07-2,1 % | il periodo d'esame 2024-2025 (blocco 4 non partito) |
| **M · Chiusura totale: broker** (27/11) [N207] [N208] | con il broker più economico che pubblica il suo listino (accesso svizzero non verificato), qualche regola già misurata diventa profittevole? | tabella dei costi dei broker (documentazione); ricalcolo-scenario con commissione zero su 1 349 lordi registrati; potenza di 12 candidate | 12 righe, 0 eseguite (il ricalcolo non è una prova) | con il broker più economico non cambia niente: 36 righe cambiano segno (al massimo +0,6 punti base), nessuna aveva passato il proprio criterio; 12 candidate non esaminabili | le tasse di borsa e lo spread sono uguali per tutti e la commissione vale circa un decimo di punto base | insufficiente: 0,002-0,012 % | le cripto (accesso svizzero non verificato, spread non pubblicato); i broker USA con paese non verificato |
| **M · Chiusura totale: opzioni** (27/11) [N209] | uno straddle comprato solo agli allarmi del «quando» paga dopo i costi reali? la vendita di volatilità resta positiva con prezzi veri? | solo potenza prima di comprare: O1 e O2 su tre mercati; preventivi delle fonti | 6 righe, 0 eseguite | non si compra (0 euro); O1 e O2 non esaminabili | servirebbero circa 20 000 sessioni d'allarme per mercato contro 414-917 | insufficiente: O1 0,02-0,09 %, O2 sotto 0,01 % | la vendita di volatilità al netto dei costi delle code (voci non nel file dei costi) |
| **M · Chiusura totale: copertura** (27/11) [N210] [N211] [N212] | ogni linea dello studio ha uno stato? | 112 linee con stato, motivo e fonte; potenza delle quattro domande mai provate (uscite, filtro, esposizione, combinazione) | 20 righe, 0 eseguite | 54 provate, 40 non esaminabili, 18 fuori portata, 0 senza stato; clausola scattata | effetti di letteratura sotto il costo, o potenza sotto il 60 % | insufficiente: nessuna al 60 % col metro (il filtro sulla sicurezza, 59,96 % senza decadimento) | le 18 linee fuori portata (appendice H) |
| **Z · Mai eseguite** [N82] | — | celle dichiarate nei piani e mai eseguite | 340 righe (fino alla versione 2.2.0 era scritto 283 senza data più 1 sigillata e mai lanciata: errata 96) | contano nell'N con p = 1 | dati non in casa o nessun mercato selezionato | — | — |

Le righe sono riprese, in forma abbreviata, dalla mappa di copertura del progetto e dalla sua aggiunta del 20/11; le
quattro righe «M» dell'estensione sono aggiunte nella versione 1.3.0 (sezione 8.10) e le tre della chiusura totale nella 2.0.0 (sezione 8.12). In
alcuni punti le fonti non concordano sul conteggio (per esempio la prova «dal quando al sistema» dichiara 506 prove, il
registro ne ha 503 con un p su 1 072 righe, il verdetto parla di 494 righe con un p nei blocchi decisivi) [N4]; il
rapporto riporta il numero del registro dove c'è e segnala la differenza nel file di accompagnamento.

### 8.2 Il quando

Il principale risultato positivo del progetto è modesto. Il modello del quando dello stadio 4 prevede se
nei 30 minuti successivi arriverà un movimento di almeno 0,75 volte l'ampiezza tipica, senza dire da che parte. La sua
AUC è 0,864 sul Nasdaq, 0,853 sull'S&P 500 e 0,839 sull'oro, come media di cinque anni di prova dal 2019 al 2023
[N14] [N187]: è il valore del modello con le due colonne dei mercati compagni rese causali (errata 83), uguale al terzo
decimale a quello del modello congelato alla chiusura dello stadio. Nel 10 % dei momenti in cui il modello congelato è
più sicuro il movimento grande arriva 91-97 volte su 100, contro il 42 % in media [N83]; questa misura, e quella degli
indicatori più sotto [N84], sono del modello congelato e non sono state rifatte con le colonne causali. Sul periodo d'esame 2024-2025, provato una volta dopo la chiusura, l'AUC è 0,886 sul Nasdaq, 0,895 sull'S&P 500
e 0,815 sull'oro (sezione 8.9) [N178].

Quattro limiti ne riducono il valore.

- **È quasi tutto orologio e volatilità.** Le colonne che contano sono la volatilità tipica di quell'ora, la volatilità
  degli ultimi 30 e 120 minuti e i minuti dall'apertura e alla chiusura. Gli indicatori tecnici aggiungono da +0,001 a
  +0,0025 di AUC: reale, ma piccolo, e sotto la soglia di +0,015 scritta prima, quindi lo stadio 4 sugli indicatori è
  smentito [N84].
- **Il riferimento ingenuo è arrivato solo alla fine.** Fino alla chiusura nessun documento del progetto misurava l'AUC
  di un modello di sola ora del giorno; l'unica misura diceva che, sul movimento dei momenti scelti, il modello aggiunge
  il 5-13 % oltre l'ora [N85] [N147]. Nelle opzioni in scadenza in giornata il quando non batte «ora del giorno più
  volatilità dei 5 giorni»: +0,06 % sull'S&P 500 (intervallo da −4,2 a +4,9, p 0,49), −2,4 % sul Nasdaq, −0,2 %
  sull'oro [N147]. La prova d'esame del 24/11 ha misurato due riferimenti semplici sul 2024-2025: il modello batte la
  sola tabella d'orario di 0,025-0,046 di AUC (H3 confermata solo sul Nasdaq; sugli altri due potenza sotto il 60 %), ma la regola orario più volatilità solo di +0,0029 sul Nasdaq e +0,0046
  sull'S&P 500, sotto il vantaggio utile di 0,01, e di +0,0135 sull'oro (sezione 8.9) [N179].
- **Il verso c'è, ma non paga il costo.** Lo stadio 5 ha confermato come scoperta, sugli stessi anni 2019-2023, un verso
  a 30 minuti in 3 celle su 7 (Nasdaq e oro), con AUC fra 0,53 e 0,56 e circa 1,3-2,1 punti in più di versi giusti sui
  movimenti grandi rispetto al verso più frequente [N130]. A 30 minuti, nei momenti più mossi, il pareggio chiede il 52,1 % di versi giusti sul
  Nasdaq e il 53,8 % sull'S&P 500 [C98] [C113]; sull'oro a 15 minuti, sui segnali del decile alto del rilevatore, il 57-60 %, contro un verso misurato nei momenti
  del quando intorno al 51 % [N86]. In ampiezza, sul Nasdaq il verso scelto dallo stadio 5 rende 0,015 unità di
  ampiezza per operazione (intervallo al 95 % da −0,12 a +0,15, non distinguibile da zero) contro
  un costo di circa 0,26 unità [N49]. La selezione delle operazioni dello stadio 6 non ha trovato nessuna cella
  ammissibile su 32 [N116]. Gli stadi 5 e 6, come la prova «dal quando al sistema» e il sistema completo su MNQ
  (sezione 8.6), sono stati calcolati col modello congelato e le sue 59 colonne, due delle quali hanno il difetto
  dell'errata 83: su questi risultati a valle l'effetto della correzione non è misurato (è stato misurato solo sul
  modello del «quanto» M59, errata 83 e 85). Usato senza verso, con le opzioni in scadenza in giornata, il movimento realizzato vale 0,81
  (intervallo da 0,76 a 0,86) di quello stimato nel prezzo, contro un pareggio di 1,0155, con potenza realizzata del 27 %:
  la dicitura sigillata è «chiuso, senza margine», cioè nessun margine dimostrato con i dati gratuiti, non margine
  escluso [N87].
- **Provato su dati nuovi solo dopo la chiusura.** L'unità della sua etichetta è stata ridefinita dopo l'apertura dei
  dati (sezione 7.4), e la rimisura l'ha confermata solo come riordino sugli stessi anni. La prova su dati nuovi è venuta
  il 24/11, sull'esame 2024-2025, con l'etichetta ridefinita: il modello regge (H1 confermata su Nasdaq e S&P 500,
  INCONCLUSIVE sull'oro), ma l'esito è negativo perché su Nasdaq e S&P 500 non batte di un margine utile la regola orario più
  volatilità (sezione 8.9) [N179] [N182].
- **Letteratura non letta.** La letteratura sulla periodicità e sulla persistenza della volatilità nel giorno, che dice
  quanto di questo risultato fosse già noto, non è stata letta: è elencata come lacuna nota in
  [`RIFERIMENTI_VERIFICATI.md`](RIFERIMENTI_VERIFICATI.md), «Lacune note, non lette».

### 8.3 Il sistema lento certificato

La sola regola che il progetto ha certificato è un sistema lento chiamato «lungo per sottostante»: stare lunghi su un
future, con la posizione scalata perché la volatilità attesa sia il 10 % l'anno, ribilanciando a fine mese. Il criterio,
dichiarato dall'autore, era netto dopo i costi sopra zero e almeno metà dei mesi positivi. I numeri certificati stanno in
un solo file, ricertificato con i costi ufficiali il 09/10, sulla finestra dal 2010-06-08 al 2026-05-29, 192 mesi [N89].

| | netto cumulato | mesi positivi | Sharpe | restare sempre lunghi, esposizione 1: netto · mesi positivi · Sharpe |
|---|---|---|---|---|
| S&P 500 (ES, negoziato come MES) | +246,8 % | 66,7 % | 0,70 | +598,8 % · 66,7 % · 0,79 |
| oro (GC, negoziato come MGC) | +108,2 % | 50,0 % | 0,45 | +150,2 % · 52,1 % · 0,42 |

Fonti: [N5] [N6] [N88].

I limiti vanno letti insieme ai numeri.

- **Non è un vantaggio sul mercato.** Non c'è previsione né scelta dei tempi: si incassa, e si subisce, l'andamento del
  mercato con la taglia regolata sul rischio. «Certificato» vuol dire regola scritta, numeri riproducibili e criterio
  rispettato. Il criterio non chiedeva di battere il restare sempre lunghi, e infatti il sistema rende meno: +246,8 %
  contro +598,8 % sull'S&P 500 e +108,2 % contro +150,2 % sull'oro. I due netti sono però a rischio diverso: il sistema
  scala la posizione a una volatilità del 10 % l'anno, il restare sempre lunghi ha esposizione 1. A parità di rischio il
  confronto è lo Sharpe: 0,70 contro 0,79 sull'S&P 500 e 0,45 contro 0,42 sull'oro, senza un intervallo né una prova
  statistica sulla differenza [N88].
- **È fuori dal metodo.** La regola è stata certificata il 13/09 con un criterio dichiarato dall'autore, senza piano
  sigillato, ipotesi nulla, potenza né verdetto del validatore: la certificazione è una decisione dell'autore, non un
  esito del metodo delle sezioni 6.2-6.8 [N140].
- **L'oro tocca il criterio, non lo supera.** I mesi positivi sono esattamente il 50,0 %: il file di configurazione dice
  che il criterio «≥ 50 %» è toccato, non superato con margine, e che non si presenta come «passa» [N5].
- **Il bitcoin è ritirato.** Con la tariffa ufficiale del micro bitcoin i mesi positivi scendono dal 52,5 % al 48,2 %, e
  quel contratto non è negoziabile da un cliente al dettaglio di IB UK [N90].
- **Non è una prova su dati nuovi.** Regola e parametri sono stati congelati prima dell'unica lettura del periodo tenuto
  da parte, ma i numeri certificati sono sulla stessa storia su cui la regola è stata scritta, senza ipotesi nulla né
  calcolo di potenza. Il periodo tenuto da parte (70 giorni, dal 2026-06-01 al 2026-09-04) dava +0,7 % sull'S&P 500 e
  −1,0 % sull'oro: non conferma e non smentisce [N92].
- **Con il capitale del progetto non è eseguibile come certificato.** Con contratti interi e 10 000 dollari la regola
  resta in posizione il 52 % dei giorni sull'S&P 500 e il 43 % sull'oro, e i mesi positivi scendono al 36 % e al 25 %
  [N91]. Il sistema non è operativo con soldi veri: la configurazione lo dichiara non distribuibile e il collegamento a un
  conto vero non esiste [N93].

### 8.4 Le cose non provate

La mappa dice anche dove il lavoro non è arrivato. Le voci principali:

- **Il flusso degli ordini sui future del CME.** Il libro degli ordini completo e gli scambi al millisecondo su MNQ, MES e
  MGC non sono mai stati comprati né misurati alla scala della letteratura. Un pilota sul micro Nasdaq (ottobre 2023, 17
  giorni, regressione logistica su barre con e senza flusso) è stato scritto come bozza e mai sigillato: la potenza
  calcolata prima dei dati dava una probabilità di «sì» dello 0 % a ogni orizzonte, con un N cumulato di 1 351 e una
  soglia di 3,70·10⁻⁵ [N94]. L'N del pilota è il conto del suo piano: 1 336 righe già nel perimetro del Nasdaq, contate
  con due righe a più strumenti che il perimetro esatto esclude, più le 15 che il pilota avrebbe aggiunto; il pilota non è
  partito e non ha aggiunto righe, e il perimetro alla chiusura del 22/11, 1 335, comprendeva una riga entrata dopo
  (il perimetro del 24/11, 1 338, comprende anche le tre righe della prova d'esame; con le righe del 25-26/11 è 1 351) [N94] [N8]. Una prova del flusso come verso dentro il ritorno sullo stadio 5 non è stata eseguita, con
  potenza del 54,8 % e del 6,4 % [N95]. A quella scala conterebbero anche la vicinanza fisica ai server della borsa e le
  tariffe da membro, fuori dalla portata di un privato.
- **La tendenza su 20-30 mercati.** Con 15 000 franchi entrano 3 contratti in 2 classi di attività, e la potenza è del
  15-17 % contro il 60 % richiesto [N96]: il cancello del capitale si è chiuso prima di leggere un solo rendimento.
- **Le famiglie di materie prime.** Le 15 materie prime insieme valgono circa 2,7 scommesse indipendenti a 5 giorni; il
  limite inferiore che decide è 2,56 contro una soglia di 3,63, quindi la fase con i modelli non è partita; il singolo
  mercato su storia lunga ha potenza al più del 36 % [N97].
- **Gli orizzonti lunghi.** Su 448 celle censite, 292 erano nuove o da rifare; 247 di queste non arrivavano al 60 % di
  potenza nemmeno contro uno Sharpe minimo di 0,5, e fra le altre il capitale toglieva l'argento e i costi i titoli di
  Stato [N98].
- **Le informazioni diverse dal prezzo.** Delle 127 coppie fonte-mercato mappate, 71 non hanno nessuna stima (59 senza
  un numero utilizzabile nei lavori letti, 12 con il lavoro non letto); delle dieci prove che concorrevano nessuna arriva
  al 60 % con il metro sigillato [N11]. Senza la riduzione dell'effetto al 42 %, la prova composita sarebbe stata fra il
  59,3 % e il 72,9 %, a cavallo della soglia [N11]: cambiare il metro dopo aver visto la tabella vorrebbe dire sceglierlo
  sui risultati, e non è stato fatto.
- **Il primo livello del libro sulle cripto e la cella a 60 minuti del flusso sulle cripto**, non esaminata per potenza
  del 48,5 % [N99].
- **Gli agenti che operano sulle notizie.** Un modello linguistico ha già «letto» il seguito delle notizie del passato: una
  prova sul passato misurerebbe la sua memoria, non la sua capacità di previsione. Servirebbe una prova in avanti, che è
  stata solo proposta.
- **Le strategie del catalogo della letteratura.** Delle 17 famiglie del catalogo del 06/10 mai provate ma provabili,
  16 sono state escluse da un filtro senza prova (effetto non confrontabile o negativo, capitale, prodotti, fuori
  perimetro); l'unica rimasta, l'anticipo del ribilanciamento
  degli indici di materie prime, è stata provata (capitolo E) [N165].
- **Lo sbilanciamento delle quote con il quando della pipeline a stadi, e lo spread da solo come regola di verso.** Mai
  provati: lo sbilanciamento è stato provato solo con il rilevatore del 14/10, lo spread solo come ingresso di un modello;
  lo sbilanciamento medio degli ultimi 15 minuti sul Nasdaq non è mai stato eseguito, chiuso dalla regola di chiusura e
  non dai dati [N166].
- **I rischi che il conto dell'incasso del tasso non vede.** Fallimento o blocco della borsa, perdita di ancoraggio della
  moneta stabile, chiusura forzata della gamba in guadagno, accesso dalla Svizzera e fisco, cambio franco/dollaro, costi
  una tantum, regole della borsa che cambiano: nessuno entra nel conto [N167].
- **Gli stadi 7-10 della pipeline**, mai raggiunti, e l'**esame 2024-2025** per tutto ciò che non è il quando: verso,
  ampiezza, guadagno, costi e sistema sul periodo d'esame restano non provati. Il solo modello del quando è stato provato
  sull'esame il 24/11, dopo la chiusura della ricerca del 20/11 (sezione 8.9).
- **Le linee dell'estensione del 26/11**: gli scambi con il lato aggressivo su MNQ (mai comprati), il verso a
  giorni-mesi su un secolo di dati settoriali e le regole già misurate con i contratti interi sono stati esaminati solo
  per potenza, prima di ogni dato; nessuna prova è stata eseguita (sezione 8.10).

### 8.5 La regola di chiusura

Prima delle ultime prove l'autore aveva scritto, nell'istruzione data agli agenti, una clausola: se le tre prove finali (incasso del tasso di
finanziamento sulle cripto, flusso degli ordini sulle cripto, primo livello del libro sul micro Nasdaq) non fossero
passate o non fossero state esaminabili, la ricerca di un margine sarebbe stata chiusa del tutto, senza varianti di
moneta, soglia, orizzonte, mercato o borsa. La condizione si è verificata il 19/11 [N12] [N33]; un'ultima campagna sulle
informazioni diverse dal prezzo, con una clausola analoga, si è chiusa il 20/11 [N34]. Non era la prima chiusura: la
ricerca era già stata dichiarata chiusa il 05-06/10 e il 16/11, e poi riaperta [N25] [N118]. Questa volta la regola era
scritta prima dei dati. «Chiusa» resta una decisione presa con una regola, non la dimostrazione che un margine non
esista. Una terza clausola, sigillata prima dell'ultima campagna dell'estensione su capitale e contratti interi, è
scattata il 26/11 ed estende la chiusura a ogni capitale fino a 250 000 franchi (sezioni 8.10 e 8.11) [N199].

### 8.6 Il sistema completo su MNQ

L'ultima prova di strategia dentro la giornata è stata un sistema completo sul micro Nasdaq, provato una volta sola sugli
anni 2020-2023 [N136]. Tredici strategie lunghe e corte, in 124 configurazioni filtrate dal modello del quando, con
uscite a 60, 120 e 240 minuti e alla chiusura della sessione; ogni mese uno strato adattivo, guardando i dodici mesi
precedenti, sceglieva la configurazione migliore di ogni strategia e teneva al più le tre strategie con il netto
positivo, un micro ciascuna. Lo strato non aveva parametri liberi, ed è stato rifatto da capo in ognuna delle 49 999
repliche dell'ipotesi nulla [N3] [N136].

| grandezza | valore |
|---|---|
| netto 2020-2023, un micro per strategia attiva | −28 029 dollari |
| anni positivi | 1 su 4 |
| lordo medio per operazione | −1,29 bps |
| restare sempre lunghi sulle stesse operazioni | +3 675 dollari |
| netto medio nelle repliche dell'ipotesi nulla | −12 189 dollari (deviazione standard 18 186) |
| p del sistema | 0,81 |
| potenza contro l'effetto cercato | 8 % (54 % contro un effetto doppio) |

Fonti: [N3] [N136].

Il lordo è negativo prima dei costi, e il sistema fa peggio del restare sempre lunghi sulle stesse operazioni. La media
delle repliche nulle, −12 189 dollari, è quasi tutta costo: un sistema senza abilità, con le stesse regole di selezione,
perde in media i costi, e per passare il netto avrebbe dovuto superare circa 18 581 dollari [N136]. L'effetto cercato era
una strategia del paniere con un vantaggio d = 0,05 per operazione (media lorda divisa per la deviazione standard),
preso dalla letteratura sul momentum e sulle inversioni dentro la giornata; contro questo effetto la prova aveva una
potenza dell'8 %, ed è stata eseguita sotto la soglia del 60 % per ordine scritto dell'autore (sezione 10.2) [N3] [N136].
Il verdetto del validatore è INCONCLUSIVE: «non rilevato», non «assente». Il filtro era il modello del quando
congelato, con le due colonne non causali dell'errata 83; l'effetto della correzione su questo sistema non è misurato.

### 8.7 I casi più vicini a un sì

Nessuna prova ha dato un margine, ma alcune ci sono andate più vicino di quanto dica la sola conta dei no. Sono elencate
qui, ognuna con il motivo per cui non è un margine.

- **Il verso a 30 minuti dello stadio 5.** Confermato come scoperta in 3 celle su 7 sugli anni 2019-2023 [N130]; in
  ampiezza rende 0,015 unità per operazione contro un costo di circa 0,26 [N49], e non è mai stato provato su dati nuovi.
  È stato calcolato col modello del quando congelato (errata 83): l'effetto della correzione non è misurato.
- **La rottura giocata al contrario sul Nasdaq.** A 30 minuti, col contratto grande e lo spread al pavimento, il netto
  è +0,95 bps con il limite inferiore a +0,19; ma i semestri positivi sono 8 su 12 contro i 9 richiesti, il rapporto
  scrive che non batte il «sempre lungo», e il contratto grande chiede circa dieci volte il capitale del micro. La prova
  era una diagnosi esplorativa, sulla sola validazione [N137].
- **La deriva notturna su SPY e QQQ.** Lordo da 3,2 a 5,9 bps per notte contro un costo di circa 2 [C281] [C282], netto
  annuo da +1,2 % a +7,9 %; tre varianti passano tutti i criteri dell'esplorazione; il verdetto pubblicato fino alla
  versione 2.2.0, 0 su 11, era sbagliato [N138] (errata 99). Non sono mai state confermate, e contro il comprare e tenere a
  pari volatilità la differenza non si distingue da zero.
- **L'incasso del tasso di finanziamento su KuCoin.** Nella prova del 4/10 rendeva +3,61 % l'anno sopra il T-bill, con
  un intervallo da +0,46 a +7,52; non è stato contato perché la borsa del verdetto, fissata nel piano sigillato, era
  un'altra (Deribit, +0,03 %) [N139]. La replica del 19/11, su Binance, non passa (capitolo J).
- **Il miglior netto su MNQ nella gara dei bersagli.** +4,47 bps per operazione, ma etichette mescolate a caso davano
  +5,52: il netto non veniva dal modello [N144].
- **NQ a 240 minuti sulla storia intera.** Netto +3,4 bps, p 0,06, ma per confermarlo servirebbero circa 18 anni di
  segnali [N74]. Rimisurato con il metodo dell'oro il netto su tutte le righe è +3,51 bps (intervallo da −0,64 a +8,19)
  e il margine sull'accuratezza è di +2,1 punti su tutte le righe, +0,1 punti nella variante allenata solo sui momenti
  del rilevatore; con il sistema S1 il netto è −0,05 bps (intervallo da −4,0 a +3,8)
  [N141].
- **La rottura del range d'apertura su NQ e NG.** Il lordo più alto supera il costo, ma il criterio della prova non passa
  in nessuna cella (sezione 5b) [C192] [C247].
- **Il carry R3.4 su 49 future.** Il segno del carry a 90 giorni ha uno Sharpe netto di 0,82 (intervallo da 0,25 a 1,43)
  in esplorazione e di 0,81 (da 0,36 a 1,26) nella conferma A sul 1990-2009, un periodo mai letto, con p 0,001 contro
  entrambe le ipotesi nulle e tutti e cinque i criteri; nella conferma B sul 2022-2025, su 29 strumenti mai letti, scende
  a 0,14 (da −0,93 a 1,20) e fallisce tre criteri. Due riserve della fonte: la regola era stata bocciata sul quarto
  criterio in esplorazione ed è arrivata alla conferma per decisione dell'autore, e l'universo dei 49 future è stato
  scelto nel 2026, con un effetto di sopravvivenza che gonfia la prima conferma e non si può ricalcolare. Per le regole sigillate
  la linea è chiusa, e sotto i 100 000 dollari non è operabile [N159].
- **Le finaliste delle 70 regole lungo/corto.** In conferma non si distinguono dal caso: il p corretto di Holm è 0,0679
  per la migliore e 0,7153 per l'altra [N160].
- **I bersagli pesati sui soldi sulle cripto.** Netto positivo in esplorazione, 0 su 2 in conferma [N161].
- **Il tasso di finanziamento usato al contrario su bitcoin.** Sharpe 1,12 in esplorazione, 0,22 in conferma [N162].
- **La tendenza con fondi quotati dal 1993.** Regge solo sulla cripto, e fuori campione il suo valore scende da +3,2 a
  +0,45 [N163].
- **L'incasso del tasso nel 2020-2021.** Nella storia completa della prova del 19/11, a leva 1× il bitcoin rende +15,6 % e
  l'ether +19,3 % nel 2021, contro un tasso senza rischio dello 0,05 %; a leva 1× dal 2022 l'eccesso è vicino a zero o negativo. La
  parte prima del 2024 è solo descrittiva, senza criterio né p, e non è un risultato [N164].

Nessuno di questi casi è un margine confermato: dove la prova aveva un criterio di guadagno scritto prima, non l'ha
passato (salvo la deriva notturna, che ha passato l'esplorazione e non è mai stata confermata, errata 99), o (KuCoin) non era la cella che il piano faceva contare; il verso dello stadio 5 ha passato il suo, che chiedeva informazione e non soldi. Quasi tutti sono sugli stessi anni
guardati da tutte le prove, alcuni hanno avuto una conferma su una finestra tenuta chiusa (2023-09-28 → 2025-09-28 per
le campagne di ottobre, poi letta più volte; il 1990-2009 per il carry R3.4): nessuno l'ha passata con il criterio del
proprio piano, salvo la prima conferma del carry, fallita nella seconda [N160].

### 8.8 Il capitale che ogni famiglia chiede

La domanda era posta per un conto di 10-15 mila franchi [N35], come condizione fino al 17/11 e da allora riportato a parte; alla chiusura l'autore lo legge come esempio di conto realistico, non come tetto (sezione 3.1). L'appendice G riporta, per ognuna delle 64 righe della
mappa di copertura e delle famiglie aggiunte dopo, il capitale minimo per operare la famiglia, nell'ordine di grandezza
scritto nei documenti del progetto, e se è stato trovato un margine. In nessuna riga c'è un margine [N150]. La mappa
conta 58 righe, 57 linee di lavoro in 11 capitoli più quella delle celle mai eseguite; 52 righe distinte hanno almeno una
prova eseguita (53 contando anche la riga che ne ripete un'altra), e con le cinque delle informazioni non di prezzo, aggiunte il 20/11, le righe diventano 63 [N158]. Sono un
raggruppamento diverso dalle 47 famiglie della tabella dei lordi (sezione 1): lo stesso registro, diviso altrimenti.

Il capitale è misurato per la famiglia intera solo in 7 righe; in 18 c'è soltanto il capitale per tenere un contratto
dello strumento con la regola di dimensionamento del progetto, circa 6 mila franchi per un MES, 9 mila per un MGC e
11 mila per un MNQ, da 62 a 114 mila per i contratti grandi corrispondenti; in 2 c'è un'altra misura (nessun minimo per
contratto sulle cripto di Binance, il rischio di una singola operazione con le opzioni); in 34 non è scritto, in 2 lo
strumento non è negoziabile da un conto retail di IB UK e in una non è pertinente [N151]. Una sola linea si è fermata
per il capitale prima dei rendimenti: la tendenza su un portafoglio di micro, dove a 15 mila franchi entrano due classi
di mercati delle tre necessarie e la potenza resta al 15-17 % [N152]. Gli orizzonti lunghi si sono fermati per la
potenza; il capitale, a parte, dice che con 15 mila franchi nessun micro su oro, S&P 500, Nasdaq-100, petrolio e
argento si tiene a un orizzonte di giorni [N153]. Il sistema completo su MNQ ha avuto, con un micro per strategia, un
ribasso massimo di 29 137 dollari, più del conto stesso [N154]; per il sistema lento certificato, a 25 000 dollari
l'8,1 % dei mesi resta senza contratti di MES, a 50 000 nessuno [N155]. I capitali per un contratto usano la pagina dei
margini IBKR salvata il 16/10/2026; la pagina di IB UK letta il 22/11/2026 dà per alcuni contratti margini più bassi
(MNQ, GC) e per altri più alti (ZN, ZB, M6E), e la tabella non li ricalcola [N156].

### 8.9 Il «quando» sul periodo d'esame 2024-2025

**Aggiunta della versione 1.1 (24/11/2026).** Dopo la chiusura l'autore ha autorizzato una sola prova nuova: il modello
del quando dello stadio 4 (sezione 8.2) sul periodo d'esame tenuto chiuso, confrontato con due regole semplici. È una
prova di conferma, non di scoperta, e la ricerca di un margine resta chiusa: la prova non misura verso, guadagno, costi
né un sistema.

**La domanda.** Il modello, congelato com'era alla chiusura dello stadio 4, regge su righe che la pipeline non ha mai
letto, e fa meglio di una tabella d'orario e di una regola d'orario più volatilità? Le tre ipotesi, per ognuno dei tre
mercati: **H1**, l'AUC del modello sull'esame supera 0,80 (per il piano sigillato H1 risponde a «il modello non crolla
su dati nuovi», non a «il modello è bravo»: la soglia di 0,80 sta 0,04-0,06 sotto le medie delle pieghe); **H2**, il modello batte **R2**, una regressione logistica su
tre variabili (la frequenza storica dell'etichetta all'ora del giorno, la volatilità dei 30 minuti precedenti e
l'ampiezza degli ultimi 15 minuti); **H3**, il modello batte **R1**, la frequenza storica dell'etichetta per giorno della
settimana e minuto di sessione. R1 e R2 sono stimate sugli stessi anni d'addestramento del modello, 2017-2023; la delega
diceva «solo 2019-2023», e quella lettura alla lettera, misurata come informazione senza verdetto, dà vantaggi del
modello su R2 di +0,0026, +0,0047 e +0,0129, dalla stessa parte di 0,01 della misura principale [N191]. Il modello si
riallena una volta (alla fine due volte per la piega 2024: vedi sotto), con la procedura congelata, sul 2017-01-01 → 2023-12-25, e si misura sul 2024-01-01 → 2025-09-26
(ultima barra disponibile) su MNQ, MES e MGC, con le serie di ricerca dei contratti grandi NQ, ES e GC: nove valori p, p
dal bootstrap a sessioni intere con 99 999 repliche [N168] [N170].

**L'autorizzazione, e che cosa è rimasto chiuso.** L'autore ha autorizzato l'apertura dell'esame solo per questa prova e
solo per le colonne del quando, con due domande scritte la mattina del 24/11: le colonne di volatilità di bitcoin,
petrolio, decennale USA ed euro e degli altri due mercati della terna che il modello usa, e il calcolo in memoria del «quanto» come ingrediente di una
colonna, senza scriverlo né misurarlo («Sì, (a) e (b)»); le barre dei contratti grandi al posto dei micro e lo scarto,
senza scriverli, dei sottoprodotti di direzione del calcolo delle etichette («Sì, entrambe») [N169]. Sono rimasti chiusi
direzione, guadagno, costi e sistema sull'esame, le barre grezze degli strumenti esterni, i dati di conferma dal
28/09/2025 (mai convertiti: per questo la finestra si ferma al 2025-09-26 e non al 31/12/2025 della delega), i file del
broker del periodo chiuso, i dati delle aste del 2026 tenuti in quarantena [N168] [N169].

**Il piano, sigillato prima dei dati.** Il piano fissa le soglie: H1 passa con il p sotto Holm e una stima di almeno
0,81; H2 e H3 chiedono un vantaggio di almeno 0,01 di AUC; la prova è un successo solo se H1 e H2 sono confermate su
almeno due mercati su tre; sotto il 60 % di potenza il verdetto massimo è INCONCLUSIVE [N170]. La potenza calcolata sugli
anni 2019-2023, prima del sigillo, ha mostrato che con le regole della seconda bozza il successo era impossibile prima di
cominciare: il vantaggio del modello su R2 era stato fra +0,004 e +0,009 di AUC su Nasdaq e S&P 500 e fra +0,006 e +0,014
sull'oro, e la potenza di H1 contro l'anno più debole era circa 0 % sull'S&P 500 e 28 % sull'oro [N171]. L'autore ha
deciso due regole, dopo aver visto le pieghe 2019-2023 e mai l'esame: la potenza di H1 si calcola contro l'AUC media
delle pieghe (0,86, 0,85, 0,84), non contro la più debole; e H2 è **smentita** («non batte la regola semplice di un
margine utile») se l'intervallo al 95 % del vantaggio sta tutto sotto 0,01, anche quando il vantaggio è sopra zero [N171].
Senza la seconda regola l'esito sarebbe stato INCERTO in tutti e cinque gli anni 2019-2023, con una probabilità di
successo stimata intorno allo 0,6 % [N171]. Il piano scrive in testa, prima del sigillo, l'esito atteso: sulle pieghe il
vantaggio su R2 è stato sotto 0,01 in 13 anni-mercato su 15, quindi «il modello regge, ma batte la regola semplice di
meno di 0,01», esito della delega NEGATIVO; e H3 ha verdetto massimo INCONCLUSIVE su MES e MGC per potenza [N172].

**Lo stop prima dell'apertura e l'emendamento.** La prima esecuzione si è fermata prima di leggere una sola riga
dell'esame, per quattro motivi [N173]. (1) L'audit causale ha trovato un uso del futuro in 2 delle 59 colonne del
modello congelato, le volatilità dei 1 380 minuti dei due mercati compagni (`x_rv1380`): la riga del compagno poteva
essere un minuto riempito di un buco ancora aperto all'istante della decisione, nello 0,14-1,07 % delle righe di
decisione 2017-2023 (errata 83). (2) Un canarino a mondo nullo (CM-b) non passava su nessun mercato, perché misurato
sulla scala sbagliata. (3) Un canarino (CC-e) non si poteva eseguire senza tenere in memoria righe dell'esame. (4) Un
controllo d'avvio cercava l'impronta sbagliata del tag dello studio: un errore di una riga. L'autore ha scelto
«emendamento e rilancio». Le due colonne sono state rese causali, il modello riallenato, e l'effetto misurato sugli anni
già letti: le AUC dello stadio 4 cambiano al più di 2,6·10⁻⁴ per piega, con medie 0,864111, 0,852780 e 0,838706 contro
0,864193, 0,852708 e 0,838706 del modello congelato; con tre decimali il numero della sezione 8.2 (0,864, 0,853, 0,839)
è lo stesso per i due modelli [N174] [N187]. Una revisione critica dell'emendamento ha trovato che altri due canarini,
CP-a e CP-c, erano scritti con una scala sbagliata. CP-a era dimensionato sull'errore della coppia modello meno regola:
nella misura corta il suo effetto piantato stava a 1,9-3,2 deviazioni invece delle circa 7 previste, e non poteva
passare [N175]. CP-c era dimensionato sull'errore dell'AUC del modello: stava a 4,3-4,8 deviazioni, e sull'oro sarebbe
fallito circa una volta su quattro [N189]. Tutti e due sono stati riscritti dopo quella misura corta, dichiarandolo, e
tarati sull'errore del canarino stesso con dati 2017-2023. L'emendamento elenca 25 cambi a criteri sigillati, e non
tutti sono correzioni neutre: il criterio di stop sul cambio di contratto è stato allentato (la maschera dell'etichetta
può dipendere dal cambio della mezz'ora dopo, purché le righe misurate siano le stesse per i tre punteggi); CC-e è stato
sostituito da una variante con una garanzia più debole; CM-b è stato riscritto dopo la misura corta; due controlli
d'integrità (CI-b-2 e CI-e) sono stati indeboliti, il primo senza il confronto delle probabilità calibrate, il secondo con
un riferimento non indipendente; la potenza è stata rifatta con i punteggi causali; la piega 2024 è stata allenata due
volte, e la prima, con le colonne congelate, è stata scartata prima di ogni lettura dell'esame [N193]. Sui numeri
l'effetto è nullo: le righe toccate dal criterio del cambio di contratto sono 14, 14 e 0 sull'esame, nessuna misurata,
e la potenza rifatta con le stesse regole (H3: dal 32,2 al 33,2 % sull'S&P 500, dal 62,6 al 62,2 % sul Nasdaq) non
cambia nessun verdetto massimo [N188]. La prima lettura indipendente del codice, del validatore, ha detto «non conforme»
(un difetto di gravità media: il registro d'accesso non scriveva le letture già fatte se il processo si fermava a metà;
cinque bassi). Dopo una nota sigillata e un commit nuovo, il confronto al bit con la corsa precedente ha trovato tre
campi di macchina fuori dall'elenco ammesso (picco di memoria, durata di un test, impronta di un file di soli tempi), e
la prova si è fermata una seconda volta per l'autore; una seconda nota, decisa dall'autore, li ha ammessi, e solo dopo
la seconda lettura del codice ha detto «conforme» [N176] [N193]. Emendamento e note sono sigillati prima dell'apertura;
ipotesi, soglie, effetto minimo e N non sono cambiati; alla fine i canarini sono 59 su 59 verdi [N175] (errata 84).

**L'apertura unica.** Il registro d'accesso ha una sola riga d'inizio, nessun rilancio e nessuna lettura fuori
dall'elenco del piano; il massimo letto è il 2025-09-26 [N177]. Le righe misurate sono 40 171 sul Nasdaq, 40 116 sull'S&P
500 e 39 879 sull'oro, in 450, 450 e 449 sessioni [N177].

| mercato | AUC modello [IC95] | AUC R2 | AUC R1 | H1 | H2 (modello − R2) [IC95] | H2 | H3 (modello − R1) [IC95] | H3 |
|---|---|---|---|---|---|---|---|---|
| MNQ (Nasdaq) | 0,8858 [0,8803; 0,8911] | 0,8829 | 0,8610 | CONFIRMED | +0,0029 [0,0018; 0,0040] | FALSIFIED | +0,0248 [0,0214; 0,0282] | CONFIRMED |
| MES (S&P 500) | 0,8951 [0,8895; 0,9005] | 0,8905 | 0,8657 | CONFIRMED | +0,0046 [0,0034; 0,0058] | FALSIFIED | +0,0294 [0,0258; 0,0331] | INCONCLUSIVE (potenza 33 %) |
| MGC (oro) | 0,8146 [0,8075; 0,8216] | 0,8011 | 0,7686 | INCONCLUSIVE (p non passa Holm cumulato) | +0,0135 [0,0112; 0,0159] | CONFIRMED | +0,0461 [0,0409; 0,0514] | INCONCLUSIVE (potenza 56 %) |

Fonti: [N178] [N179].

**I verdetti del validatore.** Tutti i nove p stanno a 1·10⁻⁵ (nessun superamento in 99 999 repliche), salvo H1 sull'oro,
5·10⁻⁵ (4 superamenti) [N179]. La correzione di Holm sul registro cumulato usa gli N dei tre perimetri con le nove righe
nuove, 1 338, 1 009 e 2 346, con soglia della prima prova 3,74·10⁻⁵, 4,96·10⁻⁵ e 2,13·10⁻⁵ [N180]: passano otto celle su
nove; H1 sull'oro no (p corretto 0,117), e la sua stima sta sopra 0,81, quindi la cella è INCONCLUSIVE [N179]. Con il seme
del validatore la stessa cella avrebbe avuto 1 superamento, p 2·10⁻⁵ e sarebbe passata: il piano fa decidere il seme
dell'esecutore e chiede di scrivere il disaccordo; l'esito non cambia [N181]. H3 su MES e MGC è INCONCLUSIVE solo per
potenza (33,2 % e 56,4 %, sotto il 60 %); su MNQ la potenza sigillata è 62,2 %, 59,1 % con il valore critico effettivo
del bootstrap [N179] [N181]. Il validatore ha ricalcolato con codice proprio etichette, colonne causali, AUC e bootstrap,
ha ricavato i punteggi del modello dal modello e dal calibratore salvati e ha ristimato da capo R1 e R2: tutto è uguale
al bit all'esecuzione, i punteggi di R1 e R2 entro 1·10⁻⁹ [N177].

**L'esito.** Nessun mercato ha H1 e H2 entrambe confermate: l'esito della delega è **NEGATIVO**, come scritto prima [N182]
[N172]. La causa non è un crollo del modello: **sul Nasdaq e sull'S&P 500 il modello regge su dati nuovi** (AUC 0,886 e
0,895, sopra le medie 2019-2023; H1 confermata), mentre sull'oro (0,815, sotto la sua media di 0,839) la prova non
decide [N178] [N187], **ma su Nasdaq e S&P 500 batte la regola orario più volatilità di meno del margine utile**: il
vantaggio è sopra zero, ma l'intervallo al 95 % sta tutto sotto 0,01 [N178] [N179]. Sull'oro il vantaggio su R2 è
+0,0135 ed è confermato, ma lì è H1 a non passare la correzione cumulata. Contro la sola tabella d'orario R1 il modello
è avanti di 0,025-0,046 di AUC su tutti e tre i mercati, ma H3 è confermata solo sul Nasdaq: sugli altri due la potenza
sta sotto il 60 % [N179]. Per chi volesse usare il quando in un sistema, la lettura sigillata più severa indica **la
regola semplice R2** sul Nasdaq e sull'S&P 500: lì è smentito un vantaggio utile del modello (almeno 0,01), anche se un
vantaggio sopra zero c'è, e l'estremo inferiore dell'intervallo al 95 % dell'AUC di R2 sta sopra 0,80 (0,8773 sul
Nasdaq, 0,8847 sull'S&P 500); sull'oro no (0,7933) [N182]. La lettura dice quale punteggio usare, non che un sistema
guadagni: nessun guadagno è stato misurato. Fra le misure descrittive, senza verdetto, l'AUC del modello è più bassa nel
2025 che nel 2024 su tutti e tre i mercati (sull'oro 0,8334 e 0,7865) [N183], e sul Nasdaq, nella fascia delle
14:00-17:00 di New York, R2 sta sopra il modello (0,7438 contro 0,7419) [N192].

**Limiti.**

- **L'esame non è vergine.** Il modello congelato, le sue colonne e la sua etichetta sono nati con la maschera sul
  2024-01-01, e su questo la prova è davvero fuori campione. Ma il piano elenca 15 lavori che avevano già toccato il
  periodo su questi mercati (sezione 10.1): fra i più vicini, il rilevatore e i bersagli del GBM del 14/10 sull'oro, che
  sul 2020-2025 misuravano un modello contro orologio e ampiezza tipica, e la mappa dei margini del 16/10 sulla storia
  intera di NQ, ES e GC, con un rilevatore del quando [N186]. Un H2 positivo, come quello dell'oro, è quindi una conferma
  del modello congelato su un periodo già guardato da prove vicine, non una conferma indipendente, e resta un'ipotesi di
  ricerca [N182].
- **Ripiego di modello.** Fable (il modello di Anthropic previsto per piani, revisioni e verdetti) era senza crediti dalla mattina del 24/11 fino alle 21 (ora di Zurigo): piano, revisioni critiche,
  esecuzione, letture del codice e verdetto sono stati fatti su Opus 5.5, e ogni file lo scrive [N184].
- **Il codice della prova l'ha scritto l'esecutore**, su delega della sessione; lo controllano i test, la lettura
  indipendente del validatore e il suo ricalcolo, fatti da un agente dello stesso progetto (sezione 10.5).
- **La base della potenza di H1 è stata scelta dopo aver visto le pieghe 2019-2023**, come la regola che rende H2
  smentibile con un vantaggio sopra zero; tutte e due le scelte sono dell'autore, scritte nel piano prima del sigillo,
  senza dati dell'esame [N171]. Le scelte contano: contro l'anno più debole la potenza di H1 sull'S&P 500 sarebbe stata
  dello 0,02 %, e la cella al più INCONCLUSIVE; contro un'AUC vera di 0,81 tutte e tre le H1 sarebbero state al più
  INCONCLUSIVE (potenza 9,3-9,8 %) [N190]; senza la regola su H2 l'esito sarebbe stato INCERTO [N171].
- **Una tabella statica contro un modello adattivo.** R1 è una tabella fissa stimata sull'addestramento, mentre il
  modello ha colonne che si aggiornano con la storia recente dell'esame stesso; R2 lo fa solo con le sue due variabili
  di volatilità. H3 misura quindi «modello con colonne adattive contro tabella d'orario statica»; H2 lo stesso, in misura
  minore [N170].
- **Un solo modello per 21 mesi.** Il modello non si riallena durante l'esame, come chiede la regola di un'apertura sola;
  in una pipeline in uso lo si riallenerebbe, e il calo del 2025 potrebbe in parte dipendere da questo [N168] [N183].
- **L'oggetto è cambiato di poco.** Non si è provato lo stadio 4 esattamente come chiuso, ma con le due colonne `x_rv1380`
  rese causali; l'effetto della correzione sugli anni già letti è misurato sopra [N174]. I risultati a valle (stadi 5 e
  6, la prova del 12/11 «dal quando al sistema», il sistema completo su MNQ) sono stati calcolati col modello non
  causale, congelato con le sue 59 colonne: su di essi l'effetto della correzione non è misurato (è stato misurato solo
  sul modello del «quanto» M59, errata 83 e 85).
- Le nove righe della prova sono entrate nel registro (sezione 6.5 e appendice D) [N185].

### 8.10 Estensione (novembre 2026)

**Aggiunta della versione 1.3.0 (26/11/2026).** Il 26/11 l'autore ha riaperto lo studio, limitato a tre linee rimaste
aperte: i volumi degli scambi dentro la giornata (milestone 1), il verso a giorni, settimane e mesi su asset con storia
lunga (milestone 2) e un passaggio finale sulla mappa di copertura (milestone 3). Tutte le altre linee sono rimaste
chiuse [N194]. Le regole erano quelle del resto dello studio: lo stesso registro, e una correzione cumulata che conta
ogni prova già fatta, compresi i capitoli E, K e L; potenza calcolata prima dei dati; un tetto di spesa di 20 euro per
i dati, con ogni acquisto confermato due volte dall'autore; il restare lunghi solo come termine di confronto, mai come
candidato; esclusi l'esecuzione sotto il secondo e il libro degli ordini completo. Ogni milestone è cominciata con una **fase
A**: letteratura, bozza del piano e potenza calcolata prima di ogni dato, dal proposer. Lo stesso giorno, dopo le prime
risposte, l'autore ha aggiunto una **fase B**, in cui la potenza della fase A è stata rifatta con regole scritte prima
e controllata da validator con codice proprio, e un'ultima campagna su capitale e contratti interi. Proposer,
validator ed esecutori hanno girato su Opus 5.5; la revisione critica finale di questo capitolo su Fable 5.2.

**In una frase.** Nessuna prova è stata eseguita. Quasi tutte le domande sono state chiuse per potenza: la potenza
calcolata prima dei dati restava sotto il 60 % che il metodo chiede (sezione 6.7). Il verso dai volumi a 5 minuti
arrivava al 62 %, ma i suoi dati costavano da 30 a 60 volte il budget e la delega successiva escludeva gli acquisti,
quindi è stato chiuso per il budget dei dati. Per tre domande (ADX, DMI e flussi settimanali degli ETF) la potenza non
si poteva calcolare. La clausola di chiusura scritta e sigillata prima dell'ultima campagna è scattata (sezione 8.11)
[N198] [N199] [N202].

**Milestone 1: i volumi degli scambi sul micro Nasdaq.** La domanda: lo squilibrio fra acquisti e vendite aggressivi
aggiunge verso oltre ai prezzi, da 5 a 60 minuti, abbastanza da pagare i costi? Uno scambio è aggressivo quando
attraversa lo spread; i dati scambio per scambio con questo lato (lo schema `trades` del fornitore) il progetto non li
aveva mai comprati. L'aspettativa, scritta prima, era bassa: nella letteratura lo squilibrio spiega il prezzo nello
stesso momento e prevede poco dopo. Il piano era comprare solo gli scambi di MNQ del 2019-2023 e confrontare un modello
con e senza volumi. La potenza è stata calcolata prima di ogni acquisto, dalle barre di un minuto già in casa. Nella
fase A la bozza del piano aveva tre domande a quattro orizzonti, 12 celle: l'AUC del verso con e senza volumi; la quota
di versi giusti contro il pareggio che paga i costi; e se i volumi migliorano il «quando» rispetto alla regola orario
più volatilità. Contro l'effetto supposto nella fase A tutte le 12 celle erano sotto il 60 %, ma solo per la seconda
domanda quell'effetto veniva dalla letteratura: per le altre due era un'ipotesi del proposer senza fonte. Al margine
utile del progetto, 0,01 di AUC, due celle a 5 minuti superavano il 60 % (79,2 % per la prima domanda, 99,9 % per la
terza), ma scendevano al 27,6 % e al 25,6 % nel limite prudente della stessa bozza [N195]. I
dati erano stimati 630-1 265 dollari (circa 950 nel caso centrale), da 30 a 60 volte il budget; 20 euro avrebbero
comprato circa un mese, con potenza al più dello 0,9 % [N195]. Per la regola della delega (nessun acquisto sotto il
60 %) non si è comprato niente.

**Milestone 2: il verso a giorni, settimane e mesi su storie lunghe.** La domanda: esiste un verso prevedibile a
giorni-mesi che, dopo i costi, batte il semplice restare lunghi o regge il confronto con esso, su molti asset e con
abbastanza storia da avere potenza? I dati erano gratuiti e lunghi: i portafogli di settore e di paese della Kenneth
French Data Library, giornalieri dal 1926, e indici a storia lunga; il tratto dal 2015 era tenuto come esame. Le
domande, dichiarate prima: **G1**, la tendenza del singolo asset (segno del rendimento a 12 mesi, o prezzo sopra la sua
media a 10 mesi); **G2**, la rotazione nei più forti di un gruppo (G2a settori sul rendimento a 12 mesi senza l'ultimo
mese, G2b i settori più forti, G2c i paesi più forti); **G3**, il verso con gli indicatori ADX e DMI; **G4**, un'uscita
sull'esaurimento della tendenza. L'ADX (indice direzionale medio) misura quanto è forte una tendenza, il DMI (indicatori
del movimento direzionale, +DI e −DI) da che parte va; tutti e due si calcolano dai massimi e minimi giornalieri. Il confronto era il restare lunghi e un nullo con la stessa esposizione. Potenza della
fase A nello scenario centrale: G1 30,3 %, G2b 23,3 %, G2c 9,5 %, G2a 1,2 %, G3 2,1 %, G4 0,5 %: nessuna domanda al
60 % [N196]. G3 e G4 non si possono fare come scritte, perché i dati French non hanno massimi e minimi giornalieri. Il
tratto d'esame dal 2015 era già stato letto da campagne precedenti per il mercato USA, il Giappone, la Germania, il
Regno Unito e il decennale; una riga annuale del 2025 dei 12 settori USA è stata letta per sbaglio, e lo si dichiara.

**Milestone 3: il passaggio finale di copertura.** Per ogni linea ancora senza prova, una riga: stato, motivo, che cosa
servirebbe, costo stimato. Le linee sono 35, di cui 2 escluse dalla delega (libro completo ed esecuzione sotto il
secondo). 13 si possono fare con dati gratuiti o già in casa, più 2 in parte. Nessuna ha una potenza plausibile del
60 % alla soglia di Holm cumulata: la più vicina, i flussi settimanali aggregati degli ETF, arriva a circa il 38 % solo
nello scenario più ottimista, e i suoi dati sono stime riviste senza data di pubblicazione, quindi non causali [N197].
Nessuna prova è stata proposta.

**Fase B: perché la potenza era bassa, e il ricalcolo.** L'autore non ha accettato le potenze della fase A senza il
calcolo, e ha chiesto due passi. Il primo era una tabella del calcolo della fase A. Il secondo era un ricalcolo con
regole scritte prima:

- l'ipotesi principale si prova contro un nullo con la stessa esposizione e la stessa direzione media; il restare
  lunghi è il secondo confronto;
- l'Holm cumulato si prende per sottostante e per insieme di dati, con il perimetro scritto e giustificato;
- si usa tutta la storia tranne l'esame, e il 1926-1949 si può usare per calibrare le correlazioni;
- la milestone 2 ha al più quattro ipotesi;
- l'effetto della letteratura si riduce al 42 %, il calo dopo la pubblicazione misurato da McLean e Pontiff (2016);
- le soglie: almeno 60 % → un piano; 40-60 % → decide l'autore; sotto il 40 % → chiusa.

Due proposer hanno rifatto il calcolo, e i validator l'hanno controllato con codice proprio [N198]. La terza domanda
della milestone 1, se i volumi migliorano il «quando», è stata tolta nella fase B perché non c'è un effetto pubblicato,
non per potenza. Nella fase A non
c'erano errori di conto: i validator differiscono al più di 0,5 punti sui volumi e di 0,00 su G1. La potenza era bassa
per due motivi. L'effetto per anno è piccolo, e i dati valgono meno di quel che sembrano: i 12 settori USA hanno
correlazione 0,83 (misurata sul 1926-1949), quindi un secolo vale circa 1,2-1,4 mercati indipendenti. La voce che
pesava di più era l'effetto minimo: G1 va dal 2 % all'89 % cambiando solo l'effetto, e dal 30 % al 46 % aggiungendo
anni. Sui volumi a 5 minuti la fase A aveva usato un effetto scelto senza fonte (0,005 di AUC); con l'effetto pubblicato
ridotto al 42 % la potenza sale.

| domanda | fase A | fase B (regole scritte prima) | controllo del validator |
|---|---|---|---|
| V-5, volumi a 5 minuti, verso contro il nullo con la stessa esposizione | 4,6 % | **62,1 %** | 62,4 %, concorda |
| V-5, pagare i costi | 0 % | 0 % | 0 %, concorda |
| V-15 / V-30 / V-60 | 0-3 % | 0,0-0,05 % | — |
| V-allarme a 30 e 60 minuti (solo nei momenti di allarme del «quando») | — | 0,0-0,05 % | 0,0 %, concorda |
| V-giorno (squilibrio del giorno sul giorno dopo) | — | 0,16 % | — |
| acquisto ridotto: un anno (2023) / un trimestre | — | 2,3 % / 0,2 % | — |
| G1, tendenza a 12 mesi / sopra la media a 10 mesi | 30,3 % | **1,2 %** (38,5 % senza decadimento) | 1,20 %, concorda |
| G2b, settori più forti | 23,3 % | 1,3 % (41,7 % senza decadimento) | — |
| G2c, paesi più forti | 9,5 % | 0,4 % | — |
| G2a, settori 12-1 | 1,2 % | 0,1 % | — |
| G3 e G4, ADX e DMI | 2,1 % / 0,5 % | non calcolabile (effetto nullo negli USA; nessuna fonte gratuita con massimi e minimi) | — |
| flussi settimanali degli ETF | circa 38 % (correlazione ipotetica) | non calcolabile: nessun effetto pubblicato; dati rivisti, non causali | — |

Fonti: [N195] [N196] [N198].

I perimetri della correzione cumulata erano: per i volumi, le prove dentro la giornata sul Nasdaq, N = 1 298 (soglia
del primo rango 3,85·10⁻⁵); per giorni-mesi, le prove a un orizzonte di giorni o più sugli stessi mercati o sugli
stessi dati French, N = 432 (soglia 1,16·10⁻⁴) [N198]. Gli effetti vengono da Chordia, Roll e Subrahmanyam (2005),
Lempérière e altri (2014), Arnott e altri (2018) e Asness, Moskowitz e Pedersen (2013), tutti ridotti al 42 %.
Servono solo per l'effetto della letteratura nel calcolo della potenza; i dati bibliografici e il livello a cui ognuno è
stato letto sono in `RIFERIMENTI_VERIFICATI.md`.

Tre cose da sapere sulla tabella:

- **La riduzione al 42 % è prudente.** Gli anni di prova cadono quasi tutti dentro i campioni pubblicati, dove il calo
  è del 26 % (× 0,74). Con × 0,74, G1 è al 12 %; senza nessun decadimento G1 è al 38,5 % e G2b al 41,7 %. G1 resta
  sotto il 40 % anche così; G2b supererebbe il 40 % solo senza decadimento, e scegliere la regola dopo aver visto la
  tabella non è ammesso.
- **V-5 era al filo.** Potenza 62 %, appena sopra la soglia; con un effetto del 10 % più piccolo scende al 46 %.
  L'effetto viene da azioni NYSE del 2002, e sui future la letteratura dice meno. Anche con un sì, pagare i costi aveva
  potenza 0: non sarebbe stata una strategia, solo la prova che i volumi aggiungono verso. I dati costavano da 30 a 60
  volte il budget. Nella delega dell'ultima campagna l'autore ha chiuso le milestone 1 e 2 come «non esaminabili per
  potenza», senza acquisti; per V-5 è una decisione dell'autore per il budget dei dati, non una potenza sotto la soglia.
- **Una nota per un eventuale piano futuro** (dal validator di G1): il nullo deve spostare le posizioni di tutti gli
  asset insieme, non una per una; altrimenti rompe la correlazione fra i settori e diventa troppo generoso.

**L'ultima campagna: più capitale e contratti interi.** La domanda: se il capitale basta per tenere i contratti interi,
che costano meno in proporzione al nozionale, una regola già misurata paga? Solo dati in casa, nessun acquisto. Cinque
blocchi: (1) costi per contratto e per livello di capitale; (2) lo scenario «contratto intero» su tutti i lordi già
registrati; (3) la potenza delle candidate; (4) il periodo d'esame 2024-2025, solo con l'autorizzazione scritta
dell'autore e solo per una candidata che passa il blocco 3; (5) documentazione e chiusura.

*La clausola, sigillata prima.* Prima di ogni lavoro della campagna è stata scritta e sigillata la clausola di chiusura
(sha256 che inizia con `73bc6759`, 26/11/2026 alle 16:28:43 UTC), prima che qualunque numero dei blocchi 1-5 fosse
calcolato o letto [N199]. Il testo è nella sezione 8.11. La lettura è fissata nello stesso file: «passa il blocco 3»
vuol dire un verdetto CONFIRMED del validator, con codice proprio, sul piano sigillato della candidata; INCONCLUSIVE,
FALSIFIED, INVALID e «non esaminabile» (potenza sotto il 60 %) non passano; la clausola scatta anche se nessuna
candidata esce dal blocco 2, o se tutte si chiudono come non esaminabili.

*Blocco 1, costi e capitale.* I contratti interi NQ, ES e GC c'erano già nel file dei costi, con le fonti ufficiali.
Sul 2019-2023 un giro col contratto intero costa sotto 1 punto base del nozionale su tutti e tre, contro sotto 1 su MNQ,
circa 1 su MES e circa 2 su MGC, con lo spread dei contratti interi al pavimento di un tick, perché le loro quote non
sono in casa: è il caso più favorevole, e lo slittamento oltre lo spread non è misurato, quindi ogni costo è un limite
inferiore [N200]. Il risparmio è vero ma piccolo: una frazione di punto base sui due indici, circa uno sull'oro. Il
capitale è nella tabella della sezione 8.11.

*Blocco 2, uno scenario, non una prova.* Aritmetica su numeri già salvati: nessuna corsa, nessun modello riallenato,
nessun dato nuovo letto per misurare verso o guadagno, e nessuna entrata nel conteggio cumulato. L'elenco ha 1 424
righe di regole di verso, ognuna con il lordo per operazione scritto dalla sua fonte; lo scenario si può calcolare per
1 349 (le altre sono famiglie senza lordo scritto, cripto, grani la cui unità di prezzo non corrisponde al file dei
costi, e tre senza lordo) [N201]. Col contratto intero il netto è positivo nel punto in 313 righe su 1 349; 232 di
queste non toccano il periodo d'esame, e 302 hanno almeno 100 operazioni. Solo 7 hanno anche il limite inferiore del
netto sopra zero, e tutte e 7 sono misurate su periodi che entrano nel 2024-2025. **Nessuna delle 1 349 righe aveva
passato il criterio statistico della propria prova** [N201].

*Come leggere le 7.* Lo scenario non applica nessuna correzione statistica. Il limite inferiore del netto (il 2,5°
percentile di un intervallo a due lati) la fonte lo scrive solo per 394 delle 1 349 righe; 72 di queste sono regole
opposte, specchio di altre 72, e 393 delle 394 sono misurate su periodi che toccano l'esame, quindi «tutte e 7 toccano
il periodo d'esame» vale per quasi ogni riga con un limite. Quante delle 394 passerebbero per caso dipende dal nullo
[N204]. Se ogni regola avesse un netto vero esattamente nullo, circa 10 (il 2,5 %) avrebbero il limite inferiore sopra
zero, e 7 sarebbero meno del caso. Se invece ogni regola avesse un lordo vero nullo, cioè un netto vero pari a meno il
costo, ne passerebbero circa 1 o 2, e 7 sarebbero di più. Il conto quindi non decide in nessuno dei due sensi. Due fatti
pesano contro il leggere le 7 come un margine. La loro distanza da zero è di 2,0-2,6 errori standard, contro i circa
3,7-4,0 che chiederebbe una correzione su queste righe o l'Holm cumulato sul Nasdaq. E non sono 7 risultati
indipendenti ma 3-4 grappoli, tutti sul Nasdaq: quattro varianti della stessa rottura giocata al contrario, due dello
stesso GBM, un regime a due stadi. Le regole non sono indipendenti tra loro (varianti vicine, gli stessi mercati e gli
stessi anni, lo stesso lordo spostato dallo stesso costo), e questo allarga la dispersione del conto attorno a entrambi
i valori attesi.

I filtri delle candidate (almeno 100 operazioni; la fonte
scrive che la regola batte il restare lunghi, almeno nel punto; non una regola di sola esposizione lunga, non battuta
dal proprio nullo; una per famiglia; non una regola opposta mai provata) sono stati decisi guardando l'elenco ordinato,
e lo si dichiara. Le prime tre per netto che li passano:

- la rottura del range dei primi 30 minuti, con lo stop all'estremo opposto e un filtro sul volume, sul gas naturale
  (NG), dalle tredici famiglie di regole (capitolo D, 2017-2021): circa 430 operazioni, netto col contratto intero
  circa +15 bps; è 1 di 13 varianti su NG, dove 11 delle 13 hanno un netto pieno positivo;
- la continuazione dei primi 15 minuti dopo l'annuncio settimanale delle scorte di petrolio USA (EIA), con uscita in
  chiusura, sul greggio (CL), stesse famiglie: circa 210 operazioni, netto circa +10 bps; è la migliore di 9 varianti
  di una famiglia il cui netto pieno mediano su CL è negativo;
- la continuazione del gap d'apertura fino a fine sessione sul Nasdaq (NQ), dalla prova «dal quando al sistema»
  (capitolo C, 2019-2023): circa 1 265 posizioni una alla volta, netto circa +2 bps; 1 di 372 righe [N201].

Su NG e CL il pavimento di un tick è particolarmente ottimistico: la fonte delle due famiglie metteva da uno a due tick
di slittamento per lato. È stato controllato anche il caso di andare contro il movimento dopo l'allarme del «quando»:
avere ragione meno del 50 % delle volte non rende profittevole la regola opposta, perché con uscite a un'ampiezza
tipica il lordo resta vicino a zero; 16 regole opposte su 72 hanno un netto pieno positivo, nessuna col limite
inferiore sopra zero, e la rottura giocata al contrario era già stata provata il 22/10 (sezione 8.7) [N201].

*Blocco 3, la potenza.* Le regole del calcolo della potenza sono state scritte e messe in un commit prima del calcolo.
Proposer e validator hanno calcolato in parallelo, ognuno con codice proprio e senza leggere l'altro; nessun piano è
stato sigillato, nessuna candidata eseguita, e nessun dato dal 2024-01-01 è stato letto (un filtro in lettura,
controllato in entrambi i codici) [N202].

| candidata | effetto: netto col contratto intero (bps) | operazioni | N dell'Holm cumulato | potenza (proposer) | potenza (validator) | effetto che servirebbe per il 60 % (bps) | esito |
|---|---|---|---|---|---|---|---|
| rottura dei primi 30 minuti, NG | circa +15 | circa 430 | 109 | 2,07 % | 2,1 % | circa 42 | non esaminabile |
| continuazione EIA dei primi 15 minuti, CL | circa +10 | circa 210 | 103 | 0,67 % | 0,7 % | circa 44 | non esaminabile |
| gap continuato fino alla chiusura, NQ | circa +2 | 1 265 | 1 337 | 0,07 % | 0,14 % | circa 11-14 | non esaminabile |

Fonti: [N202].

Il Nasdaq ha due perimetri in questo capitolo, di proposito: 1 298 nella fase B conta solo le prove dentro la giornata
sugli stessi dati; 1 337 nel blocco 3 (1 351 nel registro finale) conta tutte le righe NQ e MNQ.

I due calcoli differiscono di meno di 0,1 punti (la regola di stop, a 10 punti, non scatta). Le prove di sensibilità
non decidono: con l'effetto ridotto al 42 % tutte e tre sono sotto lo 0,3 %; con la deviazione standard dimezzata la più
alta è NG al 22 %; contando le operazioni dai segnali, come ha fatto il validator (559 e 259), NG e CL salgono al 3,1 %
e allo 0,9 %. È stato fatto un controllo informativo sulla rottura giocata al contrario sul Nasdaq a 30 minuti. Non
era candidata perché il suo netto era più basso di quello delle prime tre, e la sua misura entra nel 2024-2025. Il
proposer trova 3,5 % e il validator 33,5 %. A parità di operazioni lo scarto è 2,3 contro 33,5 % (o 3,5 contro
46,4 %): viene dalla deviazione standard. Il validator trova 8,2 % sulla sola sessione regolare e 1,7 % nel decile più
alto di volatilità, che approssima i momenti di allarme in cui la regola entra; con la deviazione standard dimezzata
arriva al 99,9 %. Il valore realistico è quello basso, perché viene dalla dispersione misurata della regola stessa. Lo
scarto di più di 10 punti fra i due calcoli è stato spiegato e non ha fermato il lavoro, perché la regola dello stop
valeva per le candidate; è una decisione della sessione, scritta nei file [N202]. Il validator ha anche elencato punti deboli delle regole (la deviazione incondizionata è generosa quando
una regola entra in momenti mossi; dimezzarla è arbitrario; per il gap, effetto e operazioni vengono da misure
diverse): nessuno cambia l'esito. Lo strumento dell'Holm cumulato, lanciato per avere N, ha stampato le righe che
passano sul perimetro del Nasdaq, fra cui i p della prova d'esame del 24/11 (già pubblicati nella sezione 8.9): visti e
non usati, perché la soglia dipende solo da N.

*Il blocco 4* non è partito: nessuna candidata ha passato il blocco 3.

**L'esito.** Nessuna prova è stata eseguita. Diciotto domande sono state chiuse e sono entrate nel registro con p
vuoto, dentro l'N cumulato: 8 della milestone 1, 7 della milestone 2 e 3 del blocco 3 [N203]. Quattordici sono state
chiuse per potenza sotto il 60 %; i volumi a 5 minuti per il budget dei dati, con potenza al 62 %; ADX, DMI e flussi
settimanali degli ETF perché la loro potenza non si poteva calcolare. **La clausola di chiusura è scattata**: la ricerca di un margine è chiusa per ogni capitale fino a 250 000
franchi svizzeri e per tutti i dati in casa, compresi gli anni di sviluppo 2019-2023, il periodo d'esame 2024-2025 e i
dati di conferma (sezione 8.11). Alla domanda «c'è un margine con più capitale?» la risposta dello studio è: con i dati
in casa, nessuna candidata si poteva nemmeno esaminare. Il contratto intero abbassa il costo di una frazione di punto
base sugli indici, e nessuna delle regole misurate sui future aveva passato il proprio criterio (la deriva
notturna, che ha passato l'esplorazione, è su fondi quotati: errata 99).

**Scostamenti dichiarati** (tre di quelli dell'ultima campagna sono anche l'errata 87).

- **Nessuna revisione critica a fine di ogni milestone**: una sola revisione finale, su Fable 5.2.
- **Blocco 3 senza piano sigillato**: le regole del calcolo della potenza sono state scritte e messe in un commit prima
  del calcolo, ma dopo aver visto le candidate.
- **Un controllo in più fuori dalle candidate, con uno scarto oltre la regola dello stop**: sulla rottura giocata al
  contrario sul Nasdaq a 30 minuti il proposer ha trovato 3,5 % e il validator 33,5 %, più di 10 punti di distanza. Lo
  scarto viene dalla deviazione standard per operazione: quella incondizionata del validator è generosa per una regola
  che entra in momenti mossi. Il valore ritenuto realistico è quello basso, perché viene dalla dispersione misurata della
  regola stessa (il validator trova 1,7 % nel decile più alto di volatilità, vicino ai momenti di allarme in cui la regola
  entra), e nessuno dei due valori arriva al 60 %. Il 3,5 % del proposer legge il limite inferiore della fonte come a
  un lato, mentre la fonte usa un intervallo a due lati; con la lettura a due lati la stessa formula dà circa 5-8 %
  (8,0 % con 8 000 operazioni, 5,2 % con 6 667) [N205], sempre lontano dal 60 %. Il lavoro non si è fermato, perché la regola dello stop valeva per le candidate: una
  decisione della sessione.
- **Blocco 2 più largo della delega**: entrano righe del 2017-2021 e periodi che toccano l'esame, e due candidate su
  tre sono su gas naturale e greggio.
- **Le righe delle milestone 1 e 2 sono entrate nel registro dopo il conto dell'N del blocco 3** (effetto trascurabile).
- **I filtri delle candidate sono stati decisi guardando l'elenco**; la selezione è stata per netto, quindi l'effetto
  delle tre candidate è semmai gonfiato, e questo rende più solido il loro «non esaminabile». Non dimostra che nessun'altra
  riga sarebbe stata esaminabile: per le righe non scelte la potenza non è stata calcolata, salvo il controllo informativo.
- **L'esito era quasi determinato in partenza**: alle soglie dell'Holm cumulato una candidata aveva bisogno di un
  effetto di 3,5-4,2 errori standard della sua media.

**Limiti.**

- **Lo scenario del blocco 2 poggia su numeri trascritti a mano** dai rapporti, con il lordo ricavato con l'aritmetica
  in quattro fonti e il numero di operazioni stimato in una; i costi dei contratti interi sono limiti inferiori (spread
  al pavimento, slittamento zero).
- **Le potenze dipendono dall'effetto e dalla deviazione supposti**; il validator ha trovato le regole generose in
  alcuni punti, quindi le potenze vere sono semmai più basse.
- **V-5 è stata chiusa per decisione dell'autore**, con potenza al 62 % per la domanda sul verso e un acquisto da 30 a
  60 volte il budget, non per una potenza sotto la soglia.
- **Letture accidentali di cifre dell'esame** (due accuratezze per anno sull'oro, tre netti semestrali di una cella
  sull'oro, i p già pubblicati nella sezione 8.9), dichiarate e non usate; l'escursione media dell'ultimo anno, usata per
  il capitale minimo, sta dentro la finestra d'esame (volatilità, non rendimenti) (errata 86).
- **I margini** vengono dalla pagina IBKR salvata il 16/10/2026 (il 26/11 la pagina rispondeva con un errore).

### 8.11 Condizioni per riaprire

**La clausola** (sigillata il 26/11/2026 prima dell'ultima campagna, alla lettera) [N199]:

> Se nessuna regola passa i blocchi 3 e 4 di questa delega, la ricerca di un margine si chiude per tutti i livelli di
> capitale fino a 250.000 franchi e per tutti i dati già in casa. Si riapre solo con un dato nuovo mai usato o con un
> cambiamento di costi documentato, e sempre con una domanda sola e un piano sigillato.

In pratica una riapertura richiede o un dato mai usato nel progetto, o un cambiamento dei costi documentato con il
listino ufficiale e la sua data; e in entrambi i casi una domanda sola e un piano sigillato.

**Costi per contratto e capitale** (blocco 1 dell'ultima campagna) [N200]. Commissioni e tasse vengono dai listini
ufficiali del file dei costi (versione 2026-10-09); il costo in punti base è sugli anni di sviluppo 2019-2023 ed è dato
solo come ordine di grandezza, perché è calcolato ai prezzi del fornitore (sezione 5.4). Il capitale minimo realistico
segue la regola già usata nel progetto: uno stop a un'escursione media giornaliera (ATR) non deve superare il 5 % del
capitale, e il margine overnight non deve superarne il 50 %. L'escursione è la media dell'ultimo anno, che sta dentro la
finestra d'esame (una volatilità, non un rendimento); i margini sono quelli della tabella IBKR US salvata il 16/10/2026
(la sezione 8.8 cita anche margini diversi della pagina IB UK del 22/11); con questi numeri decide sempre la regola
dell'escursione. Franchi al cambio BCE del 26/11/2026.

| contratto | commissione per giro ($) | tasse di borsa e regolatorie per giro ($) | spread | costo per giro, 2019-2023 (bps, ordine di grandezza) | capitale minimo realistico (CHF) |
|---|---|---|---|---|---|
| MNQ (micro Nasdaq) | 0,50 | 0,72 | misurato sulle quote (non pubblicato) | sotto 1 | circa 11 500 |
| **NQ** (Nasdaq intero) | 1,70 | 2,78 | 1 tick (pavimento) | sotto 1 | **circa 115 000** |
| MES (micro S&P 500) | 0,50 | 0,72 | misurato sulle quote (non pubblicato) | circa 1 | circa 6 000 |
| **ES** (S&P 500 intero) | 1,70 | 2,78 | 1 tick (pavimento) | sotto 1 | **circa 62 000** |
| MGC (micro oro) | 0,50 | 1,42 | misurato sulle quote (non pubblicato) | circa 2 | circa 9 000 |
| **GC** (oro intero) | 1,70 | 3,32 | 1 tick (pavimento) | sotto 1 | **circa 88 000** |

Quanti contratti stanno, con la stessa regola:

| capitale (CHF) | NQ | MNQ | ES | MES | GC | MGC |
|---|---|---|---|---|---|---|
| 15 000 | 0 | 1 | 0 | 2 | 0 | 1 |
| 50 000 | 0 | 4 | 0 | 8 | 0 | 5 |
| 100 000 | 0 | 8 | **1** | 16 | **1** | 11 |
| 250 000 | **2** | 21 | **4** | 40 | **2** | 28 |

Fonti: [N200].

**Da quale capitale cambia qualcosa:** sotto circa 62 000 franchi non sta nessun contratto intero; da circa 62 000
l'S&P 500 intero, da circa 88 000 l'oro, da circa 115 000 il Nasdaq (la sezione 8.8, su un calcolo precedente, dà
62-114 mila). Una regola diventa profittevole col contratto intero solo se il suo lordo per operazione sta fra il costo
del contratto intero e quello del micro, una fascia di una frazione di punto base sugli indici; nessuna regola misurata
dal progetto è stata trovata con un lordo in quella fascia che avesse passato il proprio criterio. Una riapertura dal
lato dei costi richiederebbe quindi un cambiamento documentato dei listini, non soltanto più capitale.

**Contratti più piccoli dei micro (aggiunto l'1/1/2027).** Il CME ora quota anche i contratti E-nano, che valgono un decimo di un
micro: NNQ sul Nasdaq-100 (tick da 0,10 dollari) e NES sull'S&P 500 (tick da 0,25). Abbassano di circa dieci volte il capitale per un
contratto, ma non il costo in proporzione all'esposizione, che sale. Con la tassa di borsa scontata di 0,15 dollari per lato (1/12/2026 - 31/1/2028), la tassa regolatoria e un tick, e senza la commissione del broker, un
giro costa almeno 0,42 dollari su NNQ e 0,57 su NES: a parità di esposizione, 4,20 contro 1,72 su MNQ e 5,70 contro 2,47 su MES, dove la
commissione è compresa (sezione 5b). Non sono quindi il cambiamento di costi che la clausola richiede. Nessuna prova è stata fatta su questi contratti. La loro dimensione e il
tick sono stati letti solo attraverso un motore di ricerca, e le tasse di borsa dei micro sono quelle del 9/10/2026 (`RIFERIMENTI_VERIFICATI.md`).

### 8.12 Chiusura totale (27/11/2026)

**Aggiunta della versione 2.0.0 (27/11/2026).** Il 27/11 l'autore ha dato un'ultima delega, con l'obiettivo di chiudere
lo studio **senza più dubbi**: ogni linea della mappa di copertura doveva finire in uno di tre stati, **provata** (con
verdetto), **non esaminabile** (con il calcolo della potenza allegato) o **fuori portata** (con il motivo e il costo per
farla), e nessuna linea doveva restare senza stato. La delega aveva tre blocchi: il confronto dei broker (A), le opzioni
con prezzi veri (B) e la copertura al 100 % (C). Le regole erano quelle del resto dello studio: piani sigillati, potenza
prima dei dati, costi solo dal file dei costi, validator con codice proprio, stesso registro e correzione cumulata; dati a
pagamento solo con preventivo e doppia conferma, tetto di 20 euro (il campo della delega era vuoto); il 2024-2025
chiuso. Una prova senza potenza si dichiara descrittiva e si sigilla dopo la revisione. La **clausola** fu scritta e
sigillata prima di ogni lavoro (27/11/2026, 20:18:51 UTC) [N206]:

> Se nessuna prova di questa delega passa il suo criterio, lo studio è chiuso in modo definitivo per i mezzi di un
> privato, fino a 250.000 franchi, con i broker disponibili a un residente svizzero. Si riapre solo con un dato nuovo o
> un cambiamento di costi documentato.

Insieme alla clausola fu scritto l'esito atteso: la clausola probabilmente scatta, perché le tasse di borsa e
regolatorie dei future sono le stesse per ogni broker, perché gli allarmi del «quando» sono poche centinaia per mercato e
perché i rendimenti degli straddle hanno una varianza altissima. «Passa il suo criterio» vuol dire verdetto CONFIRMED del
validator su un piano sigillato; una linea «non esaminabile» o «fuori portata» non passa.

**In una frase.** Nessuna prova è stata eseguita e nessun dato è stato comprato (0 euro su 20): con il broker più
economico non cambia niente; le opzioni non si comprano perché la potenza è sotto lo 0,1 %; delle 112 linee della mappa
54 sono provate, 40 non esaminabili e 18 fuori portata, nessuna senza stato. **La clausola scatta.**

**Chi ha fatto che cosa.** Esecuzione e mappa: Sonnet 5.5; proposer e validator: Opus 5.5, con codice separato per i due
calcoli di potenza; revisione critica della versione finale a parte. Il validator ha ricalcolato le potenze dei blocchi A,
B e C: le decisioni sono tutte confermate, con tre scarti oltre 10 punti elencati sotto fra i limiti [N208] [N212].

#### Blocco A: confronto dei broker

*La domanda:* con il broker più economico accessibile a un residente svizzero, qualche regola già misurata diventa
profittevole? La tabella dei costi per giro viene dai listini ufficiali consultati il 27/11 (pagine salvate con la loro
impronta) ed è **documentazione, non entra nei conti**: per la regola dei costi del progetto i conti usano solo il listino
di Interactive Brokers e le tasse di borsa del file dei costi [N207]. I link e le date di consultazione sono in `docs/BROKER_PRICE_LISTS_20261127.md`.

| broker | accetta un residente svizzero? | commissione per lato sui future | nota |
|---|---|---|---|
| Interactive Brokers (IB UK) | non verificato in questa sessione (il progetto usa il listino IB UK) | micro 0,25 $, interi 0,85 $; scaglioni fino a 0,10 $ e 0,25 $ oltre 20 000 contratti al mese | l'unico usato nei conti |
| Saxo Bank Switzerland | sì | «da 1 $»; la tabella non si legge senza JavaScript | tasse di borsa escluse |
| Swissquote | sì | 1,99 $ con minimo 5 $ per ordine | un micro paga il minimo |
| Dukascopy | sì, ma non offre future CME | – | escluso |
| NinjaTrader, Tradovate, AMP, TradeStation, Optimus | **non verificato** (nessuna pagina letta elenca la Svizzera) | da 0,09 $ (NinjaTrader, piano a vita) a 1,75 $ | il più economico pubblicato è NinjaTrader |
| Cripto: Binance, Kraken, banche svizzere | in parte | 0,1-1 % per lato, cioè 15-200 punti base per giro | Coinbase e Sygnum non leggibili (errore 403) |

Le tasse di borsa e regolatorie sono le stesse per ogni broker e, sui micro, pesano più della commissione. Lo spread non è
pubblicato da nessun broker.

*Il ricalcolo-scenario* (aritmetica su 1 349 risultati lordi già salvati, non una prova, fuori dalla correzione): il
limite inferiore valido per **qualunque** broker toglie la sola commissione del broker, lasciando tasse di borsa e spread
al pavimento di un tick. Sui contratti interi questo risparmia circa 0,09 punti base per giro (al massimo 0,6), sui
micro circa 0,08. Le righe con netto positivo nel punto passano da 313 a 349: **36 cambiano segno**, tutte da poco
negative a poco positive (al massimo +0,6 punti base), e **nessuna aveva passato il proprio criterio statistico**.

*Le candidate.* Dodici regole diventano appena positive: nove sui contratti interi, tre sui micro, con effetti da +0,01 a
+0,22 punti base. La potenza, calcolata dal proposer e dal validator con codice proprio e con le regole dell'ultima
campagna (effetto per operazione, operazioni non sovrapposte nel 2019-2023, deviazione incondizionata, soglia di Holm sul
registro cumulato), è **dallo 0,002 % allo 0,012 %**, cioè quella di un effetto nullo; l'effetto che servirebbe per il
60 % è da 14 a 715 volte quello dello scenario. La combinazione più generosa che il validator ha provato arriva al 18 %
(tutte le sovrapposizioni contate come indipendenti, vietato dalle regole). Le 12 candidate sono **non esaminabili**
[N208]. Due regole cripto (K.6 e K.7) tornano positive con la sola commissione zero, ma erano già state smentite dal
confronto con il nullo, il bitcoin non è negoziabile per un privato di IB UK, e lo spread cripto non è pubblicato: sono
elencate, non provate.

**Esito del blocco A: con il broker più economico non cambia niente.**

#### Blocco B: opzioni con prezzi veri

*La domanda:* comprare uno straddle (una call e una put alla moneta) solo nei momenti di allarme del «quando» paga dopo i
costi reali? E la vendita di volatilità, il cui premio il capitolo H aveva stimato, resta positiva con prezzi veri?

*Le fonti.* Il formato minimo per la prova è la quota al minuto delle opzioni alla moneta con scadenza in giornata. La
fonte più economica è lo stesso fornitore già usato per i future (opzioni su future CME, a consumo): circa 51 dollari per
i tre mercati nello scenario centrale, ma solo un preventivo vero col fornitore lo conferma; le opzioni su SPX, XSP, QQQ
e GLD di altri fornitori costano 40-600 dollari o più [N209].

*La potenza prima di comprare.* Ipotesi, scritte prima: **O1**, straddle comprato al primo allarme del giorno e tenuto
fino alla scadenza, contro uno straddle comprato alla stessa ora in sessioni a caso; **O2**, lo stesso straddle, netto dopo
i costi. Effetto di O1 dalla letteratura (Saretto 2005: il lungo-corto sugli straddle rende il 12,9 % al mese, l'8,8 %
dopo i costi; il lato comprato vale circa la metà, ridotto al 42 % dopo la pubblicazione); effetto di O2 dalla
letteratura sullo 0DTE (Almeida, Freire e Hizmeri 2025: rendimenti medi **negativi**). Sessioni con una scadenza in
giornata nel 2019-2023: 917 su S&P 500, 646 su Nasdaq, 414 su oro; allarmi circa 7 per sessione.

| mercato | O1, scenario centrale | O1, prudente | O1, senza decadimento | O2, centrale | sessioni d'allarme per il 40 % (O1) |
|---|---|---|---|---|---|
| S&P 500 | 0,09 % | 0,03 % | 2,0 % | sotto 0,01 % | circa 20 300 |
| Nasdaq | 0,05 % | 0,02 % | 0,8 % | sotto 0,01 % | circa 21 000 |
| oro | 0,02 % | sotto 0,01 % | 0,2 % | sotto 0,01 % | circa 22 600 |

La regola della delega è che sotto il 40 % di potenza **non si compra**: il periodo minimo utile alla potenza non esiste
con i dati che esistono (servirebbero circa 80 anni di scadenze giornaliere). Nessuna fonte, a nessun prezzo, avrebbe
dato potenza. **Non si è comprato niente: 0 euro.** O1 e O2 sono «non esaminabili» su tutti e tre i mercati. Due
combinazioni informative superano il 40 % (O1 su S&P 500 al 41,7 %; O2 su S&P 500 senza spese al 69,5 %), ma mettono
insieme le scelte più favorevoli e nessuna difendibile come scenario (con le spese O2 scende al 27 %); la regola decide
sullo scenario centrale. Il validator ha ricalcolato le sessioni, la soglia e la deviazione dello straddle: stessi numeri
[N212].

*La vendita di volatilità (O3).* Con prezzi veri e gratuiti esistono solo gli indici Cboe (condor e farfalla con le ali
comprate), già provati il 10/09: FALSIFIED, con un Sharpe negativo da quando esistono davvero. La versione al netto dei
costi delle code richiede le voci delle opzioni nel file dei costi, che può scrivere solo l'autore: non si è rifatta e la
linea resta fuori portata. La potenza dell'O3 con gli straddle (informativa) dipende quasi solo dalla grandezza vera del
premio di varianza a un giorno, su cui la letteratura non concorda: nello scenario centrale resta sotto il 40 %.

**Esito del blocco B: non si compra, nessuna prova.**

#### Blocco C: copertura al 100 %

*La mappa.* Le linee dello studio (capitoli A-M, le cose non provate della sezione 8.4 e le 35 linee del passaggio di
copertura) sono 112; a ognuna è assegnato uno solo di tre stati, con il motivo e la fonte. L'elenco completo è
nell'appendice H [N210].

| stato | linee |
|---|---:|
| provata (esiste un verdetto o una misura salvata, come lo scrive la fonte) | 54 |
| non esaminabile (c'è il calcolo di potenza, sotto il 60 % col metro della casa) | 40 |
| fuori portata (dati, permessi, capitale, tempo o broker; con il costo o il motivo) | 18 |
| **totale** | **112** |

**Linee senza stato: 0.** Una «provata» senza potenza vale per lo studio «non rilevata», non «falsa» (sezione 10.3). Le
linee «fuori portata» sono dati a pagamento (volumi degli scambi, 630-1 265 dollari contro 20 euro; opzioni dei
dealer), l'alta frequenza sotto il secondo e il libro completo, le cripto non negoziabili da un
privato di IB UK, i periodi chiusi (2024-2025; conferma dal 28/09/2025, letta una volta a dicembre: errata 93) e gli eventi di coda che nessun dato misura.

*Le scelte dell'autore.* La mappa elenca anche le sedici cose che l'autore ha escluso per scelta, con la data (per esempio
l'acquisto dei volumi degli scambi, 26/11; il libro completo e l'alta frequenza sotto il secondo, 26/11; il verso
intraday dai prezzi, 12/11; il pilota del flusso degli ordini, 16/11; il 2024-2025 chiuso salvo autorizzazione scritta,
prova per prova). Sono vincoli di perimetro, non risultati.

*Le cinque domande.* Per ognuna delle cinque domande che l'autore aveva posto nelle ultime settimane la mappa dice dove è
stata misurata; per le quattro mai provate come linea a sé la potenza è stata calcolata prima di ogni dato, con i dati
gratuiti già in casa (quote al minuto dei tre micro, 2019-05 → 2023-12), il costo del giro e l'effetto di letteratura
ridotto al 42 % [N211]:

| domanda | dove era già stata provata | potenza (col metro; senza decadimento) | stato |
|---|---|---|---|
| uscite intelligenti (stop, take profit, inseguimento, tripla barriera) con un ingresso al 50 % | sei prove indirette, tutte negative (sezione 8.7 e capitolo D); mai come linea a sé | netta 0,0 % in tutte le 12 celle; lorda 4,1 % (90,8 % solo con una continuazione generosa a ogni mezz'ora, che la letteratura non documenta); l'uscita migliore aggiunge al più 0,47 punti base contro 0,9-2,2 di costo | non esaminabile |
| filtro sulla sicurezza del segnale sulle regole semplici | sul GBM (stadio 6: 0 su 32) e su un caso cripto, mai sulle semplici | MNQ 0,68 % (59,96 % senza decadimento), MES 0,38 % (51,9 %), MGC negativo | non esaminabile |
| più esposizione quando la volatilità sale | l'opposto (ridurla) è provato: volatilità bersaglio, sezione 8.3 | al più il livello di significatività: la letteratura dà l'effetto di segno contrario | non esaminabile |
| combinazione di molte regole semplici | come sistema adattivo (0 su 168) e sistema completo (−28 029 dollari), sezione 8.6 e capitolo B | MNQ 0,11 % (17,9 %), MES 0,03 % (10,8 %), MGC negativo | non esaminabile |
| prezzi stimati invece che veri | in H4 (opzioni dal VIX), I5 (bitcoin con costi di Binance e il future CME come proxy) e nella prova a contratti interi (spread al pavimento di un tick); i prezzi delle opzioni sull'oro di H1 sono quote vere (Databento GLBX.MDP3 bbo-1s, verificato il 27/11) | – | elenco |

Il filtro sulla sicurezza è il caso al filo: senza decadimento sta **sulla** soglia del 60 % (59,96 % per il proponente,
59,98 % per il validator, 61,4 % se si usa la deviazione delle sole operazioni tenute), ma col metro della casa è lo
0,68 %. Non si cambia metro dopo aver visto la tabella: è lo stesso caso della composita del capitolo L. Le altre
linee «non esaminabili» che mancavano del calcolo (la cella più favorevole delle 216 mai eseguite della mappa dei margini,
lo squilibrio dei compratori aggressivi sulle cripto, le quote del libro, le sedici strategie del catalogo) hanno ora la
potenza calcolata: la più alta è 1,3 % col metro e 41 % senza decadimento (il validator porta C3, una delle sedici strategie del catalogo,
dall'1,8 % al 41,5 % con la deviazione di più serie indipendenti: sempre sotto il 60 %).

**Esito del blocco C: nessuna prova da eseguire; 112 linee, ognuna con uno stato.**

#### Il registro

Le prove proposte e chiuse per potenza entrano nel registro, perché la correzione cumulata conta tutto: 12 candidate del
blocco A, 6 righe di O1 e O2 (tre mercati), 20 celle delle quattro domande del blocco C (12 + 3 + 2 + 3), cioè **38 righe**
con p vuoto, dentro l'N cumulato; il registro privato passa da 7 379 a 7 417 righe. Il registro pubblico, che non
contiene le 23 righe descrittive del Progetto 2 (un progetto successivo, fuori da questo studio), passa da 7 356 a 7 394
righe, con le prime 7 356 identiche [N213]. L'N cumulato per perimetro sale a 1 362 sul Nasdaq, 1 021 sull'S&P 500 e
2 363 sull'oro (appendice E); le righe che passano Holm restano 22.

#### Che cosa questo capitolo non dice, e gli scostamenti dichiarati

- **Il validator ha trovato tre scarti oltre 10 punti**, nessuno decisivo [N212]: la potenza lorda senza decadimento delle
  uscite è 76-77 % contro 90,8 % del piano (un errore Monte Carlo amplificato dalla soglia); la cella più favorevole
  delle 216 mai eseguite non è la riga che il piano assumeva ma un'altra (19,8 % contro 0,83 % senza decadimento, e 0,37 %
  col metro); con la deviazione implicita di più serie indipendenti, una delle sedici strategie del catalogo (C3) sale
  da 1,8 % al 41,5 %. Tutte restano sotto il 60 % col metro della casa, quindi le decisioni sono confermate; il verdetto
  del validator è «decisioni confermate, tre scarti elencati», non un CONFIRMED pieno.
- **Dati 2024-2025 dentro i file e dentro tre risultati salvati**: nei file delle quote al minuto un gruppo di righe va da
  aprile 2022 a marzo 2025; la libreria lo decodifica e le righe dal 2024-01-01 sono scartate in lettura, con errore
  duro sul massimo, prima di ogni calcolo; l'ultimo istante letto dai grezzi è il 31/12/2023. **Nessuna apertura del
  periodo d'esame e nessuna decisione presa su quei dati.** Tre ingressi sono però risultati già salvati che comprendono
  il 2024-2025: la riga 3897 del registro per le 216 celle mai eseguite (finestra di test 2020-01 → 2025-09), due
  candidate del blocco A (le numero 8 e 9) e la riga 669 di O3 (finestra 2015-2026).
- **O3 non è stata rifatta** per decisione della sessione di lavoro; la sua versione al netto delle code (H5-O3n) è «non
  esaminabile» per potenza (scenario centrale sotto il 40 %); la tabella dei broker non è usata nei conti.
- **Nessun piano sigillato** oltre alla clausola, perché nessuna prova è partita; la bozza del piano delle opzioni resta
  bozza.
- **La delega ha riaperto uno studio** che il piano del progetto dava chiuso (errata 88).
- Le potenze dipendono da effetti di letteratura applicati a un solo mercato o a un solo orizzonte, generosi per
  costruzione: **una potenza bassa è una chiusura solida, una potenza alta non lo sarebbe.**

**Fonti delle etichette nuove** (nell'archivio privato, cartella `chiusura_totale/research/chiusura_totale/`): [N206]
`CLAUSOLA_CHIUSURA_TOTALE.md` (sha256 `14498a4f…`), [N207] `a_broker/A_TABELLA_BROKER.md` e `A_SCENARIO.md`, [N208]
`a_broker/a3_proposer/A3_POTENZA.md` e `a3_validator/A3_VALIDATOR.md`, [N209] `b_opzioni/B_FONTI_PREVENTIVO.md` e
`B_POTENZA.md`, [N210] `c_copertura/C_MAPPA_COPERTURA.md`, [N211] `c_copertura/potenza/C_POTENZA.md`, [N212]
`validator_bc/VERDICT.md`, [N213] `research/ledger.csv` (sha256 `103972a3…`). Il costo di un giro è dato qui solo come
ordine di grandezza (sezione 5.4).

### 8.13 Cosa sappiamo, cosa non sappiamo, cosa non si può sapere con questi mezzi

Questa sezione riassume l'intero studio, dalla versione 1.0 a questa, in tre elenchi. «Questi mezzi» vuol dire: un
privato con un capitale fino a 250 000 franchi, i broker accessibili a un residente svizzero, i dati già in casa (future
CME, quote al minuto, qualche serie cripto e di opzioni), e un tetto di spesa per i dati di 20 euro.

**Cosa sappiamo** (misurato, con potenza e verdetto, dentro il perimetro):

- Su barre di un minuto e quote al primo livello, ai costi di un privato su micro future (Nasdaq, S&P 500, oro) e sui
  contratti interi corrispondenti, nel 2019-2023, **nessuna regola direzionale dentro la giornata passa il proprio
  criterio di guadagno**; dove il lordo è positivo, il costo lo supera o il criterio statistico non passa (sezioni 5b e
  8.7).
- Il modello del «quando» misura bene dove cade un movimento, ma è quasi tutto orologio e volatilità; sul periodo
  d'esame regge su dati nuovi per Nasdaq e S&P 500 e batte di meno del margine utile la regola semplice d'orario più
  volatilità (sezione 8.9).
- Il premio per vendere volatilità esiste ma è un premio per il rischio, non un vantaggio distinguibile da zero a un anno
  (capitolo H).
- Un broker diverso non cambia il risultato: le tasse di borsa e lo spread, uguali per tutti, pesano quanto o più della
  commissione; togliere tutta la commissione sposta i netti di circa un decimo di punto base (sezione 8.12, blocco A).
- Un capitale maggiore non cambia il risultato: il contratto intero costa meno per dollaro di nozionale, ma una frazione
  di punto base (sezioni 8.8, 8.10 e 8.11).
- L'unica regola che ha passato un criterio, il lungo con rischio regolato sull'S&P 500 (oro al limite), è esposizione al
  mercato, non un vantaggio; non è eseguibile come certificata con 10 000-15 000 franchi (sezione 8.3).
- Ogni numero positivo che resta è una misura o una descrizione: 22 righe passano la correzione cumulata, e sono tutte
  misure del momento in cui arriva un movimento o della volatilità.

**Cosa non sappiamo** (la domanda è aperta, ma si potrebbe rispondere con più dati, più tempo o più budget; per ogni
linea la mappa dice quanto costerebbe):

- Se i volumi degli scambi aggiungono verso al micro Nasdaq a 5 minuti: la potenza era 62 %, ma i dati costavano 630-1 265
  dollari contro 20 euro e l'acquisto non è stato autorizzato (linea M1-V5v).
- Se un effetto piccolo esiste nelle strategie con potenza inferiore al 60 %: 40 linee (appendice H, stato «non
  esaminabile»). Non sono smentite, sono **non rilevabili** con 5 anni di dati e con la soglia cumulata.
- Che cosa dicono i periodi chiusi: il 2024-2025 (già toccato da prove vicine) e il periodo dal 28/09/2025, aperti solo
  con l'autorizzazione scritta dell'autore; il secondo è stato letto una volta il
  22/12/2026 per la regola semplice del «quando» (appendice K, errata 93).
- Come si comportano le opzioni a un giorno con prezzi veri, sugli indici e sull'oro: non sono state comprate perché ne
  servirebbero circa 80 anni; una prova descrittiva su un solo mercato costerebbe circa 16-18 dollari nello scenario centrale, da confermare con un preventivo vero.
- Gli effetti di strategie che il progetto non ha provato per scelta dell'autore (sedici esclusioni, appendice H e sezione
  8.12).

**Cosa non si può sapere con questi mezzi** (l'informazione manca nei dati, nel tempo o nella scala, e nessun budget da
privato la comprerebbe):

- Se un vantaggio **piccolo** (qualche decimo di punto base per operazione) esiste su un solo mercato: servirebbero
  decine o centinaia di anni di storia con la stessa struttura di mercato (per un effetto di 0,03-0,2 punti base servirebbe
  un effetto da 14 a 700 volte più grande, o un numero di segnali di ordini di grandezza maggiore).
- Se esistono vantaggi che dipendono dalla velocità o dalla scala: libro degli ordini completo, alta frequenza sotto il
  secondo, tariffe da membro di borsa (vicinanza ai server a 42 microsecondi contro i 113 millisecondi di un privato).
- Gli eventi di coda e di controparte (fallimento o blocco di una borsa cripto, depeg, chiusura forzata): nessun dato li
  misura in un conto storico.
- Se il «quando» funzionerà domani: l'esame è stato aperto una volta ed era già vicino a prove fatte; il verdetto resta
  un'ipotesi di ricerca.
- Gli agenti che operano sulle notizie: una prova sul passato misura la memoria del modello, serve una prova in avanti
  per anni.

**La conclusione dello studio, in una frase.** Con i mezzi di un privato, fino a 250 000 franchi e con i broker
accessibili a un residente svizzero, **non è stato trovato nessun vantaggio netto**. Il «No» regge. Per ciò che resta non
provato, o l'informazione per provarlo non c'è nei dati, o la potenza è sotto il 60 % (40 linee), o servono dati,
permessi o tempo fuori portata (18 linee). L'unica linea con potenza ≥ 60 % (i volumi degli scambi a 5 minuti, 62,1 %)
è fuori per il tetto di spesa (20 euro contro 630-1 265 dollari) e per l'esclusione decisa dall'autore il 26/11; la
clausola sigillata prima scatta, e lo studio si riapre solo con un dato nuovo o un cambiamento di costi documentato (sezione 8.11).

---

## 9. Il caso dell'uso del futuro (31/08/2026)

### 9.1 Che cosa è successo

Il simulatore storico della catena LSTM sceglieva la barra d'ingresso guardando la sua **chiusura** e poi comprava al
suo **prezzo d'apertura**. In una barra di un minuto l'apertura precede la chiusura di 59 secondi: il sistema pagava un
prezzo che, nel momento in cui avrebbe dovuto pagarlo, era deciso da un'informazione che ancora non esisteva. Non era un
caso limite: accadeva su ogni operazione. Su un'operazione certificata di giugno il segnale nasceva alle 13:53, la
conferma arrivava dalla chiusura delle 13:54, e l'ingresso avveniva all'apertura delle 13:54 [N100].

### 9.2 Quanto valeva

Sui 13 mesi del certificato, rigiocati al bit, le quattro varianti d'ingresso danno [N100]:

| variante d'ingresso | totale | mesi positivi su 13 |
|---|---|---|
| quella del certificato (con l'uso del futuro) | +24,06 % | 11 |
| immediata, come faceva il sistema dal vivo | −13,16 % | 6 |
| causale, barra dopo la conferma | −21,84 % | 4 |
| ordine limite alla soglia (causale ed eseguibile) | −14,22 % | 5 |

Il vantaggio d'esecuzione valeva circa 0,020 % per operazione contro un margine netto di 0,010 %: il doppio dell'intero
guadagno. Ritarare le uscite non lo recuperava: su 36 combinazioni di obiettivo, arresto e tempo massimo la migliore
causale restava −14,22 % [N100]. Una verifica avversaria successiva ha rimisurato il difetto a +0,01998 % per operazione
su 2 095 operazioni contro un margine netto di +0,01148 %, cioè 1,74 volte il margine intero [N104]. Dopo il ricalcolo
con i costi ufficiali del 09/10 il totale con l'uso del futuro diventava +19,27 % e la variante con ordine limite
−19,0 % [N102]. I guadagni pubblicati internamente prima del ritiro, da +34,4 % a +88,8 % secondo l'asset, sono stati tutti ritirati
[N107].

### 9.3 Come è stato scoperto, e perché nessun controllo l'aveva visto

Il difetto spiegava perché il sistema dal vivo, che le barre future non le ha, divergeva dal simulatore. Le fonti
conservate descrivono il difetto e la sua misura in dettaglio; l'autore ha partecipato di persona alla scoperta,
confrontando la simulazione dal vivo con il backtest (fonte: dichiarazione dell'autore, sezione 10.5). È chiaro invece perché i controlli esistenti non l'avevano visto:

- il controllo di parità fra il sistema dal vivo e il simulatore confrontava solo il minuto e il lato delle operazioni,
  con un minuto di tolleranza, mai i prezzi o il guadagno: passava 197 volte su 197 mentre gli ingressi differivano di
  1,3-2,5 punti [N101];
- il controllo del «punto fisso», due strade indipendenti verso lo stesso numero, passava perché l'uso del futuro stava in
  tutte e due: aveva dato esito positivo per settimane su certificati che lo contenevano;
- i test di causalità coprivano i filtri di selezione, non la barra d'ingresso.

### 9.4 Che cosa ha cambiato

Il caso ha cambiato il progetto più di qualunque risultato. I certificati sono stati ritirati e marcati, non cancellati.
La verifica avversaria del 08/09 ha dichiarato non validi i certificati di produzione sia dell'oro sia del bitcoin: solo 2
dei 18 spazi di risultati si potevano ricostruire come prova causale, ed erano entrambi negativi; i numeri ritirati erano
circa venti e non quattro, e quattro verdetti precedenti si rovesciavano [N103]. Delle famiglie scartate mentre la misura
era rotta, 16 erano scarti validi, 11 andavano rifatte e 5 avevano prove insufficienti; l'unica modifica adottata in
quel periodo, un'uscita graduata, era stata adottata su un margine di +0,97 punti sopra la propria ipotesi nulla, contro
un uso del futuro che valeva 43 volte quel margine [N105] [N106]. La catena LSTM è stata spenta con un interruttore di
configurazione, non cancellata.

Ne sono nati la regola di causalità della sezione 6.4 con i suoi quattro corollari, i quattro cancelli d'integrità
eseguiti prima di ogni conto (modalità d'ingresso dichiarata, impronta delle etichette, dimensionamento dichiarato
uguale a quello effettivo, nessuna operazione con ingresso non successivo al segnale) [N21], e indirettamente tutto il
resto del metodo: il sistema a tre ruoli è di dieci giorni dopo [N19] [N22]. Ciò che non era contaminato era il modello a monte
dell'esecuzione, che rimisurato si è rivelato un rilevatore di volatilità: dopo un segnale il mercato si muoveva circa il
38 % più del normale, ma senza un verso [N117]. Sapeva quando, non da che parte: la stessa conclusione a cui la pipeline
pulita sarebbe arrivata due mesi dopo, con altri mezzi (sezione 8.2).

---

## 10. Minacce alla validità

### 10.1 Dati già letti

Nessun guadagno di questo studio è confermato su dati intatti (la regola semplice del «quando», che non misura guadagni, è
stata confermata in dicembre su 4 mercati su 7: appendice K): l'unico che ha passato una conferma su un periodo mai
letto, il carry R3.4 sul 1990-2009, ha fallito la seconda sul 2022-2025 (sezione 8.7) [N159]. L'esame 2024-2025 non è stato aperto dalla pipeline
finale fino alla chiusura; il 24/11 è stato aperto una volta per il solo modello del quando (sezione 8.9), e i suoi
verdetti positivi restano ipotesi di ricerca proprio perché l'esame non è vergine: le campagne del 13-22/10 hanno usato il periodo 2020-01 → 2025-09 come prova; le verifiche al
bit leggono file che arrivano al 2025-09-26; due esposizioni accidentali (file del broker con righe del periodo chiuso,
file di opzioni scaricati per errore) sono state scartate prima dell'uso [N40] [N108]; una terza, la data e il prezzo
di una barra del 28/03/2024 stampati per nove file durante un controllo, è descritta nelle errata (voce 70). Gli anni 2019-2023 sono stati
guardati da ogni prova. I dati giornalieri dell'S&P 500 e dell'oro sono stati letti fino al 04/09/2026 per il sistema
lento, e la parte giugno-agosto del suo periodo tenuto da parte era già stata vista sull'oro e sul bitcoin da due analisi
esterne di file della catena LSTM [N108]. Anche i costi della sezione 5b toccano quel periodo: sono mediane di quote del
2024-09-27 → 2025-09-26, dentro l'esame 2024-2025 [C243]. Sono quote e tariffe, non rendimenti, ma va detto. Anche due
delle 14 righe che passavano la correzione cumulata alla chiusura misurano un periodo che entra nell'esame, dal
2023-01-01 al 2024-06-30 [N128]. Il piano della prova d'esame elenca 15 lavori che avevano già toccato il periodo sui
suoi tre mercati, tre dei quali molto vicini al quando [N186]. La conseguenza era che l'esame si poteva ancora usare,
ma solo sapendo che non era vergine; dopo la prova del 24/11 è aperto per il quando, e una prova nuova del quando su
quegli anni non sarebbe più fuori campione. Verso, ampiezza, guadagno e sistema non vi sono mai stati misurati dalla
pipeline.

### 10.2 Regole cambiate durante il percorso

Il metodo è stato costruito mentre si faceva la ricerca. La soglia di potenza esiste dal 10/09; i costi ufficiali dal
09/10; il registro unico dal 16/10; la correzione cumulata per sottostante dal 26/10 come informazione e dall'11/11 come
cancello; le impronte dei canarini nel piano dal 12/11 [N36] [N26] [N28] [N52] [N55]. Le campagne di agosto e settembre
sono state giudicate con regole più deboli di quelle di novembre, e i loro esiti sono trascritti, non rifatti. Ci sono
stati anche cambi espliciti di metro, dichiarati per iscritto dall'autore: il sistema completo su MNQ è stato giudicato
con una sola prova al 5 % e con il cumulato solo come informazione, e la prova è stata eseguita sotto la soglia di
potenza per ordine scritto [N3]. Nessuno dei cambi ha prodotto un passaggio, ma la direzione dei cambi conta: un metro
che si allenta dopo i risultati negativi è una minaccia anche quando non produce un falso positivo. È cambiato anche il
metro della potenza: nell'ultima campagna, sulle informazioni diverse dal prezzo, l'effetto pubblicato è stato ridotto
al 42 %, una scelta più prudente delle precedenti; senza quella riduzione la prova composita sarebbe stata a cavallo
della soglia [N11].

### 10.3 Potenza bassa

Molti esiti negativi sono «non rilevato», non «falso». Nella campagna delle tredici famiglie di regole, su 1 127 celle
273 sono smentite e 854 non rilevabili (842 più 12 che non hanno mai aperto una posizione, errata 95) [N109]; nella prova «dal quando al sistema» 354 righe di verso su 372 erano senza
potenza, e per il piano la prova non chiude nessuna idea [N110]; il sistema completo su MNQ aveva potenza dell'8 % [N3].
Questi esiti non dicono che l'effetto non c'è: dicono che, se c'è ed è piccolo, questi dati non bastano per vederlo dopo
i costi. In più, gli effetti della letteratura usati per la potenza sono stati raccolti dall'agente proponente, e la
potenza vale quanto quelle letture.

### 10.4 Registro incompleto prima del 29/08

Il registro comincia il 29/08/2026 e non contiene il lavoro precedente, che ha solo rapporti; quei rapporti dipendono
quasi tutti dalla catena con l'uso del futuro e i loro totali non sono ottenibili. Anche dopo il 29/08 il registro non è
completo: alcune prove sono contate in una famiglia ma non elencate una per una (434 sotto-prove in 47 voci), e due
campagne sono rimaste fuori (un «triangolo» di 20 celle e una prova del quando e del quanto con 405 prove in soldi)
[N111] [N113]. Le 93 226 configurazioni cercate prima del registro non entrano in nessun N [N54]. Ne segue che gli N
cumulati sono limiti inferiori: il numero vero di tentativi è più alto, e quindi le soglie vere sarebbero più severe. I
conteggi per sottostante seguono i nomi esatti degli strumenti: le righe sui tre sottostanti principali sono almeno
4 740 delle 7 394 [N114].

### 10.5 Decisioni prese da agenti

Proposte, codice, corse, ricalcoli, revisioni e documenti sono stati prodotti da agenti, e una parte delle scelte di
metodo minori è stata delegata a loro con la regola dell'opzione più prudente. La sezione 7 mostra che gli agenti hanno
sbagliato e che spesso l'errore è stato trovato dopo. Il validatore non è una replica esterna. La separazione dei ruoli
è in parte imposta dal codice e in parte solo dal contesto. Alcuni verdetti sono stati emessi su un modello di ripiego.
I documenti registrano i mandati e le decisioni dell'autore; che cosa l'autore abbia verificato di persona è detto nella
dichiarazione dell'autore qui sotto, che dalla versione 2.1.2 (28/11/2026) fa parte del rapporto.

> **Dichiarazione dell'autore (28/11/2026)**
>
> Questo lavoro è stato svolto da me, Dennis Gallicchio, senza finanziamenti né legami con i broker o i fornitori di dati citati. Ho progettato io la struttura del progetto: cartelle, regole, documentazione e organizzazione degli agenti. Nella prima fase ho controllato di persona il codice. In seguito, una volta stabilite regole e ruoli, gran parte del codice, delle analisi e dei testi è stata prodotta da agenti di intelligenza artificiale (Claude) sotto la mia direzione, e la verifica è stata affidata a ruoli separati, il validator con codice proprio e il revisore-critico, come descritto nel metodo. Ho deciso obiettivi, riaperture e ogni acquisto. Ho partecipato di persona alla scoperta dell'errore di uso del futuro, confrontando la simulazione dal vivo con il backtest. Lo studio non è un consiglio d'investimento.

### 10.6 Verificabilità solo interna

Quasi tutto ciò che regge i numeri di questo rapporto è privato: il codice delle campagne e dei validatori (pubblico è
solo quello delle due fasi principali, che senza i dati non si riesegue), i dati di mercato, i piani sigillati, i file a cui rimandano le etichette. Da questo repository si ricalcolano solo i conteggi del
registro (appendice E). I piani sigillati hanno 93 file di sigillo con l'impronta e l'ora, 86 alla chiusura del 22/11
più i 4 della prova d'esame, i 2 del Progetto 2 e la clausola del 26/11 [N51] [N185] [N199], ma il testimone della
data è il commit git del repository privato: non c'è una marca temporale esterna. Un elenco pubblico completo dei sigilli
non esiste: 53 dei 71 riassunti in `reports/` riportano l'impronta del piano sigillato, ma ogni file di sigillo nomina
il percorso privato del piano che sigilla, e i piani non si pubblicano [N148]. Il
validatore ricalcola con codice proprio, ma è un agente dello stesso progetto (sezione 7.2). La verifica di questo
studio è quindi interna: un lettore esterno può controllare il registro e i suoi conteggi, non i numeri dei singoli
risultati.

### 10.7 Costi che il modello non contiene

Il costo modellato comprende commissioni, tariffe e spread. Non comprende lo scivolamento oltre lo spread (sezione 5b),
gli abbonamenti ai dati in tempo reale, il cambio fra dollari e franchi, le tasse e la latenza fra il segnale e
l'ordine. Sono costi che un privato pagherebbe, e tutti nello stesso verso: alzerebbero il costo, non lo abbasserebbero.

### 10.8 Che cosa copre il negativo, e che cosa non è mai stato provato (aggiunta della versione 2.3.0)

Questa nota restringe alcune frasi delle versioni precedenti. Non aggiunge prove né conclusioni.

1. **Tecniche mai provate e finora non elencate.** L'elenco di ciò che non è stato provato era incompleto. Fino alla
   chiusura non sono mai state provate come regole, e per loro non esiste un calcolo di potenza: la falsa rottura (il prezzo
   supera un estremo e poi richiude dentro il range), in tutte le sue forme con un nome (Turtle Soup, spring e upthrust di
   Wyckoff); la Candle Range Theory; order block, fair value gap e liquidity sweep; gli ingressi sul massimo e minimo del
   giorno o della settimana prima con rientro nel range; le figure di candela come regole a sé. Le barre per calcolarne la
   maggior parte erano in casa. Le prove più vicine sono diverse: 39 celle esplorative che entrano contro la rottura appena
   avviene, senza aspettare la chiusura dentro; gli ingressi contro il prezzo vicino al massimo o al minimo di sessione; 25
   variabili di candela date a un modello, solo sull'oro. In dicembre 2026 una forma della falsa rottura è stata provata,
   con esito «provata, no» (appendice K, punti 6 e 13); le altre tecniche dette qui restano mai provate.
2. **«Ogni linea chiusa» riguarda la mappa di copertura.** Le 112 linee sono quelle scritte da questo studio, non tutte le
   tecniche conosciute. La chiusura è una decisione presa con una regola scritta; per una tecnica che non sta sulla mappa
   non è una prova.
3. **Molti «0 passano» non sono smentite.** Nelle tredici famiglie di regole la maggior parte delle celle non era
   rilevabile, comprese tutte le 78 della rottura del range d'apertura. Nella prima prova giornaliera di direzione su cripto
   e oro 30 celle su 42 non erano rilevabili. «Non passa» va letto con la potenza accanto.
4. **Il criterio delle tredici famiglie era quasi irraggiungibile.** Il p più piccolo possibile con 1 000 repliche (circa
   0,001) è sopra la prima soglia di Benjamini-Hochberg (circa 0,00009): servivano almeno 12 celle insieme al minimo, e ce
   n'erano 7. Lo Sharpe deflazionato più alto era 0,023, contro lo 0,95 richiesto.
5. **Direzione come informazione e direzione come guadagno sono due domande.** Nessuna prova di direzione si è avvicinata
   alla soglia cumulata sul pagare il costo. Contro una moneta, quattro celle dell'oro a 15 e 30 minuti (51,5-51,8 % di versi
   giusti) stanno sotto quella soglia. Sono lontane dalla quota che serve per pagare il costo.
6. **Il periodo di conferma.** «Mai letti» riguarda i file comprati per la conferma, fino al 22/12/2026. Altre campagne hanno
   usato altri dati che cadono nello stesso periodo di calendario (errata 93).
7. **Il conto dei p.** Le 4 117 righe con un p comprendono valori messi a 1 per convenzione, per celle non eseguite, non
   misurabili o senza posizioni, e per righe informative. Rendono la correzione più severa; non sono misure.
8. **Le 192 celle di direzione sull'oro** ne comprendono 12 che usavano un indicatore guasto (errata 44). Quelle 12 sono non
   provate, non smentite.

---

## 11. Chi guadagna e perché

Chi guadagna in modo ripetuto, e grazie a che cosa? La sezione riporta che cosa dicono gli studi consultati, senza
estenderli oltre il loro campione. Per ogni vantaggio indica se le fonti lo collocano alla portata di un privato; quando
le fonti non lo dicono, lo scrive.

### 11.1 I privati persistenti

Un gruppo piccolo di privati guadagna in modo ripetuto. Fra i day trader di Taiwan, i 500 migliori di un anno guadagnano
anche l'anno dopo 37,9 punti base al giorno al netto delle commissioni; ma meno dell'1 % dell'intera popolazione dei day
trader riesce a ottenere in modo prevedibile e affidabile rendimenti anomali positivi al netto delle commissioni
(Barber, Lee, Liu e Odean, 2014). Coval, Hirshleifer e Shumway (2021) documentano una performance superiore persistente in un sottoinsieme
di investitori individuali: chi sta nel decile migliore nella prima metà del campione ottiene poi rendimenti corretti
per il rischio di circa il 6 % l'anno; i rendimenti non si limitano ai titoli su cui quegli investitori potrebbero
avere informazioni privilegiate, anche se gli autori non escludono che riflettano premi per il rischio condizionali.

Le fonti suggeriscono anche *dove* sta il vantaggio di alcuni privati. Ivković e Weisbenner (2005) trovano che le
famiglie preferiscono le società vicine e ottengono dalle partecipazioni locali un rendimento annuo aggiuntivo del
3,2 % rispetto a quelle non locali, più alto fra i titoli fuori dall'S&P 500, dove l'asimmetria informativa fra
investitori locali e lontani può essere maggiore. È un vantaggio di conoscenza, su azioni, non su future. Per contro, Barber, Lee, Liu e Odean (2009) attribuiscono quasi tutte
le perdite dei privati agli ordini aggressivi: chi prende la liquidità paga.

### 11.2 Market maker e operatori ad alta frequenza

Il secondo gruppo è quello degli intermediari elettronici. Menkveld (2013) descrive un
grande operatore ad alta frequenza (*high-frequency trader*, HFT) che perde sulle posizioni in inventario ma guadagna
sullo spread denaro-lettera: in entrambi i mercati in cui opera, quattro scambi su cinque sono passivi, cioè sono altri
a colpire le sue quotazioni; la sua performance, aggiunge l'autore, è molto sensibile alle ipotesi sul costo del
capitale. Brogaard, Hendershott e Riordan (2014) trovano che gli HFT negoziano nella direzione delle variazioni
permanenti dei prezzi con gli ordini che prendono liquidità, che i loro ordini che offrono liquidità subiscono invece
selezione avversa (*adverse selection*), e che la direzione dei loro scambi predice i prezzi su orizzonti di secondi.

Il vantaggio decisivo, in questi studi, è la velocità relativa. Baron, Brogaard, Hagströmer e Kirilenko (2019), su azioni
svedesi, trovano che le differenze di latenza relativa spiegano grandi differenze di performance
fra le società HFT e che chi migliora il proprio rango di latenza grazie alla co-locazione (*colocation*) migliora i
risultati. Nella versione di lavoro del 2017 gli autori aggiungono che il settore è concentrato in poche società, che la
concentrazione dei ricavi non diminuisce nel campione e che i nuovi entranti sono di solito più lenti, guadagnano meno e
lasciano più spesso il mercato. Budish, Cramton e Shim (2015) spiegano perché: ad alta frequenza le correlazioni si
rompono e lasciano opportunità di arbitraggio meccaniche; la corsa alla velocità (*arms race*) è, per gli autori, il
sintomo di un difetto del libro degli ordini continuo.

### 11.3 Fondi e CTA

Per i gestori professionali la distinzione decisiva è fra rendimento lordo e netto. Fama e French (2010) trovano che i
costi elevati della gestione attiva si traducono intatti in rendimenti più bassi per gli investitori e che pochi fondi
producono rendimenti attesi sufficienti a coprire i propri costi; aggiungendo le spese, emergono invece fondi con
performance superiore e inferiore. Sui consulenti di trading su materie prime (*commodity trading advisors*, CTA),
Bhardwaj, Gorton e Rouwenhorst (2014) trovano che dal 1994 al 2012 i rendimenti in eccesso al netto delle commissioni
non sono significativamente diversi da zero, mentre al lordo sono stati del 6,1 %: i gestori hanno trattenuto la
performance in commissioni, e i CTA non mostrano alfa rispetto a strategie semplici sui future di dominio pubblico.
Hurst, Ooi e Pedersen (2017) riportano la strategia di tendenza anche al netto di commissioni ipotetiche del 2 % più il
20 % dei profitti, ma su 67 mercati e con costi stimati con molta incertezza.
Chi guadagna in modo ripetuto, qui, è spesso il gestore che incassa le commissioni, non necessariamente il suo cliente.

### 11.4 Fornitura di liquidità e premi per il rischio

Una parte dei guadagni ripetuti è un compenso per un servizio o per un rischio. Grossman e Miller (1988) modellano la liquidità come incontro fra domanda e offerta di immediatezza: i market
maker la offrono con la loro presenza continua e accettando il rischio fra l'arrivo del compratore e quello del
venditore, e nel lungo periodo il loro numero si adegua finché domanda e offerta si eguagliano. Nagel (2012) interpreta
i rendimenti delle strategie azionarie di inversione a breve come rendimenti della fornitura di liquidità, che salgono
nei periodi di tensione, coerentemente con intermediari vincolati finanziariamente. Sui future su materie prime, Kang,
Rouwenhorst e Tang (2020) trovano che le variazioni di posizione a breve sono guidate soprattutto dalla domanda di
liquidità dei trader non commerciali, quelle a lungo dalla domanda di copertura dei commerciali, e che i due premi
spingono i rendimenti attesi in direzioni opposte: in questa lettura, chi chiede liquidità a breve la paga a chi la
offre. Moskowitz, Ooi e Pedersen
(2012) trovano che gli speculatori guadagnano dal momentum in serie storica a spese di chi si copre, e Koijen,
Moskowitz, Pedersen e Vrugt (2018) che le strategie di carry sono esposte ai rischi di recessione, liquidità e
volatilità.

Sul piano teorico, Grossman e Stiglitz (1980) descrivono un «grado di disequilibrio di equilibrio»: i prezzi riflettono
solo in parte l'informazione di chi la raccoglie, così che chi spende risorse per ottenerla riceve un compenso.
Shleifer e Vishny (1997) ricordano che quasi ogni arbitraggio richiede capitale ed è rischioso.

### 11.5 Quali vantaggi, e per chi

La terza colonna riporta che cosa dicono le fonti sull'accesso di un privato; dove tacciono, lo dichiara.

| vantaggio | chi lo ha, secondo le fonti | alla portata di un privato? | fonte |
|---|---|---|---|
| velocità relativa (latenza, co-locazione) | società HFT; ricavi concentrati nelle più veloci | no: secondo le fonti conta il rango di latenza, e i nuovi entranti più lenti guadagnano meno ed escono più spesso | Baron et al. (2019; versione di lavoro 2017); Budish et al. (2015); Aït-Sahalia et al. (2026) |
| fornitura di liquidità (incasso dello spread) | market maker e HFT con ordini passivi | le fonti non lo misurano per i privati; indicano che chi prende liquidità perde e che anche gli ordini passivi degli HFT subiscono selezione avversa | Menkveld (2013); Brogaard et al. (2014); Barber et al. (2009); Grossman e Miller (1988) |
| dati del flusso degli ordini e del libro | operatori ad alta frequenza, ricercatori con dati di quotazioni e transazioni | le fonti non dicono se un privato possa acquistarli; l'orizzonte in cui predicono è di secondi | Sirignano e Cont (2019); Brogaard et al. (2014) |
| costi di esecuzione e commissioni bassi | istituzioni | le fonti non misurano i costi di un privato sui future CME (sui future di Taiwan sono più di metà della perdita netta dei day trader: Kuo e Lin 2013, sezione 4.6); documentano che i privati perdono soprattutto con gli ordini aggressivi e che le istituzioni guadagnano | Barber et al. (2009); Novy-Marx e Velikov (2016) |
| capitale e diversificazione su decine di mercati | gestori di future e CTA | le fonti studiano 58-67 mercati e non dicono se il risultato si ottenga con un conto piccolo; ricordano che l'arbitraggio richiede capitale | Moskowitz et al. (2012); Hurst et al. (2017); Shleifer e Vishny (1997) |
| premio per il rischio (momentum, carry, copertura altrui) | speculatori che si assumono il rischio degli hedger | in principio sì, ma come compenso per rischi di recessione, liquidità e volatilità, non come guadagno sicuro | Moskowitz et al. (2012); Koijen et al. (2018); Kang et al. (2020) |
| conoscenza locale o di settore | alcuni investitori individuali | sì, per alcuni privati, su azioni di società piccole e vicine; le fonti non la studiano sui future su indici o sull'oro | Ivković e Weisbenner (2005); Coval et al. (2021) |
| abilità persistente nel day trading | meno dell'1 % dei day trader studiati | sì, ma rara; le fonti non dicono come riconoscerla in anticipo | Barber et al. (2014); Barber et al. (2020) |
| commissioni di gestione | gestori di fondi e CTA | non è un vantaggio di trading: è il ruolo di chi gestisce denaro altrui | Bhardwaj et al. (2014); Fama e French (2010) |

### 11.6 Che cosa le fonti non dicono

Nessuno degli studi consultati riguarda un privato che negozia micro future CME con un conto di 10-15 mila franchi
[N35] (Ferko, Mixon e Onur 2024, sezione 4.6, comprendono i micro, ma senza le operazioni chiuse in giornata). Le
fonti non dimostrano che a un privato sia precluso ogni margine: un gruppo piccolo e persistente esiste, fra i day
trader di Taiwan come fra gli investitori individuali studiati da Coval,
Hirshleifer e Shumway (2021). Nell'insieme, però, nelle fonti consultate i guadagni
ripetuti si accompagnano per lo più a vantaggi che non dipendono dalla sola abilità di previsione su dati di prezzo pubblici: velocità,
ruolo di intermediario, capitale e diversificazione, costi bassi, conoscenza specifica, oppure l'assunzione esplicita
di un rischio che qualcun altro paga per cedere.

### 11.7 Costi, velocità e capitale: la distanza in ordini di grandezza

Le sezioni precedenti dicono chi guadagna. Questa mette accanto, in ordini di grandezza, le condizioni di un privato
come quello dello studio e quelle che listini pubblici e studi riservano a membri della borsa e operatori ad alta
frequenza. Le grandezze di una stessa riga non sono sempre la stessa misura: il fattore indica una distanza, non un
rapporto esatto.

| voce | privato (questo studio) | istituto | fattore | fonte |
|---|---|---|---|---|
| tariffa di borsa, micro indici, per lato | tariffa da non membro, 0,35 $ (sezione 5.3) [N43] | 0,08 $ per membri e società membro | circa 4 | CME (2026a) |
| tariffa di borsa, E-mini, per lato | 1,38 $ da non membro | 0,40 $; con lo sconto di volume più alto, 0,15 $ netti | da 3,5 a circa 9 | CME (2026a) |
| commissione IBKR, micro | primo scaglione (fino a 1 000 contratti al mese), sezione 5.3 | 0,10 $ oltre 20 000 contratti al mese | 2,5 | IB UK (2026a) |
| commissione di un istituto | — | non trovata in fonti pubbliche | — | — |
| rete fino a Chicago | Zurigo-Chicago, andata e ritorno fra server: mediana circa 113 ms | collegamento diretto in Aurora: 42,4 µs (dato del fornitore) | circa 10³ | WonderNetwork; Databento |
| aggiornamento dei dati | istantanee ogni 250 ms dall'API del broker | gare di latenza: durata modale 5-10 µs | da 2,5 a 5 × 10⁴ | IBKR, documentazione TWS API; Aquilina et al. (2022) |
| orizzonte delle decisioni | barre di un minuto | stesse gare, 5-10 µs | circa 10⁷ | Aquilina et al. (2022) |
| dati di mercato, al mese e per borsa | non professionale, primo livello: 1,55 $; profondità: 12,10 $ | terminale professionale: 134,50 $; uso automatico per conto proprio: da 609 a 3 640 $ | da circa 90 a circa 2 300 | CME (2026b) |
| margine iniziale, Nasdaq-100 | MNQ: 2 778 $ in giornata, 3 969 $ di notte | NQ: 27 781 $ e 39 687 $ | 10 | IBKR (2025) |

Sulle tariffe la distanza è reale ma piccola: la borsa chiede a un non membro circa quattro volte la tariffa di un
membro sui micro indici, e IBKR scende a 0,10 dollari solo oltre 20 000 contratti al mese. Il listino della borsa
avverte di essere una guida, non una norma. Quanto paghi un istituto al proprio broker non è stato trovato. Anche sul
micro petrolio la tariffa da non membro è il doppio di quella da membro (CME, 2026). Le fonti della sezione 11.2 non
confrontano tariffe e spread: come vantaggio decisivo indicano la velocità.

Sulla velocità la distanza è di tre o quattro ordini di grandezza, e di sette se si guarda all'orizzonte delle
decisioni. Aquilina, Budish e O'Neill (2022) trovano, sulle azioni del FTSE 100, gare frequentissime, di 5-10
milionesimi di secondo nel caso più comune, vinte o perse per oltre l'80 % da sei società. Sul future S&P 500 e sul
suo ETF, Budish, Cramton e Shim misurano una durata mediana delle occasioni di arbitraggio scesa da 97 millisecondi nel
2005 a 7 nel 2011, e un'andata e ritorno Chicago-New Jersey di 8,5 millisecondi su microonde (versione di lavoro del
2013). Da Zurigo, la sola rete fino a Chicago costa circa 113 millisecondi di andata e ritorno, prima di qualunque
elaborazione. La latenza di un ordine attraverso l'API del broker non è stata trovata in una fonte verificabile. Lo
studio non ha provato strategie che richiedano di eseguire sotto il secondo.

Dati e capitale allargano la distanza. Fra il primo livello per un non professionale e la licenza per l'uso automatico
per conto proprio passano due o tre ordini di grandezza, e le tariffe di co-locazione non sono state trovate. Il
contratto grande costa meno in proporzione al nozionale (sezione 5b), ma un solo NQ chiede di notte 39 687 dollari di
margine iniziale nella pagina IBKR del 19/11/2025, dieci volte un MNQ; la pagina di IB UK letta il 22/11/2026 (IB UK, 2026b) dà
46 373 e 4 637 dollari, con lo stesso rapporto. Con 15 000 franchi un NQ non entra, a meno che un franco valga più di
circa 2,65 dollari con i primi valori o circa 3,09 con i secondi. I margini cambiano spesso; il capitale per famiglia è nella
sezione 8.8.

---

## 12. Lezioni

### 12.1 Lezioni per chi fa ricerca con agenti

1. **Separare i ruoli, e sapere che cosa la separazione non fa.** La separazione fra chi scrive il piano, chi esegue e
   chi valida ha trovato molti errori; ma li ha trovati dopo. Le regole che contano vanno imposte dal codice (impronte dei
   canarini nel piano, controllo dei costi in testa, maschera dei dati chiusi, errore duro se il commit cambia durante una
   corsa), non affidate al contesto.
2. **Il validatore deve ricalcolare, non rileggere.** Fra gli errori dell'elenco numerato della sezione 7.3, quelli di
   cui si sa chi li ha trovati sono venuti per lo più da ricalcoli fatti con codice proprio, a partire dai grezzi (per
   alcune voci l'elenco non lo dice; nel registro degli agenti di settembre 10 righe con lo scopritore noto vengono da
   altri ruoli o da un test, e per le altre il mezzo non è scritto); che cosa avrebbe trovato una semplice rilettura del rapporto non è stato
   provato.
3. **I documenti lunghi si allungano in coda.** Due perdite di testo (voci 54 e 55) sono venute da riscritture intere
   fatte da un agente; un controllo meccanico che il testo di prima resti identico costa poco.
4. **Ogni numero con la sua fonte.** Un numero senza il comando che lo ricalcola si deforma da un documento all'altro;
   per la stessa ragione questo rapporto dà un'etichetta di fonte a ogni numero che viene da un risultato del progetto
   (le regole sono nel riquadro in testa), verificabile da fuori solo in parte (sezione 10.6). Anche così non basta da
   solo: una verifica del validatore del 21/11, a contesto vuoto, ha trovato numeri rimasti senza etichetta e alcuni
   diversi dalla fonte, e le correzioni sono registrate nel file di accompagnamento.
5. **Le decisioni che contano restano alla persona.** Acquisti, apertura dei dati chiusi, soldi, chiusure: gli agenti
   possono preparare la decisione, non prenderla.

### 12.2 Lezioni per chi fa trading sistematico da privato

1. **Fissare prima un tetto di tempo e di spesa.** Questo progetto si è chiuso con una regola scritta prima solo alla
   fine, dopo chiusure dichiarate e riaperte (05-06/10 e 16/11 e, dopo la clausola del 19/11, 24/11, 26/11 e 27/11; sezione 8.5). Un tetto fissato all'inizio, in mesi e in denaro, e una regola di
   chiusura scritta prima delle prove avrebbero posto prima la domanda della chiusura; quale risposta avrebbero dato non
   si può verificare. Il progetto, del resto, non ha contabilizzato né il tempo né la spesa (sezione 7.5).
2. **Contare tutte le prove.** Ogni variante provata e scartata alza la soglia di quella successiva. Chi non le conta
   sopravvaluta sempre l'ultima.
3. **Controllare il prezzo d'ingresso prima di tutto il resto.** Il difetto più costoso del progetto valeva il doppio
   del margine ed era un minuto di differenza sul prezzo.
4. **Calcolare la potenza prima dei dati.** Sapere in anticipo che una prova non può vedere l'effetto cercato evita mesi
   di lavoro e acquisti inutili.
5. **Confrontare con il restare semplicemente lunghi.** Molte regole guadagnavano perché il mercato saliva; il confronto
   con l'esposizione semplice, e con ingressi casuali alla stessa ora e volatilità, toglie questa illusione.
6. **Prendere i costi dal listino, non dalla memoria.** Un nozionale calcolato con il prezzo sbagliato aveva gonfiato un
   costo di 11,4 volte [N50].
7. **Il capitale è un vincolo, non un dettaglio.** Con 15 000 franchi la tendenza su un portafoglio di micro si è
   fermata prima dei rendimenti, perché non entravano abbastanza classi di attività [N96], e su altre linee il capitale
   escludeva mercati o orizzonti (sezione 8.8).

---

## 13. Conclusione

Il progetto ha cercato, con un metodo diventato via via più severo, una regola che un privato potesse usare per
guadagnare sui future dopo i costi reali, e non l'ha trovata. Lascia un registro delle prove, un elenco degli
errori, un metodo riusabile e una mappa delle linee che lo studio ha considerato, con il motivo per cui alcune non sono state provate.

### 13.1 Che cosa si può concludere

- Con barre di un minuto e quote al primo livello, ai costi di un privato su contratti micro, nei mercati e negli anni
  studiati, **non è stata trovata nessuna regola direzionale dentro la giornata** che passi il proprio criterio di guadagno
  scritto prima. Non le ha fermate la correzione cumulata, a cui nessuna prova di verso si è avvicinata (sezione 6.5), ma il
  criterio della campagna.
- Ciò che i modelli imparano bene su queste barre è **quando** il mercato si muoverà, e questo è soprattutto orologio e
  volatilità recente. Il verso, dove si vede, è troppo piccolo per pagare i costi.
- Sul periodo d'esame 2024-2025, aperto una volta dopo la chiusura, il modello del quando **regge su dati nuovi** sul
  Nasdaq e sull'S&P 500 (sull'oro la prova non decide), ma lì **batte una regola semplice d'orario più volatilità di meno
  del margine utile**: la lettura sigillata indica quella regola su Nasdaq e S&P 500, non sull'oro, e nessun guadagno è
  stato misurato. Il periodo era già stato toccato da prove vicine: è un'ipotesi di ricerca (sezione 8.9).
- Molti negativi sono **non rilevati con la potenza disponibile**, non falsi: con le soglie cumulate date dal numero di
  prove già fatte sugli stessi anni, un effetto piccolo su quei dati non passerebbe la correzione, con questi mezzi e
  questa potenza.
- L'unica regola certificata è una forma regolata di esposizione al mercato, non un vantaggio, e con il capitale di
  partenza non è eseguibile come certificata.
- L'estensione del 26/11 non ha eseguito nessuna prova: volumi degli scambi, verso a giorni-mesi su storie lunghe e
  contratti interi con più capitale sono stati chiusi quasi tutti per potenza sotto il 60 %, i volumi a 5 minuti per il
  budget dei dati (potenza 62 %), e tre domande perché la loro potenza non si poteva calcolare; la clausola sigillata prima chiude la
  ricerca per ogni capitale fino a 250 000 franchi e per tutti i dati in casa (sezioni 8.10 e 8.11).
- La chiusura totale del 27/11 ha dato uno stato finale anche alle linee rimaste della mappa di copertura: con il broker più economico non cambia niente (le tasse di borsa e lo spread sono uguali per tutti); le opzioni con prezzi veri non si comprano perché la potenza è sotto lo 0,1 %; delle 112 linee della mappa 54 sono provate, 40 non esaminabili e 18 fuori portata, nessuna senza stato. La sezione 8.13 dice che cosa sappiamo, che cosa non sappiamo e che cosa non si può sapere con questi mezzi.
- Un metodo severo, applicato con agenti software, produce risultati ricalcolabili dentro il progetto e un registro
  delle prove, con le lacune dichiarate nella sezione 10.4; la verifica da fuori resta limitata (sezione 10.6), e il
  metodo non produce da solo il rispetto delle proprie regole.

### 13.2 Che cosa non si può concludere

- Che un vantaggio intraday non possa esistere in generale: su altri dati (libro degli ordini completo, scambi al
  millisecondo), altri strumenti, altri costi, altro capitale o altre informazioni la risposta può essere diversa.
- Che le strade non esaminate per potenza siano chiuse dai dati: sono chiuse da una regola scritta.
- Che il sistema lento funzionerà: i suoi numeri sono sulla storia su cui è stato scritto.
- Che il quando sia confermato in modo indipendente: il periodo d'esame era già stato toccato da prove vicine, e i
  verdetti positivi della prova restano ipotesi di ricerca (sezioni 8.9 e 10.1).
- Che gli effetti della letteratura non esistano: questo studio non li ha replicati nelle sue condizioni, che non sono
  quelle dei lavori originali.

---

**Dopo le prove di dicembre 2026 (versione 2.3.0).** L'appendice K non cambia le conclusioni di questa
sezione. Lo studio non ha trovato né un guadagno
costante né un unico sistema automatico che valga sempre; molte prove avevano
poca potenza, quindi questo non dimostra che non si possa. Che le tecniche funzionino a rotazione è un'ipotesi non
provata. La clausola di chiusura non è stata rispettata per quelle prove, e il periodo dal 28/9/2025 è stato letto una
volta per il «quando» (errata 92 e 93).

## Riferimenti bibliografici

Le voci sono state riaperte il 21/11/2026, per lo più nella sola pagina dell'abstract (sezione 4), salvo dove indicato; Holm (1979), Aquilina et al. (2022) e i listini il 22/11/2026; le tre fonti del calcolo di potenza della sezione 8.10 (Arnott e altri, Chordia, Roll e Subrahmanyam, Lempérière e altri) il 26/11/2026; le nove fonti della sezione 4.6 l'1/1/2027; indirizzi, livello di verifica e frasi di riscontro sono in [`RIFERIMENTI_VERIFICATI.md`](RIFERIMENTI_VERIFICATI.md).

- **Arnott, R. D., Clements, M., Kalesnik, V., Linnainmaa, J. T. (2018).** Factor Momentum. Working paper, SSRN 3116974. doi:10.2139/ssrn.3116974. Published as Arnott, R. D., Kalesnik, V., Linnainmaa, J. T. (2023), Factor Momentum, *Review of Financial Studies* 36(8), 3034-3070, doi:10.1093/rfs/hhad006.
- **Asness, C. S., Moskowitz, T. J., Pedersen, L. H. (2013).** Value and Momentum Everywhere. *Journal of Finance* 68(3), 929-985. doi:10.1111/jofi.12021.
- **Aït-Sahalia, Y., Fan, J., Xue, L., Zhu, X. (2026).** How and When Are High-Frequency Stock Returns Predictable? *Management Science* 72(9), 7792-7815. doi:10.1287/mnsc.2022.02435. (La versione di lavoro NBER 30366, 2022, ha come quarto autore Yifeng Zhou; l'articolo pubblicato, secondo il record Crossref depositato dall'editore e la voce «Published Versions» della pagina NBER, consultati il 22/11/2026, ha Xiaonan Zhu.)
- **Aquilina, M., Budish, E., O'Neill, P. (2022).** Quantifying the High-Frequency Trading "Arms Race". *Quarterly Journal of Economics* 137(1), 493-564. doi:10.1093/qje/qjab032.
- **Almeida, Freire, Hizmeri (2025).** 0DTE Asset Pricing. Documento di lavoro (letto nel pdf salvato il 27/11/2026; iniziali degli autori non registrate).
- **Bailey, D. H., Borwein, J. M., López de Prado, M., Zhu, Q. J. (2017).** The Probability of Backtest Overfitting. *Journal of Computational Finance* 20(4), 39-69. doi:10.21314/JCF.2016.322.
- **Bailey, D. H., López de Prado, M. (2014).** The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality. *Journal of Portfolio Management* 40(5), 94-107. doi:10.3905/jpm.2014.40.5.094.
- **Baltussen, G., Da, Z., Lammers, S., Martens, M. (2021).** Hedging Demand and Market Intraday Momentum. *Journal of Financial Economics* 142(1), 377-403. doi:10.1016/j.jfineco.2021.04.029.
- **Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T. (2009).** Just How Much Do Individual Investors Lose by Trading? *Review of Financial Studies* 22(2), 609-632. doi:10.1093/rfs/hhn046.
- **Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T. (2014).** The Cross-Section of Speculator Skill: Evidence from Day Trading. *Journal of Financial Markets* 18, 1-24. doi:10.1016/j.finmar.2013.05.006.
- **Barber, B. M., Lee, Y.-T., Liu, Y.-J., Odean, T., Zhang, K. (2020).** Learning, Fast or Slow. *Review of Asset Pricing Studies* 10(1), 61-93. doi:10.1093/rapstu/raz006.
- **Barber, B. M., Odean, T. (2000).** Trading Is Hazardous to Your Wealth: The Common Stock Investment Performance of Individual Investors. *Journal of Finance* 55(2), 773-806. doi:10.1111/0022-1082.00226.
- **Baron, M., Brogaard, J., Hagströmer, B., Kirilenko, A. (2019).** Risk and Return in High-Frequency Trading. *Journal of Financial and Quantitative Analysis* 54(3), 993-1024. doi:10.1017/S0022109018001096.
- **Benhamou, E., Ohana, J.-J., Guez, B., Setrouk, E., Saadi, C., Jacquot, T. (2026).** Can We Stop the Backtest Yet? Anytime-Valid Promotion Tests for Adaptive Financial Research Agents. arXiv:2611.03384, 2/11/2026.
- **Benjamini, Y., Hochberg, Y. (1995).** Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing. *Journal of the Royal Statistical Society, Series B* 57(1), 289-300. doi:10.1111/j.2517-6161.1995.tb02031.x.
- **Bhardwaj, G., Gorton, G. B., Rouwenhorst, K. G. (2014).** Fooling Some of the People All of the Time: The Inefficient Performance and Persistence of Commodity Trading Advisors. *Review of Financial Studies* 27(11), 3099-3132. doi:10.1093/rfs/hhu040.
- **Boyarchenko, N., Larsen, L. C., Whelan, P. (2026).** The Disappearing Overnight Drift. *Liberty Street Economics*, Federal Reserve Bank of New York, 1/7/2026.
- **Brogaard, J., Hendershott, T., Riordan, R. (2014).** High-Frequency Trading and Price Discovery. *Review of Financial Studies* 27(8), 2267-2306. doi:10.1093/rfs/hhu032.
- **Budish, E., Cramton, P., Shim, J. (2015).** The High-Frequency Trading Arms Race: Frequent Batch Auctions as a Market Design Response. *Quarterly Journal of Economics* 130(4), 1547-1621. doi:10.1093/qje/qjv027.
- **Chague, F., De-Losso, R., Giovannetti, B. (2020).** Day Trading for a Living? Textos para discussão 525, FGV EESP, Fundação Getulio Vargas (anche SSRN 3423101, 2019). Documento di lavoro, non articolo di rivista.
- **Chen, A. Y., Velikov, M. (2023).** Zeroing In on the Expected Returns of Anomalies. *Journal of Financial and Quantitative Analysis* 58(3), 968-1004. doi:10.1017/S0022109022000874.
- **Chordia, T., Goyal, A., Saretto, A. (2020).** Anomalies and False Rejections. *Review of Financial Studies* 33(5), 2134-2179. doi:10.1093/rfs/hhaa018.
- **Chordia, T., Roll, R., Subrahmanyam, A. (2005).** Evidence on the Speed of Convergence to Market Efficiency. *Journal of Financial Economics* 76(2), 271-292. doi:10.1016/j.jfineco.2004.06.004.
- **Chordia, T., Subrahmanyam, A., Tong, Q. (2014).** Have Capital Market Anomalies Attenuated in the Recent Era of High Liquidity and Trading Activity? *Journal of Accounting and Economics* 58(1), 41-58. doi:10.1016/j.jacceco.2014.06.001.
- **Coval, J. D., Hirshleifer, D., Shumway, T. (2021).** Can Individual Investors Beat the Market? *Review of Asset Pricing Studies* 11(3), 552-579. doi:10.1093/rapstu/raab017.
- **Fama, E. F., French, K. R. (2010).** Luck versus Skill in the Cross-Section of Mutual Fund Returns. *Journal of Finance* 65(5), 1915-1947. doi:10.1111/j.1540-6261.2010.01598.x.
- **Ferko, A., Mixon, S., Onur, E. (2024).** Retail Traders in Futures Markets. CFTC, Office of the Chief Economist, Staff Papers 2023-002.
- **Fischer, T., Krauss, C. (2018).** Deep Learning with Long Short-Term Memory Networks for Financial Market Predictions. *European Journal of Operational Research* 270(2), 654-669. doi:10.1016/j.ejor.2017.11.054.
- **Gao, L., Han, Y., Li, S. Z., Zhou, G. (2018).** Market Intraday Momentum. *Journal of Financial Economics* 129(2), 394-414. doi:10.1016/j.jfineco.2018.05.009.
- **Gençay, E. (2026).** What survives honest evaluation? Leakage-safe, search-aware assessment of LLM-driven trading strategy discovery. arXiv:2608.27734, 27/8/2026.
- **Grant, J. L., Wolf, A., Yu, S. (2005).** Intraday Price Reversals in the US Stock Index Futures Market: A 15-Year Study. *Journal of Banking & Finance* 29(5), 1311-1327. doi:10.1016/j.jbankfin.2004.04.006.
- **Grossman, S. J., Miller, M. H. (1988).** Liquidity and Market Structure. *Journal of Finance* 43(3), 617-633. doi:10.1111/j.1540-6261.1988.tb04594.x.
- **Grossman, S. J., Stiglitz, J. E. (1980).** On the Impossibility of Informationally Efficient Markets. *American Economic Review* 70(3), 393-408. JSTOR 1805228 (nessun DOI registrato su Crossref).
- **Gu, S., Kelly, B., Xiu, D. (2020).** Empirical Asset Pricing via Machine Learning. *Review of Financial Studies* 33(5), 2223-2273. doi:10.1093/rfs/hhaa009.
- **Hansen, P. R. (2005).** A Test for Superior Predictive Ability. *Journal of Business & Economic Statistics* 23(4), 365-380. doi:10.1198/073500105000000063.
- **Harvey, C. R. (2017).** Presidential Address: The Scientific Outlook in Financial Economics. *Journal of Finance* 72(4), 1399-1440. doi:10.1111/jofi.12530.
- **Harvey, C. R., Liu, Y. (2015).** Backtesting. *Journal of Portfolio Management* 42(1), 13-28. doi:10.3905/jpm.2015.42.1.013.
- **Harvey, C. R., Liu, Y., Zhu, H. (2016).** … and the Cross-Section of Expected Returns. *Review of Financial Studies* 29(1), 5-68. doi:10.1093/rfs/hhv059.
- **Holm, S. (1979).** A Simple Sequentially Rejective Multiple Test Procedure. *Scandinavian Journal of Statistics* 6(2), 65-70. JSTOR 4615733.
- **Hou, K., Xue, C., Zhang, L. (2020).** Replicating Anomalies. *Review of Financial Studies* 33(5), 2019-2133. doi:10.1093/rfs/hhy131.
- **Hurst, B., Ooi, Y. H., Pedersen, L. H. (2017).** A Century of Evidence on Trend-Following Investing. *Journal of Portfolio Management* 44(1), 15-29. doi:10.3905/jpm.2017.44.1.015.
- **Ivković, Z., Weisbenner, S. (2005).** Local Does as Local Is: Information Content of the Geography of Individual Investors' Common Stock Investments. *Journal of Finance* 60(1), 267-306. doi:10.1111/j.1540-6261.2005.00730.x.
- **Jensen, T. I., Kelly, B., Pedersen, L. H. (2023).** Is There a Replication Crisis in Finance? *Journal of Finance* 78(5), 2465-2518. doi:10.1111/jofi.13249.
- **Jordan, D. J., Diltz, J. D. (2003).** The Profitability of Day Traders. *Financial Analysts Journal* 59(6), 85-94. doi:10.2469/faj.v59.n6.2578.
- **Kang, W., Rouwenhorst, K. G., Tang, K. (2020).** A Tale of Two Premiums: The Role of Hedgers and Speculators in Commodity Futures Markets. *Journal of Finance* 75(1), 377-417. doi:10.1111/jofi.12845.
- **Koijen, R. S. J., Moskowitz, T. J., Pedersen, L. H., Vrugt, E. B. (2018).** Carry. *Journal of Financial Economics* 127(2), 197-225. doi:10.1016/j.jfineco.2017.11.002.
- **Krauss, C., Do, X. A., Huck, N. (2017).** Deep Neural Networks, Gradient-Boosted Trees, Random Forests: Statistical Arbitrage on the S&P 500. *European Journal of Operational Research* 259(2), 689-702. doi:10.1016/j.ejor.2016.10.031.
- **Kuo, W.-Y., Lin, T.-C. (2013).** Overconfident Individual Day Traders: Evidence from the Taiwan Futures Market. *Journal of Banking & Finance* 37(9), 3548-3561. doi:10.1016/j.jbankfin.2013.04.036.
- **Kurov, A., Wolfe, M. H., Gilbert, T. (2021).** The Disappearing Pre-FOMC Announcement Drift. *Finance Research Letters* 40, 101781. doi:10.1016/j.frl.2020.101781.
- **Lempérière, Y., Deremble, C., Seager, P., Potters, M., Bouchaud, J.-P. (2014).** Two Centuries of Trend Following. *Journal of Investment Strategies* 3(3), 41-61. doi:10.21314/JOIS.2014.043. arXiv:1404.3274.
- **Li, X., Zeng, Y., Xing, X., Xu, J., Xu, X. (2025).** Profit Mirage: Revisiting Information Leakage in LLM-based Financial Agents. arXiv:2510.07920, 9/10/2025.
- **McLean, R. D., Pontiff, J. (2016).** Does Academic Research Destroy Stock Return Predictability? *Journal of Finance* 71(1), 5-32. doi:10.1111/jofi.12365.
- **Menkveld, A. J. (2013).** High Frequency Trading and the New Market Makers. *Journal of Financial Markets* 16(4), 712-740. doi:10.1016/j.finmar.2013.06.006.
- **Mesfin, M. (2026a).** Sequential Structure in Intraday Futures Data: LSTM vs Gradient Boosting on MNQ. arXiv 2605.17724 (preprint, non sottoposto a revisione).
- **Mesfin, M. (2026b).** Structural Limits of OHLCV-Based Intraday Momentum Signals in MNQ Futures: A Systematic Falsification Study. arXiv:2605.04004, v3, 15/9/2026.
- **Moskowitz, T. J., Ooi, Y. H., Pedersen, L. H. (2012).** Time Series Momentum. *Journal of Financial Economics* 104(2), 228-250. doi:10.1016/j.jfineco.2011.11.003.
- **Nagel, S. (2012).** Evaporating Liquidity. *Review of Financial Studies* 25(7), 2005-2039. doi:10.1093/rfs/hhs066.
- **Novy-Marx, R., Velikov, M. (2016).** A Taxonomy of Anomalies and Their Trading Costs. *Review of Financial Studies* 29(1), 104-147. doi:10.1093/rfs/hhv063.
- **Romano, J. P., Wolf, M. (2005).** Stepwise Multiple Testing as Formalized Data Snooping. *Econometrica* 73(4), 1237-1282. doi:10.1111/j.1468-0262.2005.00615.x.
- **Rosa, C. (2022).** Understanding Intraday Momentum Strategies. *Journal of Futures Markets* 42(12), 2218-2234. doi:10.1002/fut.22375.
- **Saretto, A. (2005).** Option Returns and the Cross-Sectional Predictability of Implied Volatility. Documento di lavoro (testo letto il 27/11/2026; la versione pubblicata, Goyal e Saretto, *Journal of Financial Economics*, 2009, non è stata letta).
- **Securities and Exchange Board of India (2026).** Profitability of Individual Traders in the Equity Derivatives Segment (FY25-FY26), August 2026.
- **Shleifer, A., Vishny, R. W. (1997).** The Limits of Arbitrage. *Journal of Finance* 52(1), 35-55. doi:10.1111/j.1540-6261.1997.tb03807.x.
- **Sirignano, J., Cont, R. (2019).** Universal Features of Price Formation in Financial Markets: Perspectives from Deep Learning. *Quantitative Finance* 19(9), 1449-1459. doi:10.1080/14697688.2019.1622295.
- **Sullivan, R., Timmermann, A., White, H. (1999).** Data-Snooping, Technical Trading Rule Performance, and the Bootstrap. *Journal of Finance* 54(5), 1647-1691. doi:10.1111/0022-1082.00163.
- **White, H. (2000).** A Reality Check for Data Snooping. *Econometrica* 68(5), 1097-1126. doi:10.1111/1468-0262.00152.


### Listini e documentazione

Pagine lette il 22/11/2026 (le pagine di CME e di IBKR rifiutano le letture automatiche: sono state lette le copie
della Wayback Machine indicate in [`RIFERIMENTI_VERIFICATI.md`](RIFERIMENTI_VERIFICATI.md), da ricontrollare su un
browser prima di citarle in un'altra sede; ogni cifra presa da quelle copie, con il suo link originale, è in
[`docs/PRICE_LIST_SOURCES.md`](../docs/PRICE_LIST_SOURCES.md), in inglese).

- **CME Group (2026a).** CME Equity Product Fee Schedules, as of October 19, 2026.
- **CME Group (2026b).** CME Group Fee List: CME, CBOT, NYMEX and COMEX Information. Effective June 1, 2026 (dati di mercato).
- **CME (2026).** Comunicazione alla CFTC n. 26-496, CME/CBOT/NYMEX/COMEX Exchange Transaction Fee Amendments Effective October 1, 2026.
- **Interactive Brokers (U.K.) (2026a).** Commissions: Futures and Futures Options, IBKR Pro.
- **Interactive Brokers (2025).** Futures margin requirements (pagina del 19/11/2025).
- **Interactive Brokers (U.K.) (2026b).** Futures & FOPs Margin Requirements, borse USA (pagina letta il 22/11/2026).
- **Interactive Brokers.** Documentazione TWS API: Streaming Market Data; Introduction.
- **Databento.** Documentazione «Locations and network connectivity»; blog «CME colocation» (19/12/2025). Fornitore di dati: valori del fornitore, non misure indipendenti.
- **WonderNetwork.** Ping time between Zurich and Chicago (misure orarie fra server, 08-22/11/2026).

---

## 14. Appendici

### Appendice A. Il registro

Il registro delle prove è il file `ledger/ledger.csv` del repository dello studio. È la copia pubblica del registro unico
privato, rigenerata da quello con uno script che rinomina le colonne in inglese, toglie i percorsi assoluti dell'archivio
privato, controlla che nessuna cella contenga credenziali, indirizzi o serie di prezzi, toglie dai campi
delle misure e dei parametri i costi, gli spread, i nozionali, i netti e le soglie di pareggio da cui si risalirebbe ai
prezzi del fornitore (l'elenco delle chiavi tolte è nel README del registro), e verifica che numero e ordine
delle righe restino identici. Il registro contiene solo statistiche: nessuna colonna di prezzo e nessun dato di mercato
riga per riga.

**Conteggi del registro unico** [N1] [N2]: 7 394 righe; 133 campagne distinte; 4 117 righe con un valore p; 283 righe
senza data (celle dichiarate e mai eseguite); 21 righe marcate «fuori dall'N cumulato»; date dal 29/08/2026 al
27/11/2026. La copia pubblica `ledger/ledger.csv` ha 7 394 righe: il registro privato ne ha 7 417, e le 23 in più sono
le righe descrittive del Progetto 2 (fase 1 e torneo dei metodi), un progetto successivo fuori da questo studio, che lo script di
costruzione esclude per prefisso di campagna con un conteggio atteso; le altre hanno valori p e strumenti identici riga per
riga a quelli del registro privato; l'impronta sha256 della copia pubblica è
`0acd7967e63faa402360658de903bd9446fbc61c92b53f76e302113b182da0d1` [N122]. Alla chiusura del 22/11 il registro aveva
7 311 righe in 119 campagne; le 9 righe aggiunte il 24/11 sono la prova d'esame del quando (sezione 8.9); le 36 righe
aggiunte nella versione 1.3.0 sono la Fase 0 del Progetto 2 del 25/11 (18 righe in 4 campagne, di cui 6 controlli fuori
dall'N cumulato; errata 85) e l'estensione del 26/11 (18 righe in 3 campagne, sezione 8.10); le 38 righe aggiunte nella versione 2.0.0 sono la chiusura totale del 27/11 (6 campagne, sezione 8.12). Ogni volta le righe
precedenti sono rimaste identiche.

**Che cos'è una riga.** Una riga è una cella come la conta la campagna stessa: l'unità del suo «0 su N» (un bersaglio,
una regola per orizzonte per strumento, una configurazione di modello, un confronto). Le celle dichiarate in un piano e
mai eseguite sono righe anch'esse. Una cella misurata più volte ha una sola riga. Il valore p è quello grezzo della
cella, mai corretto. La data è quella del documento d'origine, non della registrazione.

**Colonne** (nome privato · nome pubblico · contenuto):

| privato | pubblico | contenuto |
|---|---|---|
| `data` | `date` | data del documento d'origine (AAAA-MM-GG); vuota per le celle mai eseguite |
| `campagna` | `campaign` | campagna (un piano o un'istruzione scritta dell'autore agli agenti, o un suo blocco) |
| `strumento` | `instrument` | strumento come lo nomina la fonte |
| `rilevatore` | `detector` | il rilevatore o il filtro del «quando», se la campagna lo distingue |
| `direzione` | `direction` | tecnica di verso o lato |
| `variante` | `variant` | identificativo della cella nella campagna |
| `parametri` | `parameters` | JSON compatto con i parametri della cella |
| `seed` | `seed` | semi casuali, se il manifesto della corsa li registra |
| `hash_dati` | `data_hash` | sha256 degli ingressi della corsa, non dei prezzi grezzi |
| `metrica` | `metrics` | JSON compatto con le statistiche misurate e l'esito scritto dalla fonte |
| `p_value` | `p_value` | valore p grezzo della cella |
| `modello` | `model` | modello di ogni ruolo, solo dal 21/10/2026 |
| `effort` | `effort` | livello di ragionamento degli stessi ruoli, stessa copertura |
| `fonte` | `source` | percorso relativo nell'archivio privato del file da cui la riga è stata letta |

I valori non sono tradotti: nomi delle campagne, delle varianti e parole d'esito restano in italiano, perché sono gli
identificativi dei rapporti e dei piani.

### Appendice B. Glossario

- **a₁**: unità di ampiezza del movimento usata dalla pipeline, l'ATR orario diviso per √60.
- **ATR** (*average true range*): ampiezza media delle barre, misura di volatilità.
- **AUC** (*area under the curve*): probabilità che un modello metta un caso positivo sopra uno negativo; 0,5 è il caso, 1
  la perfezione.
- **Canarino**: prova con esito noto fatta girare sul codice vero prima dei dati veri.
- **Carry**: rendimento che viene dalla differenza fra scadenze o dal tasso di finanziamento, non dal movimento del prezzo.
- **CFTC**: l'autorità americana dei future; pubblica ogni settimana le posizioni per tipo di operatore (rapporto COT).
- **CME**: Chicago Mercantile Exchange, la borsa dei future americani su indici, oro e altro.
- **Esame 2024-2025 e conferma**: periodi tenuti chiusi per il giudizio finale, da aprire una volta. L'esame è stato
  aperto una volta il 24/11, per il solo modello del quando (sezione 8.9); la conferma il 22/12/2026, per la regola semplice del quando (appendice K, errata 93).
- **ETF**: fondo quotato in borsa.
- **Future; micro e grande**: contratto per comprare o vendere un'attività a una data futura; il micro (MGC, MES, MNQ) è la
  versione piccola del contratto grande (GC, ES, NQ).
- **GBM** (*gradient boosting machine*): modello fatto di molti alberi di decisione costruiti in sequenza.
- **Holm**: correzione a scalini per le prove multiple; «cumulato» quando N è il numero di prove del registro sul
  sottostante.
- **IB UK, IBKR Pro**: Interactive Brokers (UK) e il suo piano di tariffe, la fonte ufficiale delle commissioni.
- **INVALID, FALSIFIED, INCONCLUSIVE, CONFIRMED**: i quattro verdetti (sezione 6.8).
- **Ipotesi nulla con riselezione**: mondo simulato senza effetto in cui si ripete tutta la procedura di selezione.
- **Lordo, netto**: guadagno prima e dopo i costi.
- **LSTM** (*long short-term memory*): rete neurale ricorrente che legge sequenze.
- **Perpetuo; tasso di finanziamento**: future sulle cripto senza scadenza; pagamento periodico fra chi è lungo e chi è
  corto.
- **Piano sigillato**: piano scritto prima dei dati, con impronta sha256 e ora registrate; dopo il sigillo non si tocca.
- **Potenza**: probabilità che una prova veda l'effetto cercato se c'è; sotto il 60 % la prova non si esamina.
- **Punto base** (bps): un centesimo di punto percentuale.
- **Quando, quanto, verso**: momento di un movimento grande, sua ampiezza, sua direzione.
- **Registro**: elenco di tutte le prove, una riga per prova.
- **Revisore critico**: agente che rilegge il lavoro finito e cerca i difetti.
- **Roll**: passaggio da una scadenza del future alla successiva.
- **SHAP**: misura del contributo di ogni colonna a una previsione.
- **Sharpe**: guadagno medio diviso la sua deviazione standard, di solito su base annua.
- **Spread**: differenza fra il miglior prezzo in vendita e il migliore in acquisto.
- **T-bill**: titolo di Stato americano a 3 mesi, usato come tasso senza rischio.
- **Tick**: scatto minimo di prezzo di un contratto.
- **Uso del futuro** (*look-ahead*): usare per errore un dato che al momento della decisione non esisteva ancora.
- **Validatore**: agente che ricalcola i numeri con codice proprio ed emette il verdetto.
- **VIX**: indice di volatilità attesa dell'S&P 500.

### Appendice C. Come riprodurre

Che cosa si può riprodurre dipende da che cosa si ha.

1. **Con il solo repository pubblico.** Si possono ricontare tutti i conteggi del registro (righe, campagne, righe con un
   p, date, N per perimetro) e rifare la correzione di Holm cumulata sul file `ledger/ledger.csv` con i comandi
   dell'appendice E. Il repository `prereg-research-agents` contiene una versione generica dello strumento di Holm
   cumulato e del controllo dei costi da un solo file; usa un registro con colonne proprie, e per applicarlo a questo
   registro le colonne vanno convertite. Si possono ricontrollare le tariffe del file pubblico dei costi contro i listini ufficiali citati con
   indirizzo e data.
2. **Comprando di nuovo i dati.** Il documento `docs/reproduce.md` elenca fornitore, insieme di dati, simboli, schemi,
   periodi, numero di righe e impronte dei file necessari per ricomprare le stesse barre e quote da Databento. Con quei
   dati e il metodo descritto qui, le misure si possono rifare, non copiare: il codice della pipeline e della catena LSTM è in questo repository
   (`pipeline/`, `phase1_lstm/`), quello delle altre campagne no.
3. **Con l'archivio privato.** Chi ha accesso all'archivio privato trova, per ogni numero di questo rapporto, il file, la
   riga o la chiave e il comando che lo ricalcola nel file di accompagnamento delle etichette; il sistema lento ha un
   controllo di non regressione che confronta i numeri al bit con il certificato.

Non si può riprodurre: nessun dato di mercato grezzo, nessuna serie derivata riga per riga, nessuna configurazione del
sistema dal vivo.

### Appendice D. Tabella delle campagne

Una riga per campagna principale, in ordine di data, con il codice della mappa della sezione 8.1. Le prove sono righe del
registro, salvo dove detto «rapporti». L'elenco completo, campagna per campagna, è nel riassunto delle campagne del
repository (`ledger/campaign_summary.csv`, rigenerato sul registro di 7 394 righe: 133 campagne [N123]). Fonte delle righe:
[N115]; la riga del 24/11: [N185]; le tre righe del 26/11 (estensione, sezione 8.10): [N203]; le sei righe del 27/11 (chiusura totale, sezione 8.12): [N213].

| date (2026) | codice | campagna | mercati | prove | esito |
|---|---|---|---|---|---|
| fino al 31/08 | A1 | catena LSTM a più stadi | oro, bitcoin | 27 (solo 29-31/08) | ritirata dopo l'uso del futuro |
| 05-14/09 | H1 | opzioni sull'oro e «ultimi tentativi» | opzioni su GC, oro, bitcoin, argento | 12 | scartate o smentite |
| 06-10/09 | E1 | paniere di 6 micro: momentum, carry, valore relativo | 6 micro | 11 | era «smentita»; per la tendenza a 12 mesi il confronto col caso non vale (errata 101) |
| 07-14/09 | A2 | rivalidazione di 14 tecniche LSTM | MGC, MBT | 36 | 0 confermate, 9 smentite, 3 non decise, 2 non valide |
| 10/09 | F2 | modello sul singolo scambio | MGC | 3 | 2 smentite, 1 non valida |
| 10/09 | H2 | premio di volatilità sugli indici Cboe | indici Cboe | 3 | premio, non vantaggio |
| 10/09 | E2 | tendenza su 13 e 26 mercati con ETF | ETF | 7 | non regge fuori campione |
| 12-13/09 | D3 | fabbrica di regole dentro la giornata | oro, argento, bitcoin | 30 | nessuna batte il caso |
| 13/09 e 09/10 | K1 | sistema lento lungo per sottostante | ES, GC | 3 | ES passa, oro al limite, bitcoin ritirato |
| 13-20/09 | B1 | apprendimento automatico su barre di 1-5 minuti | oro, bitcoin | 22 | smentita |
| 10-18/09 | D4 | regole giornaliere e filtri per stare lunghi | MGC, MES, bitcoin, argento | 14 | scartate o smentite |
| 29-30/09 | I1 | direzione giornaliera con GBM e regressione logistica | cripto, MGC | 210 | 0 su 42, 0 su 84, 0 su 84 |
| 30/09-01/10 | I3 | «ultimo giro» lungo/corto e eventi estremi | cripto, MGC | 366 | 0 su 84 |
| 01/10 | I2 | esplorazione larga sulle cripto | bitcoin, ether e altre | 96 | 0 candidati |
| 02/10 | D6 | selezione larga di 70 regole e conferma | MBT, MET, MGC, cripto | 194 | finaliste non confermate |
| 02/10 | I4 | bersagli pesati sui soldi | bitcoin, ether | 44 | 0 su 2 in conferma |
| 02-03/10 | D1-D2 | tredici famiglie di regole | più classi | 1 139 | 0 passano |
| 04/10 | J1 | strategie su una borsa cripto | cripto | 6 | non confermate |
| 05/10 | D5 | deriva notturna degli indici | SPY/QQQ, MES/MNQ | 11 | 3 su 11 in esplorazione, mai confermate (errata 99) |
| 05/10 | E3 | 49 future: tendenza, carry, rotture | 49 future | 27 | 0 su 20; carry chiuso |
| 05/10 | H3 | premio di volatilità con XSP e VIX | XSP, VIX | 21 | 0 su 21 |
| 05/10 | K2 | portafoglio di ETF a volatilità gestita | ETF | 17 | non significativo contro il 60/40 |
| 06/10 | E9 | dimensione delle posizioni del sistema lento | ES, oro, bitcoin | 27 | non batte la volatilità bersaglio |
| 09-12/10 | B2 | «triangolo» e quando/quanto | GC, bitcoin | fuori dal registro: 20 celle e 405 prove (rapporti) | 0 su 20, 0 su 405 |
| 14/10 | C1 | rilevatore del quando e del quanto | oro | 25 | passa il suo criterio: informazione, non guadagno |
| 14/10 | B3 | verso nei momenti del rilevatore | MGC | 192 | 0 su 192 |
| 14/10 | A3 | istanti LSTM contro istanti GBM | oro, bitcoin | 342 | lordo nullo |
| 14/10 | B4 | dieci bersagli per il GBM | oro | 10 | 0 promossi |
| 15/10 | B5 | mappa di pareggio | oro | 201 | 0 su 200 |
| 15/10 | F1 | alta frequenza | oro | 96 | 0 su 96 |
| 16-17/10 | E4 | mappa dei margini su 7 future | ES, NQ, GC, CL, NG, ZN, 6E | 577 (216 mai eseguite) | nessun mercato selezionabile |
| 16/10 | I5 | bitcoin nella mappa dei margini | bitcoin | 128 (64 mai eseguite) | 0 |
| 17-21/10 | B6 | nove famiglie di indicatori sull'oro | oro | 443 | 8 su 8 smentite |
| 22-23/10 | B7 | diagnosi col contratto grande e prova notturna | GC, ES, NQ | 57 | 0 su 39 |
| 23/10 | G1 | flusso degli ordini sui perpetui | SOLUSDT, DOGEUSDT | 12 | 0 esaminate |
| 24-25/10 | B8 | gara di 168 bersagli e sistema adattivo | MNQ, MES, MGC | 312 | 0 su 168 |
| 27/10-02/11 | C2 | stadio 3, etichette | MNQ, MES, MGC | 484 | confermato come riordino |
| 05-06/11 | C3 | stadio 4, quando | MNQ, MES, MGC | 12 | indicatori smentiti; quando integrato |
| 07-10/11 | C4 | stadio 5, verso e ampiezza | MNQ, MGC, MES | 526 | verso su MNQ e MGC, lordo sotto i costi |
| 10-11/11 | C5 | stadio 6, selezione | MNQ, MGC | 42 | smentita, 0 su 32 |
| 11/11 | C6 | ritorno sullo stadio 5 | MNQ, MES, MGC | 6 | VIX smentito; flusso non eseguito; quando sul sistema lento non valido come pubblicato |
| 15/10 e 12/11 | C7 | dal quando al sistema | MNQ, MES, MGC | 1 084 | 0 candidati |
| 13/11 | H4 | quando senza direzione con le opzioni | S&P 500, Nasdaq, oro | 146 | «chiuso, senza margine» |
| 14/11 | C8 | sistema completo su MNQ | MNQ | 227 | no, non rilevato |
| 15/11 | E6 | tendenza su un portafoglio di micro | micro | 0 (solo il conto del capitale) | cancello del capitale non passato |
| 15/11 | — | pilota del flusso degli ordini su MNQ | MNQ | 0 (bozza non sigillata) | potenza 0 % |
| 17/11 | E7 | orizzonti lunghi | più mercati | 0 eseguite su 448 censite | chiusa senza prove |
| 17-19/11 | E8 | famiglie di materie prime | 15 materie prime | 4 | cancello non passato |
| 19/11 | J3 | incasso del tasso di finanziamento | BTC, ETH, SOL | 12 | 12 su 12 non passano il criterio di conto (potenza a leva 1× al più 0,3 %) |
| 19/11 | G2 | flusso degli ordini sulle cripto | SOLUSDT, DOGEUSDT | 3 | 2 non passano, 1 non esaminata |
| 19/11 | F3 | primo livello delle quote sul micro Nasdaq | MNQ | 1 (prova del 16/10, non rifatta) | al livello del caso |
| 19-20/11 | L1-L5 | informazioni diverse dal prezzo | più mercati | 11 (fuori dall'N cumulato) | nessuna prova al 60 % |
| 24/11 | — | il quando sull'esame 2024-2025, contro due regole semplici | MNQ, MES, MGC | 9 | esito negativo: su MNQ e MES regge, ma batte la regola orario più volatilità di meno del margine utile; su MGC la prova non decide |
| 26/11 | M | estensione, milestone 1: volumi degli scambi (solo potenza, fasi A e B) | MNQ | 8 (nessuna eseguita) | chiusa per potenza; V-5 per il budget dei dati (potenza 62 %) |
| 26/11 | M | estensione, milestone 2: verso a giorni-mesi su storie lunghe (solo potenza) | settori e paesi French, indici lunghi | 7 (nessuna eseguita) | chiusa per potenza; ADX, DMI e flussi ETF non calcolabili |
| 26/11 | M | estensione, ultima campagna: contratti interi e capitale (scenario, poi potenza di 3 candidate) | NG, CL, NQ | 3 (nessuna eseguita) | non esaminabile per potenza; clausola di chiusura scattata |
| 27/11 | M | chiusura totale, blocco A: broker (ricalcolo-scenario e potenza di 12 candidate) | NQ, ES, GC e micro | 12 (nessuna eseguita) | non esaminabili per potenza (0,002-0,012 %); con il broker più economico non cambia niente |
| 27/11 | M | chiusura totale, blocco B: opzioni (potenza prima di comprare) | S&P 500, Nasdaq, oro | 6 (nessuna eseguita) | non si compra (0 euro); non esaminabili (O1 0,02-0,09 %, O2 sotto 0,01 %) |
| 27/11 | M | chiusura totale, blocco C: quattro domande (uscite, filtro, esposizione, combinazione) e mappa a 112 linee | MNQ, MES, MGC, ES, GC | 20 (nessuna eseguita) | non esaminabili per potenza; clausola di chiusura scattata |

### Appendice E. Etichette che si ricalcolano dal registro pubblico

Queste etichette si ricalcolano con il solo repository, con Python 3.9 o successivo e la sola
libreria standard, con lo script `ledger/recount.py` (si lancia con `python ledger/recount.py`). Tutte le altre etichette rimandano a file dell'archivio privato (sezione 10.6).

| etichetta | che cosa | riga stampata dal comando sotto |
|---|---|---|
| [N1] | righe, campagne, righe con un p, righe senza data, righe «fuori dall'N cumulato» | `N1` |
| [N2] | prima e ultima data | `N2` |
| [N7] [N8] [N9] | N per perimetro, soglia del rango 1, righe che passano Holm cumulato | `N7-N9` (una riga per perimetro) |
| [N112] | righe con la colonna del modello | `N112` |
| [N114] | righe nell'unione dei tre perimetri | `N114` |
| [N122] | impronta sha256 della copia pubblica | `N122` |
| [N123] | campagne in `ledger/campaign_summary.csv` | `N123` |
| [N124] | righe con p sotto 10⁻⁴ e con p fino a 5·10⁻⁵ | `N124` |
| [N126] | campagne con almeno un p; quante hanno il p minimo sopra 0,05/1 006 | `N126` |
| [N127] | prove di verso con 49 999 repliche e il loro p minimo | `N127` |

Il codice sta in [`ledger/recount.py`](../ledger/recount.py); oltre alle righe della tabella stampa una riga `N-distinct`, il numero di
righe distinte del registro che passano Holm cumulato in almeno un perimetro (22).

Lo script stampa, sulla copia pubblica del 27/11/2026: `N1 7394 133 4117 283 21`; `N2 2026-08-29 2026-11-27`;
`N7-N9 NQ 1362 3.67e-05 7`, `ES 1021 4.9e-05 9`, `GC 2363 2.12e-05 6`; `N112 3441`; `N114 4740`; `N122 0acd7967…a0d1`;
`N123 133`; `N124 25 23`; `N126 47 44`; `N127 492 0.0052`. Le righe che passano nei tre perimetri sono 22 distinte.
Sulla copia del 26/11/2026 stampava `N1 7356 127 4117 283 21`; `N2 2026-08-29 2026-11-26`;
`N7-N9 NQ 1351 3.7e-05 7`, `ES 1013 4.94e-05 9`, `GC 2350 2.13e-05 6`; `N112 3403`; `N114 4708`; `N122 d59257f0…94d1`;
`N123 127`, con gli stessi N124, N126, N127.
Sulla copia del 24/11/2026 stampava `N1 7320 120 4117 283 15`; `N2 2026-08-29 2026-11-24`;
`N7-N9 NQ 1338 3.74e-05 7`, `ES 1009 4.96e-05 9`, `GC 2346 2.13e-05 6`; `N112 3367`; `N114 4681`; `N122 ab4f1892…800c`;
`N123 120`, con gli stessi N124, N126, N127. Sulla copia del 21/11/2026, prima della prova d'esame, stampava `N1 7311 119 4108 283 15`; `N2 2026-08-29 2026-11-19`;
`N7-N9 NQ 1335 3.75e-05 4`, `ES 1006 4.97e-05 6`, `GC 2343 2.13e-05 4`; `N112 3358`; `N114 4672`; `N122 adef5f9a…3fea`;
`N123 119`; `N124 16 14`; `N126 46 44`; `N127 492 0.0052` (14 righe distinte). [N126] usa la soglia di chiusura
0,05/1 006, lasciata nel comando perché il conto non cambia con 0,05/1 013.

### Appendice F. Definizioni

Le definizioni seguono le due note tecniche in inglese, sulla pipeline e sul metodo, che accompagnavano l'articolo
superato del 18/11 e stanno nell'archivio privato, e i README della pipeline in `pipeline/`; i conteggi di quelle note
non sono aggiornati, le definizioni non sono cambiate.

- **Etichette dello stadio 3** (nota sulla pipeline, sezione 3). Unità di volatilità a₁ = ATR a 60 minuti diviso √60.
  *Quando*, Q_h30_k075: entro 30 minuti arriva un movimento di almeno 0,75·a₁·√30. *Quanto*, M_h30: ampiezza del
  movimento entro 30 minuti. *Verso*, V_h30_k100: quale barriera a ±1 unità è toccata per prima entro 30 minuti, dato che
  un movimento arriva; RVF_h30: segno del rendimento a 30 minuti in unità di volatilità; TB_u1_H30, solo sull'oro:
  tripla barriera con il costo dentro l'etichetta. Le etichette che lavorano insieme descrivono lo stesso movimento:
  stesso istante, stesso orizzonte, stessa unità.
- **Colonne d'ingresso** (nota sulla pipeline, sezione 2). Lo stadio 2 produce 93 colonne causali [N42]: 31 indicatori
  tecnici riscritti, 25 colonne proprie del progetto, colonne d'orologio, colonne di altri mercati (CL, ZN, 6E, BTC),
  colonne esterne (posizioni CFTC e calendari). La «base ricca» di 59 colonne [N14] è fatta di sola volatilità, orologio
  e calendario (26 colonne della base della rimisura dello stadio 3, la volatilità a 60 minuti in percentuale e 32 nuove):
  tutti i modelli del quando e del quanto tenuti usano solo queste. Il modello del verso dello stadio 5 usa 132 colonne:
  le 59 più 69 indicatori causali e 4 colonne dei punti di svolta corretti, e si confronta con un modello sulle sole 59.
- **Modello** (nota sulla pipeline, sezione 4). Alberi a potenziamento del gradiente di scikit-learn
  (`HistGradientBoosting`). Per ogni piega una cella di una griglia di iperparametri, 16 celle al livello dello stadio 4
  e 86 al livello esteso dello stadio 5, scelta su una validazione interna ai dati di addestramento; probabilità
  calibrate (isotonica o Platt); un solo thread, così le uscite sono riproducibili al bit. Il verso è un modello a tre
  classi (scende, niente, sale) su V_h30_k100; il quanto è un modello a quantili (0,10, 0,50, 0,90).
- **Pieghe** (nota sulla pipeline, sezione 5). Addestramento dal 2017-01-01 su una finestra che cresce; cinque pieghe di
  prova, una per anno dal 2019 al 2023; 7 giorni di separazione; validazione interna a blocchi di tempo; una maschera
  rifiuta ogni istante dal 2024-01-01 [N39].
- **Serie continua** (nota sulla pipeline, sezione 1). Serie `v.0` di Databento: il contratto principale scelto dalla
  regola di volume del fornitore, che cambia alle 00:00 UTC; prezzi non aggiustati, con il salto di ogni cambio di
  scadenza tolto da colonne di correzione cumulata. La regola del fornitore è scritta nella sua documentazione: `v` «will rank
  the expirations by the previous day's trading volume» (ordina le scadenze per il volume del giorno prima), e `v.0` è
  la scadenza con più volume (Databento, Standards and conventions, Symbology,
  https://databento.com/docs/standards-and-conventions/symbology, letta il 25/11/2026).
- **Potenza** (nota sul metodo, sezione 4). Probabilità che la prova veda un effetto della grandezza dichiarata, se
  c'è; MDE80 è l'effetto più piccolo che la prova vede otto volte su dieci. Si calcola prima dei dati, contro l'effetto
  della letteratura e alla soglia corretta per le prove multiple; sotto il 60 % la prova non si esamina. La formula è
  quella del piano di ogni prova, privato; in alcune prove la potenza è stata simulata in mondi con un effetto piantato
  (per esempio il sistema su MNQ, sezione 8.6).
- **Ipotesi nulle e repliche** (nota sul metodo, sezione 3). Mondi senza effetto per costruzione: versi rovesciati per
  sessione, etichette ridisegnate da un modello di sola volatilità, sessioni permutate, ingressi a caso alla stessa ora e
  nello stesso terzile di volatilità. La procedura di selezione si ripete dentro ogni replica (sezione 6.6), e il p più
  piccolo possibile è 1/(R+1). Repliche: 399 nello stadio 3 (nota sulla pipeline, sezione 3), 199 nello stadio 4
  (nota sul metodo, sezione 3), 49 999 nella prova del 12/11 e nel sistema su MNQ [N3] [N124]; pavimenti del p: 0,005
  negli stadi 4 e 5, 1/2 000 nello stadio 6 [N53].
- **Righe del registro**: appendice A.

### Appendice G. Capitale minimo e margine, famiglia per famiglia

Una riga per ognuna delle 58 righe della mappa di copertura del progetto (sezione 8.8; la sezione 8.1 la riassume
per capitolo), più le cinque famiglie delle informazioni non di prezzo e il pilota del flusso degli ordini su MNQ. «Rif.» indica il capitale per tenere **un** contratto dello strumento con la regola di dimensionamento del progetto (la perdita di un ATR giornaliero non oltre il 5 % del capitale e il margine notturno non oltre il 50 %), calcolata con i margini IBKR del 16/10/2026; dove la famiglia non scrive quanti contratti terrebbe insieme, il capitale della famiglia non è misurato. «Non misurato» vuol dire che nessun documento del progetto lo scrive: la tabella non stima. Colonna «margine trovato»: «no» = prova eseguita, criterio non passato; «no, non provato» = fermata prima (capitale, potenza, dati); «no, non un vantaggio» = criterio passato, ma il criterio non chiedeva un vantaggio. Fonti riga per riga nel file di accompagnamento [N150].

| cod. | famiglia | strumenti | periodo (2026) | capitale minimo (ordine di grandezza) | margine trovato |
|---|---|---|---|---|---|
| A1 | catena LSTM: segnale LSTM, filtri, uscita ad alberi | MGC, MBT | fino al 31/08 (dati 2025-05 → 2026-08) | MGC: rif. ≈ 9 mila CHF per 1 contratto; MBT: non negoziabile per i retail di IB UK; contratti simultanei non scritti | no (guadagni ritirati) |
| A2 | rivalidazione LSTM, 14 tecniche | MGC, MBT | 07-14/09 | come A1 | no |
| A3 | istanti LSTM contro istanti GBM | oro (GC), bitcoin | 14/10 | rif. GC ≈ 86 mila CHF, MGC ≈ 9 mila CHF per 1 contratto; contratto negoziato e simultanei non scritti | no |
| A4 | LSTM e regole classiche su 28 ETF | 28 ETF | settembre | non misurato | no |
| B1 | ML su barre di 1-5 minuti | oro, bitcoin | 13-20/09 | non misurato (contratto non scritto in mappa di copertura) | no |
| B2 | triangolo e quando/quanto definitivo (fuori registro) | GC, bitcoin | 09-12/10 | non misurato | no |
| B3 | verso nei momenti del rilevatore | MGC | 14/10 | rif. MGC ≈ 9 mila CHF per 1 contratto | no |
| B4 | dieci bersagli GBM con prova in soldi | oro | 14/10 | non misurato (contratto non scritto in mappa di copertura) | no |
| B5 | mappa di pareggio per fascia di ampiezza | oro (MGC) | 15/10 | rif. MGC ≈ 9 mila CHF | no |
| B6 | nove famiglie di indicatori | oro (MGC, rev2) | 17-21/10 | rif. MGC ≈ 9 mila CHF | no |
| B7 | diagnosi coi costi del contratto pieno; notte del 23/10 | GC, ES, NQ (pieni) e micro | 22-23/10 | pieno: 62-114 mila CHF per 1 contratto (≈ 10 volte il micro); micro 6-11 mila | no |
| B8 | gara di 168 bersagli e sistema adattivo | MNQ, MES, MGC | 24-25/10 | rif. per 1 contratto: MNQ ≈ 11 mila, MGC ≈ 9 mila, MES ≈ 6 mila CHF; simultanei non scritti | no |
| C1 | rilevatore del quando e del quanto | oro | 14/10 | non misurato (informazione, non operazione) | no, non un vantaggio |
| C2 | Stadio 3: etichette | MNQ, MES, MGC | 27/10-02/11 | non misurato (non è una strategia) | no, non un vantaggio |
| C3 | Stadio 4: il quando | MNQ, MES, MGC | 05-06/11 | non misurato (non è una strategia) | no |
| C4 | Stadio 5: verso oltre la volatilità | MNQ, MGC, MES | 07-10/11 | rif. per 1 contratto come B8 | no, non un vantaggio |
| C5 | Stadio 6: selezione a soglie fisse | MNQ, MGC | 10-11/11 | rif. MNQ ≈ 11 mila, MGC ≈ 9 mila CHF | no |
| C6 | ritorno sullo Stadio 5 (T1-T3) | MNQ, MES, MGC | 11/11 | rif. per 1 contratto come B8 | no |
| C7 | dal quando al sistema, 60-240 minuti e chiusura | MNQ, MES, MGC | 15/10 e 12/11 | rif. per 1 contratto come B8; MNQ: «a 15 000 CHF ci sta 1 contratto, a 10 000 nessuno» | no |
| C8 | sistema completo dentro la giornata | MNQ, al più 3 micro insieme | 14/11 (dati 2020-2023) | ≈ 11 mila CHF per 1 MNQ; 3 MNQ insieme = 3 margini IB UK letti il 22/11/2026 ≈ 14 mila USD; il drawdown massimo, 29 137 USD con 1 micro per strategia, supera da solo un capitale di 10-15 mila CHF | no |
| D1 | rottura del range d'apertura (G) e momentum dentro la giornata (F) | NG, bitcoin, CL, NQ, GC, ES e altri | 02-03/10 | non misurato (contratto negoziato non scritto in mappa di copertura) | no |
| D2 | le altre undici delle tredici famiglie | più classi di future e cripto | 02-03/10 | non misurato | no |
| D3 | fabbrica di regole dentro la giornata | oro, argento, bitcoin | 12-13/09 | non misurato | no |
| D4 | regole giornaliere e filtri per stare lunghi | MGC, MES, bitcoin, argento | 10-18/09 | rif. MGC ≈ 9 mila, MES ≈ 6 mila CHF per 1 contratto; simultanei non scritti | no |
| D5 | deriva notturna degli indici | SPY/QQQ, MES/MNQ | 05/10 | non misurato (il costo per notte della prova è calcolato su 10 000 USD in ETF: non è un capitale minimo) | no |
| D6 | selezione di 70 regole lungo/corto | MBT, MET, MGC, cripto | 02/10 | MBT, MET: non negoziabili per i retail di IB UK; MGC rif. ≈ 9 mila CHF | no |
| E1 | paniere di 6 micro: momentum, carry, valore relativo | 6 micro | 06-10/09 | non misurato | no |
| E2 | tendenza su 13 e 26 mercati con ETF | ETF | 10/09 | non misurato | no |
| E3 | 49 future: 20 regole, carry R3.4, 5 strategie | 49 future | 05/10 | ≥ 100 000 USD perché entri un future sui titoli di Stato; a 10 000 USD 2-4 strumenti in 2 classi («un'altra regola») | no |
| E4 | mappa dei margini su 7 future, NQ ed ES su storia intera, Z, S1 | ES, NQ, GC, CL, NG, ZN, 6E (negoziati coi micro) | 16-17/10 | per 1 contratto: MES ≈ 6 mila, MNQ ≈ 11 mila, MGC ≈ 9 mila, MCL ≈ 3 mila, ZN ≈ 6 mila, M6E ≈ 1,6 mila CHF; contratti standard 29-114 mila CHF | no |
| E5 | anticipo del ribilanciamento GSCI | indici GSCI | 06/10 | non misurato | no |
| E6 | tendenza su un portafoglio di micro | micro su più classi | 15/11 | a 15 000 CHF entrano 2 classi (ne servono 3), potenza 15-17 %; 3 classi da 30 000-40 000 CHF; potenza del 60 % mai fino a 1 000 000 CHF con Sharpe 0,25 | no, non provato (cancello del capitale) |
| E7 | orizzonti lunghi, mercato per mercato | GC, ES, NQ, CL, SI, 6E, ZN/ZB | 17/11 | a 15 000 CHF, a orizzonte di giorni, nessun micro su oro, S&P, Nasdaq, petrolio e argento; argento ≈ 70 000 USD | no, non provato (potenza) |
| E8 | famiglie di mercati (materie prime) | 15 materie prime | 17-19/11 | a 15 000 CHF un micro per volta; tutti insieme la garanzia è il 52 % del capitale, a 30 000 CHF il 26 %; con la regola degli orizzonti lunghi a 15 000 CHF solo MZC, MZW e 1OZ | no, non provato (cancello di potenza della seconda fase) |
| E9 | dimensione delle posizioni del sistema lento | ES, oro, bitcoin | 06/10 | non misurato | no |
| F1 | alta frequenza: reti convolutive, alberi, figure, quote | oro | 15/10 | non misurato (contratto non scritto in mappa di copertura) | no |
| F2 | modello sul singolo scambio | MGC | 10/09 | rif. MGC ≈ 9 mila CHF | no |
| F3 | sbilanciamento al primo livello, verso a 15 minuti | MNQ | 16/10; Parte E il 19/11, non rifatta | rif. MNQ ≈ 11 mila CHF | no |
| F4 | ordini limite e offerta passiva di liquidità | NG, NQ, CL; oro; MNQ, MES, MGC | 05/09-12/11 | non misurato | no |
| G1 | flusso degli ordini sui perpetui | SOLUSDT, DOGEUSDT (Binance) | 23/10 | non misurato (sui perpetui il nozionale è libero, senza un minimo per contratto) | no, non provato (0 esaminate per potenza) |
| G2 | scambi grandi e profondità (Parte D) | SOLUSDT, DOGEUSDT | 19/11 (dati 2023-11 → 2026-01) | non misurato | no |
| G3 | squilibrio dei compratori aggressivi | btc, eth | 02/10 | non misurato | no (risultato non salvato) |
| H1 | opzioni sull'oro e ultimi tentativi | opzioni su GC, oro, bitcoin, argento | 05-14/09 | non misurato | no |
| H2 | premio di volatilità sugli indici Cboe | indici Cboe | 10/09 | non misurato | no, non un vantaggio |
| H3 | premio di volatilità con XSP e VIX corto | XSP, VIX | 05/10 | non misurato | no |
| H4 | il quando con opzioni in scadenza nel giorno | opzioni MES, MNQ, XSP (oro come informazione) | 13/11 | 140-270 USD di rischio per operazione (uno straddle micro o XSP, un contratto per gamba); su SPXW, NDXP, ES, NQ e GC uno straddle costa 1 000-11 000 USD | no |
| I1 | direzione giornaliera, GBM e logistica | bitcoin, ether, litecoin, solana, chainlink, xrp, MGC | 29-30/09 | non misurato | no |
| I2 | esplorazione larga sulle cripto | bitcoin, ether e altre (micro MBT, MET) | 01/10 | MBT, MET: non negoziabili per i retail di IB UK | no |
| I3 | ultimo giro: lungo/corto, eventi estremi | cripto, MGC | 30/09-01/10 | non misurato | no |
| I4 | bersagli pesati sui soldi | bitcoin, ether (MBT) | 02/10 | MBT: non negoziabile per i retail di IB UK | no |
| I5 | bitcoin nella mappa dei margini, costi Binance | bitcoin (Binance) | 16/10 | nessun minimo per contratto: nozionale libero, frazioni di BTC | no |
| I6 | vendere bitcoin nelle ore americane (descrizione) | bitcoin | 14/09 | non misurato | no, non provato |
| J1 | strategie su borse cripto: coppie, tasso di finanziamento, basis | cripto (Deribit, Binance, Bybit, KuCoin) | 04/10 | non misurato | no |
| J2 | tasso di finanziamento al contrario | bitcoin | 06/10 | non misurato | no |
| J3 | incasso del tasso di finanziamento (Parte C) | BTC, ETH, SOL (Binance) | 19/11 (dati 2020-01 → 2026-01) | simulata con 15 000 CHF (18 204,81 USD): la posizione sta sopra i minimi (9 095,92 USDT per gamba al primo ingresso di C01), ma 323 ribilanciamenti giornalieri su 730 (44,2 %) stanno sotto il minimo di 100 USDT | no |
| K1 | long per asset a rischio controllato | MES, MGC (BTC ritirato) | certificato il 13/09, ricertificato il 09/10 | ES: 1 MES chiede ≈ 21 500 USD all'esposizione media e ≈ 11 200 USD al tetto di 1,5; per non avere mesi a 0 contratti, 50 000 USD; MGC non misurato | no, non un vantaggio (ES passa il criterio d'investimento, l'oro lo tocca al limite; è esposizione al mercato) |
| K2 | portafoglio di ETF a volatilità gestita | ETF | 05/10 | non misurato | no, non un vantaggio |
| Z1 | celle mai eseguite: azioni USA, classifica di future | — | 11/09 | non pertinente | no, non provato |
| L1 | informazioni non di prezzo già nel registro, rilette | tutti | 29/08-19/11 | non misurato (righe già contate nelle famiglie sopra) | no |
| L2 | mappa di 127 coppie fonte-mercato | circa 30 mercati | 19/11 | non misurato | no, non provato |
| L3 | potenza delle 10 prove con informazioni non di prezzo | materie prime, ES, NQ, ZF, ZT, 4 valute | 19-20/11 | non misurato: il capitale andava «riportato a parte nel B2», che non è partito | no, non provato (potenza) |
| L4 | struttura a termine come segnale | 14 materie prime | 19-20/11 | non misurato | no, non provato (chiusa per regola) |
| L5 | coppie chiuse dalla regola senza numero | vari | 19-20/11 | non misurato | no, non provato |
| — | pilota del flusso degli ordini su MNQ (non nella mappa) | MNQ (MNQZ3, ottobre 2023) | 15/11 | rif. MNQ ≈ 11 mila CHF per 1 contratto; per il pilota non misurato | no, non provato (bozza non sigillata, P(SÌ) 0 %) |

### Appendice H. La mappa di copertura completa (112 linee)

Le 112 linee dello studio alla chiusura totale del 27/11/2026, ognuna con uno solo di tre stati: **provata** (54),
**non esaminabile** (40, con il calcolo di potenza), **fuori portata** (18, con l'ordine di grandezza del costo o il motivo per cui non si può dare). Linee senza stato: 0. Il file
`ledger/coverage_map.csv` ha le stesse righe, con la riga di linea in inglese e l'allegato (sezione 8.12, blocco C) [N210]. Le righe
«provata» senza potenza valgono «non rilevata», non «falsa» (sezione 10.3). Il costo di un giro è dato solo come ordine di
grandezza (sezione 5.4).

| id | linea | stato | motivo | allegato (potenza o costo; per le provate, verdetto e registro) |
|---|---|---|---|---|
| A1 | Catena LSTM + filtri + uscita ad alberi (oro, bitcoin) | provata | Ritirato: il guadagno pubblicato veniva dal prezzo d'ingresso con look-ahead (31/08) | verdetto: ritirato; registro: 22 righe research_office (27 nel rapporto) |
| A2 | Rivalidazione LSTM, 14 tecniche | provata | 0 confermate su 14; AUC del verso 0,489-0,494; l'«energia» è volatilità nota | verdetto: 0 CONFIRMED, 9 FALSIFIED, 3 INCONCLUSIVE, 2 INVALID; registro r678-689 |
| A3 | Istanti scelti da LSTM contro istanti scelti da GBM | provata | 12 su 342 con lordo sopra zero, spiegate da ora e volatilità; max +0,75 bps contro ~2,2 di costo | verdetto: lordo nullo; registro r3481-3822 |
| A4 | LSTM (terza revisione) e regole classiche su 28 fondi quotati | provata | Smentita: la tendenza perde contro il caso 11 volte su 11. La frase vale solo per le 30 regole con ingressi a caso; per la rete LSTM e gli stadi 0 sugli ETF il caso era difettoso per i segnali lunghi e il «no» resta per gli altri criteri (errata 102) | verdetto: smentita; nessuna riga nel registro (solo rapporto) |
| B1 | ML su barre 1-5 minuti (alberi, foreste, stati, 5 tecniche), oro e bitcoin | provata | 0 candidate; lordo oro +0,03 bps contro 0,67 di costo | verdetto: smentita; registro 22 righe (1 mai eseguita) |
| B2 | «Triangolo» (quando, quanto, tempo, verso) e quando/quanto definitivo | provata | 0 su 20 celle e 0 su 405 prove in soldi; lordo max +0,91 bps contro 3,0-3,8 | verdetto: 0/20, 0/405; fuori dal registro (solo rapporto) |
| B3 | Verso nei momenti del rilevatore, oro (modulo direzione) | provata | 0 su 192 al pareggio; 51,6 % giusto contro 55-59 % richiesto | verdetto: 0/192; registro r2970-3161 |
| B4 | Dieci bersagli per il GBM con prova in soldi (v2) | provata | 0 promossi; lordo max +2,6 bps (solo 2020) | verdetto: 0/10; registro r3471-3480 |
| B5 | Mappa di pareggio per ampiezza, oro 120-480 minuti | provata | 0/200; punto scelto −0,7 punti contro MDE 2,6: da 240 minuti senza potenza (non rilevato) | verdetto: 0/200; registro r3162-3374 |
| B6 | Nove famiglie di indicatori tecnici sull'oro | provata | 8 su 8 smentite; lordo da −0,57 a +0,19 bps contro 1,7-1,85 | verdetto: 8/8 FALSIFIED; registro r3943-4385 |
| B7 | Diagnosi col contratto pieno (GC, ES, NQ) e prova notturna zigzag | provata | 0 su 39 anche con contratto pieno; NQ a 240' non batte il restare lungo | verdetto: 0/39, 0 candidate; registro r4386-4442 |
| B8 | Gara di 168 bersagli e sistema adattivo (MNQ, MES, MGC) | provata | 0/168; il netto positivo lo danno anche etichette mescolate (+5,52 bps) | verdetto: 0/168, adattivo non batte il mescolato; registro r4455-4766 |
| C1 | Rilevatore del quando e del quanto, oro | provata | Passa il suo criterio (18 su 21) ma è informazione, non guadagno | verdetto: passa criterio, nessun guadagno; registro r2945-2969 |
| C2 | Stadio 3: scelta di che cosa prevedere (etichette) | provata | Riordino confermato sugli stessi anni 2019-2023; non è una strategia | verdetto: non decisa/integrata; registro r4767-5250 |
| C3 | Stadio 4: il quando e gli indicatori tecnici | provata | Indicatori smentiti; il quando viene da ora e volatilità | verdetto: indicatori FALSIFIED; registro r5251-5262 |
| C4 | Stadio 5: verso oltre la volatilità e ampiezza | provata | Lordo 0,015 a1 (IC −0,12/+0,15) contro ~0,26 a1 di costo; mai confermato su dati nuovi | verdetto: scelto su MNQ/MGC, non distinguibile da zero; registro r5263-5788 |
| C5 | Stadio 6: selezione dei trade a soglie fisse | provata | 0 celle su 32; effetto minimo escluso al 95 % con potenza sufficiente | verdetto: FALSIFIED; registro r5789-5830 |
| C6 | Ritorno sullo Stadio 5: VIX (T3), quando sul sistema lento (T2) | provata | T3 smentita; T2 solo descrittiva dopo errore di metodo (ERRATA 64) | verdetto: T3 FALSIFIED, T2 descrittiva; registro r5831-5836 |
| C6-T1 | Flusso degli ordini come verso su MNQ (T1 del ritorno sullo Stadio 5) | non esaminabile | Non eseguita: potenza 54,8 % e 6,4 % sotto il 60 % | potenza 54,8 % / 6,4 % (RF:491; M3 riga 9) |
| C7 | Dal quando al sistema 60-240 minuti, uscite, ordine limite (milestone 12/11) | provata | 0 candidati; 354 righe di verso su 372 senza potenza (non rilevato); lordo positivo spiegato dal mercato | verdetto: 0 candidati; registro r5837-6908 |
| C8 | Sistema completo dentro la giornata su MNQ, prova unica | provata | No: −28 029 USD sul 2020-2023; potenza 8 % (non rilevato) | verdetto: NO (validator); registro r7055-7281 |
| D1 | Rottura prima ora (ORB) e momentum intraday (tredici famiglie) | provata | 0 passano; lordo positivo ma sotto i costi (NG +10,4 contro 16,2 bps) | verdetto: 0 passano; registro r786-1924 |
| D2 | Le altre undici delle tredici famiglie (Donchian, EIA, COT, stagionalità, ritorno alla media...) | provata | 0 passano; per la maggior parte non rilevabili (842 celle su 1 115 senza potenza, errata 95) | verdetto: 0 passano; registro r786-1924 |
| D3 | Fabbrica di regole intraday, oro/argento/bitcoin | provata | Nessuna batte il caso; cancello economico non passa | verdetto: 0; registro r699-728 |
| D4 | Regole giornaliere e filtri per stare lunghi (notte, gap, premi, regimi) | provata | Scartate o smentite; salto d'apertura MGC +27 → +15 fuori campione, p 0,15 | verdetto: smentite; registro 14 righe |
| D5 | Deriva notturna degli indici | provata | 3 su 11 passano l'esplorazione, mai confermate; il verdetto 0/11 era sbagliato (errata 99) | verdetto: 0/11, corretto in 3/11; registro r2879-2889 |
| D6 | Selezione larga di 70 regole lungo/corto e conferma delle finaliste | provata | Finaliste non confermate (Holm p 0,0679) | verdetto: non confermate; registro r1925-2118 |
| E1 | Paniere di 6 micro future: momentum, carry, valore relativo | provata | Non dimostrata: fuori campione non batte lo stare in acquisto. Il confronto col caso (p 0,42) non è valido per i segnali a 12 mesi: il caso conteneva parte del guadagno. Vale per la tendenza a 12 mesi; il carry puro e le versioni a 1 e 3 mesi non sono toccati; per la combinazione di carry e tendenza a 12 mesi il p non è affidabile, e il «no» resta per l'intervallo fuori campione, che comprende lo zero; per la classifica a 12 mesi il p non vale ma il «no» resta per altre prove. L'etichetta storica era «smentita» (FALSIFIED) e questo sostegno è caduto (errata 101) | verdetto: FALSIFIED; registro r615-624 |
| E2 | Tendenza su 13 e 26 mercati con fondi quotati dal 1993 | provata | Regge solo sulla cripto; non regge fuori campione (+3,2 → +0,45) | verdetto: smentita; registro r661-667 |
| E3 | 49 future: 20 regole, carry, cinque strategie nuove | provata | 0/20, 0/5; carry chiuso (una conferma sì, una no) | verdetto: 0/25; registro r3823-3849 |
| E4 | Mappa dei margini: 7 future, NQ ed ES, rifacimento oro, sistema S1 | provata | Nessun mercato selezionabile; 0/78; 0/15; NQ 240' +3,4 bps p 0,06 senza potenza | verdetto: 0/78, 0/15; registro r2-605, r3850-3942 |
| E4-NE | 216 celle dichiarate nella mappa dei margini e mai eseguite (nessun mercato selezionato) | non esaminabile | Cancello di selezione non passato; la cella eseguita più favorevole è la r601 secondo il validator (0,37 % col metro, 19,8 % senza decadimento; il proposer aveva usato la r3897, 0,04 % / 0,83 %, che tocca anche il 2024-2025); il 60 % chiederebbe ~50 anni di segnali a effetto pieno | potenza 0,37 % (×0,42) / 19,8 % (senza decadimento), validator su r601 (proposer 0,04 % / 0,83 % su r3897), limite superiore dalla cella più favorevole; C_POTENZA.md §3 |
| E5 | Anticipo del ribilanciamento degli indici di materie prime | provata | Fallita in esplorazione: Sharpe lordo −0,09 e −0,44 | verdetto: FALSIFIED; registro r2914-2915 |
| E6 | Tendenza su 20-30 mercati / portafoglio di micro | non esaminabile | Cancello del capitale non passa: a 15 000 CHF 2 classi su 3; potenza 15-17 % | potenza 15-17 % (RF:515; RS:1024) |
| E7 | Orizzonti lunghi: 292 celle nuove (2 ore-giorni) | non esaminabile | 247 su 292 sotto il 60 % contro Sharpe 0,5; la più alta, l'argento, 15,8 % | potenza: 247/292 < 60 %, max 15,8 % (M3 riga 15) |
| E8 | Famiglie di materie prime: fase coi modelli e singolo mercato su storia lunga | non esaminabile | Cancello B2: 2,56 contro 3,63 scommesse indipendenti; singolo mercato al più 36 % | potenza max 36 % (M3 riga 14); N_eff 2,56 (REG:r7298-7301) |
| E9 | Dimensione delle posizioni del sistema lento (volatilità oraria, mensile, minimi) | provata | Non batte la semplice volatilità bersaglio su tutti e tre (ES 0,19 contro 0,97) | verdetto: non batte il benchmark; registro r2918-2944 |
| F1 | Reti convolutive, alberi, figure di prezzo, quote (oro 1-5 minuti) | provata | 0 su 96; 48,5-52,5 % giusto contro 51,6-56,1 % richiesto | verdetto: 0/96; registro r3375-3470 |
| F2 | Modello sul singolo scambio (tick) su MGC | provata | 2 smentite, 1 non valida; AUC 0,494-0,547, 0 sopravvissuti su 9 con BH al 10 % | verdetto: 2 FALSIFIED, 1 INVALID; registro r674-676 |
| F3 | Sbilanciamento al primo livello del libro, MNQ a 15' nei momenti del quando | provata | Livello del caso: 50,11 % contro 50,86 % di pareggio, p 0,985 (la Parte E non è stata rifatta, Dennis 19/11) | verdetto: caso; registro r364 |
| F4 | Ordini limite e offerta passiva di liquidità (NG, NQ, CL, oro, micro) | provata | 0 su 24; offerta passiva −16,7 USD per contratto; prove senza potenza (non rilevabile) | verdetto: 0/24; registro r2890-2913 |
| G1 | Flusso degli ordini sui perpetui (Solana, Dogecoin), 23/10 | non esaminabile | 0 esaminate: potenza 9-28 % | potenza 9-28 % (RS:1026); registro r4443-4454 (misura) |
| G2 | Scambi grandi sbilanciati a 15 e 60' e profondità (cripto, 19/11): celle D1 e D3 | provata | D1 e D3 non passano: lordo −0,18 e +0,47 bps contro ~10,8 di costo | verdetto: 2 FALSIFIED; registro r7294-7296 |
| G2-D2 | Cella D2 a 60 minuti del flusso cripto | non esaminabile | Non esaminata: potenza 48,5 % calcolata prima dei prezzi | potenza 48,5 % (RF:534, :594) |
| G3 | Squilibrio dei compratori aggressivi su bitcoin ed ether, 15' 1h 4h | non esaminabile | Eseguita ma risultato solo stampato, non salvato: nessun p. Lordo di letteratura 0,5-1 bps per quarto d'ora contro 15-20 bps per giro del costo cripto più basso letto (blocco A): netto negativo | potenza ≤ α (0,006 %) in soldi; come domanda lorda 7,5 % col metro, 97,0 % senza decadimento; C_POTENZA.md §3 |
| H1 | Opzioni sull'oro (straddle, vendita di volatilità, ampiezza LSTM) e ultimi tentativi | provata | Scartate/smentite: calendar +3,4 USD/oncia contro 8,0 di spread | verdetto: scartate; registro r653-660, r671-673 |
| H2 | Premio di volatilità sugli indici CBOE (36 anni) | provata | C'è ma è un premio per il rischio: +1,4 %/anno, IC −0,9/+3,7 | verdetto: non un vantaggio; registro r668-670 |
| H3 | Premio di volatilità con opzioni XSP e VIX corto | provata | 0 su 21: lordo negativo o non distinguibile | verdetto: 0/21; registro r2858-2878 |
| H4 | Il quando senza direzione: opzioni 0DTE nei momenti del quando (prezzi stimati dal VIX) | provata | «Chiuso, senza margine»: realizzato 0,81 del prezzato contro pareggio 1,0155; potenza 27 % (prezzi NON veri) | verdetto: chiuso senza margine; registro r6909-7054 |
| H5-O1 | O1: straddle comprato al primo allarme del «quando» e tenuto a scadenza contro straddle a ora uguale in sessioni a caso, con prezzi veri (S&P 500, Nasdaq, oro) | non esaminabile | Potenza centrale 0,09 % S&P 500, 0,05 % Nasdaq, 0,02 % oro (prudente 0,03 / 0,02 / <0,01 %; senza decadimento 1,99 / 0,79 / 0,21 %); sotto il 40 %: non si compra. Sessioni con scadenza in giornata 2019-2023: 917 / 646 / 414, ne servirebbero circa 20 300 / 21 000 / 22 600 | potenza 0,09 / 0,05 / 0,02 % (B_POTENZA.md, Esito); nessun acquisto; il massimo informativo 41,7 % (S&P 500) mette insieme tutte le scelte favorevoli e non decide |
| H5-O2 | O2: rendimento netto medio dello straddle all'allarme dopo i costi reali, con prezzi veri (S&P 500, Nasdaq, oro) | non esaminabile | Potenza centrale e prudente < 0,01 % nei tre mercati: il rendimento medio lordo dello straddle 0DTE è negativo in letteratura (Almeida, Freire e Hizmeri 2025). Sotto il 40 %: non si compra | potenza < 0,01 % (B_POTENZA.md, Esito); con μ₀ −2 % senza decadimento 1,78 / 0,71 / 0,19 % (§3); massimo informativo a costi zero 69,5 % S&P 500, 27,2 % con i costi |
| H5-O3 | O3: vendita di volatilità a rischio limitato con prezzi veri = indici Cboe CNDR (iron condor) e BFLY (iron butterfly), S&P 500, mensile, live dal 2015 | provata | Registro p4_cndr_bfly_rischio_definito_live (10/09/2026): FALSIFIED. Prezzi veri e gratuiti, già in casa; per l'S&P 500 il premio di varianza 0DTE dà potenza sotto il 40 % nello scenario centrale, quindi descrittiva | verdetto: FALSIFIED; registro r669; B_POTENZA.md §4 (O3 descrittiva); la r669 è la stessa riga già contata in H2 (r668-670): non è una prova nuova, il conteggio la vede una volta |
| H5-O3n | O3n: la stessa vendita di volatilità a rischio limitato al netto dei costi reali delle code (ali comprate), con quote vere | non esaminabile | Potenza S&P 500 (916 sessioni) con i costi delle 4 gambe: 0,0 % con μ₀ −2 %, 1,8 % con μ₀ −10 % senza decadimento, 97,5 % solo nel caso μ₀ −20 % senza decadimento; nello scenario centrale (μ₀ −10 %, ×0,42, con i costi) sotto il 40 %, praticamente nulla. In più mancano le voci delle opzioni SPX in COSTI_IBKR.json (le scrive solo Dennis, delega §3.4) | potenza 0,0 / 1,8 / 97,5 % (μ₀ −2 / −10 / −20 %, senza decadimento, con i costi); col metro ×0,42 a costi zero 0,0 / 1,4 / 30,7 %; B_POTENZA.md §4 (costi delle 4 gambe = il doppio dello straddle, informativi, non da COSTI_IBKR.json); dati: quote OPRA delle put SPX/SPXW/XSP alle 15:45 ET già in casa, comprate per 88 USD a ottobre (B_FONTI_PREVENTIVO.md:84), nessuna spesa nuova |
| H5-T18 | T18: opzioni direzionali comprate su un segnale | fuori portata | Scartata il 14/11 (M3 riga 25: almeno 4 prove vicine smentite); B_POTENZA calcola solo gli straddle O1/O2, non questa linea: potenza non calcolata; servirebbero le stesse quote delle opzioni del blocco B | costo dati dal preventivo del blocco B (formato minimo, 2019-2023): Databento GLBX ≈ 15,7-18,4 USD per mercato (≈ 51 USD i tre; prudente ≈ 275 per mercato); ThetaData 40 USD (dal 2020) o 80 USD (2019-2023); sopra i 20 € per tre mercati |
| BRK | Confronto dei broker accessibili a un residente svizzero (costi per giro) e ricalcolo-scenario | provata | Ricalcolo-scenario (aritmetica su numeri salvati, non una prova): con il broker più economico non cambia niente. Commissione 0: risparmio medio 0,09 bps per giro sui contratti interi (0,08 sui micro) contro costi 0,4-0,9 bps; righe con netto > 0 da 313 a 349 (36 cambiano segno, al massimo +0,6 bps); limite inferiore sopra zero da 7 a 8 righe. Fra i broker di future leggibili e raggiungibili (IBKR, Saxo, Swissquote) IBKR è il più economico; NinjaTrader Lifetime (paese non verificato) è sopra commissione 0 | verdetto: ricalcolo-scenario, nessun cambio; A_SCENARIO.md, A_SCENARIO_ELENCO.csv (1 424 righe), A_TABELLA_BROKER.md |
| BRK-C | Le 12 candidate nuove del ricalcolo-scenario (9 sui contratti interi, 3 sui micro), elencate e non provate | non esaminabile | Potenza 0,002-0,012 % (pari alla soglia α/N, cioè a un effetto nullo): effetti da +0,01 a +0,22 bps contro dev. standard di 20-75 bps; l'effetto minimo al 60 % è 1,3-9,3 bps | potenza proposer 0,002-0,012 % (A3_POTENZA.md); validator con codice proprio 0,0023-0,0122 % (A3_VALIDATOR.md); sensibilità fino al 18 % solo con la combinazione estrema sulla candidata 10 |
| I1 | Direzione giornaliera cripto con alberi e logistica, tre giri | provata | 0 su 42, 0 su 84, 0 su 84; non batte il restare lunghi | verdetto: 0/210; registro r2119-2328 |
| I2 | Esplorazione larga: monete insieme, orizzonti brevi, secondo livello, regimi | provata | 0 candidati; orizzonti brevi: verso c'è (+4,17 punti) ma lordo +0,34 contro 2,65 bps | verdetto: 0 in conferma; registro r2329-2424 |
| I3 | «Ultimo giro»: lungo/corto, pannello, eventi estremi | provata | 0 su 84 (E2); eventi estremi Holm 1,000 | verdetto: 0/84; registro r2425-2790 |
| I4 | Bersagli pesati sui soldi, bitcoin ed ether | provata | 0 su 2 in conferma; netto positivo non distinguibile dal caso | verdetto: 0/2; registro r2791-2834 |
| I5 | Bitcoin nella mappa dei margini con costi Binance | provata | 0: netto per segnale da −4,4 a −13,2 bps; 64 celle mai eseguite (riga N31b) | verdetto: 0; registro r358-605 e r478-613 |
| I6 | Vendere bitcoin nelle ore americane (solo descrizione) | fuori portata | Mai provato: lordo descritto 5,7 bps/giorno sotto il costo 6,4; MBT non negoziabile da retail IB UK. Blocco A: la cripto più economica letta è Binance 0,10 %/lato (20 bps per giro, 15 con BNB), accesso di un residente svizzero non verificato; spread non pubblicato; Coinbase non leggibile (HTTP 403) | cosa servirebbe: broker cripto accessibile a un residente svizzero con costo sotto il lordo (oggi 20 bps per giro letti contro 5,7 bps/giorno); costo 0 per i dati (pubblici) |
| J1 | Strategie su una borsa cripto: coppie, incasso del tasso, differenza col CME | provata | Conferma non passata (Deribit +0,03 %/anno sul T-bill) | verdetto: conferma fallita; registro r2835-2840 |
| J2 | Tasso di finanziamento «al contrario» su bitcoin | provata | Sharpe 1,12 in esplorazione, 0,22 in conferma: non regge | verdetto: non regge; registro r2916-2917 |
| J3 | Incasso del tasso su BTC, ETH, SOL, 12 varianti (replica di J1, 19/11) | provata | 12 su 12 smentite; 10 rendono meno del T-bill dopo i costi; esito non indipendente da J1 | verdetto: 12/12 FALSIFIED; registro r7282-7293 |
| J3-V | Varianti non provate dell'incasso del tasso (altre borse, ribilanciamento raro, ordini limite, garanzie) | non esaminabile | A leva 1× potenza al più 0,3 %; a 3× 86 % solo col tasso più favorevole, 11 % col tasso osservato | potenza 0,3 % (1×), 11 % (3×, tasso osservato) [N131] (RS:1029) |
| J3-R | Rischi che il conto del tasso non vede (fallimento/blocco borsa, depeg, chiusura forzata, fisco, cambio) | fuori portata | Eventi di coda e di controparte: nessun dato che li misuri; non entrano in un conto storico | costo non dato, motivo: nessun fornitore né dato misura gli eventi di coda e di controparte (fallimento o blocco di una borsa, depeg, chiusura forzata), quindi non esiste un prezzo da pagare; servirebbero una storia di eventi di controparte e il quadro fiscale svizzero |
| K1 | Long per asset a volatilità bersaglio 10 %, ES e oro (bitcoin ritirato) | provata | ES passa; oro al limite (mesi positivi 50,0 %); bitcoin non passa; non deployable | verdetto: certificato (non un margine); registro r736-738 |
| K2 | Portafoglio di ETF a volatilità gestita | provata | Passa il criterio d'investimento; Sharpe 0,82 contro 0,66 del 60/40 fisso, non significativo | verdetto: non un vantaggio; registro r2841-2857 |
| L1 | Le 10 prove con CFTC, giorni BLS/Fed, aste del Tesoro, curva, composita | non esaminabile | Nessuna al 60 % col metro sigillato: composita 19,6 %, aste 2 anni 10,4 % | potenza max 19,6 % (M3 riga 16; RS:1031); registro r7302-7312 |
| L2 | 12 coppie fonte-mercato col lavoro non letto (meteo→gas, EIA, WASDE, Crop Progress, OPEC...) | fuori portata | Testi a pagamento o bloccati: senza la cifra del lavoro non c'è effetto per la potenza | costo non dato, motivo: i testi sono a pagamento o bloccati e nessun file del progetto riporta un prezzo (M3:97); il prezzo non cambierebbe lo stato, perché senza la cifra del lavoro non c'è un effetto per calcolare la potenza |
| L3 | 59 coppie senza numero di letteratura; scorte con data di pubblicazione | fuori portata | Nessuna cifra operabile; le scorte con data di pubblicazione non sono gratuite (tranne 4 energie EIA, 7,9 %) | costo non dato, motivo: per le 59 coppie non esiste una cifra di letteratura (non si compra); per le scorte con data di pubblicazione nessun file riporta un prezzo (M3:98); le 4 energie EIA sono gratuite (potenza 7,9 %) |
| M1-V5v | V-5: verso a 5 minuti con volumi aggressivi su MNQ contro nullo a pari esposizione | fuori portata | Potenza 62,1 % ma dati (trades 2019-2023) 630-1 265 USD contro tetto 20 EUR; nessun acquisto (Dennis 26/11) | costo 630-1 265 USD (centrale ~950, 30-60× il tetto); fonte stima preventivi Databento in casa, non da listino (M3:71) |
| M1-V5c | V-5: pagare i costi | non esaminabile | Potenza 0 % | potenza 0 % (RS:1032; FB) |
| M1-V15 | V-15 / V-30 / V-60: verso con volumi | non esaminabile | Potenza 0,0-0,05 % | potenza 0,0-0,05 % (RS:1032; FB) |
| M1-VAL | V-allarme a 30 e 60 minuti (solo nei momenti del quando) | non esaminabile | Potenza 0,0-0,05 % (validator 0,0 %) | potenza 0,0-0,05 % (FB) |
| M1-VG | V-giorno: squilibrio del giorno sul giorno dopo | non esaminabile | Potenza 0,16 % | potenza 0,16 % (FB) |
| M1-MES | Stesso su MES | fuori portata | Non partita: stesso acquisto non consentito dal tetto; stessa letteratura di M1-V5v | costo dati: stesso ordine di grandezza di M1-V5v, centinaia di USD contro il tetto di 20 euro; tariffa ≈ 1,25 USD per milione di scambi ricavata dai preventivi in casa (A_DATI_PREVENTIVO.md:56-62; MES 120,84 USD per 96,5 milioni di scambi in un anno); stima interna, non da listino |
| M1-X | Volume non firmato nel quando | provata | Già provata nello Stadio 4: colonne volume_rel_log e l1_volrel_mod fra le candidate del quando | verdetto: nello Stadio 4 (C3); registro r5251-5262 |
| M2-G1 | G1: tendenza a 12 mesi / prezzo sopra la media a 10 mesi, storia dal 1926 | non esaminabile | Potenza 1,2 % (38,5 % senza decadimento) | potenza 1,2 % (RS:1033; FB; REG:r7348) |
| M2-G2a | G2a: settori 12-1 | non esaminabile | Potenza 0,1 % | potenza 0,1 % (FB) |
| M2-G2b | G2b: settori più forti | non esaminabile | Potenza 1,3 % (41,7 % senza decadimento) | potenza 1,3 % (FB) |
| M2-G2c | G2c: paesi più forti | non esaminabile | Potenza 0,4 % | potenza 0,4 % (FB) |
| M2-G34 | G3/G4: ADX, DMI e uscita sull'esaurimento della tendenza | non esaminabile | Non fattibile come scritta (mancano massimi e minimi); potenza fase A 2,1 % e 0,5 %, ricalcolata: effetto nullo, potenza = α | potenza 0,01 % (α) col metro e senza decadimento: effetto nullo negli USA dopo gli anni '80 (B2_RICALCOLO.md:172-173, :246-247; C_POTENZA.md §3); costo dati OHLC Norgate 148,50 USD/6 mesi, 270 USD/12 mesi (licenza non letta) |
| M2-ETF | Flussi settimanali aggregati degli ETF | non esaminabile | Massimo 37,6 % con correlazione ottimista; dati rivisti senza data di pubblicazione: non causale | potenza max 37,6 % (M3P: flussi_etf_settimanali_ici; M3:82) |
| M3-NG | Rottura dei primi 30' con filtro volume su gas naturale (contratto intero) | non esaminabile | Netto ~+15 bps ma potenza 2,07 % (validator 2,1 %); servirebbero ~42 bps | potenza 2,07 % / 2,1 % (RS:1035; REG:r7355-7357) |
| M3-CL | Continuazione EIA dei primi 15' sul greggio (contratto intero) | non esaminabile | Netto ~+10 bps ma potenza 0,67 % (validator 0,7 %); servirebbero ~44 bps | potenza 0,67 % / 0,7 % (RS:1035) |
| M3-NQ | Gap d'apertura continuato fino alla chiusura su NQ (contratto intero) | non esaminabile | Netto ~+2 bps ma potenza 0,07 % (validator 0,14 %); servirebbero ~11-14 bps | potenza 0,07 % / 0,14 % (RS:1035) |
| N-X1 | Libro ordini completo (MBO, MBP-10) su MNQ, MES, MGC | fuori portata | Mai comprato; a quella scala contano vicinanza ai server e tariffe da membro | costo non dato, motivo: la pagina prezzi di Databento non riporta la tariffa per schema di GLBX.MDP3 (aperta il 26/11; A_DATI_PREVENTIVO.md:54-56); solo un preventivo vero (get_cost, con la chiave) la dà; si sa soltanto che i trades costano ≈ 1,25 USD per milione di scambi, e il libro completo ha più record dei trades; vicinanza ai server e tariffe da membro non sono questione di prezzo |
| N-X2 | Alta frequenza sotto il secondo (scambi al ms, latenza) | fuori portata | Retail: snapshot 250 ms e ~113 ms verso Chicago contro 42 µs | costo non dato, motivo: colocation e tariffe da membro non hanno un listino pubblico nei file del progetto; la barriera è fisica più che di prezzo (snapshot 250 ms e ~113 ms verso Chicago contro 42 µs; RDR §11.7) |
| N-06 | Deriva dopo gli utili (PEAD) sulle azioni | non esaminabile | Effetto nullo dal 2006 nei grandi titoli; potenza = alfa 0,05 % | potenza 0,05 % (M3:81); dati: Norgate Platinum 346,50 USD/6 mesi, Diamond 433,13 USD/6 mesi (URL P4 in M3) |
| N-08 | Oro e azioni in direzioni opposte nei momenti di paura, la settimana dopo | non esaminabile | Potenza 0,05 % con l'effetto di letteratura; max 21,5 % con d 0,30 | potenza 0,05 %, max 21,5 % (M3:83; M3P) |
| N-10 | Sbilanciamento delle quote con il quando; spread da solo come regola; sbilanciamento medio ultimi 15' sul Nasdaq | non esaminabile | Chiuse dalla clausola, non dai dati; letteratura: verso giusto 0,5035 contro pareggio 0,545 (flusso firmato a 5'), pareggio 52,9 % a 15'; la Parte E è inoltre esclusa da Dennis il 19/11 | potenza 0,0 % (×0,42 e senza decadimento; lorda 0,10 % / 3,2 %): accuratezza di letteratura 0,5035 a 5', 0,5018 a 15' contro pareggi 0,545 e 0,529; C_POTENZA.md §3 |
| N-11a | Primo livello del libro sulle cripto | fuori portata | Quote gratuite solo 6 mesi su 28; cripto non negoziabili da retail IB UK | costo 0 per i dati pubblici Binance, che coprono però solo 6 mesi su 28; per le quote storiche complete nessun fornitore né prezzo nei file del progetto (M3:91) |
| N-11b | Varianti del flusso cripto (altre monete, spot, ordini in attesa, altri orizzonti, verso contrario) | non esaminabile | Chiuse dalla clausola; stessa famiglia di G1 (9-28 %) e D2 (48,5 %: era contro un effetto pari al costo, non contro la letteratura) | potenza ≤ α (0,004 %) col metro e senza decadimento: stesso lordo di G3 su monete meno liquide, costi ≥; C_POTENZA.md §3 |
| N-12 | Dati delle transazioni sulle blockchain; future cripto da cliente professionale | fuori portata | Mai entrati in una delega; decisione di Dennis non presa | costo non dato, motivo: nessun fornitore di dati on-chain né listino nei file del progetto (M3:92); la qualifica di cliente professionale non è un prezzo |
| N-19 | Agenti che operano sulle notizie | fuori portata | Una prova sul passato misura la memoria del modello: serve una prova in avanti per anni | costo non in denaro: servono tempo e un registro in avanti per anni (5 righe proposte, mai partito); nessun costo di dati stimato nei file (M3:99) |
| N-20 | 16 strategie del catalogo della letteratura del 06/10 | non esaminabile | Escluse da un filtro senza prova (effetto non confrontabile o negativo); limiti di capitale e di prodotto restano. Potenza calcolata per le 16 voci: la più alta è 1,27 % (E5, I1) col metro, 41,0 % senza decadimento; il validator, contando 20 serie per C3 (e 7 e 11 per A9 e G3), porta C3 al 41,5 % col metro: sempre sotto il 60 % | potenza max 1,27 % (×0,42) / 41,0 % (senza decadimento) col proposer; C3: 1,8 % col proposer, 41,5 % (×0,42) col validator, che conta 20 serie indipendenti; N a giorni 432+16; H3, H6 negative e L1 nulla = α; dettaglio per voce in C_POTENZA.md §3; limiti: capitale e prodotti |
| N-21 | Obbligazioni → azioni a mesi (T07) | non esaminabile | Versione operabile (un paese) 23-38 % già ad alfa 0,05 senza Holm; pannello non operabile | potenza 23-38 % (un paese), 42-71 % (pannello 8-10 paesi, non operabile) (M3:101) |
| N-22 | Curva del VIX: micro VIX corto in contango coperto (T16) | non esaminabile | Potenza 33 % con Sharpe 0,5 ipotizzato; voce VX non_utilizzabile; 2024-2025 chiuso | potenza 33 % (M3:102) |
| N-23 | Carry valutario sui micro FX (T04) | non esaminabile | Famiglia chiusa da regola sigillata (R3.4: A passa, B fallisce); potenza 34-40 % | potenza 34-40 % (M3:103) |
| N-24 | Copertura dei dealer di opzioni e ETF a leva in chiusura (T26) | fuori portata | Servono gamma e interesse aperto delle opzioni e azioni in circolazione degli ETF a leva: non gratuiti | costo dati OPRA (statistiche): Standard 199 USD/mese, Plus 1 500 USD/mese con contratto annuale, cioè da circa 2 400 a 18 000 USD l'anno (M3:104, fonti P1-P2); per i dati degli ETF a leva nessun prezzo nei file |
| N-25 | Petrolio → azioni (T08) | fuori portata | Legame su un indice fuori taglia, fonte dalla memoria; scartata il 14/11 | costo non dato, motivo: non è questione di prezzo; manca una fonte verificabile e un indice operabile (scartata il 14/11, M3:105) |
| N-27 | Stadi 7-10 della catena (entrata e uscita, dimensione, adattività, giudizio in soldi) | non esaminabile | Mai iniziati; chiusi da Dennis il 13/11; verso degli stadi 5-6 sotto i costi; sistema completo MNQ potenza 8 % | potenza max 8 % (C8) col metro; max 59,96 % senza decadimento (via filtro (b)); stadi 7-9 = prove (a), (b), (c), (d) e E9, B8; C_POTENZA.md §3 |
| N-28 | Esame 2024-2025 per verso, ampiezza, guadagno, costi, sistema | fuori portata | Lo apre solo Dennis (autorizzazione scritta, prova per prova); non è vergine | cosa servirebbe: autorizzazione scritta; costo dei dati 0 (in casa) |
| N-29 | Conferma dal 28/09/2025 (18 file Databento mai convertiti) e cripto dal 2026-02-01 | fuori portata | Periodi chiusi: aspettano il via di Dennis (la conferma è stata letta il 22/12/2026 per il solo «quando», errata 93) | cosa servirebbe: via di Dennis e conversione; costo dati 0 (su disco) |
| N-30 | Costo da istituto per le sei famiglie col lordo positivo; lordo delle 11 senza numero | fuori portata | Nessun libro dei costi da istituto misurato | costo non dato, motivo: non esiste un prezzo; un libro dei costi da istituto si misura solo da membro di borsa (M3:110) |
| N-31b | 64 celle bitcoin su barre Binance (PIANO_Y Fase 3, non eseguita) | fuori portata | Cripto non negoziabili da retail IB UK. Blocco A: la cripto più economica letta è Binance 0,10 %/lato (20 bps per giro), accesso svizzero non verificato; spread non pubblicato; Coinbase non leggibile (HTTP 403); K.6 e K.7 (2 candidate cripto) elencate e non provate, FALSIFICATE in origine | cosa servirebbe: broker cripto accessibile (verifica del paese per Binance); dati 0 |
| Q1 | Uscite intelligenti (stop dinamico, take profit, uscita a barriera) con ingresso al 50 % (mappa §3.1) | non esaminabile | Mai provata come linea a sé; 12 celle (4 uscite × MNQ, MES, MGC): l'effetto massimo plausibile è 0,47 bps contro 0,88-2,17 bps di costo per giro, netto negativo in tutte le celle | potenza netta 0,0 % (decide); lorda 4,1 % col metro, 90,8 % senza decadimento (validator 76-77 %, scarto dal rumore Monte Carlo; solo con l'estensione generosa della continuazione); C_POTENZA.md §2(a) |
| Q2 | Filtro sulla sicurezza del segnale (meta-labeling) sulle regole semplici (mappa §3.2) | non esaminabile | Mai applicato a regole semplici; 3 celle (ultima mezz'ora, metà dei giorni col segnale più forte): MNQ netto +2,77 bps col metro, +7,82 senza decadimento; MGC negativo | potenza 0,68 % (MNQ, ×0,42); senza decadimento 59,96 % (MNQ; validator 59,98 %, 61,4 % con la dispersione delle operazioni tenute: sulla soglia), 51,9 % (MES); decide il metro ×0,42; soglia del 60 %; C_POTENZA.md §2(b) |
| Q3 | Aumento dell'esposizione quando la volatilità sale (mappa §3.3) | non esaminabile | Sul sistema lento (ES, GC) la letteratura va in senso contrario (la volatilità bersaglio non peggiora, esporsi di più ne è lo specchio); le parenti provate sono K1 ed E9 | potenza ≤ α (0,01 %) in ogni scenario, con e senza decadimento; C_POTENZA.md §2(c) |
| Q4 | Combinazione (media) di molte regole semplici (mappa §3.4) | non esaminabile | 3 celle (media equiponderata per mercato, un giro al giorno); le regole sono molto correlate (7 su 10 delle migliori sono una sola idea); netto MNQ +1,17 bps col metro, MGC negativo | potenza 0,11 % (MNQ, ×0,42); senza decadimento 17,9 % (MES 10,8 %); lorda 0,99 % / 43,1 %; C_POTENZA.md §2(d) |

### Appendice I. L'estensione ad alta frequenza (dicembre 2026)

Aggiunta nella versione 2.2.0, in un file a parte: `report/ESTENSIONE_ALTA_FREQUENZA.md`. Un terzo modello che filtra le
operazioni della strategia completa (MNQ e MGC, 5-120 minuti) è FALSIFIED nelle cinque celle con un verdetto possibile e
non deciso dove la potenza manca; il suo netto stimato è negativo in tutte le nove misurate. Il flusso degli ordini non è
stato misurato: per la regola sigillata i suoi dati non valgono la spesa, e non è stato comprato niente. Le conclusioni della sezione 13 non cambiano.

### Appendice J. Controlli descrittivi contro una distribuzione nulla (versione 2.2.1)

Versione 2.2.1, in un file a parte: `report/CONTROLLI_NULLO.md`. I tre confronti che lo studio aveva giudicato
contro un solo riferimento (S1: il portafoglio di ETF a volatilità gestita; il long per asset certificato, ES e GC; E0:
long/short contro sempre-long) si collocano dentro dei nulli: per S1 portafogli fissi casuali e strategie casuali, per il long per asset un'esposizione
casuale, per E0 lati casuali. È un
controllo descrittivo: i verdetti pubblicati non cambiano e nessuna riga è «meglio del caso». Per S1 il nullo a strategie
casuali non si legge (giro fuori dalla banda [0,9; 1,1]); per il long per asset il tratto è 2010-06 → 2025-08, tagliato
prima del periodo di conferma. Le conclusioni della sezione 13 non cambiano.

### Appendice K. Prove di dicembre 2026 dopo la chiusura (versione 2.3.0)

Versione 2.3.0, in un file a parte: `report/PROVE_DICEMBRE_2026.md`. Regole sugli eventi e sulle notizie, un
agente di intelligenza artificiale sugli eventi, la conferma del «quando» sul periodo dal 28/9/2025, regole sugli indici,
falsa rottura, tecniche pubblicate, il verso del Nasdaq entro un'ora e un insieme di sei segnali. Registro in
`ledger/ledger_december_trials_2026-12.csv` (8 199 righe, a parte da `ledger.csv`), risultati netti in
`ledger/ledger_december_net_results_2026-12.csv`. Nessun unico sistema automatico che
valga sempre è stato trovato.
