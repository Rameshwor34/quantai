# B65 — Treasury high-quality corporate vs nominal Treasury fitted spot curves

**Audit Q049, Q050, Q101, Q103. Retrospective aggregate context only.** This is
not a bond-trade dataset, a high-yield or broad-market credit index, an
option-adjusted spread (OAS), an expected default loss, a risk-neutral
hazard rate, a return, an investment strategy input certified as historically
available, or an individual's financial recommendation.

## Scope and source boundary

The US Treasury Office of Economic Policy publishes the statutory High Quality
Market (HQM) corporate curve for the high-quality AAA/AA/A market, and the
Treasury Nominal Coupon-Issue (TNC) curve fitted from government securities.
These are separately fitted annualized nominal spot yields, with semiannual
compounding; they are not par constant-maturity yields. The HQM curve uses
credit adjustments to construct the blended curve; market composition,
liquidity and curve estimation all matter. See Treasury's
[HQM archive](https://home.treasury.gov/data/treasury-coupon-issues-and-corporate-bond-yield-curve/corporate-bond-yield-curve),
[TNC archive](https://home.treasury.gov/data/treasury-coupon-issues-and-corporate-bond-yield-curves/treasury-coupon-issues),
and [XRM methodology, Chapter 14](https://home.treasury.gov/system/files/226/The-XRM-Yield-Curve-Methodology.pdf).
The long end includes model extrapolation. No actual corporate CUSIP, trade,
fill, quote, spread-adjusted cashflow, or credit-event recovery is implied.

The files were publicly supplied directly by the Treasury, used for local
retrospective research; no underlying commercial security-price license,
commercial redistribution or product-use rights are claimed. Only derived
summaries and file hashes reside in this repository. Raw source bytes remain
outside Git. Source fit and availability for any intended commercial
application still need review. An attempted acquisition of the Federal
Reserve GZ/EBP spread archive returned HTTP 403; neither that data nor the
Board's commercially sourced underlying inputs were downloaded or used.
No access restriction was bypassed. A licensed actual OAS series and
historical availability evidence remain open for Q049.

### Source receipt

Archive XLS files acquired 2026-12-28 UTC from Treasury
`https://home.treasury.gov/system/files/226/<file>` (all times below UTC).
The exact file sizes and SHA-256 values are pinned in
`scripts/audit_hqm_credit_context.py`, also allowing offline reproducibility.

| File | Bytes | Retrieval UTC |
|---|---:|---|
| hqmeom_19_23.xls | 159232 | 00:47:11 |
| hqm_19_23.xls | 154624 | 00:47:12 |
| tnceom_18_22.xls | 139776 | 00:47:14 |
| tnc_18_22.xls | 135680 | 00:47:16 |
| n-19-40.pdf | 42038 | 00:49:44 |
| n-20-27.pdf | 93760 | 00:49:48 |
| n-20-37.pdf | 93071 | 00:49:49 |
| n-23-12.pdf | 225460 | 00:49:51 |

The IRS PDF files are independently published statutory notices for the same
HQM monthly-average curve, from `https://www.irs.gov/pub/irs-drop/<file>`.
Their bulletin dates are official dated public evidence, *not* publication
or original strategy-receipt timestamps:

| Observation | Notice | Official bulletin date | Exact matching half-year tenors |
|---|---|---|---:|
| May 2019 | [2019-40](https://www.irs.gov/pub/irs-drop/n-19-40.pdf) | [2019-07-01](https://www.irs.gov/irb/2019-27_IRB) | 200 |
| March 2020 | [2020-27](https://www.irs.gov/pub/irs-drop/n-20-27.pdf) | [2020-05-04](https://www.irs.gov/irb/2020-19_IRB) | 200 |
| April 2020 | [2020-37](https://www.irs.gov/pub/irs-drop/n-20-37.pdf) | [2020-06-01](https://www.irs.gov/irb/2020-23_IRB) | 200 |
| December 2022 | [2023-12](https://www.irs.gov/pub/irs-drop/n-23-12.pdf) | [2023-02-06](https://www.irs.gov/irb/2023-06_IRB) | 200 |

This is 800 exact independently formatted publication comparisons, not 800
independent market marks (the notices share Treasury methodology). There
is no equivalent independent TNC or end-of-month reference here. Publication
UTC, strategy ingest UTC, revision vintage and actual same-day tradability
remain unverified. The archived four-month agreement does not establish all
other as-issued values or availability before each bulletin.

## Method

1. Verify bytes, source family, averaging convention, workbook sheet
   inventory, 60 exact date columns and 200 exact half-year tenors. Read
   all 48,000 numeric cells, rejecting missing values and unsupported
   precision. Convert displayed percentage to integer basis points exactly.
2. Parse the IRS PDF layout separately, requiring one table header with
   the exact observation label, the full 40 by five maturity/rate layout
   and all 200 keys. Require exact equality against Treasury average,
   refusing divergent values without reclassifying them as errors.
3. Predeclare intersection 2019-01 to 2022-12 and 0.5, 2, 5, 10, 20,
   30-year spot tenors. Compare HQM minus TNC for both average and
   end-of-month aggregation on the same label and maturity. Do not mix
   EOM and average, interpolate a missing observation, shift dates or
   substitute zero. Do not infer exact intraday synchronization.
4. Compute EOM minus average spread in basis points. Independently
   recompute each of the 3 quantities from original workbook cells using
   Decimal rather than the integer-map arithmetic. Preserve negative
   signed values rather than artificially imposing a positive spread.

## Results: 48 months × 6 tenors, 288 comparisons, 864 exact checks

| Tenor (years) | Average spread min / max (bp) | EOM spread min / max (bp) | EOM minus average min / max (bp) |
|---:|---:|---:|---:|
| 0.5 | -14 / 171 | -9 / 187 | -50 / 18 |
| 2 | 21 / 174 | 20 / 185 | -33 / 15 |
| 5 | 34 / 164 | 31 / 174 | -23 / 14 |
| 10 | 99 / 213 | 99 / 251 | -17 / 46 |
| 20 | 101 / 217 | 98 / 238 | -15 / 21 |
| 30 | 97 / 202 | 93 / 194 | -16 / 21 |

In 110 cells EOM spread exceeds the monthly average, in 155 it is lower,
and in 23 it is equal. The largest absolute difference is 50 bp. The
negative short-end differences (minimum -14 bp monthly average) are
retained rather than interpreted as negative default risk or errors.
The two aggregation conventions are observably not interchangeable.
These are descriptive differences across overlapping tenor/month cells,
not independent financial observations or proof of a repeatable premium.

## Reproduction and remaining evidence

`python scripts/audit_hqm_credit_context.py PRIVATE_SOURCE_DIRECTORY` requires
the exact eight pinned files, optional xlrd 2.0.1 and pdftotext. No network
calls occur inside the audit; no core dependency change. Repeat run yields
byte-identical JSON (SHA-256 `50f25aff3514c3f98b6e072c3f0e89126a13ca0a6648252e3149432c76f45978`). Tests exercise generated schema, exact conversion,
sign, missing/duplicate/misaligned dates, wrong curve family/aggregation,
and independent publication discrepancies. Full Ruff passed; focused
fixed-income, economic-unit, curve and new reader suite: 109 passed.

- **Q049 partial:** real, matched government-published contextual spot
  differences; not a licensed aggregate OAS or bond execution data.
- **Q050 scoped only:** no actual defaults/recovery, issuer-level quote,
  individual cashflow, lending, or swap valuation derived.
- **Q101 partial:** 800 IRS equality comparisons of same-source methodology;
  864 independent formula comparisons. Independent market vendor and broad
  source correctness remain open.
- **Q103 partial:** four dated retrospective publications distinct from
  observation months; no historical ingest or authenticated as-issued
  receipt clocks. No look-ahead-valid historical strategy replay.

No historical campaign, financial headline, user holdings or live
deployment changed.
