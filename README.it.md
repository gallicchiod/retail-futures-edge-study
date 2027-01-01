# Esiste un guadagno netto per un privato sui future micro? Uno studio con piani sigillati, 2025-2026

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24624366.svg)](https://doi.org/10.5281/zenodo.24624366)

Ricerca sulla possibilità, per un privato con un conto piccolo, di trovare un guadagno netto e stabile sui future
micro, svolta da Dennis Gallicchio con l'aiuto di agenti di intelligenza artificiale. Lo studio è stato dichiarato chiuso nel
novembre 2026; altre prove sono state fatte nel dicembre 2026 (appendice K). Un articolo preprint derivato dal rapporto è in [`paper/`](paper/paper.pdf) (in inglese; versione italiana breve in [`paper/paper.it.md`](paper/paper.it.md)).

**Che cosa è stato fatto.** Fino al novembre 2026 una persona ha cercato la tecnica che dà il segnale di trading
migliore (quando il mercato sta per muoversi, di quanto, da che parte) e il modo di trasformarlo in un guadagno netto
dopo i costi reali, su più mercati, verificato su dati non usati per sceglierlo. Il piano e i mandati fino al 17/11/2026
fissano come condizione il conto di un cliente al dettaglio di un broker, 10 000-15 000 franchi svizzeri (CHF) e contratti
micro; dal 17/11 il capitale si riporta a parte; nella versione 1.1 dello studio (24/11) l'autore precisa che quella
cifra era un esempio di conto realistico, non un tetto (sezione 1). La ricerca si è chiusa il 20/11/2026. Le versioni di questo studio:

- 1.0 (22/11): lo studio come pubblicato la prima volta;
- 1.1 (24/11): la prova d'esame del «quando»;
- 1.2 (25/11): correzioni, nessun numero cambiato;
- 1.2.1 (26/11): formulazione e costi come ordine di grandezza dopo la revisione finale, nessun risultato cambiato;
- 1.3.0 (26/11): l'estensione del 26/11, nessuna prova eseguita;
- 1.3.1 (27/11): una lettura delle righe dello scenario e gli scostamenti dichiarati dell'ultima campagna (errata 87), nessun numero cambiato;
- 2.0.0 (27/11): la chiusura totale (confronto dei broker, opzioni con prezzi veri, mappa di copertura di 112 linee), nessun numero precedente cambiato;
- 2.1.0 (27/11): i controlli prima della pubblicazione (errata 89, `docs/COST_CHECK_PHASE1.md`), l'articolo preprint in [`paper/`](paper/paper.pdf) e le correzioni dopo la sua revisione da referee ([`paper/REVIEW_RESPONSE.md`](paper/REVIEW_RESPONSE.md), in inglese); nessun numero cambiato.
- 2.1.1 (28/11): titolo senza «pre-registered»; nessun numero cambiato.
- 2.1.2 (28/11): dichiarazione dell'autore, §9.3 completata; nessun numero cambiato.
- 2.1.3 (28/11): dichiarazione dell'autore senza la frase sui listini, che l'autore non aveva controllato; nessun numero cambiato.
- 2.1.4 (28/11): versione per l'archivio Zenodo (DOI), nessun contenuto cambiato.
- 2.2.0 (8/12): l'estensione ad alta frequenza di dicembre 2026 ([appendice I](report/ESTENSIONE_ALTA_FREQUENZA.md)); il filtro è FALSIFIED nelle cinque celle con un verdetto possibile e non deciso dove la potenza manca, con un netto stimato negativo in tutte le nove misurate; per la regola sigillata i dati del flusso degli ordini non valgono la spesa, e non è stato comprato niente; le conclusioni non cambiano.
- 2.2.1 (9/12, non uscita da sola, compresa nella 2.3.0): controlli descrittivi contro una distribuzione nulla ([appendice J](report/CONTROLLI_NULLO.md)); nessun numero cambiato.
- 2.3.0 (1/1/2027): le prove di dicembre 2026 ([appendice K](report/PROVE_DICEMBRE_2026.md)) e le errata 92-102, che correggono alcuni conteggi e un verdetto delle versioni precedenti e precisano tre affermazioni; letteratura aggiornata all'1/1/2027 (rapporto, 4.6), con la nuova tassa regolatoria e i contratti E-nano (rapporto, 5 e 8.11). Il dettaglio di ogni versione è in [`CHANGELOG.md`](CHANGELOG.md) (in inglese).

Il lavoro è passato da una catena di reti
neurali sull'oro (fase 1, una LSTM: rete a memoria lunga e breve, *long short-term memory*) a una pipeline a stadi con
piani sigillati e alberi a potenziamento del gradiente (GBM, *gradient boosting machine*) sui micro future di
Nasdaq-100, S&P 500 e oro (MNQ, MES, MGC), studiati sui contratti grandi corrispondenti (NQ, ES, GC) (fase 2), e poi ad
altri future, alle cripto, alle opzioni e alle informazioni diverse dal prezzo. Il metodo è diventato più severo lungo il percorso: delle 112
campagne registrate fino al 14/11/2026, 88 avevano un piano sigillato prima dei numeri, 46 una potenza o un controllo
positivo scritti prima della misura, e in 24 il verdetto l'ha dato un validatore separato; il metodo intero è in
vigore solo dall'11-12/11/2026. Le prove sono annotate in un registro: 7 394 righe in 133 campagne (versione 2.1; l'estensione di dicembre 2026 aggiunge 65 righe in un file a parte), 4 117 con un valore
p, dal 29/08/2026 al 27/11/2026, con lacune note. Dal 09/10/2026 i costi dei future vengono da un solo file con i
listini ufficiali del broker e della borsa.

