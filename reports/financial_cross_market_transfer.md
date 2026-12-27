# Financial audit B24 — frozen cross-market forecast transfer

Q133 asks for a frozen cross-market transfer experiment, rather than
pooled retraining that could mistake target-domain information for
transferability. This separate diagnostic uses only the exact existing
published, already-examined synthetic equity-sector and crypto-major
return panels. It tests methodology and chronology, not actual market
transfer, economic edge, an independently registered untouched
holdout, investable return or investment advice. The existing mixed
multi-asset panel is deliberately not an independent third domain:
its components overlap the other generated panels.

## Pinned inputs and horizon alignment

| Fixture | Exact input SHA-256 |
|---|---|
| `equity_sectors.json` | `94700a9478c21ccc959544774de32b658dff8b920cbdad38b258033b4d03ff6c` |
| `crypto_majors.json` | `f3864f7d95d1e4d0217dbb9e64f32830d7c2fb0c412be35b2bf3732cd44800e9` |

Both published 1,008-observation native files must match their exact
byte pins, their declared complete synthetic calendar (weekday vs
daily), unique asset axis and full numeric observations. The results
are dimensionless simple returns on a stipulated **common synthetic
monetary basis**, not verified base currency, native quote/FX ownership,
actual market prices, exchange sessions or real information arrival.
Do not equate a one-native-observation weekday equity horizon with a
one-native-day crypto horizon. Freeze the common weekday endpoints
from 2024-04-01 through 2026-07-01 at fictional UTC midnight.
For adjacent endpoints (a,b), independently require every native
return label in ((a,b]) and compound `prod(1+r)-1`.
Crypto Saturday/Sunday returns are included in the Monday-ending
interval, not silently discarded. Equity synthetic weekday labels
represent the corresponding close-to-close model period. Independently
reconcile the entire native interval row count and log-wealth sum
against the compounded common series, failing if any support is
missing. There are 588 common endpoints, 587 intervals, 587 native
equity and 821 native crypto observations (117 three-calendar-day
intervals). There is no missing-return renormalization.

An issue at common boundary (i) forecasts the simple compounded
return over ([i,i+1]). Under the explicitly fictional observation lag
of one hour after each closing label, the latest usable close is
endpoint (i-1); the interval ending at issue (i) is not yet known.
Use the preceding 21 common intervals ending at (i-1), with five
fixed dimensionless features: last interval return, mean of last five,
compounded last 21, population standard deviation of last 21, and
negative fraction of last 21. A weekend interval has the same
explicit start/end in both domains. Its duration is reported as a
separate score stratum. All feature/end/observation/label clocks must
align to the declared complete calendar and strictly prior feature
availability. The predictor receives a **feature-only** block with
clock metadata, no label values. Later target features can update
causally as prior observations become available without any refit.

## Fixed design, separation, and matched support

Freeze both directions, issue blocks and ridge penalty 0.1 in code
before calculating the scores. This is reproducible known-synthetic
methodology, not independently timestamped preregistration.

- Source fit issues from 2024-06-03, strictly before source freeze
  2025-07-01 00:00 UTC. All outcomes must have stipulated observation
  strictly before freeze. Purge 2025-06-30 (label not yet known).
  Exactly 280 complete source issues; no dropped training dates.
- Target calibration issues from 2025-07-01, strictly before target
  freeze 2026-01-01 00:00 UTC. Purge 2025-12-31 for the same reason.
  Exactly 131 target calibration issues. No target value from this
  block or later can enter the source-only fit.
- Fixed later target evaluation issues 2026-01-01 through 2026-06-30,
  labels complete by fictional reporting cutoff 2026-07-02.
  Each direction has 129 identical issue intervals, 103 one-day
  and 26 three-day. All models use identical target asset/issue
  outcomes: 1,290 crypto-target and 1,032 equity-target rows.

Ridge minimizes mean squared label error plus `0.1 * sum(beta²)`
with unpenalized intercept. Fit means/population scales, response
mean and slopes from the source block alone; degenerate features
reject. Verify the normal equations independently and record exact
feature/model/training digests. Transfer the fitted source scaler,
intercept and coefficients unchanged to the other market's prior
features. Separately report:

