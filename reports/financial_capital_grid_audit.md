# Fixed-target capital-grid cash-funded execution economics

A new local research workflow for Q198 (investment scale sensitivity),
Q190 (actual simulated drifted holdings and gross executed turnover),
and Q240 (economically defensible cost/capacity ranges). Unlike the
existing software scale profile, this examines **modeled financial
exposures and trading economics** across prespecified starting
hypothetical asset-under-management sizes. It does not establish actual
market capacity, returns, economics of a real investor or live execution.

```powershell
python scripts/audit_financial_capital_grid.py --input scripts/fixtures/financial_capital_grid_synthetic.json
```

Input exactly `financial-capital-grid-input-v1`: ordered 2..8 increasing
starting-capital values in declared common currency units, and the
complete existing `financial-audit-input-v1` with explicit cash-funded
execution policy, source/return/benchmark semantics, dates, target
weights, eligibility, causal ADV and sigma and fee/spread/impact cost
assumptions. Base capital equals the first grid value. This is a bounded
local profile; larger data are not silently downsampled. A complete
positive-wealth common price/return panel is required for **every**
asset/date in the comparison, even if a particular capital row would
not hold the asset. Unknown observations are not removed, zero-filled,
or admitted after seeing outcomes.

The CLI reuses the actual strict financial audit (B2), with its source
clocks, risk-free and benchmark checks, optional declared FX conversion
and stipulated free-cash accrual when supplied. Only
`cost_model.capital` varies. A canonical commitment of fixed
noncapital input content, individual native input commitments, and
exact comparison of noncapital source-admission and benchmark results
keep the scenario inputs matched. Changing capital appropriately
changes the native full input digest; that does not justify changing
the underlying source data. These commitments do not certify data,
rights or execution.

Each capital row independently reruns the cash-funded ledger under
the same prior target decisions and cost/cap parameters, and reruns
the no-fee/no-spread/no-impact comparator with the **same capacity and
turnover constraints**, not an unrestricted frictionless optimal
strategy. The target portfolio is fixed at the same decision labels,
but achieved asset exposures, gross trade notionals, free cash,
market P&L and transaction costs vary endogenously with capital.
The no-friction comparison recomputes its own cash/holdings path;
the terminal wealth difference includes changing exposure as well
as modeled costs. No return prediction or target selection is made.

For each AUM scenario report requested, filled and unfilled monetary
notionals, proxy-cap hit/count above cap, cash/turnover-binding counts,
the exact model's fee/spread/impact, terminal NAV, signed market P&L
and cash interest (where explicitly modeled), fill fraction, cost basis
points per opening capital and filled notional, gross traded
notional multiples of opening capital, matching benchmark return
difference, descriptive net risk metrics and signed tail convention.
Reconcile requested = filled + unfilled, total cost sum, closing NAV
= initial capital + modeled P&L + cash interest - cost, and funded vs
zero-friction difference = difference in market P&L + interest -
difference in modeled costs. These are exact model identities checked
with the native numerical tolerance, not exact cent settlement.
The capital-grid also reports changes relative to the smallest
prespecified scenario. A first observed grid cap exceedance and
observed grid values without one are not interpolated into a market
capacity threshold or optimal capital. Cost bps over AUM can decrease
while achievable exposure collapses because capped fills do not scale.

## Independent fictional arithmetic

Single fictional asset, same 3 observations and target decisions for
all rows: target all capital, then request exit; +10% on held bar;
1% fee, zero spread/impact, stated ADV 1,000 common currency units,
participation fraction 0.10 so modeled per-asset notional capacity 100.
For opening capital (C), first buy
(q=\min(C/(1+fee),100)), free cash (C-q(1+fee)),
post-return security value (1.1q). Next sell request (1.1q),
actual modeled sale (\min(1.1q,100)), fee on that sale, and any
remaining security still included in ending marked NAV. This is
**not** a proof of full liquidation merely because the target is zero.

| Initial capital | Funded ending NAV | Modeled total cost | Filled/requested | Cost bp of opening capital | Same-cap no-friction NAV |
|---:|---:|---:|---:|---:|---:|
| 50 | 53.91089109 | 1.03960396 | 99.5261% | 207.9208 | 55 |
| 100 | 107.91089109 | 1.99009901 | 95.2607% | 199.0099 | 110 |
| 500 | 508 | 2 | 32.7869% | 40 | 510 |
| 2,000 | 2,008 | 2 | 9.4787% | 10 | 2,010 |

First observed grid request above the proxy participation cap is 100,
because the appreciated position requests more than 100 on sale.
This is a hypothetical fixture with an intentionally large fee;
none of these is a market investment outcome. Independent exact
Fraction arithmetic reconstructed all requested, filled, unfilled,
cost and ending NAV expressions at all four capital values for both
funded and zero-friction paths. The actual staged CLI and scoped Ruff
passed, missing common return support rejected, and four distinct
capital-specific native input commitments plus common noncapital
commitment retained. No new project-wide or mass test run.

Q198 partial evidence gate: realistic *comparative modeled* AUM/cost
scale and capacity proxy, no actual execution liquidity, market
impact calibration, prospective size-dependent performance or fund
capacity result. Q190 and Q240 receive supporting evidence about
gross traded notional, constraints and costs; their other evidence
or prior scoped status should not be replaced. No integer-lot
allocation or broker capability is inferred. Data rights, real
quote/capacity calibration, independent evaluation and regulatory/
commercial readiness remain external.