**Conclusioni principali.** Con questi mezzi non è stato trovato nessun guadagno netto confermato: nessuna regola direzionale ha
passato sia l'esplorazione sia una conferma su dati tenuti da parte (la deriva notturna su SPY e QQQ ha passato l'esplorazione in 3 varianti su 11 e non è mai stata confermata, errata 99), e l'ultimo sistema completo dentro la giornata, su MNQ fra il
2020 e il 2023, ha perso 28 029 dollari netti (p 0,81, potenza 8 %: «non rilevato», non «assente»). L'unico risultato
positivo è modesto: un GBM prevede *quando* arriva un movimento grande, non *dove*, con un'AUC (la probabilità che un
momento con il movimento riceva un punteggio più alto di uno senza: 0,5 è il caso, 1 la perfezione) di 0,84-0,86, quasi
tutta orologio e volatilità recente, e il verso che lo accompagna non paga il costo. Provato una volta dopo la chiusura (il 24/11)
sul periodo d'esame 2024-2025, tenuto chiuso dalla pipeline, quel modello regge su dati nuovi sul Nasdaq e sull'S&P 500
(AUC 0,886-0,895; sull'oro la prova non decide), ma lì batte una regola semplice d'orario più volatilità di meno di un
margine utile, e il periodo era stato toccato da prove vicine, quindi anche questo è un'ipotesi di ricerca. L'unica regola certificata, una posizione lunga scalata su una volatilità bersaglio,
passa il suo criterio su ES e lo tocca sull'oro, ma rende meno del semplice restare lunghi.

Con più capitale e contratti interi (il primo, l'S&P 500, da circa 62 000 franchi) con i dati in casa non si è potuto misurare nessun margine: nessuna delle tre candidate migliori si poteva nemmeno esaminare (rapporto, 8.10).

L'ultimo passo, il 27/11 (versione 2.0.0), ha dato uno stato finale a tutte le linee rimaste della mappa di copertura: con il broker più economico che pubblica il suo listino (non è stato verificato se accetta un residente svizzero, errata 88) non cambia niente (le tasse di borsa e lo spread sono uguali per tutti); le opzioni a prezzi veri non sono state comprate, perché la probabilità di scoprire un effetto era sotto lo 0,1 % (la regola ne chiede il 40 % prima di comprare qualunque cosa); e tutte le 112 linee della mappa di copertura hanno ora uno stato: 54 provate, 40 troppo deboli per essere esaminate (con il calcolo di potenza allegato), 18 fuori portata (con un ordine di grandezza del costo e la fonte, o il motivo per cui non si può dare; gli allegati sono l'ultima colonna di `ledger/coverage_map.csv` e dell'appendice H del rapporto).

**Con i mezzi di un privato, fino a 250 000 franchi, non è stato trovato nessun guadagno netto; il 27/11/2026 lo studio è
stato dichiarato chiuso.** Per la sua regola si riapre solo con un dato nuovo o con un cambiamento di costi documentato. In
dicembre 2026 la regola non è stata rispettata (appendice I.1, appendice K, errata 92). Che cosa sappiamo, che cosa non sappiamo e che cosa non si può sapere con questi mezzi è nel rapporto, sezioni 8.12 e 8.13. Lo studio non dimostra che
un vantaggio non possa esistere: dice che cosa non è stato trovato, con quali dati, costi e capitale, e quali sono le
principali cose mai provate (sezione 8 sotto; rapporto, 10.8).

**Dicembre 2026 (versione 2.3.0).** **Lo studio non ha trovato né un guadagno
costante né un unico sistema
automatico che valga sempre.** Dopo la chiusura l'autore ha fatto altre prove sui micro future, in gran parte su anni già
letti: per queste la clausola qui sopra non è stata rispettata (errata 92). Nessuna regola ha passato tutti i controlli;
la regola semplice del «quando» è stata confermata su file mai aperti prima in 4 mercati su 7: dice che un movimento ampio è più probabile, non di quanto né
da che parte (arriva nel 22-45 % dei casi), e la sua probabilità è troppo alta di 3-16 punti. Dettagli e limiti:
[appendice K](report/PROVE_DICEMBRE_2026.md). Le loro righe sono in un file a parte: 8 199 righe, 15 658 righe di prova in tutto
con i due file precedenti, più le 100 righe descrittive dell'appendice J.

> **Repository collegato.**
> [`prereg-research-agents`](https://github.com/gallicchiod/prereg-research-agents): lo strumento riusabile estratto
> da questo studio: piani sigillati, ipotesi nulle con riselezione, potenza, Holm cumulato su un registro, costi da un
> solo file, controlli di causalità sui prezzi d'ingresso e d'uscita, e un plugin di Claude Code con sei skill e cinque
> agenti a contesti separati. Due esempi completi che girano senza dati a pagamento.

Il rapporto completo è [`report/RAPPORTO_DI_RICERCA.md`](report/RAPPORTO_DI_RICERCA.md), in italiano; la traduzione
inglese è [`report/RESEARCH_REPORT.md`](report/RESEARCH_REPORT.md), e dove le due differiscono vale l'italiano. Questa
pagina lo riassume; ogni numero qui sotto sta nel rapporto, con la sua etichetta di fonte, o nei documenti a cui rimanda. La versione inglese di questa pagina
è [`README.md`](README.md).

---

## Per chi è

Per chi valuta il trading sistematico con un conto piccolo e vuole vedere che cosa ha trovato un tentativo condotto
con cura, e quanto è costato in metodo; per chi studia i piani sigillati e la correzione per le prove multiple applicati
alla ricerca di un solo autore; per chi costruisce flussi di ricerca con agenti. Non è un consiglio d'investimento e non
offre strategie da copiare.

## 1. Obiettivo

Trovare la tecnica che dà il segnale migliore, farne un sistema automatico con guadagno netto positivo e stabile dopo i
costi reali, verificato su dati mai usati, e da lì leggere il capitale che serve. Il lavoro è partito dentro la giornata
sull'oro e si è allargato ad altri mercati. Il piano e i mandati fino al 17/11/2026 fissano il conto di 10 000-15 000
franchi come condizione (il piano: «il sistema deve avere netto positivo e stabile dopo i costi reali di un capitale di
10.000-15.000 franchi»; delega del 7/11: «Vincolo reale»; cancelli del capitale prima dei rendimenti il 15/11 e il
17/11). Dal 17/11 i mandati chiedono di riportare il capitale a parte, senza che escluda niente. Nella versione 1.1
dello studio (24/11; la ricerca si era chiusa il 20/11) l'autore precisa che quella cifra era un esempio di conto realistico, non un tetto: lo scopo era trovare la tecnica col
segnale migliore e da lì il capitale che serve (rapporto, sezione 3.1; che cosa misurano i documenti con più capitale è
in [`docs/ANALYSES.md`](docs/ANALYSES.md#6-three-ideas-that-explain-the-result), in inglese). «Costi reali» vuol
dire la commissione di Interactive Brokers UK (IB UK, IBKR Pro), le tariffe di borsa e regolamentari dai listini ufficiali e uno spread misurato
sulle quote del contratto esatto, con un pavimento di un tick (rapporto, sezioni 3 e 5).

## 2. Contesto

Questo lavoro è stato svolto da una sola persona, un ingegnere firmware, a tempo parziale, fino a dicembre 2026; la
prima traccia conservata è un commit del 16/03/2025 che fotografa un progetto già esistente. All'inizio lo sviluppo era assistito da GitHub Copilot. In seguito è passato a Claude, con
un'organizzazione a più agenti con ruoli separati, man mano che questi strumenti sono cambiati durante il progetto.

La data d'inizio è incerta (le fonti non concordano: rapporto, sezione 2.4). I piani sigillati e il sistema a tre
ruoli esistono dal 10-11/09/2026; il lavoro precedente, senza di loro, è descritto nel rapporto e resta quasi tutto fuori
dal registro.

## 3. Metodo

| elemento | che cosa fa | rapporto |
|---|---|---|
| piano sigillato prima dei numeri | ipotesi, nulla, riferimento, potenza, costi e criterio di falsificazione scritti e firmati (sha256 e ora UTC) prima di leggere i dati | 6.2 |
| canarini | controlli con esito noto (un effetto piantato va trovato, un mondo nullo no) prima della prova vera | 6.3 |
| causalità, prezzi compresi | nessuna decisione usa un dato che al momento dell'azione non esiste, compresi i prezzi d'ingresso e d'uscita | 6.4, 9 |
| validatore separato | un ruolo separato, un agente dello stesso progetto, ricalcola le metriche dai grezzi con codice proprio ed emette CONFIRMED / FALSIFIED / INCONCLUSIVE / INVALID (in 24 delle 112 campagne registrate fino al 14/11) | 3.2, 6.8, 7.2 |
| registro delle prove | una riga per prova, compresi i fallimenti e le celle dichiarate e mai eseguite (contate con p = 1); niente prima del 29/08/2026 e lacune note dopo | 6.5, 10.4, appendice A |
| correzione per le prove multiple | Holm sul numero cumulato di prove sullo stesso sottostante, non solo dentro la campagna | 6.5 |
| potenza minima | dal 10/09/2026, sotto il 60 % di potenza contro l'effetto dichiarato nessun piano parte; alcune prove sono state eseguite sotto la soglia per ordine scritto dell'autore, fra cui il sistema su MNQ all'8 % | 3.2, 6.7 |
| revisore critico | un revisore in sola lettura in tre momenti fissi: la fine di ogni stadio, prima di un'integrazione, il giudizio finale | 6.9 |

## 4. Le due fasi

**Fase 1: la catena LSTM** ([`phase1_lstm/`](phase1_lstm/README.md)). Una rete LSTM su barre di un minuto del micro oro
e del micro bitcoin, con filtri e un'uscita ad alberi. I guadagni certificati internamente sono stati ritirati dopo la
scoperta, il 31/08/2026, dell'uso del futuro: il prezzo d'ingresso era preso prima che esistesse il segnale che lo
sceglieva. Dopo la correzione e una rivalidazione con 14 tecniche non è stato confermato niente. La catena è tenuta come
reperto, spenta; il README racconta la storia e che cosa è rimasto.

```mermaid
flowchart LR
    A1["1 · Dati<br/>barre di un minuto<br/>micro oro (MGC),<br/>micro bitcoin (MBT)"]
    A2["2 · Ingressi<br/>34 colonne scelte"]
    A3["3 · LSTM<br/>rete a più uscite,<br/>riaddestrata ogni mese<br/>su 120 giorni mobili"]
    A4["4 · Filtri<br/>catena di filtri<br/>sui segnali<br/>(P-ROLL)"]
    A5["5 · Uscita<br/>uscita graduata con un<br/>modello ad alberi<br/>(GBM), fino al 19/08"]
    A6["6 · Rigioco con i costi<br/>certificati mensili<br/>(l'uso del futuro sul prezzo<br/>d'ingresso era qui)"]
    A1 --> A2 --> A3 --> A4 --> A5 --> A6
```

**Fase 2: la pipeline a stadi con piani sigillati** ([`pipeline/`](pipeline/README.md)), chiamata internamente
*goal_train*. Una sola pipeline a stadi, ognuno con manifest, schemi, sigilli e rigenerazione da zero identica al bit:
dati (1), ingressi del modello (2), etichette (3), il modello del quando (4), verso e ampiezza (5). Lo stadio 6
(selezione) è stato smentito; gli stadi 7-10 non sono mai stati raggiunti. Ogni stadio ha un README con ingressi,
uscite, controlli e risultati.

```mermaid
flowchart TB
    subgraph PIPE["Pipeline a stadi (goal_train)"]
        direction TB
        S1["1 · Dati<br/>barre di 1 minuto di Databento, serie continue<br/>corrette ai cambi di scadenza, controlli"]
        S2["2 · Ingressi<br/>93 colonne causali<br/>con schema fisso"]
        S3["3 · Etichette<br/>che cosa prevedere: quando,<br/>quanto, verso"]
        S4["4 · Quando<br/>modello GBM: arriva<br/>un movimento grande?"]
        S5["5 · Quanto e verso<br/>modelli GBM: quanto grande<br/>e da che parte"]
        S6["6 · Selezione<br/>quali operazioni tenere<br/>(smentito)"]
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

Il secondo schema è quello del rapporto (sezione 2.2).

### Le due catene a confronto

| | fase 1: LSTM + GBM | fase 2: GBM + GBM | documenti |
|---|---|---|---|
| periodo (2026) | luglio-agosto, chiusa in settembre (verdetti scritti conservati dal 12/07; righe di registro dal 29/08) | dall'11/10 al 13/11 | rapporto [2.4](report/RAPPORTO_DI_RICERCA.md) |
| mercati | micro oro (MGC), micro bitcoin (MBT) | ricerca su GC, ES, NQ; ogni operazione costata su MGC, MES, MNQ | [`phase1_lstm/`](phase1_lstm/README.md) · [`pipeline/`](pipeline/README.md) |
| dati | barre di un minuto; le campagne più vecchie hanno usato barre storiche di IB UK, TwelveData, Binance e Coinbase | barre di un minuto del CME (Chicago Mercantile Exchange) da Databento dal 2017-01-01, migliori quotazioni a un minuto dei micro per lo spread | rapporto 5.1 · [`docs/reproduce.md`](docs/reproduce.md) |
| ingressi del modello | 34 colonne scelte | 93 colonne causali; il modello del quando ne usa 59 (volatilità, orologio, calendario) | [`pipeline/s02_ingressi/`](pipeline/s02_ingressi/README.md) |
| primo modello | LSTM a più uscite, riaddestrata ogni mese su una finestra mobile di 120 giorni (circa quattro mesi) | GBM per il quando (stadio 4) | [`pipeline/s04_quando/`](pipeline/s04_quando/README.md) · [sintesi](reports/2026-10_to_11/stage4_when.md) |
| addestramento | finestra mobile corta: nessun modello di produzione ha visto più di quattro mesi | storia lunga: ogni piega annuale si addestra su tutto dal 2017-01-01 | [`docs/ANALYSES.md`](docs/ANALYSES.md) (in inglese) |
| secondo modello | GBM per l'uscita graduata, fino al 19/08 | GBM per il quanto e per il verso (stadio 5) | [`pipeline/s05_quanto_verso/`](pipeline/s05_quanto_verso/README.md) · [sintesi](reports/2026-10_to_11/stage5_quantity_direction.md) |
| il quando | dopo un segnale il mercato si muoveva circa il 38 % più del normale, senza un verso | AUC 0,864 (Nasdaq), 0,853 (S&P 500), 0,839 (oro; il valore del modello con le due colonne dei compagni rese causali, uguale al terzo decimale a quello congelato), quasi tutto orologio e volatilità; sul periodo d'esame 2024-2025 0,886 / 0,895 / 0,815, meglio di una regola orario più volatilità di meno di un margine utile su Nasdaq e S&P 500 | rapporto 8.2, 8.9, 9.4 |
| il verso | AUC 0,490-0,494 su circa 2,3 milioni di barre; sotto 0,50 in 66 mesi-mercato su 70 | AUC 0,53-0,56 in 3 celle su 7; il pareggio è al 52,1 % di versi giusti sul Nasdaq nei momenti più mossi (una quota, non un'AUC: misure diverse) | rapporto 2.3, 8.2 |
| soldi | +24,06 % certificato con l'uso del futuro; −21,84 % con l'ingresso causale, −14,22 % con un ordine limite | selezione: 0 celle ammissibili su 32; sistema completo su MNQ −28 029 USD (p 0,81, potenza 8 %) | rapporto 9.2, 8.6 · [sintesi](reports/2026-10_to_11/night_mnq_intraday_system.md) |
| controlli | certificati interni; controllo di parità solo su minuto e lato | piano sigillato per stadio, canarini, validatore separato, rigenerazione identica al bit | rapporto 6, 9.3 |
| esito | 14 tecniche rivalidate: 0 confermate, 9 smentite, 3 non decise, 2 non valide | stadio 6 smentito l'11/11; stadi 7-10 mai eseguiti | [sintesi](reports/2026-06_to_09/2026-09-08_lstm_chain_closure_and_revalidation.md) · [sintesi](reports/2026-10_to_11/stage6_selection.md) |

**Gli alberi hanno battuto la rete?** Sul quando, sull'oro meglio o pari (lettura a posteriori); in soldi nessuna delle due catene paga i suoi costi. Il
passaggio agli alberi è di settembre (la catena era spenta il 14/09); due confronti diretti dell'08-12/10 hanno poi
deciso di non ripristinare la catena ([tutti i numeri](docs/ANALYSES.md#3-the-network-against-the-trees-on-the-when), in
inglese; vengono da documenti privati e non hanno etichetta del rapporto). La rete della fase 1, così com'era, perde
contro un GBM riaddestrato ogni mese su tutti i 18 bersagli e su entrambi i mercati, anche sul bersaglio per cui era
stata addestrata (un pivot entro 35 barre, oro: AUC 0,774 contro 0,840); unire le sue previsioni al GBM non ha mai
battuto il GBM da solo (0 bersagli su 36). Una rete riaddestrata da zero con lo stesso schema del GBM, con prova sul
2020-2025, sta dietro al GBM in 6 celle su 6 sull'oro con la media dei suoi semi (sul quando: AUC 0,840 contro 0,851 a
15 minuti, 0,818 contro 0,834 a 60, 0,764 contro 0,778 a 240; con l'insieme dei semi due celle dell'oro sono pari), e su
bitcoin davanti in 3 celle su 6, pari in 1, dietro in 2. Gli ingressi di quella corsa avevano difetti con uso del
futuro: sull'oro il GBM si sposta al più di 0,0025 di AUC, le righe sui minuti riempiti non sono misurate, e su bitcoin e
sulla rete non c'è nessuna misura ([dettagli](docs/ANALYSES.md#3-the-network-against-the-trees-on-the-when)).
Riaddestrare costa circa 10 minuti di calcolo al mese per il GBM e 12-15 ore per la rete. Per la regola scritta il
09/10, prima della fine della terza prova, la rete non era eliminata, per tre ragioni: la prima prova (una rassegna del 7/10) non è un
confronto, nessun bersaglio è comune alle tre prove, e la rete è davanti in tre celle di bitcoin; la lettura per mercato
(oro: GBM adottato; la rete resta archiviata) è stata scelta dall'autore il 12/10 dopo aver visto i risultati. Un terzo confronto, del 13-14/10
([sintesi](reports/2026-10_to_11/target_gbm_v2.md)), chiedeva se gli istanti scelti dalla rete contengono occasioni che
il GBM non vede: istanti sì, occasioni no (rapporto 0,85-1,08 sull'oro a parità di ora e volatilità; su 342 prove di
regole ne restano 2, entrambe su bitcoin e sotto il costo del giro). I numeri sul verso della tabella vengono da
impostazioni diverse e non sono un confronto alla pari.

Tutto quello che è stato analizzato nelle due fasi, passo per passo (sweep delle etichette, sweep prima e dopo la rete,
gli stadi col GBM, SHAP (*SHapley Additive exPlanations*: il peso di ogni colonna in una previsione), i tentativi di trasformare il segnale in soldi, che cosa misurano i documenti con più capitale),
è in [`docs/ANALYSES.md`](docs/ANALYSES.md), in inglese.

Le campagne successive (orizzonti lunghi, famiglie di mercati, informazioni nuove, ultimi dubbi, cripto) stanno nel
rapporto e nel registro come risultati; il loro codice non è stato ripulito per la pubblicazione, dipende dall'archivio
privato e resta lì.

## 5. Lavoro fatto

La mappa di copertura ha 112 linee, nei capitoli A-N, nei broker e nelle domande della delega (`ledger/coverage_map.csv`); ogni linea sta in uno stato solo: 54 sottoposte a prova (esiste un verdetto o una misura salvata), 40 non esaminabili per potenza, 18 fuori portata (rapporto, sezioni 8.1 e 8.12). La tabella qui sotto riassume i capitoli A-M. Raggruppate secondo la tabella dei lordi, le 112 campagne registrate fino al 14/11 formano 47 famiglie (rapporto,
sezioni 1 e 8.8).

| capitolo | domanda | mercati | periodo (2026) | esito | documenti |
|---|---|---|---|---|---|
| A · reti neurali | una LSTM su barre di un minuto prevede quando e da che parte? | micro oro, micro bitcoin | ago-set, 14/10 | guadagni ritirati; 0 confermate su 14 | [phase1_lstm](phase1_lstm/README.md) · [rivalidazione LSTM](reports/2026-06_to_09/2026-09-08_lstm_chain_closure_and_revalidation.md) · [LSTM contro GBM](reports/2026-10_to_11/target_gbm_v2.md) |
| B · alberi sul verso dentro la giornata | un GBM prevede il verso a 1-480 minuti abbastanza da pagare i costi? | oro, bitcoin, Nasdaq, S&P | set-ott | 0 su 192, 0 su 200, 0 su 168; verso giusto 49-52 % contro il 51-59 % richiesto | [modulo direzione](reports/2026-10_to_11/direction_module.md) · [mappa di pareggio](reports/2026-10_to_11/break_even_map.md) · [dal target al sistema](reports/2026-10_to_11/target_to_system_night.md) |
| C · il quando e la pipeline a stadi | sapere quando arriva un movimento grande, e poi il verso, dà un sistema? | MNQ, MES, MGC | ott-nov, esame 24/11 | quando misurato (AUC 0,84-0,86 sul 2019-2023), quasi tutto orologio e volatilità; selezione smentita; MNQ −28 029 dollari; sul periodo d'esame 2024-2025 il quando regge su MNQ e MES (non deciso su MGC) ma lì batte una regola orario più volatilità di meno di un margine utile | [pipeline](pipeline/README.md) · [stadio 3](reports/2026-10_to_11/stage3_labels.md) · [4](reports/2026-10_to_11/stage4_when.md) · [5](reports/2026-10_to_11/stage5_quantity_direction.md) · [6](reports/2026-10_to_11/stage6_selection.md) · [MNQ](reports/2026-10_to_11/night_mnq_intraday_system.md) · [esame: rapporto 8.9](report/RAPPORTO_DI_RICERCA.md) |
| D · regole classiche | rotture, momentum, tendenza, stagionalità, ritorno alla media | più future e cripto | set-ott | 0 confermate; la deriva notturna passa l'esplorazione in 3 varianti su 11 (errata 99); la maggior parte delle celle non rilevabile per potenza; rotture provate a favore, al contrario solo in forma esplorativa | [regole classiche](reports/2026-06_to_09/2026-09-10_phase1_phase1b_classic_rules_long_history.md) · [otto strategie](reports/2026-10_to_11/eight_strategies.md) · [tredici famiglie](reports/2026-10_to_11/thirteen_families.md) |
| E · più mercati, tendenza, capitale | un paniere o un orizzonte più lungo cambiano la risposta? | fino a 49 future | set-nov | nessun mercato selezionabile; cancello del capitale non passato | [mappa dei margini](reports/2026-10_to_11/multi_asset_margin_map.md) · [una regola, molti mercati](reports/2026-10_to_11/multi_asset_rules_ma.md) · [cancello del capitale](reports/2026-10_to_11/micro_portfolio_trend_capital_gate.md) |
| F · alta frequenza e quote | c'è un verso a 1-240 minuti o sul singolo scambio? | oro, MNQ | set-nov | 0 su 96; sbilanciamento al primo livello al livello del caso | [alta frequenza](reports/2026-10_to_11/high_frequency.md) |
| G · flusso degli ordini | gli scambi aggressivi sbilanciati anticipano il prezzo? | perpetui di Solana e Dogecoin | ott-nov | non passano o non esaminabili per potenza | [ricerca intraday 21-23/10](reports/2026-10_to_11/intraday_research_21_23_oct.md) |
| H · opzioni | comprare o vendere volatilità, o il quando con le opzioni, paga? | opzioni sull'oro, indici di volatilità del Cboe, XSP (opzioni sull'indice S&P 500 ridotto), scadenza in giornata (0-DTE) | set-nov | premio di volatilità presente, non un vantaggio | [opzioni sull'oro](reports/2026-06_to_09/2026-09-10_gold_options_feasibility_straddle_at_signal.md) · [premio di volatilità](reports/2026-06_to_09/2026-09-10_p4_index_volatility_premium_characterisation.md) · [il quando con le opzioni](reports/2026-10_to_11/when_without_direction_options.md) |
| I · cripto, direzione | modelli di direzione su bitcoin e altre battono il restare lunghi? | BTC, ETH e altre | set-ott | 0 su 42 (30 non rilevabili), 0 su 84, 0 su 84 | [direzione giornaliera](reports/2026-06_to_09/2026-09-29_direction_gbm_first_round_daily.md) · [esplorazione larga](reports/2026-10_to_11/wide_exploration.md) |
| J · carry e tasso di finanziamento | incassare il tasso dei perpetui rende più del tasso senza rischio? | BTC, ETH, SOL | ott-nov | 12 varianti su 12 non passano il criterio di conto | [carry sugli exchange](reports/2026-10_to_11/exchange_carry.md) · [funding](reports/2026-10_to_11/final_b6_funding.md) |
| K · il sistema lento | una posizione lunga scalata sulla volatilità soddisfa un criterio d'investimento? | ES, oro | set-ott | ES passa, oro al limite; non un vantaggio | [certificazione](reports/2026-06_to_09/2026-09-13_long_per_asset_certification_track_a.md) · [costi ufficiali](reports/2026-10_to_11/long_per_asset_ibkr_costs.md) |
| L · informazioni diverse dal prezzo | posizioni CFTC (Commodity Futures Trading Commission, l'autorità USA dei future), giorni degli annunci, aste, curva dei future | 127 coppie fonte-mercato | 19-20/11 | nessuna prova al 60 % di potenza | [tabella delle campagne](ledger/campaign_summary.md) |
| M · estensione | volumi degli scambi, verso a giorni-mesi su storie lunghe, o contratti interi con più capitale danno un margine? | MNQ; settori e paesi French dal 1926; NG, CL, NQ | 26/11 | nessuna prova eseguita: chiuse per potenza sotto il 60 %, per il budget dei dati (volumi a 5 minuti) o con potenza non calcolabile; clausola di chiusura scattata | [rapporto, 8.10-8.11](report/RAPPORTO_DI_RICERCA.md) |

Dati: per la pipeline finale, barre di un minuto del CME da Databento dal 2017-01-01 e barre giornaliere dal 2010-06-06,
più le migliori quote a un minuto dei micro per lo spread; altre campagne hanno usato oro a pronti, opzioni, indici di
volatilità del Cboe, fondi quotati (ETF), un pannello giornaliero di future su più classi, l'archivio gratuito di
Binance e fonti gratuite di informazioni diverse dal prezzo (CFTC, calendari macro e della Fed, aste del Tesoro,
l'agenzia USA dell'energia e il dipartimento USA dell'agricoltura). Fino alla chiusura la pipeline non ha mai aperto
l'esame 2024-2025; il 24/11 è stato aperto una volta, per il solo modello del quando dello stadio 4 (rapporto, 8.9). I
dati di conferma, dal 28/09/2025 in poi, sono stati comprati e i loro file non sono stati letti fino al 22/12/2026 (rapporto,
5.1-5.2; appendice K, punto 9; errata 93).

## 6. Risultati

- **Con questi mezzi non è stato trovato nessun guadagno netto** (rapporto, 8.1 e 13).
- **L'unico risultato positivo è il quando, non il dove, ed è modesto.** Il modello dello stadio 4 prevede se nei 30 minuti successivi arriverà un
  movimento di almeno 0,75 ampiezze tipiche, con un'AUC di 0,864 sul Nasdaq, 0,853 sull'S&P 500 e 0,839 sull'oro
  (2019-2023; il valore del modello con le due colonne dei compagni rese causali, uguale al terzo decimale a quello
  congelato); è quasi tutto ora del giorno e volatilità recente; l'unità della sua etichetta è stata ridefinita dopo
  l'apertura dei dati, e il verso misurato con lui rende meno del costo (rapporto, 8.2).
- **Su dati nuovi il quando regge su Nasdaq e S&P 500, ma lì batte una regola semplice di meno del margine utile
  (24/11).** Dopo la chiusura l'autore ha aperto una volta il periodo d'esame 2024-2025, per questo solo modello (niente
  verso, guadagno, costi o sistema). Con un piano sigillato, un solo modello allenato sul 2017-2023 (la piega 2024 è
  stata allenata due volte: la prima, con le colonne congelate, è stata scartata prima di ogni lettura dell'esame) e misurato sul 2024-01-01 → 2025-09-26 contro una tabella
  d'orario (R1) e una regola logistica d'orario più volatilità (R2), i verdetti del validatore sono: H1 (AUC sopra 0,80;
  per il piano sigillato risponde a «il modello non crolla su dati nuovi», non a «il modello è bravo»: 0,80 sta
  0,04-0,06 sotto le medie del 2019-2023) confermata su MNQ (0,8858) e MES (0,8951), INCONCLUSIVE su MGC (0,8146: il p non passa la correzione di Holm cumulata); H2
  (batte R2 di almeno 0,01) smentita su MNQ (+0,0029, intervallo al 95 % 0,0018-0,0040) e MES (+0,0046, 0,0034-0,0058),
  confermata su MGC (+0,0135, 0,0112-0,0159); H3 (batte R1) confermata su MNQ, INCONCLUSIVE per potenza su MES e MGC.
  L'esito è negativo, come il piano scriveva prima dei dati; la lettura sigillata più severa indica R2 su Nasdaq e
  S&P 500 (H2 smentita, estremo inferiore dell'intervallo al 95 % dell'AUC di R2 sopra 0,80), non sull'oro, e nessun
  guadagno è stato misurato. I verdetti confermati sono ipotesi di ricerca: il periodo era stato toccato da prove
  vicine. Prima dell'apertura la prova si è fermata due volte: la prima perché due delle 59 colonne del modello usavano
  un minuto riempito di un buco ancora aperto (0,14-1,07 % delle righe; effetto sull'AUC al più 2,6·10⁻⁴ per piega,
  errata 83), un canarino del mondo nullo (CM-b) era scritto sulla scala sbagliata, un altro (CC-e) non si poteva
  eseguire senza righe dell'esame e un controllo d'avvio aveva un errore di una riga; la revisione critica
  dell'emendamento ha poi trovato altri due canarini (CP-a, CP-c) tarati sulla scala sbagliata; la seconda fermata è
  venuta perché un confronto al bit ha trovato tre campi di macchina fuori dall'elenco ammesso (errata 84); tutto è
  stato risolto con un emendamento e note sigillati prima dell'apertura unica (rapporto, 8.9).
- **L'errore più istruttivo.** Nell'agosto 2026 un guadagno della fase 1 certificato internamente veniva da un prezzo
  d'ingresso preso 59 secondi prima che esistesse l'informazione che lo sceglieva (rapporto, 9).
- **Il sistema lento certificato non è un vantaggio.** Lungo su ES scalato sulla volatilità: +246,8 % netto contro
  +598,8 % del restare lunghi, Sharpe 0,70 contro 0,79; sull'oro +108,2 % contro +150,2 %, mesi positivi esattamente il
  50,0 %, criterio toccato e non superato con margine (rapporto, 8.3). È stato certificato con un criterio dichiarato
  dall'autore, fuori dal metodo dei piani sigillati.
- **Casi vicini.** Una regola di carry su 49 future ha avuto uno Sharpe netto di 0,81 su un periodo mai letto
  (1990-2009), poi 0,14 e tre criteri falliti sul 2022-2025; è arrivata alla conferma per decisione dell'autore dopo
  aver fallito un criterio in esplorazione, i suoi 49 mercati sono stati scelti nel 2026 (sopravvivenza), è chiusa per le regole
  sigillate e non è operabile sotto i 100 000 dollari. Gli altri casi vicini, e perché nessuno è un vantaggio, sono nel
  rapporto (8.7).

### L'estensione del 26/11 e la clausola di chiusura (versione 1.3.0)

Il 26/11 l'autore ha riaperto lo studio su tre linee rimaste aperte: i volumi degli scambi sul micro Nasdaq (lo
squilibrio fra acquisti e vendite aggressivi), il verso a giorni, settimane e mesi su storie lunghe (i settori e i paesi
della Kenneth French Data Library dal 1926), e un passaggio finale sulle 35 linee della mappa di copertura ancora senza
prova. Poi è venuta un'ultima campagna con più capitale: i contratti interi NQ, ES e GC costano meno dei micro in
proporzione al nozionale, e uno scenario su 1 424 lordi già registrati ha scelto tre candidate. **Nessuna prova è stata
eseguita.** La potenza è stata calcolata prima dei dati, con regole scritte prima e controllata da un validator con
codice proprio. Quasi tutte le domande sono state chiuse per potenza sotto il 60 %: la tendenza a 12 mesi all'1,2 %, le
tre candidate col contratto intero fra lo 0,07 % e il 2,1 %. I volumi a 5 minuti arrivavano al 62 % per il verso (non
per pagare i costi), ma i dati sarebbero costati da 30 a 60 volte il budget e la delega successiva escludeva gli
acquisti, quindi quella domanda è stata chiusa per il budget. Per l'ADX e il DMI (indicatori della forza e della
direzione di una tendenza, calcolati dai massimi e minimi giornalieri) e per i flussi settimanali degli ETF la potenza
non si poteva calcolare. Diciotto domande chiuse sono entrate nel
registro. Una clausola sigillata prima dell'ultima campagna è scattata: **la ricerca di un margine è chiusa per
ogni capitale fino a 250 000 franchi e per tutti i dati già in casa**, e si riapre solo con un dato nuovo mai usato o
con un cambiamento dei costi documentato, sempre con una domanda sola e un piano sigillato (a dicembre 2026 l'autore ha
fatto un'eccezione per l'estensione ad alta frequenza, che ha usato dati già in casa: appendice I.1, e poi ha fatto
le prove dell'appendice K senza rispettare la clausola, errata 92). Da circa 62 000 franchi si
tiene un S&P 500 intero, da circa 88 000 l'oro, da circa 115 000 il Nasdaq (rapporto, 8.10 e 8.11).

### Risultati stadio per stadio (fase 2)

| stadio | che cosa ha prodotto | esito | documenti |
|---|---|---|---|
| 1 · dati | serie continue a un minuto di GC, ES, NQ; prezzi negoziabili e costo per lato sui micro | ricostruito da zero, identico al bit alle corse di ricerca | [`s01_dati`](pipeline/s01_dati/README.md) |
| 2 · ingressi | 93 colonne causali | verificato, con un conteggio indipendente | [`s02_ingressi`](pipeline/s02_ingressi/README.md) · [audit degli indicatori](reports/2026-10_to_11/indicator_audit_s1.md) |
| 3 · etichette | etichette per il quando, il quanto e il verso | 20 celle su 36 confermate dalla regola sigillata (come riordino su anni già visti; errata 48); integrato il 02/11, 205 file di etichette su 205 identici | [`s03_etichette`](pipeline/s03_etichette/README.md) · [sintesi](reports/2026-10_to_11/stage3_labels.md) |
| 4 · quando | GBM su 59 colonne di volatilità, orologio e calendario | AUC 0,864 / 0,853 / 0,839 (Nasdaq / S&P 500 / oro; con le due colonne dei compagni rese causali, uguale al terzo decimale); gli indicatori tecnici aggiungono da +0,001 a +0,0025, sotto il +0,015 scritto prima: smentito sugli indicatori | [`s04_quando`](pipeline/s04_quando/README.md) · [sintesi](reports/2026-10_to_11/stage4_when.md) |
| 5 · quanto e verso | regressione GBM su tre mercati; verso su Nasdaq e oro | verso a 30 minuti confermato come scoperta sul 2019-2023 in 3 celle su 7, mai provato su dati nuovi, AUC 0,53-0,56; il pareggio è al 52,1 % di versi giusti sul Nasdaq nei momenti più mossi (una quota, non un'AUC: misure diverse) | [`s05_quanto_verso`](pipeline/s05_quanto_verso/README.md) · [sintesi](reports/2026-10_to_11/stage5_quantity_direction.md) |
| 4 · quando, esame 2024-2025 (24/11) | il modello dello stadio 4 allenato sul 2017-2023 (due colonne dei compagni rese causali; un solo modello usato sull'esame) e misurato sul 2024-01-01 → 2025-09-26 contro R1 e R2 | regge su Nasdaq e S&P 500 (AUC 0,8858 / 0,8951; sull'oro 0,8146, non deciso), ma lì batte R2 di meno di un margine utile (+0,0029, +0,0046); esito negativo | [rapporto 8.9](report/RAPPORTO_DI_RICERCA.md) · [errata 83-84](errata/ERRATA.it.md) |
| 6 · selezione | quali operazioni tenere | 0 celle ammissibili su 32: smentito | [sintesi](reports/2026-10_to_11/stage6_selection.md) |
| 7-10 | entrata e uscita, dimensione della posizione, adattività, giudizio finale | mai eseguiti | [chiusura](reports/2026-10_to_11/goal_train_closure_change_of_ground.md) |
| sistema intero su MNQ | sistema intraday completo, 2020-2023 | −28 029 USD netti, p 0,81, potenza 8 % | [sintesi](reports/2026-10_to_11/night_mnq_intraday_system.md) |

La stessa tabella per la fase 1 è nella sezione 4; la tabella di tutte le 133 campagne, con conteggi e verdetti, è
[`ledger/campaign_summary.md`](ledger/campaign_summary.md), e l'indice delle sintesi delle campagne è
[`reports/README.md`](reports/README.md). Le sintesi delle campagne sono in inglese.

## 7. Costi, velocità e capitale

Un cliente al dettaglio paga la tariffa di borsa da non membro (circa quattro volte quella da membro sui micro indici),
il primo scaglione di commissione e lo spread; vede istantanee ogni 250 ms e sta a circa 113 ms di andata e ritorno da
Chicago (misurati fra server da Zurigo), contro gare di latenza di 5-10 microsecondi (misurate sulle azioni del FTSE 100); e un solo contratto grande sul Nasdaq chiede dieci volte il
margine di un micro. Con 15 000 franchi una linea di lavoro si è fermata per il capitale prima di leggere un rendimento (un
portafoglio di tendenza sui micro: due classi di mercati delle tre necessarie), e il capitale esclude anche di tenere un
micro su oro, S&P, Nasdaq, petrolio o argento a un orizzonte di giorni (rapporto, 5b, 8.8 e 11.7).

![Quota di versi giusti necessaria per pagare un giro, per orizzonte di uscita](report/figure/pareggio_per_orizzonte.png)

*La quota di versi giusti che serve solo per pagare un giro, per orizzonte di uscita («giorno» = una decisione per
sessione). Sul Nasdaq con i costi del micro va dal 52,9 % a 15 minuti al 50,8 % a 240; sull'oro dal 58,7 % al 52,5 %.
Queste soglie non valgono per un momento qualsiasi: sul Nasdaq sono misurate nel decimo dei momenti che il rilevatore
indicava come più mossi, sull'oro sui segnali di un sistema provato.
I modelli ad alberi sul verso dentro la giornata hanno misurato il 49-52 % (capitolo B sopra). Rapporto, sezione 5b; i
valori del grafico sono in [`report/figure/pareggio_per_orizzonte.csv`](report/figure/pareggio_per_orizzonte.csv).*

## 8. Limiti e cose non provate

Dati già letti in campagne precedenti, regole cambiate durante il percorso, potenza bassa in molte celle, registro
incompleto (niente prima del 29/08/2026, lacune dopo), decisioni prese da agenti, verificabilità soprattutto interna, codice entrato in git dopo alcune corse (errata 29, 38, 61 e 88), costi che il modello non contiene (rapporto, sezione 10). La prova d'esame del quando ha limiti suoi: il periodo d'esame era già stato
toccato da campagne vicine, quindi i suoi verdetti positivi sono ipotesi di ricerca, non conferme indipendenti; tutti i
suoi agenti hanno girato sul modello di ripiego (il modello previsto era senza crediti); la base della potenza di H1 è
stata scelta dopo aver visto le pieghe 2019-2023, e così la regola che decide l'esito, «H2 smentita se l'intervallo al
95 % del vantaggio sta tutto sotto 0,01» (senza, l'esito sarebbe stato incerto); R1 è una tabella statica contro un modello con colonne adattive; un solo modello è
servito per 21 mesi senza riallenamento (rapporto, 8.9 e 10.1). I risultati a valle (stadi 5 e 6, la prova «dal quando
al sistema», il sistema completo su MNQ) sono stati calcolati col modello del quando non causale, congelato con le due
colonne dell'errata 83: su di essi l'effetto della correzione non è misurato (è stato misurato solo sul modello del
«quanto» M59, errata 83 e 85). Non provati fino alla chiusura: la Candle Range Theory, order block e fair value gap, le figure di candela come regole, la falsa rottura (provata in dicembre, appendice K; rapporto, 10.8); il libro completo e gli scambi al
millisecondo, l'esecuzione sotto il secondo, il flusso degli ordini sui future del CME, gli stadi 7-10 della pipeline,
l'esame 2024-2025 per verso, ampiezza e sistema (sull'esame è stato provato solo il quando), la tendenza su
20-30 mercati (non operabile con questo capitale), i prezzi veri delle opzioni (rapporto, 8.4 e ultima colonna della
8.1).

## 9. Lezioni per chi vuole fare la stessa strada

1. Fissare prima un tetto di tempo e di spesa, e una regola di chiusura, prima delle prove.
2. Contare tutte le prove: ogni variante scartata alza la soglia della successiva.
3. Controllare il prezzo d'ingresso prima di tutto il resto: il difetto più costoso del progetto era un minuto.
4. Calcolare la potenza prima dei dati.
5. Confrontare con il restare semplicemente lunghi, e con ingressi casuali alla stessa ora e volatilità.
6. Prendere i costi dal listino, mai dalla memoria.
7. Il capitale è un vincolo, non un dettaglio.
8. Con gli agenti: separare i ruoli, far ricalcolare il validatore invece di farlo rileggere, e imporre nel codice le
   regole che contano.

(rapporto, sezione 12)

## 10. Come leggere il repository, e che cosa si riproduce senza dati a pagamento

| cartella | contenuto |
|---|---|
| [`report/`](report/) | il rapporto di ricerca ([italiano, originale](report/RAPPORTO_DI_RICERCA.md); [traduzione inglese](report/RESEARCH_REPORT.md)), i [riferimenti verificati](report/RIFERIMENTI_VERIFICATI.md), le figure |
| [`ledger/`](ledger/README.md) | il registro pubblico delle prove (7 394 righe, più le 65 righe dell'estensione di dicembre 2026 in `ledger_hf_extension_2026-12.csv`, le 100 righe descrittive dell'appendice J e le 8 199 righe delle prove di dicembre in `ledger_december_trials_2026-12.csv`, con i risultati netti in `ledger_december_net_results_2026-12.csv`), la mappa delle 112 linee (`coverage_map.csv`), i riassunti delle campagne, la tabella di copertura del metodo, i costruttori, e `recount.py`, che ricalcola le etichette dell'appendice E del rapporto |
| [`errata/`](errata/ERRATA.it.md) | gli errori annotati dall'11/10/2026, numerati da 1 a 102, più il caso del 31/08 e i conteggi del registro degli errori degli agenti di settembre, con il loro effetto sui numeri (inglese e italiano) |
| [`phase1_lstm/`](phase1_lstm/README.md) | il codice della catena LSTM, spenta, con la storia dell'uso del futuro |
| [`pipeline/`](pipeline/README.md) | il codice della pipeline a stadi con piani sigillati, un README per stadio, un esempio sintetico |
| [`reports/`](reports/README.md) | riassunti in inglese delle 112 campagne registrate fino al 14/11, scritti prima del 18/11 per una bozza precedente (alcuni hanno costi vecchi; prevalgono il rapporto e il registro) |
| [`data/`](data/) | il file pubblico dei costi: tariffe ufficiali con indirizzo e data, senza spread misurati |
| [`docs/ANALYSES.md`](docs/ANALYSES.md) | che cosa è stato analizzato, tecnica per tecnica: i passi delle due fasi, gli sweep, SHAP, la rete contro gli alberi, i tentativi di monetizzare il segnale, il capitale (in inglese) |
| [`docs/reproduce.md`](docs/reproduce.md) | la guida completa: che cosa si controlla con il solo repository (installazione, test, esempio sintetico, ricalcolo del registro e della correzione cumulata, il file dei costi), quali dati ricomprare, da chi, per quali simboli, schemi e date; l'ordine della pipeline e che cosa non si riproduce (in inglese) |
| [`paper/`](paper/paper.pdf) | l'articolo preprint derivato dal rapporto: [`paper.md`](paper/paper.md) (inglese; il PDF è nella stessa cartella), una [versione italiana breve](paper/paper.it.md), le figure, il controllo dei suoi numeri contro il rapporto e il registro (`NUMBERS.csv`, `number_check.py`) e la [risposta alla revisione del referee](paper/REVIEW_RESPONSE.md) (in inglese) |
| [`docs/PRICE_LIST_SOURCES.md`](docs/PRICE_LIST_SOURCES.md) | ogni cifra letta da una copia della Wayback Machine di una pagina CME o IBKR, con il link originale per controllarla nel browser (in inglese) |
| [`scripts/`](scripts/) | costruttori del file pubblico dei costi, della tabella di copertura del metodo e dell'indice dei riassunti |

**Si riproduce con il solo repository:** ogni conteggio del registro e la correzione di Holm cumulata (rapporto, appendice E; `python ledger/recount.py`); la parte di tariffe del file dei costi contro i listini citati; la pipeline e i suoi test su dati
sintetici. **Non si riproduce senza ricomprare i dati:** ogni misura di mercato. I dati (Databento, IBKR) non si possono
ridistribuire e non sono qui; `docs/reproduce.md` elenca che cosa comprare. I numeri che vengono da file di risultati
privati sono etichettati nel rapporto e si possono controllare solo con l'archivio privato (rapporto, 10.6).

## Licenza e citazione

© 2026 Dennis Gallicchio. Testi, rapporto, registro, tabelle di dati e figure: CC BY 4.0 ([`LICENSE`](LICENSE)). Codice: Apache-2.0
([`LICENSE-CODE`](LICENSE-CODE)). Per citare questo lavoro: [`CITATION.cff`](CITATION.cff).

Questa è ricerca, non un consiglio d'investimento.
