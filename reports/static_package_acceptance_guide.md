# Local static package route and asset acceptance

This is a local acceptance audit of an **existing** Next.js static export.
It does not build, publish, deploy, access a public URL, start a persistent
server, install dependencies, or approve public/commercial release. It
does not establish browser hydration, interactive computation, runtime
network isolation, accessibility conformance or security certification.

## Why this is different

The existing public artifact scanner validates the catalog and byte
provenance of the public data snapshot. The publisher checks selected
page script/link paths before publication. This auditor reuses the
committed public data receipt, but adds an exact whole static export
inventory and a concrete local route/asset graph, separate from deployment:

1. Read the exact independently trusted Git commit, committed route catalog
   and page inventory; require their route sets to match.
2. Require a bounded, regular, nonlinked export tree and safe paths;
   admit only the declared route HTML/prefetch files, fallback HTML,
   root icon, exact declared public JSON files and Next static asset types.
   Refuse source, private/secret, credential paths, environment files,
   source maps, unknown types, reserved device names, case collisions,
   unexpected and empty directories. Next's empty build-ID directory is
   allowed only when its matching static build manifest is present.
   Filename/type checks are not a scan for secrets inside allowed bytes.
3. Compare all admitted public data files exactly to the existing committed
   artifact receipt, then capture SHA-256, size, and directory inventory for
   every static export member. This does not prove the entire app was built
   from that commit; route catalog and public data are the things verified
   against committed source.
4. Resolve static HTML script/link/media loading references against an
   explicitly declared base path, exact local filenames and route paths.
   Each declared page must have local Next JS and CSS references; all
   declared pages, their prefetch text and fallback HTML must be present.
5. Check every local anchor target, including static fragment IDs, and
   graph reachability of all catalog routes from the home route. Count
   HTTPS navigation links (which a human can choose to follow), never
   fetch them. They are distinct from loading assets.
6. Inspect explicit CSS url()/@import references (including inline style)
   and SVG references; reject external loading, active SVG script/foreign
   objects, encoded/ambiguous paths, unsupported srcset syntax, iframe,
   object/embed, form, base changes and refresh. This is a deliberately
   restricted parser for the existing export, not a full HTML/CSS/JS
   sanitizer or remote-execution sandbox. Dynamically constructed JS
   URLs and runtime fetches are **not** proven absent. Inline Next hydration
   scripts are not executed or certified.
7. Require static lang/title/viewport markers and valid local anchor IDs.
   These are route/navigation checks, not WCAG or keyboard usability proof.
   Stronger evidence requires actual isolated browser rendering and
   network instrumentation separately before deployment.
8. Temporarily serve exact admitted bytes through an isolated standard
   library HTTP server bound only to 127.0.0.1 on an ephemeral port.
   Fetch every packaged file path and every catalog directory route;
   require exact HTTP 200, MIME and bytes, and HTTP 404 for missing,
   traversal, forbidden and directory-listing probes. Server closes
   at the end; it serves the admitted in-memory inventory, not arbitrary
   filesystem paths. No remote request or user-facing deployment occurs.
   This is a local resource/path availability test, not verification of
   GitHub Pages, reverse proxy configuration, CSP, authentication or
   a production server.

## Run locally

Use an existing static app export and exact trusted commit. Declare its
actual base path explicitly: empty string for domain-root export, or
/quantai/app for the existing sub-path build. Never assume a mismatched
base path can serve correctly. Output must be a fresh JSON file outside
checkout or under ignored artifacts. Existing build is read-only.

    python -I -S -B scripts/audit_static_package_acceptance.py create --output <fresh-receipt.json> --root <existing-static-export> --repo <trusted-local-repo> --revision <trusted-exact-commit> --base-path /quantai/app

Record the returned receipt SHA-256 separately. Verify against the same
existing artifact and exact source commitment:

    python -I -S -B scripts/audit_static_package_acceptance.py verify --output <receipt.json> --expected-receipt-sha256 <recorded-pin> --root <existing-static-export> --repo <trusted-local-repo> --revision <trusted-exact-commit> --base-path /quantai/app

Verification repeats the route graph, public receipt, exact inventory
and loopback checks and requires byte-identical receipt. No output
overwrite or build rebuild. A changed, incomplete or unsafe export is
rejected; diagnose without silently changing a prior receipt. Receipt
contains route names, aggregate local file byte commitments and reference
graph, not file contents, absolute filesystem paths, external URLs or
private data. All security, deployment and commercial authorization flags
remain false.

The existing app may require JavaScript execution and API availability
for some interactive features; this audit does not inspect dynamic
requests, service worker behavior, data access in browser runtime or
dependencies loaded only after interaction. A future private host
requires separate access control, safe response headers, source/rights
review and deployment approval. Passing static acceptance is not an
authorization to expose the website. No paid infrastructure is needed
for this local path check.
