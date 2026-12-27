# Financial audit B17 — covariance regimes and estimation-window stability

Q187 asks for prior-only shrinkage, regime sensitivity and stress
matrices; Q188 asks for frozen 60/120/252-day horizons and reporting
holdings stability under plausible alternatives. The existing four
covariance estimators and independent box-simplex minimum-variance
certificate are reused, not replaced. This is a descriptive prior-only
model comparison, not a future-regime forecast or investment outcome.

## Common decision clock and frozen horizons

Every decision requires a declared complete UTC expected return calendar
for exactly its longest preceding window and a separately supplied
observation timestamp strictly before the decision for each return.
Common-currency simple total returns, periods per year and the weight
box are explicit declared assumptions. The shared B14/B16 prior-only
admission checks reject missing dates or late receipts rather than fill.
The default fixed windows are 60/120/252 observations. Each shorter
window is the trailing subset of the same longest admitted history and
ends on the same prior observation. The rolling comparison freezes
the common decision start and cadence before it computes targets.
No realized return on or after that decision is used in that review.

Fit a Ledoit–Wolf covariance in each window and derive its independently
certified long-only minimum-variance target under the same bounds.
Record each training start/end, sample size, receipt clock, covariance
conditioning, target and numerical certificate. For every pair of
windows report half-L1 target distance, maximum name weight change,
overlap and volatility difference measured using the **same** longest
window Ledoit–Wolf covariance. Also report risk under each target's
own estimated covariance and a fixed reference allocation under each
window, so a change in the target is not conflated with a change in
the covariance used to score it. The half-L1 target distance is not
executed turnover, impact, or realized trade cost. No window is
selected by realized performance.

## Covariance and regime sensitivity

At the same decision and on only that longest prior sample, compare:

- the existing sample ddof=1, native Ledoit–Wolf, diagonal, and
  fixed eigenfloor estimators;
- separate Ledoit–Wolf matrices on non-overlapping chronological
  early and late halves with equal sample counts (if odd, omit just
  the middle observation from the half comparison);
- the existing worst-equal-capital-row reweighting, now reused by both
  the ES scenario and covariance model. Repeated rows are explicitly
  counted as duplicates, not additional independent observations.
  Their weight is a hypothetical sensitivity, not an event probability;
- a stipulated correlation stress and a separate joint volatility
  and correlation stress.

If C is the longest-window Ledoit–Wolf covariance, D is its vector of
marginal standard deviations and a is a declared blend in [0,1],
C_stress = m² [(1-a) C + a D D']. This is a PSD convex combination
scaled by m², with original marginal variances preserved when m=1.
A positive-correlation blend and volatility multiplier are stipulated,
not estimates of future behavior. Covariance inputs are normalized by
their own scale and checked for relative symmetry/PSD; no invented
absolute diagonal ridge is added.

Use the same fixed reference weights (default: longest-window
Ledoit–Wolf minimum-variance target; a supplied reference may be
outside the target box and is explicitly flagged) on every matrix.
Report fixed-reference volatility, variance, ratio and change vs
baseline, covariance Frobenius shift and conditioning. Separately
compute feasible scenario-specific diagnostic targets and their risk
under the common reference covariance and weight distance from the
baseline target. These are hypothetical alternatives, not ordered
trades or a selection rule. If an optional scenario optimizer cannot
reconcile its candidate, its target is withheld rather than
substituted. Zero baseline risk makes a relative ratio undefined;
zero risk is not evidence of protection.

## Reproducible synthetic witness

```sh
PYTHONPATH=src python scripts/audit_covariance_sensitivity.py --format markdown
PYTHONPATH=src python scripts/audit_covariance_sensitivity.py --format json
```

This CLI verifies the byte digests of all three already published
synthetic panels. The frozen comparison uses the first 252 observations
for the first decision (position 252), then exactly three additional
decisions every 30 observations; windows [60,120,252], weight box
[0,0.4], eigenfloor 1% of mean sample eigenvalue, prior tail fraction
20%, stipulated 50% correlation blend, separate 1.25x volatility
multiplier, stated synthetic observation clock label+12 hours and
fictional common USD model unit. There are 12 common decision reviews
and nine explicit covariance scenarios per decision. Existing
published synthetic data are not a genuine untouched holdout, and
the overlapping windows are not independent samples.

| Existing synthetic panel | Mean 60/252 half-L1 target distance | Max 60/252 distance | Mean correlation-stress fixed-vol multiple | Mean joint stress fixed-vol multiple |
|---|---:|---:|---:|---:|
| Crypto-major synthetic | 17.8819% | 22.0543% | 1.1815x | 1.4769x |
| Equity sector synthetic | 29.3402% | 41.4551% | 1.0188x | 1.2735x |
| Multi-asset synthetic | 15.4474% | 17.0974% | 1.1669x | 1.4586x |

All 108 scenario diagnostic targets were feasible within their declared
box and independent certificate tolerances. The synthetic equity
window sensitivity can be large without implying any actual
portfolio trade. The crypto synthetic comparison is model-only,
not trading or mining. The detailed JSON includes fixed comparison
dates, matrix/target diagnostics and canonical SHA-256; the exact
generated receipt in this run was
`b483bcce6a3946b81674053d198926820df378e9560ad9b7e481876890eb354f`.
No return rows are written to the report. The report is scoped to
the fixed synthetic comparison, not to real source rights or performance.

149 distinct focused tests passed (143 combined, six additional
existing robust-allocation tests), covering analytic stressed covariance,
PSD and invalid assumptions, fixed reference risk, regime halves,
exact prior tail duplication, common-date frozen horizon targets,
calendar/observation failure, zero risk, future perturbation/truncation,
all three pinned panels, B14/B16 and all six leakage checks.
The B16 risk-budget synthetic JSON report reproduced exactly byte for
byte after extracting the shared scaled covariance certificate.
The earlier ES scenario construction and existing four-estimator
covariance regression passed. Historical public files, prior trial
logs, and holdouts are unchanged. Real authorized covariance inputs,
actual investor mandates, prospective evaluation, and calibrated
future regimes remain external.