1. Zero return.
2. Frozen per-asset prior target calibration mean.
3. Source-only ridge, zero-shot prediction.
4. Source-frozen predictions plus a single prior-target calibration
   residual-mean intercept correction; still no slope/scaler refit.
5. Independent target-only ridge, trained solely on the same pre-
   evaluation target calibration block.

No source plus target pooled retraining, target evaluation tuning,
outcome-based model selection or reused actual holdout. Each
prediction digest binds the feature-only target issue support. Score
equal-weight assets within issue then equal-weight issues; report
same-support RMSE, MAE, signed prediction-minus-realization bias and
directional accuracy (including exact zero). Report paired date-level
mean squared loss differences, lower/equal/higher issue counts, and
every fixed issue month and one-/three-day support; no iid significance
claim on correlated assets and overlapping histories. This is a
forecast loss comparison, not P&L, liquidity, costs, or a promise of
economic benefit.

## Generated results: preserve negative transfer

All numbers are fictional forecast errors, in basis points of simple
return, not realized returns or profit. Smaller RMSE is better.

| Fixed model | Equity → crypto RMSE | Crypto → equity RMSE |
|---|---:|---:|
| Zero return | 675.7081 | 84.5093 |
| Prior target asset mean | 680.4385 | 85.1331 |
| Source-only ridge zero-shot | 685.5318 | 205.9458 |
| Source-frozen + target prior intercept | 692.7717 | 114.5167 |
| Target-only ridge | 687.8166 | 96.8553 |

Zero return wins on this fixed synthetic later block in both
directions. Equity→crypto source-only still beats target-only ridge
but is worse than zero and the prior target mean. Crypto→equity
source-only has much larger bias and error; the prior-only target
intercept correction reduces the error but remains worse than zero.
The other direction's correction worsens the error. Source-only
minus zero-return paired mean squared loss is +13,372.37 bp²
(49 lower-loss, 80 higher-loss target issues) and +35,271.84 bp²
(15 lower, 114 higher), respectively. These are descriptive
fixed synthetic results, not evidence that the same ordering
applies in markets. No winning model is chosen.

The complete source model hashes are:
- Equity: `8b189929a7925a40da89fa1958f19de442a7b91a43e628849bec1e9fede3c8b6`
- Crypto: `fdffd581f1d8b0343878f04d332dbcfe6252424cb77301d5875b06f8bf08dccf`

```bash
PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python scripts/audit_cross_market_transfer.py --format markdown
PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python scripts/audit_cross_market_transfer.py --format json
```

Exact local repeated output canonical receipt
`fc71e630561b1dea2109a010b40421d29dfbfc6437b3186048a8986eb84bb071`,
JSON byte SHA-256
`2b878e604104f776f690a5a2868ea9198702de4ead6ee44798461bd12a55ccc5`.
Floating model/receipt repeat is verified in this environment;
different numerical stacks require explicit reproducibility review,
not silent receipt replacement. Generated report outputs remain
local; source code and aggregate documented results are committed.

137 distinct focused checks passed: 136 combined transfer, expected-return
robustness, covariance sensitivity, benchmark-mandate, regime and all
six leakage tests plus an explicit negative-transfer regression.
The 21 final focused checks cover native weekend products, missing
intervals and prescribed training observations, fixed feature formula
and clocks, strictly purged freeze boundaries, independent augmented
least-squares slopes, feature-only prediction, target feature/label
and source-future perturbations, matched support and partition
reconciliation, input pins, exact CLI receipt repetition and both
output formats. Scoped Ruff passed.

Related Q208 traceability: the existing B17 [covariance sensitivity
report](financial_validity_milestone_b17.md) already provides a
predeclared 50% positive-correlation PSD blend and a separate 1.25×
volatility stress on 12 fixed synthetic dates, with the analytic
marginal-preserving stress and hostile non-PSD checks rerun in the
combined suite. Q208 stays partial because the stipulated matrices
do not calibrate real crisis correlation or establish prospective
protection. No duplicate stress model was introduced.

Q133 now has a working, causally separated synthetic transfer
methodology and documented negative comparisons. Retain
`partial_evidence_gate`: actual separately authorized asset-class
inputs with authentic feature availability, explicit comparable
currency/return units, real native session calendars, independently
frozen source/target outcomes, economic evaluations and transfer
stability remain unverified. No actual transferability claim.
