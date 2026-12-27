# Financial validity audit — Phase B, milestone B1: cash-flow-aware performance

Predecessors: [A1 strict financial replay](financial_validity_milestone_a1.md), [A2 risk definitions](financial_validity_milestone_a2.md), [A3 source admission](financial_validity_milestone_a3.md). This is a prerequisite to a narrow finance workflow, not a reconstructed real account. It advances Q178 (time-weighted vs money-weighted), Q173 (actual elapsed dates), Q179 (clearly labeled fee basis), and the valuation portion of Q243/Q241. It does not establish independent account correctness, settlement or executable trading.

## Local, exact external-flow reconciliation

The new entry point requires an explicit opening NAV and UTC valuation instant, then valuations immediately **before** and **after** each external investor cash flow. For each observation, `post_flow_nav == pre_flow_nav + external_flow` must reconcile exactly in declared currency units. Money fields are decimal strings, not binary floats; the requested precision is checked rather than silently rounding. Deposit sign is positive from the portfolio perspective, withdrawal sign is negative. Fees, dividends, currency translation and internal account transfers are not external investor flows. The chosen NAV fee basis must say which costs are already included. This module computes performance from valuations, not tax lots, cash availability, settlement, or independent source positions.

For each subperiod, `r = pre_flow_nav / previous_post_flow_nav - 1`. Link all subperiod wealth factors for time-weighted return (TWR), including initial capital. Annualize by elapsed actual seconds divided by `365.2425*86400`. A capital-extinguishment event followed by later valuations requires separate segments and is rejected rather than treating recapitalization as performance.

Money-weighted return (MWRR) is a dated internal rate of return: investor contributions are negative; withdrawals and terminal liquidation are positive. A flow at the final valuation is netted at the same timestamp before solving. We solve only when chronological nonzero flows have exactly one sign change, negative first then positive: this case has a unique root. With more sign changes, the equation can have multiple or no economically meaningful roots; the report explicitly withholds the rate. The numerical solver works in log annual growth, uses a scaled NPV residual and reports the result only if finite and above -100%. Total gain (`closing - opening - contributions + withdrawals`) is separately reported as money, not TWR or MWRR.

## Worked example — invented values, not an account

Save the following to a private JSON file and run `PYTHONPATH=src python scripts/reconcile_nav_returns.py --input /path/to/private-nav.json`. Output remains in your local environment; do not commit real valuation or account data or reports. No network calls are made.

```json
{
  "schema": "quantai-dated-nav-v1",
  "data_scope": "synthetic",
  "currency": "USD",
  "decimal_places": 2,
  "fee_basis": "net_of_trading_costs",
  "fee_basis_note": "Synthetic NAV includes modeled trading fees only",
  "initial_time": "2024-01-01T00:00:00Z",
  "initial_nav": "100.00",
  "opening_receipt_sha256": null,
  "rights_receipt_sha256": null,
  "periods": [
    {"at": "2024-07-01T00:00:00Z", "pre_flow_nav": "110.00", "external_flow": "100.00", "post_flow_nav": "210.00", "valuation_receipt_sha256": null},
    {"at": "2025-01-01T00:00:00Z", "pre_flow_nav": "210.00", "external_flow": "0.00", "post_flow_nav": "210.00", "valuation_receipt_sha256": null}
  ]
}
```

A raw ending value of $210 vs initial $100 is not 110% performance. The portfolio gained $10 after subtracting the $100 contribution. TWR is `(110/100)*(210/210)-1 = 10%`. The investor's money-weighted annual return solves `-100 -100/(1+r)^(182/365.2425) +210/(1+r)^(366/365.2425)=0`; it is lower than TWR because the later contribution did not grow. The test independently substitutes the reported rate in that equation. A final contribution does not artificially raise the return because it is netted against liquidation.

`locally_authorized_research` is the other allowed scope: provide distinct opening and period valuation evidence SHA-256 commitments and a rights-review commitment, all based on separately retained local evidence. The program never opens, verifies or publishes the underlying documents or grants permission. A commitment is not proof of independent facts. Real independent statement reconciliation and customer consent remain prerequisites to any actual account/industry claim. Fee ladders, accrued financing, FX settlement, tax lots and corporate-action entitlements remain distinct tasks.

## Verification

24 focused tests passed across the new cashflow reconciliation, strict financial replay and source-admission lanes (10 new NAV checks). The cases include exact decimals, date-only rejection, incorrect flow identity, final-flow netting, independent NPV substitution, multiple-sign-change withholding, capital-loss segmentation and distinct opening evidence commitments. Ruff and patch whitespace checks passed. These are synthetic arithmetic and admission witnesses, not actual financial statements or portfolio performance.
