# Appendice J. Controlli descrittivi contro una distribuzione nulla (8/12/2026)

> Aggiunta nella versione 2.2.1, uscita con la 2.3.0. Le fonti sono quattro, tutte nell'archivio privato (il worktree
> `controlli_nullo` di `pipeline_pulita`, ramo `ricerca/controlli-nullo-20261208`, cartella
> `research/controlli_nullo_20261208/`):
> - il piano sigillato `PIANO_CONTROLLI_NULLO_2.2.1.md` (sha256 `38470ae952ec17ed28c0e63be89842c7f7aede6c6ec3ff1f7d3601273e20101a`,
>   sigillo nel commit `964459f3`);
> - le uscite `uscite/results.json` (sha256 `433a7846b92055167e9e550740945149fb94be2bad1267f1bda5a95ee6707f4f`) e
>   `uscite/RAPPORTO_NUMERI.md` (sha256 `b93d5cd1239bca9b19cb8dfeb5cde3150b539482dde02850967e557bbaa4be7c`), commit `dcefc3a9`;
> - il verdetto del `validator` (`VERDICT_CONTROLLI_NULLO.md`, Opus 5.5, 8/12/2026), commit `9de81c2f`, che ha ricalcolato
>   ogni percentile, p e p corretto con Holm dai grezzi con codice proprio, con scarto massimo 0;
> - il mandato del 6/12/2026 («ogni confronto contro una distribuzione casuale, non contro un solo portafoglio»).
>
> I numeri qui sotto sono copiati dal verdetto e da `RAPPORTO_NUMERI.md`. Come nel resto del rapporto, non si ripubblicano
> costi in punti base né netti per cella delle strategie chiuse; si pubblicano gli Sharpe netti, i drawdown e le quote di mesi
> positivi delle strategie sui tratti, come il rapporto fa per il sistema certificato (sezione 8.3). La traduzione inglese è
> `NULL_DISTRIBUTION_CONTROLS.md`.

## J.1 Che cos'è questa appendice, e che cosa non è

È un **controllo descrittivo**. Lo studio aveva giudicato tre confronti contro un solo riferimento: i portafogli di ETF a
volatilità gestita del sistema lento contro pesi fissi (S1: S1.17 e S1.03; sezione 8.1 riga K, appendice D e
`reports/2026-10_to_11/eight_strategies.md`), il long per sottostante certificato (ES e GC, sezione 8.3) e il modello
long/short contro sempre-long (E0, 0 celle su 90 in `reports/2026-06_to_09/2026-09-30_e0_long_short_vs_always_long.md`).
Un confronto con un solo riferimento può dipendere dalla fortuna di quel riferimento. Qui S1 si colloca dentro due
distribuzioni nulle (portafogli fissi casuali, strategie casuali); il long per asset dentro un'esposizione casuale (su un
asset i portafogli fissi degenerano in un'esposizione costante, mostrata ma fuori famiglia); E0 dentro lati casuali.

- **I verdetti pubblicati non cambiano.** S1 aveva un piano d'esplorazione sigillato; il long per asset ed E0 non avevano né
  un piano sigillato né un verdetto di un validator. Niente qui diventa un «passa», una falsificazione o un «edge». Le
  conclusioni della sezione 13 restano.
- **Nessuna riga è «meglio del caso».** L'etichetta sigillata chiede un p corretto con Holm sotto 0,05 e, per il nullo a
  strategie casuali (C), un rapporto mediano di giro ρ dentro [0,9; 1,1]. Una riga passa Holm (S1.03·C·Sharpe, p di Holm
  0,008) ma il suo nullo non è pari nel giro (ρ 0,891): per la regola sigillata non è «meglio del caso». Nessun'altra riga
  passa.
- Ogni periodo usato era già stato letto dalla prova originale. Parte dei tratti sta nel 2024-2025, il periodo che il
  rapporto chiama d'esame per le linee intraday: LA da 2024-01 a 2025-08 (dentro la finestra certificata) ed E0 fino al
  2025-09-27 (le previsioni salvate lo coprono); S1 finisce nel 2019. Niente è confermativo, e nessun dato di conferma o
  d'esame è stato aperto.
