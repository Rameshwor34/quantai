# Financial audit B30 — fixed prior GARCH versus historical and EWMA

Q205 requests a conditional-volatility comparison between GARCH, EWMA
and historical models at a fixed forward horizon. Q204's joint VaR/ES
score is also reused. The prior horizon-risk and tail benchmarks remain
unchanged. This adds a variance-targeted, finite-grid GARCH(1,1) lane
on the two **already published generated** equity-sector and crypto
reference panels, separately at one native observation. No acquired
data, actual prices, trades, investment advice or untouched holdout
claim. The synthetic labels extend to 2026-12-31, beyond the date
of this review: they are generated scenario labels, not predictions
or observed future market information.

## Source scope and chronological partitions

The existing synthetic source-byte admission in
`cross_market_transfer.py` verifies both exact hashes, source identity,
declared roster and complete native B/D calendar. Each native row is
the arithmetic equal-weight mean of **every** constituent return, a
fictional reference series, not actual self-financing holdings.
Both lists contain 1008 observations. Equity has weekday labels;
crypto has daily labels. One-observation horizons therefore have
different calendar durations; never pool or compare the two as if
same calendar or currency settlement. The clock is stipulated native
observation order, not actual availability or execution evidence:
at the boundary after the preceding row, forecast the next row before
its value is available. No current or future return enters its own
forecast.

| Fixed partition | Equity labels | Crypto labels |
|---|---|---|
| Warmup 60 | 2023-02-21 to 2023-05-15 | 2024-03-29 to 2024-05-27 |
| Fit 240 | 2023-05-16 to 2024-04-15 | 2024-05-28 to 2025-01-22 |
| Later 708 | 2024-04-16 to 2026-12-31 | 2025-01-23 to 2026-12-31 |

Source pins remain equity
`94700a9478c21ccc959544774de32b658dff8b920cbdad38b258033b4d03ff6c`,
crypto `f3864f7d95d1e4d0217dbb9e64f32830d7c2fb0c412be35b2bf3732cd44800e9`.
The known generated panels were already examined in other research.
These fixed splits demonstrate chronological algorithm mechanics, not
an independently preregistered or genuinely untouched real-market test.

## Variance target, stationary grid, frozen causal path

Maintain explicit zero conditional mean and model the second moment.
Let `v0 = mean(r^2)` over the **warmup only**. Fix initial forecast
variance for the first fit row to v0. For every integer-bp
coefficient pair in the predefined grid
`alpha ∈ {0.02, 0.05, 0.10, 0.20}`,
`beta ∈ {0.60, 0.75, 0.85, 0.90, 0.95}`,
retain exactly those with `alpha+beta<1` (14 alternatives), plus
constant target (0,0). The integer restriction avoids floating
stationarity ambiguities. Variance targeting stipulates
`omega=(1-alpha-beta)*v0>0`. No continuous likelihood, fitted
conditional mean, heavy-tail density or full local/unconditional
optimality is claimed. This small grid is an explicit finite
comparison, not a universal GARCH specification.

The recursion is `h_next=omega+alpha*r_current^2+beta*h_current`.
For each of the 240 fit rows, record Gaussian quasi-likelihood
`log(h_current)+r_current^2/h_current` (constants omitted).
All 15 candidate parameters, counts, mean fit losses and next
variance are retained for each panel. Select the minimum only
within this prior fitting block, earliest candidate on exact
tie. Freeze alpha/beta/omega and carry the terminal predicted
variance into the first later row; on later rows update the state
only **after** the current realized value. Do not refit. A short,
nonpositive/unknown-variance or nonfinite stream fails instead
of replacing observations with zero or clipping. No tuning or
selection on later scores. Both generated fitted candidates sit
on their conditional grid boundary: equity alpha maximum and
beta maximum feasible at that alpha (0.20, 0.75); crypto beta
maximum feasible at alpha 0.10 (0.10, 0.85). This is a limitation
of the fixed grid, not a reason to expand it after seeing scores.

## Matched forecast economics and outcome

