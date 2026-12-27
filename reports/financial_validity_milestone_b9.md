# Financial audit B9 — fixed-income cashflows, curve and model risk

Q042–Q048: priced cash flows rather than multiplying quoted yield
changes into invented bond returns. This separate offline lane is a
stipulated regular-coupon valuation model, not a traded bond portfolio,
market forecast, financing curve, licensed security feed or realized
total-return index. The existing native Treasury context research
remains untouched.

## Dated modeled par curve

The input names a three-letter currency, as-of calendar date, annual
or semiannual frequency, then an explicit complete regular coupon
maturity grid of annual par basis-point quotes. The schedule uses
fixed calendar-month roll, preserving end-of-month anchors. No
business-day, settlement, stub, or ex-coupon adjustment is invented.
For each virtual par bond with unit face and per-period coupon
c = annual_par_bp / (10,000 × frequency), recursively solve

    DF_n = (1 - c * sum(DF_j for j < n)) / (1 + c).

Every implied positive discount factor reprices its virtual par bond.
Negative modeled rates and discount factors above one are supported
when the system is internally valid. Distinguish par quotes from
discount factors and continuous zero rates; interpolation is linear in
log discount factors on ACT/365F time from D(0)=1, never extrapolation.
Missing coupon-tenor quotes, incomplete grids and nonpositive implied
discount factors reject; no silent par-grid interpolation.

## Bond, return and curve-risk conventions

The modeled single fixed-coupon bond has explicit complete regular
coupon boundaries, currency, face, frequency and annual coupon bp.
Coupon = face × annual coupon / frequency. Discount remaining coupon
and terminal principal payments only; a model price at a payment date
is after that payment. ACT/ACT regular coupon fraction gives accrued
interest as coupon × actual days since prior coupon / actual days
in coupon period; dirty = clean + accrued. No business-day adjustment,
floating coupons, defaults, callable features, taxes or actual settlement.

For a holding period, record coupon and any terminal principal received,
explicit annual effective reinvestment assumption, and a separately
modeled end-price. Frozen opening-curve roll-down values remaining
maturities on the *opening relative-tenor discount curve*, not a known
future curve. This decomposition reconciles the model terminal P&L:

    coupon cash + accrued-interest change
    + clean-price roll on frozen opening curve
    + principal cash + stipulated reinvestment interest
    + closing-model repricing difference (when supplied).

The closing modeled curve must have end-date and currency agreement.
Without it, show hypothetical frozen-curve return only, withhold
closing-curve outcome. Report every stipulated reinvestment sensitivity,
not a selected favorable rate. Duration and convexity are analytic
derivatives of PV under continuous zero-rate shifts plus centered finite
differences; each parallel scenario reports exact model price change,
linear duration, quadratic convexity and residual. Key-rate DV01 bumps
one zero-rate node at a time with log-discount interpolation; sum vs
parallel DV01 has a numerical residual (finite nonparallel shocks).
No quote-level duration, hedge instruction, or realized-return claim.

## Reproduction

    python scripts/audit_fixed_income_scenario.py --input scripts/fixtures/fixed_income_scenario.json

The committed fixture is stipulated, fictional. The independent flat
400 bp semiannual par grid has DF_n = 1.02^(-n) and a 400 bp coupon
bond opens at 100 face. A fixed holding crosses one coupon; the
stipulated closing rate scenario is not market evidence. The model
reconciles carry, roll, reinvestment and end-curve repricing; positive
rate shocks reduce the modeled straight-bond price. Forty-seven focused
tests passed, including the existing native Treasury macro and curve
suites and new maturity/coupon, reinvestment, incomplete-grid, curve
support and key-rate witnesses.

### Native-source support, not market pricing

    python scripts/audit_treasury_short_curve_support.py --source-dir SOURCE_DIR --local-research-rights-declared

This local diagnostic reuses the existing archive's exact pinned byte
and native schema admission. It counts support for a conditional
two-knot 6-month / 1-year par recursion and reports maximum model
repricing residual, never individual source quotes or market outcomes.
The full two-year semiannual grid needs an 18-month par quote;
the inspected native nominal archive lacks that tenor. The source
therefore cannot bootstrap the full two-year grid under this method
without additional explicitly modeled interpolation assumptions or a
separate dated curve source. The diagnostic does not add them.

Read-only laptop verification rechecked all existing archived source
file and receipt hashes plus the current nominal source pins. The
native historical parser admitted the existing archive and the exact
new short-grid support function ran against it. Individual source rows
and private aggregate outputs remain local; no new download, no data
publication, no executed price or historical first-publication evidence.
Existing [Treasury curve guide](treasury_curve_research_guide.md)
describes source methodology and rate-quote limitations.

Q042/Q043 have a working conditional cash-flow and explicit curve
model; real authorized security prices, cash flows and full discount
curve/source evidence remain. Q044 adds regular-coupon ACT/ACT and
ACT/365F discount-time conventions to B4's free-cash ACT/360 and
ACT/365F model; no 30/360 or nonregular coupons. Q045–048 have
verified model-only clean/dirty, reinvestment sensitivities, carry/
roll/curve-change and key-rate/parallel risk; actual instruments,
market prices, spreads, real reinvestment and external financial
review are still required.
