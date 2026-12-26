# Fixed CFTC OI interval comparison: 2023-only calibration

## Research scope and predeclared method

Prior CFTC OI point-model work (original ridge and negative incremental Treasury slope result) has already examined 2019–2026. This study adds a distinct benchmark question: are fixed uncertainty intervals around simple zero-change, persistence and original ridge centers narrow enough and sufficiently calibrated on later previously examined OI labels? It does not change feature sets, select a new model, claim genuine prospective test data or forecast financial return. Existing OI methods have fixed point baselines and no comparable OI interval calibration. The exact design was specified before this extension's first numerical run; it is not historical preregistration.

Use the original fixed model and revised training identity guard, same exact six-Tuesday chain, lag8 proxy, 2019–22 original ridge training and 2023 calibration only. Both zero and persistence centers need no fit. Treasury slope is not included after its earlier negligible/negative result. The original native baseline receipt is independently reconstructed from actual private sources and must match SHA-256 3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075. The negative macro extension SHA b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52 is a development reference only, not an input model or tuning operation. The underlying actual CFTC historical/current source bridge SHA 6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d and native source admissions remain unchanged. [Official historical TFF source](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm) and [CFTC terms](https://www.cftc.gov/WebPolicy/index.htm) are the source references; local conditional research rights, no redistribution.

For code c and fixed center policy m, construct the 2023 absolute residuals |y_i - p_i|, where y is the original quantized OI weekly percentage-point change (10,000 ticks per percentage point). Choose a single fixed symmetric radius for each code and policy using sorted calibration residual at the one-indexed rank ceil(0.9*(n+1)), n calibration≥20. The interval for a later point center p is [p−radius,p+radius]. No calibration from later labels, no threshold choices after observing results, no re-fitting for intervals. Nominal target 90% is descriptive; residual dependence and regime change mean exchangeability is not established and no conformal or other coverage guarantee is claimed. 2023 was already used as an untuned diagnostic earlier; later 2024–26 were also already examined.

The target, center and radius are exact integer ticks. Endpoints are inclusive. Report coverage fraction; miss counts below/above; width; and fixed interval score at alpha=0.10:

    score = width + 20 * max(lower − y, 0) + 20 * max(y − upper, 0).

Lower endpoints at/below minus 100 OI percentage points are separately counted; no clipping, no claim to satisfy the physical positive-OI target domain. This is a naïve unconstrained interval baseline, not price returns or an OI distribution model. No interval/point forecast rows or fitted coefficients exported. The score is proper for an interval point-functional under usual conditions but descriptive here. Comparisons use exact identical per-contract, four-contract common and three-core common later labels. The original point MAEs and support counts are independently reconciled against the pinned prior result. Fixed quarterly conditional coverage ranges include only quarters with at least five target dates; sparse quarter counts reported separately. No inference p-values, no statistical test of coverage or model ranking.

## Actual calibration

All four contracts have 46 exact 2023 calibration labels, fixed rank43. Each calibration set has 43/46 in-sample covered residuals under every center (same rank, no ties at threshold); not out-of-sample coverage. Training counts 197,197,82,197 by code order. Micro Bitcoin code 133742 has short training and later identity/chain limitations already described in original evidence.

| Code | Zero radius (ticks) | Persistence radius | Ridge radius |
|---|---:|---:|---:|
| 099741 | 65096 | 85455 | 67253 |
| 133741 | 183835 | 193406 | 173386 |
| 133742 | 420807 | 594521 | 458846 |
| 13874A | 167536 | 199018 | 168843 |

These large absolute uncertainty radii are not price risk or percentage investment returns. Example: 420807 ticks = 42.0807 OI percentage points symmetric radius, not a demonstrated tradable price movement.

## Actual 2024–2026 combined previously examined period

Exact four-contract common n125, core n148; per-code n148,148,125,148. Later annual common all-four/core counts 2024 53/53, 2025 31/46, 2026 partial 41/49. All three centers calibrated once and unchanged. Coverage inclusive counts and mean interval score in ticks (exact fractions retained in receipt):

| Code | n | Zero covered | Persistence covered | Ridge covered | Ridge interval-score total minus zero score |
|---|---:|---:|---:|---:|---:|
| 099741 | 148 | 134 | 129 | 136 | +312852 ticks |
| 133741 | 148 | 146 | 132 | 147 | −3259404 ticks |
| 133742 | 125 | 103 | 95 | 110 | −12942530 ticks |
| 13874A | 148 | 133 | 125 | 133 | +208272 ticks |

All three center policies miss the nominal 90% target for micro Bitcoin (zero 82.4%, persistence 76%, ridge 88%). The micro Bitcoin persistence interval width is 1189042 ticks = 118.9042 OI percentage points and 10 evaluated lower endpoints are at/below −100 percentage points; a real domain-aware study would require a separately predeclared method rather than adjusting these outputs. Ridge interval score is lower than zero on two of four codes, and higher on two (099741 and 13874A). In 2026 micro Bitcoin, ridge covers 40/41 compared with zero 39/41 yet its total interval score is 824218 ticks higher. Coverage alone is therefore insufficient, and there is no universal winning policy. Persistence combined interval score is worse than zero on all four codes. Combined ridge quarter coverage minimum for micro Bitcoin is 5/7 among quarters with at least five observations. The 2024 micro Bitcoin ridge covers only 42/53 despite nominal target. These shifts are not formal statistical tests. Do not label any model guaranteed calibrated, select one after seeing outcomes, or promote as a live signal.

## Reproducibility and delimitation

Existing full QuantAI environment; no added dependencies, free local actual source files only. Parent output directory must exist. Default no overwrite.

    python -I -B scripts/audit_cftc_oi_interval.py --historical-source-dir "C:\private\cftc-multiyear-private" --cftc-source-dir "C:\private\cftc-current-private" --receipt "C:\private-output\cftc-intervals.json"

Independently repeat under a new output name or add --verify-sha256 with exact trusted digest to recompose and compare an existing aggregate. Two actual receipts match exactly, 74155 bytes SHA-256 927b051e71e4fa6c38d28dec26baf410d9a5631f4d3af0da4271aa08e4751229, inner canonical SHA-256 69dc9a5a20371d6e8cd75cef769fa574fbc9d98021046559c9f5af3060c342d5. Explicit actual source recomposition verified. Twenty-two focused tests and repository-config Ruff passed. Latest captures do not prove genuine prior release times, no return prediction, no financial action, no commercial rights clearance.

## Eight acceptance criteria

1. M1985: Inspect prior point-model methods, predeclare distinct fixed interval baseline policies and nominal target without new predictor selection.
2. M1986: Independently reconstruct actual native prior baseline receipt and source lineage, verify exact original cohort identity and training support.
3. M1987: Strict 2023-only residual calibration rank, minimum counts, exact integer ties and no later recalibration.
4. M1988: Fixed-center interval score arithmetic, inclusive coverage, width and separate lower-domain limitation.
5. M1989: Exact same later per-code/core/four-common comparison and independently reconcile original point MAEs.
6. M1990: Per-year and pooled descriptive counts/score fractions; fixed conditional quarter ranges and sparse-quarter flags.
7. M1991: Actual undercoverage, wide intervals and mixed comparative score results, no guarantee or tuning response.
8. M1992: Aggregate-only no-overwrite offline command, independent exact actual replay, tests and documentation.

No spending, new download, raw redistribution, checkout edits, deployment, actual orders or live forecasts occurred.
