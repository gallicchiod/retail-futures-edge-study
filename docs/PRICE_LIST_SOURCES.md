# Figures read from Wayback Machine copies

Most CME and Interactive Brokers (IBKR) pages refuse automated reads (they answer 403; the IB UK margin page below is
an exception). Where the study needed a figure
from one of them and the live page could not be read, a copy kept by the Wayback Machine (web.archive.org) was read
instead. This page lists every such figure, with the original link to open in a browser, so that each one can be
checked against the page as it is today.

How the list was made (25/11/2026): a search for `web.archive.org` in the three repositories of the project (this
study, `prereg-research-agents` and the private archive), in the private cost file `COSTI_IBKR.json` and in the copies
of price lists of 24/11/2026 kept for the follow-up project. Results:

- `prereg-research-agents`: no Wayback link.
- `COSTI_IBKR.json` (the single cost file used by every run with costs, and its public form
  [`data/costs_ibkr_public.json`](../data/costs_ibkr_public.json)): no Wayback link. It cites the IBKR pages directly:
  the commission page https://www.interactivebrokers.co.uk/en/pricing/commissions-futures.php (consulted 09/10/2026),
  the fee pages `https://www.interactivebrokers.com/en/accounts/fees/CME.php`, `CBOT.php`, `COMEX.php` and `NYMEX.php`
  (09/10/2026) for exchange and regulatory fees, and the margin page
  https://www.interactivebrokers.com/en/trading/margin-futures-fops.php (02/10/2026) for the specifications. The costs
  used in the trials (report, sections 5.3 and 5b) therefore do not come from Wayback copies. They are **not** in the
  table to check of section 1: the commission of 0.25 $ per side on the micros, the exchange fees of 0.35 $ (MES, MNQ)
  and 0.70 $ (MGC) and the regulatory fee of 0.01 $ were read on those pages and should also be rechecked in a browser
  (section 3). The COMEX fee of MGC was not rechecked on the exchange's own price list (`report/VERIFIED_REFERENCES.md`,
  sources that could not be opened).
- Copies of price lists of 24/11/2026 (follow-up project): none of the eight files is a Wayback copy. Its notes cite the
  CME market-data fee list of June 2026 below, read on a Wayback copy.
- Private archive: the only Wayback links to CME or IBKR are the session-calendar documents of section 2, the same as
  in this repository (`pipeline/config/calendario/cme.json`).

## 1. Price lists (fees, commissions, market data, margins)

Used in the report, section 11.7 (table "Costs, speed and capital: the distance in orders of magnitude"), and listed in
[`report/VERIFIED_REFERENCES.md`](../report/VERIFIED_REFERENCES.md) and
[`report/RIFERIMENTI_VERIFICATI.md`](../report/RIFERIMENTI_VERIFICATI.md). All were read on 22/11/2026.

