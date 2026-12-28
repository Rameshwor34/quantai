# B90 — Q036: versioned industry classifications, unknown shares and the actual BFS bridge

The original financial validity audit Q036 (PDF page 11) requires versioned classification
history, migration and unknown exposure shares. Prior generated dated classification review
supports one fixed taxonomy version. This extends that support across explicitly versioned
fictional snapshots and separately documents an actual official economic classification bridge.
NAICS classifies establishments for statistical purposes; it is not a security-level sector
or country-of-risk classification. No licensed GICS/ICB or portfolio data were acquired.

## Actual documentary and native numerical evidence

The [Census Bureau weekly Business Formation Statistics by NAICS](https://www.census.gov/econ/bfs/data/weeklynaics.html)
page describes an entire historical series restated to 2022 NAICS in its 2025 annual update
and links a one-time bridge table for applications classified under the two vintages.
The published page warns of rounding and continuing revisions; an annual-update label does
not establish when the current file was first available. The exact linked
[Census 2022-to-2017 BFS weight CSV](https://www.census.gov/econ/bfs/csv/2022_2017_BFS_weights.csv)
was captured 2026-12-28, HTTP 200, 2,680 bytes, SHA-256
`713ca2f44e3eee92724df68990b94bc6481dcc15f2bfe54e2455f0d61e5fa3d6`.
Page capture SHA-256 `b0a0d434bcda6302f4c1fd458ee5908d094f422bc29cdd5072f3e22c39e8c648`.
The raw CSV remains private, consistent with repository policy. See the Census
[public-use and citation statement](https://www.census.gov/about/policies/citation.html).
This is an aggregate government statistical publication, not an issuer classification database.

New bounded private-input audit: validate exact caller-pinned bytes, native columns
`tab_22,tab_17,weight`, unique label pairs, positive percentage values and at most four
fractional decimal digits. Source display may omit trailing zeroes; the implementation
tests compatibility with a stipulated four-decimal rounding interval, not proof of the
agency's unrounded values. Never renormalize, invert, infer exact source frequencies
or apply these weights to holdings. An independent integer calculation in units of
one ten-thousandth of a percent reconciled all 168 edges, 17 new-group sums, 20 reverse
sums, degree distributions and the entire aggregate sum; the Decimal implementation agreed.

| Actual retrospective table diagnostic | Result |
|---|---:|
| Unique positive contributing pairs | 168 |
| 2022 group labels, 2017 group labels | 17, 20 |
| 2022 labels with multiple old labels | 17/17 |
| 2017 labels with multiple new labels | 20/20 |
| Native sum by 2022 label, min/max % | 99.9998 / 100.0002 |
| Maximum absolute row residual percentage points | 0.0002 |
| Sum by 2017 label (wrong-direction), min/max % | 2.3532 / 305.1540 |

2022-group degree counts: 4→1, 5→1, 7→6, 13→9 groups; 2017-group degrees:
6→3, 7→4, 9→8, 10→5 groups. Total across all groups 1700.0001%; this is the
sum of 17 near-100% conditional group totals, not a single portfolio percentage.
The reverse sums are evidence that naïvely transposing the table does not supply
old-to-new allocation percentages. A true reverse conditional mapping needs compatible
population marginals and scope; even that would still be a business-application mapping,
not a company-sector classification or security market-cap weight. All 168 edges pertain
to the provided set of BFS bridge groups, not every industry in the economy.
No complete native crosswalk, first historical receipt or translation of investment assets is claimed.
Actual aggregate output SHA-256 `dda9b051e88ae3d7c53271cc2e061ddc48abfc7cfdc12c9fcc2606d8e5b6e624`.

Program adoption dates also differ for the same NAICS vintage:
- BLS [QCEW](https://www.bls.gov/cew/classifications/industry/naics-2022.htm): first-quarter
  2022 full release on September 7, 2022. The agency identifies one-to-one, many-to-one,
  split and removed categories, not just renamed codes.
- BLS [national CES](https://www.bls.gov/ces/notices/2022/naics-2022-announcement.htm):
  January 2023 data publication February 3, 2023; [state/area CES](https://www.bls.gov/sae/additional-resources/details-on-the-conversion-to-the-2022-north-american-industry-classification-system-naics-from-2017-naics.htm)
  January data published March 13, 2023.
- BLS [ECI](https://www.bls.gov/eci/factsheets/eci-reweighting-and-recoding.htm): March 2024.
  Census [implementation timeline](https://www.census.gov/library/reference/code-lists/naics/2022/implementation-timeline.html)
  describes a transition across many programs through 2027, not one global changeover.
  The BLS [copyright statement](https://www.bls.gov/opub/copyright-information.htm) identifies its
  government text/data as public domain with attribution; no third-party illustrations are used.

These are source-labeled program dates, not authenticated receipt clocks. The actual BLS
[2023 CES series change notice](https://www.bls.gov/ces/notices/2023/2023-bmk-series-changes.htm)
documents that classifications for former online/direct sellers were divided among multiple
destination categories while other established industries consolidated. This supports explicit
ambiguity, not forward-filling the old code or choosing whichever new code has largest weight.

## Fictional security-like opening-value comparison

The generated lane takes two strictly advancing decisions with common stipulated holdings and
opening values. Version definitions must be effective by issue and strictly available before it.
Select newest known/effective version; for that version alone choose the latest effective and
prior-available country/sector mapping, independently per asset. No fallback from a missing new-version
classification to an old one. Reject duplicate effective versions, ambiguous revisions, unknown
assets/versions and mappings effective before their version. Explicit null may represent withdrawal
or unknown. A code-label match across versions does not establish equivalent definitions; a changed
code does not prove an issuer migrated economically. No actual identifier mapping or market data.

Example: 100 anonymous opening minor units, three holdings valued 50, 30 and 20. New version
available before and effective on the second decision. One 30-unit mapping arrives exactly at
decision and is withheld. Sector code-label comparison: 50% changed, 20% same, 30% unknown.
Country code-label comparison: 20% changed, 50% same, 30% unknown. Before/after per-axis weights
and unknowns are all calculated against full opening value, never renormalized to known weights.
If the new version is not observed until the issue, old version remains active; if the new-version
mapping is withdrawn, it remains unknown, not filled from the earlier taxonomy.

```sh
python scripts/audit_naics_version_bridge.py --fictional scripts/fixtures/classification_version_comparison.synthetic.json
python scripts/audit_naics_version_bridge.py --private-bfs <local-path> --sha256 <expected-source-sha256>
```

Generated receipt SHA-256 `e4c4bcc4027e1db4535666dc2f71a53db36939543aecdaa0eeaebc5372578514`.
**28/28 distinct local tests passed**, including independently launched CLI lanes, input pin,
reverse-direction distinction, rounding, duplicate/ambiguous states, exact-time withholding,
future effective version, withdrawal, partial unknown and prior output invariance to later rows.
Zero failures, errors or skips; 3.128 seconds; JUnit SHA-256
`fcfbfef465ea9f1bd278a2670c5b1c6eb082953df53e586ed987969cbbcfe93f`.
Full repository Ruff clean. The source and generated scenario stay separate. Q036 remains partial
pending properly licensed global sector/country/security history, actual historical availability,
and real holding mappings. No historical public data artifacts changed.
