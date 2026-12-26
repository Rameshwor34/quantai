# Bank of England monthly nominal spot curve source and date-label coverage

## Source, scope and rights

This is a new official long-horizon UK nominal yield curve archive for **private local noncommercial research** only. It is not a quote feed, investment product, live trading signal or commercial release. Source: [Bank of England yield curves](https://www.bankofengland.co.uk/statistics/yield-curves), [terminology and concepts](https://www.bankofengland.co.uk/statistics/yield-curves/terminology-and-concepts), and [BoE legal/copyright conditions](https://www.bankofengland.co.uk/legal). BoE explicitly distinguishes the general website material from the Interactive Database and its specific Open Government Licence terms. General resources may be downloaded for personal/internal noncommercial use; third-party rights remain with their owners and separate reuse permission may be necessary. The monthly archive contains estimates derived from market data providers, so no raw or quote-derived result redistribution or commercial permission is assumed. Keep the raw source **and locally generated aggregate receipt containing private quote-derived summaries** outside Git/public sharing. This guide contains date and field coverage diagnostics only. The implementation is local and does not distribute BoE raw workbooks or private quote summaries. There is no association, approval or endorsement by the Bank of England.

The official archive page offers a monthly nominal government liability curve (about 2.6 MB), fit from UK gilt data with nominal spot and forward variants. Daily archives were not acquired because they are much larger. The archive selected is the distinct full nominal spot curve sheet only, not instantaneous forwards or the short-end separate curve.

One bounded free public request for the [monthly nominal ZIP](https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalmonthedata.zip) succeeded HTTP200 application/x-zip-compressed. No account, fees, credential, retry or personal information supplied. Request 2026-12-26 09:22:26.973412 UTC to 09:22:30.836856 UTC. Exact private inputs:
- glcnominalmonthedata.zip 2574415B SHA-256 0888b43080f19404ee9cd5df2d71b1351957f2830e81a2b819a4895a0c13fc76.
- boe-curve-receipt.json 392B SHA-256 217967c2e16cc60ad3c863adcb1c2f5e7bac617b0344962f1da154fb706b9833.

The outer ZIP contains exactly three independently pinned XLSX members:
| Member | Expanded bytes | Compressed bytes | SHA-256 |
|---|---:|---:|---|
| GLC Nominal month end data_1970 to 2015.xlsx | 2746456 | 1822198 | e3f058e7a8f9d61db55cae70178919961d7a2a9bcc85410f71e14461d9888ce1 |
| GLC Nominal month end data_2016 to 2024.xlsx | 1778223 | 646735 | 0aaea5a7e43c8a9d1d4ac55a174a1d4455390ea8ab40c4ddda248089b5a789cc |
| GLC Nominal month end data_2025 to present.xlsx | 109613 | 104962 | 3dbf17601e953bad2e3b5f483256615ac303375f708d176e6ba7c619e9736799 |

## Strict XLSX admission

No spreadsheet software, macros, formulas or external link execution occurs. Standard-library ZIP and XML admission checks outer member names/counts/byte pins, bounded expanded inner volume, path traversal/backslash/absolute paths, encryption, duplicate case-insensitive paths, symlinks, unsupported compression, external links/macros and external relationships. XML accepts only bounded UTF-8 and rejects DTD/entities. Workbook date epoch and exact five-sheet inventory are checked, with named 4. spot curve linked via exact workbook relationship rId5 to sheet5.xml. Shared strings verify nominal spot curve and years header; exact half-year maturity grid, row and cell coordinates, numeric bounds, no formulas, duplicate date/month or unexpected row shape. Styled blank rows are ignored only if there is no data value, missing spot maturities remain null, and nonmonotone/missing calendar month key blocks admission. Numeric decimals retained in private computation, not normalized to fake rates.

Actual key discovery: historical labels are not always native business-day dates. Older labels often fall on calendar month-end including weekends; a small later subset is one to three days before calendar end. Preserve each native date and map it to calendar-month key for context only, not silently assert a trading date, valuation timestamp, holiday or as-issued release.

## Actual coverage metadata (no BoE quote values)

| Archive workbook | Calendar-month keys | Native calendar-end labels | Native near-end labels | Native weekend labels | 2y & 10y complete | 25y available | 40y available |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1970–2015 | 552 | 552 | 0 | 158 | 552 | 270 | Not in tenor grid |
| 2016–2024 | 108 | 105 | 3 | 28 | 108 | 108 | 108 |
| 2025–2026 partial | 23 | 15 | 8 | 0 | 23 | 23 | 23 |
| Total | 683 | 672 | 11 | 186 | 683 | 401 | 131 |

Calendar keys are exactly January 1970 through November 2026, no missing monthly key. Earlier tenor grid extends from 0.5 to 25 years, newer grid 0.5 to 40 years; unavailable earlier long maturities not fabricated. The BoE methodology notes that precise tenor availability depends on underlying instruments and reliable fitting. Native near-end dates are explicitly preserved in parser and coverage receipt rather than being altered into observations on the calendar end.

BoE generally aims to publish daily yield curves by noon next business day, but monthly archive updates arrive by close of second working day of each month. Historical revisions are possible and the private snapshots are latest captured, not historical first issue. Official source page announces a temporary publication pause after the December 18, 2026 release until January 4, 2027; curve source providers switch from Bloomberg/Tradeweb to LSEG/Tullett Prebon for curves dated from December 18, first published January 4. The archive capture contains no December 2026 monthly key. Do not model the data-provider change as observed or assume Dec24 data was published or late. We use no later calendar month as a real quote. Actual capture-only historical support is zero.

## Cross-source monthly context coverage

Existing separately pinned Treasury prior/current and ECB data are admitted without modification. Treasury archival receipt SHA 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3; current Treasury receipt SHA e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d; ECB historical ZIP SHA 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd, ECB receipt SHA 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8.

BoE estimates nominal continuously compounded spot yields, whereas US Treasury provides nominal constant maturity par yield quotations. These have different tenor/cashflow and quote conventions. No cross-country quote subtraction, assumed equivalence, currency conversion of yields, actual investment/holding-period return or funding spread. The private aggregate separately summarizes slopes within each quote convention on identical calendar month support, but values remain private. Select latest **native** Treasury nominal row and latest native ECB reference row in each matching calendar month; require the 2/10-year Treasury legs and exact positive ECB USD/GBP cross. No fallback to earlier complete rows, no fill, no interpolation; monthly date label equality is reported separately, not taken as publication-time synchrony. ECB merely provides contextual cross-currency availability.

| Fixed calendar group | UK months | UK+US complete months | UK+US+ECB complete months | Exact native UK/US date equality | Exact native UK/ECB date equality |
|---|---:|---:|---:|---:|---:|
| 1970–1989 | 240 | 0 | 0 | 0 | 0 |
| 1990–1999 | 120 | 120 | 12 | 83 | 7 |
| 2000–2009 | 120 | 120 | 120 | 86 | 86 |
| 2010–2019 | 120 | 120 | 120 | 84 | 85 |
| 2020–2024 | 60 | 60 | 60 | 45 | 46 |
| 2025–2026 November | 23 | 23 | 23 | 22 | 22 |
| Totals | 683 | 443 | 335 | 320 | 246 |

These metadata counts demonstrate why literal native date equality is stricter than calendar month alignment; 443 UK-US monthly matches include 123 with different native source dates, and 335 joint contexts include 89 with different UK/ECB native dates. The coverage result is not a synchronized international market series, trade signal, forecast, independent price validation or actual value estimate.

## Offline private reproducibility

Use existing QuantAI environment including native archive imports and timezone data, no new dependencies. Inputs explicitly local private paths, output in existing private directory, no overwrite.

    python -I -B scripts/audit_boe_monthly_spot_reference.py --boe-source-dir "C:\private\boe-curve-private" --archival-source-dir "C:\private\treasury-archive" --current-source-dir "C:\private\treasury-current-private" --ecb-source-dir "C:\private\ecb" --receipt "C:\private-output\boe-context.json"

Repeat independently under a fresh filename, or append --verify-sha256 and independently trusted digest to recompose and compare an original aggregate. Actual two private receipts matched 10426B SHA-256 aa67d44a81a14fb6e3791f5558422f96949cdcb6f9f7628f8b24d008849103c7, inner canonical SHA-256 8c7c1a1db8d32aed2e7266420332471f347fd7632bf9ab55143724905107687d. Explicit source replay verified after latest XML admission check. 22 focused tests and repository-config Ruff passed. Keep actual aggregate private as described above.

## Eight engineering criteria

1. M2041: New official long-horizon BoE curve acquisition, distinct from prior BIS policy, precise source/terms and exact one-time capture.
2. M2042: Independently pinned ZIP and workbook sizes/digests, bounded path and XML admission without formula/macro execution.
3. M2043: Exact selected nominal spot relationship, shared strings, maturity header and date epoch/numeric schema, explicit missing tenors.
4. M2044: Real source convention change: native calendar and near-end label preservation, one key per month, no inferred trading date.
5. M2045: Actual long-horizon tenor coverage from 1970 to November 2026, native weekend and availability counts.
6. M2046: Independently pinned US/ECB contextual date coverage across calendar months and exact-native equality diagnosis.
7. M2047: Private within-convention slope summaries, provider change/pause and archive revision caveats, no quote equivalence.
8. M2048: Private deterministic no-overwrite aggregate/replay and focused tests; no public quote-derived distribution.

No active checkout modification, new dependencies, fees, raw or private aggregate redistribution, deployment or trading occurred.
