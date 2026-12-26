# Two-revision private validation change control (M1793–1800)

This local tool tracks revision history for customer-controlled aggregate evidence. It complements the local evidence dossier, which summarizes one collection, and the native private validation project launcher, which reruns original private sources. This workflow does **not** rerun sources or decide model quality. No actual approval, commercial rights, production readiness, investment performance or traction is established.

## Manifest contract

Two independently pinned local JSON revision files are required. Revision 1 has `prior_revision_sha256: null`; revision 2 identifies the exact SHA-256 of revision 1. Each has schema `quantai-validation-change-revision-v1`, integer `revision` 1 or 2, and `families` with exactly four keys: strategy, forecast, portfolio, ledger. Each family explicitly has:

- `evidence_file`: safe sibling JSON basename, or null when no evidence supplied.
- `evidence_sha256`: independently recorded lowercase 64-hex digest, or null with absent file.
- `issue`: none, changed_data, changed_method, changed_declarations, coverage, reconciliation, rights_unresolved, unknown.
- `retest`: not_requested, pending, declared_completed. Completion is a caller declaration, not proof of actual execution.
- `reviewer`: not_declared, declared_requested, declared_ready. Readiness is not an authenticated reviewer, approval, or sign-off.

Files are bounded (16 KiB manifest, 256 KiB receipt per slot), independently pinned, checked against exact supported native schema and scope, canonical bytes and inner body digest. Strategy and forecast use existing aggregate-envelope validators; portfolio and ledger only check envelope and selected summary consistency. No source authenticity or original data arithmetic is checked. Separate revision directories permit the same basename without overwriting either revision. Record both revision pins separately before review; a freshly computed digest from changed bytes is not independent corroboration. No requirement or reason contains free text, private path, original source digest, cash amount, return, date, identity, or row values.

## Status, remediation and change semantics

Each family keeps both revision statuses and receipt identities. Change categories distinguish addition, removal, identical receipt, source input change, declarations change, both changed, and receipt-only change. A receipt-only difference on identical input + declarations requires investigation (e.g. producer/environment differences) and remains blocked even with a completed retest declaration. Adding or replacing evidence requires explicit issue scope and declared retest. An unchanged receipt is not evidence that an unresolved issue was fixed; unresolved prior rights/unknown issues require independent review outside this tool and stay blocked even if input changes. Missing evidence is unknown unless it was removed, in which case it is blocked. Native withheld portfolio or forecast support, or a ledger mismatch, blocks that category. Strategy/forecast descriptive support is not a favorable metric or trading decision.

Accepted_for_review means packaging categories are satisfied. It is **not** an approval or verification of a competent review. Status categories are not pooled, compared as common units, or turned into one score. This local workflow supports exactly two independent revisions, not an authenticated append-only store; preserve exact bytes and separately recorded pins outside the tool. For later revisions create a separately designed extension with explicit lineage rather than silently replacing these two.

## Reproduce the generated witness

From checkout root using the existing environment, run `python -m pytest -q tests/test_validation_change_control.py`. The test's `make_case` fixture constructs four actual native receipts from generated-only test sources and two independent revision manifests in temporary directories. For a reusable local example, create a **new** directory and invoke:

```python
from pathlib import Path
import runpy
root = Path("change-control-demo")
root.mkdir()  # refuse overwrite
prior, prior_pin, current, current_pin, _ = runpy.run_path(
    "tests/test_validation_change_control.py"
)["make_case"](root)
print(prior, prior_pin, current, current_pin)
```

```text
python scripts/review_validation_change_control.py --prior change-control-demo/prior/revision.json --prior-sha256 <prior-pin> --current change-control-demo/current/revision.json --current-sha256 <current-pin> --write-receipt change-control-demo/review.json
```

To verify, rerun using `--verify-receipt change-control-demo/review.json --expected-receipt-sha256 <independently-recorded-review-pin>`. The CLI verifies both original revision pins and each receipt, regenerates the exact bytes, and refuses overwrite. By default it only writes canonical receipt bytes to standard output. Output omits financial values and row identities but retains potentially identifying digest commitments: share deliberately. No upload, tracking, brokerage, payment, external communications or performance claims.

Verified generated mixed-case witness: prior pin `54321da1d3210b6df4b026882ad848eef918fd2cf57e0787f614eb5ba2d8e3a9`, current pin `e7e55e988d87278f495f90ec141afe29be3c191825acde3df6163c65bfb8e386`. Two exact CLI receipts 4323 bytes, SHA-256 `c68a7c45311f75807932d6428634ee11dd19440afa0a1c77af4382519cab235b`, with independently pinned verification. Strategy moves blocked→accepted_for_review after changing generated input and declaring a retest; forecast becomes blocked after a changed cutoff and pending retest; ledger becomes blocked when removed; portfolio's same, complete generated receipt remains accepted_for_review. These are governance-state examples, not favorable investment outcomes.

## Eight acceptance milestones

1. Strict two-revision manifest and prior-link verification: prevents silent history truncation or substitution.
2. Four bounded independently pinned native evidence envelopes: creates cross-family governance without conflating metrics.
3. Explicit source/declaration/receipt identity delta categories: detects configuration or producer discrepancies while minimizing raw disclosure.
4. Removal, no-evidence, withholding and reconciliation handling: prevents missing support from appearing complete.
5. Issue/retest progression and prior-rights carry-forward: gives actionable regression-review scope and prevents relabeling unresolved concerns.
6. Separate reviewer readiness/actual-approval boundary: avoids governance attestations the product cannot substantiate.
7. Portable deterministic aggregate history, privacy controls and no-overwrite CLI replay: supports accountable internal handoff.
8. Native generated receipts, exact replay and adversarial tests: demonstrates repeatability and reproducible change-control behavior without real private inputs.

Focused verification: 28 generated tests passed, Ruff clean; no network, raw customer data or live trading.