- Il piano è scritto da chi conosceva i risultati pubblicati; per questo nessun parametro del piano viene da un numero di
  quei risultati.
- Il controllo sta fuori dai mandati della ricerca: nessuna voce del registry, nessuna correzione globale di Benjamini-Hochberg,
  nessun budget di p di ricerca. I 100 p stanno nel registro come righe marcate «controllo descrittivo, fuori dall'N
  cumulato» (piano §10): la colonna `p_value` è vuota e non entrano nell'N cumulato della sezione 6.5 (J.6).
- **La nota di metodo dell'autore dell'8/12/2026, ore 22:02** (tre esiti — sopra il caso, non distinguibile data la potenza, sotto il
  caso —, intervallo d'incertezza, scommesse indipendenti, prova di vicinato) **è arrivata dopo il piano, la corsa e il verdetto. NON è applicata a questi
  controlli**: applicarla vorrebbe dire cambiare la lettura dopo aver visto i risultati. È nella lista delle decisioni
  dell'autore.

## J.2 Che cosa si è confrontato

| nullo | che cosa conserva | che cosa cambia | domanda |
|---|---|---|---|
| F, portafogli fissi casuali (999 estrazioni; S1) | universo, costi, date di ribilancio mensile, livello di volatilità | i pesi, che sono fissi | il confronto coi pesi fissi dipendeva da quali pesi fissi? |
| C, strategie casuali (999 estrazioni) | S1 e LA: date di decisione, costi e un giro obiettivo per decisione (raggiunto in LA, non in S1, dove il rapporto mediano cade fuori banda, J.4); S1.03: anche il numero di posizioni | il livello scelto a ogni decisione | la regola gestisce meglio di cambi casuali della stessa ampiezza? |
| E0, lati casuali (3 999 estrazioni) | i periodi delle previsioni salvate, il numero di periodi corti e di cambi di lato, i costi | quali periodi sono corti | le previsioni mettono i periodi corti meglio del caso? |

Statistiche: Sharpe netto (in eccesso sulla cassa per S1) e drawdown massimo per S1; Sharpe netto per il long per asset (LA);
netto medio per periodo per E0. Il percentile è `100·(#{y<x}+0,5·#{y=x})/n`, il p `(1+#{y>x}+0,5·#{y=x})/(n+1)`, la
correzione è Holm dentro la campagna (S1 m = 8, LA m = 2, E0 m = 90). Il numero di estrazioni mantiene raggiungibile il rango 1
di Holm (`n + 1 > 40·m`).

- **S1.** S1.17: 60/40 SPY/IEF con esposizione `min(1,5; 8 %/σ del mese precedente)`; S1.03: pesi 1/σ su 8 ETF a volatilità di
  portafoglio 12 %, tetto 1,0; entrambi ribilanciati ogni mese. Le statistiche coprono **dal 2007-02-01 al 2019-12-31**, 155
  decisioni: la finestra d'esplorazione dello studio originale (la conferma è «solo carta in avanti»). Le righe si leggono
  dal 2006-02-06, solo come riscaldamento.
- **LA (long per asset), ES e GC.** La regola del certificato (`e = min(1,5; 0,10/σ60)`, decisione mensile, ritardo di due
  barre). Il tratto è **2010-06 → 2025-08** (righe lette fino al 2025-09-26, statistiche sui mesi interi fino al 2025-08-31,
  180 decisioni per ES e per GC). È tagliato prima del periodo di conferma dei future (dal 28/09/2025) per prudenza; la
  finestra certificata arriva al 2026-05-29.
- **E0.** Le 90 celle del confronto originale (btc, eth, MGC × 1 giorno, 3 giorni, 1 settimana × dieci combinazioni di fonte e
  bersaglio di previsioni già salvate); si leggono solo le previsioni salvate, non si addestra niente. Sei celle sull'oro
  leggono previsioni T1 e sono una stima, non una misura, già nel rapporto pubblicato. L'ultimo esito è del 2025-09-27.

Canarini della corsa completa, verificati prima di scrivere le uscite: una strategia con l'informazione dal futuro finisce al
100° percentile (S1: nel nullo F e in C; LA: in C; E0: in tutte le 90 celle); una strategia casuale finisce in media dentro
la banda dichiarata (44-56 per S1 e LA; 48-52 per ciascun asset di E0); parità degli adattatori coi numeri originali (scarti
del validator: S1.17 al bit, S1.03 entro 1,7e-15; LA contro `prod.long_asset.backtest.simulate` sugli stessi dati troncati
entro 7e-18; E0 90 celle su 90 dopo l'arrotondamento a 3 decimali; gli scarti dell'executor sono 0,0). Le prove precedenti su
una frazione delle estrazioni, prima della nota degli sha del codice, sono dichiarate in J.5 punto 7.

## J.3 Dove cade ogni strategia

Percentile nel nullo; p; p corretto con Holm nella famiglia della campagna.

| campagna | nullo | statistica | percentile | p | p Holm | lettura |
|---|---|---|---|---|---|---|
| S1.17 | F portafogli fissi (pari vol) | Sharpe | 71,67 | 0,284 | 0,852 | non distinguibile dal caso |
| S1.17 | F | drawdown | 78,98 | 0,211 | 0,844 | non distinguibile dal caso |
| S1.17 | C strategie casuali | Sharpe | 93,09 | 0,070 | 0,420 | nullo non pari nel giro (ρ mediano 0,848 < 0,9): la riga non si legge |
| S1.17 | C | drawdown | 96,80 | 0,033 | 0,231 | idem: nullo non pari nel giro |
| S1.03 | F | Sharpe | 89,89 | 0,102 | 0,510 | non distinguibile dal caso |
| S1.03 | F | drawdown | 55,36 | 0,447 | 0,852 | non distinguibile dal caso |
| S1.03 | C | Sharpe | 100,00 | 0,001 | 0,008 | passa Holm, ma nullo non pari nel giro (ρ mediano 0,891 < 0,9): per il §3.4 sigillato **non** è «meglio del caso»; la riga non si legge |
| S1.03 | C | drawdown | 59,66 | 0,404 | 0,852 | idem: nullo non pari nel giro |
| LA-ES | C esposizione casuale, stesso giro (ρ 0,995, in banda) | Sharpe | 33,93 | 0,661 | 0,672 | non distinguibile dal caso |
| LA-ES | F esposizione costante (degenere, fuori famiglia) | Sharpe | 0,00 | | | descrittivo: equivale al confronto con l'esposizione 1, non decide |
| LA-GC | C (ρ 1,021, in banda) | Sharpe | 66,47 | 0,336 | 0,672 | non distinguibile dal caso |
| LA-GC | F esposizione costante (degenere, fuori famiglia) | Sharpe | 100,00 | | | descrittivo, non decide |
| E0 | lati casuali, 90 celle (n = 3 999) | netto medio per periodo | da 0,55 a 99,80 (mediana 45,5) | min 0,00225 (cella 35) | min 0,2025 | 0/90 sopra il caso: tutte non distinguibili dal caso |
| E0 | massimo standardizzato sulle 90 celle (fuori famiglia) | max z | 87,05 | 0,130 (descr.) | | descrittivo, non decide |
| E0 | portafogli fissi | | | | | non applicabile su un asset (piano §5): sempre-long e sempre-corto sono in `results.json` |

Valori delle strategie sul tratto (Sharpe netto in eccesso sulla cassa per S1, Sharpe netto per LA): S1.17 0,818511 e
drawdown massimo −0,17447; S1.03 0,666034 e −0,200075; LA-ES 0,676856; LA-GC 0,381922.

Banda del giro (§3.4 sigillato: rapporto mediano fra il giro del nullo e quello della strategia dentro [0,9; 1,1]):

| nullo | ρ mediano | q05 | q95 | in banda |
|---|---|---|---|---|
| S1.17 C | 0,8478 | 0,7511 | 0,9543 | no |
| S1.03 C | 0,8908 | 0,8274 | 0,9632 | no |
| LA ES C | 0,9948 | 0,9620 | 1,0273 | sì |
| LA GC C | 1,0208 | 0,9790 | 1,0616 | sì |

## J.4 Letture

- **S1.** Contro i portafogli fissi il confronto pubblicato con un solo riferimento non distingue né S1.17 né S1.03 da quel
  nullo (percentili da 55,36 a 89,89, ogni p di Holm sopra 0,5). In particolare la differenza di Sharpe di S1.03 contro i suoi
  stessi ETF a pesi fissi, pubblicata come significativa (+0,21, intervallo [+0,02; +0,43], `eight_strategies.md`), cade
  all'89,89° percentile del nullo F (p 0,102, Holm 0,510): il riferimento singolo sta vicino alla mediana di quel nullo, e il
  «significativo» pubblicato non si trasferisce alla distribuzione. I numeri pubblicati non cambiano. **Il nullo a strategie
  casuali non si legge per S1**: il giro mediano delle estrazioni sta fuori dalla banda [0,9; 1,1] (0,848 e 0,891), quindi le
  estrazioni non hanno lo stesso giro della strategia; come il piano (§7) chiede per queste righe, si legge solo il
  rapporto di giro. La lettura dello studio su S1 resta: «un modo ordinato di stare investiti, non un vantaggio sul mercato».
- **Long per asset.** Sul tratto 2010-06 → 2025-08 il dimensionamento non si distingue da un dimensionamento casuale della
  stessa ampiezza (percentili 33,93 per ES e 66,47 per GC, p di Holm 0,672 per entrambi). Il criterio certificato, che
  riguarda la finestra intera e non il timing, non cambia; la lettura della sezione 8.3 resta: esposizione al mercato con
  dimensionamento, non un vantaggio sul mercato. **Il tratto si ferma prima del periodo di conferma, e la parità con le 140
  foglie del certificato non è verificata**: il certificato contiene solo aggregati della finestra intera e rifarlo
  leggerebbe oltre il taglio. Si verifica la parità col simulatore di produzione sugli stessi dati troncati.
- **E0.** In nessuna delle 90 celle le previsioni salvate mettono i periodi corti meglio del caso (p di Holm minimo 0,2025,
  cella 35). È coerente col verdetto pubblicato, che è un'altra domanda: un percentile alto non avrebbe detto che il long/short
  batte il sempre-long (non lo batte in nessuna cella), ed E0 non aveva né un piano proprio né un verdetto del `validator`;
  questo controllo non ne fa un test.
- **«Sotto il caso» non è una lettura disponibile.** La regola sigillata è a una coda («meglio del caso»), e il piano impone di
  scrivere ogni altro esito come «non distinguibile dal caso con questo nullo». I percentili bassi (per esempio la cella 28 di
  E0, 0,55) sono descrittivi e non si riportano come un risultato. La nota dell'8/12 ore 22:02 permetterebbe un terzo esito;
  non è stata applicata (J.1).
- Una strategia con P&L positivo che non batte il proprio nullo è una «strategia profittevole», mai un «edge dimostrato».

## J.5 Limiti e correzioni

1. **S1 · strategie casuali.** Il nullo non è pari nel giro (J.3, J.4); le righe si mostrano, non si leggono.
2. **LA · tratto.** 2010-06 → 2025-08, tagliato prima del periodo di conferma. Dice qualcosa sul certificato solo per quel
   tratto. Estenderlo al 2026-05-29 è una domanda lasciata all'autore.
3. **Due eccezioni sui costi.** Tutti i costi vengono da `COSTI_IBKR.json` (sha256
   `31e1fc0fe6bdcdfff176e8dd733136c9b9ca41058d30e525ee6adcf77a4b2167`), letto con `costi_ibkr.py` (sha256
   `8b5c0f7892777ac2c996c90f14f943fa6bbb3b90a4d4999a97a1e394107b979d`), con due eccezioni, entrambe voci dello studio
   chiuso, importate e identiche nella strategia e in ogni percorso nullo, solo perché la parità con lo studio chiuso regga:
   la SEC fee di S1 (`otto_s1.SEC_FEE` = 2,06e-05) e il finanziamento della leva di S1.17 (T-bill + 1,5 %), per cui
   `COSTI_IBKR.json` non ha una voce. La prima era dichiarata prima della corsa; la seconda l'ha trovata la revisione critica
   del 9/12 (errata 91). La commissione degli ETF è `ETF_US_IBKR_PRO_FIXED` (0,005 USD per azione, minimo 1 USD, massimo 1 %
   del valore). Il controllo dei costi (`controllo_costi.py`) è stato rieseguito dal validator: uscita 0 su quattro cartelle,
   che appartengono a due repository git (il controllo su `controlli_nullo` è stato fatto prima che il validator rinominasse
   un accumulatore nel proprio codice di ricalcolo, punto 9; dopo la rinomina passa di nuovo, verificato il 9/12).
4. **Nota del `validator` sul punto 5 del piano (quota di mesi positivi di LA).** Il piano diceva che il canarino col futuro
   non poteva superare la quota di mesi positivi, per cui la statistica «non può risultare meglio del caso». Non è così: il
   canarino sta al 100° percentile (i periodi attivi non coincidono coi mesi di calendario). La statistica resta fuori
   famiglia e non decide; l'affermazione del piano si corregge qui. Descrittivo: sul tratto tagliato la quota è 67,21 % per
   ES (percentile 71,07 nel nullo C) e 49,18 % per GC (percentile 11,61), sotto il 50: 90 mesi positivi su 183 (tre dei 183, nel
   2010, sono senza posizione); sui 180 mesi con posizione fa esattamente 50,0 %. Il criterio certificato riguarda la finestra
   intera (dove l'oro sta esattamente al 50,0 %, sezione 8.3) e non cambia.
5. **Sensibilità del nullo C (nota N6 del validator).** Un primo generatore del validator a segno simmetrico, non fedele
   all'algoritmo dichiarato, dava LA-ES 48,5 invece di 33,9 e S1.17 C drawdown 89,7 invece di 96,8; la sua prima
   rigenerazione era fuori tolleranza (LA-ES +14,6 contro 6,0; S1.17 C drawdown −7,1 contro 2,2). Il generatore scritto
   dall'algoritmo dichiarato concorda entro tolleranza (−3,7 e +0,5), ma per LA-ES un test di Kolmogorov-Smirnov fra le
   distribuzioni dello Sharpe dei due generatori dà p 0,0083. Il percentile di LA-ES dipende dalla dinamica del nullo
   casuale, ma in entrambe le versioni l'etichetta è «non distinguibile dal caso».
6. **E0 · cella 3 rigenerata** coi semi del validator: scarto di 3,68 punti contro una tolleranza di 3,14, rumore di
   campionamento fra due estrazioni indipendenti (la riproduzione esatta coi semi del piano dà 90/90 identici al bit);
   l'etichetta della cella è la stessa.
7. **Prove prima del sigillo del codice (errata 91).** Prima della nota degli sha del codice (09:19:43 UTC) l'executor ha
   girato quattro prove su una frazione delle estrazioni (n 99/49) coi semi sigillati, nella sua cartella temporanea. Due
   hanno un canarino «fallito» (prova 2: 50 estrazioni di canarino; prova 4: 20), rumore di n piccolo; **la prova 4 ha
   prodotto numeri completi alle 09:14 UTC, prima della nota**. Nessuna è nel log di esecuzione. Il codice sigillato le
   riproduce al bit (prova 2: canarini, parità e `BLOCKED.md` identici; prova 4: grezzi, canarini, parità e `results.json`
   senza i tempi), quindi non risulta nessuna scelta presa dopo averle viste; resta che numeri veri esistevano prima del
   sigillo del codice.
8. Il luogo di codice e uscite differisce da quello del piano (worktree `controlli_nullo`, non la cartella di
   `pipeline_pulita`); lo scopo del piano (codice fuori da questo repository, in un repository che passa il controllo dei
   costi) è rispettato.
9. **Falso positivo del controllo dei costi nel codice di ricalcolo del validator.** Il validator ha rinominato l'accumulatore
   `costi` in `tot_spesa` in `validator/recompute.py` (regola del 19/11: si cambia il codice, l'elenco delle eccezioni no),
   sha256 del file da `a5215e41…` a `e1da91a5…`. I tre file ricalcolati restano identici al byte (sha256 `bb34f0b7…`,
   `61a6699a…`, `4b320bd2…`) e `recompute_log.txt` è la nuova esecuzione (commit `a52a0e3f`; lo stesso commit corregge la
   mediana di E0 nel verdetto, da 45,8 a 45,5). Errata 91, punto 7.

## J.6 Ordine degli eventi, registro ed errata

- **Ordine degli eventi (UTC, 8/12/2026).** Sigillo 08:51:19; quattro prove su una frazione delle estrazioni (la quarta con
  numeri completi alle 09:14, J.5 punto 7); nota degli sha del codice e codice (commit `0d01733b`) 09:19:43; primo avvio
  09:19:51, fermato dal controllo dei costi K4 alle 09:19:55 prima di leggere qualunque dato; rinomina di un accumulatore
  (`costi` in `tot_spesa`, falso positivo dello scanner dei costi; cinque righe, stessa logica, provata al bit) e nota nuova
  (commit `7ec5430d`) 09:20:44; l'unica corsa completa `cn-2.2.1` 09:20:49 → 09:28:46. Uscite nel commit `dcefc3a9`;
  verdetto in `9de81c2f`.
- **Verdetto sulla procedura: CONFIRMED** (la procedura del controllo descrittivo, non un'ipotesi di ricerca;
  `mancante_per_CONFIRMED` vuoto). Executor: Sonnet 5.5, effort medium; validator: Opus 5.5. Il consumo della corsa non è
  stato misurato (il piano lo chiede). La certificazione resta dell'autore.
- **Registro.** I 100 p sono scritti nel registro privato come 100 righe, campagne «Controlli nullo 2.2.1 · S1», «· long per
  asset» ed «· E0» (S1 8, LA 2, E0 90), variante «controllo descrittivo, fuori dall'N cumulato», `p_value` vuoto (percentile,
  p e p di Holm stanno in `metrica`): non entrano nell'N cumulato della sezione 6.5 né nei conteggi dell'appendice E. La
  copia pubblica è il file a parte `ledger/ledger_null_controls_2026-12.csv` (sha256
  `20b83bfcc8b4b014321beddcce4e9b096c9742fab6389f5edc608e3ad0106efc`), con la stessa testata e la stessa redazione di
  `ledger/ledger.csv` (i valori osservati di E0, che sono netti in bps, sono tolti); `ledger/ledger.csv` e
  `ledger/ledger_hf_extension_2026-12.csv` non cambiano. La mappa di copertura non cambia (112 linee).
- **Errata.** Voce 91 (`errata/ERRATA.it.md`): le prove prima del sigillo, le 100 righe del registro (punto 2), le due
  eccezioni sui costi, la mediana di E0 (punto 6, 45,5), la rinomina nel codice di ricalcolo del validator e le correzioni al
  piano. Nessun numero pubblicato cambia. `paper/paper.md` non è toccato e `paper/number_check.py` non copre questa
  appendice, i cui numeri si controllano a mano contro le fonti qui sopra.
