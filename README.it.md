# Esiste un guadagno netto per un privato sui future micro? Uno studio con piani sigillati, 2025-2026

Ricerca sulla possibilità, per un privato con un conto piccolo, di trovare un guadagno netto e stabile sui future
micro, svolta da Dennis Gallicchio, 2025-2026.

**Che cosa è stato fatto.** Dal 2025 al novembre 2026 una persona ha cercato una regola di trading automatica che un
cliente al dettaglio di un broker, con 10 000-15 000 franchi svizzeri e contratti micro, potesse usare con un guadagno
netto dopo i costi reali, verificato su dati non usati per sceglierla. Il lavoro è passato da una catena di reti
neurali sull'oro (fase 1) a una pipeline a stadi con piani sigillati e alberi a potenziamento del gradiente sui micro
future di Nasdaq-100, S&P 500 e oro (fase 2), e poi ad altri future, alle cripto, alle opzioni e alle informazioni
diverse dal prezzo. Il metodo è diventato più severo lungo il percorso: delle 112
campagne registrate fino al 14/11/2026, 88 avevano un piano sigillato prima dei numeri, 46 una potenza o un controllo
positivo scritti prima della misura, e in 24 il verdetto l'ha dato un validatore separato; il metodo intero è in
vigore solo dall'11-12/11/2026. Le prove sono annotate in un registro: 7 311 righe in 119 campagne, 4 108 con un valore
p, dal 29/08/2026 al 19/11/2026, con lacune note. Dal 09/10/2026 i costi dei future vengono da un solo file con i
listini ufficiali del broker e della borsa.

**Conclusioni principali.** Con questi mezzi non è stato trovato nessun guadagno netto. Nessuna regola direzionale ha
passato il criterio di guadagno della propria campagna. L'unico risultato positivo è modesto: prevedere *quando* arriva un
movimento grande, non *dove*, arriva a un'AUC di circa 0,84-0,86, ma è quasi tutto orologio e volatilità recente, non
ha un riferimento ingenuo sull'ora del giorno, non è mai stato provato su dati nuovi, e il verso che lo accompagna non
paga il costo. Una regola di carry su 49 future ha passato una conferma su un periodo mai letto (1990-2009), con
riserve, e ha fallito la seconda (2022-2025). L'ultimo sistema completo dentro la giornata, sul micro Nasdaq fra il 2020
e il 2023, ha perso 28 029 dollari netti (p 0,81, potenza 8 %): «non rilevato», non «assente». L'unica regola
certificata, una posizione lunga scalata su una volatilità bersaglio, passa il suo criterio sull'S&P 500 e lo tocca
sull'oro, ma rende meno del semplice restare lunghi. Lo studio non dimostra che un vantaggio non possa esistere: dice
che cosa non è stato trovato, con quali dati, costi e capitale, e che cosa non è mai stato provato. Una delle lezioni
principali è un errore: nell'agosto 2026 un guadagno certificato internamente veniva da un prezzo d'ingresso preso 59
secondi prima che esistesse l'informazione che lo sceglieva.

