# Singapore monetary survey: actual end-period stock identities and global reference coverage

## New official source, and failed rate benchmark attempt

The prospective primary Asia-Pacific rate source was the Monetary Authority of Singapore's historical SORA, SORA Index and Compounded SORA Averages spreadsheet (July 2005–July 2020), listed under statistical interest rates. SORA is an SGD overnight interbank volume-weighted average, normally published at 09:00 Singapore time on the next business day; it is not a US financing rate or sovereign bond yield. The indexed workbook preview displayed service unavailable. One bounded no-key direct request on 2026-12-26 UTC 09:34:05.009193–09:34:06.544633 failed payload admission with ValueError. No verified numeric HTTP status or binary source payload was retained. No retry, alternate route, fake rate values or bypass. Exact private mas-sora-receipt.json: 272B SHA-256 69f9f81d170839880a994bc379fc7adc0964a5712ca8f4e439e96323228bf544. This does NOT acquire SORA data.

The verified distinct alternative is **Monetary Survey (End Of Period), Monthly**, published by Singapore Department of Statistics (SingStat), source Monetary Authority of Singapore, resource d_023c0f38584a4b42587ebd74bb773db8, [dataset page](https://data.gov.sg/datasets/d_023c0f38584a4b42587ebd74bb773db8/view), adapted from official SingStat TableBuilder M701121. It is a monthly monetary balance-sheet stock dataset and is useful as Asia-Pacific macro/liquidity context for global market and cross-border research. It is not a rate benchmark, and no overnight or sovereign yield is substituted. Singapore monetary policy is exchange-rate focused; monetary stocks cannot be treated as a directly controlled policy-rate setting or as a trade signal.

Contains information from Monetary Survey (End Of Period), Monthly, accessed 26 December 2026 via Singapore Department of Statistics (source Monetary Authority of Singapore), Singapore Open Data Licence v1.0: [Open Data Licence](https://data.gov.sg/open-data-licence). The dataset page explicitly identifies free personal/commercial reuse subject to the licence, attribution, third-party rights limitations and no official endorsement. The wider QuantAI source composition is conditional: no raw redistribution or commercial clearance asserted. No claim of association or endorsement by MAS or SingStat.

One public documented [datastore API request](https://data.gov.sg/api/action/datastore_search?resource_id=d_023c0f38584a4b42587ebd74bb773db8) completed 2026-12-26 UTC 09:34:24.300747–09:34:25.369209 HTTP200 application/json. No credentials, fees, personal information or retries. Private raw files:
- singapore-monetary-survey.json 17826B SHA-256 b0806bf870a443bb65c6c9fdfb99819e8742f969e552d2de0a34d9205824c758.
- singapore-monetary-survey-receipt.json 389B SHA-256 08643dc14394e5a32a102ad4a73ab2cfdc14c350d8ca903e846078dbaa9e804e.

The official portal metadata describes July 2021–October 2026 coverage, 11 records, 64 monthly fields plus series label and ID, updated 30 November 2026. Source footnote states series revised from July 2021 following changes to MAS Notice 610; earlier series discontinued. MAS Monthly Statistical Bulletin explains that DBU/ACU account segregation was removed in July 2021 and associated Notice 610/1003 definitions changed. No earlier series joined or inferred comparable. MAS monthly tables generally publish on the last working day of the following month; the current snapshot is dated December 26 after all included October-or-earlier period labels. Publication-window metadata is not first-release or complete revision-history proof. Do not assume November 2026 was published or late.

## Strict source and balance-sheet units

Both failed and successful capture receipts are separately pinned, correct endpoint, chronology, response status/size/hash and source identity are checked. An unadmitted SORA spreadsheet in the failed-source folder blocks the audit. Exact Singapore API success, resource, field inventory and 64 descending month names are checked. The API includes a generic next offset link even though total and records are both exactly 11; no further page is needed or requested. Each numeric field arrives as a string. Strict decimal one-place S$ million representation is converted to integer ticks of 0.1 million Singapore dollars, no float, missing symbol or implicit coercion. The official SingStat finance/insurance latest data corroborates the M1/M2 source units S$m. Dataset record IDs 1–11 and exact labels (including indentation of subcomponents) are required. Duplicate JSON keys, mismatched columns/identity/count, missing months, malformed numbers, nulls and nonfinite constants fail closed. Negative stock residual line "Other Items" is valid; no sign transformation, repairs or inferred flows.

Published M2 is M1 plus quasi-money; official SingStat definitions support it. Domestic credit total versus government plus private sector, and net foreign position total versus monetary authority plus banks follow table hierarchy. The broad monetary balance identity is empirically checked on this actual table: M2 = domestic credit − government deposits + net foreign position + other items. We do not infer it as a universal balance definition for other surveys. Independently rounded 0.1 S$m stock fields cause rounding residual possibility: three-term balance has theoretical bound 1.5 ticks (integer residual ≤1), five-term ≤2.5 ticks (integer residual ≤2). Outside those bounds blocks the actual aggregate, not a source adjustment. Net foreign position is not official reserves, and a difference of end-period stocks is not a transaction/flow; foreign valuations, reclassification and other factors can affect observed stocks.

## Actual accounting and coverage evidence

64 consecutive month-end labels, 11 native series, 704 numeric values, July 2021–October 2026. All 64 signed Other Items stocks negative; other ten reported series nonnegative in this captured dataset (not a universal sign rule). The exact reconciliation counts:
- M2 less M1 and quasi-money: 64/64 zero.
- Net foreign position less monetary authority and banks: 64/64 zero.
- M2 less domestic credit plus government deposits less net foreign position and other items: 64/64 zero.
- Domestic credit less government and private sector: 48/64 zero, 8 each at plus/minus one tick (0.1 S$ million), all inside independent printed-precision bound. No repairs or out-of-bound months.

Exact native Treasury and ECB sources independently admitted, Treasury prior archive 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3, current XML e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d, ECB archive 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd, ECB receipt 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8. Use latest native US Treasury 2/10-year par quotations and ECB USD/SGD exact reference cross within same calendar month. No earlier complete fallback if latest lacks value, no filling or extrapolation, no assumed simultaneous availability or monthly FX execution quote. FX context supports presence, not conversion or valuation of SGD domestic monetary stock. Actual capture-only historical support remains zero.

| Fixed period | Stock months | Exact complete same-month joint context | Adjacent monthly stock differences | Treasury latest date equals calendar end | ECB latest date equals calendar end |
|---|---:|---:|---:|---:|---:|
| July 2021–Dec 2022 | 18 | 18 | 17 | 13 | 13 |
| 2023–2024 | 24 | 24 | 24 | 17 | 17 |
| 2025–Oct 2026 | 22 | 22 | 22 | 15 | 15 |
| Total | 64 | 64 | 63 | 45 | 45 |

All month keys match, while 19 have a different latest native reference date from the calendar month-end label. Previous stock month is required for a difference; the first source month lacks one, no difference fabricated. For M2, observed stock increases/decreases by fixed period are 10/7, 16/8, 17/5. Domestic credit changes 14/3, 18/6, 19/3. Net foreign position changes 7/10, 15/9, 14/8. These are descriptive stock-direction counts, not cross-border capital flows, causal evaluation, yield data, investment return, portfolio valuation or a predictive recommendation.

## Offline reproduction

Existing full QuantAI environment using native Treasury/ECB source admission (no new dependency). Supply explicit private files/directories; output parent must exist, no overwrite. No source acquisition from audit command.

    python -I -B scripts/audit_singapore_monetary_survey.py --failed-source-dir "C:\private\mas-sora-private" --survey-source-dir "C:\private\singapore-monetary-survey-private" --archival-source-dir "C:\private\treasury-archive" --current-source-dir "C:\private\treasury-current-private" --ecb-source-dir "C:\private\ecb" --receipt "C:\private-output\survey.json"

Repeat under a different output name or append --verify-sha256 with trusted digest for source replay comparison. Actual two aggregate receipts match 7005B SHA-256 fd1d96f6598a8b40c7bf8d0e2ea0d610a3cee165477a03fb383a178948a451e8 and inner canonical SHA-256 747f60c42d3745540526cdac7872e8d23ec9e3379b436d1ea9d784ad08cdcd2b. Explicit source re-verification succeeded. 21 focused tests and repository-config Ruff passed. All raw input rows remain local/private; no fees, actual orders or external deployment.

## Eight meaningful acceptance criteria

1. M2089: Verify distinct official Asia benchmark attempt and exact admission failure; no fake SORA or repeat access.
2. M2090: Acquire distinct current official Singapore monthly stock dataset and document precise no-key open-data rights/receipt.
3. M2091: Exact API response/series/month schema, duplicate fields and pagination count gates, both acquisition receipts pinned.
4. M2092: Preserve S$ million end-period signed native stock units, printed precision and July2021 scope change.
5. M2093: Actual exact accounting identities and independent rounding-bound diagnosis with no repaired amounts.
6. M2094: Actual Treasury/ECB SGD reference coverage by exact calendar month and native anchor date, no inferred synchronous publication.
7. M2095: Fixed adjacent-month stock difference context, not flow or price/return model; recording real release/vintage/data end.
8. M2096: Repeated actual aggregate bytes with independent verification, no-overwrite CLI and regressions; no raw transfer.

The actual monetary-survey dataset is complementary to rate research; obtaining a genuine SGD overnight/sovereign quotation source is still a separate future task.
