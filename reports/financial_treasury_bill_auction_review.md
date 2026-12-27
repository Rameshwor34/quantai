# B57 — actual Treasury bill auction price, accrual and funding distinctions

**Q042/Q043/Q044/Q052/Q115.** PDF pp.12–13 asks to distinguish yields, actual
cash flows, par/zero curves, day counts, funding/discounting curves; p.19
Q115 asks to retain native and transformed units. This review adds actual
public auction issue prices and exact contractual bill cash-flow arithmetic.
It is not a traded total-return series, a contemporary yield curve, a
live funding quote, or a market calibrated model.

## Actual source cohort and rights

The U.S. Treasury Bureau of the Fiscal Service [Treasury Securities Auctions
Data](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/treasury-securities-auctions-data)
provides official auction records; the [Fiscal Data licensing
page](https://fiscaldata.treasury.gov/about-us/) explicitly permits
noncommercial and commercial copying, adapting and reuse of its data.
The small 12-field responses for three fixed issue-date filters were obtained
from the documented API on December 27, 2026, without credentials.
The complete returned filtered results (11 bills; 7,569 bytes across three
JSON files) and source links, exact sizes, SHA-256 pins and UTC acquisition
times are saved in `scripts/fixtures/treasury_bill_auction_public`.
No private financial data, keys, other markets, or full database downloaded.
Current capture is not a proof of the original availability time.

Each row independently crosschecked against its corresponding 11
official linked auction-results PDFs, acquired from the Fiscal Data
published-results archive and pinned in the same receipt. The offline
replay uses the stored factual PDF field transcription; optional PDF mode
reruns actual byte and text extraction checks using Poppler `pdftotext`.
All 11 PDFs were downloaded and rechecked twice in the actual cloud run;
PDF binaries are not committed. Each row's CUSIP, three dates, displayed
price, discount and coupon-equivalent yield agree across representations;
the PDF's actual-day term matches the issue-to-maturity calendar count.
API record date is not a capture timestamp. Several bills are re-openings,
and the same CUSIP 912797PN1 appears in May and July as distinct issue cohorts.

## Exact results

| Issue date | Days | CUSIP | Bank discount (%) | Price per $100 | Coupon-equivalent yield (%) | Year basis / method |
|---|---:|---|---:|---:|---:|---|
| 2024-01-25 | 42 | 912797GQ4 | 5.280 | 99.384000 | 5.401 | 366 / simple |
| 2024-01-25 | 91 | 912797HG5 | 5.225 | 98.679236 | 5.383 | 366 / simple |
| 2024-01-25 | 182 | 912797JT5 | 5.020 | 97.462111 | 5.237 | 366 / simple |
| 2024-01-25 | 364 | 912797JR9 | 4.570 | 95.379222 | 4.814 | 366 / long |
| 2025-05-15 | 42 | 912797NW3 | 4.245 | 99.504750 | 4.325 | 365 / simple |
| 2025-05-15 | 91 | 912797PN1 | 4.300 | 98.913056 | 4.408 | 365 / simple |
| 2025-05-15 | 182 | 912797QQ3 | 4.105 | 97.924694 | 4.250 | 365 / simple |
| 2025-05-15 | 364 | 912797QN0 | 3.930 | 96.026333 | 4.107 | 365 / long |
| 2025-07-03 | 42 | 912797PN1 | 4.340 | 99.493667 | 4.423 | 365 / simple |
| 2025-07-03 | 91 | 912797MS3 | 4.235 | 98.929486 | 4.340 | 365 / simple |
| 2025-07-03 | 183 | 912797RA7 | 4.110 | 97.910750 | 4.256 | 365 / long |

Source: [Treasury Fiscal Data official auction dataset](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/),
specific source URLs and PDF pins in the fixture's receipt. Representative
official result PDFs: [Jan 23, 2024 364-day](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240123_2.pdf),
[May 12, 2025 182-day](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250512_1.pdf),
[May 13, 2025 364-day](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250513_1.pdf),
[June 30, 2025 183-day](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20250630_1.pdf).

The rule is [31 CFR Part 356 Appendix B](https://www.treasurydirect.gov/files/laws-and-regulations/auction-regulations-uoc/31-cfr-part-356.pdf)
and [Treasury pricing explanation](https://treasurydirect.gov/marketable-securities/understanding-pricing/).
Use actual calendar days r; bank discount fraction d on face/360 gives
P=100(1−dr/360), round P to six decimals. Coupon-equivalent annual rate
uses price as denominator, and y is 365 or 366 for the year following
issue. For r≤y/2, i=(100−P)y/(Pr). For longer terms, solve
P[1+(r/y−1/2)i](1+i/2)=100. The implementation uses an exact rational
bracket, checks signs and both rounded bounds; the independent test uses
60-digit Decimal quadratic root. Short/long comparison uses 2r versus y,
not a fixed 182-day threshold. Direct leap-day issue anniversary is outside
this bounded reviewed method and fails closed. All **22 price and
coupon-equivalent yield results** match official display precision.

Using the simple expression incorrectly for the 364-day issues would give
4.871% and 4.149% (instead of 4.814% and 4.107%). The near-boundary
183-day example rounds to the same display under the incorrect simple
method, but it still legally requires the long formula; a rounded equality
is not convention validation. This is not tax advice or a trade recommendation.

## Separate cashflows, discount ratios, and financing scenario

The native issue-price and promised single maturity redemption give the
zero-coupon issue-price/redemption ratio P/100 and contractual gross
cash yield (100−P)/P on the purchased invoice, conditional on full redemption
and holding from issue. Neither the annual bank discount nor the displayed
annual coupon-equivalent yield is this cash yield. No trade costs, taxes,
actual ownership, execution, secondary-market mark, or reinvestment inferred.
Each issue cohort includes two different auction dates; do not label these
ratios a synchronous observed zero curve or bootstrap a par curve from them.
No extrapolation, valuation cutoff or future return claim.

The explicit typed registry converts each native annual quotation separately
to annual bp, with distinct instrument/issue/quote identities; identical
scales do not authorize comparisons by the registry. The existing exact
unit and historical reports are unchanged. The loan sensitivity retains
the security cashflow and financing cashflows separately. For each
$100 face, both *fictional* secured and unsecured scenarios finance 80%
of its auction invoice; distinguish 4% versus 6% annual simple
ACT/360 stipulated financing. Interest, principal, debt due and redemption
less debt due are exact rational values, not a profit claim. Collateral
haircuts, fees, credit eligibility, default, margin, real funding term
structures and opportunity cost are omitted. The rate assumptions are
not SOFR, not actual borrowers' rates or a discount curve. Actual entity
funding evidence remains absent.

## Verification and replay

```bash
python -I -B scripts/audit_treasury_bill_auctions.py
# Optional with the exact referenced official PDFs present locally:
python -I -B scripts/audit_treasury_bill_auctions.py --pdf-dir <pinned-pdf-folder>
```

Default replay distinguishes verified API bytes and stored factual PDF
transcription from actual PDF byte recheck. Strict bounded files, per-file
SHA-256 and pagination/no-next gates; missing/changed files, identity or
price mismatches, impossible dates and unsupported conventions fail closed.

Receipt SHA-256 `6a8b9db1d08a9444f93afb5bc6901902de053197556916e50c44293df92a36f8`.
Actual 11-PDF runtime body
`15dce99094b3137726a4280e3e23a845f0558195b9c123977dd0e8811e19ad24`,
stdout `754c51ad6a2eb30b71884c9229687e40238a042448228d72e793fa8cd6eb55c9`;
two actual PDF-mode runs byte-identical. Offline replay body
`11f11b4573d9425138658e58d940038acb8cbfacd2a25218f941a7be76f6d615`,
stdout `7864f3a5808073dfb5a7328af2d3276eb8e92427a4e2c5c7ec2aad80084cbe5b`.
46 combined tests (10 new) incl exact independent Decimal price and
coupon-equivalent yield, basic cashflows, distinct funding assumptions,
typed conversion rejection, leap and maturity boundary, corrupted
input and isolated CLI determinism. Full Ruff clean. Q044 remains scoped,
Q042/Q043/Q052/Q115 partial; no broader market or issuer/funding curve
closure. No previous source, historical holdout or B45 prospective CPI freeze changed.