> **Repository collegato.**
> [`prereg-research-agents`](https://github.com/gallicchiod/prereg-research-agents): lo strumento riusabile estratto
> da questo studio: piani sigillati, ipotesi nulle con riselezione, potenza, Holm cumulato su un registro, costi da un
> solo file, controlli di causalità sui prezzi d'ingresso e d'uscita, e un plugin di Claude Code con sei skill e cinque
> agenti a contesti separati. Due esempi completi che girano senza dati a pagamento.

Il rapporto completo è in italiano: [`report/RAPPORTO_DI_RICERCA.md`](report/RAPPORTO_DI_RICERCA.md). Questa pagina
lo riassume; ogni numero qui sotto sta nel rapporto, con la sua etichetta di fonte. La versione inglese di questa pagina
è [`README.md`](README.md).

---

## Per chi è

Per chi valuta il trading sistematico con un conto piccolo e vuole vedere che cosa ha trovato un tentativo condotto
con cura, e quanto è costato in metodo; per chi studia i piani sigillati e la correzione per le prove multiple applicati
alla ricerca di un solo autore; per chi costruisce flussi di ricerca con agenti. Non è un consiglio d'investimento e non
offre strategie da copiare.

## 1. Obiettivo

Un sistema automatico, preferibilmente dentro la giornata sull'oro, con guadagno netto positivo e stabile dopo i costi
reali, per un privato con 10 000-15 000 franchi e contratti micro, verificato su dati mai usati. «Costi reali» vuol
dire la commissione di IB UK (IBKR Pro), le tariffe di borsa e regolamentari dai listini ufficiali e uno spread misurato
sulle quote del contratto esatto, con un pavimento di un tick (rapporto, sezioni 3 e 5).

## 2. Contesto

Questo lavoro è stato svolto da una sola persona, un ingegnere firmware, a tempo parziale, tra [DA COMPLETARE: mese
anno] e novembre 2026. All'inizio lo sviluppo era assistito da GitHub Copilot. In seguito è passato a Claude, con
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
| revisore critico | un revisore in sola lettura alla fine di ogni stadio e sul giudizio finale | 6.9 |

## 4. Le due fasi

**Fase 1: la catena LSTM** ([`phase1_lstm/`](phase1_lstm/README.md)). Una rete LSTM su barre di un minuto del micro oro
e del micro bitcoin, con filtri e un'uscita ad alberi. I guadagni certificati internamente sono stati ritirati dopo la
scoperta, il 31/08/2026, dell'uso del futuro: il prezzo d'ingresso era preso prima che esistesse il segnale che lo
sceglieva. Dopo la correzione e una rivalidazione con 14 tecniche non è stato confermato niente. La catena è tenuta come
reperto, spenta; il README racconta la storia e che cosa è rimasto.

**Fase 2: la pipeline a stadi con piani sigillati** ([`pipeline/`](pipeline/README.md)), chiamata internamente
*goal_train*. Una sola pipeline a stadi, ognuno con manifest, schemi, sigilli e rigenerazione da zero identica al bit:
dati (1), ingressi del modello (2), etichette (3), il modello del quando (4), verso e ampiezza (5). Lo stadio 6
(selezione) è stato smentito; gli stadi 7-10 non sono mai stati raggiunti. Ogni stadio ha un README con ingressi,
uscite, controlli e risultati.

Le campagne successive (orizzonti lunghi, famiglie di mercati, informazioni nuove, ultimi dubbi, cripto) stanno nel
rapporto e nel registro come risultati; il loro codice dipende da dati a pagamento e resta nell'archivio privato.

## 5. Lavoro fatto

La mappa di copertura ha 58 righe (57 linee di lavoro in 11 capitoli, A-K, più le celle mai eseguite); il capitolo L,
informazioni diverse dal prezzo, è stato aggiunto il 20/11 con altre 5 righe. 52 righe distinte hanno almeno una prova
eseguita (una, il flusso degli ordini sui perpetui cripto, è stata eseguita ma senza celle esaminabili per potenza).
Raggruppate secondo la tabella dei lordi, le 112 campagne registrate fino al 14/11 formano 47 famiglie (rapporto,
sezioni 1 e 8.8).

| capitolo | domanda | mercati | periodo (2026) | esito |
|---|---|---|---|---|
| A · reti neurali | una LSTM su barre di un minuto prevede quando e da che parte? | micro oro, micro bitcoin | ago-set, 14/10 | guadagni ritirati; 0 confermate su 14 |
| B · alberi sul verso dentro la giornata | un GBM prevede il verso a 1-480 minuti abbastanza da pagare i costi? | oro, bitcoin, Nasdaq, S&P | set-ott | 0 su 192, 0 su 200, 0 su 168; verso giusto 49-52 % contro il 51-59 % richiesto |
| C · il quando e la pipeline a stadi | sapere quando arriva un movimento grande, e poi il verso, dà un sistema? | MNQ, MES, MGC | ott-nov | quando reale ma quasi tutto orologio e volatilità; selezione smentita; MNQ −28 029 dollari |
| D · regole classiche | rotture, momentum, tendenza, stagionalità, ritorno alla media | più future e cripto | set-ott | 0 passano |
| E · più mercati, tendenza, capitale | un paniere o un orizzonte più lungo cambiano la risposta? | fino a 49 future | set-nov | nessun mercato selezionabile; cancello del capitale non passato |
| F · alta frequenza e quote | c'è un verso a 1-240 minuti o sul singolo scambio? | oro, MNQ | set-nov | 0 su 96; sbilanciamento al primo livello al livello del caso |
| G · flusso degli ordini | gli scambi aggressivi sbilanciati anticipano il prezzo? | perpetui di Solana e Dogecoin | ott-nov | non passano o non esaminabili per potenza |
| H · opzioni | comprare o vendere volatilità, o il quando con le opzioni, paga? | opzioni sull'oro, indici Cboe, XSP, scadenza in giornata | set-nov | premio di volatilità presente, non un vantaggio |
| I · cripto, direzione | modelli di direzione su bitcoin e altre battono il restare lunghi? | BTC, ETH e altre | set-ott | 0 su 42, 0 su 84, 0 su 84 |
| J · carry e tasso di finanziamento | incassare il tasso dei perpetui rende più del tasso senza rischio? | BTC, ETH, SOL | ott-nov | 12 varianti su 12 non passano il criterio di conto |
| K · il sistema lento | una posizione lunga scalata sulla volatilità soddisfa un criterio d'investimento? | ES, oro | set-ott | ES passa, oro al limite; non un vantaggio |
| L · informazioni diverse dal prezzo | posizioni CFTC, giorni degli annunci, aste, curva dei future | 127 coppie fonte-mercato | 19-20/11 | nessuna prova al 60 % di potenza |

Dati: per la pipeline finale, barre di un minuto del CME da Databento dal 2017-01-01 e barre giornaliere dal 2010-06-06,
più le migliori quote a un minuto dei micro per lo spread; altre campagne hanno usato oro a pronti, opzioni, indici di
volatilità del Cboe, ETF, un pannello giornaliero di future su più classi, l'archivio gratuito di Binance e fonti
gratuite di informazioni diverse dal prezzo (CFTC, calendari macro e della Fed, aste del Tesoro, EIA e USDA). La
pipeline non ha mai aperto l'esame 2024-2025, e i dati di conferma comprati dal 28/09/2025 non sono mai stati letti
(rapporto, 5.1-5.2).

## 6. Risultati

- **Nessun guadagno netto con i mezzi di un privato** (rapporto, 8.1 e 13).
- **L'unico risultato positivo è il quando, non il dove, ed è modesto.** Il modello dello stadio 4 prevede se nei 30 minuti successivi arriverà un
  movimento di almeno 0,75 ampiezze tipiche, con un'AUC di 0,8642 sul Nasdaq, 0,8527 sull'S&P 500 e 0,8387 sull'oro
  (2019-2023); è quasi tutto ora del giorno e volatilità recente; non ha un riferimento ingenuo sull'ora del giorno, non è mai
  stato provato su dati nuovi, l'unità della sua etichetta è stata ridefinita dopo l'apertura dei dati, e il verso
  misurato con lui rende meno del costo (rapporto, 8.2).
- **Il sistema lento certificato non è un vantaggio.** Lungo su ES scalato sulla volatilità: +246,8 % netto contro
  +598,8 % del restare lunghi, Sharpe 0,70 contro 0,79; sull'oro +108,2 % contro +150,2 %, mesi positivi esattamente il
  50,0 %, criterio toccato e non superato con margine (rapporto, 8.3). È stato certificato con un criterio dichiarato
  dall'autore, fuori dal metodo dei piani sigillati.
- **Casi vicini.** Una regola di carry su 49 future ha avuto uno Sharpe netto di 0,81 su un periodo mai letto
  (1990-2009), poi 0,14 e tre criteri falliti sul 2022-2025; è arrivata alla conferma per decisione dell'autore dopo
  aver fallito un criterio in esplorazione, i suoi 49 mercati sono stati scelti nel 2026 (sopravvivenza), è chiusa per le regole
  sigillate e non è operabile sotto i 100 000 dollari. Gli altri casi vicini, e perché nessuno è un vantaggio, sono nel
  rapporto (8.7).

## 7. Costi, velocità e capitale

Un cliente al dettaglio paga la tariffa di borsa da non membro (circa quattro volte quella da membro sui micro indici),
il primo scaglione di commissione e lo spread; vede istantanee ogni 250 ms e sta a circa 113 ms di andata e ritorno da
Chicago, contro gare di latenza di 5-10 microsecondi (misurate sulle azioni del FTSE 100); e un solo contratto grande sul Nasdaq chiede dieci volte il
margine di un micro. Con 15 000 franchi una linea di lavoro si è fermata per il capitale prima di leggere un rendimento (un
portafoglio di tendenza sui micro: due classi di mercati delle tre necessarie), e il capitale esclude anche di tenere un
micro su oro, S&P, Nasdaq, petrolio o argento a un orizzonte di giorni (rapporto, 5b, 8.8 e 11.7).

![Quota di versi giusti necessaria per pagare un giro, per orizzonte di uscita](report/figure/pareggio_per_orizzonte.png)

*La quota di versi giusti che serve solo per pagare un giro, per orizzonte di uscita («giorno» = una decisione per
sessione). Sul Nasdaq con i costi del micro va dal 52,9 % a 15 minuti al 50,8 % a 240; sull'oro dal 58,7 % al 52,5 %.
I modelli ad alberi sul verso dentro la giornata hanno misurato il 49-52 % (capitolo B sopra). Rapporto, sezione 5b; i
valori del grafico sono in [`report/figure/pareggio_per_orizzonte.csv`](report/figure/pareggio_per_orizzonte.csv).*

## 8. Limiti e cose non provate

Dati già letti in campagne precedenti, regole cambiate durante il percorso, potenza bassa in molte celle, registro
incompleto (niente prima del 29/08/2026, lacune dopo), decisioni prese da agenti, verificabilità soprattutto interna, costi che il modello
non contiene (rapporto, sezione 10). Non provati: il libro completo e gli scambi al millisecondo, l'esecuzione sotto il
secondo, il flusso degli ordini sui future del CME, gli stadi 7-10 della pipeline, l'esame 2024-2025, la tendenza su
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
| [`report/`](report/) | il rapporto di ricerca (italiano), i riferimenti verificati, le figure |
| [`ledger/`](ledger/README.md) | il registro pubblico delle prove (7 311 righe), i riassunti delle campagne, la tabella di copertura del metodo, i costruttori |
| [`errata/`](errata/ERRATA.it.md) | ogni errore trovato, numerato da 1 a 81, con il suo effetto sui numeri (inglese e italiano) |
| [`phase1_lstm/`](phase1_lstm/README.md) | il codice della catena LSTM, spenta, con la storia dell'uso del futuro |
| [`pipeline/`](pipeline/README.md) | il codice della pipeline a stadi con piani sigillati, un README per stadio, un esempio sintetico |
| [`reports/`](reports/README.md) | riassunti in inglese delle 112 campagne registrate fino al 14/11, scritti prima del 18/11 per una bozza precedente (alcuni hanno costi vecchi; prevalgono il rapporto e il registro) |
| [`data/`](data/) | il file pubblico dei costi: tariffe ufficiali con indirizzo e data, senza spread misurati |
| [`docs/reproduce.md`](docs/reproduce.md) | quali dati ricomprare, da chi, per quali simboli, schemi e date; l'ordine della pipeline e che cosa non si riproduce da questo repository da solo (in inglese) |
| [`scripts/`](scripts/) | costruttori del file pubblico dei costi, della tabella di copertura del metodo e dell'indice dei riassunti |

**Si riproduce con il solo repository:** ogni conteggio del registro e la correzione di Holm cumulata (rapporto,
appendice E); la parte di tariffe del file dei costi contro i listini citati; la pipeline e i suoi test su dati
sintetici. **Non si riproduce senza ricomprare i dati:** ogni misura di mercato. I dati (Databento, IBKR) non si possono
ridistribuire e non sono qui; `docs/reproduce.md` elenca che cosa comprare. I numeri che vengono da file di risultati
privati sono etichettati nel rapporto e si possono controllare solo con l'archivio privato (rapporto, 10.6).

## Licenza e citazione

Testi, rapporto, registro e figure: CC BY 4.0 ([`LICENSE`](LICENSE)). Codice: Apache-2.0
([`LICENSE-CODE`](LICENSE-CODE)). Per citare questo lavoro: [`CITATION.cff`](CITATION.cff).

Questa è ricerca, non un consiglio d'investimento.
