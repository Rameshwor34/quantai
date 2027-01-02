# B77 — SOFR official versus indicative methodology vintages (Q052, Q101, Q103)

**Scope:** retrospective, same-administrator aggregate comparison and a fictional DVP-volume fixture.
No actual counterparty financing, proprietary transaction tape, independent benchmark validation, historical
receipt, forecast or investment recommendation. Extends the pinned NY Fed funding reference research without
changing its original receipt or the frozen research campaign.

## Documented transition and source rights

The New York Fed's [July 18, 2024 consultation](https://www.newyorkfed.org/markets/reference-rates/request-for-public-comment-on-proposed-modifications-to-sofr-methodology)
and [October 23, 2024 final statement](https://www.newyorkfed.org/markets/opolicy/operating_policy_241023)
distinguish the original DVP rate-threshold trim (rates strictly below the volume-weighted 25th percentile)
from the new fixed 20% volume trim, with a proportional deduction at the boundary rate.
Under the new approach, identified relevant affiliate transactions are excluded first; the administrator
qualifies that exclusion by the available affiliation evidence and fiduciary status. The new method
applies from the **November 22, 2024 transaction/effective label** and the **November 25 publication label**.
Prior official rates are not restated under this methodology change. The new method does not change BGCR
or TGCR, and the January 2022 acquisition-source change by itself did not change the earlier method.
These are dated document facts, not a guess about historical receipt times or reconstruction of underlying trades.

Reference-rate content is subject to [New York Fed Terms of Use](https://www.newyorkfed.org/privacy/termsofuse).
The New York Fed is not responsible for QuantAI's publication of the SOFR data, does not endorse or sanction
this republication, and has no liability for its use. QuantAI is not affiliated with the New York Fed; the
New York Fed does not endorse or recommend its services. Data underlying SOFR include licensed DTCC Solutions
information; Solutions, its affiliates and the underlying third-party data sources have no liability for this
material. No raw workbook, raw response, individual rates, volume rows, trades or private bytes are published.
Commercial rights and source permission remain unresolved. Only aggregate differences and hashes are recorded.

## Bounded local captures

Two independent endpoint formats from the same administrator, one unauthenticated GET per public endpoint,
observed in the 2026-12-28 02:31–02:32 UTC capture window. Both returned HTTP 200. The ordinary web text reader
could not render the linked XLSX; it was downloaded directly via the public advertised source, not from a
protected source. Neither result establishes an as-issued quote historical receipt or publication clock.

| Private source and bounded scope | Bytes | SHA-256 |
|---|---:|---|
| [Advertised consultation indicative workbook](https://www.newyorkfed.org/medialibrary/media/markets/request-for-public-comment-indicative-sofr-data-240718), XLSX | 39,929 | `5366d238cb38dabb604f877da2bb27bea80243e0e8cab4f7383463ebee1763e8` |
| [Official SOFR native rate API, 2020-01-10 through 2024-06-28](https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate=2020-01-10&endDate=2024-06-28&type=rate), JSON | 236,983 | `184a02a0fb727d6c19eff07ae875201f285899c8d5db92a6cb76f9be7e2a13ba` |

The downloaded workbook has 1,116 indicative observations (2020-01-10 through 2024-06-28).
The final October statement separately planned to update the indicative series for July 1 through November 21,
2024. The linked capture still contains only the earlier span: the planned updated observations were not
verified and are not imputed. Its retrospective rates are never relabeled as the official historic fixings.
The API has 1,117 official labels for the same bounded span. One official-only label has a recorded footnote
ID 2 and missing percentile fields; the cause of the absent indicative row is not inferred.
Neither series is backfilled, and the official latest-capture vintage is not certified as originally issued.

The pinned workbook's rate cells explicitly use Excel's two-decimal display format. Raw OOXML numeric serialization
contains 107 otherwise harmless near-centesimal deviations (maximum 4×10⁻¹⁶ percentage points).
The strict workbook-specific reader checks its style and permits only ≤10⁻¹² percentage-point residuals to the
display precision; a genuinely finer quote such as 1.555% is refused. The existing NY Fed JSON admission remains
unchanged, expects exact annual integer basis points and does not perform this normalization.
Independent openpyxl and standard JSON readers matched all **2,233** admitted native date/rate pairs.

## Actual paired aggregate results

Difference = indicative minus official latest capture, annual bp; strictly common effective labels only.
The 1,116 matched labels contain **982 identical rates**, **102 lower indicative rates**, and **32 higher**.
Matched differences range from −3 to +3bp; median 0bp; exact mean signed −23/372bp (~−0.0618bp);
mean absolute difference 47/372bp (~0.1263bp). The observed differences are small but nonzero.
They reflect a comparison of published aggregate historical series under different methods/vintages,
not proven erroneous earlier quotes or separately identified causal effects of the two method changes.

| Period | Paired | Lower | Same | Higher |
|---|---:|---:|---:|---:|
| 2020 partial | 245 | 34 | 210 | 1 |
| 2021 | 249 | 12 | 237 | 0 |
| 2022 | 249 | 32 | 217 | 0 |
| 2023 | 249 | 21 | 208 | 20 |
| 2024 through June | 124 | 3 | 110 | 11 |

The official rate before the November transition always remains the actual official method's historical
reference, not the consultation counterfactual. The post-transition publication-date gating cannot establish
when any prior strategy possessed the data.

## Fictional DVP-specific accounting and verification

The independent synthetic fixture has 115 invented units, of which 15 are explicitly stipulated nonfiduciary
affiliate volume. Original threshold rule removes 25 units (5/23) from the fictional raw cohort. New rule excludes
15 affiliate units first, then removes precisely 20 of the remaining 100, including one third of each
of two tied-rate amounts (4 of 12 and 6 of 18). This shows why volume-based pro rata trimming cannot be
replaced by row counts, removal of every tied trade, or applying the trim before affiliate exclusions.
Only the DVP component is modeled; no three-market-segment SOFR, real rate or individual transaction is calculated.

- `src/quantai/research/sofr_methodology_vintage_review.py`: bounded common-label aggregate, explicit
  signed annual bp, methodology label separation, exact rational trim with tie accounting and unknown
  affiliation refusal in fictional cohorts. No edition substitution or as-issued claim.
- `scripts/audit_sofr_methodology_vintage.py`: exact-byte private admission, strict workbook schema and
  stored numeric display audit; reuses existing official SOFR parser. Prints only derived aggregates.
  Local repeat byte-identical SHA-256 `5442cf01151e337bcbc2453177fda8891c8058d2c7f2649dca332b192a85ad15`.
- 45 new tests + 19 prior NY Fed reference tests = **64 passing**, zero failures, errors or skips
  (JUnit `bd9a08ccebc023723631342477176981b31d85dd63ba547abca574daf28f2cd2`), full Ruff clean.
  First exact-Decimal workbook attempt rejected serialization noise; fixed only the explicit cell-display adapter,
  preserving rejection for genuine overprecision. Independent openpyxl comparison verified all admitted labels/rates.
  Full project regression is not claimed for this fresh environment.

Q052/Q101/Q103 remain partial. Actual funding agreements/account rates, transaction-level eligibility,
rights, two separate component effects, original publication and ingestion clocks, complete historical vintages,
and investable strategy inputs remain external. No original historical fixture, receipt or frozen campaign changed.
