# Official nominal broad US dollar index: exact source admission and reference context

## New global-market source

Source: Board of Governors of the Federal Reserve System, [H.10 nominal Broad Dollar Index daily history](https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm), series JRXWTFB_N.B. This is a trade-weighted nominal USD index, with higher levels indicating dollar appreciation and daily current-method historical series starting January 2006. It captures a broad international exchange-rate environment distinct from the bilateral EUR reference rates already held. It is not a currency amount, asset price, cryptocurrency, return, executable quote or actual portfolio exposure. It may provide a macro backdrop for global market research after independently verified availability and evaluation, not a live signal.

Read [official H.10 release](https://www.federalreserve.gov/releases/h10/), [technical Q&A](https://www.federalreserve.gov/releases/h10/h10_technical_qa.htm), [H.10 DDP corrections/retirement notice](https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H10) and [Board copyright/disclaimer](https://www.federalreserve.gov/disclaimer.htm). Board website information generally public domain unless otherwise indicated, with Board attribution and possible third-party restrictions. No official endorsement, Board insignia or commercial permission asserted. All raw files remain private and not redistributed; other source terms apply separately.

One exact public HTTP GET to the official index historical HTML succeeded HTTP200 text/html on 2026-12-26 UTC, request 09:47:24.159789–09:47:29.147834, bounded 3 MB cap, no key, account, credentials, personal data, payment or retry. Exact private files:
- fed-h10-broad.html 903750B SHA-256 6f835d500ec8d7a08d01c4f4b5a2ae71354c8d15f3eebbacd8106ebbec3abc66.
- fed-h10-broad-receipt.json 340B SHA-256 04f93700f0b2334640ca0e6e2435c83946fe5dbf4bd24133eac62c143335c5ba.

## Source lineage, strict table and actual timing

Exact source receipt validates URL, method, status, media type, bytes, hashes and UTC capture chronology. Historical HTML is parsed as text, not executed or browsed; exact unique data marker, sole table, release date, title, index direction statement, attribute/header grammar and two-column row structure. Reject unexpected row markup, wrong release/title, duplicate/out-of-order labels, invalid date, weekend, out-of-range date or malformed numeric value. Require exactly all weekdays January 2 2006 through December 18 2026, 5470 sequential labels. Explicit ND preserved as missing, not zero or interpolated; numeric levels must have four decimal places, mapped exactly to integer 0.0001 index-point ticks.

**Actual source:** 5470 weekday labels, 5255 numeric values and 215 ND. Nonobserved labels are not claimed to be specific holidays, and a numeric weekday does not independently verify a market session. Release date Monday December 21, 2026, last observation December 18. H.10 normally releases prior-business-week daily values on Mondays at 16:15 ET; federal holiday can shift release. Capture December 26. Therefore an observation date is not a publication timestamp. The source snapshot cannot prove original historical release value or historical availability. Actual capture-only historical support is zero.

The official February 4 2019 methodology change incorporated both goods and services trade weights and retained the broad index mnemonic previously used for goods-only version; current-method history is back to January 2006. June 24 2019 rebase moved from first day=100 to January 2006 monthly mean=100. Current HTML archive's January 2006 22 numeric labels have exact mean 22000001/22 integer index ticks (100.000004545… index points); the difference from 100 is 1/22 display tick, inside half-tick rounding tolerance. This confirms the current revised archive's rebase convention at published precision, not what could have been known in 2006. Do not splice older goods-only or old-base archives into the modern series. Also the official current DDP page notes November 2026 G.5 and Nov30/Dec7 H.10 DDP correction episodes; no independent prior vintage of these dates was acquired, therefore no inferred revision magnitude. The DDP package feature is scheduled for retirement in 2027; this audit is pinned to exact current HTML data, not a new future acquisition process.

## Actual fixed exact-date context comparison

Use existing native separately admitted ECB USD-per-EUR reference, Treasury nominal constant maturity 2/10-year par yields, and NY Fed SOFR/OBFR funding context. They have different economic objects and local clocks. ECB bilateral FX cannot be equated to a Fed weighted basket; Treasury par curves are annual price-derived estimated quotes, NY Fed financing references secured/unsecured and distinct from bond tenors. Only presence and descriptive H.10 index levels on same native dates are evaluated, not predictive relationships, cross-currency PnL or returns. No fill, interpolation, quote equivalence, presumed simultaneous availability, or inference of trading signal.

Source lineage: existing Treasury old archive receipt 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3, current M1736 XML receipt e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d; ECB ZIP 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd, ECB receipt 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8; NY Fed SOFR/OBFR source receipt a48999afc9df269fde3f04a3fe1c3040ec1bd4fd4d6f4feacb5cf4eb06aeee70. Source: Federal Reserve Bank of New York funding reference data, subject to [its Terms of Use](https://www.newyorkfed.org/privacy/termsofuse). SOFR and OBFR data are subject to the Terms of Use at newyorkfed.org. The New York Fed bears no responsibility for QuantAI's publication of these data, does not sanction or endorse republication, and assumes no liability for your use. No affiliation, endorsement or third-party rights clearance.

| Fixed window | H.10 weekday labels | H.10 numeric | H.10 ND | H.10+ECB+Treasury exact common dates | Also SOFR+OBFR complete |
|---|---:|---:|---:|---:|---:|
| 2006–2010 | 1305 | 1277 | 28 | 1231 | 0 |
| 2011–2018 | 2086 | 1989 | 97 | 1963 | 0 |
| 2019–2021 | 784 | 747 | 37 | 738 | 738 |
| 2022–2024 | 782 | 750 | 32 | 740 | 740 |
| 2025–2026 partial to Dec18 | 513 | 492 | 21 | 485 | 485 |
| Total | 5470 | 5255 | 215 | 5157 | 1963 |

There are 5157 exact three-family numeric common dates and 1963 dates with additional actual funding context. Earlier 2006–18 has no admitted NY Fed funding panel under this project; no hidden backfill. 2019 onward both funding rate labels exist on every three-family common date. The exhaustive four-bit coverage-state partition anchored to the H.10 weekday label axis distinguishes source gaps, including H.10 ND, rather than treating them as observed index changes. Actual medians and min/max H.10 index levels on differing supports are aggregate descriptive diagnostics only. Not an observed tradable basket, price prediction, causal or risk-premium result.

## Offline reproduction

Existing project environment, native M1736 Treasury bridge and M2008 NY Fed funding parser required; no new packages or download. Use explicit private roots, output in existing private directory, no overwrite.

    python -I -B scripts/audit_fed_h10_broad_reference.py --h10-source-dir "C:\private\fed-h10-broad-private" --archival-source-dir "C:\private\treasury-archive" --current-source-dir "C:\private\treasury-current-private" --ecb-source-dir "C:\private\ecb" --nyfed-source-dir "C:\private\nyfed-funding-private" --receipt "C:\private-output\h10-context.json"

Independent repeat with a new output name, or append --verify-sha256 and exact independently trusted digest for source replay. Two actual final aggregate receipts match 8830B SHA-256 f71c6cedff332f60eae4ec788d71e883792227a4f9cb4574a37d76ed27789ec3, inner canonical SHA-256 f5d84bc5a2710748b4985f072af1ed29f76cf9950cf82785dab64eeaf6cf903c. Explicit source replay verified. Twenty-five focused tests and repository-config Ruff passed. No raw data exported to receipt, no fees, source acquisition from audit script, active checkout modifications, deployment or market actions.

## Eight substantive criteria

1. M2129: Distinct official broad USD index source and one bounded real acquisition, exact receipt and usage conditions.
2. M2130: Strict unique release/title/unit/table grammar and exact native date schema, no HTML execution.
3. M2131: Preserve real weekday label axis, numeric four-decimal index units and explicit ND, no zero substitution.
4. M2132: Confirm exact January2006 rebase under current archive rounding; preserve 2019 methodology and correction notes without vintage claims.
5. M2133: Native separately pinned Treasury/ECB/NYFed source context, economic objects differentiated.
6. M2134: Fixed common exact-date count, exhaustive source state partition, funding start coverage limit.
7. M2135: Descriptive level support contrasts rather than returns, no synchronization or actual historical availability.
8. M2136: Deterministic aggregate-only no-overwrite CLI, actual repeat and independent source verification, focused regressions and documentation.
