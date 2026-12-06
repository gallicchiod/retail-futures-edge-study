# Appendice I. L'estensione ad alta frequenza (dicembre 2026)

> BOZZA preparata il 6/12/2026 sul ramo locale `lavoro/v2.2-estensione-hf`, prima del verdetto. Ogni `⟦…⟧` si riempie
> solo dal verdetto del `validator` dell'estensione (stato in `estensione_hf/research/estensione_hf/STATO.md`
> nell'archivio privato). Prima del tag, `grep -rn "⟦" .` non deve stampare niente. La traduzione inglese è
> `HIGH_FREQUENCY_EXTENSION.md`.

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
- Anni di sviluppo: 2019-2023. Il periodo d'esame 2024-2025 resta chiuso ⟦salvo apertura dell'autore, una volta: dirlo
  qui⟧.
- Varianti, sugli stessi orizzonti e sugli stessi anni:
  - A: regola semplice senza alberi;
  - B: i due GBM senza filtro;
  - C: il filtro semplice;
  - D: i due GBM con il terzo modello;
  - E: il canarino, cioè il terzo modello su etichette mescolate.
- Famiglia di 20 p: 2 mercati × 5 orizzonti × {D meno B, D netto > 0}.
- Potenza calcolata prima dei dati (`P0_POTENZA.json`): ⟦celle con verdetto possibile e celle solo descrittive⟧.
- Detto prima del sigillo: «D netto > 0» ha potenza uguale ad α per costruzione, perché il lordo di B è circa zero.
  Quindi la fase 1 non può dire «paga i costi» con un verdetto.
- Decisione dell'autore del 6/12/2026, scritta prima di qualunque risultato di D ed E: la cella MNQ 120' è esclusa (p = 1).
  Lì il canarino dell'uso del futuro K-C2.D è rimasto rosso (z 2,03 < 3). Il testo è in `F1_DECISIONE_DENNIS_20261206.md`.

## I.3 Risultati

⟦tabella per mercato e orizzonte: operazioni, verso giusto, lordo e netto per operazione per A-E; D meno B con
intervallo; Holm cumulato; potenza⟧

⟦canarino E: il terzo modello mescolato perde il vantaggio?⟧

## I.4 Flusso degli ordini (fase 2)

⟦raccomandazione «vale la pena comprare Databento» / «non vale la pena», con il preventivo; decisione dell'autore con la
data; se comprato, il risultato con e senza flusso⟧

## I.5 Che cosa cambia nelle conclusioni

⟦un paragrafo: la conclusione della sezione 13 regge / cambia, e perché; la mappa di copertura riceve ⟦n⟧ righe nuove⟧

## I.6 Registro ed errata

⟦righe aggiunte al registro (campagna, intervallo di righe, totale nuovo); errata 90 e seguenti, se ce ne sono⟧
