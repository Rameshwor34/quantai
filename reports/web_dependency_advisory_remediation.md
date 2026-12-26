# Isolated web dependency remediation — M1961–1968

This candidate is based on the exact committed QuantAI source
5bc90d5242f7dd88bfffcb00736e6177fdf69800. It updates only web dependency
declarations and lock resolution, not trading behavior, registered
historical research, buyer evidence or deployment. Advisory matches
refer to declared package versions; no exploitability, installed
runtime security or vulnerability-free certification is asserted.

## 1. Vendor remediation and narrow candidate selection

The candidate selects Next 15.5.29 and ECharts 6.1.0, each pinned exactly.
The official [Next.js security advisory](https://github.com/vercel/next.js/security/advisories/GHSA-pc58-hwjq-p385)
reports patched 15.5.29 and 16.4.5 for that advisory; the former preserves
the nearer major branch and its official npm engine and React 18.2+
peer declarations. The current React and React DOM 18.3.1 pins remain
unchanged. The [ECharts advisory](https://github.com/advisories/GHSA-fgmj-fm8m-jvvx)
reports 6.1.0 patched for its record; the major-version transition
still requires chart rendering and behavior checks.

The selected Next release's normal metadata still declares PostCSS
8.4.31. That is the affected nested package, separate from the
already-versioned root dev PostCSS. Add a specifically scoped
Next PostCSS override to existing root version 8.5.35 rather than
leaving the older nested version or changing unrelated direct packages.
The [PostCSS vendor advisory](https://github.com/postcss/postcss/security/advisories/GHSA-fxqj-rqcc-2cmp)
reports patched 8.5.23 for that record; 8.5.35 is an existing root
lock version, not an unsupported inferred patch level. Verify the
actual resolved and installed graph rather than a package declaration
alone. The native npm tree check showed Next resolving deduplicated
PostCSS 8.5.35, with no older nested PostCSS lock position.

## 2. Registry and clean installation

Exact public official npm registry metadata for Next, ECharts, PostCSS,
React and React DOM matched the candidate versions, declared tarball
URLs and SRI integrity fields. Node 24.17.0 and npm 11.13.0 were used.
Clean temporary npm configuration and cache were isolated from the
actual project, using only the official npm registry. The lock update
and subsequent npm ci passed with scripts disabled, audit disabled,
funding disabled and no separate services. The installation was exact
lock-based npm ci, not ad hoc package installation. It installed 113
packages. No separate tarball hashes were independently recomputed;
npm's integrity enforcement and declared registry metadata are different
from an independent authenticated build or SBOM.

## 3. Exact lock and observed metadata

Native lock graph acceptance passed. Compared with the baseline, the
candidate changes 14 existing position versions, removes 6 and adds 32
positions (many Next/Sharp optional platform packages); direct React
and other root dependency declarations are unchanged. Required
unresolved paths: zero in both. Candidate 201 declared resolved edges,
6 optional path absences. Local installed metadata: 113 exact name/version
records, 3 optional absent and 32 platform-incompatible optional absent,
no required absence and no name/version drift. The three optional absent
records are WASM-related Sharp runtime entries; no platform-independent
runtime completeness or ABI claim. Static config preserves unoptimized
images, export output, trailing slash and existing base path.

## 4. Fresh exact declared advisory comparison

Using the existing source advisory parser and official public OSV
querybatch, independently query *all* unique npm locked package/version
pairs, before and after. Baseline was reconstructed from exact committed
npm blobs; candidate from its exact isolated package/lock bytes and native
lock audit. The public request sent only package ecosystem, name and
version, never source or credentials. All queries completed with no
pagination/unknown at the captured times (2026-12-26 08:59:57 and
08:59:59 UTC respectively).

| Declared npm evidence | Baseline | Candidate |
|---|---:|---:|
| Locked positions | 122 | 148 |
| Unique version queries | 121 | 146 |
| Queries with returned IDs | 3 | 0 |
| Package-version/advisory ID matches | 31 | 0 |
| No returned ID | 118 | 146 |
| Unknown/incomplete | 0 | 0 |

The counts are scoped to the exact declared npm inventory and the
captured advisory source, not deduplicated CVEs, runtime exploits or a
guarantee of no undisclosed vulnerability. Raw responses, exact IDs and
private triage material remain local and are not shipped in this change.
This update does not resolve the distinct outstanding Python advisory
review or broader legal, customer, deployment and operating gates.

## 5. Clean type and production static-export build

Actual isolated npm run typecheck passed before build using the original
tracked next-env.d.ts. Actual Next production build passed with telemetry
disabled and NEXT_PUBLIC_BASE_PATH=quantai/app. It compiled in 11.1 s,
passed its type checks, generated 35 static pages and exported successfully.
The pre-existing config skips linting during build; no new lint claim.
No live server or external deploy was used by this build.

Next regenerated the tracked next-env.d.ts with a reference to a
generated .next/types/routes.d.ts. Retain the original tracked file:
clean pre-build typecheck passed before that generated path existed.
Do not commit the generated mutation or .next/build outputs.

## 6. Static path and public evidence preservation

The unchanged native static acceptance auditor produced and independently
reverified the candidate export against the exact base committed public
artifact receipt/catalog and /quantai/app. 477 files, 14,469,770 logical
bytes, 31 catalog routes, 509 exact local GET status/MIME/bytes checks
and four negative paths. No admitted explicit remote loading reference.
This checks static paths/bytes, not browser hydration, dynamic network
behavior, accessibility, security or deployment.

## 7. Exact integration boundary

The full isolated archive comparison covered all 1,705 tracked baseline
files: only package.json, package-lock.json and the automatically generated
next-env.d.ts differed. Integration is restricted to the two intentional
dependency files and this aggregate report. Preserve the generated file
and all other tracked application sources. Separate LF Git-ready files
are byte-distinct solely by CRLF-to-LF normalization from the tested
Windows candidate; exact parsed JSON and native package/edge graph
equality were explicitly verified. Do not copy node_modules, npm caches,
build output, raw advisory responses, or private triage files.

## 8. Remaining acceptance and release boundary

A separate independent UI compatibility review is required for chart
rendering, legends/tooltips, representative local route hydration and
scope before integration. If an incompatibility is discovered, retain
the tested candidate and reject or independently revalidate a corrected
candidate rather than weakening acceptance. Repeat exact tests and
public advisory review after any further lock change. Existing generated
standard-library buyer evaluation remains distinct from web dependencies.
No external deployment, security certification, actual trading, real
customer data, commercial permission or release approval is authorized.
