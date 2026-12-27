# Financial audit B19 — integer lots, costs, and actual modeled opening holdings

Q189 asks for a transaction-cost objective and minimum trade size with
opening holdings. Q190 asks for turnover against actual simulated
pretrade holdings and the realized cash ledger rather than target
weight changes. Q191 asks for constrained integer-lot rounding with
investable residual and deviation disclosure. The new lane is an
offline, hypothetical one-period full-fill model and a chained
simulation of stipulated marks/cash states, **not** a broker,
execution recommendation, or assertion of actual investor positions.

## Exact input and objective

The local scenario explicitly declares one currency and its minor-unit
precision, integer opening units by instrument, integer units per lot,
current minor-unit mark, explicit buy/sell eligibility, minimum and
maximum notional, per-lot fee and spread minor amounts, weight box,
available cash and recognized unsettled cash claim. Gross turnover
cap and minimum free-cash fraction use basis points. The holding claim
is for the exact decision instant; as-observed marks must be available
by that decision and within their declared age. Forecast scenarios and
their receipt identifiers must precede decision. Source identifiers
are caller claims, not authentication of actual marks, cash, fees,
position ownership, future returns or settlement. Scenario simple
returns are explicit bounded integer bp, never below -100% for assets.
Missing/stale marks are refused, not zero-valued.

The model uses exact integer minor units, explicit per-lot linear
fee/spread amounts, and integer buys/sells in lot counts. The MILP
uses binary activation for each direction, exact minimum notional
rounded *up* to feasible lots, maximum capacity and the available
opening units. Simultaneous buy and sell of the same instrument are
disallowed. Odd opening units cannot disappear by rounding. Final
positions are nonnegative. Weight caps/floors are against post-cost
NAV, and gross traded principal is measured against the actual
modeled opening NAV. Costs reduce free cash. Sales may fund new buys
only when explicit immediate reuse is stipulated; otherwise their gross
principal is recognized at par as an unavailable receivable, with
costs paid from free cash. The existing pending claim cannot finance
buys. Free cash must remain nonnegative and satisfy the stated floor.

Two fixed objectives:

1. **Robust modeled wealth:** maximize the minimum closing modeled
   NAV across the explicitly declared subsequent-return scenarios.
   Closing NAV is postfill NAV plus asset P&L and free-cash P&L;
   stipulated unsettled claims earn zero in this lane. This embeds
   transaction costs directly rather than optimizing a frictionless
   target and subtracting fees afterward.
2. **Integer target tracking:** minimize the sum of absolute asset
   and total-cash monetary deviations from the declared target
   weights applied to post-cost NAV, plus the explicitly weighted
   transaction-cost penalty. It is a linear dollar-deviation
   objective, not a claim of globally smallest relative-weight
   distance or a universally optimal trade-off. Report the exact
   half-L1 post-cost weight deviation separately, including cash.

For both, SciPy HiGHS MILP uses NAV-normalized coefficients; optimal
status, integer activation/lot rounding tolerance 1e-6, gap and
independent exact objective checks (normalized tolerance 1e-8) are
required. Reconstruct each trade and cash movement with Python
integers after the solve; check exact minimum/capacity, no simultaneous
direction, share/lot, odd residue, cash, NAV, turnover and box
inequalities, rather than trusting floating solver slacks.
Report exact ledger amounts, scenario terminal values in minor units
times 10000, and rational weight/deviation fractions. Solver
infeasibility/numerical failure/time limit yields no target, not a
relaxed constraint. Inputs are bounded to 24 instruments/scenarios,
10^10 minor opening NAV, 10^6 units per instrument, and eligible lot
principal at least 1e-8 of opening NAV for numerical resolution.
No capacity or exact optimality claim beyond the model and numerical
checks is made.

## Cash chain, mark drift, and counterfactual

