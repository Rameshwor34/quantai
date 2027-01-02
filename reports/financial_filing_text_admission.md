# Financial audit B34 — accession-bound filing text and fixed lexical diagnostic

Q135 suggests using public filings and publication clocks, not unlicensed
news scraping. Actual previously blocked SEC acquisition remains blocked:
no new SEC request, no invented contact identity, no public-filing text
capture, independently approved accession or market outcome was obtained.
This is a **local preparatory intake contract** for a separately approved
private filing and a fully invented generated development example.
It advances the software portion, not actual issuer/text rights or
market sentiment forecasting. No web scraper, external model, real
trades, economic-utility or profitability claim.

## Explicit issuer, accession, document and rights gate

The CLI requires a new or previously retained local manifest with an
independently known SHA-256. One canonical 10-digit CIK. For each
distinct accession, supply independently pinned byte counts, SHA-256
and capture timestamps of its metadata snapshot and primary document.
The existing native [SEC submissions metadata reader](sec_fundamentals_admission_guide.md)
validates canonical CIK/accession, recent parallel filing dates,
accepted UTC timestamp, form and receipt capture. Join the same accession
to the explicit recent primaryDocument array, not by a ticker or
assuming accession prefix equals CIK. Require the precise declared
EDGAR Archives URI (issuer CIK, accession without dashes, exact
primary-document filename), single safe local file names, exact pin
checks, bounded local bytes and no symbolic/reparse input paths.
No access to the URI is made. The declaration and bytes do not prove
actual official provenance. Older nonjoined submissions are not
fabricated. Different amendments are distinct accessions; a tie in
latest acceptance on matched section with distinct accessions
withholds the selection.

A caller must supply `caller_authorized_private_unverified_text`,
`caller_declared_private_research_only` and a separate approval reference
for a real-input workflow. This records a caller declaration: the
code cannot authenticate source permission, actual redistribution
rights, origin or legal approval. A real input can produce **private
feature receipts only**, never invoke the generated return evaluation.
The source document itself is not distributed; even derived feature
values are intended to stay private. The generated fixture has invented
issuer, accessions, metadata and passages only, is explicitly
`generated_fixture`, and does not retrieve the syntactically canonical
URI. No source-file contents or text are emitted in feature reports.

## Text projection and fixed lexical count

Support bounded UTF-8 plain text or HTML textual projection using
Python's HTML parser without executing document code. Exclude script,
style, template and noscript blocks; normalize whitespace. Verify
an exact output projection SHA. This is not a rendered DOM/accessibility
projection and does not infer CSS-hidden text, OCR tables or semantic
structure. The caller supplies explicit character offsets for a
declared complete section and following heading; verify whole-heading
boundaries and form-to-section identity: Item 1A in 10-K/10-K/A,
Item 2.02 in 8-K/8-K/A. The source bytes, projected text and exact
section offsets are bound, but completeness and table-of-contents
disambiguation remain caller-attested rather than independently
established. Unidentified/malformed/unknown section fails closed.

A deliberately small frozen English polarity vocabulary:

- Positive: growth, improvement, recovery, resilient, strength.
- Negative: risk, loss, impairment, uncertainty, default, decline, adverse.
- Negation: no, not, never, without in the preceding three word
  tokens of the same punctuation-delimited clause flips a matched
  term once. No stemming, implicit synonyms, double-negation
  interpretation, narrative context, sarcasm, legal disclaimer
  recognition or language-model sentiment.

Count matched positive and negative terms after that fixed rule,
exclude section heading, and use `100*(positive-negative)/token_count`
as an exact rational per-100-supported-word diagnostic. A test
checks positive/negative terms and negation, script/style exclusion
and unsupported source bytes. A raw vocabulary count is not
economic meaning or validated human sentiment.

## Strict availability and fixed generated evaluation