The existing 120-observation trailing historical and normalized
zero-mean EWMA (decay 0.94) forecasts use exact same 708 target
labels and prior-end boundaries for each panel. Compute historical
second moment with uniform preceding weights and EWMA moments with
its same normalized exponential weights, independently cross-check
the EWMA Gauss VaR formula against native output. Historical VaR/ES
use native signed empirical-tail definitions. GARCH/EWMA Gaussian
loss VaR=normal quantile × sigma, ES=normal density at quantile ×
sigma / (1-confidence), conditional approximation only. Confidence
is fixed at 95% (35.4 nominal expected hits, not a test). No
square-root-of-time extrapolation. Gaussian models can imply
unbounded losses even though a simple long return cannot be below
-100%; no bounded-market distribution claim.

Lower QLIKE, quantile pinball and joint FZ0 loss is better within
matched support. Signed loss VaR/ES, realized squared return
(noisy proxy, **not observed latent variance**), exact ordered
row scores, ES identification residual, strict hits/ties,
transitions/longest hit run and descriptive lag-one squared
standardized-return correlation are all reported. FZ0 is withheld
for the whole cohort if any ES is nonpositive, never by dropping
unfavorable rows. Loss difference and lower/higher counts compare
the exact same targets, with no independent-row significance
claim, no model selection based on later cohorts and no inference
about financial returns. Nominal tail support warnings remain
descriptive.

| Fictional panel / fixed model | Mean QLIKE | Mean pinball (fraction) | Mean joint FZ0 | Strict hits / 708 |
|---|---:|---:|---:|---:|
| Equity historical | -8.318050 | 0.001109528 | -3.769483 | 46 |
| Equity EWMA | -8.407966 | 0.001040570 | -3.857336 | 44 |
| Equity GARCH | -8.423976 | 0.001040920 | -3.893828 | 34 |
| Crypto historical | -5.182274 | 0.005214342 | -2.255923 | 41 |
| Crypto EWMA | -5.192532 | 0.004964450 | -2.304024 | 43 |
| Crypto GARCH | -5.211591 | 0.004896117 | -2.330480 | 36 |

GARCH's mean QLIKE and FZ0 are lower than the two comparators on
these generated rows. **Retain the negative/mixed result:** for
equity pinball, GARCH is slightly worse than EWMA (+0.000000351);
GARCH QLIKE is higher than EWMA in 452/708 equity and 459/708
crypto observations despite lower mean loss. FZ0 is higher than
EWMA in 525/708 equity and 584/708 crypto rows. All strict-hit ties
are zero and all variance forecasts were finite. These comparisons
do not select a winning real forecasting model or support a
performance/profitability claim; scores are conditional on this
known simulation.

## Reproduction and residual evidence gate

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src python scripts/audit_garch_conditional_review.py
```

Canonical exact **local runtime** receipt
`f474323093463724fb3e5579586ff3118e6933b1f16c0f8b42e3f03c89f74a1a`;
two byte-identical local JSON outputs SHA-256
`405f7b65c71a522532a6fdb215ab48b95e5f2a20701a1c05eb48bc84add1366f`.
Input bytes pinned exactly, numeric results self-verifying and
same-runtime repeated, not a raw floating cross-stack digest pin.
Independent scalar grid/recursion, hand Gaussian/historical tail,
current/future perturbation and prefix invariance, lag, identical
cohort, invalid input, nonpositive ES and exact repeated CLI
tests accompany the new lane.

85 distinct focused and regression checks passed: 20 GARCH-specific,
58 existing tail/risk/portfolio/transfer tests and seven checks in
two leakage modules (cost monotonicity and next-bar delay). The existing
horizon CLI ran successfully; scoped Ruff passed. The other leakage
modules require the fuller test environment and remain covered by
GitHub CI, not a new local full-suite claim.

Q205 remains **partial evidence gate**: real independently
authorized as-issued cash-flow-adjusted returns, authentic clock
and full native calendar, independent prospective freeze,
candidate rationale and dependence-calibrated model uncertainty,
crisis/stability and tail/regime evaluation remain needed. Q204's
existing joint score/ES residual evidence is strengthened on known
synthetic data, but it likewise does not certify real calibration.
No old reports, source snapshots or historical results changed.
