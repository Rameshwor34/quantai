# B74 — Dated uncleared-swap collateral haircut schedule and pool boundary

**Q080/Q214/Q101/Q103/Q115.** A bounded documentary implementation of
the US CFTC's 2025 annual CFR snapshot for standardized margin collateral
haircuts on uncleared swaps. This is not a current legal determination,
an actual broker/clearinghouse agreement, a margin requirement calculator,
client eligibility review, legal/compliance guidance, or a transfer.
All market values, contracts, agreement and eligibility flags in the
examples are fictional.

## Primary documentary basis and scope

[17 CFR §23.156, April 1, 2025 annual edition](https://www.govinfo.gov/content/pkg/CFR-2025-title17-vol1/xhtml/CFR-2025-title17-vol1-sec23-156.html)
specifies acceptable collateral, prohibited issuer categories and the
standardized haircut schedule for required initial and variation margin.
It distinguishes variation collateral exchanged with a swap entity
(immediately available permitted-currency cash) from collateral with a
financial end user (eligible assets under the initial-margin list
subject to its limitations). This rule has a specific covered-swap-entity
scope; the code does not assume it applies to an exchange-traded future,
ordinary retail broker account, a particular person, or every uncleared
swap. It requires a stipulated covered-rule applicability flag and a
specific counterparty type before any arithmetic. The earlier
[2016 CFTC final rule and explanation](https://www.cftc.gov/LawRegulation/FederalRegister/finalrules/2015-32320-0.html)
explains the additive currency mismatch adjustment, the specific major
currency cash variation margin exception, and the noncash initial
margin exception tied to an eligible agreement's one designated
termination currency. This is explanatory context, not verification of
a specific agreement or an assessment of any later amendment.

The dated schedule states the following asset-level haircuts for the
reviewed categories, *assuming the assets actually qualify*:

| Eligible asset category (conditional) | Base haircut |
|---|---:|
| Cash | 0% base; applicable currency rule separate |
| Government/related debt, residual maturity below one year | 0.5% |
| Government/related debt, one through five years | 2% |
| Government/related debt, above five years | 4% |
| Corporate debt, below one year | 1% |
| Corporate debt, one through five years | 4% |
| Corporate debt, above five years | 8% |
| S&P 500 or applicable related-index common equity | 15% |
| S&P 1500 Composite or applicable related index excluding S&P 500 | 25% |
| Gold | 15% |

The code accepts caller-declared maturity bands, verified-here only
as categorical input, not construction of an actual maturity,
index membership, issuer or security-eligibility classification.
Government instrument guarantees, corporate debt acceptability,
applicable index, prohibited affiliated/financial issuer and other
statutory eligibility conditions require independent evidence.
Unknown explicit eligibility, issuer status, collateral cash
availability or rule applicability blocks full recognized value.
Unreviewed fund structures are not silently assigned a debt haircut.
No actual security, index roster, regulator acceptance or legal
agreement has been fetched for those purposes.

The cross-currency haircut where applicable is an additional **8
percentage points**, not a sequential residual-value multiplier.
For initial margin, a documented single designated termination
currency payable to the non-posting counterparty can qualify a
different-denomination eligible asset for the noncash exception;
the code requires the explicit caller-attested designation, not
merely currency similarity. An unknown agreement withholds the
initial mismatch valuation; the designated-currency IM cash nuance
is outside this bounded review rather than decided without evidence.
For variation margin, immediately available USD or other attested
major-currency cash can qualify for the cross-currency exception;
the IM termination-currency exception is not carried into noncash
variation collateral. Same settlement-currency cash does not
need a mismatch deduction. No arbitrary currency labelled "major"
by the code; that status is a separate caller stipulation.

The source's monitoring requirements and separate
[§23.157 custody arrangements](https://www.govinfo.gov/content/pkg/CFR-2025-title17-vol1/xhtml/CFR-2025-title17-vol1-sec23-157.html)
are not implemented as a real custody system, rehypothecation
permission, daily automatic margin transaction or verified legal
netting agreement. Exact historical receipts and current
account-specific compliance remain unknown. No raw market data or
actual customer records have been ingested.

## Exact conditional arithmetic

Existing generic `paper_collateral_haircut` supports declared
arbitrary haircuts, local minor values and direct FX bid marks with
two isolated hypothetical pools. B74 does not replace that model;
its distinct input is a **dated sourced haircut schedule and
eligibility/exception rule** with already translated fictional
settlement-currency market values. The supplied value is not an
actual FX mark; no conversion, bid/ask or market liquidity is
manufactured here. Compute recognized value as
V × (10,000 − asset haircut bps − FX haircut bps) / 10,000 exactly.
Retain fractional minor units, not an invented venue rounding
convention. Unknown rows never become zero; explicitly ineligible
rows contribute known zero. Duplicate collateral IDs in a bounded
single pool fail; a caller-declared incomplete pool or unresolved
row suppresses full credit and shortfall while displaying the
known recognized subset. There is no cross-pool offset or reuse.

Seven fictional witnessed cases, each with stipulated 100,000
settlement-currency major units of already translated eligible value:

| Case (all hypothetical) | Total haircut | Conditional recognized amount |
|---|---:|---:|
| IM foreign government debt, one–five years, no exception | 10% | 90,000 |
| IM foreign corporate debt, above five years, no exception | 16% | 84,000 |
| IM government debt in attested single termination currency | 2% | 98,000 |
| IM eligible major-currency cash, no exception | 8% | 92,000 |
| VM eligible major-currency cash from financial end user | 0% | 100,000 |
| VM eligible foreign government debt from financial end user | 10% | 90,000 |
| VM eligible major-currency cash from swap entity | 0% | 100,000 |

The same foreign government debt is excluded from swap-entity VM
cash-only scope; an unresolved IM termination agreement withholds
its conditional credit. Multiplying 0.98 × 0.92 for the first case
would incorrectly credit 90,160 instead of 90,000, an overstatement
160. Exact arithmetic also demonstrates a stipulated requirement
110,000 with the first asset and 10,000 same-currency cash gives
recognized 100,000 and a conditional difference 10,000, not an
actual margin call or available funding.

## Verification and evidence gates

`python scripts/audit_uncleared_swap_collateral_schedule.py` repeated
byte-identical output SHA-256
`271094f4bb6069a4bda0bb527a62672d45c5d3c921afa741483e5c42e40ed4a4`.
Fourteen independent direct Decimal value and haircut checks on the
seven cases; exact additive comparison, pool coverage and conditional
ineligibility tests. Full Ruff passed; 44 focused tests (32 new
schedule/eligibility/pool checks plus 12 existing arbitrary haircut
tests) all passed, no failures/skips, JUnit
`e295600a56bdfc839a72074c2c90dcaa4d5d3f0cc7a61c3f8caa344ceb`.
No existing collateral fixture, output or historical study changed.

Q080/Q214 remain partial: one actual dated public schedule and
conditional exact arithmetic, still need actual agreements, proper
regulatory scope, independently eligible positions/FX marks, cash
availability, segregation, concentration limits, real custody and
margin reconciliation. Q101/Q103 gain public documentary snapshot
and regulatory explanation without claiming historical market
receipt. Q115 adds exact additive basis-point handling in a separate
scope, not universal collateral semantics. This is a research
illustration and not legal/compliance or investment advice.
