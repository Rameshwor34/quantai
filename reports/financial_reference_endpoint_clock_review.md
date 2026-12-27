# B56 — Q054: reference endpoint clocks and information cutoffs

**Partial evidence gate.** PDF p.13 Q054 (D/P1) requires explicit interval endpoints and information cutoffs rather than assuming joint observation dates imply the same economic interval. The prior four-family private diagnostic found 35 sign conflicts when own previous-date endpoints were compared with joint previous-date endpoints. See [original calendar alignment](cross_session_alignment_guide.md). Those results are preserved; this separate lane tests a new clock-level falsification with documentary evidence and exact timezone arithmetic. It does not recalculate the 35 conflicts or access private market values.

## Primary-source documents and what they establish

| Source | Evidence | Limit |
| --- | --- | --- |
| [Federal Reserve H.10 release description](https://www.federalreserve.gov/releases/H10/about.htm), [publication schedule](https://www.federalreserve.gov/releases/h10/) | Bilateral FX nominal observation at noon New York; prior-week publication normally Monday 16:15 ET, next business day for a federal holiday | The broad index's actual clock cannot be inferred from the bilateral description; no original receipt timestamp |
| [ECB euro references](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), [TARGET guide, section 2.6](https://www.ecb.europa.eu/paym/target/consolidation/profuse/shared/pdf/R2024.NOV_p1_fundamentals.en.pdf) | Nominal rate-setting around 14:10 CET, usually published around 16:00 CET, excluding TARGET closings | Approximate method clock, no per-row timestamp or proven receipt; both Frankfurt civil time and literal CET tested |
| [US Treasury methodology](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology/) | Indicative bid-side inputs near 15:30 ET each trading day; curve usually available by 18:00 ET | Not actual transactions; schedule can vary, individual historic Treasury rows not checked here |
| [NY Fed SOFR](https://www.newyorkfed.org/markets/reference-rates/sofr), [OBFR](https://www.newyorkfed.org/markets/reference-rates/obfr), [reference-rate methodology](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates) | Distinct secured and unsecured underlying transaction sets; morning publication usually about 08:00 and 09:00 ET for prior business-day observations, respectively; revisions possible | Not a simultaneous point observation; same label does not establish same transaction coverage, maturity or receipt |

Six manually inspected official H.10 weekly archive documents display five numerically populated bilateral euro columns each, covering all 30 stated labels (not necessarily first-issued or unrevised). Only document dates, labels and numeric presence are retained. No third-party FX quotations are republished:

- [11 Mar](https://www.federalreserve.gov/releases/h10/20240311/): March 4–8
- [18 Mar](https://www.federalreserve.gov/releases/h10/20240318/): March 11–15
- [1 Apr](https://www.federalreserve.gov/releases/h10/20240401/): March 25–29
- [8 Apr](https://www.federalreserve.gov/releases/h10/20240408/): April 1–5
- [4 Nov](https://www.federalreserve.gov/releases/h10/20241104/): October 28–November 1
- [12 Nov](https://www.federalreserve.gov/releases/h10/20241112/): November 4–8 (Tuesday displayed release date)

## Documentary clock sensitivity

For these 30 labels, the H.10 noon ET method and conditional Treasury 15:30 ET method differ by **210 minutes** on 29 labels; the Treasury proxy is withheld on March 29 because of the explicit repo-market closure warning, not based on a claim that the Treasury CMT row is missing. On 28 of the 30 labels the ECB workday method is conditionally modeled; the other two, March 29 (Good Friday) and April 1 (Easter Monday), are TARGET closure labels according to the TARGET calendar rule. H.10 displays euro values for both. No ECB or Treasury historical daily value presence is asserted for the other rows.

Frankfurt civil time convention gives 14 nominal H.10-vs-ECB gaps of 170 minutes and 14 of 230 minutes; literal fixed UTC+1 gives 18 and 10 respectively. Both scenarios show a systematic difference, but no exact per-observation lag claim. Of 27 successive selected H.10 pairs within five calendar days, two nominal ECB/H.10 durations differ by 60 minutes: March 8→11 (71 vs 72 hours) and November 1→4 (73 vs 72 hours), due to different DST transition dates. The calculation uses timezone offsets rather than subtracting date labels or local wall-clock times. Pairs with a closed ECB endpoint stay null.

H.10 nominal release schedule sensitivity: no selected quote's modeled weekly release is strictly before its own same-label ET 16:00 or 18:30 cutoff, or before 16:14 ET on the displayed release date. All 30 nominal schedules precede 16:16 ET on their displayed release dates. These are **schedule comparisons only**, not availability. Zero rows have historical original-receipt evidence and zero synchronous actual intervals are confirmed. Do not mistake the schedule proxy for actual publication, trade observation or valid model feature timing.

## Actual documented holiday exception

The [NY Fed March 8, 2024 notice](https://www.newyorkfed.org/markets/opolicy/operating_policy_240308a) distinguishes March 29 repo-market closure from open unsecured money markets. According to the notice, SOFR would not be published on or for March 29, and the next repo benchmark release was scheduled April 1, covering trades settling March 28 and maturing April 1. This is a four-calendar-day settlement-to-maturity span. OBFR publication was planned on and for March 29. No actual transaction timestamp, receipt, value or completion is inferred. This independently demonstrates why the date-matched SOFR−OBFR spread cannot be assumed to have a universal one-calendar-day horizon or shared market calendar.

## Strict caller-attested interval gate

```bash
python -I -B scripts/audit_reference_endpoint_clock.py
```

The deterministic output includes both UTC clock interpretations, explicit method and publication proxies, exact date support and no fabricated actual timestamps. For later authorized captures, the pure `compare_captured_intervals` takes each exact interval's two UTC-aware endpoints, two received-at times and corresponding SHA-256 identity strings. It rejects malformed pins, impossible chronology, missing/naive clocks, cutoff equality and any unequal actual endpoint. Different input timezone representations of the same instant compare correctly. Matching means exact clock support only, not instrument or economic equivalence. The gate does not authenticate raw bytes itself; trusted source admission must first verify these identities and receipt records. No schedule proxy is fed into that function; its tests use fictional intervals.

Actual method/archival evidence is distinct from private market data and from generated gate tests. The historical four-family data are not available on the cloud computer, and the owner's laptop remains offline. Re-running the 35-conflict study on a new actual information-clock common support requires true native observation and receipt evidence; it is not solved by the documentary clocks. No benchmark, portfolio, investment return, causal or production claim.

Attribution: Federal Reserve Board, U.S. Department of the Treasury, European Central Bank and Federal Reserve Bank of New York, cited documents. No financial values, copyrighted tables, or source bytes republished. Source-specific rights remain distinct; [NY Fed terms](https://www.newyorkfed.org/privacy/termsofuse) and [H.10 disclaimer](https://www.federalreserve.gov/disclaimer.htm), no commercial clearance claimed.

Combined prior calendar alignment and new endpoint tests: **34 passed** (18 new), including independent UTC oracle for five historical dates, two DST crossing pairs, closure and cutoff counts, received-at equality rejection, exact interval normalization and isolated CLI. Ruff clean. Canonical body SHA-256 `eac1ed703fa95783a7e4212eb5a195dba146c43d138f9dbd372aa41fcb8c5372`; stdout including newline `0cd3fe58f8fd526547a858b192769826e9f8fab0dbd0ce35467c16116fac2a3e`. Two isolated calls match byte-for-byte. Existing reports and prospective freeze unchanged.
