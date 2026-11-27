# Esiste un guadagno netto per un privato sui future micro? Uno studio con piani sigillati (versione italiana breve)

**Dennis Gallicchio, ricercatore indipendente**

Versione italiana breve dell'articolo `paper/paper.md` (inglese), basata sulla versione 2.0.0 dello studio (27/11/2026). Contiene
solo l'abstract e le conclusioni; il testo che prevale, per i numeri, è il rapporto italiano `report/RAPPORTO_DI_RICERCA.md`.
Licenza: CC BY 4.0.

## Abstract

Un privato con un conto piccolo (lo studio è partito da 10 000-15 000 franchi svizzeri) può trovare una regola sistematica sui
future che guadagni dopo i costi reali, in modo stabile, e che regga su dati non usati per sceglierla? Un solo ricercatore,
aiutato da agenti software, l'ha cercata sui future micro del CME (Nasdaq-100, S&P 500, oro), poi su altri future, cripto,
opzioni e informazioni diverse dal prezzo, ai costi di Interactive Brokers UK. Il metodo è nato strada facendo: piani sigillati
prima dei numeri, canarini, controlli di look-ahead sui prezzi d'ingresso e d'uscita, potenza minima e correzione di Holm sul
registro cumulato di tutte le prove. Il registro conta 7 394 righe in 133 campagne. Non è stato trovato nessun guadagno netto:
nessuna regola direzionale intraday ha superato il proprio criterio, e l'unica regola certificata, una posizione lunga a
volatilità controllata, è esposizione al mercato. L'unico risultato positivo è il «quando»: un modello prevede che arriverà un
movimento ampio, non in quale verso, ma è quasi tutto orario e volatilità recente, e una semplice regola ora più volatilità lo
eguaglia entro il margine utile sull'esame 2024-2025. Più capitale o un broker più economico fanno risparmiare una frazione di
punto base. La mappa di copertura di 112 linee finisce con 54 provate, 40 non esaminabili per potenza e 18 fuori portata. Lo
studio non dimostra che un margine non esista: dice che cosa non è stato provato e elenca i propri limiti, fra cui i dati letti
molte volte e una verifica in gran parte interna.

## Conclusioni

Con barre di un minuto e quotazioni del primo livello, ai costi di un cliente al dettaglio sui contratti micro, nei mercati e
negli anni studiati, non è stata trovata nessuna regola direzionale intraday che superi il criterio di guadagno scritto prima.
Non è stata la correzione cumulata a fermarle, alla quale nessuna prova di direzione si è avvicinata, ma il criterio della
campagna. Ciò che i modelli imparano bene è quando il mercato si muoverà, e questo è soprattutto orario e volatilità recente;
la direzione, dove compare, è troppo piccola per pagare i costi. L'unica regola certificata è una forma controllata di
esposizione al mercato, non un vantaggio. Più capitale e un broker più economico cambiano il costo del giro di una frazione di
punto base, e nessuna regola misurata sta nella fascia in cui conterebbe.

Dai dati non si può concludere che un vantaggio intraday non possa esistere: altri dati (libro degli ordini completo, scambi al
millisecondo), altri strumenti, costi, capitali o informazioni possono dare un'altra risposta. Non si può concludere che le
strade non esaminate per mancanza di potenza siano chiuse dai dati: le chiude una regola scritta. Non si può concludere che il
sistema lento funzionerà, che il «quando» sia confermato in modo indipendente, né che gli effetti della letteratura non esistano.

Due casi sono rimasti al filo e non sono stati provati, per decisione dell'autore del 27/11/2026: il filtro sulla sicurezza del
segnale (potenza 59,96 % senza decadimento della letteratura, ma 0,68 % col metro fissato prima) e la strategia C3 del catalogo
(41,5 % secondo il validator, nella fascia 40-60 % in cui decide l'autore). La clausola di chiusura resta valida: il metro
(effetto ridotto al 42 %) era fissato prima delle tabelle e cambiarlo dopo aver visto quali celle lascia vicino alla soglia
vorrebbe dire sceglierlo sui risultati; la soglia del 60 % è la regola dello studio, scritta prima dei dati; e una prova nuova
fatta dopo la clausola proprio sui due casi più vicini alla soglia sarebbe la selezione a posteriori che la clausola e i piani
sigillati servono a impedire.

Con i mezzi di un privato, fino a 250 000 franchi e con i broker accessibili a un residente in Svizzera, nessun guadagno netto è
stato trovato: il «No» regge. La clausola sigillata prima scatta; lo studio si riapre solo con un dato nuovo mai usato o con un
cambiamento documentato dei costi, e sempre con una domanda sola e un piano sigillato. Niente di questo testo è una base per
operare con denaro vero.