The feature's earliest eligible boundary is max of accepted UTC+24h,
next calendar-day midnight after the official filing date in New
York converted to UTC, pinned native-metadata and primary-document
capture timestamps. This is a conservative availability model, not
certification of actual dissemination or first issue. Require that
boundary **strictly precede** the query and filing acceptance be
at most 120 calendar days old. Later information never rewrites an
earlier query. Latest eligible acceptance within the specified
section is selected; conflicting latest accessions or no support
withhold. Explicitly tied boundary or stale record is refused.
A current historical snapshot cannot be backdated to generate an
as-issued backtest.

A separate generated-only, single-section fixture has 14 invented
Item 2.02 documents and distinct local metadata captures:
one initial lag-seed issue, eight pre-freeze fitting observations,
five later fixed evaluation observations. Every baseline term has a
prior-observed clock and every fictional return target explicitly
ends and is observed before the relevant fit/report cut, with
non-overlapping issue/target intervals. Model features are fixed
numeric baseline (bp/100), current lexical count/10 and lagged
admitted previous-issue lexical count/10. No imputing missing
current or lag support; fixed full modeled cohort is withheld.
No actual data or market configuration is calibrated.

Fit an intercept and optional slopes by exact rational ridge
with unpenalized intercept and fixed `0.1 * sum(slopes²)`
added to mean squared bp loss. Exact normal equations are checked
independently; fit before freeze and preserve all four models,
never reselect on the five later labels. Prior-mean, numeric-only,
numeric-plus-current-text, numeric-plus-lagged-text placebo
have identical later supports. The lagged comparison is an older
causally observed feature, not an unavailable future value.
Report each later outcome/prediction and exact MSE/MAE in bp units.

| Fixed generated comparator | Later MSE (bp²) | Later MAE (bp) |
|---|---:|---:|
| Prior mean | 2966.250 | 47.500 |
| Numeric only | 3400.265 | 53.175 |
| Numeric + current text | 4675.907 | 53.034 |
| Numeric + prior-issue text placebo | 3358.750 | 54.483 |

**Negative/mixed result retained:** current-text augmentation has
larger mean squared error than numeric-only and lagged-text,
despite a slightly smaller MAE than numeric-only. Prior mean has
the lowest MSE/MAE on these deliberately fictional labels. This is
an algorithmic development witness, not evidence of predictive or
economic utility in real markets. Actual economic utility is
explicitly not evaluated because no admitted market outcomes,
cost/execution basis or genuine prospective study are available.

## Reproduction and unresolved gates

Create a new directory; never overwrite a source directory:

```sh
PYTHONPATH=src python scripts/audit_filing_text_admission.py --source-dir NEW_GENERATED_DIRECTORY --make-generated-fixture
PYTHONPATH=src python scripts/audit_filing_text_admission.py --source-dir NEW_GENERATED_DIRECTORY --expected-manifest-sha256 ea3a68560a07688d2b8cd57994dfd49776f0990d8da880db9a267216cd6a4428
```

The generated manifest SHA is
`ea3a68560a07688d2b8cd57994dfd49776f0990d8da880db9a267216cd6a4428`.
Two independently generated local directories and repeat receipt
canonical SHA `958e8d7c02d8c004ff1c791a329b2c5edb9b9b9965d624ab2ea34792b9cbc438`;
CLI JSON byte SHA `ae2bad1e4e21164c7083d4c43aacd369797bb8781655798edf7bb8bafd5c8d74`.
Local generated docs are created only in the explicitly new output
directory; no actual filing text or source bytes committed.
61 focused/regression tests passed (27 new, 34 existing SEC admission),
including source pin, issuer/primary/section mismatch, late/age/tie,
private-mode exclusion of generated outcome study, strict fit
clock and later-label and later-document invariance, independent one-predictor ridge
witness, repeat CLI and no-overwrite. Scoped Ruff passed.

Q135 is **partial evidence gate**, not fulfilled real filing intake.
Still requires the separately approved accurate SEC accession and
text-use rights, genuine retained primary/metadata source and
independently verified section completeness, historical authentic
publication/availability, properly preregistered development and
prospective outcomes, comparative incremental economic benefit
with actual data rights and execution/cost assumptions. No SEC
403 retry/bypass, unauthorized contact, real filing retrieval,
new deployment or historical holdout opened.
