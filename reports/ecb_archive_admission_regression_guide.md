# M2841-M2848: ECB exact archive and local-path admission correction

## M2841: concrete baseline reproduction

The original ECB native source loader checks ZIP member filename but Python
normalizes a name at an embedded NUL. A generated, benign CSV member whose
original name is the expected name plus NUL and a suffix can therefore
present the expected normalized name. With independently matching generated
archive and receipt pins, the original loader accepted this ambiguous
member. This is an exact member-identity contract defect, not an ability to
replace any of the already-pinned official bytes. No external exploit,
remote service, file extraction or financial manipulation is involved.

The original loader also accepted explicit parent-traversal aliases for the
archive and receipt and a real Windows ancestor junction, while source
validation elsewhere already prohibits these. Exact hash still protects
payload byte identity; it does not enforce explicit local path
provenance. Seven generated regression checks failed before correction and five passed.
Four of those failure cases use deterministic simulated ancestor link
metadata and do not require platform privileges.

## M2842: exact original member identity

Require both the interpreted member name and original member name to match
the exact registered member. Existing one-member archive constraint,
regular-file mode, encryption, compression and byte caps remain intact.
The generated ambiguous name is now rejected before decompression.
Original valid ZIP member, wrong unix type and expected-member tests are
retained. No format/normalization change to admitted official data.

## M2843: explicit local path contract

Use the existing repository bounded local file reader for archive and
receipt. It rejects explicit traversal/UNC aliases, non-regular files,
symlink/reparse components including parents, and uses its existing open
file identity and before/after change checks. SHA-256 remains separately
verified by the native loader. Empty/oversized payload checks remain.
This is consistency with an existing cooperating local path contract, not
a guarantee against every hostile filesystem race, hard links, or remote
authenticity claim. Does not change the native receipt schema.

## M2844: independent generated adversarial verification

The generated ZIP fixture preserves all correct CSV fields, updates ZIP
name metadata and computes fresh archive/receipt pins. The original-loader
test failed because it did not raise; after patch the exact same fixture
raises the intended ZIP member validation error. Tests also cover archive
and receipt parent-traversal aliases, valid regular paths, nonregular ZIP
member, empty/oversized input and wrong digest. Separate deterministic tests simulate ancestor symlink/reparse metadata for
archive and receipt independently, keeping actual input bytes regular
and exercising local path rejection without OS-specific privileges. The
manual real junction witness is separate, not simulated.

## M2845: real local junction negative case

Separately, an explicitly created fresh Windows junction in isolated
private staging referenced byte-identical local copies of the original
already downloaded ECB inputs. Original native CLI through the junction
exited 0 and emitted the standard private receipt. Corrected CLI exited 2
with "symbolic/reparse paths not supported" and did not create an output.
Regular original local paths remained admitted. No actual data altered,
source files deleted or connection made. Junction/copies are private
temporary evidence, not integration deliverables.

## M2846: native actual source compatibility

Use the existing actual official ECB source pins without any network:
- eurofxref-hist.zip: 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd
- ecb-source-receipt.json: 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8

The native original output and two fresh corrected regular-path outputs
were byte-identical, 8,100 bytes, SHA-256
`839c45b420347b5cf3eaf5f85c41782aa53a0247accdc22c75c812be4307cb41`.
The original junction output also matched this hash, confirming its path
alias admission was independent of byte substitution. No proprietary or
actual quote values published. Existing ECB information-only reference
and terms remain:
https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
and https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html .

## M2847: focused verification

Original native test module plus added generated regression tests:
31 passed, zero skipped. Ruff clean. The
explicit real Windows junction check above separately establishes reparse
ancestor compatibility behavior. Seven previously failing assertions now
pass, preserving the original 19-test suite. No new dependencies,
heavy training, network, paid access, market forecast or live action.
The new local-reader import uses an existing project module, not a
standalone zero-dependency claim.

## M2848: offline replay

From repository root use the existing Python environment and explicit local
regular paths (not links):

```powershell
python -I -B scripts/audit_ecb_reference_fx.py --archive 'C:\private\eurofxref-hist.zip' --receipt 'C:\private\ecb-source-receipt.json' --expected-sha256 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd --expected-receipt-sha256 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8 --out 'C:\private\ecb-regression-1.json'
```

Repeat into a fresh file and compare SHA-256 hashes above. Actual receipt
contains private derived diagnostics and remains local. The CLI is
unchanged and its existing exclusive output creation preserved. Staged
integration consists only of corrected native source, regression tests
and this guide; no raw data, junction, receipt or unchanged CLI copied.

Value: a global market ingestion product should enforce a single exact
registered archive member identity, explicit bounded local inputs, and
unchanged outputs for validated source bytes. This correction closes a
demonstrated admission inconsistency without manufacturing a market
performance or security-certification claim.
