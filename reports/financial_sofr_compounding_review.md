# B78 — SOFR ACT/360 compounding, holiday coverage and rounded-index bounds (Q052, Q058, Q101, Q103, Q115)

**Scope:** retrospective reference-rate arithmetic in one bounded period. No actual loan, swap, counterparty
funding cost, discount curve, trade, future expected rate or recommendation. This extends the native SOFR
admission study and B77 methodology-vintage work. It does not overwrite the original study or treat the
consultation alternative as an official fixing.

## Source and capture

The Federal Reserve Bank of New York [February 12, 2020 statement](https://www.newyorkfed.org/markets/opolicy/operating_policy_200212),
[March 2, 2020 introduction](https://www.newyorkfed.org/markets/opolicy/operating_policy_200302) and
[reference rates methodology](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates)
specify an actual-calendar-day, 360-denominator reference with compounding at business-day boundaries, rather
than daily compounding on weekends and market holidays. The first observation period may begin on a nonbusiness
day: use only the remaining calendar-day portion of the previous business day's fixing, not the whole previous
business-day interval. Published rolling horizons are 30, 90 and 180 calendar days and the annualized percentages
display five decimal places. The cumulative index displays eight decimals; a ratio of two published index
points is subject to endpoint rounding. A value-date label is not a historical receipt timestamp.

Independent calendar evidence comes from [SIFMA's 2024 U.S. recommendations](https://www.sifma.org/wp-content/uploads/2023/12/SIFMA-2024-Capital-Markets-Outlook.pdf)
and [historical holiday archive](https://www.sifma.org/resources/guides-playbooks/us-holiday-archive). The
[New York Fed March 8, 2024 notice](https://www.newyorkfed.org/markets/opolicy/operating_policy_240308a)
specifically distinguished the March 29 full repo market closure from unsecured markets, and the March 28
repo transactions matured April 1. The [SIFMA July 2024 announcement](https://www.sifma.org/news/press-releases/sifma-recommends-an-early-market-close-on-july-3-and-a-full-market-close-on-july-4-in-the-us-in-observance-of-the-independence-day-holiday-2024)
separates the July 3 early close from the July 4 full closure. No automatic conversion of a missing business-day
rate into a holiday or publication delay is made.

Bounded private captures, one plain GET per endpoint, 2026-12-28 UTC 02:37:03–02:37:08, both HTTP 200 JSON.
Neither the raw records nor historical point-level rates are published.

| Source | Size, bytes | SHA-256 |
|---|---:|---|
| [SOFR, 2023-12-20 through 2024-07-10](https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate=2023-12-20&endDate=2024-07-10&type=rate) | 29,274 | `5967e45f64ecbc15bc1e90c6fa429a177991bc5e6c1be463b2a5b794db220f60` |
| [SOFR averages/index, 2024-06-24 through 2024-07-10](https://markets.newyorkfed.org/api/rates/secured/sofrai/search.json?startDate=2024-06-24&endDate=2024-07-10&type=rate) | 2,118 | `93cdb97f6ee15550fa04cb8da3b8b6c2bc08e2999ad4a0c413fd29696a0abae7` |

SOFR and SOFR Averages/Index are subject to the [New York Fed Terms of Use](https://www.newyorkfed.org/privacy/termsofuse).
The New York Fed is not responsible for publication of these data by QuantAI, does not endorse or sanction
this republication, and has no liability for their use. QuantAI is not affiliated with the New York Fed,
which does not endorse or recommend QuantAI's services. DTCC Solutions, its affiliates and underlying
third-party data providers have no liability for this material. No commercial rights or independent quote
validation are asserted. Only derived aggregate receipts and hashes are published.

## Exact calculation

The calendar span contains 138 expected business-day labels after removing the eight documented closed
weekdays (2023-12-25; 2024-01-01, 01-15, 02-19, 03-29, 05-27, 06-19, 07-04) and ordinary weekends.
All 138 observed SOFR labels match this independently specified calendar, with no revision or footnote flags
in the captured records. Absence of flags does not certify original vintage history.
The 12 SOFRAI labels exactly match the business dates in the second source interval.

For every preceding fixing with annual integer bp `r`, apply a single simple factor
`1+r*n/(10000*360)` for the actual calendar-day overlap `n`. Multiply factors across business-rate
intervals over `[start,end)`; no end-date fixing is included. Annualized percent equals
`(product-1)*36000/calendar_days`. The exact product is a Fraction. A distinct Decimal oracle groups each
calendar day independently into its preceding business-date fixing, then compares its five-decimal
annualization against the rational calculation. Missing or extra expected business fixings fail admission.
No clipping, imputation, day-count approximation or rounding of intermediate factors is used.
Annualized reference percentage, underlying unitless compound factor and unitless index level are kept
separate from each other and from an actual financing payment.

For two published index points, use a conservative interval for the true ratio based on ± half an
eight-decimal tick on each endpoint. The lower ratio divides the low ending value by the high starting
value; the upper ratio divides the high ending value by the low starting value. A published ratio is not
treated as exact underlying compound interest.

## Actual results

- **36/36** reconstructed rolling 30/90/180-day averages agree with the published figure at five decimals.
  The independent Decimal calculation also matches for 36/36. Thirteen windows start on nonbusiness days
  and require a clipped first interval.
- **11/11** adjacent business-day index ratios contain the daily product within the explicit endpoint rounding
  bounds. Maximum displayed-ratio versus exact-factor discrepancy is approximately 6.62×10⁻⁹;
  this is quantization, not an observed market-data error.
- The deliberately incorrect per-calendar-day compounding method differs in **36/36** windows,
  with maximum absolute annualized difference approximately 0.000421393 percentage points (0.0421393bp).
  Its magnitude in this sample does not establish a future universal bound or material actual cash impact.
- Both daily and average/index data are from the same source administrator and underlying methodology.
  This reconciles distinct publication products, not independent transactions or the actual as-issued receipt.

## Verification

`src/quantai/research/sofr_compounding_review.py` covers explicit calendar, expected-business completeness,
exact partial-start segmentation, annualized units and published eight-decimal ratio bounds.
`scripts/audit_sofr_compounding_review.py` requires exact private source SHA/byte counts, reuses the existing
daily parser and validates the separate SOFRAI schema and precision. It emits aggregate results only.

39 new tests + 45 B77 tests + 19 prior NY Fed reference tests = **103 passing**, zero failures, errors or
skips. JUnit SHA `4351937fea05b77788f89069efb472b07b4da0b31e8fc6353d2543eb0d064234`.
Exact repeated aggregate output SHA `d74ef4c161985885aa16f2bec1ce23465d03c66927ffa0fca6f9b2ba1aff9c4a`.
Full Ruff clean. This is a focused regression; hosted CI is verified separately.

Q052 and Q058 remain partial: actual account financing terms, fixings, realized expenses, forward and
discount curves, cash settlement and market data rights are not established. Q101 and Q103 retain same-source
validation and actual-receipt restrictions. Q115 adds explicit reference-index/annualized-quote separation in
this lane, not full cross-market adapter migration. No audit state is promoted.
