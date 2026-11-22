# tools

Two helpers that lived next to the pipeline in the private repository (`docs/pipeline_pulita/...`), in Italian as they
were.

| file | what it does |
|---|---|
| `calendario/genera_cme.py` | writes `pipeline/config/calendario/cme.json`, the CME Globex session calendar 2017-2026 by product group, from a table of published hours (secondary sources, cited entry by entry). A test checks that it reproduces the sealed file to the byte. Usage: `python pipeline/tools/calendario/genera_cme.py --out pipeline/config/calendario/cme.json` |
| `conferma/conteggio_d55.py` | an independent count, written without importing `pipeline`, of the rows whose calendar columns change when the real macro calendars are used; the verification of stage 2 reports the same number |
| `conferma/interruzioni_dichiarate.json` | unscheduled exchange interruptions of the confirmation period (for example the CME outage of 27-28/11/2025), each with its public sources; read by the exception loader of stage 1 |
