# Appendice I. L'estensione ad alta frequenza (dicembre 2026)

> Aggiunta nella versione 2.2.0. I numeri vengono dal verdetto del `validator` dell'estensione (`VERDICT_F1.md`, agente
> `validator` su Claude Fable 5.2, 6/12/2026, nell'archivio privato `estensione_hf/research/estensione_hf/`), che ha
> ricalcolato la misura con codice proprio e l'ha riprodotta al bit. La traduzione inglese è `HIGH_FREQUENCY_EXTENSION.md`.
> Unità: punti base (bps) per operazione, al netto dei costi dove è scritto «netto».

## I.1 Perché lo studio è stato riaperto

Lo studio si è chiuso il 27/11/2026 (sezione 8.12). Il 2/12/2026 l'autore l'ha riaperto in modo limitato, per due cose mai
provate:
- un terzo modello che impara dai risultati netti delle singole operazioni della strategia completa quali prendere (un
  filtro finale);
- il flusso degli ordini (scambi con il lato aggressivo) come input in più.

Tutto il resto è rimasto chiuso. La riga di riapertura è nel piano della pipeline. Il registro resta uno solo, e la
correzione cumulata conta ogni prova precedente.

## I.2 Piano

- Piano sigillato `F1_PIANO.md` (sha256 `ee22091d…bb75`, 2026-12-05T21:04:46Z), con la nota 1 e l'emendamento 1. Entrambi
  sono stati sigillati prima di leggere qualunque risultato della strategia.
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
- Ingresso al prezzo d'apertura della barra dopo la decisione, uscita alla chiusura dopo h minuti, una posizione alla volta.
  Costi dal listino ufficiale IBKR e dalle quote misurate; costo per giro misurato: MNQ 0,82 bps, MGC 2,00 bps, MES 1,25 bps
  (mediana sulle operazioni).
- Famiglia di 20 p: 2 mercati × 5 orizzonti × {D meno B, D netto > 0}.
- Potenza calcolata prima dei dati (`P0_POTENZA.json`). Ammettono un verdetto su D meno B cinque celle: MNQ 5' (potenza
  100 %), MGC 5', 15', 30' (100 %) e MGC 60' (80,2 %). Sono solo descrittive MNQ 15' (53,2 %), 30' (2,6 %), 60' (0,2 %),
  120' (0,0 %) e MGC 120' (7,7 %).
- Detto prima del sigillo: «D netto > 0» ha potenza uguale ad α per costruzione, perché il lordo di B è circa zero.
  Quindi la fase 1 non può dire «paga i costi» con un verdetto.
- Decisione dell'autore del 6/12/2026, scritta prima di qualunque risultato di D ed E: la cella MNQ 120' è esclusa (p = 1).
  Lì il canarino dell'uso del futuro K-C2.D è rimasto rosso (z 2,03 < 3). Il testo è in `F1_DECISIONE_DENNIS_20261206.md`.

## I.3 Risultati

**Il terzo modello non aggiunge niente che paghi i costi.** Nelle cinque celle con un verdetto possibile il filtro D è
**FALSIFIED**: il limite superiore dell'intervallo al 95 % di D meno B sta sotto il costo per giro della cella, quindi
l'effetto che servirebbe è escluso. Nessuna cella è confermata. Il netto di D è negativo in tutte e nove le celle misurate.

| cella | potenza | D − B | IC95 di D − B | pieghe con D − B > 0 | p1 | netto di D | IC95 del netto di D | verdetto |
|---|---|---|---|---|---|---|---|---|
| MNQ 5' | 100,0 % | −0,029 | [−0,131; +0,085] | 2/4 | 0,653 | −0,787 | [−0,984; −0,580] | FALSIFIED |
| MNQ 15' | 53,2 % | −0,283 | [−0,648; +0,112] | 1/4 | 0,916 | −0,852 | [−1,421; −0,293] | descrittiva |
| MNQ 30' | 2,6 % | −0,167 | [−0,788; +0,468] | 3/4 | 0,782 | −0,878 | [−1,778; +0,096] | descrittiva |
| MNQ 60' | 0,2 % | −0,862 | [−2,159; +0,431] | 1/4 | 0,910 | −0,524 | [−2,353; +1,296] | descrittiva |
| MNQ 120' | 0,0 % | non stimato | — | — | 1 | — | — | esclusa prima dei dati |
| MGC 5' | 100,0 % | −0,003 | [−0,037; +0,033] | 3/5 | 0,516 | −2,085 | [−2,174; −1,993] | FALSIFIED |
| MGC 15' | 100,0 % | +0,140 | [+0,016; +0,255] | 5/5 | 0,019 | −1,821 | [−2,077; −1,567] | FALSIFIED |
| MGC 30' | 100,0 % | −0,039 | [−0,282; +0,209] | 2/5 | 0,517 | −2,022 | [−2,505; −1,515] | FALSIFIED |
| MGC 60' | 80,2 % | +0,007 | [−0,508; +0,505] | 3/5 | 0,408 | −2,032 | [−2,930; −1,174] | FALSIFIED |
| MGC 120' | 7,7 % | +0,375 | [−0,732; +1,504] | 4/5 | 0,167 | −1,501 | [−3,178; +0,130] | descrittiva |

