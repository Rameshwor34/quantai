# Financial audit B16 — explicit investor risk budgets

Q185 asks for marginal contribution, budget deviations and feasible
alternatives rather than assuming equal capital allocations imply equal
financial risk. This is a new offline model comparison. No actual
investor mandate or return-source clearance is inferred.

## Risk attribution

For long-only unit weights w, explicit nonnegative target risk shares b
(sum b = 1) and a positive-semidefinite covariance C, define
v = w' C w and volatility s = sqrt(v). Marginal variance is 2 Cw;
component variance is w_i (Cw)_i, half the weight-times-variance
gradient. Marginal volatility is (Cw)_i / s, and component volatility is
w_i (Cw)_i / s. The signed risk share w_i (Cw)_i / v sums to one, and
the deviation from the stipulated budget is the share minus b_i. Report
each asset's capital weight, target share, modeled signed share,
deviation, marginal and component risk, and aggregate L1/maximum absolute
budget deviation. Negative contributions reflect modeled hedging effect
and are not clipped; risk shares are not a probability distribution.
A coordinate gradient is not a mandate-feasible trade or a causal
prediction of a purchase's effect. An exactly zero or numerically null
total risk means relative shares and the volatility gradient are
undefined (null in JSON), never an invented equal split.

The new path reuses the existing Euler/spectral decomposition and checks
signed contribution sums against separately calculated volatility/variance.
Covariance is scaled relative to its own entries before PSD and symmetry
checks; no absolute variance jitter is used. Numerical range violations
are rejected. The review uses one common annualized Ledoit–Wolf
covariance estimated from a complete declared prior return window.
The shared explicit UTC return-clock gate is also used by the B14
benchmark mandate; point-in-time source claims are not independently
authenticated. Input common base-currency total returns, calendar and
annualization frequency remain declared assumptions.

## Positive risk-budget solution and alternatives

For strictly positive b and well-conditioned positive-definite C, solve
the convex scaled-positive-domain model

    minimize 0.5 x' C x - sum_i b_i log(x_i),  x > 0.

At the unique unconstrained minimizer, x_i (Cx)_i = b_i; normalizing
x to w gives the positive budget's risk-share allocation. Damped Newton
uses the gradient and Hessian and checks the independent component
equations. A solver result only counts as matched when the independent
risk-share deviation is within 1e-7 in share units.

If the unconstrained solution is outside the requested per-name
long-only box, retain its numerical residual for transparency and solve
the same convex log objective with homogeneous constraints
lo sum(x) <= x_i <= hi sum(x). Recompute the stationarity, complementarity,
radial, objective and weight-box residuals independently. A bounded
candidate is feasible within numerical tolerance, not a proof that it
achieves the budget or minimizes distance between risk shares.
The unique equal-weight box is handled explicitly. If a numerical solve
fails, covariance is singular/ill-conditioned, or a requested risk share
is zero, the positive solver is withheld instead of inserting a ridge
or returning an arbitrary fallback. Descriptive diagnostics still work
for supported signed/zero budget cases.

Compare a stipulated reference allocation (which can violate the new
bounds, visibly marked reference only), equal capital, ordinary HRP
with explicit box projection (not a constrained HRP optimum), independently
certified minimum variance, and the positive-budget candidate.
All alternatives are evaluated on the same prior shrinkage covariance.
A causal plan freezes its named policy, budget, window, base-currency
and box before its evaluation schedule; it uses the existing hypothetical
self-financing cost replay. An unavailable fixed method stops rather than
choosing an alternative based on realized performance. Real holdings,
broker fills, minimum lot sizes, trade capacity, taxes and transaction
frictions beyond the existing simple replay are not established.

## Reproducible modeled evidence

The offline CLI accepts a bounded, explicit local JSON scenario and
produces JSON or readable Markdown with the canonical input SHA-256.
Unknown relative contribution fields are null/undefined, not zero, and
private inputs are never uploaded by the CLI.

```sh
PYTHONPATH=src python scripts/audit_risk_budget.py --input scripts/fixtures/risk_budget_synthetic.json --format markdown
PYTHONPATH=src python scripts/audit_risk_budget.py --synthetic-demo --format markdown
```

The second command verifies the already published synthetic panel byte
digests, reuses the first 120 observations of each fixed panel and
stipulates an observation-clock offset of 12 hours and a common USD
model unit. One fixed comparison date, equal positive target risk shares
and weight box [0, 0.4] per panel. These are *model-attribution witnesses*,
not real investments, new performance backtests, or untouched OOS
evaluations. No winner is chosen by a realized return. Maximum absolute
risk-share deviation (percentage points) for the pinned model:

| Published synthetic panel | Equal capital | HRP projected box | Minimum variance | Positive risk budget |
|---|---:|---:|---:|---:|
| Crypto-major synthetic | 2.7193 | 4.2825 | 28.4387 | <0.00001 |
| Equity sector synthetic | 1.1241 | 1.0703 | 22.5984 | <0.00001 |
| Multi-asset synthetic | 14.2597 | 33.0758 | 11.0126 | <0.00001 |

All reported candidates were feasible for the fixed model box. The
cryptocurrency data above are synthetic modeling evidence only, not
trading or mining activity. The fictional local example explicitly
displays a negative risk contribution and an out-of-box supplied
reference. Its estimated results are not a real investor's holdings.

122 distinct focused tests passed, including analytic diagonal risk
parity, independently enumerated constrained objective, finite-difference
marginal gradients, negative contributions, null risk, invalid/small
covariance, fixed-budget randomized correlated cases, prior observation
admission, future truncation/perturbation, local CLI JSON/Markdown,
pinned synthetic inputs, B14 regression and all six leakage files.
Ruff passed on the affected Python modules. The historical sources,
trial logs, holdouts, prior public report data and deployments were not
modified. An actual documented investor budget, authorized returns,
as-observed timestamps and genuine untouched evaluation remain external.
