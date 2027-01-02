# B81 — Actual Treasury FRN auction prices, lockout and daily accrual precision (Q052, Q058, Q101, Q103, Q115)

**Scope:** retrospective Treasury floating-rate note auction document reconciliation; projected constant-index auction
pricing, not live market valuation, forward curve, actual investor settlement/holdings, trading or tax advice.
This is a separate regular first-quarter FRN lane and does not broaden the fixed-coupon or TIPS routines.

## Official terms and bounded source captures

[2024 31 CFR Part 356 Appendix B](https://www.govinfo.gov/content/pkg/CFR-2024-title31-vol2/xhtml/CFR-2024-title31-vol2-part356-appB.html),
[2024 Part 356 including §356.2](https://www.govinfo.gov/content/pkg/CFR-2024-title31-vol2/xhtml/CFR-2024-title31-vol2-part356.html),
and [Treasury FRN term sheet](https://www.treasurydirect.gov/files/laws-and-regulations/auction-regulations-uoc/frn-term-sheet.pdf)
specify the native 13-week bill high discount-rate-derived ACT/360 money-market index, original-issue spread,
daily interest accumulation with a zero floor, quarterly nominal payment dates, and a two-business-day lockout.
The August 2012 regulatory reopening example explicitly carries the prior eligible index through initial issue day
and then advances to the newer fixing the following calendar day. This historical worked example is a method
test, not an actual historical trade. Federal Reserve Bank business days, not a generic exchange calendar or
government-office closure, govern the rule. The bounded calendar excludes Nov11, Nov28 and Dec25; the
published FRN index-determination dates independently corroborate the resulting reset treatment.
[FRB holiday definitions](https://www.federalreserve.gov/aboutthefed/chapter-6-reporting-requirements.htm)
are distinct from the Board's [December 2024 office calendar](https://www.federalreserve.gov/newsevents/2024-december.htm).
No live clearing availability or receipt-time claim is made.

Two bounded official [Treasury Fiscal Data auction dataset](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/treasury-securities-auctions-data)
captures at 2026-12-28 02:53:17–02:53:31 UTC, one public GET each, both HTTP 200 JSON.
[Fiscal Data reuse terms](https://fiscaldata.treasury.gov/about-us/) cover public Treasury data, not third-party
investable quote/benchmark rights. Neither source response nor any private input is committed.

| Capture | Bytes | SHA-256 |
|---|---:|---|
| [CUSIP 91282CLT6, Oct–Dec 2024 three auctions](https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?filter=cusip%3Aeq%3A91282CLT6%2Cauction_date%3Agte%3A2024-10-01%2Cauction_date%3Alte%3A2024-12-31&sort=auction_date&page%5Bsize%5D=10) | 22,047 | `2ae6900b59be241239152779f4d172a6f75b5f7b0985c8d753f7a6b466b8af30` |
| [12 filtered 13-week bill auctions Oct15–Dec31](https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?filter=security_type%3Aeq%3ABill%2Csecurity_term%3Aeq%3A13-Week%2Cauction_date%3Agte%3A2024-10-15%2Cauction_date%3Alte%3A2024-12-31&fields=cusip%2Csecurity_type%2Csecurity_term%2Cauction_date%2Cissue_date%2Cmaturity_date%2Chigh_discnt_rate%2Cprice_per100%2Chigh_investment_rate%2Cpdf_filenm_comp_results&sort=auction_date&page%5Bsize%5D=20) | 4,637 | `afef22bfc5ee5c9661e15bb9e72f2e447092b5e0097c5c8c7e7b8c43df561517` |

Three actual FRN auction results PDFs independently inspected: [Oct29 original](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2024/R_20241029_3.pdf),
[Nov26 reopening](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2024/R_20241126_3.pdf),
[Dec24 reopening](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2024/R_20241224_1.pdf).
The API labels original security term 2-Year; reopened remaining terms 1-Year 11-Month and 1-Year 10-Month,
not new securities. Spread 0.205% and same dated/maturity dates persist. The three determining bill PDF
results [Oct21](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2024/R_20241021_1.pdf),
[Nov18](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2024/R_20241118_2.pdf) and
[Dec16](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2024/R_20241216_1.pdf) document
the same high discount rates as the API. The Nov25 bill actually has 90 calendar days from issue to maturity
(API evidence); it must not be silently treated as 91 because its original term is 13-Week. This 90-day
PDF was not rendered in the web reader; no independent PDF check is claimed for that row.

## Actual reconciliation

The raw high discount percentage `d` is converted to money-market annual percent
`r=d/(1-d*actual_bill_days/36000)`, rounded to nine decimals. This is a price-denominator simple money-market
yield on ACT/360, not the displayed coupon-equivalent bill yield, a SOFR rate or a generic discount curve.
Advance the fixing on the calendar day after the auction, deferring an otherwise effective change in each
explicit settlement lockout through the issue date. Use the fixed original spread, not the reopening
discount margin, in daily interest `round9(max(r+spread,0)/360)` per $100, then sum across
`[original dated date, reopening settlement)`. The December computation includes the earlier reopening
lockout. Validate all 12 expected auctions and the three manually enumerated date-group assignments.

| Issue date | Earlier index determination | High bank discount (%) | Converted index (%) | Accrued per $100 | Clean projected auction price per $100 |
|---|---|---:|---:|---:|---:|
| 2024-10-31 | 2024-10-21 | 4.510 | 4.562008160 | 0 | 100.000000 |
| 2024-11-29 | 2024-11-18 | 4.420 | 4.469941665 | 0.378098425 | 100.061766 |
| 2024-12-27 | 2024-12-16 | 4.250 | 4.296153819 | 0.734046998 | 100.112855 |

All three published clean prices and both positive published accrued amounts are matched exactly at source
display precision; the original no-accrual witness also reconciles. The 29-day and 57-day elapsed accrual
lengths are based on the same October31 dated anchor, not the prior buy date. Incorrectly ignoring lockouts
reduces computed accrued per $100 by 0.000104067 and 0.000204961 respectively. Daily rounding to nine decimals
is needed to match the actual published accruals (first exploratory non-rounded accrual outputs differed by
approximately 1.97×10⁻⁹ and 1.26×10⁻⁹; the differences were not suppressed).

For the auction's projected price, freeze the currently eligible index for **hypothetical** future cash
flows. Apply rounded nine-decimal projected daily coupon and quarter factors
`B_i=round9(1+(r+discount_margin)*days_i/36000)`. The first projected payment includes accrued interest
and the future stub, subsequent payments contain their full nominal calendar intervals, and maturity
includes face. Discount by cumulative factors; subtract separately calculated accrued interest from the
unrounded dirty present value, display clean price to six decimals. The reproduced dirty PV displays are
100.000000, 100.439864 and 100.846902 per $100. A separately computed conditional invoice from the displayed
clean price plus published accrued amount is not asserted to be exact underlying PV or actual settlement.
If the factor is not rounded at the nine-decimal step, the Dec27 computed six-decimal clean price is
100.112856, one last-place digit above the official 100.112855. This comparison validates the bounded
reconstruction, not Treasury's unpublished internal implementation or ever-realized forward cash flows.

## Verification

- `src/quantai/research/treasury_frn_review.py`: explicit bill term and rate unit, known auction/settlement
  clock and exact lockout schedule, missing-prior reset rejection, zero-floor daily rounding, regular first-quarter
  dated anchor and eight quarterly nominal payment dates, distinction between fixed spread/discount margin and
  clean/dirty projected price. No payment-calendar extension or full historical coupon reconstruction is claimed.
- `scripts/audit_treasury_frn_review.py`: exact private API capture hash/byte counts,
  independently displayed PDF fields, **18 distinct Decimal comparisons** (12 converted bill indices,
  three accrued amounts and three clean prices), three independently enumerated accrual grouping checks.
  Repeated derived receipt SHA `0bf14a761121669e965f70b20cee187fd278f61e8d54a014e340a0ef91139430`.
- 35 new tests + 29 fixed-coupon + 10 bill tests = **74 passing**, no failures/errors/skips, JUnit SHA
  `a0ae3be36593ddaa5997b138238455addf7e555f6b6ccc95a9812473f570323a`. Includes official 2012
  reopening worked example clean 100.038740 and dirty 100.058173, floor, actual 90-day bill and missing
  fixing guards. First source parser launch correctly rejected the actual shortened reopened term because
  it mistakenly required the original term label on all three rows; fixed by validating both actual
  remaining term and original term separately. Full Ruff clean; integrated B79 receipt remains historical.

Q052/Q058/Q101/Q103/Q115 remain partial: actual independent market quote/discount curve, portfolio position,
investor cash receipt, funding agreement, actual historical source receipt and source rights for other markets
remain unresolved. No original frozen study changes or audit closure claimed.
