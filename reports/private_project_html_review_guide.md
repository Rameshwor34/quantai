# Local private HTML review (M1273–M1280)

Convert a completed [private validation project](private_validation_project_guide.md)
into a single self-contained HTML review that a prospective customer can inspect
locally. The default report is privacy-reduced: it displays workflow scope,
coverage counts, withholding status, verification mode, declared source-class
counts and all unresolved authorization boundaries. It omits financial metric
values, original file paths/names, private IDs, source digest strings, input
dates, symbols, currencies, and raw records. Aggregate counts can still be
sensitive, so review the report before any permitted sharing.

The HTML contains static semantic tables, headings and inline screen/print CSS.
There is no JavaScript, external link, external font/image/style asset, form,
analytics or network request. It opens directly as a local file and can be
printed using the browser's normal print command. No service or account is
needed to render it.

## 1. Default aggregate-only review

Preserve the completed private project's independently recorded SHA-256.
Do not modify or place reports within the exact native receipt directory.
Choose a fresh private HTML path outside that directory, and within the
checkout only under ignored `artifacts/`.

~~~powershell
$run = 'C:/private/project/result-1'
$runPin = 'REPLACE_WITH_INDEPENDENT_PROJECT_RUN_SHA256'
$out = 'C:/private/project/review-1.html'
python -I -S -B scripts/render_private_project_review.py create --directory $run --expected-project-run-sha256 $runPin --out $out
~~~

The report shows **Aggregate-only integrity review**. It verifies exact pinned
project manifest bytes, internal canonical digest, native receipt bytes and
bounded visible summary identities, including portfolio aggregate reconciliation.
The original native project receipt records that its supplied data was
recomputed when generated, but the review itself does not reread or authenticate
the original data. All original source rights, ownership, clocks, labels,
security, valuation and performance clearance remain unestablished.

## 2. Optional exact original-source recomputation

When permitted by the owner, supply both the original private manifest and its
independently recorded SHA-256. This explicitly opts into local access to those
original source files and recomputes the existing project. Do not pass these
flags if reviewing only aggregate receipts or if the original private records
are not available/authorized. The report changes its prominent mode to
**Original pinned sources recomputed**; this is exact local arithmetic and byte
recomposition, not independent truth, actual prices or model skill.

~~~powershell
$input = 'C:/private/project/project.json'
$inputPin = 'REPLACE_WITH_INDEPENDENT_ORIGINAL_MANIFEST_SHA256'
python -I -S -B scripts/render_private_project_review.py create --directory $run --expected-project-run-sha256 $runPin --original-manifest $input --expected-original-manifest-sha256 $inputPin --out 'C:/private/project/source-review.html'
~~~

## 3. Optional sensitive metric display

Only when intentionally choosing to inspect more sensitive data, add
`--include-metrics` to either create command. It adds selected native aggregate
return/drawdown values, descriptive Brier scores/gap and exact fixed-basket
marked NAV/concentration when defined. Incomplete portfolio NAV remains
withheld. Values are not pooled across workflow types. Currency codes and
user-defined names are still omitted. The prominently labeled sensitive
version must stay private unless the data owner has specifically reviewed it
for sharing. The default does not contain these values.

## 4. Reverify exact HTML bytes

Independently preserve the HTML SHA-256 printed by the create command outside
the result directory. Rerender with the same project pin and options and compare
exact bytes:

~~~powershell
$htmlPin = 'REPLACE_WITH_INDEPENDENT_HTML_SHA256'
python -I -S -B scripts/render_private_project_review.py verify --directory $run --expected-project-run-sha256 $runPin --html $out --expected-html-sha256 $htmlPin
~~~

If the report used the original source options or `--include-metrics`, include
those same flags on verification. A modified file, a re-sealed fraudulent
manifest, an unexpected extra native receipt file, or scope/count contradiction
fails verification. No overwrite is allowed. A digest copied from an untrusted
file is not independent authentication; preserve pins from a trusted review
workflow. On cross-machine source recomputation, a compatible runtime is
needed for exact floating native receipt bytes. No public publication or
external document upload occurs. The local parent/path and no-overwrite checks
are cooperating filesystem controls, not a hostile machine sandbox.

## Prospective design-partner review

Use the default report to assess descriptive evidence coverage, explain withheld
portfolio NAV or forecast support, review declared source classes, and identify
additional private source/rights checks. A paying pilot decision requires
consenting review participants, authorized data, independent task acceptance
criteria, observed usability/time baselines and a separate commercial/legal
review. None of those commercial/customer outcomes has been obtained by this
generated test.

Generated local verification: the three-kind project previously produced under
M1240 was used only as a synthetic witness. Default and source-recomputed
opt-in versions each reproduced exact bytes twice and independently verified.
An isolated offline local Chrome report inspection at 390px and 1200px had no
horizontal viewport overflow; heading/table captions were detected, print media
styles retained report content, and no remote request was observed. These
checks are software evidence, not certification of perfect accessibility,
customer adoption, data accuracy or browser behavior on all environments.
