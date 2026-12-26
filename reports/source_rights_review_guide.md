# Local source rights and dependency release review

This is a conservative metadata review and routing tool, **not legal
advice, software licensing, authorization to distribute, production
approval or a commercial release decision**. It never installs a package,
uses a network, requests a license or reads unrelated environment/user
information.

## Exact inputs

Use a separately trusted exact local Git commit, not a mutable branch
or working-tree source. Build the existing declared dependency inventory
against this commit using the repository's existing local
scripts/export_dependency_inventory.py tool. Use the project's already
installed Python environment (including packaging); do not install or
download dependencies just for this review. Record the resulting
inventory SHA-256 independently.

    python scripts/export_dependency_inventory.py build --repo <trusted-local-repo> --revision <exact-commit> --out <fresh-local-inventory.json>

The rights tool reproduces that inventory exactly from committed Python
and npm lock/project declarations and compares every byte to its
independent pin. It reads the bounded committed tree inventory (ordinary
tracked blobs, no raw market files), not uncommitted files. It verifies the
registered committed conservative source-policy JSON digest, and checks
root license and notice filename presence plus declared root project
metadata. A root LICENSE/COPYING/LICENCE filename is distinct from an
actual applicable copyright grant; NOTICE/COPYRIGHT files are separately
reported. The Python project metadata may declare a label (e.g. MIT)
even if the root license file is absent. Report both facts, without
claiming that the label alone establishes the copyright grant,
distribution scope or authority. This tool does not insert, assign, edit
or verify license text.

## Dependency metadata rules

The existing declared inventory covers fixed Python 3.12 platform
profiles and npm lock paths (not a complete installed build SBOM).
For each declared Python name/version, consult only its already installed
distribution metadata. No package import, license file reading, unrelated
installed package enumeration, environment variables, path/author/contact
metadata or dependency downloads. A missing distribution, nonexact
local build or version mismatch leaves declared-version license metadata
unavailable rather than transferring an installed license label to a
different declared artifact. Exact version equality does not authenticate
the wheel or its contents.

Read only Python License-Expression, legacy License and License
classifiers. npm evidence is the license field declared in the exact
committed lock, not an installed npm package or verified tarball.
Recognize a bounded set of exact labels and explicit legacy aliases:
permissive, weak copyleft, strong copyleft, network copyleft, explicit
proprietary/restricted, explicit no-license, noncommercial, dedication
and content attribution families. A recognized label is a routing hint,
not a determination of duties, exception applicability or compatibility.
A compound AND/OR/WITH expression or exception is separately flagged;
tokens are recognized conservatively, not parsed into obligations, and
unknown atoms remain unresolved. Conflicting labels and ambiguous
families are separately routed. Raw unrecognized/free-text license strings
are withheld (including long license text); only controlled labels and
categorical evidence are exported. Metadata missing is distinct from
explicit no-license and explicit proprietary labels.

Component counts represent declared dependency versions or npm lock
positions, not unique actual runtime artifacts. Recognized label flag
counts are nonexclusive, so their sum can exceed component totals;
routing-state counts are mutually exclusive. Unreported/unknown labels
are not treated as permissive. A count of zero for a class means no such
recognized label in admitted metadata, not proof no such requirement
exists in the actual distribution.

## Local review

Choose a new local output directory outside checkout or under ignored
artifacts. Create and record the independent private proof pin:

    python scripts/review_source_rights.py create --repo <trusted-local-repo> --revision <exact-commit> --inventory <inventory.json> --inventory-sha256 <recorded-inventory-pin> --directory <fresh-output-directory>

The default result is a redacted HTML/JSON aggregate preview and separate
PRIVATE-review-proof.json containing source/inventory/metadata commitments.
The preview has no package names, installed paths, commit hash, raw
license texts, personal metadata or external links. Do not externally
share any output without independent rights and audience review.

If the reviewer needs specific component names and controlled evidence
labels to investigate, add the explicit --include-private-details
option. This creates PRIVATE-dependency-details.json with declared
dependency/component references, declared/installed version metadata,
controlled label flags, source status and root legal-file commitments.
It does not expose free-text raw licenses, contact/author fields or
machine identifiers. Retain it locally; do not accidentally include
it in a distribution bundle. The private proof always binds the sanitized
metadata aggregate and exact preview; it binds the detail file only
when opted in.

Verify the original output using the same independent source/inventory
pins and detail option:

    python scripts/review_source_rights.py verify --repo <trusted-local-repo> --revision <exact-commit> --inventory <inventory.json> --inventory-sha256 <recorded-inventory-pin> --directory <existing-output-directory> --expected-private-proof-sha256 <recorded-proof-pin>

Use exact matching installed metadata environment for repeat verification.
If package metadata or installed versions change, the prior proof should
fail; create a fresh review rather than silently updating the evidence.
The tool writes fresh no-overwrite files, with private proof last after
readback, and verifies exact inventory/recomposed bytes. Partial files
from I/O failure are not verified; preserve locally and rerun to a fresh
output.

## What to resolve next

Confirm copyright ownership and the actual project license/grant text;
review exact distribution artifacts and package-specific upstream
license/notice materials and any exceptional terms using authorized
sources; resolve missing/mismatched dependency metadata; separately
review any copyleft, proprietary, noncommercial and compound labels with
qualified advice as appropriate. Investigate actual data-provider terms
and redistribution rights; the registered source policy is conservative
routing, not permission. Review deployment, security and customer
contracts independently. No flag, pass count, recognized permissive
label, or verified receipt authorizes release or commercial distribution.
