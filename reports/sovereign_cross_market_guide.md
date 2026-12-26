# Japan sovereign source attempt and actual US–Japan policy context

## M1769–1776: source access and limits

Japan Ministry of Finance [interest-rate index](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/index.htm) links to [historical 1974 onward CSV](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv) and [current CSV](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv). The [official methodology](https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm) states that JGB fixed maturity curves use secondary-market prices at 15:00 local time with semiannual compounding, published next business day 09:30, and use upstream JSDA OTC reference pricing. These are sovereign market quotations, not central-bank policy rates. The [MOF copyright notice](https://www.mof.go.jp/english/about_mof/notice/index.html) applies Japanese Public Data License 1.0 where there are no separate rights indications; upstream rights still require review. No commercial permission is asserted.

Each official CSV endpoint was requested once, bounded to a combined 4 MB, without credentials. Neither succeeded; both returned URLError, not an inspected source response or confirmed HTTP status. No retries, alternate proxies, synthetic JGB prices or bypass occurred. The private receipt jgb-mof-source-receipt.json (568 B, SHA-256 9b1e48302c1c462f6f7531a3dc71427c0a93074fd6374c15e13dd252e8961974) records the exact requests: historical start/end 2026-12-26 UTC 07:47:25.560325/07:47:25.698487; current start/end 07:47:25.698487/07:47:25.784718. Zero JGB rows were admitted.

## Explicit fallback: actual policy-rate context, not sovereign yield comparison

Use the existing official [BIS central-bank policy-rate source](https://data.bis.org/topics/CBPOL) and [BIS data terms](https://data.bis.org/help/legal) and actual admitted Treasury nominal archive and current XML. The BIS input contains daily end-of-period US Federal Reserve target midpoint and Japanese short-term BOJ policy values. The Japanese compilation definition changes on 2024-03-21 and 2024-08-01; historical policy rate under earlier yield-curve control remains the short-term policy rate, not 10-year JGB yields. The US series contains daily calendar labels, including weekends; the Japanese series has distinct label coverage. We never treat absence as a zero quote and do not infer venue holidays or market outages. Treasury 2-year and 10-year nominal constant maturity par yields have distinct duration/quote conventions from overnight policy targets. All are annual percentage quotes, not holding-period returns.

The source loader reuses existing exact archive admissions:
- BIS ZIP SHA 3b6083d6c3ff64e603890ded24f69aa1895fea1039667b73468f7c9adadbb54d and receipt SHA 9506b2c8da636a256ffdf44345e40a314c45c1937f4ada2124b8e70c060da427.
- Treasury prior archive receipt SHA 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3 and current M1736 XML receipt SHA e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d.
- Exact source bytes, quote units, source receipts and metadata hashes are checked; the failed MOF receipt is independently pinned and no unadmitted JGB file is accepted in the failure folder.

Compare only exact same native date labels and complete US policy, Japan policy and both Treasury tenors, using no forward fill, no inferred first-publication time and no interpolation. Date labels across local markets do not establish simultaneous market closes or information availability. This is a retrospective descriptive cohort; the captures happened on December 26, 2026, after all evaluated labels. Actual as-issued issue support remains zero. These results are not forecasts, a causal test, an international sovereign yield-spread series, or an investment recommendation.

## Actual aggregate findings

All statistics use precisely the same complete joint support within each fixed date window. Reported unit is basis points, annual quote differences, not investment return.

| Window | Matched labels / Treasury labels | Median US–JP policy difference (bp) | Median Treasury 10y–2y slope (bp) | Median Treasury 2y vs US policy (bp) |
|---|---:|---:|---:|---:|
| 2019–2021 | 752 / 752 | 22.5 | 52 | 2.5 |
| 2022–2024-03-20 | 554 / 554 | 472.5 | -41 | -16 |
| 2024-03-21–2024-07-31 | 91 / 91 | 532.5 | -35 | -63.5 |
| 2024-08-01–2024-12-31 | 104 / 104 | 462.5 | 9 | -89.5 |
| 2025–2026-12-24 | 492 / 495 | 287.5 | 49 | -11.5 |

Total joint complete 1993/1996. Three late Treasury labels after the final BIS date (December 21, 2026) are not joined or backfilled. The early US policy difference remained positive on the common cohort, but that is not a tradable funding spread. Among the 554 labels of the second fixed window, 430 slope observations were negative and 123 positive, with one zero; the complete 2025–2026 cohort's 492 slopes were positive. The numbers illustrate composition and grouping, not independence or causal evidence. The Japan JGB curve is still missing: a separate genuinely accessible official source with commercial terms and publication provenance is a prerequisite to actual cross-sovereign yield research.

## Reproduction and acceptance

Requires existing QuantAI Python environment (full package imports existing PyYAML and zone data); M1736 Treasury current-coverage module is a required source dependency. Run offline, with explicit private inputs and fresh destination:

    python -I -B scripts/audit_sovereign_cross_market.py --failed-source-dir "C:\private\japan-mof-private" --bis-source-dir "C:\private\bis" --archival-source-dir "C:\private\treasury-archive" --current-source-dir "C:\private\treasury-current-private" --receipt "C:\private-output\japan-us-context.json"

Use a second receipt destination for independent rerun, or append --verify-sha256 and the exact trusted receipt digest to recompose and compare the existing aggregate. Never overwrite an existing receipt; raw volumes and source paths are not published. The 8191-byte aggregate receipt repeated exactly, SHA-256 ee8595991a1001eb708bfc2a8340439694784f1c9e700a6df6b12ccfd52871d9, inner SHA-256 c2c5d95c381c2460131d53cabf11ff355d53fbfc89b97b2fbc8b85cd1a6f6136. Explicit source re-verification passed. Twenty-one focused tests and Ruff with actual repository config passed. No new dependencies, fees, checkout edits, deployment, order execution or raw redistribution.

## Engineering milestone additions

- M1769: Official MOF methodology and terms verification; actual bounded failed capture receipt, not mislabelled as an acquired dataset.
- M1770: Exact failed-attempt source pin, strict chronology and rejection of unadmitted JGB payloads.
- M1771: Reuse native BIS daily identities/metadata and actual prior/current Treasury source admissions; no false daily/monthly conversion.
- M1772: Fixed Japan definition-break chronology with disjoint cohorts.
- M1773: Exact joint coverage with missing labels and incomplete tenor diagnosis, no interpolation/carry.
- M1774: Exact annual quote difference units and common-support descriptive medians/sign counts, explicit quote convention distinctions.
- M1775: Concrete actual evidence of late BIS-vs-Treasury coverage boundary and zero actual historical release evidence.
- M1776: Aggregate-only offline no-overwrite CLI, exact source re-verification, tests and documentation.

The fallback makes a usable actual data-coverage study but does NOT close the Japan sovereign yield acquisition gap. No raw data is transported in the deliverable.
