# Changelog

All versions of the study. Tags are `study-v<version>-<date>` (the first ones carry a month or a name instead of a day).
Until 2.1.4 the same list was in the README and in the abstract of `CITATION.cff`.

## 2.3.0 — 2027-01-01

- Appendix K, the trials of December 2026 on micro futures, run after the closure (`report/DECEMBER_2026_TRIALS.md`,
  Italian original `report/PROVE_DICEMBRE_2026.md`): rules on events and releases, an artificial-intelligence agent on
  events, confirmations of volume and trend, the confirmation of the simple "when" rule on 28/9/2025 - 16/10/2026
  (confirmed on CL, NG, GC, 6E; not on NQ, ES, ZN; probability too high by 3-16 points), entry and exit studies, the index
  rule, the false breakout, published intraday techniques, the Nasdaq within an hour and six signals combined.
- Conclusion (summary, section 13, READMEs, `docs/ANALYSES.md` section 6): "The study found neither a steady gain nor a single
  automatic system that always works."
- Ledger: 8 199 rows in 25 campaigns in the separate public file `ledger/ledger_december_trials_2026-12.csv`, built by
  `ledger/build_december_ledger.py`. The result after costs of each trial, losses included (only sign and class for
  the two large construction studies, whose numbers together would give back the costs), or the reason why there is none, is in `ledger/ledger_december_net_results_2026-12.csv` (8 276 lines, built by
  `ledger/build_december_net_results.py`; no gross result, cost or spread). `ledger/ledger.csv` and the other two files
  unchanged. The coverage map does not include the December trials; only the reasons of its lines A4 and E1 change (entries 101-102).
- Errata: entries 92 (closure clause not respected), 93 (confirmation period opened once), 94 (our own errors within the
  December trials). Entries 95-99 correct the published versions: 842 cells not detectable instead of 854 in the thirteen
  families (95), 340 rows never run instead of 284 (96), a wrong sentence on chance (97), the broker sentence (98), and the
  overnight drift, which passes the exploration in 3 variants of 11, not 0, and was never confirmed (99).
- Report, new section 10.8: what the negative covers and what was never tried.
- Entries 100-102, wording only, no number changed: the break-even shares now say which moments they are measured on
  (100); for the 12-month trend of line E1 the comparison with chance (p 0.42) is not valid, so that line reads "not
  demonstrated" (101); "trend loses to chance 11 times out of 11" holds only for the 30 rules with random entries (102).
- `paper/`: one clause added to the sentence on the 30-minute break-even (entry 100), PDF rebuilt, and the check
  configuration `paper/number_check_expected.json` (last erratum: 102): all 87 checks pass. For everything else the
  preprint keeps the text of version 2.1.3; the errata prevail.
- Report, new section 4.6: literature opened on 1/1/2027, after the trials (nine references, `report/VERIFIED_REFERENCES.md`);
  two sentences of sections 4.1 and 4.2 now point to it. One preprint presents two signals on MNQ as positive after costs: this
  study has not tested them. The regulatory fee was re-read (0.02 dollars per side from 1/7/2027), and section 8.11 explains why
  the new E-nano contracts are not the change of costs the clause asks for. No trial was run and no result changes.
- `paper/`: note under the title on what changed after the article was written.
- `CITATION.cff` (version, abstract, date) and `.zenodo.json` (version, description) updated.

## 2.2.1 — 2026-12-09, not released separately, included in 2.3.0

- Appendix J, descriptive controls against a null distribution (`report/NULL_DISTRIBUTION_CONTROLS.md`, Italian original
  `report/CONTROLLI_NULLO.md`): the three comparisons judged against a single reference (S1 volatility-managed ETFs, S1.17
  and S1.03; the certified long per asset, ES and GC; E0 long/short against always-long) placed inside random nulls
  (S1: random fixed portfolios and random strategies; long per asset: random exposure; E0: random sides), 999 draws (E0:
  3 999), Holm inside each campaign. Sealed plan sha256 `38470ae9…101a` (seal commit `964459f3` in the private archive),
  outputs `dcefc3a9`, verdict of the validator on the procedure CONFIRMED (`9de81c2f`).
- It is a descriptive control: the published verdicts do not change and no row is «better than chance». One S1 row passes
  Holm (S1.03 against random strategies, Sharpe, Holm p 0.008) but its null is not equal in turnover (outside [0.9; 1.1]), so
  by the sealed rule it is not better than chance; for S1 the null of random strategies is not read. For the long per asset
  the tract is 2010-06 to 2025-08, cut before the confirmation period, and the parity with the 140 leaves of the certificate
  is not verified. «Below chance» is not a reading available under the one-sided sealed rule. The S1 statistics cover
  2007-02-01 to 2019-12-31.
- The «significant» published for S1.03 against its own ETFs at fixed weights (Sharpe difference +0.21) falls at the 89.89th
  percentile of the fixed-portfolio null (Holm p 0.510). The published number does not change.
- Two exceptions on costs, both from the closed study: the SEC fee and the funding of the leverage of S1.17. Correction, on
  the validator's note, of point 5 of the plan (share of positive months of the long per asset). The author's methodological
  note of 8/12 22:02 (three outcomes, independent bets, neighbourhood test) came after the results and is not applied.
- Ledger: 100 descriptive rows, outside the cumulative N, in the separate public file
  `ledger/ledger_null_controls_2026-12.csv`; `ledger/ledger.csv` and the HF file unchanged; coverage map unchanged.
  Errata: entry 91 (trial runs on a fraction before the seal of the code, the second cost exception, corrections).
- `paper/paper.md` unchanged, so `paper/NUMBERS.csv` and `paper/number_check.py` do not cover the new appendix (its numbers
  are checked by hand).

## 2.2.0 — 2026-12-08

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
