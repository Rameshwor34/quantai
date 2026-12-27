# Bounded discrete cash-funded benchmark tracking frontier

This separate offline financial workflow advances Q189, Q190, Q191 and
Q197. It extends the problem beyond the continuous B14 target allocation
and the existing single-security lot-budget sizing by optimizing an
**actual declared opening whole-lot snapshot** over a bounded discrete
candidate domain, incorporating cash feasibility, modeled transaction
costs and prior benchmark-relative risk. The fixture is fictional;
actual account ownership, marks, borrowing, brokerage, eligibility,
prospective performance and market liquidity are not established.

```powershell
python scripts/audit_financial_discrete_portfolio.py --input scripts/fixtures/financial_discrete_portfolio_synthetic.json
```

The exact `financial-discrete-portfolio-input-v1` schema is exemplified
by the fixture. One common base currency in integer minor units,
positive marked price per unit, whole units per lot, nonnegative opening
lots, explicit free cash, stated ADV proxy and period volatility,
dated mark/classification/liquidity observations and availability,
complete dated benchmark weights including cash, and a fixed prior
common simple-total-return panel including cash. Mandate and benchmark
must be known and effective by decision; row observation/availability
must precede the decision, mark and liquidity source must be within
the stated maximum age. Missing/invalid or future inputs reject; no
implicit benchmark equal-weight substitution or renormalization.
Issuer identity and source/market-clock assertions are caller-provided
and not independently authenticated. Actual trading calendars, costs,
FX, valuation, return and corporate-action basis remain external
evidence requirements.

## Exact cash and constrained lot economics

Given integer opening lots h_i, final candidate lots n_i, positive
minor-unit mark P_i per lot and signed trade change n_i-h_i, gross
notional N_i = abs(n_i-h_i)*P_i. Per active order the modeled cost is:

- fixed order fee + per-lot fee * abs(n_i-h_i);
- ceiling(N_i * stipulated half-spread bp / 10000);
- ceiling(N_i * kappa_i * sigma_i * sqrt(N_i/ADV_i)).

Use exact integer and Fraction arithmetic. For the square-root impact
ceiling, compare the square of an integer floor root to the exact
rational squared impact, then add one only if strictly below it.
No floating-point rounding can create hidden minor-unit cash.
This is a stipulated impact approximation, not a calibrated model.
All modeled trades use the same declared mark plus fee/spread/impact
charges; they are not executable quotes or settlement.

The free cash after hypothetical trade is opening free cash minus net
marked purchase amount minus total fees/spread/impact. Require cash
nonnegative, marked NAV positive, post-cost NAV exactly equals opening
NAV less costs and is fully reconciled to final whole-lot holdings plus
cash. The upper/lower per-security candidate count comes from bounded
opening holdings, pretrade NAV and the stipulated participation
fraction of dated ADV, with discrete trade size rules: no trade or at
least the declared minimum number of lots.

Post-cost weights (including cash) sum exactly to one. Enforce minimum
cash, maximum security and issuer concentration, active security
deviation, gross traded notional / opening NAV turnover, and a declared
maximum prior-sample-period tracking volatility. Gross turnover is
actual hypothetical marked trade size, not half-L1 target changes.
Benchmark tracking uses centered sample variance of same-prior-period
active returns: a' C a, where a is post-cost weight less benchmark
and C is exact rational sample covariance (ddof=1). Threshold is
checked on variance against squared target volatility. This is
descriptive covariance on a stipulated prior window, not a realized
or annualized tracking-error guarantee. No return mean or target
performance is optimized.

For each prespecified cost budget bp (floor on opening NAV minor units),
enumerate the same bounded Cartesian candidate domain. Minimize the
lexicographic tuple (prior tracking variance, half L1 benchmark
distance, modeled cost, deterministic final lot tuple). Multiple
budget rows can choose the same candidate. The reported tradeoff
grid is an exact bounded optimum for this one stipulated objective and
domain, **not a comprehensive scalable Pareto frontier** or investor
recommendation. Reject reasons are first failing condition counts,
not counts of mutually independent constraints. No more than six
securities and 50,000 Cartesian candidates are allowed; if the
conservative count exceeds the bound before expansion, withhold the
result rather than sample, round to an arbitrary continuous target
or relax a mandate. Budget infeasibility produces null candidate.

## Independent fictional economics witness

Opening free cash 1,000 minor units, ALPHA 4 lots of 2 units at mark
100 minor per lot, BETA 2 lots of 4 units at mark 200 minor per lot.
NAV = 1,800. Benchmark asset/cash weights 0.5/0.4/0.1. Same fixed
four prior returns and constraints for each budget. Participation
bound produces ALPHA candidate lots 0..14 and BETA 0..6, exactly 105
candidate combinations before affordability and other filters.

| Cost budget bp of pretrade NAV | Final ALPHA/BETA lots | Free cash | Post-cost NAV | Modeled cost | Prior period TE |
|---:|---|---:|---:|---:|---:|
| 0 | 4 / 2 | 1000 | 1800 | 0 | 0.00758626656 |
| 100 (18 minor allowed) | 9 / 3 | 286 | 1786 | 14 | 0.00116601708 |
| 300 (54 minor allowed) | 9 / 3 | 286 | 1786 | 14 | 0.00116601708 |

At the 100bp row, 5 ALPHA lots and 1 BETA lot are added, respectively
10 and 4 whole units. ALPHA modeled fee/spread/impact 7/1/1 =9;
BETA 3/1/1 =5; joint modeled gross trade notional 700, gross turnover
700/1800 ≈0.388889. Thus free cash 1,000-700-14=286; final holdings
900+600, plus free cash 286 = NAV1786. The higher cost budget does not
improve the predeclared objective in this bounded example. None of this
is observed market behavior.

Actual staged CLI executed against the new module and current package.
Independent full enumeration (all 105 combinations), high-precision
Decimal sqrt cost ceiling and direct per-row sample active-return
variance reconciled the chosen optimum, exact rational variance,
cash, whole units and security costs for every budget row. Future
mark refused; deliberately oversized candidate grid withheld without
evaluating candidates. Scoped Ruff passed, no new project-wide test
batch or external data.

## Residual audit states

- Q189 partial evidence gate: trade cost and minimum trade size
  integrated into discrete prior tracking objective/constraint tradeoff,
  but real turnover economics, calibrations and prospective net
  financial value remain unverified.
- Q190 partial/supporting scope: explicit opening positions and gross
  **modeled** trades and cash reconciliation; no actual fill ledger
  or execution history. Preserve any stronger prior scoped replay.
- Q191 scoped implementation of exact whole-lot optimization, explicit
  cost and cash residual for bounded stated candidate domain; actual
  venue/instrument lot eligibility remains external.
- Q197 partial evidence gate: prespecified tracking-risk vs cost budgets
  under exact cash/turnover constraints, not complete variance/ES multi-
  objective optimizer across liquidity and drawdown.
- Q183/Q184/Q194/Q195/Q200 supporting dated inputs, issuer concentration,
  tracking constraints and withheld stale marks; preserve their existing
  independent milestone status. No dated mandate revision replay,
  economic identity validation or real NAV proof inferred.

No actual customer, broker, trading, deployment, paid data, commercial
or prospective result is claimed.