| reference | original link (open in a browser) | archive link | figure used | where it is used | date of the copy |
|---|---|---|---|---|---|
| CME Group (2026a), CME Equity Product Fee Schedules as of October 19, 2026, pp. 3-4 | https://www.cmegroup.com/company/files/cme-fee-schedule-2026-10-19.pdf | http://web.archive.org/web/20261023180554/https://www.cmegroup.com/company/files/cme-fee-schedule-2026-10-19.pdf | exchange fee per side, Globex: Micro E-mini index futures 0.08 $ (members and member firms), 0.35 $ (non-members); E-mini 0.40 $ (members), 1.38 $ (non-members, outrights), 1.30 $ (spreads); tiered volume discount for E-mini, down to 0.15 $ net | report section 11.7, rows "exchange fee, micro indices" and "exchange fee, E-mini" | 23/10/2026 |
| CME Group, fee schedule of 01/10/2026 (same values in the same cells as above) | https://www.cmegroup.com/company/files/cme-fee-schedule-2026-10-01.pdf | http://web.archive.org/web/20260926141514/https://www.cmegroup.com/company/files/cme-fee-schedule-2026-10-01.pdf | same figures as CME Group (2026a) | cross-check only, references file | 26/09/2026 |
| CME Group (2026b), CME Group Fee List, CME, CBOT, NYMEX and COMEX Information, effective June 1, 2026, p. 1 | https://www.cmegroup.com/market-data/files/june-2026-market-data-fee-list.pdf | http://web.archive.org/web/20260831022739/https://www.cmegroup.com/market-data/files/june-2026-market-data-fee-list.pdf | per month and per exchange: Non-Professional Top of Book 1.55 $; Non-Professional Depth of Market 12.10 $; Display Device Real Time 134.50 $; Category A1 Trading As a Principal, Basic (1 application) 609 $, Enterprise (4+ applications) 3 640 $ | report section 11.7, row "market data"; follow-up project notes (`F_2_7`), which also read the January 2026 version (same values) through a vendor copy | 31/08/2026 |
| Interactive Brokers (U.K.) (2026a), Commissions: Futures and Futures Options, IBKR Pro | https://www.interactivebrokers.co.uk/en/pricing/commissions-futures.php | http://web.archive.org/web/20260520045054/https://www.interactivebrokers.co.uk/en/pricing/commissions-futures.php | E-micro futures (MES, MNQ, MGC and others), per contract by monthly volume: ≤ 1 000: 0.25 $; 1 001-10 000: 0.20 $; 10 001-20 000: 0.15 $; > 20 000: 0.10 $ (the copy of the .com site of 25/09/2026 has the same tiers) | report section 11.7, row "IBKR commission, micro" (0.10 $ above 20 000 contracts a month) | 20/05/2026 |
| Interactive Brokers (2025), Futures margin requirements | https://www.interactivebrokers.com/en/trading/margin-futures-fops.php | http://web.archive.org/web/20251119095724/https://www.interactivebrokers.com/en/trading/margin-futures-fops.php | initial margin, USD: MNQ intraday 2 778.08, overnight 3 968.68; NQ 27 780.77 and 39 686.81 | report section 11.7, row "initial margin, Nasdaq-100" | 19/11/2025 |

