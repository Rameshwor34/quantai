# Exact CI source policy drift review

This local read-only comparison addresses a different question from a
historical test handoff: **what declared CI controls changed** between two
independently pinned, committed source packages? It never runs a workflow
or deploys anything. The package verifier checks the entire archive against
the exact committed source bytes and modes. Preserve the independently
reviewed archive and inventory hashes; do not replace baseline hashes
automatically.

The restricted declaration parser admits only the known single
`.github/workflows/ci.yml` profile. It rejects duplicate keys, aliases,
anchors, explicit YAML tags, unexpected workflow files, unsupported step
fields (including conditional or continue-on-error steps), and oversized
input. It uses the existing declared PyYAML dependency with a scalar-string
representation (the YAML key `on` is not misinterpreted as a boolean).
Unknown future syntax needs explicit separate review.

The comparison records hashes of normalized top-level fields, job-level
configuration, ordered individual steps and action references. It checks
the exact existing deploy guard declaration, trigger, read-only global
permission declaration, deployment prerequisites, explicit production
environment and scoped OIDC write permission. These are syntactic checks,
**not proof of actual repository variable state, branch protection, deployed
credentials or workflow semantic safety**. Deployment remains unauthorized.
Action references are reported with full-hex-reference syntax indicators,
not authenticated action bytes. A mutable tag carries separate supply-chain
review risk, even with unchanged source declarations.

A narrow web-contract inventory compares tracked `extension-web.cjs` and
numbered `extension-web-v2.cjs` onward to direct literal Node commands in
the declared web-build step with its declared working directory. Missing
tracked files or commands are separately exposed; duplicate commands
refuse. Additional arbitrary shell control flow is **not** interpreted and a
literal command is not evidence that it ran. Four dependency-declaration
source identities are separately compared, without claiming installed
dependency versions. No raw run scripts or private evidence paths are
included in the receipt. The comparison does not infer ancestry or test
execution; the prior historical source handoff/ledger handles that question.

```powershell
python scripts/review_ci_source_policy_drift.py --repo . --old-revision <revision> --old-archive <path> --old-archive-sha256 <pin> --old-inventory-sha256 <pin> --new-revision <revision> --new-archive <path> --new-archive-sha256 <pin> --new-inventory-sha256 <pin> --write ci-drift.json
# Repeat with --verify ci-drift.json --receipt-sha256 <independent-pin> instead of --write.
```

A write uses native no-overwrite atomic persistence. The verification command
recomputes the exact receipt; no network, package install or hosted workflow
run is performed.

## Local historical package witness, 2026-12-26

From exact tested package revisions
`75a4464d008c2d00acaddba7b8e260f2c8f2e38f` (M2560) and
`cfef44906081f482399c09091abc7791266f6b2c` (M2600), two independent local
replays produced an identical 37,345-byte receipt:
`d7e55d21a0b37c7660e7d3173fedae422d15bf7a027c6a4dfeffc4bfaf131ed2`.
Exact verification recomputed it successfully.

- Workflow SHA-256 before `b740f5b20c2b939416339c2c7c93475183cbd0cc6f0ed381bfcb9b0ca71f4bdc`;
  after `4e9797731b6b1c2e7efd2a8a94533cfe633eb6166345879bb83385badf1d6d12`.
- Four jobs retained. Only `web-build` ordered step sequence changed;
  `extension-web-v70.cjs` was added both as tracked source and literal
  declaration. 69 → 70 matched contracts with zero tracked-without-literal
  or literal-without-tracked in either snapshot.
- Eight expected deployment/trigger/permissions declarations retained. No
  top-level field, job configuration, action declaration, or four dependency
  source declaration identities changed. Both snapshots have 17 action
  declarations, zero full-hex reference syntax matches.
- The comparison cannot establish that GitHub ran, skipped or approved any
  job; actual AWS deployment enablement is unknown. No action was taken,
  no paid service used, and no release or deployment is authorized.

This is a reproducible source policy review only. Review changed job or
step identities and separately validate real CI outcomes and permissions.
