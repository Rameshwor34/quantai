# Four-kind local evidence dossier (v2)

V2 uses a separate manifest and receipt schema and does not change v1. Prepare a
private local directory containing only native aggregate receipt JSONs, not raw
source CSVs, quote events, original labels, fixtures, journals, financial
positions or keys. Four admissible kind/schema pairs:

| kind | native schema |
|---|---|
| external-strategy-receipt | quantai-external-strategy-validation-v1 |
| offline-paper-receipt | quantai.paper.receipt.v1 |
| external-forecast-receipt | quantai-external-forecast-validation-v1 |
| offline-valuation-receipt | quantai.multicurrency.receipt.v1 |

Use the same safe manifest item and lineage shape as
[the v1 guide](local_evidence_dossier_guide.md), but set
`schema` to `quantai-local-evidence-manifest-v2`. Declare one to five items.
Each item names the kind, exact native receipt schema, safe JSON basename, item
id and independently acquired SHA-256, and every item id must declare a
nonempty local source graph. Do not trust digests bundled by an unknown source
as independent evidence. Preserve original digest records independently.

```powershell
python scripts/build_local_evidence_dossier_v2.py create --manifest <manifest.json> --expected-manifest-sha256 <manifest-pin> --policy reports/commercial_source_policy.json --out <fresh-sibling-dossier.json>
python scripts/build_local_evidence_dossier_v2.py verify --receipt <dossier.json> --expected-receipt-sha256 <dossier-pin> --manifest <manifest.json> --expected-manifest-sha256 <manifest-pin> --policy reports/commercial_source_policy.json
```

V2 checks strict native receipt framing, internal digest, externally specified
file digest, bounded summary identities, and selected producer source-file pins
(normalized CRLF to LF). Those selected pins are not a full dependency inventory
or proof that an input receipt was generated using the claimed native producer.
A changed producer requires deliberate review before extending the v2 contract.
External forecast maturity, availability, coverage and calibration partitions
are checked in summary; original predictions and labels are not present.
Offline valuation currency unit, FX route and rational fixed-basket attribution
identities are checked in summary; original marks, positions and scenario
fixtures are not present. A valid dossier does **not** authenticate model
performance, execution prices, valuation, source rights, security, commercial
release, or any actual order authorization.

The dossier reports per-kind units, counts and source-class routing separately:
paired return observations, issued forecast rows, paper events and valuation
snapshots are not comparable or summable. It has no source metric values, label
or return rows, currency names, original clocks, input filenames or user-defined
lineage identifiers. Correlation-sensitive digests and aggregate counts remain;
review them before any sharing. The CLI produces only an explicitly requested
fresh sibling output using the existing atomic no-replace helper; no network or
publication, no overwrite, no auto-recovery or claim of power-loss durability.

All six authorization flags remain false, even if a declaration says every input
is synthetic. Unknown, restricted and conditionally reviewed sources remain
unresolved. V1 still accepts only its own manifest and two native kinds, v2 only
its own manifest. Neither output is an investment decision or a valuation
certificate.
