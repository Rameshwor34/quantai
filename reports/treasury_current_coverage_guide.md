# Treasury current-year coverage extension (M1729–1736)

## Purpose and boundary

The existing Treasury–CFTC study correctly reported no Treasury context after the frozen archive ended on 2024-12-31. This extension acquires actual 2025 and 2026 official US Treasury quote data and evaluates **coverage only** of the existing fixed retrospective weekly positioning cohort. It is a global-market data preparation component, not a new forecast, a market recommendation or a strategy. No paid credentials, live trades, new model fitting or customer data were involved.

## Official sources and exact acquisition

Official [Treasury XML documentation](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed), [February 2025 field-change notice](https://home.treasury.gov/developer-notice-xml-changes), [CSV archive](https://home.treasury.gov/interest-rates-data-csv-archive/) and [site policies](https://home.treasury.gov/subfooter/site-policies-and-notices) were used. Government works may generally be public domain in the US, but site policy notices and potential third-party rights require independent review before commercial use. No commercial clearance is asserted.

Each of the following four endpoints was requested once without credentials. Local raw files and exact HTTP request/response capture receipt remain private and are not part of the code deliverable. All acquisition clocks are UTC on 2026-12-26.

| Local basename | Bytes | Request start – complete | SHA-256 |
|---|---:|---|---|
| treasury-nominal-2025.xml | 345104 | 07:38:03.215909–07:38:04.454148 | cc5379ee3ddf6f0abc6af82804a67a1d0a85f9b9b5c2fcc9d6755615c2e56972 |
| treasury-bill-2025.xml | 909930 | 07:38:04.456141–07:38:06.023610 | 0be6f2b3eb1f13e873a7cf26f26b6cf13709e8e45431dc875d66cbb3e474021e |
| treasury-nominal-2026.xml | 380721 | 07:38:06.028618–07:38:07.298995 | 30bfdcd34953656835b0cf72fbd16035722f52b12dda36d2c40851dd8d3c0815 |
| treasury-bill-2026.xml | 954620 | 07:38:07.299996–07:38:09.241046 | a2c1ee1f5313cc03f203c8b0d85feeec8c5be03a47d4d37e4e1cb98c77bd291f |

Total XML bytes: 2,590,375. The independently pinned private source receipt basename is treasury-current-source-receipt.json, SHA-256 e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d.

- [2025 nominal](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=2025)
- [2025 bills](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_bill_rates&field_tdr_date_value=2025)
- [2026 nominal](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=2026)
- [2026 bills](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_bill_rates&field_tdr_date_value=2026)

Admission checks source receipt identity, each exact payload hash and byte length, bounded local file paths, Atom namespace, document structure, exact registered year and canonical quote date, duplicate dates/fields, unexpected fields, XML entity/DTD rejection and absence of unexpected pagination. Source updated-clock metadata is not substituted for first issue.

## Distinct quote conventions and legacy crosswalk

Nominal BC_* fixed-maturity annual par yield fields map to the 13 legacy nominal archive fields, with the 30-year display field verified against its underlying 30-year quote. The current 1.5-month field is separate. The 12 legacy annual bill quotes map to ROUND_B1_CLOSE_* for bank-discount and ROUND_B1_YIELD_* for coupon-equivalent conventions; the new 6-week bill pair is additional. Alternate CS_* values are not substituted into the published display series. These are different yield conventions, not executable bond prices or holding-period risk-free returns.

Three exact date anchors (2025-02-14, 2025-12-31, 2026-12-24) were checked against the official rendered bill table. See the [February 2025 table](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?field_tdr_date_value_month=202502&type=daily_treasury_bill_rates), [December 2025 table](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?field_tdr_date_value=202512&type=daily_treasury_bill_rates), and [current bill table](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates). Alternate CS_* 13-week fields differed from displayed bank-discount/coupon-equivalent fields on 114/118 dates in 2025 and 97/97 dates in 2026. This is why an identifier-based crosswalk is required rather than matching similarly named fields. The 1.5-month and 6-week additions are absent for the first 31 labels of 2025 (before February 18), present for the remaining 218 and all 246 registered labels in 2026. Missing values are not replaced by zero.

The 2025 archive has 249 nominal and 249 bill date labels, January 2 to December 31. The 2026 capture has 246 each, January 2 through December 24, not full-year coverage. Every label in each year's exact date intersection has all selected 2-year/10-year nominal and 13-week discount/coupon-equivalent legs. Old dates end December 31, 2024 with zero overlap in new data, so revision agreement is not tested. Source XML update metadata is later than quote date on all 249 2025 rows and 225 of 246 2026 rows. Optional provider identifiers are present on some 2025 entries and all 2026 entries; they are not first-publication timestamps.

## Fixed chronology, actual results and limitations

The exact existing M1696 Treasury–CFTC context implementation is reused, rather than changing the cohort after seeing results. Its declared lag/age scenarios use 1/2/7 local-calendar-day delays and 7/10-day age limits using New York local-date midnight proxies. The existing CFTC bridge receipt is independently recomputed and checked against 6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d; the old Treasury archive source receipt is pinned to 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3. The existing M1696 module must already be in the source tree.

| Coverage count | 2025 | 2026 | Total |
|---|---:|---:|---:|
| Eligible weekly issues | 51 | 49 | 100 |
| Treasury context supported in all six lag/age scenarios | 46 | 44 | 90 |
| Core contract CFTC-only targets | 48 | 49 | 97 |
| Core targets also supported in all six Treasury scenarios | 43 | 44 | 87 |
| Four-contract CFTC-only targets | 45 | 46 | 91 |
| Four-contract targets also supported in all six scenarios | 40 | 42 | 82 |
| Actual capture-only historical issue support | 0 | 0 | 0 |

All eligible weekly issues can get hypothetical context for the 1-/2-day lags and 7-/10-day age caps, and lag 7 / age 10. Lag 7 / age 7 removes five eligible weeks in each year. The old archive provided no context for any of these 100 eligible weekly issues. The new actual capture occurred after every historical issue; capture chronology alone gives no genuine historical availability. The result does not evaluate open-interest changes, report a fitted model, generate a price prediction, measure realized returns, determine data licensing for resale, or authorize orders. If historical first release or quote vintage becomes available, it must be tested separately.

## Reproduce offline

Use the project's existing Python environment: the full package imports existing PyYAML and its timezone behavior requires zone data; no additional dependency is added by this extension. Use explicitly supplied private source directories. The output directory must already exist; receipts are created without overwriting existing files. Example:

    python -I -B scripts/audit_treasury_current_coverage.py --current-treasury-source-dir "C:\private\treasury-current-private" --archival-treasury-source-dir "C:\private\treasury-old" --historical-cftc-source-dir "C:\private\cftc-multiyear-private" --current-cftc-source-dir "C:\private\cftc-current-private" --receipt "C:\private-output\current-treasury.json"

Repeat with a different output basename for independent byte comparison, or add --verify-sha256 and the exact trusted digest to re-read and recompose the original admitted local sources against an existing receipt. No external source request is performed by this command. The actual isolated-stage runs yielded identical 10,384-byte aggregate receipts with SHA-256 1401be79a0ff38cc918aba606b2e7990e7464ef71fa55a69604fa735ecf199a4 and inner canonical SHA-256 84394b62aae8fbb29f86d2c5f35d9ca3c78b60d974574f09ec644d0f2a4c0ff7; explicit source re-verification passed. All 20 focused tests and Ruff passed. No raw quote rows are included in receipt output.

## Milestone evidence

1. M1729: Acquired four bounded official current XML payloads and pinned request/response receipt.
2. M1730: Fail-closed XML admission with year/namespace/schema/duplicate/path/content checks.
3. M1731: Explicit date and update-clock metadata without historical release-time assumptions.
4. M1732: Nominal crosswalk, display consistency and new 1.5-month field admission.
5. M1733: Correct bank-discount/coupon-equivalent bill mappings, alternative-field conflict evidence, new 6-week field.
6. M1734: Exact common-date completeness and archive boundary reconciliation without false revision agreement.
7. M1735: Existing fixed CFTC/Treasury cohort bridge, scenario-level support and zero actual historical availability.
8. M1736: Offline source-pinned aggregate repeat/verification, no-overwrite CLI and focused regression tests.

These eight milestones extend the real data boundary and make any later research less likely to confuse absent data with a zero quote, mismatched quote conventions or an assumed publication clock. They are not eight independent claims of market performance.
