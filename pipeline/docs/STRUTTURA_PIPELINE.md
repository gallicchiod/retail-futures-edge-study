# Struttura della pipeline nuova (goal_train)

> Documento interno originale (in italiano), copiato com'era il 2026-11-14 salvo un percorso personale tolto; la
> descrizione in inglese e i percorsi di questo repository sono in `pipeline/README.md`.
>
> Aggiornato il 2026-11-14 (Stadi 3, 4 e 5 integrati, goal_train fino a 5v; il 13/11 linea intraday chiusa, Stadi 6-10 chiusi senza
> esecuzione: `docs/RAPPORTO_FINALE_GOAL_TRAIN_20261113.md`). Prima parte: com'è oggi, letta dal codice, **dopo lo spostamento** nella
> struttura a stadi. Seconda parte: la struttura approvata il 25/10 da Dennis, a stadi numerati come nel piano, con
> quattro aggiunte.
> La verifica che gli step girino da zero e si riproducano è lo Stadio 0 del piano (`PIANO_PROGETTO.md`, nell'archivio privato).

## In breve

- **goal_train esiste dal 26/10 (passo 0.5)**: `-m pipeline goal-train --asset GC [ES NQ] --da 2017-01-01 --a 2025-09-26
  [--fino-a 1.2|1.3|2|2v|1.4|1.4v|3|3v|4|4v|5|5v] [--livello rapido|completo|esteso] [--repliche N] [--prova]` chiama gli stadi in ordine di dipendenza
  (1.2 → 1.3 → 2 → 2v → 1.4 → 1.4v → **3 → 3v dal 02/11/2026** → **4 → 4v dal 06/11/2026** → **5 → 5v dal 10/11/2026**; lo stadio 1.4, l'ex step 3, legge le uscite dello stadio 2), passa a ognuno l'etichetta (commit a 7 cifre o «prova»)
  dell'uscita prima e **salta lo stadio se il suo manifest di stadio (`stadio_<id>.json`: impronta degli ingressi,
  impronta del codice, parametri, commit) dice che nulla è cambiato**. I tre comandi di prima (`dati`, `input`, `prep`)
  e le loro verifiche restano, con lo stesso nome.
- Gli step 1-3 coprono gli stadi 1 e 2 del piano, più una preparazione di prezzi e costi. **Le etichette sono lo stadio 3 integrato dal 02/11/2026**
  (`pipeline/s03_etichette/`, le funzioni congelate della ricerca sono nel pacchetto core `pipeline/s03_etichette/congelato/`); il modello del quando
  (stadio 4, C1) è integrato in `pipeline/s04_quando/` e attivo dal 06/11/2026 (`STADIO_4_ATTIVO=True`, sezione sotto); lo stadio 5 (quanto e verso) è
  integrato dal 10/11/2026 (sezione sotto); gli stadi 6-10 non esistono e sono chiusi senza esecuzione (Dennis 13/11).
- **Livelli** (`config/layers.json`, misurati da `tests/test_layer_boundaries.py`): `pipeline` e tutti i suoi stadi, `s03_etichette` e `s03_etichette/congelato` compresi, sono
  `core` (importano solo `core`); `research` importa `core`. Il codice di ricerca importa dal pacchetto `congelato`, mai il contrario.
- **Asset.** La pipeline studia i contratti grandi GC (oro), ES (S&P 500) e NQ (Nasdaq), cioè le serie continue
  Databento a 1 minuto, e usa i micro MGC, MES e MNQ per quote e costi (il «contratto negoziato»). Configurati anche
  CL, BTC, NG, ZN e 6E (`pipeline/config/asset/*.json`).
- Lo schema dati oggi è scritto dentro le uscite (`catalogo.json` dello step 2, `interfaccia.json` dello step 3), non in
  un file di schema per stadio.

## Com'è oggi

Comando unico: `python -m pipeline <comando>` (dalla radice del repository)
(`pipeline/__main__.py`). Le corse ufficiali vogliono l'albero git pulito e non sovrascrivono niente. Prima di partire
ogni step controlla le impronte dei file di config e dei costi (`pipeline/sigilli.json`).

| stadio | codice (`pipeline/…`) | che cosa fa | uscita (`storage/pipeline_pulita/<asset>/…`) | verifica |
|---|---|---|---|---|
| 1.1 grezzi | `comune/fonti.py` (resta in comune: spostarla spezzava file) | lettura dei Databento con sha256 | | |
| 1.2 continui | `s01_dati/s1_2_continui.py` (ex `step1_dati.py`), `comune/` (fonti, calendario, scadenze, taglio), `s01_dati/eccezioni.py` | da barre Databento a 1 minuto: griglia dei minuti di sessione, buchi da 1 a 29 minuti riempiti, roll corretti con aggiustamento cumulato, sessioni, quote del micro, seconda fonte di quote ai roll | `1_dati/<finestra>/<commit7>/` · `minuto.parquet`, `buchi.parquet`, `sessioni.parquet`, `manifest.json`, `verifica.json` | 1.3 `s01_dati/s1_3_controlli.py` (ex `verifica1.py`, comando `verifica-dati`): rilancio identico al bit e prova dello spostamento |
| 2 ingressi | `s02_ingressi/step2_input.py`, `s02_ingressi/input/` (`fe.py` 31 colonne, `propri.py` 25, `orologio.py`, `incrociati.py`, `esterni.py` COT e calendari, `catalogo.py`), `s02_ingressi/confronto_def.py` | 93 colonne float32 causali | `2_input/<finestra>/<commit7>/` · `input.parquet`, `catalogo.json` (lo schema), `manifest.json` | `s02_ingressi/verifica2.py` (`verifica-input`): rilancio identico, prova dello spostamento, controllo negativo con una colonna che guarda avanti |
| 1.4 prezzi e costi | `s01_dati/s1_4_prezzi_costi.py` (ex `step3_prep.py`), `s01_dati/prep/`, `s01_dati/misura_volume.py` | prezzi in log aggiustati, ATR, contratto negoziato, quote medie, moltiplicatore, tick, costo e mezzo spread per lato | `3_prep/<finestra>/<commit7>/` · `prep.parquet`, `interfaccia.json`, `controlli.json`, `manifest.json` | `s01_dati/verifica3.py` (`verifica-prep`), sette controlli con un bersaglio piantato |
| goal-train | `goal_train.py` | catena degli stadi con salto dei non cambiati | accanto alle uscite: `stadio_<id>.json` | i test `tests/test_pipeline_goal_train.py` |

Le cartelle di uscita non si rinominano (`1_dati`, `2_input`, `3_prep`). Ordine di dipendenza reale: 1.2 (asset e
mercati incrociati) → 1.3 → 2 → 2v → 1.4 → 1.4v; lo stadio 1.4 legge `input.parquet` e `catalogo.json` dello stadio 2 e
la verifica dello stadio 2. Il V2 non integrato (famiglie T1-T10, motore GBM) è fuori da `pipeline/`:
`research/s03_etichette/bersagli_v2/`, `research/s04_quando/modello_v2/`. Mappa vecchio → nuovo con ogni file:
`research/s00_validazione/passo_05/mappa_vecchio_nuovo.json`.
**Aggiornamento del 02/11/2026:** dei percorsi di questa sezione, i file di `bersagli_v2/` (`famiglie.py`, `dati.py`), di `modello_v2/` (`gbm.py`, `soldi.py`) e di `research/target_sistema/`
(`famiglie.py`, `esiti.py`, `modello.py`, `nb.py`) sono passati in `pipeline/s03_etichette/congelato/` (tabella in `research/s03_etichette/spostamento/SPOSTAMENTO_TABELLA.md`).

Corse presenti: GC, ES e NQ, finestra `2017-01-01_2025-09-26`, step 1-3 (commit `ac53b3e`, `267a9b2`). Test:
`tests/test_pipeline_*.py`.

Codice di ricerca che servirà agli stadi dopo (oggi **non** è uno stadio):

| per lo stadio | dove | che cosa c'è |
|---|---|---|
| 2 ingressi (selezione) | `research/audit_indicatori/`, `docs/pipeline_pulita/audit_indicatori/` | audit di causalità: 87 colonne identiche al bit su 36 tagli; 61 candidate ridotte a 42 rappresentanti |
| 3 etichette | `research/s03_etichette/bersagli_v2/` (famiglie T1-T10, delega V2), `research/target_sistema/` (50 configurazioni, gara GBM, etichette LSTM rifatte in `ls.py`) | la gara delle 168 etichette del 24/10 |
| 3 etichette (zigzag) | `research/direzione/tecniche.py` (`pivot_zigzag`), `tests/test_zigzag_errata44.py` | zigzag corretto (errata 44) |
| 4-5 modelli | `research/s04_quando/modello_v2/` (`gbm.py`, `passi.py` finestre che avanzano, `soldi.py`) | GBM HistGradientBoosting, AUC con bootstrap a blocchi |
| 9 adattività | `research/target_sistema/adattivo/` | campagna del 24-25/10, interrotta da Dennis perché prematura |

## Stadio 3 (etichette): integrato e attivo (02/11/2026)

Codice in `pipeline/s03_etichette/` (livello `core`); le funzioni congelate della ricerca stanno in `pipeline/s03_etichette/congelato/` (livello `core`),
spostate da `research/` con `git mv`, senza file ponte e senza modifiche di logica secondo `research/s03_etichette/EMENDAMENTO_PERCORSO_SPOSTAMENTO.md`
(tabella vecchio → nuovo percorso e sha, confronto AST, diff e prove in `research/s03_etichette/spostamento/`). Decisioni dell'integrazione:
`research/s03_etichette/INTEGRAZIONE_DECISIONI_AUTONOME.md`; registro del goal_train definitivo: `research/s03_etichette/DEFINITIVO_LOG.md`.

| pezzo | file | che cosa fa |
|---|---|---|
| 3.1 parametri | `pipeline/config/s03_etichette.json` (sigillata), `parametri.py` | griglia dichiarata FISSA (rapido 39, completo 81, esteso 205 celle, uguale a SWEEP_PIANO 2.2) e `valore_scelto` per etichetta (un puntatore dentro la griglia; oggi i centri `Q_h30_k075`, `M_h30`, `V_h30_k100`, `RVF_h30`, `TB_u1_H30` solo MGC); parametri di facciata uguali alle costanti congelate |
| 3.2 etichette | `etichette.py`, `dati.py` | le STESSE funzioni congelate (`congelato/famiglie.py` `calcola`, `congelato/b_etichette.py` `calcola_b2`); prezzi da `prep.parquet` (1.4) con la maschera dell'esame |
| 3.3 controllo | `controlli.py`, `schema.py`, `pipeline/schemi/s03_etichette.json` | copertura, regola dei NaN, classi per piega, embargo, nessuna finestra fuori sessione o attraverso un roll (ricalcolo indipendente); errore duro |
| misura | `ingressi.py`, `misura.py` | 68 colonne (dalle 93 dello stadio 2 + zigzag + calendario), Δ = AUC pieno − AUC base solo in r = 0, SHAP sulle celle finali (esteso, controllo) |
| plateau | `plateau.py`, `riferimento.py` | regola di SWEEP_PIANO 7 (`congelato/regola_plateau.py`) con σ da `pipeline/config/s03_sigma_null.json` (sha256 nella config; assente o diverso: errore duro); decisione fra i mercati dopo l'ultimo asset |
| stadio | `stadio.py` | `esegui`, manifest, impronta del codice (la chiusura sta tutta in `pipeline/`), albero pulito |
| 3v | `verifica.py` | rilancio identico di etichette e Δ, prova dello spostamento, controllo negativo (colonna che guarda avanti), schema, confronto al bit con la corsa SWEEP (`plateau.uscita_sweep` = `SWEEP_6642aef`) |

Pacchetto `congelato/` (nessuna logica nuova): `famiglie.py`, `esiti.py`, `modello.py`, `nb.py` (da `research/target_sistema/`), `b_etichette.py`, `b_modello.py`,
`regola_plateau.py` (ex `sw_regola`), `misura_pieghe.py` (ex `r1_modello`), `griglia.py` (ex `sw_griglia`), `shap_pieno.py` (ex `sw_shap`), `barriere.py` e `barriere_dati.py`
(ex `bersagli_v2/famiglie.py` e `dati.py`), `gbm.py` e `soldi.py` (da `research/s04_quando/modello_v2/`) e le estrazioni `zigzag.py`, `catalogo_b2.py`, `ingressi_misura.py`,
`costanti.py` (nodi copiati byte per byte da `tecniche.py`, `b_comune.py`, `r1_comune.py`, `sw_comune.py`, che li importano indietro). Gli sha di questi file sono quelli della tabella dello spostamento
e li controlla un test (`test_gli_sha_del_pacchetto_congelato_...`).

Uscita: `<radice_uscite>/<asset>/s03_etichette/<finestra>/<commit7|prova>/` con `etichette/<cella>.parquet`, `controlli.json`,
`misura.json`, `plateau.json`, `finali.json`, `shap.json` (solo esteso), `manifest.json`. **goal_train** ha le righe `3` e `3v`
in `STADI`/`ORDINE`, importa lo stadio in modo diretto (niente `importlib`), il parametro `--livello` (in goal_train va l'esteso; rapido e completo solo con `--prova`) e il passo
«dopo l'ultimo asset» (`stadio.controlla_decisione`: serve l'uscita dei tre mercati; un lancio con un asset solo termina con codice 1 a questo passo, dopo aver completato gli stadi).
`STADIO_3_ATTIVO = True`: la catena predefinita arriva fino a 3v. **Prima corsa definitiva (02/11/2026, commit `6948a23`):** GC, ES, NQ, esteso, 205 celle uguali al bit alla corsa
SWEEP, decisione `MANTIENI` per tutte le etichette, secondo lancio che salta tutti gli stadi. Dal 10/11 le uscite definitive di tutti gli stadi sono quelle rigenerate con lo Stadio 5 al commit `bc63fc2` (`53c721c`, del 06/11, e `6948a23` non sono più definitive sotto la guardia `pipeline/comune/definitivi.py`).

## Stadio 4 (modello del quando, C1): integrato e attivo (06/11/2026)

**Stato.** Chiuso il 06/11: merge `d8573189`, `STADIO_4_ATTIVO = True` (`53c721ca`), config `s04_quando.json` sigillata (sha `97234569…`, ERRATA 56-57), emendamento di percorso
`research/s04_quando/EMENDAMENTO_PERCORSO_S04.md` (`ae0bf944`). Rigenerazione definitiva da zero su GC, ES, NQ (3 h 46 min, 4v passato, stadi 1-3 e C1 al bit, secondo lancio saltato in 16 s:
`research/s04_quando/spostamento/DEFINITIVO_LOG.md`); validator CONFIRMED (`research/s04_quando/DEFINITIVO_validator/VERDICT.md`). Uscite definitive in
`storage/pipeline_pulita/<GC|ES|NQ>/s04_quando/2017-01-01_2025-09-26/53c721c/` (**superate il 10/11**: oggi le definitive sono a `bc63fc2`, vedi lo Stadio 5): gli stadi a valle leggono solo le definitive, non la cartella B3 della ricerca.

Decisione di Dennis del 05/11/2026: il quando è **C1**, il GBM di sola volatilità (59 colonne: 26 della base di R3, `atr60_pct`, 32 nuove), con la griglia di 16 celle scelta
sulla validazione interna di ogni piega (deroga allo sweep esteso per il solo Stadio 4; l'esteso a 86 celle resta un parametro). Codice in `pipeline/s04_quando/` (livello `core`); le funzioni pure
della ricerca B3 sono state **estratte** da `research/s04_quando/` in `pipeline/s04_quando/congelato/` senza modifiche di logica (tabella, sha e confronto AST in
`research/s04_quando/spostamento/`; proposta di emendamento di percorso in `research/s04_quando/INTEGRAZIONE_S04_PROPOSTA.md`; scelte in `research/s04_quando/INTEGRAZIONE_DECISIONI_AUTONOME.md`).

| pezzo | file | che cosa fa |
|---|---|---|
| 4.1 parametri | `pipeline/config/s04_quando.json` (sigillata), `parametri.py` | livelli (rapido 1, completo 16, esteso 86 celle; predefinito completo), pieghe, blocchi, calibrazione, repliche, verifica; ogni valore ripetuto dalle costanti congelate è controllato; il target (Q_h30_k075, M_h30) è il valore scelto della config sigillata dello Stadio 3 |
| 4.2 ingressi | `dati.py` | `minuto.parquet`/`sessioni.parquet` (1.2, asset e due partner), `prep.parquet` (1.4), `input.parquet` (2, le 23 colonne di R3), etichette dello Stadio 3; maschera dell'esame in lettura; le 59 colonne con `congelato/colonne_base.py` |
| 4.3 calcolo | `calcolo.py` | una piega: cella scelta sulla validazione interna, modello finale, previsioni fuori piega su 5 blocchi di sessioni, calibrazione isotonica/Platt, soglie q80/q90, SHAP di controllo, misure di prova |
| 4.4 uscite | `uscite.py`, `schema.py`, `pipeline/schemi/s04_quando.json` | `uscite/F<anno>/C1.parquet` (schema 3.8 di B3_PIANO) + `soglie`, `calibratori`, `selezione`, `shap_top`; `misure.json`; `caso.json` solo con `--repliche` |
| 4.5 caso | `caso.py` | con `--repliche`: scala dell'AUC di C1 con permutazione di sessioni intere (199 repliche, calendario del solo mercato) |
| stadio | `stadio.py` | `esegui`, manifest (impronte, codice, blocchi, versioni di scikit-learn e shap), albero pulito, controllo costi, guardia sul contenuto dell'uscita dello Stadio 3 |
| 4v | `verifica.py` | schema e manifest, rilancio identico, prova dello spostamento con tagli sui minuti, controllo negativo (colonna che guarda avanti, nelle colonne e nel modello), confronto al bit con la corsa B3 (livello completo) |

`goal_train`: righe `4` e `4v` in `STADI`, `STADIO_4_ATTIVO = True` (acceso il 06/11 dopo revisore, emendamento sigillato e merge). Livello: `--livello` assente = il predefinito di ogni stadio (stadio 3 esteso, stadio 4
completo); `--livello esteso` porta anche lo stadio 4 a 86 celle; `--repliche` aggiunge il confronto col caso dello stadio 4 (null a permutazione di sessioni intere, 199 repliche, calendario del solo mercato; non i.i.d.: variante del null secondario di B3, mai girata su dati veri). A valle si usa solo il predefinito definitivo. **Guardia sugli ingressi definitivi** (`pipeline/comune/definitivi.py`): nelle uscite ufficiali, prima di
partire, gli stadi 3 e 4 controllano nel manifest dei loro ingressi che siano di goal_train ufficiale (non `--prova`), al livello previsto, con la verifica passata, con codice e config sigillati attuali e con un commit antenato
dell'attuale; altrimenti `IngressoNonDefinitivo`.

## Stadio 5 (quanto e verso: d2 su V, quanto M59): integrato e attivo (10/11/2026)

**Stato.** Chiuso il 10/11. Merge `10a3e262` (ramo `research/s05_integrazione_20261108`), `STADIO_5_ATTIVO = True` (`b8a4a3fe`), config `pipeline/config/s05_quanto_verso.json` sigillata (sha `50a17363…`, ERRATA 59),
schema `pipeline/schemi/s05_quanto_verso.json`. Decisione di Dennis del 07/11: verso V_h30_k100 su MNQ e MGC (nessun verso su MES), architettura d2 (tre classi); il quanto è il modello M59 (59 colonne di volatilità, quantili 0,10/0,50/0,90) sui tre mercati.
Codice in `pipeline/s05_quanto_verso/` (livello `core`, come `congelato/`): `stadio.py`, `dati.py`, `parametri.py`, `calcolo.py`, `uscite.py`, `schema.py`, `verifica.py` (5v).
Revisore pre-integrazione CONFORME a condizioni D1-D9 (`research/s05_quanto_verso/REVISIONI_REVISORE.md`).

- **Uscite** (per asset): `storage/pipeline_pulita/<GC|ES|NQ>/s05_quanto_verso/2017-01-01_2025-09-26/bc63fc2/`, con `uscite/F<anno>/` (`V_d2.parquet`, `V_base.parquet`, `quanto.parquet`, `soglie_s.json`, `calibratori.json`, `selezione.json`, `shap_top.json`), `verso.json`, `misure.json`, `manifest.json`. Su ES niente verso (`presente = false`).
- **Livelli.** Il livello dello Stadio 5 è l'esteso (86 celle; lo sweep ha dato PARI col completo in 5 modelli su 5). La catena ufficiale con lo Stadio 5 rifiuta subito (`ConfigError`) un livello dello Stadio 4 non predefinito (D2).
- **`--repliche` è un errore duro** nello Stadio 5: nessun piano definisce un null per d2.
- **Un thread davvero**: `pipeline/comune/thread.py` (`un_thread()`) importa `sklearn.ensemble`, applica `threadpool_limits(1)` e controlla con `threadpool_info()` (`UnThreadNonEfficace`); lo usano gli Stadi 3, 4 e 5 (ERRATA 59-60).
- **Guardia**: gli ingressi dello Stadio 5 (etichette dello Stadio 3, uscite dello Stadio 4) devono essere definitivi (goal_train ufficiale, non `--prova`, livello previsto, verifica passata, codice e config sigillati attuali, commit antenato). `pipeline/comune/riferimento.py` (`controlla_riferimento`, `RiferimentoAlterato`): la 5v confronta byte per byte con lo sweep `SWEEP_f920494`, la 4v con B3, dopo aver controllato lo sha di ogni file del riferimento contro il suo manifest.
- **Manifest**: impronte, codice, `libro_costi` (percorso e sha del libro e del lettore, anche nello Stadio 4), versioni delle librerie, albero pulito, controllo costi.
- **Rigenerazione definitiva** (08-10/11, `research/s05_quanto_verso/spostamento/DEFINITIVO_LOG.md`): da zero fino a 5v su GC, ES, NQ; stadi 1-4 agli stessi sha di `53c721c`, stadio 5 al bit con lo sweep; secondo lancio: 72 unità su 72 saltate; validator CONFIRMED (`research/s05_quanto_verso/DEFINITIVO_validator/VERDICT.md`, `97811e9f`). Uscite degli stadi 3, 4, 5 a `bc63fc2`; stadio 1.2 e mercati incrociati a `64d9134`; stadi 2 e 1.4 di GC a `64d9134`, di ES e NQ a `bc63fc2`. **Durante una corsa di goal_train il ramo non riceve commit** (ERRATA 61).

## Struttura approvata il 25/10

Stadi numerati come nel piano, con quattro aggiunte decise il 25/10:

**(a)** La ricerca di ogni stadio va in `research/s<NN>_<nome>/` con la stessa numerazione degli stadi di goal_train.
In `pipeline/` solo ciò che è integrato e approvato.

**(b)** Ogni stadio integrato salva l'uscita con un **manifest** (impronta dei dati in ingresso, commit di goal_train,
parametri) per ripartire senza ricalcolare ciò che non è cambiato.

**(c)** Spostamento con `git mv`, test con risposta nota prima e dopo, numeri identici al bit, senza file ponte.

**(d)** Ciò che non entra negli stadi nuovi va in `research/archivio/` con la data (es. `research/archivio/target_sistema_20261025/`).

**Ordine di integrazione approvato:** Stadio 0 (validazione e verifica al bit), poi Stadio 0.5 (git mv della struttura: fatto il 26/10).

```
research/
  s00_validazione/        # stadio 0: chiuso il 26/10
  s01_dati/               # prove per lo stadio 1: dati grezzi e continui
    risultati_<data>.parquet
    manifesto_<date>.json
  s02_ingressi/           # prove per lo stadio 2: selezione e ingegneria
  s03_etichette/          # prove per lo stadio 3: etichette e loro misure
  …
  archivio/               # codice e risultati superati, con la data
    target_sistema_20261025/
    adattivo_20261025/    # campagna adattiva del 25/10, interrotta

pipeline/
  goal_train.py          # -m pipeline goal-train --asset GC --fino-a 3: chiama gli stadi in ordine,
                         # passa a ognuno il commit dell'uscita prima, si ferma con errore se uno schema non torna
  schemi/                # uno schema per stadio: colonne, tipi, chiavi, regola dei NaN, disponibilità nel tempo
    s01_dati.json  s02_ingressi.json  s03_etichette.json  …
  s01_dati/
    s1_1_grezzi.py       # lettura Databento con sha256 (oggi in comune/fonti.py)
    s1_2_continui.py     # griglia, buchi, roll corretti, quote del micro (oggi step1_dati.py)
    s1_3_controlli.py    # controlli di qualità ed eccezioni (oggi verifica1.py ed eccezioni.py)
    s1_4_prezzi_costi.py # prezzi negoziabili e costi per lato (oggi step3_prep.py)
  s02_ingressi/          # oggi step2_input.py + input/ + verifica2.py
  s03_etichette/         # 3.1 pre-sweep, 3.2 calcolo, 3.3 post-filtro e controllo
  s04_quando/  s05_quanto_verso/  s06_selezione/  s07_entrata_uscita/  s08_sizing/  s09_adattivita/
  s10_giudizio/          # soldi sul sistema intero, una volta sola
                         # s06-s10: mai fatti in pipeline/, chiusi senza esecuzione il 13/11
  comune/                # come oggi: config, calendario, costi, manifest
```

**Stato dopo il passo 0.5 (26/10) e lo Stadio 3 (02/11):** fatti `pipeline/s01_dati/` (1.2, 1.3, 1.4), `pipeline/s02_ingressi/`, `pipeline/s03_etichette/` (con `congelato/`) e
`pipeline/goal_train.py`. Non ancora fatti: `s1_1_grezzi.py` (la lettura dei grezzi resta in `comune/fonti.py`),
`pipeline/schemi/` per gli stadi 1 e 2 (lo schema resta dentro `catalogo.json` e `interfaccia.json`; lo stadio 3 ha il suo in `pipeline/schemi/s03_etichette.json`) ; fatti anche `pipeline/s04_quando/` (06/11) e `pipeline/s05_quanto_verso/` (10/11); gli stadi 6-10 non si fanno (Dennis 13/11).
In `research/s03_etichette/bersagli_v2/` restano `__init__.py` e `controlli.py`, in `research/s04_quando/modello_v2/` `__init__.py` e `passi.py`; il resto del V2 è passato in `pipeline/s03_etichette/congelato/`.

Scelte da confermare:

1. **La preparazione dei prezzi e dei costi (oggi step 3) diventa il sotto-stadio 1.4** dei dati, perché non contiene
   etichette: così lo stadio 3 resta quello delle etichette, come nel piano.
2. **Le cartelle di uscita non si rinominano** (`1_dati`, `2_input`, `3_prep`): i manifest e i sigilli già fatti le
   citano. goal_train tiene una tabella da stadio a cartella. Le uscite nuove useranno i nomi nuovi
   (`s03_etichette/…`).
3. **Lo spostamento si fa in un solo commit** con `git mv`, e dopo devono passare tutti i test `tests/test_pipeline_*`
   e riprodursi al bit le uscite già fatte. Il codice di ricerca (`research/…`) non si sposta: diventa stadio solo
   quello scelto nella fase C e integrato nella fase D.

Confronto con la vecchia pipeline LSTM (`gold_prediction/scripts/run_full_pipeline.py`, 16 stadi con `--from-step N`):
si tengono il comando unico, la ripresa da uno stadio, l'idempotenza e l'errore duro. Non si tengono le cose che hanno
fatto nascere la regola sulla causalità: un prezzo d'ingresso scelto col senno di poi e un punto fisso preso per prova
di causalità.
