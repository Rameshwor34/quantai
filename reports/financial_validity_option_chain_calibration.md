# Financial audit — conditional finite-grid option-chain consistency

Complements the independent premium/Greeks scenario in
[derivative economics](financial_validity_derivative_economics.md).
Q069/Q072/Q077: a European call grid under stipulated deterministic
carry, not an actual observed/licensed option chain, live pricing,
risk-neutral density estimate, continuous fitted volatility surface,
or strategy recommendation. The complete sample is fictional.

## One local workflow

    python scripts/audit_option_chain_calibration.py --input scripts/fixtures/option_chain_scenario.json

The input explicitly declares underlying, currency, UTC evaluation
date, maximum quote age, strictly increasing common forward moneyness
grid k=K/F, strictly increasing expiration dates, stipulated forward
F>0, discount factor D>0, and native bid/ask calls on every grid
point. It derives strikes F*k, never labels them actual contract
strikes. Each quote has separate source/observation times known by
the modeled evaluation clock. A stale or disjoint bound anywhere
withholds the entire fit. No future carry observation, interpolation,
missing-strike fabrication, or market-data acquisition.

## Feasibility and model implied volatility

Normalized call c=C/(D*F), k=K/F. Under deterministic proportional
rates/dividends the risk-neutral forward-normalized equity process
is a martingale; its call expectation is E[max(S_T/F_T-k,0)]. On
this **common discrete** grid:

- max(0,1-k)<=c<=1 and native quote bid/(D*F)<=c<=ask/(D*F).
- Adjacent strike slopes are within [-1,0] and nondecreasing
  (strike monotonicity, vertical-spread bound, convexity); include
  virtual strike 0 with price 1.
- Matching forward moneyness normalized calls cannot decrease with
  increasing expiry under the stipulated deterministic carry
  model (conditional convex-order calendar requirement).

Solve the linear feasibility problem inside all supplied bid/ask
intervals; objective minimizes the L1 distance from normalized
midpoints using explicit nonnegative auxiliary variables. Multiple
optimal grid solutions may exist, and midpoint is never an
executable price. Infeasible intervals produce a withheld result,
not an artificially adjusted quote or widened tolerance. Independently
recompute bound, slope, convexity, calendar and LP-matrix residuals;
withhold numerical result if any residual exceeds 1e-8.

For each feasible normalized call, compute a European implied
volatility by bounded bisection (annual sigma 0.01% to 300%) on
N(d1)-k*N(d2) with d1=-log(k)/(sigma*sqrt(T))+sigma*sqrt(T)/2 and
d2=d1-sigma*sqrt(T). Verify repricing and report sigma^2*T separately
from annualized sigma. Withhold endpoint/unidentified vol. Same
moneyness cannot imply same absolute strike across maturities
unless the supplied forwards match. No general result for stochastic
rates, dividends, American exercise, asynchronous or unmatched
actual surfaces, and no extrapolation or proof of global continuous
arbitrage-free extension from finite-grid constraints alone.

## Actual local scenario witness

Six fictional native prices at k=(0.8,1,1.2), F=100, D=1, two
maturities (181 and 365 days), are admitted. At k=1, the shorter
midpoint 10 and longer midpoint 9 violate the normalized calendar
condition. The two native intervals overlap, so the solver selects
9 and 9 rather than asserting that quoted midpoints are frictionless
prices. The chosen finite-grid native premiums are [21,9,2] and
[23,9,4]. All 27 inequalities and independently recomputed price
residuals have maximum reported violation 0, the minimum summed
normalized midpoint adjustment is 0.01. The analytical lower bound
on required adjustment is the original 0.01 crossing and is attained;
the exact selected pair is not unique.

The ATM annual implied vols are about 32.1043% and 22.6077%, while
the two matched ATM total implied variances are equal at 0.0511108467:
annualized sigma alone does not define a calendar check.
Independent Black-Scholes repricing via erf matched all six
normalized calls. Independently recomputed strike slopes, convexity,
common-grid calendar and total variance constraints matched.
A disjoint calendar interval and separate butterfly inconsistency
were withheld as infeasible, and stale/disjoint-price-bound cases
were withheld before the solver.

Two independent actual CLI executions on the local runtime produced
identical 4,357-byte output, SHA-256
2974039883cf93b96a6cc880d320e2e1d6e3e401287e5f690e090f5c728f16a4.
This is a scoped deterministic output witness, not cross-platform
bitwise equivalence. Ruff passed on the two new Python files. No
test suite added or rerun.

Remaining: source rights, actual chain identifiers, quotes, expiry
conventions, observable forwards, model carry validity and independent
financial review. Q069 remains partial because this is a finite
stipulated grid rather than an authorized market calibration; Q072
remains partial because source clock declarations do not establish
actual liquidity. Q077 advances conditional implied volatility/total
variance comparisons; realized volatility term structure, matched
authorized observations and economic interpretation remain unverified.