Il costo per giro congelato nel piano è 0,88 bps per MNQ e 2,04-2,05 bps per MGC. Il lordo delle operazioni tenute da D ne
copre fra l'1 % e il 40 %.

- **MGC 15'** è l'unica cella con D meno B positivo e intervallo sopra zero, in 5 pieghe su 5. È una differenza nominale,
  non un margine dimostrato: p1 = 0,019 non passa l'Holm della famiglia di 20 (soglia del rango 1: 0,0025) né l'Holm cumulato
  sull'oro (2 404 prove, soglia 2,08·10⁻⁵). E anche il limite superiore, +0,255 bps, è circa un ottavo del costo da coprire.
- **Correzione per le prove multiple.** Nessuno dei 20 p passa l'Holm della famiglia né l'Holm cumulato sul registro
  (Nasdaq: 1 384 prove, soglia 3,61·10⁻⁵).
- **Le celle descrittive** non hanno un verdetto per disegno. Anche lì il limite superiore di D meno B sta sotto il costo.
- **La strategia senza filtro (B)** ha netto negativo in tutte le celle tranne MNQ 60' (+0,337, IC −0,888 / +1,575, potenza
  0,2 %): è una riga descrittiva, non un margine. La regola semplice A ha netto negativo ovunque, anche sul MES.

**Canarino E.** Il terzo modello allenato su etichette mescolate si comporta come quello vero: la differenza E meno B ha
|z| al più 1,49 in tutte e nove le celle misurate (verde sotto 3,29). Il filtro non impara niente che le etichette casuali
non diano.

**Controlli.** Il `validator` ha ricostruito una per una 1 194 870 operazioni dai prezzi, con codice proprio: 1 306
confronti con i risultati della corsa, nessuna differenza. Ha rigiocato B e D su 23 pieghe (MNQ 5' e 60', MGC 5', 15' e
60') e li ha riottenuti al bit. Ogni operazione entra alla barra dopo la decisione. Il periodo d'esame non è stato letto.
Quattro scostamenti minori dal piano, nessuno dei quali cambia un esito, sono nelle errata (I.6).

## I.4 Flusso degli ordini (fase 2)

La regola sigillata (§7.3 del piano) dice «vale la pena comprare i dati del flusso» se il filtro arriva vicino ai costi
in almeno una cella, oppure se il flusso avrebbe potenza. Nessuna delle due vale:
- il lordo delle operazioni tenute da D copre al più il 40 % del costo, sotto il 75 % richiesto, in tutte le celle;
- la potenza del flusso calcolata prima dei dati è al più 1,5·10⁻⁹ su ogni orizzonte di MNQ.

**Esito della regola: non vale la pena.** Il listino Databento letto il 6/12/2026 (piano CME Standard, 199 $ al mese)
copre solo gli ultimi 12 mesi, che cadono nel periodo di conferma chiuso. Lo storico 2019-2023 si compra a consumo, per
una stima interna di 630-1 265 $ per il solo micro Nasdaq. La decisione d'acquisto è dell'autore: alla data di questa
versione non è stato comprato niente, e la fase 2 non è stata eseguita.

## I.5 Che cosa cambia nelle conclusioni

Niente. La sezione 13 regge: un terzo modello che filtra le operazioni della strategia completa non porta il netto sopra
zero in nessuna cella misurata. Dove ha la potenza per dirlo, esclude un guadagno pari al costo per giro, perché la
differenza che aggiunge è di centesimi o decimi di punto base contro costi di 0,9-2 punti base. Il flusso degli ordini
resta non esaminabile per potenza.

La mappa di copertura dell'appendice H resta quella della chiusura del 27/11/2026 (112 linee). L'estensione aggiunge due
linee, che stanno qui e non cambiano i conteggi dell'appendice H:

| id | linea | stato | motivo |
|---|---|---|---|
| HF-1 | Terzo modello che filtra le operazioni della strategia completa (MNQ, MGC; 5-120 minuti) | provata | 5 celle FALSIFIED, 4 descrittive, 1 esclusa prima dei dati; netto di D negativo in 9 celle su 9 |
| HF-2 | Flusso degli ordini come input del filtro (MNQ) | non esaminabile | Potenza al più 1,5·10⁻⁹; regola sigillata «non vale la pena», niente comprato |

La conclusione della sezione 13.2 vale anche qui: su altri dati (libro degli ordini completo), altri costi o altro capitale
la risposta può essere diversa.

## I.6 Registro ed errata

⟦righe aggiunte al registro (campagna, intervallo di righe, totale nuovo); errata 90 e seguenti, se ce ne sono⟧
