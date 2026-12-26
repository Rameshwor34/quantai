# Exact source package and reported test-chain handoff (M2633–2640)

A full-ci aggregate test receipt can be mistakenly attached to a newer docs-only commit or to a separately rebuilt package that falsely repeats its revision string. Existing tests, selection reconciliation, skip policy and source-package verification each address part of the chain. This offline handoff verifies them together against the **exact tested committed Git tree**, without authorizing release, exposing raw JUnit identities or claiming the package itself was tested by that prior run.

## Eight acceptance gates

| Milestone | Capability |
|---|---|
| M2633 | Explicit tested full Git revision, independent source ZIP and inventory pins; validate canonical public-source ZIP envelope. |
| M2634 | Compare ZIP contents and modes to every exact local committed blob at that specific revision, not just self-declared package revision, lock or public snapshot. |
| M2635 | Verify selected current test-validation, selection and skip-policy checker source bytes against tested revision after explicit CRLF-to-LF normalization only; withhold when historical checker differs. |
| M2636 | Independently pin all seven prior JUnit, collection and aggregate receipt roles; rederive full-ci validation from exact XML and committed lock/public artifact bytes. |
| M2637 | Rederive selection reconciliation from original pinned unit/leakage collection JSON and JUnit identities; compare exact receipt content, not only counts. |
| M2638 | Rederive existing declared-platform skip admission, retain admitted skips separately from passed outcomes, zero mandatory leakage skips, exact policy and original receipt pins. |
| M2639 | Deterministic aggregate-only receipt with full-release requirement, scoped remaining checks, no-overwrite and separately pinned exact local replay. |
| M2640 | Actual historical full local test evidence (5,341 prior reported tests) and freshly built exact source package linked twice, independent actual CLI verification, generated hostile archive/receipt/revision controls. |

## Inputs and scope

The evidence directory has exactly defined role filenames: unit.xml, leakage.xml, unit-selection.json, leakage-selection.json, validation.json, selection-reconciliation.json and skip-policy.json. Each requires a separately recorded exact SHA-256 pin; no inferred trust in an input solely because its digest appears in another receipt. Exact test and selection identities are read locally to recompute existing evidence gates, never emitted into the handoff; paths, XML text, errors, raw names and traces remain out of the aggregate. Input pins and aggregate counts can still identify an evidence set, so share deliberately.

The source archive is compared to the local tested revision's committed Git blobs and executable mode inventory. Source file bytes are exact; selected imported checker .py source comparison alone normalizes CRLF to LF as documented and is not an entire dependency closure or proof of runtime code integrity. The validation receipt's full-ci profile is rederived using exact pinned source lock/public artifacts and XML, and the existing reconciliation/allowlist skip policy independently rederived. Ordinary input changes during multiple local reads are checked; no hostile concurrent filesystem guarantee or authenticated Git publisher claim.

The supplied runner platform is a prior declaration, not independently attested OS identity. A skip is never a pass. The validation reports unit and mandatory leakage outcome data; its declared complete profile and matching JUnit/collection evidence do not cryptographically authenticate execution or prove test collection completeness independent of the prior runner. The package's exact source revision does not establish that the ZIP was executed by that run. The handoff deliberately leaves separate package execution, web build/full hosted workflow, runtime/dependency review, licensing and release authority as unresolved. Full release validation is always required, even after a successful handoff. No automatic baseline refresh, commercial release, external contact, installation or publication.

## Local CLI

From the source checkout, use a previously tested exact commit and a freshly built source archive at that commit. Supply independent pins for all inputs.

```powershell
python scripts/review_release_test_handoff.py --repo <local-repo> --revision <exact-tested-revision> --archive <tested-source-zip> --archive-sha256 <archive-pin> --inventory-sha256 <inventory-pin> --evidence-dir <prior-full-ci-artifacts> --platform <declared-platform> --unit-xml-sha256 <pin> --leakage-xml-sha256 <pin> --unit-selection-sha256 <pin> --leakage-selection-sha256 <pin> --validation-sha256 <pin> --reconciliation-sha256 <pin> --skip-policy-sha256 <pin> --write-review <fresh-review.json>
```

Use --verify-review and --review-sha256 instead of --write-review for independent exact replay. Refusal returns nonzero. A successful receipt has status exact_source_and_reported_test_chain_bound_review_required, not release approval. If the source revision or checker/policy changes, reproduce the historical checker/artifacts from its tested revision or explicitly review fresh evidence, rather than silently promoting a different revision.

## Actual historical M2560 replay

The exact prior local validated test revision was 75a4464d008c2d00acaddba7b8e260f2c8f2e38f, **not** its later docs-only published successor e953b349… or current HEAD. A fresh deterministic source package was built from exact local Git objects for the tested revision:

- ZIP SHA-256 ef9fb0c5b6e4bb4b13ff3e5e0978f6f92ea98690f008f11cd8904ea1c2787458.
- Source inventory ee51e8d60a3e2f8822890228d00ebd8e80570c9f7b86f3cf19dc7570f4bcd099, 2,102 source files, 23,213,319 logical source bytes; ZIP 23,857,942 bytes. No standalone license file present; no commercial clearance.
- Lock SHA 98dea7803a5c0d4ae7a319c0e5f326636d6a6e0555476557cf7dd7de6a3b9065 and exact 323 public artifacts snapshot ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418 both match original validation.
- Unit XML e4693a1e5566bccbbd087d8ef7cf6ae489f8d6fe3080707182310281c5f930ee.
- Leakage XML e1ba423c49091da8caa0c89d46d8e7497c2f30e5ac79f8e00f8fa1d8bf409691.
- Unit selection 3602b7636917cbf41f2544539907ed3964da118e61d0e618c0955544bf9e95f2.
- Leakage selection fdada2bf5377152cd33d50ede2eb0ed3397d4681d67c6d6993daa7a5ca0e0d87.
- Validation bd5be22714d0f25193efde3c7a6d3398baa85be097a0ebe8d5c278a6c40feb7f.
- Selection reconciliation 818916c56f176662789b82772eff5bb67ccd3f0759ee93af531df42335e7620c.
- Skip policy bb824afebfea538b8672007a79c4dbe002ff8cb50a6b3dd8ab11ff7fab3010b2.

Actual prior local reported unit tests 5,315: 5,313 passed, two explicitly admitted win32 symlink-privilege skips, zero failures/errors. Mandatory leakage 26/26 passed, zero skipped. Combined 5,341 reported, 5,339 passed, two admitted skips (not passes). The original exact local test artifacts and all three aggregate receipts were replayed twice against the full committed source ZIP and selected current checker sources matching the prior revision. Both produced identical aggregate handoff 3,105 bytes SHA-256 03bf05e6e993f25b8484b52c7fe9659b136c800b45a093c19bcbe7012f4062b8. Actual independent CLI pinned replay returned verified true with release_authorized false and full_release_validation_required true.

11 focused tests passed using actual generated miniature local Git commits and existing receipt producers, with controlled synthetic JUnit (not a claim of actual test execution): exact package and chain replay/no-overwrite, docs-only newer revision refusal despite unchanged lock/public bytes, forged self-consistent archive reusing tested revision but changed source, re-sealed validation/reconciliation/skip scope/profile/platform, independent wrong/missing pins and tampered XML, changed selected checker. Ruff passed. This is a local evidence-linkage safeguard, not a new test suite result or any modification of the previously recorded M2560 receipts.
