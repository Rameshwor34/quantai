# B60 — Actual TIPS auction inflation index and adjusted invoice

Q035 (inflation/purchasing-power context), Q042 (price versus return),
Q044/Q045 (day count and coupon/accrued cash), Q057 (real versus nominal
term structure), Q293 (operator entry point). The DOT-F16 linker holding
model is stipulated, not a reconstruction of a US TIPS legal contract.
This separate, narrowly scoped government-auction witness implements
the regular-period TIPS adjustment mechanics with actual data.

## Sources and bounds

Eight inflation-indexed US Treasury auctions Jan–Aug 2024, four original
securities (5-, 10-, 30-year maturities) and four reopenings. Only these
historical dates are queried; no prospective macro outcome. Treasury
[publication](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/treasury-securities-auctions-data),
[TIPS methodology](https://fiscaldata.treasury.gov/datasets/tips-cpi-data/),
[public reuse notice](https://fiscaldata.treasury.gov/about-us/),
[31 CFR 356 Appendix B, official 2024 edition](https://www.govinfo.gov/content/pkg/CFR-2024-title31-vol2/xhtml/CFR-2024-title31-vol2-part356-appB.html)
and [official 2025 PDF](https://www.govinfo.gov/content/pkg/CFR-2025-title31-vol2/pdf/CFR-2025-title31-vol2-part356-appB.pdf),
I.B/III.A,B. Government invoice mechanics, not secondary market price.

Exact Treasury API request (UTC capture 2026-12-27 22:17:46.711979Z;
9,248 bytes, SHA-256 `b95773c039a320275d76c3ca622ba92ce7609656e93ecea617ed5f4b35e76162`):

```text
https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?filter=inflation_index_security%3Aeq%3AYes%2Cauction_date%3Agte%3A2024-01-01%2Cauction_date%3Alte%3A2024-08-31&fields=cusip%2Csecurity_type%2Csecurity_term%2Cauction_date%2Cissue_date%2Cdated_date%2Coriginal_issue_date%2Cmaturity_date%2Creopening%2Cint_rate%2Chigh_yield%2Cprice_per100%2Caccrued_int_per1000%2Cfirst_int_period%2Cfirst_int_payment_date%2Cint_payment_frequency%2Cfloating_rate%2Cinflation_index_security%2Ccallable%2Cpdf_filenm_comp_results%2Cunadj_price%2Cadj_price%2Cunadj_accrued_int_per1000%2Cadj_accrued_int_per1000%2Cref_cpi_on_dated_date%2Cref_cpi_on_issue_date%2Cindex_ratio_on_issue_date&sort=auction_date&page%5Bsize%5D=30
```

Source PDFs: [Jan 18](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240118_3.pdf),
[Feb 22](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240222_3.pdf),
[Mar 21](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240321_3.pdf),
[Apr 18](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240418_3.pdf),
[May 23](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240523_3.pdf),
[Jun 20](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240620_3.pdf),
[Jul 18](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240718_3.pdf),
[Aug 22](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240822_3.pdf).

Independent BLS CPI-U all items US city average, NSA, 1982–84=100
(CUUR0000SA0), [public historical API request](https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0?startyear=2023&endyear=2024).
2,239 source bytes, SHA-256 `9e26dcae57a31c89b1e9239a9ff94a29ab7418b6fbe28739b70934a481aa347a`,
local captured file mtime approximately 22:17:32 UTC 27 Dec 2026. Exactly
nine required monthly levels Oct 2023–Jun 2024 consumed, no future,
seasonally adjusted, CPI-W or chained CPI series. This is a
retrospectively retrieved historical NSA series, **not a historical
as-released BLS vintage or receipt clock**. Source capture pins verify
bytes, not past availability. BLS response metadata (e.g. response time)
may differ on recapture; never silently refresh a mismatched hash.

## Calculation and findings

Reference CPI on the first day is the NSA CPI three calendar months
earlier; for subsequent days, weight the following lagged month by
(day−1)/actual days in current month. Truncate to six decimals,
round to five, do so separately for original base and settlement
reference levels. The index ratio is settlement reference divided by
frozen original dated-date reference, truncated to six and rounded to
five. Real auction clean and accrued amounts use regular cashflows,
simple first fractional semiannual discount and Treasury precision; the
adjusted clean price per $100 is real clean times index ratio rounded
to six decimals, and adjusted accrued per $1,000 is real accrued times
ratio rounded to five. Adjusted dirty per $100 adds adjusted accrued/10.

Independent PDF text (14 facts per row, 112 comparisons), exact Fraction
regular model plus separate high-precision Decimal interpolation and
direct cash-flow PV. Seven reconstructed fields per row—all **56/56**
match official API, including index ratio, both reference levels,
real and adjusted clean and accrued amounts. All 112 PDF facts agree.
Regular coupon reset does not reset the CPI base. The August bond
reopening occurs after its first coupon; 59 remaining regular payments,
accrual period starts August 15 but index base remains February 15.
Holding its real clean quote fixed, the wrong moving-base adjusted price
would be understated by $2.387215 per $100 original face.

Two original auctions have ratios below one. Applying a maturity
principal floor at invoice time incorrectly raises their adjusted clean
prices by $0.103433 and $0.047213 per $100 original face, respectively.
The maturity floor is **not** a settlement index floor, nor a floor for
interim coupon accrual.

| Auction label | Adjusted minus real clean per $100 | Current coupon-period index |
|---|---:|---:|
| Jan | -0.103433 | 0 |
| Feb | -0.047213 | 0 |
| Mar | +0.259724 | 0 |
| Apr | +0.307309 | 0 |
| May | +1.526517 | 0 |
| Jun | +1.336509 | 0 |
| Jul | +0.085937 | 0 |
| Aug | +2.403461 | 1 |

These are price-component differences for given auction invoices,
not inflation rates, monthly returns, holding returns or forward
expectations. A TIPS real auction yield is not a nominal yield, an
adjusted invoice is not a realized cash return, and neither is a zero
curve. Q057 still requires separately dated and matched nominal/real
quote support, interpretation of liquidity and risk premia, and
as-observed data. No full TIPS market valuation, premium decomposition,
account, business-day/ex-coupon, tax, stubs or actual future cashflows.

## Reproduce and verify

```bash
python scripts/audit_treasury_tips_auctions.py --source-dir /authorized/local/capture
python -m pytest -q tests/test_treasury_tips.py tests/test_treasury_coupon.py tests/test_financial_fixed_income.py tests/test_treasury_bill_auction_review.py tests/test_economic_units.py
ruff check .
```

Raw JSON and PDF bytes kept local for this run, no native rows committed.
The eight source PDF hashes appear in the audit script. Actual source
audit repeated byte-identically, stdout SHA-256
`515f01bfe6a9d0ac805763b081d61b6c70583473da2bd40f275d6f7d5d0f2211`.
89 tests (14 new), full Ruff. Existing DOT-F16 standalone script failed
without installed checkout/PYTHONPATH; fixed explicit checkout source
import, preserved exact current-runtime output (6,009 bytes, SHA-256
`ea33df6e2f296b2e8977b21b4ab47d6396c90f78bbbe5e3d32468cfc72475ad9`),
verified standalone isolated invocation and the documented terminal
nominal wealth and reconciliation residual. Its previous historical
stdout hash in DOT-F16 is different; no historical byte parity claimed.
No campaign rerun, future outcome access or actual trading.
