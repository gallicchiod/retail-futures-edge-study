# The trial ledger

`ledger.csv` is the register of the trials (cells) of the project whose rows are dated from 2026-08-29 to
2026-11-27: **7 394 rows, 133 campaigns, 4 117 rows with a p-value** (counts redone on this file on 2026-11-27; its
gaps are listed below and in section 10.4 of `report/RESEARCH_REPORT.md`, Italian original `report/RAPPORTO_DI_RICERCA.md`). The date of a row is the date of its source record
(run manifest, first commit of a result file, last update of a registry entry, task date of the research-office
database: `pipeline_pulita/research/ledger_riconciliazione.md:178-180, :393, :395-396`), not a registration date; the
ledger file itself was first built on 2026-10-16, with 2 943 rows, from those earlier registers (first commit of
`gold_prediction/research/ledger.csv`). It is the public copy of the private ledger as it stands in the worktree
`estensione` of `pipeline_pulita` (`estensione/research/ledger.csv`, branch `research/estensione_20261126`, commit
`7a74136f`; 7 356 rows, sha256 `7c92f33b35d336fc478dc3dc80f6ac4c230a511f13133a2060d10f3a7e9c4a38`, checked when the public
copy was rebuilt on 2026-11-26). **The 36 rows added on 2026-11-26** are, in ledger order: 18 rows of phase 0 of Project
2 (25/11; a later project that reuses the stage 4 "when" on MNQ and MES; outcome "M59 is not carried over", no edge
sought or found; errata 85), of which 6 are P1 controls marked "outside the cumulative N" and 12 carry no p; and 18
rows of the extension of 26/11 (report, section 8.10), all with an empty p and inside the cumulative N. The `source`
of the Project 2 rows is relative to the private worktree `p2_fase0` of `pipeline_pulita` (paths `research/p2_fase0/…`
and `storage/pipeline_pulita/p2_fase0/…`), that of the extension rows starts with `estensione/…`. The first 7 320 rows
are unchanged (checked with `diff`: 36 lines added, none removed or changed). The rebuild of 2026-11-24 had 7 320 rows
from `pipeline_pulita/research/ledger.csv` with sha256
`bb187b8df4128d9984a36297439e8c2d3ff7ae4e42a89a8fa9e105153c3c05ce` and public sha256
`ab4f189291f423d0713c007e09531c47c7015d2615c199a6bf44a9318ea1800c`. The 9 rows added on 2026-11-24 are the exam of the "when" on 2024-2025 (report, section 8.9). Three
things about them: their `source` starts with `esame_quando/…`, the private worktree of `pipeline_pulita` in which the
exam trial ran (branch `research/esame_quando_20261124`), not with one of the repositories listed below; the
`parameters` JSON of every row carries `effetto_minimo 0.01`, a field common to the nine rows of the plan's template,
although for H1 the criterion is the threshold 0.80 with a minimum estimate of 0.81 (key `stima_minima`); and the two
stops before the opening have no rows, because the sealed plan (Annex G, in the reading declared by its amendment 1,
§10) adds rows only for an attempt that failed after the opening (effect: none, the N and the cumulative Holm of H1-MGC, 0.117, stay as they are). The previous
rebuild, of 2026-11-21, had 7 311 rows from the private file with sha256
`9852c96d1595b7527474787004f3a3775bb150ad1dab0ba60434ad3ef77c2b95`, and the first 7 311 rows are unchanged.

**The 38 rows added on 2026-11-27** (version 2.0.0) are the total closure (report, section 8.12): 12 candidate rules of the broker comparison, 6 rows for O1 and O2 on three markets, and the 20 cells of the four questions of block C (exits, confidence filter, exposure, combination), all with an empty p and inside the cumulative N. The private ledger also holds 23 descriptive rows of Project 2 (phase 1 monthly allocation and the tournament of methods, 14 + 9 rows), appended on 2026-11-27 before them: they are not part of this study and are not in the public file. The first 7 356 rows of the public file are identical to the 2026-11-26 version (checked with `cmp`: the new file begins with the old one); the redaction removed 20 values of `potenza_netta_*` and 12 of `effetto_bps` from the new rows (rule of 2026-11-22). The rebuild of 2026-11-27 has public sha256 `0acd7967e63faa402360658de903bd9446fbc61c92b53f76e302113b182da0d1`.

