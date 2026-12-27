# Financial audit C1 — prospective economic precision planning

Q157 (sample-size planning), Q144 (nonrejection is not equivalence),
and Q152 (economic relevance). This is **design arithmetic only**;
the historical H1 result stays unchanged. No outcome data or new
holdout was inspected. The illustrative margin is not a preregistered
market-study margin, and no real experiment has been registered.

Use paired per-session *net* return differences, in basis points,
on the same base currency and economic exposure. Let the explicitly
stipulated positive marginal standard deviation be sigma, true mean
gap mu strictly inside the proposed practical margin +/- delta, and
nonnegative stationary AR(1) correlation phi. The existing exact
finite-sample mean-variance function gives

    Var(mean) = sigma^2 * [n + 2 sum_{k=1}^{n-1}(n-k) phi^k] / n^2.

For known stipulated variance and Gaussian mean, a central
(1-2 alpha) normal interval is contained in the open equivalence
margin only if the sample mean lies strictly between
-delta + z_(1-alpha) SE and delta - z_(1-alpha) SE.
The probability of that event is the model CDF difference, zero
if the interval is empty. This is an idealized TOST planning
calculation, not a calibrated real-finance confidence procedure.
The tool finds the smallest n reaching the requested power,
or withholds n when the specified session cap is insufficient.
It reports all specified volatility/correlation/interior effect
cells and the ordinary two-sided CI half-width. Dependence
parameters and margin must be set from economic justification
and independent development data before any evaluation outcomes
are opened. No automatic data retrieval, parameter estimation or
opportunistic sample-size changes.

Illustrative command (entirely stipulated parameters):

    python scripts/plan_financial_precision.py --margin-bp 5 --sd-bp 50 --ar1 0 .6 --true-gap-bp 0 2.5 --alpha .05 --power .8 --max-sessions 10000 --sessions-per-year 252

| Stipulated phi | Stipulated mean gap (bp/session) | Minimum sessions under model |
| --- | ---: | ---: |
| 0 | 0 | 857 |
| 0 | 2.5 | 2474 |
| 0.6 | 0 | 3424 |
| 0.6 | 2.5 | 9891 |

A proposed 18-month holdout is therefore not automatically capable of
supporting a narrow equivalence margin. These numbers are examples
under a Gaussian known-variance model, not estimates of actual market
volatility, dependence or power. No new financial result.
Thirteen focused tests passed (including the existing synthetic
calibration); the IID null interior cell has a separate analytic
oracle and small-cap infeasibility is explicit.

Before changing Q144's blocked state: select one legally usable new
cohort with actual dated total returns, costs and matched financing
basis; prespecify the exact strategy/comparator, net economic estimand,
practical margin and family; justify dependence independently and
calibrate realistic error/power; independently timestamp and lock
the protocol and holdout access; only then evaluate once. Existing
[preregistration](preregistration.md) and negative historical results
are not rewritten. Q157's planning interface exists, not a real
trial-specific precision determination.
