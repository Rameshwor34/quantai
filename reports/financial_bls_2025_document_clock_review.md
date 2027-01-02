# Q103/Q104 — planned release date is not document availability

This actual public-source check extends the [2025 archived CPI gap study](financial_bls_2025_release_gap_surprise.md) and supports the [future CPI proxy scoring protocol](financial_cpi_dec2026_prospective_freeze.md). A release schedule is a prior announcement, not the actual publication or ingest clock. The audit requires explicit event, publication, ingest and revision clocks and protection against relabeling stale values as fresh. This study documents a concrete nine-day schedule/document mismatch; no asset return, actual strategy historical availability or economic claim.

## Source and cohort

Source U.S. Bureau of Labor Statistics, [archive index](https://www.bls.gov/bls/news-release/cpi.htm), [public-domain source terms](https://www.bls.gov/opub/copyright-information.htm). Review date 27 December 2026. The existing exact 2024 and 2025 archived CPI-U facts remain unchanged. The new [schedule transcription](../scripts/fixtures/bls_cpi_2025_preceding_schedule.public.json) fixes all 12 native 2025 reference-month labels and records only the scheduled release date/time from the immediately preceding native month's archived CPI document. Ten date announcements were verified in both the official archived PDF schedule footer and corresponding HTML, with direct linked source for every record. These are factual clock transcriptions, not source-page copies or authenticated original receipt bytes. No current revised schedule used to fill an absent historical plan.

- January through August previous-document announcements and actual documented embargoes agree exactly.
- The August 2025 release on September 11 [PDF scheduling footer](https://www.bls.gov/news.release/archives/cpi_09112025.pdf#page=4) and [HTML](https://www.bls.gov/news.release/archives/cpi_09112025.htm) scheduled September CPI for October 15, 2025 08:30 ET. The September release's actual document [PDF page 1](https://www.bls.gov/news.release/archives/cpi_10242025.pdf#page=1) and [HTML](https://www.bls.gov/news.release/archives/cpi_10242025.htm) show October 24, 2025 08:30 ET, nine days later. It also notes the lapse in appropriations. This is a documented schedule/document difference, not an independently measured original timestamp or provider error.
- The preceding September archive was reviewed for an October schedule but no specific announcement was found; October's release was officially not published. We retain planned clock unknown, rather than invent it from a generic calendar.
- November's immediate preceding October release was not published, so no preceding-document scheduled clock in this narrow lane. November's actual headline covers two months and remains not-one-month.
- The November release announcement of December matches the January 13, 2026 documented December embargo.

The method validates native month association, preceding source link identity, documented ET offsets including DST, and planned clock strictly after the preceding document embargo. Each actual document embargo is a separate UTC field. Explicit actual-original-publication, actual-ingestion and independently verified revision timestamps remain null. The current archive review date is recorded separately, never substituted for historical first availability.

## Observed documentary timing evidence

| Comparison | Native target labels |
|---|---:|
| Total fixed 2025 labels | 12 |
| Preceding-document planned clock known | 10 |
| Planned/actual document clock match | 9 |
| Later documented embargo | 1 |
| Earlier documented embargo | 0 |
| Missing preceding-document schedule | 2 |
| Officially not published | 1 |
| Two-month-only headline | 1 |

Independently reconcile each of the ten planned/document intervals in UTC. For September, planned 2025-10-15 12:30:00 UTC, document embargo 2025-10-24 12:30:00 UTC; difference **777,600 s = 9 days**. A concrete boundary probe at planned time plus one second would pass a calendar-only timing rule but fails the strict actual-document-embargo clock in retrospective evidence. This means a schedule-only readiness rule can leak a future documented release. For aligned clocks, documentary clock elapsed is only a necessary check; it never proves actual publication or the user's historical receipt. The test does not emit historical strategy features or infer original access even after the actual embargo. October/November remain explicit unknown schedule/unavailable monthly evidence rather than calendar or value fills.

New transcription SHA-256 `ad5aed104f058d5cf5ca10b4906d21d3fe1948507fe05e01ce08cd12df75cb4a`; unchanged 2024 and 2025 headline pins `43f846d0e34a50b889c46bc222e12b4ea131cb5d5c857f678b24716c310f7775` and `0dd0883d126854896e550e5fe89b16fbe9655970080beda2f519a00d16149b1c`. Actual CLI twice byte-identical, output file SHA-256 `444a2b93345171c546248791adccaddaa85b704989dd89876abc1e459e64e52e`, canonical body `61cec695dd8ffde18392f1ab02d4655bb846004f1f992e7964ddde0488533dd0`. All ten elapsed intervals independently recomputed. No raw documents, private sources or original pages published; attributed clock facts only.

## Local replay

```text
python -I -B scripts/audit_bls_document_clock_review.py --archive-2024 scripts/fixtures/bls_cpi_u_release_2024.public.json --archive-2025 scripts/fixtures/bls_cpi_u_release_2025.public.json --schedule-2025 scripts/fixtures/bls_cpi_2025_preceding_schedule.public.json
```

Exact pin verification and fail-closed missing/mismatched calendar/previous-document source checks. B45's actual future outcome check similarly requires the official target document and recorded observation, not blind schedule-based admission. Q103/Q104 remain partial: actual original provider publication/ingestion and revision timestamps, original document version, authenticated historical first availability and independent prospective source evidence are unresolved.

Verification at B45 base 7c3c55d2dfd61306ce82eaf1f94d03d46ab5646e: seven focused cases, 51 total passing including existing BLS source, release-gap and prospective plan tests; Ruff clean, one existing AnyIO pytest deprecation warning. No full hosted CI triggered.
