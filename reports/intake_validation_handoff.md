# Local intake-to-native validation handoff (M1825–1832)

This workflow fills the gap between private import preflight (schema diagnostics only) and separately produced native aggregate validation receipts. It does not run the selected strategy, forecast, portfolio or fill validator; the caller explicitly provides a previously generated native receipt. It is not a replacement for the private validation project launcher, evidence dossier, scorecard, or two-revision change-control log.

## Identity boundaries

Preflight deliberately omits both original source and metadata digests. Independent receipt pins authenticate neither original input nor producer. Equal source byte counts are not identity; different recorded counts are a detectable inconsistency. If a private source with a separate pin is supplied, compare its digest and byte count to the native aggregate's input identity. If private metadata and source are both supplied, recompute **only** the redacted diagnostic preflight and compare its exact bytes. Even both successful checks cannot establish the original preflight source identity: different same-length sources can reproduce the same redacted receipt. Tests demonstrate this exact collision using generated strategy CSVs differing in a return value.

Native receipts do not carry the exact preflight metadata digest. With supplied metadata, compare only its admitted declaration fields actually carried in the native evidence. Strategy and forecast carry all supported declaration fields. Portfolio carries the holding basis, not the preflight mode; fill receipts do not carry its preflight execution and cash-flow scope declarations. Equal fields are not a match of metadata files. Unknown identity remains unknown, including when the checklist is packaged for review. Metadata and rights declarations are user-asserted and not verified.

Native strategy and forecast use the existing native frame/summary verifier; portfolio and ledger envelope and selected status checks remain bounded. No original native calculation is rerun. A preflight parser admission is not model scoring, valuation, or reconciliation.

## Exact local manifest

Use a JSON object with schema `quantai-intake-validation-handoff-manifest-v1`, explicit family (strategy, forecast, portfolio, fill), integer revision 1–32, prior_handoff, preflight_receipt, native_receipt, source, metadata. Every non-null file reference is exactly {"file":"safe-sibling.json","sha256":"lowercase-64-hex"}; source can also use txt/csv. The manifest itself and each file must have independently recorded pin. Paths are sibling basenames, bounded native input and receipt lengths, no duplicate references, no automatic dispatch or upload. Revision 1 requires null prior_handoff; later revision requires independently pinned previous handoff receipt with same family and immediately preceding revision. Source and metadata can be null separately; they are not shipped or disclosed by the output.

The review receipt contains only fixed categorical checklist and actions, selected receipt/manifest digest commitments, revision and predecessor digest, no source/metadata digests, financial metrics, private row names or raw source values. Commitments can still identify an input collection; share deliberately. Caller-maintained independent pins and no-overwrite output are local identity safeguards, not authenticated append-only storage. The immediately prior receipt is structurally checked; its complete ancestral chain and original inputs are not replayed. Keep old bytes and separately recorded pins rather than replacing them.

- **blocked:** inconsistent recorded lengths, mismatched supplied source or declarations, redacted preflight replay mismatch, preflight blockers/unknown rights, or native withheld support/reconciliation.
- **review_inputs_requested:** no detected blocker, but a source or metadata file wasn't supplied or its diagnostic replay is unavailable.
- **packaged_for_review_only:** supplied inputs reproduced the diagnostic checklist, source identity agrees with native input and no detectable discrepancy; this is not source authenticity, original preflight identity, actual independent review or approval, native accuracy or rights clearance.

## Generate and verify synthetic examples

Run `python -m pytest -q tests/test_intake_validation_handoff.py` in the checkout's existing environment. Its make_case helper uses four existing synthetic fixtures; create an isolated local sample:

```python
from pathlib import Path
import runpy
root = Path("intake-handoff-demo")
root.mkdir()  # refuse replacement
make = runpy.run_path("tests/test_intake_validation_handoff.py")["make_case"]
manifest, pin = make(root)
print(manifest, pin)
```

```text
python scripts/review_intake_validation_handoff.py --manifest intake-handoff-demo/manifest.json --manifest-sha256 <independent-manifest-pin> --write-receipt intake-handoff-demo/receipt.json
```

Run again with `--verify-receipt intake-handoff-demo/receipt.json --expected-receipt-sha256 <independent-receipt-pin>` to verify exact recomputation; no write or overwrite on default stdout. The CLI refuses invalid pins, unsupported family, malformed receipt, missing predecessor, unsafe path. No external system is contacted.

Verified two identical CLI executions for each:
- Supplied linked example: 2428 bytes, SHA-256 `6a1e037cda315538cfa305848bfdae2e90e4a39c1607e4c23f05e36647da6418`, manifest `9a4f5fab4f2277628e22b67e2c23fdc1b4a839b14cf34246fb4c5499e8c7e511`.
- No source or metadata: 2491 bytes, `a7c80d4d797f296054e86c927b2c4398dc0cfcda2e5e6e882462428b48d0945c`, manifest `9d1a3d768e890691692989972cb811c090e03ec0398a3cf3803201cd097750ff`.
- Same-length diagnostic collision but supplied source differs from native source: 2452 bytes, `9d577ae2e6acc0edd51a1bf95dc2581bb65268dfa6e041b85d2778d60047a9a1`, manifest `796351735a446200f728dd4a585b40b03a95e472cf6dfde3c8e81467ecb466a2`.
- Revision 2 with pinned linked predecessor: 2490 bytes, `03a8d793a349275bdcbacba2e5c3aabd3fbc35dd70d700dcdf49e2f6d0115b02`, manifest `2605e5557968d54e475a49d94cd24937c4cda8a2a5f5a819fd5bf8c217abff4c`.

Every generated pair verified by exact CLI recomputation. No real customer or market data.

## Eight acceptance milestones

1. Strict explicit family, independent manifest and receipt pins, exact supported canonical envelopes.
2. Four native aggregate adapters linked without dispatch: onboarding supports heterogeneous team workflows without mixing units.
3. Detect source length mismatch and optional independently pinned source-to-native digest checks.
4. Optional redacted diagnostic replay plus demonstrated many-to-one source collision; never overstate original source identity.
5. Compare only carried metadata declarations while withholding unprovable metadata file identity and rights.
6. Explicit parser versus native support and categorized remediation checklist, including missing or withheld evidence.
7. Independent predecessor pin and no-overwrite portable redacted receipt with declared local proof boundary.
8. 24 generated adversarial and positive tests, Ruff clean, exact four twice-reproduced receipts and pinned verification. No actual review certification, customer traction, returns or trading.
