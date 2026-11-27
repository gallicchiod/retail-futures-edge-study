# Cost check and phase 1 / Controllo costi e fase 1

Version 2.1.0, 27/11/2026. Erratum 89 (`errata/ERRATA.md`, `errata/ERRATA.it.md`).

## English summary

The repository's cost check (`controllo_costi.py`, rule "costs only from the official file") reports **52 rows, all
in `phase1_lstm/`**. They are the costs of the first system of the study (an LSTM chain, 2026), written by hand in the
code before the official cost file existed (09/10/2026). The code is closed, switched off and kept as it was, byte for
byte, so that its numbers can be reproduced and audited; changing a cost in it would change the historical numbers it
produced. The admitted-history list of the check is not touched, by a standing rule. No number of phase 2, of the
ledger or of the conclusions reads these files. The numbers that depend on the phase 1 cost model are the withdrawn
totals of the chain (report section 9: +24.06 %, −13.16 %, −21.84 %, −14.22 % [N100], +0.01148 % [N104], +34.4 % to
+88.8 % [N107]); the recomputation with official costs is [N102]. Nothing changes. Table below (Italian, same rows).

## Perché restano

- `phase1_lstm/` è il codice chiuso della fase 1, spento (`phase1_lstm/README.md`) e conservato **com'era** per la
  riproducibilità: i suoi costi cablati sono parte di ciò che ha prodotto i numeri storici.
- La regola dei costi vieta costi scritti a mano in codice nuovo; qui non c'è codice nuovo, c'è codice storico.
- L'elenco delle occorrenze storiche ammesse del controllo (`storico_ammesso.json`, repo privato di ricerca) non si tocca
  mai, per regola permanente; la strada scelta è questa nota nell'errata (voce 89).
- Nessun calcolo della fase 2 né della chiusura totale usa questi file; il controllo passa sul repo di lavoro.

## Quali numeri dipendono

Nessun numero della fase 2 (`pipeline/`, `scripts/`, registro pubblico `ledger/`, conclusioni) legge questi file: `grep -rl "phase1_lstm\|from algorithm\|import algorithm" pipeline scripts` non dà nessun file (solo `pyproject.toml` nomina la cartella). Dipendono invece dal modello di costo della fase 1, e per questo restano storici e **non cambiano**: i totali della catena LSTM nel rapporto, sezione 9 (+24,06 %; −13,16 %; −21,84 %; −14,22 % [N100]; margine netto +0,01148 % [N104]; guadagni interni da +34,4 % a +88,8 % [N107]), prodotti coi costi della fase 1 prima dei costi ufficiali del 09/10/2026. Il rapporto dà già il ricalcolo coi costi ufficiali ([N102]: +19,27 % e −19,0 %). Sono numeri di un sistema ritirato, presentati come tali.

## Le 52 righe

Classi: **S** costo storico cablato: 33; **Z** default zero (costo spento): 8; **D** documentazione, esempio o messaggio: 8; **F** formula, nessun costo cablato (falso positivo): 3.

