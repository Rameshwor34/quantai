# Financial audit B33 — joint Treasury/dollar reference shocks and correlation

Q217 asks for structurally coherent joint factor scenarios with explicit
correlation evidence. B32 added actual archived two-tenor Treasury changes.
This extends that private retrospective source review to the previously
captured official [Fed H.10 nominal broad dollar index](https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm) plus the pinned [Treasury archive](https://home.treasury.gov/interest-rates-data-csv-archive/).
No new data collection. Both are current-method/current-capture published
reference series, not same-instant executable markets, known historical
as-issued vintages, actual FX positions or a calibrated portfolio model.
H.10 is a trade-weighted nominal index, not a bilateral FX quote. Retain
the existing [H.10 method/rebase and source-receipt rules](fed_h10_broad_reference_guide.md)
and B32's [fixed historical window design](financial_historical_curve_scenario_review.md).

## Exact source and same-date shock contract

The full native archive receipt and source file pins are checked using
existing Treasury admission and H.10 bounded HTML parser, receipt and
January 2006 rebase check. H.10 explicit ND remains missing, no source
level is invented. Use both source families on exact common date
labels. Date matching is not proof of synchronized market clocks.
For each of the same four B32 windows, separately combine:

- 2Y and 10Y **annual nominal yield deltas in basis points**;
- higher broad dollar index means USD appreciation;
  change = `10000*(index_ticks(date)/index_ticks(start)-1)` in bp
  of simple **index change**, exact rational, not an FX execution rate.
- Fixed B32 signed rate sensitivities per +1bp plus separately
  stipulated USD-reference-index sensitivities (+150, -150, +100
  USD minor units/bp for respectively the long-end, short-end and
  twist fictional profiles). Apply `sum(signed_sensitivity_i * shock_i)`
  on the same coherent date vector. Independently reconcile the
  alternative two-rate level/slope decomposition plus the index
  factor; level/slope and the original 2Y/10Y are never summed twice.
  Same fictional reference NAV as B32. No actual portfolio sensitivity,
  holding-return, cash settlement or trade claim.

All endpoint values must be supported, and each conditional path
calculation uses the union of Treasury source rows (including
incomplete fields) and H.10 numeric rows. H.10 ND with no Treasury
source row is separately counted, not imputed; a one-sided source
label or incomplete factor withholds the path extremum even if the
endpoints support a separate mapping. No asynchronous factor
maximum or missing-row interpolation. The fixed local linear domain
is ±300bp for each CMT movement, ±1000bp for the index change.
This is only a linear approximation; no cross-asset portfolio
valuation, crisis replay or forward probability.

## Prior descriptive dependence, not a joint distribution

Choose four fixed earlier blocks relative to the named stress windows:
2006–2007, 2016–2019, 2020–2021, 2022. These are chronological
source-date blocks in already captured histories, not prospective
fit periods, independent observations or clean out-of-sample tests.
Later stress exposures and outcomes cannot choose their rows.

Generate each block's full weekday-label axis, including potential
holidays. For **consecutive weekday-label endpoints**, first insist
on all three numeric values at both endpoints. No bridging missing
weekday or ND; missing start, end and both counts reconcile to each
candidate count. Keep one-calendar-day and three-calendar-day
(Friday to Monday) changes strictly separate; neither is asserted a
market session count. Same-label close times may differ between
sources. Input shocks for covariance, unlike the exact-rational
stress mapping, are half-even quantized to 1/10000bp integer ticks.
Compute exact sample covariance
`(n*sum(x_i*x_j) - sum(x_i)*sum(x_j)) / (n*(n-1)*scale^2)`
using the three factor series on each full paired support. Check
every diagonal, principal 2x2 determinant and full 3x3 determinant
nonnegative in exact rational arithmetic (PSD Gram witness).
Report means/covariance with exact fractions; separately standardized
correlations are rounded twelve-decimal display strings, undefined
for degenerate variance. No correlation is forced to zero, no
inference from missing/asynchronous intervals, no re-estimation on
favorable later outcomes. The rounded correlation display is not a
PSD certificate. Do not use any matrix as a calibrated crisis
distribution or infer a structural/causal relationship.

## Actual private source validation

Two identical read-only evaluations of the actual pinned local
source captures produced canonical receipt
`0e04cc3b3d5b5ee31935d1879619fdbf01e81439f40681b5c91c46b3404cef1a`.
The H.10 current-method rebase check passed. No source data was
copied into the checkout. A separate standard-library CSV and HTML
table parser checked both source hashes, exact endpoint shock
vectors, all 12 fixed exposure endpoint values, all 9 supported
joint path extrema and all eight paired correlation matrices via
independent centered-value float arithmetic (tolerance 1e-10).
No raw source rows or quote levels emitted; numeric source-derived
shock/correlation/outcome values stay private. Counts below are
aggregate source support only.

| Stress window | Union source labels | Complete three-factor labels | Endpoint supported | Full observed path |
|---|---:|---:|---|---|
| 2008 | 21 | 21 | Yes | Yes |
| 2020 | 22 | 22 | Yes | Yes |
| 2022 | 115 | 114 | Yes | **Withheld** |
| 2023 | 9 | 9 | Yes | Yes |

The 2022 path has one H.10 numeric label without a complete matched
Treasury row; B32's two-factor supported path cannot be silently
reused as a three-factor result. Three H.10 ND/no Treasury-row
labels are separately counted. No candidate joint shock exceeds its
stipulated domain in these windows. All 12 endpoint mappings but
only 9 path minima are supported. Preserve negative/mixed outcomes
as part of the private receipt; adding the dollar factor does alter
the fictional exposure comparisons and is not merely a decoration.

| Prior block | 1-day candidate / supported / withheld | 3-day candidate / supported / withheld |
|---|---:|---:|
| 2006–07 | 416 / 390 / 26 | 104 / 90 / 14 |
| 2016–19 | 833 / 767 / 66 | 209 / 171 / 38 |
| 2020–21 | 418 / 389 / 29 | 104 / 87 / 17 |
| 2022 | 208 / 196 / 12 | 51 / 41 / 10 |

All eight exact covariance PSD checks passed. Total 1,742 supported
one-day and 389 supported three-day changes, never pooled or
annualized. The private correlation signs/magnitudes differ across
blocks and elapsed-day strata; no invariant rate/dollar correlation
or claim of future crisis calibration. The source files and private
full derived receipt remain local, with no rights expansion.

## Reproduction and remaining gate

```sh
PYTHONPATH=src python scripts/audit_historical_joint_factor_review.py --source-dir PRIVATE_PINNED_TREASURY_FOLDER
```

The default H.10 directory is `fed-h10-broad` inside the supplied
local pilot folder; if the already admitted captures are stored
separately, specify `--h10-source-dir PRIVATE_PINNED_H10_FOLDER`.
No download. Exact local code was evaluated read-only in memory
with the native pinned reader functions on the older laptop
checkout; no changes made to source files or local tracked code.
67 distinct local focused and regression tests passed (13 new
joint-factor tests, 54 existing Treasury/curve/H.10 tests);
all final focused tests reran after explicitly separating the
source directories. Scoped Ruff passed.

Q217 remains **partial evidence gate** (and Q210 is supplemented).
Actual retrospective three-factor reference stress/correlation is
now separately evidenced with explicit observation support.
Still needed: authentic synchronized as-issued historical
vintages, actual current exposures, independently verified FX,
credit, equity and other asset factors, broader joint tail,
regime or stress calibration, defensible causal structure,
nonlinear valuation and liquidity, prospective out-of-sample
evidence. No exact crisis replication or licensed commercial
distribution is certified. Existing outcomes and raw sources
remain untouched; no actual portfolio P&L or investment advice.
