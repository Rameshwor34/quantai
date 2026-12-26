# Treasury macro pilot (M1041–M1048)

This is a zero-cost, bounded, local-only data and availability audit. It does not evaluate a strategy, reopen an existing financial holdout, claim historical first publication or authorize live trading. The source archive consists of exactly three already downloaded provider CSVs (total 1,039,324 bytes) and their pinned local capture receipt. No raw market rows are published.

## Reproduce

From QuantAI checkout, using the existing virtual environment:

```powershell
python -I -B scripts/audit_treasury_macro.py --source-dir <explicit-local-folder>
```

The directory must contain exact pinned filenames/bytes, including `source_receipt.json`. CLI prints only canonical aggregate JSON; no write or download. The source receipt and individual file hashes are independently fixed in code. Do not modify the registered real data manifest, historical results, or source rights classification to admit these retrospective inputs.

| Milestone | Outcome and industry/research value |
|---|---|
| M1041 | Exact local source receipt, per-file SHA-256 and byte caps; reproducibility/admission rather than unverified CSV ingestion |
| M1042 | Typed nominal CMT, real CMT and bill quotations using exact decimal percentage values and explicit basis-point conversion; negative/zero/blank distinct and schema/date width verified |
| M1043 | Per-series measured coverage, leading/interior/trailing gaps and longest interior source-row gap; prevents assuming every quoted tenor existed across history |
| M1044 | Strict observed capture availability separately from retrospective 1/2/7-local-calendar-day midnight ET lag emulation; explicit timezone, no future dates or historical first-publication assertion |
| M1045 | Nine matched-date slope, real/nominal spread and bill quotation features; no cross-date spread or dimension mismatch; no exact breakeven or realized-return claim |
| M1046 | Indexed as-of lookup with bounded seven-calendar-day age, optional earlier jointly observed eligible source date still within same cap; no silent forward-filled stale values |
| M1047 | Common 2016–2024 source-date equity 16:00 ET proxy and UTC-midnight crypto clock audit on all calendar dates and identical date-label subset; no market performance inference |
| M1048 | Deterministic aggregate CLI and repeated actual source audit, unit/negative/control tests and documented source-rights/availability constraints; SEC endpoints blocked not silently replaced |

## Evidence

All 20,016 dates across the three distinct source tables are individually unique within their table. Nominal 8,757 source dates, 1990-01-02 to 2024-12-31; bill 5,755 dates, 2002-01-02 to 2024-12-31; real 5,504 dates, 2003-01-02 to 2024-12-31. These counts are not 20,016 distinct calendar dates across tables.

Nominal 30-year has 995 missing source-date observations, including longest interior gap 994 source rows; 2-month begins 2018-10-16 and 4-month 2022-10-19. Real 20-year begins 2004-07-27, 30-year 2010-02-22. Bills include valid negative quotations down to -0.05 percentage points and 5-year real yields down to -1.91. Blank is absent, not zero or forward filled.

Nine matched-date features have jointly supported source dates ranging 3,719–8,756. Example 10-year minus 2-year nominal slope has 8,756 matched dates, minimum -108 bp, maximum 291 bp. This is retrospective range description, not prediction.

Strict capture-only: all 2016–2024 decision labels fail availability for every feature and captured 2024 observations are stale even at the actual 2026 capture instant under fixed seven-day age policy. The retrospective lag scenarios are explicitly *not* historical first-published vintages. For the nominal 10-year minus 2-year slope, both one- and two-day lag emulations cover 2,250 source-date 16:00 ET equity proxy labels, 2,250 same-date UTC-midnight crypto proxy labels and 3,288 all-calendar UTC-midnight crypto labels. Seven-day lag with age cap seven: 2,160/2,250, 1,758/2,250 and 2,250/3,288 respectively; previous eligible observation support is zero in all three. UTC midnight belongs to the prior local NY date: timezone/cadence and staleness alone change comparability. The equity proxy is Treasury observed dates, **not** an independently verified exchange session calendar. No stock or crypto market labels joined.

The final local audit was executed twice against all three actual files, yielding byte-identical aggregate JSON files (34,783 bytes with newline, SHA-256 `4c35558fdd8341bd8d3770a6115f6dbca04ab3dacab26113fd207c12f64e961a`). Embedded canonical pre-digest aggregate hash `4cf25e65b8e5f273a7fe7f1d31e0d2b690ee21083c5bfc117dd27a41011f5ce2`. Raw capture receipt SHA-256 `39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3`.

## Method limitations / rights / SEC blocked

- [Treasury archive directory](https://home.treasury.gov/interest-rates-data-csv-archive/) and [yield curve methodology](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology/) describe indicative mid-afternoon market inputs, with yield curves normally published by 18:00 ET, but possible delays. Archive historical first-publish/revision clocks were not recovered. The fixed lag emulation is a sensitivity design, not proof that any historical record existed at that lag.
- [Treasury rates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve) describes 2021-12-06 Hermite→monotone convex methodology change and 2008-12-01 TIPS knot-point series break. [Treasury bill conventions](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates) distinguish bank discount (par basis/360 days) from coupon equivalent (purchase price/365 or 366 days). Nominal-minus-real par yield spread is not exact spot breakeven inflation; annual bill coupon quote is not realized daily risk-free return.
- [Treasury site policies](https://home.treasury.gov/subfooter/site-policies-and-notices) and [17 USC §105](https://www.copyright.gov/title17/92chap1.html) provide general rights context. No commercial redistribution or worldwide legal clearance is claimed. Raw sources remain local; only aggregate audit evidence and code may be considered for publication.
- SEC quarterly archive and separate company-facts API attempts returned HTTP 403 in this session; no data admitted and no retry or access bypass. [SEC public XBRL and submissions documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) describes the legitimate free alternative. A later permitted capture would require pinned company CIK, accession-linked submissions acceptance timestamp, fact/unit/period validation, later amendment/restatement versioning, and explicit capture clock; no latest-current ticker join or frames-based timing claim. [SEC Webmaster FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions) describes reuse access generally and special third-party exceptions.