| file:riga | classe | che cosa è |
|---|---|---|
| `phase1_lstm/algorithm/costs/cost_book.py:11` | D | docstring che racconta i costi di prima del 29/07/2026 |
| `phase1_lstm/algorithm/costs/cost_book.py:13` | D | docstring che racconta i costi di prima del 29/07/2026 |
| `phase1_lstm/algorithm/costs/cost_book.py:152` | F | formula: commissione del cost book / (prezzo x moltiplicatore); nessun costo cablato |
| `phase1_lstm/algorithm/engine/__init__.py:17` | D | esempio d'uso nella docstring |
| `phase1_lstm/algorithm/engine/dual_engine_config.py:76` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/dual_engine_config.py:225` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/execution_adapter.py:115` | Z | default 0: costo spento, lo imposta il chiamante |
| `phase1_lstm/algorithm/engine/execution_adapter.py:116` | Z | default 0: costo spento, lo imposta il chiamante |
| `phase1_lstm/algorithm/engine/execution_adapter.py:191` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/execution_adapter.py:192` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/execution_adapter.py:309` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/execution_adapter.py:310` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/trading_engine.py:63` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/trading_engine.py:64` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/trading_engine.py:81` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/trading_engine.py:82` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/trading_engine.py:155` | D | esempio d'uso nella docstring |
| `phase1_lstm/algorithm/engine/trading_engine.py:488` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/trading_engine.py:489` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/trading_engine.py:643` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/engine/trading_engine.py:644` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/execution/cost_model.py:9` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/execution/cost_model.py:10` | S | costo storico cablato della fase 1 |
| `phase1_lstm/algorithm/execution/cost_model.py:252` | S | costo storico cablato della fase 1 |
| `phase1_lstm/algorithm/execution/cost_model.py:273` | F | formula: prezzo medio x parametro cost_pct passato dal chiamante; nessun numero cablato in questa riga |
| `phase1_lstm/algorithm/execution/entry_engine_v2.py:651` | S | guardia che impone il costo di produzione storico 0,0264 % (messaggio di errore alla riga 654/657) |
| `phase1_lstm/algorithm/execution/entry_engine_v2.py:654` | D | messaggio di errore della guardia di riga 651 |
| `phase1_lstm/algorithm/execution/entry_engine_v2.py:657` | D | messaggio di errore della guardia di riga 651 |
| `phase1_lstm/algorithm/lstm/edge_analyzer.py:413` | S | costo per operazione di default 0,03 % negli strumenti di analisi della catena |
| `phase1_lstm/algorithm/lstm/scorecard.py:122` | S | costo per operazione di default 0,03 % negli strumenti di analisi della catena |
| `phase1_lstm/algorithm/policy/position_manager.py:670` | Z | default 0: costo spento, lo imposta il chiamante |
| `phase1_lstm/algorithm/policy/position_manager.py:671` | Z | default 0: costo spento, lo imposta il chiamante |
| `phase1_lstm/algorithm/policy/unified_policy.py:676` | Z | default 0: costo spento, lo imposta il chiamante |
| `phase1_lstm/algorithm/policy/unified_policy.py:677` | Z | default 0: costo spento, lo imposta il chiamante |
| `phase1_lstm/algorithm/policy/unified_policy.py:1085` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/policy/unified_policy.py:1086` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/policy/unified_policy.py:1712` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/policy/unified_policy.py:1713` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/policy/unified_policy.py:2686` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/policy/unified_policy.py:2687` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/algorithm/prediction/backtest_core.py:51` | S | commissione 0,05 % e slippage 0,03 % di default del backtest di previsione (vecchio) |
| `phase1_lstm/algorithm/prediction/backtest_core.py:52` | S | commissione 0,05 % e slippage 0,03 % di default del backtest di previsione (vecchio) |
| `phase1_lstm/algorithm/utils/run_paths.py:11` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/gold_train.py:385` | Z | default di 0 per lo slippage |
| `phase1_lstm/gold_train.py:387` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/gold_train.py:389` | Z | default di 0 per lo slippage |
| `phase1_lstm/gold_train.py:7524` | F | formula: mezzo spread e commissione del cost book / (prezzo x moltiplicatore); 3300.0 è il prezzo di riferimento se manca nella config, non un costo |
| `phase1_lstm/scripts/asset_screening.py:54` | S | costo per giro per asset usato dallo screening di agosto (oro 0,0075 %) |
| `phase1_lstm/scripts/asset_screening.py:215` | D | testo stampato (print), nessun costo |
| `phase1_lstm/scripts/gbm_feature_search.py:35` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/scripts/gbm_volume_preanalysis.py:34` | S | costo storico cablato della fase 1 (0,0164 % spread + 0,01 % slippage = 0,0264 % per giro) |
| `phase1_lstm/scripts/verify_mgc_vs_gold.py:285` | D | testo stampato (print): nome di funzione e valori letti, nessun costo cablato |

Comando: `quadro_ricerca/venv/bin/python quadro_ricerca/costi/controllo_costi.py --repo <repo dello studio>` → codice
d'uscita 1, 52 violazioni (riga di intestazione: `COSTI_IBKR.json` sha256 31e1fc0f…2b2167).
