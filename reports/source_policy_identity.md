# Registered commercial source policy identity at lineage assessment

A local source-policy file already had an independent raw SHA-256 pin.
However, the previous public Python `assess_lineage(policy, nodes, target)`
interface accepted a mutable dictionary without independently checking
its registered content. A caller could load the genuine policy and
subsequently reclassify a research-only source as synthetic, or load altered
policy bytes under a caller-supplied new hash. The previous decision
could mark that declared lineage a synthetic-demo candidate, even though
actual commercial release was still withheld.

The current assessment validates a bounded exact policy shape, snapshots
immutable string fields and rows, and verifies the independently reviewed
canonical parsed policy identity before routing any lineage. Policy
rows must have exact field sets, recognized classes, bounded strings,
sorted unique IDs and the registered canonical identity. The raw file
pin remains unchanged. A caller-supplied alternative raw pin can support
local file inspection, but cannot promote any altered policy at the
assessment boundary. Reformatting the exact semantic policy can be
inspected under an independently supplied raw pin and has identical
assessment behavior; the default file loader still requires exact
registered raw bytes.

- Registered raw SHA-256:
  `aafd67994331e2ce2934cb2ade27deeb730b2e0bdedadd3bf63debdf4693207e`.
- Independently reviewed canonical parsed SHA-256:
  `4a1f45d7a9ef54b99571821ff221d27184ccf799a8aeed46f19fae981e1563c4`
  (5088 canonical bytes, 17 registered sources).

No policy source classification, term, license or permission changes.
The exact same registered graph still gives the same declared routing
result. Unknown sources and real/customer source branches remain blocked
from the synthetic-demo candidate category. A declaration of synthetic
lineage is not verified provenance or an actual data rights determination,
and `commercial_release_cleared` remains false.

## Actual prior/current comparison, 2026-12-26

The unchanged registered local policy was used for 19 lineage cases:
each of its 17 registered source leaves, an unknown leaf, and a mixed
multi-hop branch. Two independently repeated prior/current comparisons
produced identical assessment collections, 9475 canonical bytes including the final newline, SHA-256
`1deeced5ac3d1c73a1ea485ec182215373a1efb1a6f27b4336b9b0a2cbeedcb5`. Every legitimate per-case output was exactly equal
to the prior implementation. Mutating the two real-source rows
`binance-vision` and `fama-french` to synthetic yielded `true` in both
old assessments; both now refuse with registered-content mismatch.
These are generated negative controls applied to the existing declared
policy object, not actual use of either dataset or a change to policy
files.

The current v2 dossier includes selected producer source pins. The exact
prior source commitment
`e815ba46aff9739c3a9c623496e250cf641e219220cefc0bea555f1f31caae12`
for `commercial_sources.py` is retained in prior source revisions.
The explicitly reviewed current pin is
`1c82b29a64f14790c47034aeaca644b6ac37a0329dc6c0f5b50ac48b74480900`.
A generated four-family v2 dossier comparison changed **only**
`reviewed_producer_source_pins` and `dossier_content_sha256`;
the prior output digest was
`18eb7ba6488464d9440635c199457760464d77e31dfe27249c6a90b0cf6da080`,
and the corrected current output digest was
`fd779b87fca137e7441f987874db7cc0abf6ef24eb1c0b18f6c035373e54f57d`.
No previous frozen source, historical receipt or raw policy byte was
replaced; old dossiers retain their exact historical commitments and
must not be called current. These are synthetic dossier examples, not
customer evidence or a release.

The bounded file loader, alternate-pin controls, direct caller mutation,
duplicate/removal/reorder/metadata changes, legitimate canonical
equivalence, synthetic-only and mixed-source routing, and native
current/v1-v2 regression tests are all covered. No network, data
redistribution, license grant, external review, legal advice, or
release authorization is performed.
