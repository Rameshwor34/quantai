# Financial audit B18 — expected-return estimation error

Q186 asks for expected-return shrinkage and robust allocation with
a declared prior and out-of-sample evaluation. This research-only path
does not estimate an actual investor's return expectation or imply
profitability on an unseen market.

## Fixed estimation and uncertainty model

Every target uses a complete declared UTC prior return calendar and
observation receipts strictly before its decision. The prior must give
an exact asset-labelled vector of common-currency arithmetic
per-observation simple-return means, an explicit description, receipt
SHA-256 identifier and prior observation time before the decision.
These declared claims are not independently authenticated.

Let sample mean be m, stipulated prior be p, shrinkage intensity
lambda in [0,1], and mu = (1-lambda)m + lambda p. Let C be the
prior-only Ledoit–Wolf covariance in squared per-observation return
fractions, n_eff a stipulated positive effective sample count not
greater than the number of prior observations, and k the stipulated
nonnegative ellipsoid radius. The model uncertainty set is

    {mu + C^(1/2) u / sqrt(n_eff) : ||u||_2 <= k}.

The worst modeled portfolio mean is mu'w - k sqrt(w'Cw/n_eff).
An explicit adverse mean vector independently reconciles the support
function. Reject sets whose marginal lower endpoints include
economically impossible arithmetic simple-return means below -100%.
Even full shrinkage does not assert the prior is certain: the
stipulated model uncertainty scale remains separate from shrinkage.
The radius and n_eff are scenario parameters, not measured confidence
coverage, independent sample count or a calibrated forecast.

Subject to fixed full-investment long-only box bounds, maximize

    mu'w - (gamma/2) w'Cw - k sqrt(w'Cw/n_eff),

with gamma a declared nonnegative risk-aversion term in
per-observation objective units. Scale the convex objective
numerically, solve with CLARABEL and require optimal (not inaccurate)
status, independent finite weight-box and objective reconciliation,
and comparison to equal-capital feasibility. A second declared solver
numerical tolerance is allowed only with the same independent
constraint/objective thresholds; no economic limit is relaxed.
Constant objective has a labeled equal-weight witness. The adverse
mean construction, covariance and numerical solution are
mathematical model evidence, not actual execution.

A fixed policy, prior, lookback, cadence, shrinkage, radius, effective
count and bounds are chosen before later-block evaluation. No method
is switched because a competitor performs better. Evaluate predicted
fixed-target arithmetic mean separately from the later fixed-target
block mean, reporting mean absolute and signed block forecast errors.
The costed NAV uses the existing different, drift-aware,
self-financing allocation replay; also report the same frozen targets
at zero modeled cost. Costs are stipulated proportional friction,
not actual fees, spreads, impact, capacity, taxes or trades.

## Fixed synthetic later-block comparison

```sh
PYTHONPATH=src python scripts/audit_expected_return_uncertainty.py --format markdown
PYTHONPATH=src python scripts/audit_expected_return_uncertainty.py --format json
```

Reuse the exact SHA-256-verified existing published synthetic panels,
first 300 observations, common 120-observation warmup, six subsequent
30-observation decision blocks (180 later observations), fixed
long-only per-name box [0,0.4], risk aversion 10, n_eff 30,
stipulated zero common-currency prior dated before the calendar,
declared synthetic clock offset 12 hours and 10 bps proportional
friction. Five fixed configurations are all evaluated on the same
later date grid: equal capital, minimum variance, sample mean
(lambda=0,k=0), 50% mean shrinkage (lambda=.5,k=0), and the shrunk
robust model (lambda=.5,k=1). The source is already known synthetic
data, explicitly **not** an untouched/registered holdout or genuine
real-market OOS evidence. No historical campaign, trial log or
holdout is reopened; this is a separate exploratory model witness,
all 15 panel-policy configurations reported, no winner selected
or significance claimed.

Each cell below is (mean absolute fixed-target block forecast error in
basis points per observation; costed hypothetical total return over
the matched 180 later synthetic observations). Neither quantity is a
real-market outcome or a recommendation.

| Fixed method | Crypto-major synthetic | Equity sector synthetic | Multi-asset synthetic |
|---|---:|---:|---:|
| Equal capital | 96.76 bp; 10.07% | 13.16 bp; 14.54% | 37.63 bp; 15.51% |
| Minimum variance | 68.87 bp; 30.24% | 12.47 bp; 15.48% | 12.31 bp; 21.30% |
| Sample mean | 70.09 bp; 51.47% | 14.77 bp; 14.97% | 30.56 bp; 7.94% |
| Shrunk mean | 61.83 bp; 42.58% | 10.12 bp; 14.64% | 14.42 bp; 13.88% |
| Shrunk robust mean | 61.61 bp; 39.85% | 10.36 bp; 15.28% | 11.21 bp; 18.79% |

All matched simulated paths were complete. The robust method did not
uniformly improve both metrics: for example, sample mean had higher
simulated crypto-major terminal gain, and the minimum-variance method
had higher modeled multi-asset gain. Shrunk point mean had slightly
lower equity-sector forecast error than shrunk robust mean. These
negative counterexamples are retained rather than claiming the
robust method is universally superior. The crypto observations are
existing synthetic research data, not a trade or mining operation.

The canonical generated receipt for this fixed model comparison in
this runtime is `32b6beb7cea3922f7427d540be3b9b03e9c8553301d61b68f62c80d73d9d57c2`.
No return rows are written by the report. Real authorized as-of total
returns, credible prior/effective-sample/uncertainty calibration,
genuine prospective OOS and practical economic evaluation remain
outstanding.

95 distinct focused checks passed (94 combined, one additional lower-bound
uncertainty-set check; all 19 new expected-return tests passed on the
final source), including independent ellipsoid and two-asset grid
witnesses, prior/clock invalid inputs, constant-objective handling,
cutoff perturbation/truncation, identical later synthetic evaluation
blocks and all six leakage files. The full synthetic JSON receipt
reproduced byte-for-byte. Ruff passed for all new Python modules.