Two other sources of the same table were read directly, not on a Wayback copy: the CFTC submission no. 26-496
(https://www.cftc.gov/filings/orgrules/rules10092632857.pdf, MCL member 0.30 $, non-member 0.60 $) and the IB UK margin
page of 22/11/2026 (overnight initial margin MNQ 4 637.28 $, NQ 46 372.80 $), both in the references file.

## 2. CME session calendar (hours and holidays, not prices)

Used by the staged pipeline to build the session calendar,
[`pipeline/config/calendario/cme.json`](../pipeline/config/calendario/cme.json) (generated by
[`pipeline/tools/calendario/genera_cme.py`](../pipeline/tools/calendario/genera_cme.py)). Each entry also cites
secondary sources (brokers and data vendors); the Wayback copy is the official confirmation. All were consulted on
18/10/2026.

| document | original link (open in a browser) | archive link | what is taken from it | where it is used | date of the copy |
|---|---|---|---|---|---|
| Thanksgiving 2025 settlement times | https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/thanksgiving-holiday-settlement-times-2025.pdf | https://web.archive.org/web/20250411153146/https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/thanksgiving-holiday-settlement-times-2025.pdf | no settlement prices on 27/11/2025 | `fonti/ringraziamento_2025`; special sessions of 2025-11-27 (equity, rates, energy, metals) | 11/04/2025 |
| Christmas 2025 settlement times | https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/christmas-holiday-settlement-times-2025.pdf | https://web.archive.org/web/20250411153205/https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/christmas-holiday-settlement-times-2025.pdf | no settlement prices on 25/12/2025 | `fonti/natale_2025`; 2025-12-25, all six groups | 11/04/2025 |
| New Year 2026 clearing advisory | https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/2026-new-years-clearing-advisory.pdf | https://web.archive.org/web/20250411153150/https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/2026-new-years-clearing-advisory.pdf | no settlement prices on 01/01/2026 | `fonti/capodanno_2026`; 2026-01-01, all six groups | 11/04/2025 |
| Good Friday 2026 clearing advisory | https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/2026-good-friday-clearing-advisory.pdf | https://web.archive.org/web/20260422060315/https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/2026-good-friday-clearing-advisory.pdf | short index session on 03/04/2026 without settlement price | `fonti/venerdi_santo_2026`; 2026-04-03, all six groups | 22/04/2026 |
| Holiday and Trading Hours page | https://www.cmegroup.com/trading-hours.html | https://web.archive.org/web/20260103182546/https://www.cmegroup.com/trading-hours.html | trade date of all transactions of 19/06/2026 = 22/06/2026 | `fonti/juneteenth_2026`; 2026-06-19 (equity, rates, energy, metals, FX) | 03/01/2026 |
| Holiday and Trading Hours page | https://www.cmegroup.com/trading-hours.html | https://web.archive.org/web/20261012011850/https://www.cmegroup.com/trading-hours.html | trade date of 03/07/2026 = 06/07/2026 | `fonti/indipendenza_2026`; 2026-07-03 (equity, rates, energy, metals, FX) | 12/10/2026 |
| Cryptocurrency Futures and Options Expansion to 24/7 Trading Overview | https://www.cmegroup.com/globex/files/client-facing-cryptocurrency-futures-and-options-expansion-to-24-7-trading.pdf | https://web.archive.org/web/20260521075159/https://www.cmegroup.com/globex/files/client-facing-cryptocurrency-futures-and-options-expansion-to-24-7-trading.pdf | launch Friday 29/05/2026 at 16:00 CT; daily maintenance Monday-Friday: close 16:00:00-16:01:00, pre-open 16:01:00-16:01:30, no-cancel 16:01:30-16:02:00, open 16:02:00; holidays traded | `fonti/cripto_24_7_regime`, `fonti/cripto_24_7_festivo`; crypto regime and 2026-06-19, 2026-07-03, 2026-09-07 | 21/05/2026 |
| ClearPort notice of 21/05/2026 | https://www.cmegroup.com/notices/clearport/2026/05/20260521.html | https://web.archive.org/web/20260609143128/https://www.cmegroup.com/notices/clearport/2026/05/20260521.html | Saturday maintenance halt 02:00-04:00 CT | `fonti/cripto_24_7_regime`, `fonti/cripto_primo_giorno`; crypto regime and 2026-06-01 | 09/06/2026 |
| Columbus Day 2025 clearing advisory | https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/2025-columbus-day-clearing-advisory.pdf | https://web.archive.org/web/20250411153145/https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/2025-columbus-day-clearing-advisory.pdf | normal Globex trading and settlement: no calendar entry | `fonti/senza_voce_columbus_veterans` | 11/04/2025 |
| Veterans Day 2025 clearing advisory | https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/2025-veterans-day-clearing-advisory.pdf | https://web.archive.org/web/20250411153147/https://www.cmegroup.com/tools-information/holiday-calendar/files/2025/2025-veterans-day-clearing-advisory.pdf | normal Globex trading and settlement: no calendar entry | `fonti/senza_voce_columbus_veterans` | 11/04/2025 |
| Columbus Day 2026 clearing advisory | https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/2026-columbus-day-clearing-advisory.pdf | https://web.archive.org/web/20260422042622/https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/2026-columbus-day-clearing-advisory.pdf | normal Globex trading and settlement: no calendar entry | `fonti/senza_voce_columbus_veterans` | 22/04/2026 |

## 3. What to check in the browser

For each row: open the original link, find the figure quoted in the column "figure used" (or "what is taken from it")
and note whether it is unchanged. A page that has changed since the copy does not make the study wrong for the date of
the copy, but the report should then say which version it quotes. The CME fee schedules and market-data fee lists are
replaced by new PDF files with a new date in the name: if the link above no longer opens, the current version has to
be found on the CME site, and the report should say which date it quotes.

Also to check, outside the tables above (figures of the cost file, read directly on the IBKR pages):

| figure | where to check it | note |
|---|---|---|
| IBKR commission, micro futures, first tier: 0.25 $ per side | https://www.interactivebrokers.co.uk/en/pricing/commissions-futures.php | used in every trial with costs |
| exchange fee, non-member: 0.35 $ per side (MES, MNQ), 0.70 $ per side (MGC) | https://www.interactivebrokers.com/en/accounts/fees/CME.php and `COMEX.php`; for MGC also the COMEX price list | the COMEX fee of MGC was not rechecked on the exchange's price list |
| regulatory fee (NFA): 0.01 $ per side | https://www.interactivebrokers.com/en/accounts/fees/CME.php (and the other fee pages) | the figure used is 0.01 $; a reviewer remembered 0.02 $ (NFA), not verified: to check, without changing the number before the check |
