# B64 — Actual GE/Wabtec stock-distribution classification and revised terms

Q011/Q013/Q101/Q103/Q199. B63 demonstrated relative-value basis
redistribution for three issuer-described spin-offs. That is not a
universal rule for stock distributions. The GE Transportation/Wabtec
transaction demonstrates a materially different issuer-stated
classification and a revision from the initial merger announcement.
This is illustrative arithmetic, not personal tax/legal advice,
broker settlement, a data feed, or actual portfolio performance.

## Dated documentary evidence

- [Wabtec original joint announcement, May 21 2018](https://www.wabteccorp.com/newsroom/press-releases/wabtec-and-ge-transportation-to-merge-creating-global-leader-rail-equipment-services-and-software):
  expected tax-free structure, expected fully diluted ownership split
  prior Wabtec holders 49.9%, GE shareholders 40.2%, corporate GE 9.9%.
  These were proposed terms, not completed facts.
- [Wabtec joint revised announcement, Jan 25 2019](https://ir.wabteccorp.com/news-releases/news-release-details/wabtec-and-ge-modify-terms-transaction-expect-close-end-february):
  proposed structure now characterized as taxable stock dividend for
  US federal income tax, planned fully diluted split 50.8% / 24.3% /
  24.9%, fewer shares than original proposal. This document has
  stated release date/time but no historical independently observed
  receipt. Do not use the superseded May tax characterization or
  original shareholder ownership percentage after the change.
- [GE February 25 2019 completed transaction](https://www.ge.com/news/press-releases/ge-announces-completion-ge-transportation-and-wabtec-merger)
  and [Wabtec separate completion notice](https://www.wabteccorp.com/newsroom/press-releases/wabtec-completes-successful-merger-with-ge-transportation):
  GE transferred/spun out Transportation, then SpinCo merged into
  a Wabtec subsidiary. Participating GE shareholders received
  0.005371 WAB common shares per GE share; GE company separately
  received corporate cash of approximately $2.9bn and corporate
  WAB common/preferred stakes. Corporate cash is **not** allocated
  to each GE shareholder as cash dividend. Closing ownership splits
  remained about 50.8% / 24.3% / 24.9%, total 100% at disclosed
  precision, a denominator distinct from per-parent-share ratio.
- [GE shareholder services, Wabtec section](https://www.ge.com/investor-relations/shareholder-services)
  and [Wabtec FAQ](https://ir.wabteccorp.com/investor-faqs):
  both independently state Feb 25 2019 closing reference $78.06
  per WAB share and the issuer-stated new WAB basis. GE described
  its historical GE parent-share basis as unchanged, cash-in-lieu
  instead of fractional shares, and no Form 8937 for this event
  because old-share basis is unchanged. The GE FAQ distinguishes
  record date Feb 14 from holding through Feb 25 close for
  eligibility. The documented close/reference is per **WAB** share,
  not per old GE share; it is not a broker sale price for fractions
  or an opening GE price.

Reviewed as later public issuer documentary facts Dec 28 2026 UTC.
No historical receipt time, independently licensed market data,
account, or Form 1099 record obtained. No raw issuer text or feed
copied into repository and no automatic source download. No Nasdaq/OCC
or SEC direct-access workaround. Final basis classification is
retrospective issuer guidance, not certification for particular
jurisdictions, taxpayer statuses or holdings. This is not proved to
be an event in the private eleven contradictory vendor observations.

## Reconcile the actual ratio and classification without market inference

Given explicitly hypothetical eligible whole GE units n, the new
WAB entitlement is exact n × 0.005371. The issuer-reported $78.06
WAB basis/reference per share times this ratio gives **$0.41926026
per old GE share**, not $78.06 per old share. The issuer described
the stock distribution as an income measure, with new WAB basis
from the inclusion and no reduction in historic GE basis. Model
therefore requires explicit issuer-declared income/new-basis
classification and separately stated new per-child basis. It never
treats a positive price or child entitlement as proof of tax
classification. Unknown classification withholds both allocated
basis values; relative-value reallocation is a distinct B63
model. Current tax rates, actual taxable income, liability and
broker cash/stock settlement remain null.

Use illustrative old basis $10 per old GE share (not a market
price or real investor basis). Exact quantities and notional basis
are independently recomputed with Decimal against the Fraction
model, 15 checks. No rounding of fractional share quantity into
settlement or treating the child reference price as cash.

| Hypothetical GE units | WAB total entitlement | Whole WAB | Pending fraction | New stated WAB basis | Combined stated basis |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.005371 | 0 | 0.005371 | $0.41926026 | $10.41926026 |
| 100 | 0.537100 | 0 | 0.537100 | $41.926026 | $1,041.926026 |
| 186 | 0.999006 | 0 | 0.999006 | $77.98240836 | $1,937.98240836 |
| 187 | 1.004377 | 1 | 0.004377 | $78.40166862 | $1,948.40166862 |
| 1,000 | 5.371000 | 5 | 0.371000 | $419.260260 | $10,419.260260 |

The issuer's approximate one WAB per 186 GE is directionally correct
but 186 exact units do **not** produce one whole WAB under the
stated ratio; 187 is the first whole-unit crossing in this arithmetic.
Actual distributed quantity/rounding/cash remain account-dependent.
At 1,000 units, a wrongful B63-style total-basis conservation assumption
would understate total illustrative basis by $419.26026. Absent a
comparable GE market mark, not even the hypothetical split of the
old basis can be calculated correctly; no such mark is invented.
Child whole-basis and pending fractional basis are distinct,
and pending cash-in-lieu stays unknown.

No actual historical economic return can be computed from the
documentary WAB mark alone; both parent endpoints and source lineage
are missing. No historical backtest, holdings, tax or cash restatement.

## Reproduction

```bash
python -I -B scripts/audit_wabtec_stock_distribution.py
python -m pytest -q tests/test_stock_distribution_basis_review.py tests/test_spinoff_allocation_review.py tests/test_election_merger_review.py tests/test_financial_missing_held_bounds.py tests/test_paper_action_entitlement.py
ruff check .
```

Manual sources and deterministic arithmetic, two identical output
runs SHA-256 `41675c90a88a1d48728b435d2b12a8010209506eee4a548c11cb5f4057b54297`.
71 focused tests passed (15 new), full Ruff passed. Existing B63
relative-value examples and B62 election/missing-held gates pass
unchanged. No full hosted CI or laptop verification.