A chained scenario explicitly links each next holding claim to its
prior simulated closing state digest, carries the actual ending units
and free/unsettled balances, and admits only declared partial
settlements of prior receivables. Mark the same units at the next
stipulated prices; independently check opening NAV = previous postfill
NAV + intervening modeled mark P&L. Settlement reclassifies the claim
into free cash without creating NAV. No external flows, cash interest,
corporate actions or missing marks are inferred.

The no-trade comparator uses the identical opening state and scenario
objective and is checked for all constraints. If holding is infeasible
under the new bounds, report that fact and withhold a benefit claim.
If holding is feasible, the optimized model must be at least as good
for its fixed objective. Compare the very same executed integer
quantities with costs removed, reconciling the postfill NAV gap exactly
to fee + spread. Also separately reoptimize with zero costs; the target
and constraints can lead to different fills, and the zero-cost case may
even be infeasible under the new post-cost weight box. Label this as
a separate counterfactual, never pure friction attribution.

This does not replace the existing multibar participation/impact
execution ledger or paper reservation/fee modules. Linear per-lot
costs here are explicit assumptions; no estimated spread, nonlinear
impact, market depth, partial fill, real fee rounding, settlement lag,
margin, tax, leverage, real price forecast or actual execution.
The free/unsettled modeled distinction supplements B4 but Q192 still
requires reserved/collateral balances and authenticated restrictions
and accruals.

## Reproducible generated scenarios

```sh
PYTHONPATH=src python scripts/audit_lot_rebalance.py --input scripts/fixtures/lot_rebalance_synthetic.json --compare-friction --format markdown
PYTHONPATH=src python scripts/audit_lot_rebalance.py --input scripts/fixtures/lot_tracking_synthetic.json --format markdown
PYTHONPATH=src python scripts/audit_lot_rebalance.py --input scripts/fixtures/lot_rebalance_replay_synthetic.json
```

The fixtures use invented instruments and integer monetary values,
not market prices. In the first, modeled opening NAV 1,900 minor
units; sells six units of A in two three-unit lots (retains the one
odd unit), buys two units of B in one two-unit lot. Mark principal
buy 500 / sell 600, fee+spread 9, postfill NAV 1,891, free cash 491,
unsettled claim 800. Worst stipulated terminal NAV 1,886.491,
versus feasible no-trade 1,761: a model-relative improvement of
125.491 minor units, **still a loss from opening NAV** in that stress.
No prospective target attainment is claimed: the optional target
half-L1 deviation is 4564/9455. The fixed-quantity zero-cost postfill
NAV gap is exactly 9; separate reoptimization is a different model
scenario. The target-tracking fixture with 1,000 opening minor units
buys one two-unit lot for 500, costs 5, leaves 495 available and
postfill NAV 995; exact target deviation 393/1990, never hidden by
renormalizing the residual cash. In the two-step replay the next
opening NAV 1,966 equals previous 1,891 + mark P&L 75, and explicit
settlement of 300 only reclassifies free vs unsettled cash.

Exact local generated receipts (full JSON):
- robust single case: `3e07a9c1364d46491e0c50bdcabf728aed6c14f32de3e98eff1cc159d5f26ca7`
- tracking case: `899759fe9cd4435e9aec3ec1d593a992d9418b553d9e5e3dfe616aaa8d9be8c9`
- replay: `4436c4c369d45b4e2c064a7f4b3a254aaa1519c1f44c4a4ce754da4e5c7dc5e9`
- friction comparison: `9682bd3f7b985f15e615f6c74007d8deb5a132a757097705b3c0e496cd16016d`.

91 distinct focused tests passed including independent exhaustive small
integer enumeration under robust and tracking objectives, active min
notionals, exact cost and NAV reconciliation, minimum cash, postcost
weight box, odd-unit retention, no-buy-from-unsettled funding,
forced restoration, invalid clocks/marks, exact replay mark drift,
partial settlement, CLI/markdown, zero-cost infeasibility, existing
turnover/multibar/execution/cash-funded audits and all six leakage
files. Ruff passed. Actual authorized holdings, contemporaneous
marks, executable lot/fee/capacity/settlement terms, market impact and
genuine future validation remain required for real economic claims.
