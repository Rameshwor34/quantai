# Actual NY Fed USD overnight funding reference acquisition and coverage

Source: Federal Reserve Bank of New York, Secured Overnight Financing Rate Data (SOFR) and Overnight Bank Funding Rate (OBFR). SOFR and OBFR data are subject to the Terms of Use at newyorkfed.org. The New York Fed bears no responsibility for QuantAI's publication of these data, does not sanction or endorse republication, and assumes no liability for your use. The project is not affiliated with the New York Fed and does not claim its endorsement. See [required reference-rate disclosures and Terms of Use](https://www.newyorkfed.org/privacy/termsofuse). The SOFR underlying dataset includes information licensed from DTCC Solutions; this and the stated liability, notice and other use restrictions remain subject to review. No raw data redistribution and no commercial clearance.

## New official source and acquisition

SOFR is a volume-weighted median reference for overnight borrowing secured by US Treasury securities, includes filtered and broad repo transaction inputs, and is not a generic record of any particular collateral or counterparty's executable financing. OBFR is a volume-weighted median overnight unsecured bank funding reference, including federal funds, certain Eurodollar transactions and selected deposits. The cross-border USD market component is useful in global macro and liquidity context for equities, FX, futures and other research, but these rates are not universal world financing rates or any particular strategy's funding expense.

