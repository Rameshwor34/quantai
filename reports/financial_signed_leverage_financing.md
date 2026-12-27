# Financial audit B21 — signed exposure and stipulated financing stress

Q193 asks to distinguish gross and net exposure when shorts are
present and check scenario-defined financing limits. Q192 asks to
separate free, reserved, unsettled and collateral balances and their
accrual rules. Q214 asks to combine valuation shock, conditional
collateral calls and available cash. This new read-only fictional
fixed-opening book is the portfolio-level equity bridge not supplied
by the existing generated borrower evidence or cash-loan review.
It complements B4 free-cash accrual, B19 lot/settlement arithmetic,
DOT-F11 dated liquidity/asset-liability schedules, and earlier
isolated generated borrow and cross-venue evidence. It does not
change their behavior, extend the native long-only backtester to
short orders, or claim actual financing.

## Evidence and accounting

Use one explicitly declared base currency and minor unit scale, at
most 64 distinct fixed nonzero signed positions and 16 scenarios.
Long marks have an explicit long-asset reference basis; short marks
have a short-cover reference basis, not an executable quote. Reuse
the strict multicurrency JSON, UTC clocks, exact minor-unit and rational
conventions. No future observed source may supply a valuation,
position quantity or stock-loan count to a current complete review.
Opening position and disjoint balance coverage is explicitly declared;
each position mark and each required short loan claim has separate
source/observation time, checked for ordering and age against the
common valuation instant. Missing, stale or not-yet-observed marks,
loan or ledger coverage withhold full NAV, full exposure ratios,
accrual and constraint conclusions. Show supported marked subsets
(not NAV) and separately obsolete mark references only where opening
quantities are current; a fresh mark alone does not establish current
exposure using stale or unavailable position quantities. Known loan
shortages and recalls are adverse disclosed conditions, not missing
evidence and not automatically corrected. An observed claim is not
independent verification of its truth.

At a complete point let L be the absolute marked long position
value, S the absolute short marked liability, C the sum of the
disjoint owned free, reserved, restricted short proceeds and posted
cash collateral buckets, R unsettled receivables, P unsettled
payables, D debt principal and F already accrued cost payable.
Equity NAV = L + C + R − S − P − D − F. Short proceeds appear only
in the restricted proceeds bucket if declared there, not again as
sale income; posted collateral is still owned at stipulated face
value and counted once, not simultaneously in free cash. Payables,
debt principal and existing costs are disjoint liabilities. The
contract requires that the caller not include one account amount
twice under different classifications; it cannot prove that
independently. No cross-currency conversion, derivative notional,
counterparty netting or external borrower authentication is inferred.

Gross risky marked exposure is L+S and net risky exposure is L−S.
Both divide by positive equity NAV, not invested amount or gross
assets. Debt principal/equity is measured separately, not mixed into
risky gross. When equity is zero or negative, ratios are undefined
and the positive-equity condition is breached; negative net risk
remains signed. Exact rational arithmetic preserves fractional
minor units, and the independent opening equity plus signed mark
change plus net accrual bridge reconciles to terminal assets minus
liabilities.

## Stipulated funding and collateral scenarios

BASE must have zero days and unchanged marks. Each additional
scenario has a bounded number of actual days, ACT/360 or ACT/365F
and explicit terminal per-instrument proportional mark shocks.
For fixed opening balances, each of the four cash buckets,
unsettled receivables and payables, and debt principal has its own
stipulated simple annual basis-point rate (zero is explicit, not a
default). Each outstanding stock loan has a separately stipulated
rate applied to all declared outstanding loan units, including
unused units, at the fixed opening short cover reference. Terminal
marks change after the opening-balance interest model; there is no
assumed intervening price path. Negative deposit/receivable rates
are liabilities; positive liability and borrowing rates are
expenses. Exact positive income and expense amounts are separately
recognized in the scenario NAV but are not posted, paid, compounded,
or spendable. No implicit interest on an already accrued cost payable.

Compare ratio caps/floors for gross, signed net and debt/equity;
a specified free-cash floor; stock-loan unit coverage and recalls;
and the collateral requirement. Required eligible collateral =
terminal absolute short marked liability × stipulated collateral
ratio. Eligible collateral is already posted collateral and
restricted short proceeds, each multiplied by its separately
declared eligibility fraction. Neither eligibility haircut nor
a breach automatically changes economic NAV.

