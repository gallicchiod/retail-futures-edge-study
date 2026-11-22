---
ledger_campaigns: ["gold_prediction registry · METODI_ALTERNATIVI"]
period: 2026-09-16..2026-09-17
instruments: [MGC, MBT]
verdict: FALSIFIED (all three methods, both assets; registry status failed)
original_report: gold_prediction/docs/research_reports/METODI_ALTERNATIVI_GBM_20260917.md
original_verdict: gold_prediction/docs/VERDETTO_METODI_ALTERNATIVI_GBM_20260917.md
sealed_plan: design files hashed before the first number -- gold_prediction/research/proposals/alt_hmm_regimi_DISEGNO.json (sha256 ed3ed4b80c6e6da03a60e839aca38624c763182d322048f99873cc2b9065bf89); alt_changepoint_rotture_DISEGNO.json (67120bf8adb949612ed500f1dc0cde8064732cc638358c7372200e57f9537edd); alt_changepoint_bocpd_bis_DISEGNO.json (0977082fa3c5d557000f07ac2067fa62b6148f06dc3e0780fa4be3a23f4a787e); alt_multiscala_haar_DISEGNO.json (a5199a7dc992a87532f153a4db7ffa718bb5641cf7d67d7d2d745402c36d3667). Full sha256 computed on the current files; the verdict quotes the prefixes.
---

# Alternative methods to the GBM on the same perimeter (latent regimes, change-points, multi-scale)

## Question

After the "when/where" exploration found no tradable direction with GBM-type models, are there **structurally
different methods** on the same 28 causal features that find direction at 15-240 minutes on gold and bitcoin?
Three methods were tried: hidden Markov regimes, online change-point detection (CUSUM, then a corrected Bayesian
online change-point detector, BOCPD), and a causal multi-scale Haar decomposition fed to a gradient-boosting model
(gold_prediction/docs/VERDETTO_METODI_ALTERNATIVI_GBM_20260917.md:1-9, :18-23).

## Pre-registration

Design files with all readings declared and hashed before the first number: HMM 360 readings per asset, change-point
480, BOCPD-bis 192 (an exact subset with a corrected statistic), multi-scale 144 (…VERDETTO_METODI_ALTERNATIVI_GBM_20260917.md:5-7).
Same discovery windows as the previous exploration (gold 2024-06 to 2025-05, 12 months; bitcoin 2024-11 to 2025-08, 10
months), out-of-sample and holdout masked, same cost books (…:3-5). Candidate rule and acc* threshold as in Stage E.
A fourth step (sequence model) was to open only if one method survived (…:13).

## What was run

One run per design (journal), then adversarial validations with own code and bit-level reproduction
(gold_prediction/research/runs/metodi_alternativi/hmm/VALIDAZIONE_HMM.md,
gold_prediction/research/runs/metodi_alternativi/validazione_2_3/VALIDAZIONE_METODI_2_3.md, cited at …:8-9, :50-51).

## Result

| method | gold | bitcoin | after the validation veto |
|---|---|---|---|
| HMM regimes (K = 2, 3) | 6 candidates in letter out of 360 | 0/360 | all 6 fall on EM seed and sampler phase |
| CUSUM change-point | 9 candidates in letter out of 480 | 0/480 | all 9 vetoed: net <= 0 in 2024, positive only in the 2025 rally |
| BOCPD (corrected) | 0/192 | 0/192 | -- |
| Multi-scale Haar | 2 candidates in letter out of 144 | 0/144 | both vetoed; the 240-minute delta-AUC vanishes with J = 6 |

Source: gold_prediction/docs/VERDETTO_METODI_ALTERNATIVI_GBM_20260917.md:20-23.

- Total readings in this campaign: 2 640; 0 candidates survived (…:25).
- Under a drift-only null the candidate rule alone produces 1.5 (HMM), 5.3 (CUSUM) and 2.4 (multi-scale) expected
  candidates on gold: the 17 observed match the drift of 2025 (…:26-27).
- A 15-minute microstructure reversal on gold appears in every method (multi-scale confidence decile hit 0.543,
  [0.524; 0.560], p 0.002), always 1-2 points below acc* (0.556 at 15 minutes): visible, not payable (…:31-33).
- Bitcoin: fully closed at 15-30 minutes (MDE80 0.010-0.033); 240 minutes not measured (n < 300) (…:35-36).
- Project count quoted at the end: six method families, 3 312 readings counted in advance, 17 candidates in letter,
  0 survived (…:63-64).

## Verdict

All three methods fail on both assets; the sequence-model step does not open. Written by the session coordinator with
the vetoes of the validation agents; registry status `failed` for `alt_hmm_regimi_20260917`,
`alt_changepoint_rotture_20260917`, `alt_multiscala_haar_20260917` (gold_prediction/config/strategies/registry.json).

## Errata affecting it

None in pipeline_pulita/docs/pipeline_pulita/ERRATA.md. Defects listed in the verdict (…:40-50):
- BOCPD bug: the run-length-zero probability was identically equal to the constant hazard, so the first run had 192
  readings at n = 0; corrected and re-measured under the sealed BOCPD-bis design.
- Disjoint sampling at 240 minutes locks onto fixed hours; candidacy of 11/11 readings depends on the phase.
- One-sided permutation null degenerate (p = 1); the pooled null is the valid one.
- The GBM `random_state` was inert (identical probabilities across seeds), so "another seed" is not a source of variance
  for method 3.
- One launch died in 10 ms because `systemd-run` did not inherit the working directory (no data read).

## What it shows and what it does not

- Shows: on MGC and MBT with these 28 features, at 15-240 minutes, latent regimes, change-points and multi-scale
  representations did not find a direction that survives reproduction; every apparent candidate was explained by seed,
  sampling phase or the 2025 drift of gold.
- Does not show: information outside the 28 features, horizons of 240 minutes and longer with a long history, or
  anything about the certified long system (…:58-59).