Read the [SOFR methodology](https://www.newyorkfed.org/markets/reference-rates/sofr/), [OBFR methodology](https://www.newyorkfed.org/markets/reference-rates/obfr), [reference rate calculation/publication information](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates), [public API documentation](https://markets.newyorkfed.org/static/docs/markets-api.html) and [terms](https://www.newyorkfed.org/privacy/termsofuse). API is public for these two requests, no credentials, fees or personal information supplied. Each distinct request was made once, bounded to a combined 3 MB; both returned HTTP200 application/json. No retries, background monitoring or external outreach.

| Private filename | Bytes | SHA-256 |
|---|---:|---|
| nyfed-sofr.json | 422500 | 8e87c37cb9cfb8fb119baa3c8ca9dae5d473102a7d7b4b29f3b98c2222eaeb6f |
| nyfed-obfr.json | 424672 | 01b82061470e0d53db30d5a6a6a4d28afc055e3bc068e71b9067ace2c4472341 |
| nyfed-funding-receipt.json | 856 | a48999afc9df269fde3f04a3fe1c3040ec1bd4fd4d6f4feacb5cf4eb06aeee70 |

Total raw payload 847172 bytes. Official exact endpoint [SOFR](https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate=2019-01-01&endDate=2026-12-24&type=rate), request 2026-12-26 UTC 09:07:49.455625 to 09:07:50.810250. Official endpoint [OBFR](https://markets.newyorkfed.org/api/rates/unsecured/obfr/search.json?startDate=2019-01-01&endDate=2026-12-24&type=rate), request 09:07:50.811251 to 09:07:51.939573. Explicit rates and percentile fields, not volume, were requested. Source bytes remain private.

## Exact schema and quote timing

Exact source receipt identifies endpoint, request clocks, response status, media type, bytes and hashes. Both JSON payloads have exactly one refRates list with bounded known counts; strictly descending unique effective dates in requested 2019–2026 range, no future label beyond nominal capture; identity SOFR or OBFR, numeric annual percentage rate, percentiles 1/25/75/99, known revision flag blank or r, optional numeric footnote. Duplicate JSON keys, precision >1bp, malformed fields, nonfinite values, out-of-order quantiles, invalid calendar and unknown footnotes or missingness pattern are rejected. Percentiles admitted only when all four are present and ordered around median reference rate. Numeric annual rate converted exactly to integer basis points. Footnote IDs are preserved as observed, not interpreted as specific contingencies beyond the admitted missingness state because the numeric API ID mapping was not independently established. SOFR ID2 appears twice with all percentile fields NA, not zero; OBFR ID1 appears once with all percentiles numeric. OBFR has one additional revision-flagged row, separate from footnote. Blank revision flag does not prove unrevised history.

Effective dates describe underlying prior-business-day transactions, not their publication. SOFR typically publishes around 08:00 ET the next business day; OBFR around 09:00 ET the next business day. Rates may be revised around 14:30 ET and subsequent summary statistics can differ. Different holiday schedules and market hours apply; the latest exact source dates are December 23, 2026, while requested end December 24, 2026. We do not infer late release, absent holiday versus failed publication or what was first available on any original issue date. Captures occurred on Dec 26 after all historical effective labels; capture-only historical availability is zero.

## Actual source overview and fixed coverage study

SOFR 1992 rate labels from January 2, 2019 to December 23, 2026; OBFR 2003 same date limits. All 1992 SOFR labels have an OBFR counterpart (OBFR 11 additional labels). SOFR clean 1990, OBFR clean 2001, with clean defined narrowly as no recorded flag/footnote and all percentiles present, not vintage validation. 1988 clean common funding labels.

For context, independently admit native Treasury old + M1736 current archive for 13-week coupon-equivalent annual quoted yield and ECB historical USD-per-EUR reference rate. Source receipt hashes old Treasury 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3, current Treasury e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d, ECB zip 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd, ECB receipt 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8. Distinct tenor, participant, secured/unsecured and quote conventions; bill yield minus overnight rate is not realized risk-free return, collateral haircut, credit spread or actual financing expense. FX leg only tests same-date contextual coverage, not exchange-rate modeling or execution. Exact date joins have no fill, no inferred synchronized closing or release clock, and missing context states remain separately counted.

| Fixed effective label window | SOFR | OBFR | Both funding | Clean both | Funding+bill+FX joint | Clean joint | Median SOFR−OBFR annual bp (all/clean) | Median SOFR−13wk bill coupon quoted annual bp (joint) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2019–2021 | 751 | 756 | 751 | 748 | 745 | 742 | 0 / 0 | 0 |
| 2022–2024 | 748 | 751 | 748 | 747 | 741 | 740 | -1 / -1 | -16 |
| 2025–2026 (partial) | 493 | 496 | 493 | 493 | 488 | 488 | +1 / +1 | -3 |
| Total counts | 1992 | 2003 | 1992 | 1988 | 1974 | 1970 | — | — |

This actual benchmark addresses source admission, rate convention and common-support risk, not market price forecasting. No independent market-price validation, return, causal, credit premium or business valuation claim. The descriptive SOFR−OBFR basis and percentiles provide possible future research context subject to actual prospective availability and separate licensing. Median in a fixed window, not a trading strategy.

## Offline reproduction

Existing full project environment required (native Treasury/ECB source parsers and zone data), no new dependency or network request. Explicit local private paths; output parent must exist, atomic no-overwrite.

    python -I -B scripts/audit_nyfed_funding_reference.py --nyfed-source-dir "C:\private\nyfed-funding-private" --archival-source-dir "C:\private\treasury-archive" --current-source-dir "C:\private\treasury-current-private" --ecb-source-dir "C:\private\ecb" --receipt "C:\private-output\funding-context.json"

Independent repeat uses a new output path or add --verify-sha256 and independently trusted digest to recompose and compare an existing receipt. Final two actual aggregate outputs match exactly: 9188B SHA-256 fa14ceda38a99eb55d945621184fa39f559b4c56c2de4a4636d4379fcc12eafd, inner canonical SHA-256 818ece1622c5e62c3b0442b95a454dba35e7b3dade15a24dcfc1e54424032e72. Explicit source replay verified, 19 focused tests and repository-config Ruff passed. All raw inputs remain private; receipts export aggregate-only statistics, no raw series.

## Eight milestones

1. M2001: Verify distinct official NY Fed USD financing reference source, methodology, public API, publication and rights requirements; actual one-time bounded acquisition.
2. M2002: Exact private payload and request/response receipt independently pinned, strict source/clock/schema gate.
3. M2003: Exact annual percentage-to-bp conversion, median/percentile order, duplicate/date/type/precision validation.
4. M2004: Real API revision/footnote/missingness states preserved; no missing imputation and no full revision-history assumption.
5. M2005: Native Treasury archive/current and ECB independently pinned context, explicit quote/tenor and FX reference distinctions.
6. M2006: Common effective-date coverage, exhaustive missingness partition, flagged-versus-clean comparison on fixed windows.
7. M2007: Actual annual quote basis distributions and data-end caveats with no execution/cause/forecast claims.
8. M2008: Deterministic actual aggregate repeat and independent verification, no-overwrite CLI, tested source admission and documentation.

No paid services, new credentials, actual trades, raw source redistribution, active checkout writes or external deployment.
