# B95 — Q056/Q101/Q103: actual SEC accession-rendered earnings and correction chronology

The original PDF Q056 (page 13) requires filing acceptance and accession-level XBRL
rather than fiscal reporting dates alone. B80 reviewed issuer-hosted release displays;
this addendum reads **actual separate SEC filing index pages and accession-rendered
XBRL statement pages** plus the actual earlier correction exhibit. The underlying
native XML instance and company-concept API are not accessible in this review; no
retry/bypass or raw context-level admission, rights, or historical receipt claim.

## Actual selected SEC documents

All for Macy's SEC CIK 0000794367. Native EDGAR acceptance labels are as displayed,
not authenticated recipient availability or timestamps of the actual earnings releases.

| Source | Period of report | EDGAR filing date | Accepted label |
|---|---|---|---|
| [Original Q3 2023 10-Q index](https://www.sec.gov/Archives/edgar/data/794367/000162828023040057/0001628280-23-040057-index.htm) / [rendered R2](https://www.sec.gov/Archives/edgar/data/794367/000162828023040057/R2.htm) | 2023-10-28 | 2023-11-28 | 2023-11-27 17:33:37 |
| [Original FY2023 10-K index](https://www.sec.gov/Archives/edgar/data/794367/000162828024012734/0001628280-24-012734-index.htm) / [rendered R3](https://www.sec.gov/Archives/edgar/data/794367/000162828024012734/R3.htm) | 2024-02-03 | 2024-03-22 | 2024-03-22 16:13:42 |
| [8-K index 0001628280-24-050691](https://www.sec.gov/Archives/edgar/data/794367/000162828024050691/0001628280-24-050691-index.html) / [EX-99.2 corrections](https://www.sec.gov/Archives/edgar/data/794367/000162828024050691/revisedconsolidatedfinanci.htm) | 2024-12-11 | 2024-12-11 | 2024-12-11 06:58:21 |
| [Q3 2024 10-Q index](https://www.sec.gov/Archives/edgar/data/794367/000162828024051058/0001628280-24-051058-index.html) / [rendered R2](https://www.sec.gov/Archives/edgar/data/794367/000162828024051058/R2.htm) | 2024-11-02 | 2024-12-12 | 2024-12-12 16:41:09 |
| [FY2024 10-K index](https://www.sec.gov/Archives/edgar/data/794367/000162828025014315/0001628280-25-014315-index.htm) / [rendered R3](https://www.sec.gov/Archives/edgar/data/794367/000162828025014315/R3.htm) | 2025-02-01 | 2025-03-21 | 2025-03-21 16:05:35 |

Separate [March 6, 2025 issuer Q4/FY2024 release](https://www.macysinc.com/newsroom/news/news-details/2025/Macys-Inc.-Reports-Fourth-Quarter-and-Fiscal-Year-2024-Results/default.aspx)
is a public document label, not assigned an SEC accession in this review.

The original FY2023 filing's own fiscal-period note identifies 53 weeks, FY2021/22
52 weeks; the two quarterly filings explicitly identify 13 and 39 weeks, although
the SEC rendering labels these generically as 3, 9 or 12 months. Preserve explicit fiscal
spans rather than equating months, weeks and calendar-year durations. Annual rendered
concept details identify ProfitLoss and quarterly details NetIncomeLoss (separate
consolidated and parent income definitions); the displayed diluted EPS has its own
per-share concept. We use only same displayed concept and duration comparisons or
explicit **display-only** comparisons to non-tagged exhibits. No conflation of concepts
or claim of verified raw XBRL context fields. Published document dates are earlier
than our retrospective record date, not proof of past reception.

8-K EX-99.2 was actually filed in the reviewed corpus on December 11, 2024, earlier
than the March 2025 full subsequent annual filing. It gives adjusted historical
statement displays for fiscal 2021–23 and four 2023 quarters. The [8-K narrative](https://www.sec.gov/Archives/edgar/data/794367/000162828024050691/n-20241211.htm)
describes prior-period financial revisions as immaterial errors and separately says
management's and auditor's prior internal-control reports should no longer be relied
upon. Do not conflate internal-control non-reliance with a conclusion that the financial
statements themselves were withdrawn. The previously reviewed issuer archive states
that original forms and releases were not amended; no formal amendment among these
selected filings, not proof of an exhaustive amendment history.

## Actual numerical review and source conflicts

7 fiscal period displays in the 8-K exhibit, 14 net-income/EPS as-reported/adjustment/
as-corrected triples examined with exact displayed decimal arithmetic. Annual net
income corrections in USD millions: FY2021 −11, FY2022 −31, FY2023 −60, consistent
with the selected original annual rendered values, and the latter two with the later
annual rendered comparatives. Original Q3 and 39-week USD million income displays
43 and 175 become 41 and 173 in the December 12 quarterly renderer; Q3 diluted EPS
stays 0.15 while YTD changes 0.63→0.62. The December 11 exhibit already displays the
Q3 revision. No claim that these are the earliest possible market releases.

A particularly important new discrepancy: EX-99.2 explicitly labels the last quarter
ending February 3, 2024 **13 weeks** although the issuer's 2025 comparative release
labels it **14 weeks**, and December exhibit diluted loss/share is −0.46 vs later
14-week display −0.47. Both net-loss displays are −128 million. Do not correct the
older label, select the preferred EPS or treat them as same-period tagged facts.
Four quarter labels in the correction exhibit total 52 weeks while the annual
label is 53. The four displayed net revisions sum to −60 and both old and new
annual-minus-quarter income residuals are zero, yet the exact fiscal coverage
bridge **is withheld**. Arithmetic agreement is not period identity.

Current selected documentary facts pinned locally (22 standalone display facts,
14 correction rows and 34 explicit comparisons, 15,168 bytes SHA-256
`c4512ac3942dc8196fe9ab407ed0b3b7d448f83874676dd319daf001ccc3d104`).
32 admitted display arithmetic comparisons: eight same rendered concept and period,
24 display-only, two withheld for the 13/14-week mismatch. All 14 correction triples,
32 admitted differences and three bridge residuals independently recomputed exactly.
One source filing/acceptance date-label difference. No historical fact replaced from
a later document. Actual private diagnostic stdout SHA-256
`51488e1ae54eaaa14b243adac4421b8c1655abf4cf244aadfe781fd7b0c23b22`.
Raw source tables and private transcriptions are not committed.

## New accession-display preflight

`sec_statement_revision_preflight` binds issuer, exact accession and form, source
surface, distinct dates and explicit recorded time to each rendered display.
A periodic 10-Q/K/A and an 8-K correction exhibit cannot share source surfaces
or be relabeled as one another. Correction rows require exact old + adjustment = new;
rendered-concept names and explicit display units/spans are validated; reject ambiguous
duplicate facts and later/unrecorded evidence. Compare only matching explicit
period, metric and units; distinct rendered concepts fail closed; display-only
comparison never acquires a native tag. The four-quarter bridge tests exact disjoint
contiguous spans before reporting completeness, preserving residual diagnostics even
where coverage is withheld. It does not feed the production model, rewrite original
filings, admit actual historical availability or substitute a whole source cohort.

```sh
python scripts/audit_sec_statement_revision_preflight.py --input <local-doc-facts> --expected-input-sha256 <sha256>
```

**63/63 distinct local focused tests passed** (25 new, 38 existing B80).
Zero failures, errors, skips; elapsed 1.656s. JUnit SHA-256
`de270ccba031f65d8ec84ad3384ee06907398ac05204bb7285bdde4d484263be`.
Full Ruff clean. Q056/Q101/Q103 stay partial pending authentic native accession facts
and reception/source rights, comprehensive revision handling and causal feature
integration. No historical public data changes.
