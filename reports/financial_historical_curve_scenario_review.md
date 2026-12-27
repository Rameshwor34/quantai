# Financial audit B32 — pinned historical Treasury curve shock windows

Q210 asks for multiple credible historical scenario windows and mapped
risk factors rather than claiming exact crisis replication. This lane
uses the already captured **actual official historical Treasury quote
archive**, privately and read-only, with fixed dates and fixed fictional
exposures. It supplements, not replaces, the generated signed factor
stress/ADV/reverse-stress lane. Treasury rates are archived indicative
annual constant-maturity par-yield quotations, not traded-security prices,
total bond returns, realized funding, or a current/actual portfolio.
No data fetch, no reopening a historical holdout, no raw archive
redistribution, no actual positions, investment advice or execution.

## Fixed windows and independent context

Declare the four date pairs before accessing the local archive in this
implementation (not an independently preregistered research study).
The dates deliberately cover unlike episodes and vary in length.
They are descriptive chosen windows around documented events, not
precise causal event windows or statistically representative samples.

| Window | Exact start to end | Independent event context |
|---|---|---|
| 2008 financial crisis | 2008-09-12 to 2008-10-10 | [September 16 FOMC minutes](https://www.federalreserve.gov/monetarypolicy/fomcminutes20080916.htm) document turmoil following Lehman bankruptcy; [October minutes](https://www.federalreserve.gov/monetarypolicy/fomcminutes20081029.htm) describe subsequent intervention. |
| 2020 pandemic stress | 2020-02-21 to 2020-03-23 | [March 23 Fed announcement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200323b.htm) describes expanded support during the pandemic. |
| 2022 tightening | 2022-01-03 to 2022-06-15 | [June 15 FOMC statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220615a.htm) records the increase in the policy-rate target range. This is a tightening episode, not asserted identical to a liquidity crisis. |
| 2023 banking stress | 2023-03-08 to 2023-03-20 | [March 12 joint Fed/Treasury/FDIC statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20230312b.htm) describes response to the banking disruptions. |

The source is the previously pinned [Treasury archives directory](https://home.treasury.gov/interest-rates-data-csv-archive/).
Reuse the independent receipt hash, exact filenames/byte lengths,
SHA pins, strict Decimal parser, date/field/duplicate and file identity
admission of [the existing Treasury macro audit](treasury_macro_pilot.md).
All three archive sources verified although this specific stress uses
only 2-year and 10-year nominal par CMT fields. Each exact endpoint must
exist and support both fields. No nearest date, forward filling,
asynchronous matching, using a bill rate as a realized cash return,
or substituting actual Treasury securities for benchmark quotations.
The source capture occurred Dec 26 2026; **historical capture-only
availability is not as-issued market data**.

## Mapping same-date coherent rate changes

For each date label in a window, define exact changes in basis points
`dy2 = 100*(2Y_quote(date) - 2Y_quote(start))` and likewise for
10Y. These are yield changes, not asset returns. Three separately
stipulated fixed nominal profiles have USD minor-unit value sensitivity
per one **positive** bp change:

| Fictional profile | 2Y sensitivity | 10Y sensitivity |
|---|---:|---:|
| Long-end concentrated | -100 | -400 |
| Short-end concentrated | -400 | -100 |
| Stipulated twist | +200 | -200 |

Fixed fictional reference NAV 1,000,000 minor units. These are
illustrative signed sensitivities only, not current verified
holdings, actual key-rate DV01 or bond price calculations. Each
stage applies `s2*dy2+s10*dy10` with exact rationals. Independently
reconcile the same P&L by level `(dy2+dy10)/2` and slope
`dy10-dy2`: `(s2+s10)*level + (s10-s2)/2*slope`.
The latter is alternative attribution, **not additional shocks**.
The linear mapping is conditionally allowed only inside a fixed
±300bp range for each factor. Unknown source fields or an observed
path date outside that domain withhold the full path extremum; a
separately supported in-domain endpoint may still be reported.
No assertion that all potential intraday, holiday, omitted source
rows or missing prices were visible. The observed worst loss is
the minimum conditional value over each **joint same-date** shock
vector (initial date has zero change), never a combination of
independent per-tenor extrema. This makes the comparison coherent
without falsely claiming calibrated correlations or diversification.

No discounting, coupon/roll, reinvestment, accrual, convexity,
credit spreads, FX, equity or liquidity shocks, exposure changes
or actual current portfolio calibration. The same exposures are
hypothetically mapped throughout each historical window, not
actual historical holdings. Different interval durations and
contexts are not directly comparable risk quantiles; no annualization.

## Verified private local source result

Actual read-only execution on the already available pinned archive
used the existing independently pinned admission reader from the repository
and exact new module; no code writes to the user's local checkout.
The source receipts and raw files remained local. Two in-memory
evaluations yielded identical canonical receipt
`bad92736e62ce65b6bd979467eace0f3195d1dfa35feb13c335fdef0da5d4fa1`.
Source receipt `39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3`.
The original source archive is unchanged. A separately implemented
read-only PowerShell decimal CSV calculation, after checking the exact
nominal file hash, independently reconciled both endpoint changes and
all three joint path minima for every one of the four windows. No raw
levels or row contents were emitted.

| Window | Observed source-date labels | Complete same-date 2Y/10Y | Exact endpoints | Outside domain |
|---|---:|---:|---|---:|
| 2008 | 21 | 21 | Yes | 0 |
| 2020 | 22 | 22 | Yes | 0 |
| 2022 | 114 | 114 | Yes | 0 |
| 2023 | 9 | 9 | Yes | 0 |

All 166 observed source-date labels and all 12 profile-window mappings
were supported. This is measured source-label support, not externally
certified calendar completeness. Fixed profiles show differing conditional
outcomes across the four windows and paths; full numeric derived values
can be reproduced in the private local receipt, not the public repository.
No raw source levels or realized market rows were copied into the
repository. Receipt digest and aggregate source support are provided
for reproduction, not commercial redistribution/rights certification.

## Reproduce and remaining evidence

```sh
PYTHONPATH=src python scripts/audit_historical_curve_scenario_review.py --source-dir PRIVATE_PINNED_TREASURY_FOLDER
```

The supplied path must be the existing pinned archive directory.
Review the derived output locally; do not publish without checking rights.
47 distinct local tests passed, including eight new fixed endpoint,
exact independent level/slope and coherent same-date worst-path tests,
missing-data/linear-domain withholding and pin gate, along with the
existing native Treasury and curve research regression tests. Scoped
Ruff passed. The prior main CI passed; new review CI remains dependent
on an open pull request.

Q210 is **partial evidence gate**, now with actual retrospective
source support rather than only generated shocks. The remaining gates
include verified current exposures, as-issued historical vintages,
credit/FX/equity and other factor coverage, coherent multivariate
joint shocks, nonlinear valuation/cashflows, actual liquidity and
independent scenario calibration. Related Q217 receives limited same-date
two-factor coherence evidence, not a calibrated joint crisis distribution
or cross-asset correlation estimate. No exact historical portfolio
replication, actual P&L, or regulatory stress certification is claimed.
