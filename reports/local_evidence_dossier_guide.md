# Local evidence dossier quickstart

This tool composes the **native aggregate** output of the external-return validator and
offline-paper simulation. It does not read raw returns, fixture events, journals,
customer positions or model weights, and it cannot rederive their metrics. No
browser receipt format is currently admitted. This is a local engineering
integrity witness, not investment, research, security, regulatory, ownership or
commercial-release clearance.

1. Create a fresh, private evidence directory outside published web assets. Copy
   only the native aggregate receipt JSON files there. Independently record
   each exact file SHA-256 (PowerShell `Get-FileHash -Algorithm SHA256 <file>`;
   convert the displayed hex digest to lowercase). Do not include credentials,
   raw data or private metadata in the directory.
2. Write a manifest, replacing the placeholder digests. Each receipt must declare
   its own nonempty source graph. Names are bounded identifiers and receipt files
   must be safe JSON basenames in the same directory. The graph describes
   lineage **as declared by the user**, not verified actual provenance.

```json
{
  "schema": "quantai-local-evidence-manifest-v1",
  "items": [
    {
      "id": "external-check",
      "kind": "external-strategy-receipt",
      "schema": "quantai-external-strategy-validation-v1",
      "file": "external.json",
      "sha256": "REPLACE_WITH_INDEPENDENT_FILE_SHA256"
    },
    {
      "id": "paper-check",
      "kind": "offline-paper-receipt",
      "schema": "quantai.paper.receipt.v1",
      "file": "paper.json",
      "sha256": "REPLACE_WITH_INDEPENDENT_FILE_SHA256"
    }
  ],
  "lineage": {
    "external-check": ["derived-customer"],
    "derived-customer": ["customer-authorized-data", "unknown-input"],
    "customer-authorized-data": [],
    "unknown-input": [],
    "paper-check": ["synthetic-fixture"],
    "synthetic-fixture": []
  }
}
```

3. Independently pin the manifest file hash too. From the local source checkout,
   run with the configured Python environment:

```powershell
python scripts/build_local_evidence_dossier.py create --manifest <local-manifest.json> --expected-manifest-sha256 <manifest-pin> --policy reports/commercial_source_policy.json --out <fresh-sibling-dossier.json>
python scripts/build_local_evidence_dossier.py verify --receipt <dossier.json> --expected-receipt-sha256 <dossier-pin> --manifest <local-manifest.json> --expected-manifest-sha256 <manifest-pin> --policy reports/commercial_source_policy.json
```

The first operation accepts only a new sibling output file; it never overwrites
or creates directories. Verification independently recomposes exact dossier
bytes from the original manifest, its explicitly pinned native receipts and the
source policy embedded in the code. Independently acquire/preserve the digest;
a digest copied alongside an untrusted file does not confer authenticity.

The dossier omits user-defined identifiers, filenames, paths, individual source
IDs, private dates, returns, costs, cash figures and event sequences. It reports
native receipt byte/internal digests, receipt classes and aggregate observation
counts, declared source-class counts and explicit unknowns. Every authorization
flag remains false. An all-synthetic declaration is still only a declaration;
neither underlying source CSVs nor paper fixtures are reverified. Do not publish
the dossier or its source receipts without the owner's separate review. A
portable receipt may retain a correlation-sensitive digest even with raw data
removed.

The hard-link publication requires a supporting local filesystem and fails
closed if unavailable. Path/reparse checks mitigate normal accidental traversal
but do not promise a hostile filesystem sandbox or power-loss durability.