**The 65 rows of the high-frequency extension (version 2.2.0, 2026-12-06)** are in a separate file,
`ledger_hf_extension_2026-12.csv` (sha256 `cce919dd89de7ab57ef6ecb2c51a4a6d34a36bee32565a31c1ee6590dbe5a0ac`), with the
same header. They are phase 1 of the extension (report, appendix I): 20 rows with a p-value (the two tests of the filter D
in ten cells; the two rows of MNQ 120' carry p = 1 by the author's decision) and 45 descriptive rows with an empty p
(variants A, B, C, E; 20 MNQ, 20 MGC, 5 MES). They were built with `build_public_ledger.py` from the private ledger with
sha256 `354cd9e214c6c9f4a33b6c5db995d04663855f00c076de489b55dc9d0ccfd7c1` (7 973 rows), excluding the 514 rows of Project 2
(`--exclude-campaign-prefix "Progetto 2" --expect-excluded 514`): the output has 7 459 rows, its first 7 394 are byte for
byte the `ledger.csv` above (checked with `cmp`), and the last 65 are this file. `ledger.csv` is left as in version 2.1 so
that every count printed in the report, in the paper and by `recount.py` stays recomputable from it; for counts that
include the extension, read the two files one after the other, or run `python ledger/recount.py --with-extension`. The `source` of these rows is relative to the private
repository `pipeline_pulita` (paths `research/estensione_hf/…`).
Four things to know about these rows. (1) Their `variant` labels are those of the private ledger and are kept as
identifiers: «A · senza quando» is the simple rule without trees, which does have a rule-based «when», and «C · solo
quando» is the simple filter (appendix I.2 of the report gives the plan's definitions). (2) The redaction removes every
net and cost; it keeps the gross result of the descriptive rows and, in the rows of D minus B, the 95 % interval of that
difference, which appendix I prints anyway. One more rule applies to these rows only (`P_VALUE_ROUNDING` in
`build_public_ledger.py`, 2026-12-06): the ten p-values of the test «D net > 0» are written with one decimal, because
read as one-sided normal tests together with that interval they would give back the net of D and, with the gross of B,
the cost (found by the critical review of version 2.2.0). The p-values of D minus B are kept as they are. (3) `data_hash` is the fingerprint of the results file of the run, not of the market data. (4) Three rows
of MNQ 120' (the two with p = 1 and the row of the canary E, not estimated there) carry the author's first name in the text of the decision they cite.
`campaign_summary.csv` and `method_coverage.csv` stay at the 133 campaigns of version 2.1 and do not include this one;
its plan was sealed, its power written before the data and its verdict given by a separate validator (appendix I).

**The 100 rows of the null-distribution controls (version 2.2.1, 2026-12-08)** are in a second separate file,
`ledger_null_controls_2026-12.csv` (sha256 `20b83bfcc8b4b014321beddcce4e9b096c9742fab6389f5edc608e3ad0106efc`), with the same header and
the same redaction. They are the 100 p-values of the descriptive controls of appendix J (S1 8, long per asset 2, E0 90).
They are **not trials**: the variant is «controllo descrittivo, fuori dall'N cumulato», the column `p_value` is empty, and the
percentile, the p and the Holm-corrected p are in `metrics`; they do not enter the cumulative N, the counts of appendix E or
`recount.py`. The observed values of E0 (nets in bps) are removed by the redaction. Built with `build_public_ledger.py` from the
private ledger (8 074 rows, `pipeline_pulita` commit `96944e47`, sha256
`707125e7ce63f35e40104343daf53609649a166678c594e3be2f77798fb31b70`; 514 rows of Project 2 excluded, as for the extension), same call as for the extension: the first 7 394 rows
are byte for byte `ledger.csv`, the next 65 are the HF file, then one row of another project, then these 100. `campaign_summary.csv` and `method_coverage.csv` do not include this file either.

| file | what it is |
|---|---|
| `ledger.csv` | the ledger, English column names, values as in the private file except the cost keys removed from the JSON cells (below); sha256 `0acd7967e63faa402360658de903bd9446fbc61c92b53f76e302113b182da0d1` |
| `ledger_hf_extension_2026-12.csv` | the 65 rows of the high-frequency extension (version 2.2.0), same columns and the same redaction as `ledger.csv`, plus the p-values of «D net > 0» with one decimal; sha256 `cce919dd89de7ab57ef6ecb2c51a4a6d34a36bee32565a31c1ee6590dbe5a0ac` |
| `ledger_null_controls_2026-12.csv` | the 100 descriptive rows of the null-distribution controls (version 2.2.1), same columns and redaction, outside the cumulative N; sha256 `20b83bfcc8b4b014321beddcce4e9b096c9742fab6389f5edc608e3ad0106efc` |
| `ledger_december_trials_2026-12.csv` | the 8 199 rows of the trials of December 2026 (version 2.3.0), same columns, no result in money or risk units; sha256 `243ba758414006e283c99ecd4ce1577dfe823d17ed2ca071816a4c108dfaa1bc` |
| `ledger_december_net_results_2026-12.csv` | the result after costs of those trials, or only its sign and class, or the reason why there is none (8 276 lines; version 2.3.0); sha256 `cb03db0f648652bd610729acda90f9e04399c32ea6c1c13fcf71709be05bff1e` |
| `build_december_ledger.py`, `build_december_net_results.py` | build those two files from the private ledgers and run their checks |
| `build_public_ledger.py` | builds `ledger.csv` from the private ledger and runs the checks below |
| `campaign_summary.csv`, `campaign_summary.md` | one row per campaign (133): counts from the ledger, verdict from the cited source |
| `method_coverage.csv` | per campaign, whether a plan was sealed, power was written before the data and a separate validator gave the verdict; it covers the **112 campaigns of 2026-11-14** (7 280 rows), not the 21 added later (left as it is on 2026-11-24, 2026-11-26 and 2026-11-27; report, section 3.2) |
| `coverage_map.csv` | the 112 lines of the coverage map at the total closure of 2026-11-27 (id, chapter, line in Italian and English, state in Italian and English, reason in Italian, attachment in Italian and English: the power calculation or the cost): 54 proved, 40 not examinable, 18 out of reach (report, section 8.12 and appendix H) |
| `build_campaign_summary.py`, `campaign_annotations.json` | the script that writes the summary, and the hand-curated part it reads |
| `recount.py` | recomputes the labels of appendix E of the report (counts, cumulative Holm per perimeter, sha256 of `ledger.csv`); run `python ledger/recount.py` |

All paths written in this folder that are not inside the public repository (for example
`pipeline_pulita/research/ledger_riconciliazione.md`) are paths in the **private archive**: the folder that holds the
author's private repositories `gold_prediction`, `pipeline_pulita`, `quadro_ricerca`, `quadro_dati`, the closed
worktree `quadro_ricerca_ma`, the worktree `esame_quando` of the exam trial of 24/11 (9 rows), the worktree `p2_fase0`
of phase 0 of Project 2 (18 rows) and the worktree `estensione` of the extension of 26/11 (18 rows). They are given so that each statement can be checked against its source; the archive
itself is not published. Paths that contain `storage/` (for example `gold_prediction/storage/research/...`) point
to run outputs that are private and **not under version control** even in the private repositories (checked with
`git ls-files` for every such path cited in this repository: none is tracked); 2 576 rows of the `source` column cite one.
They are kept as written, because ledger values are identifiers.

## The December 2026 file (version 2.3.0)

`ledger_december_trials_2026-12.csv` holds the trials run after the closure (report, appendix K): **8 199 rows, 25
campaigns, 1 367 with a p-value** (540 of them equal to 1 by rule; one below 0.05, the 2017-2021 reconstruction of the
index rule, on the years it was built on). One row, the first-five-minutes rule, is outside the cumulative N. 8 182 rows
come from the private ledger of the events work (sha256
`c9f877082ecb82df597ccecfc10c61bbd36e434b0c2dd6f7169ad7fe58d08def`), 17 (the volume and trend confirmations) from a
private ledger of the main archive (sha256 `c240223698fa28b39007621013d0d477d0a209705c7bd40281647fe20945e42a`).
The redaction is stricter than for `ledger.csv`: `metrics` keeps only counts, the share of correct directions (`giuste`, in
percent, in 2 889 rows of the construction studies), labels, states, notes, period and unit; every other result (gross or net, in any unit) is removed, so that no pair of figures can give back a cost; `source` keeps only
the fingerprint of the private file and the row number. Text values are in Italian, as written. `recount.py` does not
read this file. Some readings have no row here (appendix K, section K.4): the count is a minimum.

`ledger_december_net_results_2026-12.csv` gives the net results of the same trials, losses included. Columns: `trial_row`
(line number in the trials file, header = line 1), `campaign`, `part` (duration or rule, when a trial has more than one),
`status` (`reported`; `class only`, sign and class of t; `withheld`, sign only; `no number`), `net_result`, `unit`,
`standard_error`, `t_net`, `t_class`, the interval with its level, `n` (trades, days or events, as in the private row),
`sign`, `caution` and `reason`. `standard_error` and `t_net` are empty when the private ledger does not hold them. Units
differ between campaigns: lines with different units cannot be compared or added. For the event trials (`R per event`) each event counts once, with the
mean of its trades, and zero if there is no trade. A result smaller than the last decimal reads 0.000 and
keeps its sign.

Not every number is there. The two construction studies (5 745 lines) have only sign and class, because most of their rules
have a gross result close to zero and the net results together would give back the cost of each market. Fifteen other
lines have only the sign because, paired with a published one, they would give back a cost; the builder looks for such
pairs in the private gross results and stops if one is left. For the same reason the p-values against chance of four rows
of the trials file have one decimal. What is left does not give back the cost of a single market beyond an order of magnitude. Both files were
built from the private events ledger at the version whose sha256 is given above; rows of another campaign added to it later are not used.

| campaign name in the file (beginning) | point of appendix K |
|---|---|
| `E5 · registro ricostruito Eventi` | 1 |
| `Eventi F1-V` | 3 |
| `Eventi EV-LOGICA` | 4 |
| `Eventi EV-S1` | 5 |
| `ev_1b_riaperta` | 6 |
| `Regole combinate V3` | 8 |
| `Studio di costruzione · quando, direzione, entrata, uscita` | 10 |
| `Studio di costruzione · tenute da 2 ore a 20 giorni` | 11 |
| `Algoritmo indici` | 12 |
| `Falsa rottura` | 13 |
| `tecniche_1` | 14 |
| `Candidata 2` | 15 |
| `combinate_1` | 16 |

Points 2, 7 and 9 have no rows. Codes such as K3-S, K9-L, 1-A or 1-B inside names and states are internal identifiers of the
sealed plans: K... is the stopping rule that fired, 1-A and 1-B the parts of a stage.

## What a row is

One row is **one cell as the campaign itself counts it**: the unit behind its "0 out of N" (a target, a rule × horizon ×
instrument, a model configuration, a comparison). Cells that were declared in a plan but never run are rows too, when a
file lists them (for example the 216 cells of PIANO_X phase 3 and the 64 cells of PIANO_Y on Binance klines, which have no
date). A cell measured several times (cost recomputations, copies, reruns of the same cells) has **one** row; the other
measurements are listed in the reconciliation file (`pipeline_pulita/research/ledger_riconciliazione.md`, section
"Stesse celle misurate più volte"). The p-value is the **raw** p of the cell as the source records it, never adjusted.

The ledger contains statistics only. There is no price column and no row-level market data: the build script checks
that no JSON cell holds a numeric array of 12 or more values or a dictionary keyed by 6 or more dates (the shape a price
or per-day series would have), and it found none.

## Columns

Original Italian names (private file) and the English names of the public file. Values are **not** translated:
campaign names, variant names, outcome words (`FALSIFICATA`, `NON RILEVABILE`, `non passa`, ...) and the keys inside the
JSON cells stay in Italian, because they are the identifiers used in every private report and plan.

| original | public | content | non-empty rows |
|---|---|---|---:|
| `data` | `date` | date of the source record of the cell (`YYYY-MM-DD`; 64 rows carry a time as well); empty for cells never run and for 3 registry entries without a date | 7 073 |
| `campagna` | `campaign` | campaign (one plan or delegation, or one block of it) | 7 356 |
| `strumento` | `instrument` | instrument(s) as the source names them (`GC`, `MGC`, `gold_mgc`, `MES, MNQ`, `btc`, ...) | 6 951 |
| `rilevatore` | `detector` | the "when" detector or filter, when the campaign distinguishes one | 4 635 |
| `direzione` | `direction` | direction technique or side (`long`, `short`, `due` = both) | 4 672 |
| `variante` | `variant` | identifier of the cell inside its campaign | 7 356 |
| `parametri` | `parameters` | compact JSON with the cell's parameters (horizon, thresholds, windows, code commit, ...) | 7 345 |
| `seed` | `seed` | random seeds, when the run manifest records them | 4 203 |
| `hash_dati` | `data_hash` | sha256 of the run inputs (tables, targets, signals, cost book), not of raw prices | 3 934 |
| `metrica` | `metrics` | compact JSON with the measured statistics and the outcome or verdict written by the source (there is no separate outcome column) | 7 356 |
| `p_value` | `p_value` | raw p-value of the cell; empty when the source has none, or several without a primary one (then all are in `metrics`); also empty in the rows of `ledger_null_controls_2026-12.csv`, whose p-values are inside `metrics` | 4 117 |
| `modello` | `model` | Claude model of each role (executor, validator), filled only from 2026-10-21 on; no earlier source records it | 3 403 |
| `effort` | `effort` | reasoning effort of the same roles, same coverage | 3 403 |
| `fonte` | `source` | private-archive relative path of the file the row was read from, plus `#` locator (JSON key, index, CSV row, SQL table); several sources separated by ` ; ` | 7 356 |

Counts in the last column come from the public file (`csv.DictReader`, non-blank cells), recounted on 2026-11-26.

## How the public file was built

`build_public_ledger.py --source <archive>/estensione/research/ledger.csv --archive-root <archive> --out
ledger/ledger.csv --expect-sha256 7c92f33b…4a38` does the following and stops on any failure (from the 2026-11-27 rebuild the source is `chiusura_totale/research/ledger.csv`, 7 417 rows, sha256 `103972a389a43578ff740cf0e4ad1ef006adcb73e2ede995c205ed9b60b06fb8`, and the 23 descriptive rows of Project 2 in it are dropped before step 1 by the options `--exclude-campaign-prefix` and `--expect-excluded 23`, the build stopping if the count differs):

1. checks the sha256 of the private ledger and its 14-column header;
2. renames the columns (table above);
3. removes the archive-root prefix wherever it occurs. It occurred in **8 cells, all in `parameters`**, all in the campaign
   `diagnosi del margine 22/10 · ESPLORATIVA · solo validazione` (key `script`, the path of the diagnosis script). After
   cleaning those paths read `pipeline_pulita/research/quando_quanto_breakout/diagnosi_rev2.py`, relative to the archive;
4. removes the cost keys from the JSON cells of `parameters` and `metrics` (next section): 1 749 `parameters` cells and
   3 149 `metrics` cells lose at least one key, 94 distinct keys, 19 073 occurrences; in 80 `variant` identifiers of the
   adaptive system campaign the net result `T=… bps` becomes `T=[omesso] bps` (the identifiers stay distinct);
5. checks that no other cell changed and that row count and order are the same (7 356 rows, same order);
6. scans every cell of every column for absolute paths (`/home/`, `/Users/`, `/root/`, `/tmp/`, `~/`, Windows drives),
   e-mail addresses, credential-looking JSON keys (`api_key`, `bot_token`, `chat_id`, `password`, `secret`,
   `access_token`, `vapid`), Telegram-style tokens, PEM blocks and 32-character hexadecimal strings that are not part of a
   sha256: **zero hits after cleaning**;
7. checks for series-like JSON (see above): none; and that no key matching the cost rules is left with a number;
8. writes UTF-8 with LF line endings (the private file uses CRLF) and prints the removed keys with their counts and the
   sha256 of the output.

## Costs removed from the public copy

The costs of the study were computed from the vendor's quotes (spread) and prices (notional): together with the public
fee schedule (`data/costs_ibkr_public.json`), a cost per trade in bps, a net result next to the gross one, or a
break-even share of right directions next to the size of the move would give back the vendor's price or spread, which
the data licence does not allow to publish (report, sections 5.3-5.4 and 5b). The public copy therefore drops, from the
JSON cells of `parameters` and `metrics`, every key that holds such a quantity; it keeps the gross result, the share of
right directions, the counts and the p-values. A key is dropped when its value holds a number (a number, a text with
a digit, or a list or object containing one) or is null; a boolean outcome such as `regge_costi_doppi: false` or
`residuo_copre_il_giro: true` and a text without digits stay, because they carry no magnitude. A
cell without such keys is unchanged byte for byte. The rules are in `build_public_ledger.py`
(`REDACTED_KEY_RULES`, `REDACTED_KEYS_EXACT`, `REDACTED_KEYS_BY_CAMPAIGN`, `IDENTIFIER_REDACTIONS`):

| rule | key names (case-insensitive) | why |
|---|---|---|
| cost | containing `cost` (not `costante`) | cost per side or per trade, and quantities scaled by it |
| spread | containing `spread` | measured spread |
| notional | containing `nozional` or `notional` | vendor price x multiplier |
| net | containing `nett`, or `net` as a word | net result, in any unit (bps, dollars, annualised, Sharpe of the net) |
| break-even | containing `pareggio` or `breakeven` | break-even threshold |
| round trip | containing `giro` as a word | cost of a round trip and ratios to it |
| fee | containing `tariff`, `commission`, `fee` | fee per side next to a price or a notional |
| price | containing `prezzo` or `price` | vendor price |
| dollars | containing `usd` as a word | results in dollars, all net of cost |
| bps | containing `bps`, except names with `lordo`, `sigma` or `mde` | net results, benchmarks, null quantiles and cost components in bps |
| excess | containing `eccesso` | net excess over a benchmark |
| benchmark | containing `sempre_lung`, `sempre_long`, `sempre_cort`, `long_short` | net result of the always-long, always-short and long-short benchmarks |
| execution | `selezione_avversa`, `miglioramento_prezzo`, `penetrazione`, `dal_mercato`, `dalla_regola`, `funding` | cost components of the execution |
| exact | `a_star`, `p_star`, `manca_ad_a_star_punti`, `margine`, `margine_ic95`, `delta_pp`, `S10_delta_pp`, `quota_dalla_regola`, `min_nt10` | break-even share a* = 1/2 + c/(2 E\|r\|), right directions minus a*, ratio of two cost components, minimum net result |
| per campaign | MNQ night: `S`, `S_L`, `T`, `anni`; adaptive system: `boot_p5`; research office of late August: `nota` | net dollars of the system and benchmark; bootstrap percentile of the net result; a cost per round trip measured on broker quotes |

Kept although the name matches: `lordo_*` (gross), `sigma_bps`, `mde80_bps` (volatility and power), the p-values of
the hypothetical-cost scenarios `ipotetico_2bps`, `ipotetico_4bps`, `ipotetico_6bps`, the counts
`anni_netti_positivi_su5` and `quota_righe_con_costo`, the Sharpe ratios `sharpe_netto` and `sharpe_eccesso` (kept by the `sha` prefix rule; the cost cannot be recovered from them without the volatility, which is not published per row), and the sha256 of the cost files (`sha256_COSTI_IBKR`, ...).
The redaction leaves rows, campaigns, dates, instruments, p-values and the N per perimeter unchanged (checked at every
rebuild; on 2026-11-27: 7 394 rows, 133 campaigns, 4 117 rows with a p; rows per perimeter NQ 1 364, ES 1 023, GC
2 365, of which 1 362, 1 021 and 2 363 in the cumulative N), and `campaign_summary.csv` and `campaign_summary.md` are
rebuilt with `--strict` on the redacted file. The removed values stay in the private ledger.

**The author's name inside values.** Ledger values are identifiers and are kept as in the private file, so the first
name of the author, Dennis Gallicchio, appears inside some of them: **189 rows** in all (count on the 7 320-row public
file, 2026-11-24; the 9 rows added that day and the 36 added on 2026-11-26 do not carry it: still 189 on the 7 356-row file). In **144 rows** it is part of the campaign name and of the outcome string of the adaptive system
campaign (`pipeline_pulita · sistema adattivo 24-25/10 Fase 1-2 (esplorativa; campagna interrotta da Dennis, approccio
prematuro)`, "campaign interrupted by Dennis, premature approach"), in both `campaign` and `metrics`; 48 of these also
carry it in `parameters` (key `motivo`, "run eb2832ad ended by Dennis's decision"). The other 45 rows carry it in
`parameters`: 38 of the "when → system" milestone ("C1_h is the proposal, Dennis decides"), 3 of the Stage 5 return ("a
redo requires Dennis's written word"), 3 of the "famiglie di mercati" campaign (B1E2 gate and B2 not started, "decision
of Dennis of 18/11") and 1 of the "ultimi dubbi" campaign, part E ("decision of Dennis of 19/11"), which carries it in
`source` as well. It also appears wherever a ledger identifier is quoted verbatim: the campaign name of the adaptive
system in `reports/README.md`, `reports/2026-10_to_11/adaptive_system.md`, `ledger/campaign_summary.csv`,
`ledger/campaign_summary.md`, `ledger/method_coverage.csv` and `ledger/campaign_annotations.json`. Changing the
identifiers would break the match between this file, the campaign summaries and the private archive.

## How the private ledger was built and reconciled

The private ledger is written by `pipeline_pulita/research/costruisci_ledger.py`, a deterministic script that reads its
sources read-only and has a `--verifica` mode that rebuilds the file in memory and compares it with the one on disk.
It is built in **blocks appended in order**; each block was added after a campaign closed, and up to the rows of
2026-11-21 every version of the file is a byte-exact prefix of the next one (`ledger_riconciliazione.md`, "Storia" and
each "Aggiunta" section). The last 45 rows (the exam of the "when" of 24/11, phase 0 of Project 2 of 25/11 and the
extension of 26/11) were appended at the end by the campaigns themselves, outside the builder, so since 25/11 the
builder's `--verifica` mode answers "different"; the 18 rows of 26/11 were rewritten once on the same day (the state
of four rows and the prefix of the source paths; errata 86). The byte-exact prefix property holds between the public
versions: each public copy (7 311, 7 320, 7 356 rows) begins with the previous one. The
sources, in block order:

1. the multi-asset delegation of 16/10 (PIANO_X + PIANO_Y): the 612 cells of its declared cumulative N, rebuilt with the
   same rule as the campaign's own renderer; the builder stops unless it finds exactly 612 keys and 322 finite p-values
   and the recomputed Holm matches the campaign's file;
2. the September strategy registry (`gold_prediction/config/strategies/registry.json`, 120 entries → 150 rows: the
   entries with a `p_values` list give one row per p);
3. the research-office database of late August (`gold_prediction/research_office/state.db`, read-only: gates,
   candidates without a gate, one kill task → 22 rows);
4. the result files of the `quadro_ricerca` campaigns of late September and early October (one row per cell of each
   campaign's verdict file);
5. the earlier `pipeline_pulita` delegations of 14-15/10 (detector, direction module, break-even map, high frequency, v2
   targets and LSTM vs GBM), whose run outputs exist only on the private disk;
6. the closed worktree `quadro_ricerca_ma` (only cells absent from `quadro_ricerca`, matched by path and sha256);
7. from 17/10 on, one block per campaign: PIANO_Z, the indicator-audit system S1, the gold intraday families rev2, the
   margin diagnosis, the 23/10 night and margin explorations, target→system, the adaptive system, the goal_train stages
   3 to 6 and the Stage 5 return, the "when → system" milestone, the "when without direction" B0 phase and the MNQ
   night. For each block the builder re-checks seals, byte-identity of committed copies against run outputs, and the
   counts and Holm results declared by the campaign, and stops on any difference.

The reconciliation note (`pipeline_pulita/research/ledger_riconciliazione.md`) records, for each block, the declared N
against the rows, what was left out and why, and every judgement call (for example: one row per cell when a source has
several p-values per cell; never-run cells are rows only when a file lists them; the 4 daily targets of the detector are
a separate campaign from its 21 intraday targets).

**The ledger does not add up to any single declared N, and was not forced to.** The 612 that started the ledger is the
cumulative N of one line of work only, the multi-asset delegation (`ledger_riconciliazione.md:19-23`); Holm in that
delegation was computed with m = 322 (cells with a p), not 612 (`ledger_riconciliazione.md:58-61`).

## What does not reconcile (left as found)

Each item is stated in the private files cited; none was corrected in the ledger.

| item | source |
|---|---|
| Thirteen families: the variant register counts 1 197 cells, the result CSVs have 1 139 (the 4 cross-sectional variants are one portfolio cell each) | `ledger_riconciliazione.md:313-315` |
| Thirteen families: the final report's counts match the hypothetical-cost file, not the file it names; the verdict that counts is the cost-amendment folder (1 127 assessed, 273 `FALSIFICATA`, 854 `NON RILEVABILE`, of which 12 without any position (erratum 95), 12 `NON TESTATA`) | `ledger_riconciliazione.md:316-319` |
| Wide exploration H: 48 cells declared, 36 in the result file | `ledger_riconciliazione.md:320-321` |
| Screening CSVs said to be committed are git-ignored and exist only on disk | `ledger_riconciliazione.md:322-324` |
| target_soldi: 27 cells pass stage 1, 25 go to stage 2 (two ETH cells removed by the 50-trades-a-year filter) | `ledger_riconciliazione.md:325-326` |
| Detector: 18 of 21 targets add useful information according to the files; one sentence of the report says 16 | `ledger_riconciliazione.md:134` |
| Registry: 434 sub-trials counted by `family_fdr_n` in 47 entries are not expanded into rows; wide exploration L (8) and last-round E1 (42) exist only as numbers in prose and have no rows | `ledger_riconciliazione.md:304-309` |
| The September calendar-spread entry H4 is marked INVALID in the ledger while its verdict writes FAIL; the inverse analysis part B and the breakout phase A of 21-22/10 have no rows | `ledger_riconciliazione.md:562` |
| The "when → system" milestone rows carry the note "K-C5 not ratified" in `parameters`; K-C5 was ratified after the rows were written and the ledger was not regenerated (ERRATA 66) | `ledger_riconciliazione.md:561` |
| The "when → system" milestone: the validator confirms 506 p-values (`pipeline_pulita/research/milestone_quando_sistema/B_validator/VERDICT.md:13`), the ledger has 503 non-empty p-values in that campaign; the three missing ones are `B4_MGC_rango1/2/3_X6_chiusura` (found by counting the public file for this README) | public `ledger.csv` |
| NQ perimeter after the MNQ night: the plan and the verdict say N = 1 336, the builder counts 1 334; the difference is two September registry rows with several instruments in one cell, which the exact-match perimeter does not count (ERRATA 69) | `ledger_riconciliazione.md:587` |
| The header paragraph of the reconciliation note still gives the 25/10 size (4 765 rows); the later sections give each addition; the Stage 3 phase B block (243 rows) has no "Aggiunta" section of its own | `ledger_riconciliazione.md:3-5` |
| `model` and `effort` are empty in every row before 2026-10-21: no earlier source records which Claude model or effort produced a cell | `ledger_riconciliazione.md:35-39` |

## Cumulative N per perimeter

From 2026-10-16 plans also counted earlier trials: the second and third plan of the multi-asset delegation (`pipeline_pulita/docs/pipeline_pulita/multi_asset/PIANO_Y.md`, section "N cumulato per Holm"; `PIANO_Z.md` line 72), sealed on 2026-10-16, declared a cumulative N over the earlier cells of the same delegation (612 = 356 + 256, then 690 = 612 + 78). The gold intraday families rev2 (sealed 2026-10-17
UTC) was the first plan to count other lines of work. That plan decided
on Holm over a declared family of 905 p-values, 612 + 78 + 192 + 15 + 8, from five lines of work on several underlyings
(`pipeline_pulita/research/proposals/20261017_m3_famiglie_intraday_oro_rev2.md`, `n_cumulative`;
`ledger_riconciliazione.md:182-185`): neither all rows of the ledger nor a count per underlying. Exact counts per underlying
("perimeter"), beside their union, are in sealed plans from the Stage 3 phase B plan sealed on 2026-10-26 (NQ 404,
ES 403, GC 1 621, union 2 413, as information: `pipeline_pulita/research/s03_etichette/B_PIANO.md`, section 8.3); an
unsealed draft of 2026-10-21 and the target-to-system plan committed on 2026-10-23 had already written such a deciding
condition, never applied; the first plan in which it was applied to a measurement is that of the Stage 5 return,
sealed on 2026-11-11 (`ledger_riconciliazione.md:547`). Rows without a p-value enter
with p = 1 (they enlarge N and lower the rank-1 threshold). The perimeter rule, as written in
`pipeline_pulita/research/milestone_quando_sistema/m_ledger.py` (`PERIMETRI`), is an **exact match** of the
`instrument` value against a set of names:

| perimeter | instrument values counted | N on the final ledger |
|---|---|---:|
| NQ | `NQ`, `MNQ`, `ES/NQ`, `MES, MNQ` | **1 364** (1 362 in the cumulative N) |
| ES | `ES`, `MES`, `ES/NQ`, `MES, MNQ`, `gold_mgc, MES`, `MES, MGC`, `gold_mgc, MES, GLD (retest)`, `RTY/ES` | **1 023** (1 021) |
| GC | `GC`, `MGC`, `gold_mgc`, `gold_mgc (gold_def2)`, `gold_mgc (gold_def2, banco causale)`, `GLD, GC, MGC`, `ORO`, `gold_mgc, MES`, `MES, MGC`, `gold_mgc, MES, GLD (retest)`, `GC/SI` | **2 365** (2 363) |

The three numbers are recounted on the public file by `build_campaign_summary.py`. The reconciliation note gives the
counts after the MNQ night of 15/11 (`pipeline_pulita/research/ledger_riconciliazione.md:586`, "NQ 1 109 → 1 334,
ES 1 005 → 1 006, GC 2 342 → 2 343"); the NQ row added later is the never-run cell E1 of the "ultimi dubbi" campaign
(MNQ, not run, recorded with p = 1), which gave the closure values NQ 1 335, ES 1 006, GC 2 343 of the 2026-11-21
rebuild; the three rows per perimeter added on 2026-11-24 are the hypotheses H1-H3 of the exam of the "when" on MNQ,
MES and MGC (report, section 8.9). On 2026-11-26 each perimeter gains the 6 rows of Project 2 on its market (two
attempts × three cells), and NQ also the 8 rows of milestone 1 of the extension (MNQ) and the gap candidate (NQ); the
2 P1 control rows per market are marked "outside the cumulative N": `build_campaign_summary.py` counts them (first
number), the cumulative Holm of appendix E of the report does not (number in brackets). The rank-1 Holm threshold at
alpha 0.05 is 0.05 / N (for NQ 0.05 / 1 351 ≈ 3.70·10⁻⁵). Rows that name an instrument in a free-text form (for example `ES,NQ,GC,CL,6E (+RTY per P3b)`) are outside every
perimeter; this is the source of the 1 334 / 1 336 difference above.

The union of the three perimeters holds **4 740** rows (12 rows sit in two perimeters, so the three counts sum to
4 752). It is a lower bound of the rows that concern the three underlyings. Of the other 2 654 rows, 405 have an empty
`instrument` field (216 cells of the never-run multi-asset verification, 189 rows of the September registry and of
October studies); the rest are on other futures, crypto assets, ETFs and option or volatility indices, or name gold,
ES or NQ under names the exact-match rule skips (for example `gold_data (XAU spot)`, gold options, mixed rows). The two
campaigns that never ran hold 280 rows (216 + 64). These figures were recounted on the 7 394-row file on 2026-11-27 (on the 7 356-row file of 2026-11-26 the union was 4 708 and the sum 4 720; on the 7 320-row file of 2026-11-24 the union was 4 681 and the
sum 4 693; on the 7 311-row file of 2026-11-21, 4 672 and 4 684);
the 7 280-row version had been recounted by the number-check script of the superseded English paper (private archive; checks N82 and N96). The script that recounts the main figures from this folder alone is `recount.py` (appendix E of `report/RAPPORTO_DI_RICERCA.md` points to it).

## Reproducing

```
<python> ledger/build_public_ledger.py --source <archive>/estensione/research/ledger.csv \
    --archive-root <archive> --out ledger/ledger.csv \
    --expect-sha256 7c92f33b35d336fc478dc3dc80f6ac4c230a511f13133a2060d10f3a7e9c4a38
<python> ledger/build_campaign_summary.py --ledger ledger/ledger.csv \
    --annotations ledger/campaign_annotations.json \
    --out-csv ledger/campaign_summary.csv --out-md ledger/campaign_summary.md --strict
```

Only the standard library is needed (Python 3.9 or later). The first command needs the private archive; the second
runs on the public files alone.
