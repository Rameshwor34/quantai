# Declared dependency advisory review (local, no-cost)

This tool adds a source-pinned advisory data review separate from existing
dependency inventory, installed metadata and source-rights tools. It is
not an installed artifact or reachability scan, penetration test, security
certificate or zero-vulnerability guarantee. No package upgrades, paid
services, scan registration, customer data, credentials or repository
source content are sent. No lock or active runtime is modified.

Primary API documentation: [OSV querybatch](https://google.github.io/osv.dev/post-v1-querybatch/),
[OSV query semantics](https://google.github.io/osv.dev/post-v1-query/),
[OSV advisory detail](https://google.github.io/osv.dev/get-v1-vulns/),
[OSV data sources](https://google.github.io/osv.dev/data/),
and [GitHub global security advisories](https://docs.github.com/en/rest/security-advisories/global-advisories).
The existing npm lock graph/audit and Python observed-runtime tools inspect
local metadata; do not confuse these with npm registry security audit or
pip-audit. The latter was not installed in the observed project environment
and was not installed for this review.

## Eight acceptance criteria

1. Recompute the existing declared dependency inventory from separately
   trusted exact Git revision and compare exact independently pinned BOM
   bytes. Derive a sorted deduplicated PyPI/npm exact package-version query
   plan, preserving declared component-position counts and source-role
   distinction. Python profile coverage is the existing bounded five
   Python 3.12 platform profiles, not a full installed dependency graph.
2. Require bounded exact package identities. Only the public declared
   dependency ecosystem, package name and version go to official OSV
   querybatch. No source, Git revision/hash, path, private data or
   authorization header. Capture is a separate explicit read-only public
   API operation, no service account, automatic package installation,
   arbitrary endpoint or redirects. Batches are deterministic and bounded.
3. Retain exact raw response bytes as base64, SHA-256, ordered batch counts,
   and observed start/end UTC. Offline review verifies plan commitment,
   response bytes, identity and coverage. OSV querybatch returns IDs and
   modified clocks in request order. A complete empty record means no
   returned ID from that source, not absence of all vulnerabilities.
4. A missing/failed response, wrong cardinality, invalid or duplicate ID,
   malformed timestamp, unknown shape, future-modified record or
   pagination token withholds review for the relevant query. This version
   does not automatically follow pagination; explicitly report incomplete
   coverage and arrange a separately authorized complete provider query.
   Never silently count failures as clean.
5. Review at explicit UTC as-of, with a declared seven-day freshness
   boundary; stale or generated-only captures provide zero current
   source-reviewed coverage. Capture time is locally observed or supplied,
   not verified service completeness or disclosure recency. Historical
   IDs remain visible as historical records.
6. Optionally make a second bounded read-only GET pass for the returned
   public advisory IDs only. Preserve exact raw detail bytes separately.
   Admit detail for a matching ID and queried affected package, matching
   modified timestamp, and nonwithdrawn record; otherwise withhold.
   Record reported fixed range events and security-advisory URLs, not
   PoC descriptions, severity inference, or a universal recommended
   update. Multiple branches/affected intervals require separate review.
   A missing fixed event is not proof that no remedy exists; check
   current authoritative vendor advisory and actual released artifact.
7. Keep local private per-package/ID/roles/fixed-event evidence separate
   from redacted aggregate JSON and HTML. Counts represent
   package-version/advisory matches, not deduplicated CVEs, severity or
   proven exploitable vulnerabilities. A package's direct runtime or dev
   declaration and another declared graph position are nonexclusive;
   Python other lock entries are not assumed to have verified edges.
8. Route remediation: independently check applicable shipped/installed
   versions and deployment/use conditions; investigate highest-risk
   reachable features, not merely highest ID count. Obtain authoritative
   vendor patched versions and check release availability, API/ABI,
   transitive constraints, tests and rights. Isolate/remediate in separate
   approved work; never auto-update locks. Rebuild the exact candidate
   inventory, re-query advisories and run regression/type/build/route
   acceptance checks before any deployment. Until resolved, keep
   affected optional surfaces local and avoid accepting untrusted inputs.
   Generated-only standard-library trial is an independent narrower
   artifact; don't claim entire project unaffected.

## Commands

Build an independently pinned existing declared inventory with
scripts/export_dependency_inventory.py using the exact trusted Git revision.
Then use the same repo/revision/inventory/inventory-sha256 arguments for each
command (all outputs must be new local paths):

    python scripts/review_dependency_advisories.py plan --repo <repo> --revision <full-commit> --inventory <bom.json> --inventory-sha256 <pin> --output <new-query-plan.json>

Only if authorized to make the explicit free public read-only request:

    python scripts/review_dependency_advisories.py capture-public-osv --repo <repo> --revision <full-commit> --inventory <bom.json> --inventory-sha256 <pin> --output <new-capture.json>

Retain returned capture SHA-256 independently. Optional detailed public
record retrieval, only for matched IDs from that captured response:

    python scripts/review_dependency_advisories.py capture-public-details --repo <repo> --revision <full-commit> --inventory <bom.json> --inventory-sha256 <pin> --capture <capture.json> --capture-sha256 <capture-pin> --output <new-detail-capture.json>

Retain detail capture pin separately. Raw captures may include public
advisory descriptions; keep local. The private sanitized detail receipt
does not copy descriptions, exploit code, or arbitrary references.

Offline deterministic aggregation:

    python scripts/review_dependency_advisories.py review --repo <repo> --revision <full-commit> --inventory <bom.json> --inventory-sha256 <pin> --capture <capture.json> --capture-sha256 <capture-pin> --as-of-utc <UTC-review-time> --directory <fresh-output>

Add --detail-capture and --detail-capture-sha256 together if available.
Independently pin the returned report SHA-256. Recompute with verify and
--expected-report-sha256, keeping the captured as-of time fixed for historical
replay. For a fresh security review make a new capture and as-of decision.
Report verification reads only pinned local inputs and exact Git metadata;
no network at this step. A no-match or all-covered report does not authorize
deployment, external release or commercial use.

Output advisory-review.json and advisory-review.html show aggregate coverage,
freshness, match counts, role counts and private-detail commitment.
PRIVATE-advisory-details.json retains exact per-query IDs/modified times,
reported fixed events and declared roles, when admitted. Its contents are
local triage evidence, not public distribution clearance; all authorization
fields remain false. Preserve every failed/unknown state for follow-up.
