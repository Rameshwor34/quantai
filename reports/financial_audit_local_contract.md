# Financial audit local contract, compatibility and operator boundaries

This applies only to the new offline financial audit lane. It is
not a promise about the public demo API, all generated local trial
schemas, customer isolation or a deployed service. The existing
[generated API compatibility review](generated_api_schema_compatibility.md)
and [portable trial support guide](return_trial_support_guide.md)
remain separate workflows.

## Version and reproducibility policy

| Record | Version identifier | Compatibility boundary |
| --- | --- | --- |
| Main input | financial-audit-input-v1 | Closed required/optional keys; reject unknown or incomplete groups |
| Source declarations | quantai-finance-source-contract-v1 | Required for locally authorized research; exact operand role and row receipt digests |
| Main numerical output | financial-audit-report-v1 | JSON is the full record; read validated optional sections when present |
| Execution profiles | financial-audit-v1 / financial-audit-cash-funded-v1 | Distinct cost and cash semantics; do not reinterpret one as the other |
| Dated external-flow input | quantai-dated-nav-v1 | Separate cashflow-adjusted NAV/TWR/XIRR lane; not supplied to portfolio-return replay |
| Missing-held bounds input | financial-missing-held-v1 | Conditional single-period partial identification; no realized replay |

The original v1 input without the optional fields remains accepted
with original base-currency total-return semantics. To opt into a new
feature, supply its complete group and source-as-known declarations
when required: FX conversion plus both boundary matrices; cash-funded
execution policy plus causal liquidity/eligibility inputs; cash accrual
policy plus annual basis-point quotes. Missing fields do not trigger
automatic benchmark reconstruction, hidden financing or implied hedge
payoffs. Local declared source receipts are not proof of authorization.

Machine-readable output defaults to JSON. Markdown is presentation,
not a new input schema; its canonical JSON digest binds the underlying
numerical record. Do not parse Markdown for automated decisions.
Consumers that intentionally support additive optional response
sections should ignore unknown fields while retaining the original
record. A closed or exact-pin consumer must explicitly review additions;
no automatic migration or promotion. Unsupported version identifiers,
input shape, units or missingness policy fail closed.

Within v1, adding an explicitly opt-in feature may add response fields
or new role digests while leaving old input semantics intact. A change
to required fields, units, chronology, metric sign/denominator,
default portfolio behavior or existing row digest semantics is
breaking: use a new version identifier, document the field/semantic
mapping and run old/new fixture comparisons. Retain legacy readers or
explicitly state unsupported versions. Never migrate an old result by
changing its schema label, recomputing a favorable metric, or rewriting
its immutable receipt. No migration is needed from a minimal v1 input
to the current parser; enabling new optional operands is an explicit
new input requiring its own receipt. This is local design guidance,
not a production version-support SLA.

For exact reproducibility, retain the reviewed Git commit/tree,
input canonical digest, numerical report canonical digest, decoding
and dependency/environment versions, and privately sourced byte
commitments as allowed by source rights. Do not claim identical
numerical output solely because schema IDs match. Package metadata
and a hash are not a license, independent financial validation,
or trustworthy publisher authentication.

## Local support and privacy boundaries

Use the existing [fictional example](../scripts/fixtures/financial_audit_synthetic.json)
to verify the CLI before introducing authorized data. The workflow
reads the explicitly selected local input and prints a validated
JSON or Markdown result; it does not upload, create an account,
make trades or automatically persist a report. A failure produces
no valid report. Redirect output only to an approved private path,
and mark a failed/partial output unusable. If an input pin or
expected schema fails, preserve the originally supplied data separately
and investigate rather than replace the pin or fill an unknown.
If dependency versions differ, reproduce in an isolated reviewed
runtime; report disagreement rather than adjust a historical result.

Local processing does not establish encryption, deletion, tenant
isolation, backup governance, insider protection or secure storage.
Before admitting any actual customer's data, agree in writing on
permitted use and output, storage/access control, encryption at rest
and in transit where applicable, retention deadline and deletion
of approved copies/backups, and incident/exception owner. Retain
raw inputs only where expressly allowed and keep all real reports
private absent explicit release approval. No credentials are needed
for this lane, and no automated external publication is provided.
An actual customer workflow and support review require separate
authorization and are not evidenced by these docs or synthetic tests.

## Architecture inventory correction

The checked-in apps/web/package.json dependency and package-lock.json
resolve Next.js 15.5.29 at this revision, rather than Next.js 14.
README now reflects the actual manifest and lock. This is a version
inventory correction, not an upgrade, dependency advisory review,
or production deployment.

Ten focused compatibility/report/source tests passed, including
minimal v1 acceptance, unknown schema rejection, numerical/Markdown
digest matching, and the actual manifest/lock/README version inventory.
