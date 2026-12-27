# Q157 — precision planning from matched archived CPI proxy errors

The audit requests prospective confidence-interval width and sample-size planning with dependence and a realistic development anchor. This lane improves the existing idealized AR(1) study by using the exact archived headline proxy-error cohort from [B44](financial_bls_2025_release_gap_surprise.md), not synthetic return fluctuations or the future December 2026 outcome. It is a **conditional planning sensitivity**, not a confidence interval for an observed strategy or a sample-size guarantee. The [B45 frozen plan](financial_cpi_dec2026_prospective_freeze.md) remains untouched.

## Development cohort and estimand

Use the fixed 18 contiguous matched months April 2024–September 2025, preserving the B44 prior-only release clock and withholding incomplete horizons. The B44 canonical report body is pinned to `3c251b7e07e8a1258221ebd9d977ff75175daeee45a81830db06ae3b6ba72361`. No revised data, missing release, two-month aggregate, future holdout, or market consensus values are substituted. U.S. Bureau of Labor Statistics official archive, with full factual source attribution and original transcription pins in B44.

For each matched month, define d = abs(trailing-three prior headline proxy error) − abs(persistence prior headline proxy error), in basis points of the displayed monthly CPI change. Positive favors persistence; negative favors trailing-three. Exact rational development mean is +5/27 bp, sample variance 242050/1377 bp², sample SD 13.258230750874256 bp. The descriptive lag-one autocorrelation (adjacent centered cross-products divided by all centered sum-of-squares) is −24391/87138 ≈ −0.280. Eighteen monthly observations, with overlapping trailing-three inputs, do not determine covariance, stability, tail behavior or the true effect size; the negative observed lag is not assumed for planning.

## Explicit conditional design and all cells

Hypothetical stationary Gaussian AR(1) marginal SD is known and fixed to 0.75×, 1×, or 1.5× the observed development SD; positive dependence scenarios φ = 0, 0.25, 0.5, 0.75 are deliberately stressed rather than estimated. For n consecutive supported monthly paired errors, the mean variance is σ²[n + 2 Σ(k=1..n−1) (n−k)φ^k]/n². Multiply its standard deviation by the standard-normal 97.5% quantile (1.95996) for the two-sided nominal 95% half-width under that conditional model. Search every integer n from 2 through 360. The 5/10 bp targets illustrate half/one published display increment, not economically justified equivalence margins. No power or interval coverage claim for an unknown, estimated or changing variance.

Each cell is minimum complete contiguous matched months for half-width 5bp / 10bp:

| Marginal SD multiplier | φ=0 | φ=.25 | φ=.5 | φ=.75 |
|---|---:|---:|---:|---:|
| .75 | 16 / 4 | 25 / 6 | 45 / 10 | 103 / 23 |
| 1 | 28 / 7 | 45 / 11 | 80 / 19 | 186 / 44 |
| 1.5 | 61 / 16 | 101 / 25 | 181 / 45 | >360 / 103 |

At the development SD and 5 bp threshold, independence requires 28 matched months; φ=.5 requires 80, and φ=.75 requires 186. These are 2.33, 6.67 and 15.5 calendar years **only if every monthly observation has complete contiguous support**. One stressed cell exceeds even the cap of 30 years; it is explicitly withheld, not silently capped at 360. Real gaps such as 2025 cannot be treated as contiguous; a genuinely prospective missingness and dependence protocol must be specified before inference. The mean historical error difference of 0.185 bp is not evidence of superiority, equivalence, profitable trading, or an economic target.

## Reproduction

```text
python -I -B scripts/plan_bls_proxy_precision.py --archive-2024 scripts/fixtures/bls_cpi_u_release_2024.public.json --archive-2025 scripts/fixtures/bls_cpi_u_release_2025.public.json
```

All 24 cells are emitted with at-cap width, minimum supported months or null, conditional years and width at the minimum. Two fresh CLI runs are byte-identical: canonical body SHA-256 `1c43102eac7f48c936d215e45681a6059d7ab89a39d197a766fbf015240a7ac5`, whole stdout `681c5ef7fb5b700ffa6074b72ac412ab113eb7011b95df59bfa3a07080ad5d7c`. Independent test constructs every covariance term, checks each cell's minimum and cap, and verifies all 18 actual paired errors. No new source or future outcome was used.

Q157 remains partial: the empirical development anchor and explicit precision sensitivity are improvements, but an economically defensible effect size, prospective matched population, calibrated dependence/coverage, independent freeze and authenticated historical receipts remain external. The one B45 prospective target is not a substitute for an adequate sample.

Verification at B47 base 9a946aaae1fc69c5340db1f693e2fb77658e2605: 49 passing tests in the focused precision, BLS vintage/clock/gap/prospective and existing equivalence calibration suites; Ruff clean. One existing AnyIO pytest deprecation warning. Full hosted CI not run for this branch.