As a separate hypothetical Q214 diagnostic, if a positive eligible
gap were met only by new cash at the same posted-cash eligibility
fraction, show the least integer minor-unit cash amount that would
cover it (ceil of gap/fraction), the gap relative to opening free
cash, and the further gap if the specified free-cash floor
must remain. At zero eligibility, no finite such amount exists for
a positive gap. These are conditional arithmetic amounts with
no margin policy, call timing, release, settlement, automatic
transfer, borrowing or liquidation generated. Receivables,
restricted or reserved cash and unpaid modeled accrual are not
free cash or buying power. DOT-F11 remains the independent dated
scheduled liquidity and timing-bound lane.

## Fictional independent arithmetic witnesses

```sh
PYTHONPATH=src python scripts/audit_financing_exposure.py --fixture scripts/fixtures/financial_financing_exposure_synthetic.json --format markdown
PYTHONPATH=src python scripts/audit_financing_exposure.py --fixture scripts/fixtures/financial_financing_exposure_incomplete_synthetic.json
```

All figures below are generated minor units. BASE long 100,000,
short liability 60,000, owned cash 55,000, unsettled receivable
5,000, payable 4,000, debt 20,000, accrued costs 1,000.
Equity 75,000, risky gross 160,000 / 75,000 = 32/15, signed
net 40,000 / 75,000 = 8/15. Eligible posted/restricted proceeds
40,000, required 39,000 under the expressly fictional 65%
threshold; free cash remains 12,000.

The stipulated adverse terminal mark shock −20% long / +30%
short leaves long 80,000, short liability 78,000, gross
158,000 and net 2,000. Over 36 days ACT/360, separate cash
and receivable income is 24+0+20+50+10=104; expenses are payable
8, debt 60 and loan 600=668. Equity 75,000−20,000−18,000
+104−668=36,436; gross/equity approximately 4.34×, while
net/equity only approximately 0.055×. Gross cap is breached
despite nearly flat net. Eligibility fractions fall to 75%,
leaving 30,000 eligible versus 50,700 required: gap 20,700.
A stipulated cash-only coverage diagnostic implies 27,600 of
new cash at that same fraction, 15,600 more than the declared
free pocket, or 25,600 more preserving the fictional 10,000
free-cash floor. No transfer or call is performed. A complete
positive-equity net-short fixture independently shows a
negative net ratio and a large gross ratio; zero/negative equity
tests withhold divisions.

The incomplete fixture has a stale old long mark reference of
100,000, no observed short mark and no observed short loan.
Complete NAV, ratios, accrual and constraint conclusions are
withheld; no missing value becomes zero or stale current NAV.

## Tests and remaining external gates

Final generated local reports reproduce exact bytes:
- complete: `8f9cd4c453613aca1ac62259a4411257f65dd207666ea4cd0605289d2910dc3b`
- incomplete: `0d7a11a5f951e6e0d776904b3d23b7ceadc508135eeb5b0ce2e700b3e694c395`

168 distinct focused checks passed in the final combined suite, including all six leakage tests, existing cash accrual, generated loan/funding/borrow and cross-venue reviews, integer-lot and issuer concentration tests. All 47 new focused checks include independent arithmetic, negative/zero equity, signed net shorts, exact boundaries and fraction/rounding checks, extra borrowed units, stale/future or missing claims, zero collateral eligibility, inadmissible contracts and the local JSON/Markdown entry point. Both new JSON examples reproduced exact bytes. The existing DOT-F11 liability CLI also ran successfully; it was not changed. Scoped Ruff passed.

Q193 is implemented and verified within a fictional single-currency
fixed-opening scope, not a broker margin model. Q192 and Q214
remain partial evidence gates: the disjoint buckets, exact
stipulated accrual, collateral eligibility and cash-only amount
are model improvements; actual account ledgers, permissible
funding activity, independently evidenced financing terms,
collateral valuation, settlement/transfer rights, clearing,
timing of margin calls, and actual applicable terms remain external.
No real positions, trades, customer, funds, order, margin action,
commercial readiness or performance claim follows. Both fixtures
are fictional with LF checkout policy; only code, generated
examples and model documentation are published.
