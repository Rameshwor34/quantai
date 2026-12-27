# Financial validity audit D1 — one private import-to-audit-to-report path

Q286 and Q287; Q152 economic effect sizes; Q281/Q285/Q308/Q305
remain dependent on genuine authorized data and consenting analyst
evaluation. This deliverable is a local research prototype, not a
customer deployment, certified report, or commercial evidence.

## Single operator entry point

Use a known fictional two-currency example that exercises strict
return/reference admission, cash-funded execution, fee/spread/impact
and counterfactual reconciliation, unhedged FX translation and
explicit stipulated free-cash interest. No real market data appears
in the committed example.

    python scripts/run_financial_audit.py --input scripts/fixtures/financial_audit_synthetic.json --format markdown

The same entry point with --format json (the existing default)
returns the full numerical output. Both derive from identical input
admission and economic computations, not differently maintained
tables or duplicated formulas. The private Markdown report
binds the canonical input and full numerical JSON SHA-256; figures
are rounded for presentation only. A rejected input does not produce
a report. Source claims are escaped as untrusted text; raw security
identifiers, holdings, source paths, weights and return series
are not emitted by the Markdown formatter. Aggregate finance results
and source descriptions can still be sensitive; do not export them
without rights review.

The report distinguishes synthetic from caller-declared local
research, matched benchmark and risk-free reference from strategy
returns, compounded and elapsed growth, sample volatility,
drawdown, raw vs excess/HAC Sharpe, signed period VaR/ES and tail mass,
target Sortino and return-period support. It shows absolute net minus
benchmark differences in basis points both over the matched horizon
and per period, not alpha or significance. Degenerate/unavailable
metrics display "Withheld", with explicit reasons where supplied.
Short-horizon annualization is labeled mechanical extrapolation,
not a prediction.

The cash-funded ledger reports currency notional requested/filled/
unfilled, market P&L, interest if modeled, fees, spread, impact, NAV
and reconciliation. The cash-funded zero-friction counterfactual is
not the static gross return: different modeled costs change holdings.
For the static-weight profile, cost is the sum of modeled fractions
and not a dollar amount. FX and free-cash assumptions, data and source
contract completeness, rights and evidence limitations remain visible.
The new report does not replace the separate dated external cashflow
TWR/XIRR reconciliation.

## Synthetic verification and future pilot protocol

The fictional example runs through the actual CLI in both formats;
the report digest is checked against the full JSON. Thirty-four
focused tests passed across the new Markdown path, strict backtest,
source admission, FX, cash accrual and modeled execution. Test cases
cover synthetic labels, caller-declared real scope without certified
rights, failure before report, private source-string escaping,
correct portfolio/benchmark/cost output and exact report digest.

Proposed narrow first workflow: a quant model-validation or portfolio
evidence analyst who already has permission to use the data performs
the same task in their existing notebook/spreadsheet and the local
QuantAI research tool. Before any actual pilot, independently establish
the participant's consent, exact rights, allowed outputs, retention
and deletion rules, and a fixed task/checklist. No customer has been
contacted or evaluated in this milestone.

1. Admit one complete matched total-return panel, benchmark and cash
   reference; explicitly identify missing/unsupported source evidence.
2. Recompute a known small cash-funded ledger, costs, and one matched
   benchmark performance summary independently.
3. Identify one withheld or invalid input and confirm fail-closed
   behavior; count any incorrectly admitted input or mistaken claim.
4. Reconcile net/gross or zero-friction distinctions, signed tail
   convention, FX basis and benchmark coverage.
5. Verify source/JSON digest and decide whether the private report is
   interpretable without the technical JSON.

Record active task time, correction/error count, completion and the
analyst's own usefulness assessment for both workflows. No timing
claim is made from internal unit tests, and no commercial traction
or financial endorsement is inferred. Real data, consent and
independent evaluation still block the actual buyer pilot.
