# Changelog

All versions of the study. Tags are `study-v<version>-<date>` (the first ones carry a month or a name instead of a day).
Until 2.1.4 the same list was in the README and in the abstract of `CITATION.cff`.

## 2.2.0 — ⟦date⟧ (DRAFT, not released)

- Appendix I, the high-frequency extension of December 2026 (`report/ESTENSIONE_ALTA_FREQUENZA.md`, English translation in
  `report/HIGH_FREQUENCY_EXTENSION.md`): a third model that filters the trades of the complete strategy, on 5 horizons, and
  the decision on order-flow data. The filter is FALSIFIED in the five cells that admit a verdict (MNQ 5'; MGC 5', 15',
  30', 60') and undecided where power is lacking; its estimated net is negative in all nine measured cells; the sealed
  rule says the order-flow data are not worth buying, and on 6/12/2026 the author decided not to buy them: the
  high-frequency research is closed by that decision, not by the phase kill (which did not trigger). The conclusions of section 13 do not change.
- Ledger: 65 new rows (phase 1 of the extension) in the separate public file `ledger/ledger_hf_extension_2026-12.csv`;
  `ledger/ledger.csv` stays as in 2.1; coverage map: unchanged (112 lines), two new lines listed in appendix I.5; errata: entry 90. `paper/number_check.py` checks Appendix A of the paper against entries 1-89, the
  ones the paper (based on 2.1.3) covers.
- No earlier number changed.

## 2.1.4 — 2026-11-28

Version bump for the Zenodo archive (DOI 10.5281/zenodo.24624366), then the DOI in the READMEs and in `CITATION.cff`;
the one-line summaries state the question without a fixed account size. No content change.

## 2.1.3 — 2026-11-28

Author's statement without the sentence on the price lists, which the author had not checked. No number changed.

## 2.1.2 — 2026-11-28

The author's statement (section 10.5); section 9.3 completed. No number changed.

## 2.1.1 — 2026-11-28

Title without "pre-registered". No number changed.

## 2.1.0 — 2026-11-27

Pre-publication checks (erratum 89, `docs/COST_CHECK_PHASE1.md`), the preprint article in `paper/` and the corrections
after its referee review (`paper/REVIEW_RESPONSE.md`). No number changed.

## 2.0.0 — 2026-11-27

Total closure: broker comparison, options with real prices (not bought, power below 0.1 %), coverage map of 112 lines;
erratum 88. No earlier number changed.

## 1.3.1 — 2026-11-27

A reading of the scenario rows and the declared deviations of the last campaign (erratum 87). No number changed.

## 1.3.0 — 2026-11-26

The extension of 26/11 (trade volumes, direction at days to months, coverage pass, full-size contracts up to
250 000 CHF): no trial run, closure clause triggered.

## 1.2.1 — 2026-11-26

Wording and order-of-magnitude costs after the final review. No result changed.

## 1.2 — 2026-11-25

Corrections: errata completed, list of price-list sources. No number changed.

## 1.1 — 2026-11-24

The single exam trial of the "when" model on 2024-2025.

## 1.0 — 2026-11-22

The study as first published.
