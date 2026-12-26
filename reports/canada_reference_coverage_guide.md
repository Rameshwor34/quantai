# Canada benchmark source admission attempt and actual North American reference coverage

## Official source and acquisition evidence

Bank of Canada [benchmark bond lookup](https://www.bankofcanada.ca/rates/interest-rates/lookup-bond-yields/) identifies daily 2-year V39051 and 10-year V39055. These are mid-market closing yields for selected Government of Canada benchmark issues that have approximate maturities and can change when the market adopts a new benchmark. The source lists CanDeal Data and Analytics and Bank of Canada. This is not the same quote construction as US Treasury constant-maturity par curve. The [Valet API documentation](https://www.bankofcanada.ca/valet/docs) and [how-to guide](https://www.bankofcanada.ca/valet-api-how-to/) describe no-key observation requests (including multiple series), processing delays and recommended caching. [Bank of Canada terms](https://www.bankofcanada.ca/terms/) permit certain Bank-owned content uses with attribution, accuracy and paid-service free-source notice obligations, but exclude third-party content unless expressly permitted. CanDeal upstream rights remain unresolved; no commercial clearance or raw redistribution.

One combined bounded request (2 MB cap, no credentials) was made to the documented [Valet observations endpoint](https://www.bankofcanada.ca/valet/observations/V39051,V39055/json?start_date=2019-01-01&end_date=2026-12-24). Request start 2026-12-26 08:02:54.205897 UTC, completion 08:02:54.801375 UTC. HTTP 404, no benchmark quote payload saved. No retries or alternate endpoint bypass. The private exact failure receipt boc-source-receipt.json is 323 bytes, SHA-256 afd286722d2306f7000cdffa433b49853e4aa87674a662878e17f1750738c5b9. The requested series exist in official lookup documentation, but their actual per-date data, fields, quote ranges and current live response were not admitted. Canadian sovereign quote acquisition is unresolved.

## Actual fallback: common-date policy, FX and US Treasury support

This design solves a distinct engineering problem: whether observed native daily policy changes can be matched across the three existing source families, on exactly the same dates and the previous calendar date, without using assumed releases or inventing absent prices. It is not a Canada sovereign yield comparison. Data sources:
- [BIS policy rates](https://data.bis.org/topics/CBPOL), [terms](https://data.bis.org/help/legal), daily Federal Reserve target midpoint and Bank of Canada policy rate. ZIP SHA 3b6083d6c3ff64e603890ded24f69aa1895fea1039667b73468f7c9adadbb54d, receipt SHA 9506b2c8da636a256ffdf44345e40a314c45c1937f4ada2124b8e70c060da427.
- [ECB reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), [terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html). Exact CAD per USD cross is CAD-per-EUR divided by USD-per-EUR; inverse recovered independently, reciprocal product exactly one. Reference values are not executable FX prices. ZIP SHA 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd, receipt SHA 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8.
- US Treasury nominal 2-year and 10-year par yield sources with M1736 current XML through 2026-12-24. Archival receipt SHA 39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3; current receipt SHA e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d. No return or pricing model.

All private input bytes are independently admitted by existing native loaders and the failed Bank of Canada receipt itself is pinned. The current Treasury bridge (M1736) is a required dependency. An unadmitted benchmark payload alongside the failure receipt is rejected. No source data is emitted; only aggregate support counts, exact source identity and limitations.

Use fixed calendar windows, exact date labels, no forward/back fill, interpolation, inferred holidays or calendar-time shift. The common-label denominator is the union of Treasury and ECB native labels, including incomplete rows separately, and classifies each observed date into a mutually exclusive state across Treasury selected tenor completion, ECB two-leg completion and policy coverage. Policy-only labels outside Treasury/ECB union are not added to this denominator. A zero rate is valid, not missing.

A policy change label requires that the policy observation on calendar day d and its observation on d-1 both exist and differ. Previous report dates separated by weekends or unknown gaps are NOT bridged. "US observed only" or "Canada observed only" refers to observed changes, not proof that the other policy remained unchanged; independently report count where both policy changes are ascertainable. This counts support, not announcement dates, event returns, policy surprise or model signal. Same/previous-date complete context requires both dates within the fixed cohort; no hidden cross-window inclusion. Different regional local time clocks mean exact date matches do not establish simultaneous publication or historical as-issued data availability.

## Actual results

| Fixed window | Treasury labels | ECB labels | Treasury/ECB union | Joint complete | CA no exact previous calendar label | Observed change label union | Joint same & prior day |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2019–2021 | 752 | 770 | 777 | 741 | 157 | 6 | 5 |
| 2022–2024 | 749 | 768 | 776 | 736 | 160 | 29 | 29 |
| 2025–2026-12-24 | 495 | 507 | 513 | 485 | 102 | 8 | 8 |
| Total | 1996 | 2045 | 2066 | 1962 | 419 | 43 | 42 |

All three windows have complete US Treasury selected tenors and ECB CAD/USD legs on their own admitted labels. The joint support is nevertheless 1962/1996 Treasury labels and 1962/2066 union labels; this is not a missing-price imputation task. The latest joint current-window date is December 18, 2026, even though individual sources have later labels. The observed event union has 43 same-date supports; one US observed change lacks the other policy's exact prior-calendar-day observation, so it cannot be identified as a verified exclusive observed change. All 42 other event labels have both policy changes ascertainable and exact previous-day joint support. The count of 419 Canadian labels without an exact previous-day policy value means some actual policy transitions may not be observable under this strict definition; no claim that all announced policy decisions are represented. Historical as-issued support remains zero because source captures are latest archived snapshots from December 26, not independently captured releases at each prior issue clock.

## Offline reproduction

Run with the existing project Python environment, including existing package dependencies and zone data; no new dependency was added. All paths are explicit local private inputs. The destination parent must exist; no overwrite.

    python -I -B scripts/audit_canada_reference_coverage.py --failed-source-dir "C:\private\canada-boc-private" --bis-source-dir "C:\private\bis" --ecb-source-dir "C:\private\ecb" --archival-source-dir "C:\private\treasury-archive" --current-source-dir "C:\private\treasury-current-private" --receipt "C:\private-output\canada-context.json"

Repeat independently with a new output filename, or append --verify-sha256 with the trusted digest to recompose and compare an existing aggregate. Two actual receipts matched exactly: 7094 bytes, SHA-256 0b429b0832b2cda541aa2a8a09f9549e87155106a5222c2c8de58c8603d99a72; inner canonical SHA-256 1e3734f61e07d6e82d14b92a6444f00f29ae25a3106f4ba190537815ecf0cf89. Explicit actual source replay verification succeeded, 18 focused tests and repository-config Ruff all passed. No checkout edits, paid requests, live deployment, actual orders or raw redistribution.

## Eight milestone criteria

1. M1801: Verify official daily tenor IDs, quote methodology, public API and upstream rights; attempt one real bounded request with exact failure evidence rather than inventing an acquisition.
2. M1802: Strict exact failure receipt admission, UTC chronology and unadmitted payload guard.
3. M1803: Reuse actual independently pinned BIS/ECB/Treasury sources; maintain explicit US/CA identities and quote distinctions.
4. M1804: Exact positive CAD-per-USD reference cross and reciprocal product, without execution price interpretation.
5. M1805: Fixed calendar cohort, partitioned source-family presence and selected-tenor completion without hidden fill.
6. M1806: Strict observed daily policy changes, unknown previous-calendar labels and independent other-policy ascertainability.
7. M1807: Actual common-date support and same-plus-prior calendar support, current source-end discrepancy, no as-issued claim.
8. M1808: Aggregate-only exact replay/no-overwrite CLI, targeted regressions and repository-config lint.

A verified Canadian benchmark yield payload and permission review remain prerequisites for a real Canada-US sovereign curve study.
