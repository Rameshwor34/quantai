# Same-accession annual SEC tagged asset-turnover feature (offline research)

Q126 (fundamentals lag and reporting period): a first explicit issuer-level
fundamental feature with synchronized numerator/denominator accounting and
one eligible accession. This extends the earlier
[SEC accession admission](sec_fundamentals_admission_guide.md) concept-only
lane without changing its source or receipts. No new real SEC source was
retrieved. The prior access refusal and accurately identifying contact condition
remain; no retry, bypass, external contact, or credentials. Q018/Q111 historical
class-level share count/float and market-cap weights remain unresolved;
asset turnover is not market capitalization.

## Economic feature and chronology

For an expressly declared annual revenue duration (335–395 inclusive calendar
days), the denominator is the average of the two exact US-GAAP Assets
instant facts at the calendar day immediately before the revenue start and
the day at period end. The numerator is the exact annual
RevenueFromContractWithCustomerExcludingAssessedTax tag. No implied conversion
of other taxonomies, units, custom concepts, partial quarters or YTD. The
output is exact rational tagged revenue / average tagged assets (USD/USD).
Both Assets must be positive and the tagged revenue nonnegative.
Some issuers have different revenue tags or other business model conventions;
this is not necessarily consolidated total revenue for every issuer. A
positive ratio is accounting arithmetic, not a return, factor alpha,
security valuation, causal forecast, or investment instruction.

The input is three private JSON files with exact byte pins in a separate
manifest: official SEC submissions schema, Assets company-concept schema and
Revenue company-concept schema. The inherited parser uses canonical CIK,
units, native accession, filed date, acceptance UTC and form shape. This
lane additionally needs the explicit recent submissions reportDate array.
Only 10-K or 10-K/A matching the exact fiscal report end can be selected.
The conservative retrospective proxy from the earlier admission lane is
max(acceptance + 24 hours, midnight New York after official filed date);
both equality at cutoff and unsupported timing withhold. Capture-only also
requires all three declared source captures strictly prior to cutoff.
No proxy is asserted to be SEC first dissemination, and current aggregate
company-concept files do not prove old as-issued information.

Select the most recently accepted eligible accession for the same report
end, not the latest available individual fact. A later unassigned annual
form that might affect the report, a tied latest acceptance, missing
latest-amendment operand, conflicting filing date/form metadata, or fact
claim captured before acceptance withholds the feature. Do not fall back
to an older complete accession or silently mix numerator/beginning/end
assets across filings. Later annual reports may repeat comparative prior
facts; they are not the target report accession and do not rewrite a
reported historical feature here. Older submissions descriptors are
reported but not reconstructed. Unobserved amendments or provider
corrections may still change the real evidence; issuer-level feature
cannot be attributed to a share class without separately authorized
dated security mapping.

The private receipt commits to source pins, selected accession and each
operand (not raw USD values), and returns a ratio only under sufficient
conditional evidence. The ratio can itself be sensitive; no assumption
of rights or data authenticity. No downloader, machine-learning
training, market data, trading, or external publication exists in the CLI.

## Executed generated example

All values, issuer, submission dates, and accession claims in
[scripts/fixtures/sec_annual_asset_turnover](../scripts/fixtures/sec_annual_asset_turnover)
are invented. Run from a checkout with a fresh private output path:

    python -B scripts/audit_sec_annual_asset_turnover.py --source-dir scripts/fixtures/sec_annual_asset_turnover --expected-manifest-sha256 f986647eb236834a08ed611ccdc8ceb9cd62a3db29cf29c3409b089e33e75480 --out NEW_PRIVATE_RECEIPT.json

The fixture uses canonical LF bytes; preserve exact source files and manifest
pins across operating systems. Two final identical local 6,819-byte receipts
SHA-256 de505efd94fb8dc20e1d5c4d00f6ae26c8da7b121654a8deea71ef40fbefa12a.
Eight queries validated exactly:

| Query circumstance | Conditional tagged asset turnover |
|---|---:|
| Before initial acceptance proxy | Withheld |
| Original report: 240 / ((100+140)/2) | 2 |
| Latest known amendment lacks beginning assets | Withheld |
| Completed later amendment: 390 / ((100+160)/2) | 3 |
| Later annual report repeats altered prior comparative values | Prior report feature remains 3 |
| Later report's own fiscal duration: 540 / ((160+200)/2) | 3 |
| Capture-only before declared captures | Withheld |
| Capture-only after declared captures for first fiscal year | 3 |

Four additional direct local generated controls preserved the earlier queries
after deleting future comparative facts, withheld a conflicting fact form,
withheld a later unassigned annual amendment, and withheld a concept claim
captured earlier on the accession acceptance day. Repository-configured Ruff
passed. No package-wide test run and no new model training.

## Real work remains

The earlier SEC lane's official-source documentation and source rights
conditions remain controlling. To run a genuine cohort, acquire independently
authorized source exports that include actual accession/report dates and source
publication/observation vintages. Review source permissions and keep real
ratios private; establish issuer/security mapping and material amendments
before any real feature/target campaign. Use a frozen, never-viewed evaluation
period, retain missing ratio observations rather than imputing zero, and compare
incremental explanatory/forecast value against baseline with realistic costs.
A conditional feature calculation is neither corrected real-market evidence
nor commercial readiness.
