# Dated asset-liability PV gap and conditional free-cash ladder

This separate offline lane advances Q192, Q196 and Q214. It reuses the
existing B9 stipulated par-curve bootstrap and discount-factor model,
and does not change previous fixed-income, paper cash or risk artifacts.
It is a declared *scheduled* asset/liability model, not an externally
validated balance sheet, actual account, borrowing plan, actuarial
valuation or investment recommendation.

## Entry point

```powershell
python scripts/audit_financial_liability_gap.py --input scripts/fixtures/financial_liability_gap_synthetic.json
```

The fixture gives the complete exact `financial-liability-gap-input-v1`
schema. All monetary input amounts are nonnegative integer **base
currency minor units**; amounts across currencies are not netted.
Declare valuation date, liquidity horizon, opening free/reserved/
collateral cash, pending settlement receivable and payable claims,
future gross scheduled asset receipts and liability payments, and
separate restricted cash release dates. IDs are unique across all
economic roles; each due date must be after valuation, and the source
availability date must not be later than valuation. These are
caller-supplied calendar dates, not authenticated release times or
business-day convention. Releases must reconcile within their
opening restricted pocket; unobserved releases are not inferred.
No payment instruction, unsettled netting contract, guarantee of
receipt or actual liquidity is created.

## Economic definitions

Use the separately stipulated regular par curve in the same base
currency. B9 bootstraps par coupon discount factors and interpolates
log discount factors on explicit ACT/365F continuous zero-rate
time; future cash flows outside support reject. Discounted asset
schedule includes opening free/reserved/collateral cash at its
declared face amount, future gross asset receipts and pending
receivable settlement flows. Discounted liabilities include future
payments and pending payable settlement flows. Internal releases
**never** enter PV a second time. Unsettled claims never enter
opening free cash. Any initial restricted cash value assumes
it remains economically owned at face for this stipulated model;
availability is modeled separately.

With asset PV A and liability PV L, report A-L, A/L, each cash
schedule's continuous parallel-rate duration (PV-weighted time),
weighted duration gap D_A - (L/A)D_L = (A D_A - L D_L)/A,
and signed net dollar duration A D_A - L D_L. The first-order change
in surplus for a positive 1bp continuous parallel rate shock is
-(A D_A-L D_L)/10000. Also fully revalue the same schedules at
+/-1bp and other explicitly specified parallel shocks; finite
difference and derivative are distinct values. The result is not a
regulatory solvency, counterparty credit or independent bond pricing
model. Cashflow schedules, discount convention, positive ownership
assumptions and all promised flow amounts require external review.

The cash ladder is exact integer arithmetic for each **conditional
scenario**: free cash + scheduled cash receipts (including expressly
settled receivables and restricted cash releases) - payments (including
settled payables). No loan or trade is triggered if a gap becomes
negative. It is an unfunded requirement, not authorized overdraft.
Because same-day order is undeclared, outflows-first low is a
conservative bound and inflows-first low an optimistic bound. Report
both maximum funding requirements separately, first breach date,
closing and minimum day-end amounts, restricted cash remaining,
gross flows by kind and pending flows past the explicit horizon.
This does not establish actual ordering or intraday liquidity. In a
separate timing stress, explicit asset receipt haircut (in basis
points, conservatively floored to minor units), receipt delay,
receivable delay and restricted release delay change scheduled cash
availability; **contractual PV** is held separate and not repriced
automatically. Due payments are never delayed by the model. Cash
interest, margin requirements, new borrowing, trading, and legal
settlement validity are not inferred.

## Independent fictional economics witness

Opening free 1,000, reserved 500, collateral 300; pending receivable
800 and payable 700. Opening cash plus pending claims at face is
1,900, distinct from 1,000 free. Future asset receipts 2,000 and 600,
liability payments 1,500 / 2,200 / 500, release of 500 reserve and
100 collateral. The on-schedule modeled day-end free cash trajectory
is 300 / 100 / 0 / 100, yet outflows-first peak gap is 2,100 minor units
(the same-day inflows-first bound is zero). Therefore a positive
end-period cash amount does not prove intra-period funding. Under the
fictional stressed schedule, asset receipt is 90% with a 30-day delay,
receivable delayed 10 days and restricted releases delayed 15 days.
Day-end trajectory becomes 300 / -1,200 / -400 / 100 / -2,100 /
-2,000 / -200 / -700. Peak gap 2,100 even under favorable ordering;
ending gap 700; gross receipt haircut 260; 540 delayed asset receipt
is still pending beyond horizon, not invented in available cash.

An independent direct 5% par-curve calculation uses
D(t) = 1.05^(-ACT/365F) for all these flows. PV assets 5,114.053407268806
and PV liabilities 4,802.768929321052 minor units yield conditional
PV surplus 311.284477947755. Weighted duration gap approximately
-0.04523107012647 years. Exact +1bp surplus change approximately
+0.02313141158447 minor units. Independent direct exp(-shock*t)
cash-flow sums reconciled baseline, +/-1bp and +/-100bp cases.
This is deterministic illustrative arithmetic, not economic predictions.

The actual staged CLI ran against current package imports with the
new module isolated; independent direct PV/duration arithmetic and
manual day-end/funding-bound sequences matched. One future source
availability and one over-release were rejected. Scoped Ruff passed;
no project-wide or added mass test suite. Outputs remain private.

## Residual gates

- Q192: partial evidence gate. Free/encumbered/pending opening cash
  and conditional timing are distinguished; actual settlement
  availability and financing/interest rights remain external.
- Q196: scoped implementation for declared gross asset-liability
  schedule funding ratio and duration gap on an explicit model curve.
  Contractual data, actual obligations, credit risk, duration
  immunization optimization and external domain validation remain
  separate from this illustrative implementation.
- Q214: partial evidence gate. Dated liability/cash calls and
  delayed/haircut inflows identify conditional funding gaps, not
  actual leveraged margin/clearing calls or endogenous collateral.
- Q195/Q200: dated inputs reject unavailable declarations; actual
  balance completeness and dated mandate revision workflow are not
  established by this lane and must retain their independent status.

No real valuation, trading, account, paid resource, deployment,
customer or research-performance claim follows.
