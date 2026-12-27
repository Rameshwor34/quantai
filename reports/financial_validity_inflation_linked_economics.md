# Financial audit Q035/Q057 — inflation-linked holding economics

This standalone model complements B9 regular fixed-rate bond pricing
and does not convert the existing macro CPI or Treasury real-yield
archives into purported actual bond prices. The fixture is wholly
stipulated, including CPI vintages, terms, prices, issue, payment,
observation, and valuation clocks; no actual CPI or reference data
was acquired. No U.S. TIPS or other actual linker-specific contract
terms, issuance rights, market price, tax, fair value, or execution
is implied.

    python scripts/audit_inflation_linked_economics.py --input scripts/fixtures/inflation_linked_scenario.json

## Reference index and known-time boundary

Monthly CPI-like levels have explicit YYYY-MM label, completed
month publication and observation times. Under the *stipulated*
index policy, on each valuation/payment calendar date d, use
the two months beginning M(d)-lag; weight of right month is
(d.day-1)/days_in_month(d). Select the latest publication vintage
observable by that exact date-and-time cutoff, not the file's
latest retrospective revision. On the first day the second
month has zero weight and is not required. Missing supported
month withholds the complete model holding return; no backfill.
The issue-time reference index is frozen as denominator for
all later payment/valuation ratios, even after later revisions.
Actual financial instruments may have specific rounding,
non-revision, business-calendar, index-disruption or lag rules
not represented by this explicit model.

B9 regular annual/semiannual coupon schedules are reused. The
model coupon cash = original face x real coupon rate / frequency
x current lagged-index ratio. At maturity, indexed principal =
original face x ratio. If explicitly selected, a maturity principal
floor tops this up to original face, not coupon, and never
infers a payment. All in-period payment dates have separate
explicit modeled cutoffs; opening/closing valuation convention
is after payments on those dates. No actual cash statement,
issuer entitlement or evidence of reinvestment. A stipulated
annual effective nominal reinvestment rate compounds modeled
cash to end over ACT/365F calendar-day horizon.

For a supplied real clean quote per 100 indexed face, nominal
clean = original face x real clean quote /100 x current ratio.
B9 ACT/ACT regular coupon real accrued amount multiplied by current
ratio gives nominal accrued. Dirty is clean plus accrued.
Ending dirty at maturity after modeled payment is zero; no
ending clean quote on that date. Embedded maturity floor in a
quoted real clean price is not revalued or added again. There
is no fair-price curve or floor-option valuation. Source times
must match requested valuation cutoffs; if quote becomes known
later, record it and distinguish descriptive modeled return
from trading-time knowability. Opening/ending dirty, nominal
coupons, principal/floor and reinvestment reconcile nominal P&L.

## Real purchasing-power and compensation

Separate supplied price-level observations at economic opening
and ending dates with reporting-time publication/observation
clocks. Real purchasing-power holding return is nominal wealth
factor divided by ending/opening price-level factor, less one.
This is ex-post scenario deflation, not the lagged bond's
index ratio, real coupon rate, or forward forecast. If such
price-level data are absent, real holding return withheld.

Same-currency same-maturity stipulated nominal and real
continuous zero-rate quotes at exact same reference cutoff
give annual continuous-rate difference (conditional inflation
compensation); mechanically exp(spread*T)-1 over ACT/365F.
It is not pure expected inflation and does not identify
liquidity, risk, indexation and other embedded premia.
Mismatched reference clocks rejected, observed-after-cutoff
availability visible. No assumption Treasury par yields
are executable matched zero curves.

## Executed numerical witness

Two actual local CLI runs returned equal 6,172 bytes, SHA-256
7498c01e3d378e3237191decb76517f294b845eb28b390956d9cd1760ff62435
on the local CPython runtime. Independent hand checks:

- Fictional issue 15 Jan 2025: CPI reference 100 frozen;
  a later revision to one denominator month (102) is not
  retroactive. 15 Jul 2025 reference = 103+(105-103)*14/31
  =103.9032258065. A later-observed revision to April 2025,
  even published before 15 July, cannot enter that fixing.
  1-unit real semiannual coupon pays 1.0390322581 nominal.
- 15 Jan 2026 reference 99; indexed principal 99, explicit
  maturity floor adds 1 (principal cash 100), coupon remains
  0.99 (not floored). Nominal reinvestment assumption 400 bp
  over the 184 days from midyear payment: terminal nominal
  wealth 100+0.99+1.0390322581*1.04^(184/365)
  =102.0497799545 on opening dirty 100.
  Nominal holding return 2.0497799545%, real purchasing-power
  return 4.1324285250% on separate price-level factor 0.98.
  P&L residual under 1e-12. No-floor sensitivity reduces
  terminal wealth exactly by 1.
- Independent mid-period purchase between coupons uses
  explicitly added stipulated monthly levels and supplied
  real clean price: nominal accrued 0.5045303867 equals
  (90/181)*(101+14/30)/100. At 15 July ending after coupon,
  nominal clean = 101*(103.9032258065/100), no accrued and
  no terminal principal payment; real return withheld without
  separately supplied price-level endpoints.
- Missing coupon-reference month and issue-time original
  (later revised value alone is insufficient) withheld.
  Matched 450 nominal and 180 real continuous zero bp
  difference = 270 bp; mechanical horizon compensation,
  not an inflation expectation.
- Ruff passed on two new Python files. No test suite added
  or rerun.

Q035: scoped linker cashflow, price conversion, principal floor and
separate real purchasing-power arithmetic. Actual contractual
indexation conventions, prices, coupon/payment and observed vintage
data remain unresolved. Q057: scoped matched model zero-rate
inflation-compensation difference, not the decomposition of
actual inflation expectations vs risk/liquidity premia.
Q041 remains externally gated: modeled vintage selection
cannot substitute for actual authorized ALFRED/CPI vintages.
