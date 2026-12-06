# Appendice I. L'estensione ad alta frequenza (dicembre 2026)

> Aggiunta nella versione 2.2.0. Le fonti, nell'archivio privato `pipeline_pulita/research/estensione_hf/`, sono due:
> - il verdetto del `validator` (`VERDICT_F1.md`, Claude Fable 5.2, 6/12/2026), che ha ricalcolato la misura e l'ha
>   riprodotta al bit;
> - il rapporto della fase alla revisione 2 (`RAPPORTO_F1.md`), dopo la revisione critica di fine stadio. Da qui vengono le
>   AUC, la quota tenuta da E e il listino Databento.
>
> Come nel resto del rapporto (sezioni 5.3, 5.4 e 5b), i costi in punti base e i netti compaiono solo come ordine di
> grandezza o come segno, perché insieme alle tariffe darebbero lo spread del fornitore. Si pubblicano le differenze fra
> due varianti sulle stesse sessioni, i conteggi, le potenze e i p; nel registro pubblico i p del test «D netto > 0»
> hanno un solo decimale, perché a più cifre ridarebbero il netto. Unità: punti base (bps) per operazione. La traduzione
> inglese è `HIGH_FREQUENCY_EXTENSION.md`.

## I.1 Perché lo studio è stato riaperto

Lo studio si è chiuso il 27/11/2026 (sezione 8.12) con una clausola sigillata: si riapre solo con un dato nuovo o con un
cambiamento di costi documentato (sezione 8.11). Il 2/12/2026 l'autore l'ha riaperto in modo limitato senza nessuna delle
due condizioni. Il terzo modello usa i dati già in casa. **La riapertura è quindi una deroga alla clausola**, decisa
dall'autore dopo la chiusura, e va letta così. L'oggetto erano due cose mai provate:
- un terzo modello che impara dai risultati delle singole operazioni della strategia completa quali prendere (un filtro
  finale);
- il flusso degli ordini (scambi con il lato aggressivo) come input in più.

Tutto il resto è rimasto chiuso. Il registro resta uno solo. La correzione cumulata conta le prove precedenti registrate
sullo stesso sottostante, con i limiti scritti in I.6.

## I.2 Piano

