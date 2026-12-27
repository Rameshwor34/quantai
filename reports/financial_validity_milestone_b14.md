# Financial audit B14 — benchmark mandate constraints

**Q183:** Add benchmark-weight deviations and tracking-error constraints.
**Q184:** Use dated classifications and an explicit exposure constraint matrix.
This new hypothetical research path does not alter previously reported
market results or the existing allocation methods.

## Definition and evidence gates

A complete same-decision benchmark-weight vector must match the eligible
return asset universe exactly, be long-only and already sum to one. No
missing-name renormalization, equal-weight substitution or carry-forward.
Each scheduled decision requires a separate explicitly dated weight and
classification snapshot, with independently supplied effective and observed
UTC timestamps and source-receipt SHA-256 identifiers. Effective times may
not be future, and source observations must precede the decision. A receipt
identifier is a caller-supplied claim, not proof of source authenticity.
A separately declared complete observation calendar and return observation
clocks gate every prior-only training window; a missing period or a return
not observed by the decision is rejected. The return input must be simple
total returns on a declared common base currency. The declared number of
economic periods per year is an annualization assumption, not a calendar
or FX verification.

## Optimization and numerical checks

Let b be the admitted benchmark, w the candidate weights, and C the
annualized Ledoit–Wolf shrinkage covariance of the fixed-length prior
training window. Minimize w' C w subject to:

- full investment, nonnegative weights and stipulated per-name box bounds;
- each absolute active name weight |w_i - b_i| within its declared cap;
- forecast tracking error sqrt((w-b)' C (w-b)) within its declared annual
  volatility cap;
- every group exposure (Ew) inside explicit minimum and maximum limits,
  and every group active deviation E(w-b) inside its own absolute cap.

E is the explicit group-by-asset one-hot matrix for dated sector, country,
and currency classifications. Unknown classifications are rejected; no
unconstrained implicit groups. Currency classification is not look-through
net currency exposure or a currency hedge model. The absolute risk objective
does not assert an expected return or forecast real alpha. The cone solver
uses a covariance spectral scaling and omits only a provably redundant
tracking-error constraint (long-only unit portfolios imply TE <= twice the
covariance-root spectral norm). A zero covariance estimate does not certify
absence of future risk.

The emitted candidate is independently recomputed against weight, group,
tracking error, and objective constraints; feasibility tolerance is 1e-8
in weight and annual-volatility fractions. Small numerical negative
weights can only be cleaned if the complete post-cleanup mandate remains
within tolerance. Report the remaining numerical violation, tracking-error
slack, active weights, group limits/exposures, and feasible benchmark
comparison. Solver failure or infeasibility emits no target, never a
relaxed mandate. Solver optimal status plus independent feasibility and
objective checks are not a formal independent mathematical certificate.

The causal plan uses the same fixed limits and lookback at every scheduled
decision, records each prior training window and source/observation
timestamps, and reuses the existing hypothetical self-financing proportional
cost replay. The mandate applies to target weights, not drifted between-
rebalance holdings. This does not add a real benchmark execution series,
realized active-return statistics, taxes, slippage, capacity, minimum trade
sizes, transaction-cost-aware optimization, or actual holdings.

## Tests and residual evidence

Fictional inputs exercise an independently enumerated two-asset analytic
optimum, binding tracking and group caps, infeasible limits, missing or
late claims, misaligned/incomplete weights and calendar, explicit unknown
classifications, label invariance, tiny and zero covariance, future
truncation/perturbation and classification revisions, and the existing
hypothetical cost replay. The existing historical membership/price source
review still lacks verified daily index weights and source-cleared dated
security classifications. There is no new historical campaign, no actual
benchmark mandate or real trade; source rights, base-currency total-return
admission, and genuine untouched out-of-sample evaluation remain external.

92 distinct focused checks passed across the new mandate, existing
portfolio/robustness/covariance/turnover tests and all six leakage files;
the two changed/new Python modules passed Ruff. No market-data or
dependency addition, no new public result artifacts.
