# B58 — Actual fixed-coupon Treasury auction invoice reconciliation

## PDF audit scope

Q042 (yield vs cash return), Q044 (day count), Q045 (coupon schedule and clean/dirty
reconciliation), Q046 (coupon reinvestment policy and sensitivity). Extends B9
conditional curve-based model and B57 bill auction evidence, without treating a
Treasury auction yield as a zero curve or a realized holding-period return.

Actual public official results: two securities (10-year note and 30-year bond),
each original February 2024 issue and two March/April reopenings. Same coupon
and maturity within each family. Six auction dates, three common settlement
date labels; distinct auction dates are **not** synchronized valuation instants.
Selection is a bounded methodological witness, not a representative sample.

Sources:
- [Treasury Fiscal Data auction documentation](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/treasury-securities-auctions-data)
- [31 CFR 356 Appendix B, 2025 official edition](https://www.govinfo.gov/content/pkg/CFR-2025-title31-vol2/pdf/CFR-2025-title31-vol2-part356-appB.pdf), sections I.B and II.A/D.
- [Treasury public reuse notice](https://fiscaldata.treasury.gov/about-us/).
- [Feb 7 result](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240207_2.pdf),
  [Feb 8](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240208_3.pdf),
  [Mar 12](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240312_2.pdf),
  [Mar 13](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240313_2.pdf),
  [Apr 10](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240410_2.pdf),
  [Apr 11](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/results/R_20240411_3.pdf).

Exact scoped API request (capture UTC 2026-12-27 21:15:35.225764Z, not historical
receipt time):

```text
https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?filter=cusip%3Ain%3A%2891282CJZ5%2C912810TX6%29%2Cauction_date%3Agte%3A2024-02-01%2Cauction_date%3Alte%3A2024-04-30&fields=cusip%2Csecurity_type%2Csecurity_term%2Cauction_date%2Cissue_date%2Cdated_date%2Coriginal_issue_date%2Cmaturity_date%2Creopening%2Cint_rate%2Chigh_yield%2Cprice_per100%2Caccrued_int_per1000%2Cfirst_int_period%2Cfirst_int_payment_date%2Cint_payment_frequency%2Cfloating_rate%2Cinflation_index_security%2Ccallable%2Cpdf_filenm_comp_results&sort=auction_date&page%5Bsize%5D=20
```

Source API 5,420 bytes, SHA-256
`1c04a995e80a234a134474910b66674251c37b06b2423c6419fad4b1415ae4d8`.
Six official PDFs pinned individually in the audit script, exact bytes locally
verified, raw API/PDF bytes **not committed**. Reproduction requires local
`api.json` and six matching PDFs in an explicitly supplied source folder.
If a source later changes bytes, the captured audit fails closed; no silent
substitution. It does not infer past availability clocks.

## Model and independent check

Face 100, semiannual coupon C/2 (C is annual percentage coupon), dated date
original accrual anchor, issue date settlement; a first normal period only.
Let s be actual calendar days in the first period, r remaining days. Compute
the annual nominal auction yield y as a fraction, v=1/(1+y/2), n the number of
payments *after* the first. Dirty unrounded PV is
`(C/2 + (C/2)*sum(v^k,k=1..n) + 100*v^n)/(1+(r/s)*y/2)`.
Zero yield uses n directly. The accrued amount on face 1,000 is rounded
half-up to five decimals, divided by ten for face 100, and subtracted before
rounding clean price to six decimals. Actual payment invoice is that rounded
clean plus the rounded accrued amount per 100, not a second inferred yield.
Coupon dates roll on the original anchor, principal only at maturity.

Independent Decimal direct cash-flow discounted sum vs Fraction annuity,
existing B9 accrual check and separate forward coupon-account recurrence.
The original issue API has null accrued interest; PDF explicitly states
none, so only that identity has a confirmed zero. Reopening requires a
published non-null amount, retained original date and normal first-period
metadata. PDF independently checks 11 source facts per auction (66);
all six clean prices and all six accrued amounts reconcile (12 checks).
In one April note reopening, using unrounded accrued interest instead of the
prescribed invoice precision changes the six-decimal clean display by one
unit; the rounded accrued convention is material at the stated precision.
All first periods have 182 actual days; elapsed days 0, 29, 60, respectively.
Each note has 20 remaining coupon payments and each bond has 60.

## Reinvestment sensitivity

Contractual nominal dates, not actual bank payment or execution times:
coupons credited at their scheduled date and reinvested for whole remaining
semiannual coupon periods at a stipulated constant nominal annual rate
0%, 2%, 4%, 6%, with semiannual compounding. Principal does not earn
additional coupon reinvestment. Terminal cash divided by initial **dirty**
invoice (not annualized):

| Cohort | 0% | 2% | 4% | 6% |
|---|---:|---:|---:|---:|
| Original note | 1.410678 | 1.451366 | 1.497281 | 1.549134 |
| Original bond | 2.317436 | 2.786506 | 3.487457 | 4.548171 |
| First note reopening | 1.414492 | 1.455290 | 1.501329 | 1.553322 |
| First bond reopening | 2.298415 | 2.763635 | 3.458832 | 4.510840 |
| Second note reopening | 1.454541 | 1.496495 | 1.543837 | 1.597302 |
| Second bond reopening | 2.421512 | 2.911648 | 3.644078 | 4.752429 |

These are cumulative ratios over different multi-year maturity horizons,
not comparable annual returns or a recommendation. No actual reinvestment,
financing, fees, investor holdings, market secondary price, market total return
or historical point-in-time data is demonstrated. TIPS, floating rates,
callable bonds, original stub periods, reopenings after first coupon,
business-day and ex-coupon rules and distressed instruments remain outside
the reviewed model.

## Reproduction and verification

```bash
python scripts/audit_treasury_coupon_auctions.py --source-dir /authorized/local/capture
python -m pytest -q tests/test_treasury_coupon.py tests/test_financial_fixed_income.py tests/test_treasury_bill_auction_review.py tests/test_economic_units.py
ruff check .
```

Actual PDF-mode run repeated byte-identically, stdout SHA-256
`465d84bface572e79881ff074b42b36f239b227a55d2d3128d6ab46badd28792`.
64 focused tests passed (18 new synthetic model/boundary tests), full repository
Ruff passed, no actual native data included in the commit. External gates are
unchanged: actual receipt clocks, secondary prices, account activity and
reinvestment remain unavailable. No historical campaign rerun or future
CPI outcome access.