- Piano sigillato `F1_PIANO.md` (sha256 `ee22091d…bb75`, 2026-12-05T21:04:46Z).
  - La nota 1 è stata sigillata prima di qualunque numero e non cambia criteri.
  - L'emendamento 1 è stato scritto dopo che il canarino dell'uso del futuro K-C2 era risultato rosso in una cella (MGC
    120', z 2,8 contro 3). Ne ha ridefinito la riga, perché la prima esecuzione non seguiva il testo sigillato. La nuova
    definizione è più severa sul lato causale ma più larga in un punto: usa tutti gli anni invece del solo 2022, e con
    essa MGC 120' passa da rossa (z 2,84) a verde (z 7,88). È l'unico criterio sigillato cambiato.
  - Prima del sigillo dell'emendamento, i primi canarini avevano già scritto una statistica reale di D meno B su MGC 120'
    (pieghe 2020-2021, z −0,20; cella descrittiva) e le quote di operazioni tenute da D. Nessuna corsa vera era partita.
- Mercati: MNQ (dati NQ) e MGC (dati GC). MES solo come variante A descrittiva.
- Orizzonti: 5, 15, 30, 60 e 120 minuti.
- Anni di sviluppo: pieghe annuali 2019-2023 (per D su MNQ: 2020-2023). Il periodo d'esame 2024-2025 è rimasto chiuso e non
  è stato letto: l'ultimo istante letto è il 29/12/2023.
- Varianti, sugli stessi orizzonti e sugli stessi anni:
  - A: regola semplice senza alberi;
  - B: i due GBM senza filtro (la strategia completa);
  - C: il filtro semplice;
  - D: i due GBM con il terzo modello (il candidato);
  - E: il canarino, cioè il terzo modello su etichette mescolate.
- Esecuzione: ingresso al prezzo d'apertura della barra dopo la decisione, uscita alla chiusura dopo h minuti, una posizione
  alla volta. Costi dal listino ufficiale IBKR e dalle quote misurate. Un giro costa meno di 1 bps su MNQ, circa 1 su MES e
  circa 2 su MGC.
- Famiglia di 20 p: 2 mercati × 5 orizzonti × {D meno B, D netto > 0}.
- Potenza calcolata prima dei dati (`P0_POTENZA.json`).
  - Ammettono un verdetto su D meno B cinque celle: MNQ 5' (potenza 100 %), MGC 5', 15', 30' (100 %) e MGC 60' (80,2 %).
  - Sono solo descrittive MNQ 15' (53,2 %), 30' (2,6 %), 60' (0,2 %), 120' (0,0 %) e MGC 120' (7,7 %).
  - Per MNQ la potenza che decide è quella del 2020-2023, gli anni in cui D si misura. La scelta è stata fatta dopo aver
    calcolato la potenza e prima del sigillo. È la più severa: MNQ 15' scende da 79,6 % a 53,2 % e diventa descrittiva.
- Detto prima del sigillo: «D netto > 0» ha potenza uguale ad α per costruzione, perché il lordo di B è circa zero.
  Quindi la fase 1 non può dire «paga i costi» con un verdetto.
- Decisione dell'autore del 6/12/2026: la cella MNQ 120' è esclusa (p = 1).
  - Lì il canarino K-C2.D, nella definizione dell'emendamento, è risultato rosso (z 2,03 < 3).
  - La decisione è stata presa prima della corsa vera e prima di qualunque netto, D meno B o p di D della corsa vera.
    Esistevano solo la statistica dei primi canarini su MGC 120', detta sopra, lo z di E meno B in tutte le dieci celle e
    le quote tenute da D.
  - Con p = 1, la scelta più prudente, nessun esito cambia. Il testo è in `F1_DECISIONE_DENNIS_20261206.md`.

## I.3 Risultati

**Il filtro è falsificato dove la misura può decidere, e non deciso dove la potenza manca.**
- Nelle cinque celle con un verdetto possibile il filtro D è **FALSIFIED**: il limite superiore dell'intervallo al 95 % di
  D meno B sta sotto il costo per giro della cella, quindi l'effetto che servirebbe è escluso. Nessuna cella è confermata.
- Il netto stimato di D è negativo in tutte e nove le celle misurate. In tre celle descrittive (MNQ 30' e 60', MGC 120') il
  suo intervallo attraversa lo zero.
- Per questo il kill dell'intera fase non è scattato: il piano lo fa scattare solo se anche quegli intervalli stanno sotto
  zero. Quindi la frase sigillata «il filtro non aggiunge niente che paghi i costi» non si scrive.

| cella | potenza | D − B | IC95 di D − B | pieghe con D − B > 0 | p1 | netto di D | verdetto |
|---|---|---|---|---|---|---|---|
| MNQ 5' | 100,0 % | −0,029 | [−0,131; +0,085] | 2/4 | 0,653 | negativo, IC sotto zero | FALSIFIED |
| MNQ 15' | 53,2 % | −0,283 | [−0,648; +0,112] | 1/4 | 0,916 | negativo, IC sotto zero | descrittiva |
| MNQ 30' | 2,6 % | −0,167 | [−0,788; +0,468] | 3/4 | 0,782 | negativo, IC attraversa lo zero | descrittiva |
| MNQ 60' | 0,2 % | −0,862 | [−2,159; +0,431] | 1/4 | 0,910 | negativo, IC attraversa lo zero | descrittiva |
| MNQ 120' | 0,0 % | non stimato | — | — | 1 | — | esclusa prima dei dati |
| MGC 5' | 100,0 % | −0,003 | [−0,037; +0,033] | 3/5 | 0,516 | negativo, IC sotto zero | FALSIFIED |
| MGC 15' | 100,0 % | +0,140 | [+0,016; +0,255] | 5/5 | 0,019 | negativo, IC sotto zero | FALSIFIED |
| MGC 30' | 100,0 % | −0,039 | [−0,282; +0,209] | 2/5 | 0,517 | negativo, IC sotto zero | FALSIFIED |
| MGC 60' | 80,2 % | +0,007 | [−0,508; +0,505] | 3/5 | 0,408 | negativo, IC sotto zero | FALSIFIED |
| MGC 120' | 7,7 % | +0,375 | [−0,732; +1,504] | 4/5 | 0,167 | negativo, IC attraversa lo zero | descrittiva |

D meno B è la differenza fra i netti per operazione di D e di B sulle stesse sessioni. Il costo per giro congelato nel piano,
che fa da soglia, è sotto 1 bps su MNQ e circa 2 su MGC. Il lordo delle operazioni tenute da D ne copre meno della metà
in ogni cella.

- **MGC 15'** è l'unica cella con D meno B positivo e intervallo sopra zero, in 5 pieghe su 5. È una differenza nominale
  non corretta, non un margine:
  - è la cella col p più basso fra nove, quindi letta a posteriori;
  - p1 = 0,019 non passa l'Holm della famiglia di 20 (soglia del rango 1: 0,0025) né l'Holm cumulato sull'oro (soglia
    2,08·10⁻⁵, I.6);
  - la stima vale meno di un decimo del costo, e anche il limite superiore, +0,255 bps, ne è circa un ottavo.
- **Correzione per le prove multiple.** Nessuno dei 20 p passa l'Holm della famiglia né l'Holm cumulato sul registro.
- **Le celle descrittive** non hanno un verdetto per disegno. Nelle quattro misurate anche il limite superiore di D meno B sta
  sotto il costo, ma il piano non ammette di chiuderle per questo.
- **Le altre varianti.** Le stime nette di A, B, C ed E sono negative in tutte le celle, con due eccezioni a MNQ 60': B ed E.
  Entrambe hanno l'intervallo che attraversa lo zero e potenza 0,2 %: sono righe descrittive, non un margine.

**Canarino E.** Il terzo modello allenato su etichette mescolate non batte B in nessuna cella: la differenza E meno B ha
|z| al più 1,49 in tutte e nove le celle misurate (verde sotto 3,29). Il canarino dice solo che il metodo non crea guadagni
dal nulla; non c'è un test di D contro E. D non si comporta come E: tiene fra il 38 % e il 91 % delle operazioni secondo la
piega (nominale 50 %), E resta vicino al 50 %.

**Controlli.**
- Il `validator` ha ricostruito con codice proprio, una per una, 1 194 870 operazioni dai prezzi: 1 306 confronti con i
  risultati della corsa, nessuna differenza.
- Ha rigiocato B e D su 23 pieghe (MNQ 5' e 60', MGC 5', 15' e 60') e li ha riottenuti al bit. I due GBM a monte sono stati
  rieseguiti, non riscritti.
- Ogni operazione entra alla barra dopo la decisione. Il periodo d'esame non è stato letto.
- Tredici scostamenti dal piano sono nelle errata (I.6): quattro trovati dal validator e nove dalla revisione critica.
  Altri due, minori e dichiarati dall'executor, sono nel verdetto. Nessuno cambia un esito.

## I.4 Flusso degli ordini (fase 2)

La regola sigillata (§7.3 del piano) dice «vale la pena comprare i dati del flusso» in due casi: se il filtro arriva vicino
ai costi in almeno una cella, oppure se il flusso avrebbe potenza. Nessuna delle due vale.
- **Il filtro non arriva vicino ai costi.** Il lordo delle operazioni tenute da D copre meno della metà del costo, contro
  il 75 % richiesto, in tutte e nove le celle misurate. È questo il criterio che ha deciso.
- **Il flusso non avrebbe potenza.** Calcolata prima dei dati con l'effetto della letteratura, la potenza è circa 0 (al più
  1,5·10⁻⁹) su ogni orizzonte di MNQ.
  - Due conti più vecchi sugli stessi dati: il flusso come verso sul Nasdaq a 30 minuti dava 54,8 % (riga C6-T1
    dell'appendice H). Il verso a 5 minuti con i volumi aggressivi su MNQ dava 62,1 % (riga M1-V5v), l'unica linea dello
    studio con potenza sopra il 60 %.
  - Quella potenza riguarda il verso, non il pagare i costi, che per la stessa linea era 0 % (riga M1-V5c). La regola
    sigillata guarda il secondo.
  - La domanda della riga M1-V5v resta non esaminata, per la decisione qui sotto.

**Esito della regola: non vale la pena.**
- Il listino Databento letto il 6/12/2026 (piano CME Standard, 199 $ al mese) copre solo gli ultimi 12 mesi. Cadono nel
  periodo di conferma chiuso.
- Lo storico 2019-2023 si compra a consumo e la tariffa non è pubblicata. Una stima interna, non un preventivo, dà circa
  980-1 960 $ per MNQ, MES e MGC insieme.

**Decisione dell'autore (6/12/2026): non comprare.** Le sue parole: «se tutte le analisi hanno dato risultati negativi, sì,
va bene». La fase 2 non è stata eseguita e non è stato comprato niente. La ricerca ad alta frequenza è quindi chiusa per
questa decisione, presa sulla raccomandazione della regola sigillata. Non l'ha chiusa il kill della fase, che non è scattato
(I.3), né una prova sul flusso, che non c'è stata.

## I.5 Che cosa cambia nelle conclusioni

Niente. La sezione 13 regge.
- Dove ha la potenza per dirlo, la misura esclude che un terzo modello che filtra le operazioni della strategia completa
  aggiunga un guadagno pari al costo per giro. Nelle cinque celle con verdetto la differenza stimata va da −0,04 a +0,14 bps, contro un
  costo per giro sotto 1 bps su MNQ e circa 2 su MGC.
- Dove la potenza manca la domanda resta non decisa, con il netto stimato comunque negativo.
- Il collo di bottiglia resta il verso (AUC 0,52-0,54), non il quando.
- Il flusso degli ordini non è stato misurato.

La mappa di copertura dell'appendice H resta quella della chiusura del 27/11/2026 (112 linee). L'estensione aggiunge due
linee, che stanno qui e non cambiano i conteggi dell'appendice H:

| id | linea | stato | motivo |
|---|---|---|---|
| HF-1 | Terzo modello che filtra le operazioni della strategia completa (MNQ, MGC; 5-120 minuti) | provata | Falsificato dove misurabile (5 celle FALSIFIED), non deciso nelle 4 descrittive, 1 cella esclusa prima dei dati; netto stimato di D negativo in 9 celle su 9 |
| HF-2 | Flusso degli ordini come input del filtro (MNQ) | non esaminabile | Potenza circa 0 con l'effetto della letteratura; regola sigillata «non vale la pena»; l'autore ha deciso di non comprare i dati |

La conclusione della sezione 13.2 vale anche qui: su altri dati (libro degli ordini completo), altri costi o altro capitale
la risposta può essere diversa.

## I.6 Registro ed errata

- **Registro.** La fase 1 aggiunge 65 righe al registro unico privato, campagna «Estensione HF · Fase 1 filtro D».
  - 20 righe hanno un p: i due test di D nelle dieci celle. Le due di MNQ 120' hanno p = 1 per la decisione dell'autore.
  - 45 righe sono descrittive (A, B, C, E): MNQ 20, MGC 20, MES 5.
  - La copia pubblica è il file a parte `ledger/ledger_hf_extension_2026-12.csv`, fatto con lo stesso script e le stesse
    regole di `ledger/ledger.csv`.
  - `ledger/ledger.csv` resta quello della versione 2.1 (7 394 righe in 133 campagne), così i conteggi del rapporto e
    dell'articolo restano ricalcolabili. Il README del registro spiega i due file.
- **N cumulati e soglie del rango 1.**

  | perimetro | perimetri del piano dell'estensione | perimetri del rapporto (sezione 6.5, `ledger/recount.py`), con le 65 righe |
  |---|---|---|
  | Nasdaq | 1 384 (NQ, MNQ) · 3,61·10⁻⁵ | 1 392 · 3,59·10⁻⁵ |
  | S&P 500 | 1 013 (ES, MES) | 1 026 · 4,87·10⁻⁵ |
  | oro | 2 404 (dieci nomi, con oro a pronti e opzioni) · 2,08·10⁻⁵ | 2 393 · 2,09·10⁻⁵ |

  - Nessuno dei 20 p passa con nessuna delle due definizioni.
  - Le 22 righe del registro che passavano l'Holm cumulato nella 2.1 (7 Nasdaq, 9 S&P, 6 oro) passano ancora, ricalcolate
    con le 65 righe in coda (`python ledger/recount.py --with-extension`). Il margine è stretto per una riga
    dell'S&P, che regge fino a N = 1 026: proprio l'N nuovo.
  - Gli N sono limiti inferiori. Non contano 405 righe del registro senza strumento. Non contano nemmeno le valutazioni in
    più sugli anni di sviluppo: le varianti di D nei canarini, la sensibilità del validator e la statistica dei primi
    canarini.
- **Errata.** La voce 90 (`errata/ERRATA.md`) elenca tredici scostamenti dichiarati, quattro trovati dal validator e nove
  dalla revisione critica di fine stadio. Nessuno cambia un esito.
