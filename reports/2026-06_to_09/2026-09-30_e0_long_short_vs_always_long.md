---
ledger_campaigns: ["quadro_ricerca · ultimo_giro E0 (long/short contro sempre-long)"]
period: 2026-09-30..2026-10-01
instruments: [btc (MBT), eth (MET), gold_mgc (MGC)]
verdict: "0 of 90 long/short cells beat always-long"
original_report: quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md
original_verdict: inside the report
sealed_plan: "no plan of its own; it computes the secondary policy declared in quadro_ricerca/PREREG_DIREZIONE_GBM.md:32 (sha256 933772f26eb8684f75bb551a852b38da85aaca37306a3c585ae6a05081ae88df) on predictions already saved"
---

# E0 — adding the short leg: long/short against always-long

## Question
The direction studies only ever reported the long/flat policy, because the crypto spot venue cannot be shorted. Where a
short instrument exists (micro futures on bitcoin, ether and gold), does a long/short policy driven by the same
predictions beat simply being always long (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:8-11`)?

## Pre-registration
Not pre-registered as a separate test. The long/short policy was declared as the secondary policy in the first-round
plan ("long/short only where the short instrument exists") (`quadro_ricerca/PREREG_DIREZIONE_GBM.md:32`) but had never
been computed (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:8-10`). E0 reads the predictions already saved by
the redone first round (GBM and logistic), Part C and the filter addendum, with no new training
(`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:3-4`). No N or Holm correction was declared for it; the report
gives raw counts.

## What was run
90 combinations of source × horizon × target on btc, eth and gold (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:10-11`).
For each, the long/short return net of commission was compared with always-long on the same instrument, with a 95 %
interval. Commission only: the bid-ask spread of the bitcoin and ether micro futures was not measured, because only
OHLCV bars were available, so the net figures are an upper bound (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:38-41`;
decision D36 in `quadro_ricerca/risultati/ultimo_giro/DECISIONI_NON_PREVISTE.md:18`). A second reading asked whether
"down" signals were followed by falls more often than the down-day frequency
(`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:62-63`).

## Result
- Long/short cells with the lower bound of the 95 % CI above zero: 0 of 90; with a positive mean excess over
  always-long: 0 of 90 (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:15-17`).
- The best cell overall, btc 3d T0 from the redone first round (logistic), had an excess of −3.93 bps with CI
  [−56.0; +48.8] (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:47`, `:56-58`).
- On gold, long/short turned the positive net of always-long into a negative net in all cells
  (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:82-84`); the best gold cells had excesses between −4.19 and
  −5.84 bps (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:48-54`).
- Hit rate on "down" signals above the down-day frequency: 61 of 90 cells; with a raw p < 0.05 and no correction for
  90 tests: 11 (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:76-78`).
- On ether the micro contract was so small that the fixed commission made the short leg more expensive than the spot
  round trip (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:34-36`).
- Ledger: 90 rows, 30 per asset, none with a p-value (`pipeline_pulita/research/ledger.csv`, rows 2701-2790).

## Verdict
"Adding the short leg saves nothing": written by the running session in the report, with no separate validator
verdict (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:82-88`).

## Errata affecting it
- Cost erratum of 2026-10-09: E0 copied a notional computation that, for gold, used the GLD ETF price instead of the
  MGC future price, and used one commission for all micros; the official tariff turned out about 2.1 times higher for
  MBT and about 3.1 times lower for MET (`quadro_ricerca/docs/CAUSA_ERRORE_COSTI.md:8-13`, `:30`, `:49-51`).
- Recomputed with official costs on the 90 rows: still 0 of 90 beat always-long; on ether the number of rows with a
  positive long/short net went from 3 to 12 of 30, best excess +2.43 with CI [−26.8; 30.5]
  (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:42`). Six gold rows that read T1 predictions (a target that
  contains the cost) stay an estimate, not a measurement, because they were not re-trained
  (`quadro_ricerca/docs/RICONTROLLO_VERDETTI_COSTI.md:214`).
- Wording in the source: the report calls 61 of 90 "about half" (`quadro_ricerca/risultati/ultimo_giro/LONG_SHORT.md:76`);
  61 of 90 is about 68 %. The conclusion does not rest on this line.
- No entry in `pipeline_pulita/docs/pipeline_pulita/ERRATA.md` concerns this campaign.

## What it shows and what it does not
On the saved daily predictions of the direction programme, a long/short policy on the bitcoin, ether and gold micro
futures never beat always-long, including on bitcoin, where the short leg is cheap. The predictions do not discriminate
well enough for a second leg to add anything. It does not test any new model, it was not pre-registered as its own
test, and its costs exclude the unmeasured spread of the crypto micros, so the true net is lower than shown.
