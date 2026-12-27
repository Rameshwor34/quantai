# B61 — Actual Treasury TIPS auction clocks vs par-curve reference quotes

Q042/Q054/Q057/Q059: dated auction-specific real yield, nominal and real
constant-maturity par yields, and explicit information-clock boundaries.
This is distinct from the existing `treasury_curve_research` fixed
retrospective 2003–24 study of common par-tenor supports. B61 adds
actual security and announcement/result clocks and the controlled impact
of substituting a different kind of rate. It does not revisit that
study's hypotheses, imply an exact time match or use a historical data
receipt not in evidence.

## Actual sources

- Treasury [daily nominal par rates, 2024](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?field_tdr_date_value=2024&type=daily_treasury_yield_curve)
  and [daily real par rates, 2024](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?field_tdr_date_value=2024&type=daily_treasury_real_yield_curve),
  [documented XML interface](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed),
  [official curve construction method](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology/).
  Source XML entries contain daily date labels (midnight serialization,
  not an observed quotation time). 250 labels in each, exact
  year support; 2024 uses monotone-convex methodology in both series.
- Treasury [auction dataset](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/treasury-securities-auctions-data)
  and [auction mechanism definitions](https://www.treasurydirect.gov/research-center/history-of-marketable-securities/auctions/auctions-indepth/).
  Eight actual 2024 TIPS auctions from Jan to Aug as B60, each
  independently matched to its actual offering announcement and results.
- Actual results PDFs are the eight B60 byte-identical files. Eight
  source announcements: [Jan 11](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/announcements/A_20240111_3.pdf),
  [Feb 15](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/announcements/A_20240215_7.pdf),
  [Mar 14](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/announcements/A_20240314_3.pdf),
  [Apr 11](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/announcements/A_20240411_2.pdf),
  [May 16](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/announcements/A_20240516_3.pdf),
  [Jun 13](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/announcements/A_20240613_1.pdf),
  [Jul 11](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/announcements/A_20240711_4.pdf),
  [Aug 15](https://fiscaldata.treasury.gov/static-data/published-reports/auctions-query/announcements/A_20240815_5.pdf).
  Matched 72 announcement/result facts (5+4 per auction) including
  the noncompetitive/competitive deadlines, result date and auction yield.

Local exact source requests and SHA-256 pins (retrospectively captured,
not 2024 historical receipts):

```text
https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=2024
284423 bytes   f83cea1dd355da1d341bb8d939479e4e3cfe7720b043b4b8d2e80b230819dc3a
https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_real_yield_curve&field_tdr_date_value=2024
166440 bytes   06afdb927757977f6bd27fb4782e0095e54b4ebb1b2ffb2688c54663b240d706
https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?filter=inflation_index_security%3Aeq%3AYes%2Cauction_date%3Agte%3A2024-01-01%2Cauction_date%3Alte%3A2024-08-31&fields=cusip%2Csecurity_type%2Csecurity_term%2Coriginal_security_term%2Cauction_date%2Cannouncemt_date%2Cissue_date%2Cdated_date%2Coriginal_issue_date%2Cmaturity_date%2Creopening%2Chigh_yield%2Cinflation_index_security%2Cclosing_time_comp%2Cclosing_time_noncomp%2Cpdf_filenm_announcemt%2Cpdf_filenm_comp_results&sort=auction_date&page%5Bsize%5D=30
5966 bytes     5b9278c014ffc1be9ab32e45d0ea4828ff229870e835de8e5da144cd8fb196e9
```

API captured 2026-12-27 22:45:18.491308Z; XML also acquired in this run
before API acquisition. Raw bytes retained locally for this run, none
committed. Announcement pins in this script; results in B60 script.
Fiscal Data public terms apply to its official published dataset; no
license inferred for redistribution of underlying market quotation feeds.
Only derived diagnostic differences, counts and source references are
reported, not native CMT levels or raw records. No internal market data.

## Method and findings

Each auction cohort is identified by its original security tenor (5, 10
or 30 years). Four original issues have original term labels matching this
CMT tenor, not necessarily the actual remaining market maturity; four
reopenings have explicitly shorter term labels. The same-label nominal
minus real par CMT spread is the reference. The mixed proxy replaces the
real CMT with the specific real auction high yield. The difference is
real CMT minus auction high yield, computed as exact rational annual
basis points and independently with Decimal. The true when-issued yield
needed for an auction tail is not present, so this is **not** an auction
tail, a contemporaneous spread, a fair price or a trade. Even the matched
CMT par spread itself includes methodology, inflation risk and liquidity
premia; it is not an exact matched zero-coupon breakeven or forecast.

The immediate preceding native label is required to match in both source
series and contain both exact tenor values; no nearest-date interpolation,
missing-as-zero or calendar filling. All eight preceding labels satisfy
this check; seven one calendar day, one two calendar days (June 20 uses
June 18). The source's date support, not an inferred holiday timestamp,
drives the choice.

Each of the eight official original source announcements separately
states competitive close 1 p.m. ET and noncompetitive close noon ET.
Treasury methodology uses indicative bid inputs around 3:30 p.m. ET and
usually publishes by 6 p.m. ET. The nominal method clocks thus lie
150 minutes and 300 minutes after the competitive close respectively.
Actual market sampling, release, receipt and trading timestamps not
verified (0). Hence same-label closing par curve values may not be used
as the auction bidding-cutoff feature; even prior-day exact labels lack
historical receipt evidence. This directly demonstrates the broader
Q054 clock distinction; it is not an FX/rates historical synchrony
rerun.

| Auction date | Original term (years) | Same-day minus prior-day par spread (bp) | Mixed auction proxy minus same-day par spread (bp) |
|---|---:|---:|---:|
| Jan 18 | 10 | +4 | -1.0 |
| Feb 22 | 30 | -3 | -1.0 |
| Mar 21 | 10 | +3 | -0.2 |
| Apr 18 | 5 | -3 | -0.2 |
| May 23 | 10 | -3 | -1.4 |
| Jun 20 | 5 | +4 | 0.0 |
| Jul 18 | 10 | +5 | +0.7 |
| Aug 22 | 30 | +1 | -2.5 |

All 8 same-day par spreads differ from previous supported label, range
−3 to +5bp; seven of eight auction substitutions change value, range
−2.5 to +0.7bp. Exact Decimal independent 32 arithmetic checks.
Neither difference identifies a causal market reaction. No predictive,
strategy, return, auction tail or inflation-expectation inference.

## Reproduction

```bash
python scripts/audit_treasury_auction_curve_context.py --source-dir /authorized/local/capture
python -m pytest -q tests/test_treasury_auction_curve_context.py tests/test_treasury_tips.py tests/test_treasury_coupon.py tests/test_financial_fixed_income.py tests/test_treasury_bill_auction_review.py tests/test_economic_units.py tests/test_treasury_curve_research.py
ruff check .
```
Two actual identical output runs, stdout SHA-256
`85ecd5e5447b1d0d8dfd2e34671c644b7ea217bce3d55863913f1545583e1117`.
120 focused tests pass (13 new), full Ruff passes. Missing exact support,
mislabelled kind/timestamps, inconsistent source identity or changed raw
source bytes block replay. Actual original quotes, historical receipt
and independently identified risk premia remain external evidence gates.
