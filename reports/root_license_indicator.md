# Current root-license indicators in source preflight and package verification

The prior v1 source-package manifest used a root filename-prefix test
(`LICENSE` or `COPYING`) for its `license_file_present` field. As an
example, a generated `LICENSED_FEATURES.md` or `LICENSE-README.md` would
set that old bit despite not matching a conservative convention for a
root license file. The old repository release preflight had a different
four-name exact check and an empty file could suppress its missing-license
warning. These conflicting indicators could be mistaken for clearance.

Current **verified output**, from both `verify_research_release.py` and
`build_public_source_package.py verify` (also the build command's immediate
verified summary), now uses the same bounded root-text indicator.
Conventional root candidates are exact case-insensitive basenames
`LICENSE`, `LICENCE`, or `COPYING` with no suffix or a single
`.txt`, `.md`, or `.rst` suffix. This narrow naming convention is not
an exhaustive list of legally meaningful filenames. Nested paths and
nonconventional prefix lookalikes are not counted. The latter are reported
as **lookalike filenames**, not license text.

Only conventional root candidates up to one MiB are read. Blank,
non-UTF-8 and control-byte content are marked separately; an oversized
candidate is not read. Exact candidate byte counts and SHA-256 commitments
are provided without copying the text. A nonblank UTF-8 file is only a
**text candidate present, unreviewed**. It is not parsed as license terms
and does not establish an applicable grant. This includes a file with
the exact conventional name that contains arbitrary placeholder text.

The legacy v1 manifest bytes, hash and filename-prefix computation are
**intentionally unchanged** so older exact source archives and extraction
markers remain reproducible. The current verified package summary labels
the old value as `legacy_manifest_license_prefix_indicator`. In both
current verified outputs, `license_file_present` means an admitted
conventional nonblank root text candidate; `root_license_indicator`
separately distinguishes filename presence, text status, exact candidate
commitments and warnings. Consumers must not use either boolean as
commercial readiness. Explicit top-level
`commercial_distribution_authorized`, `release_authorized` and
`legal_clearance` are always false, including when candidate text exists.
Data and derived-material rights remain a separate unresolved question.
No license terms, legal grant, notices, owner decision, repository
visibility, or permissions are changed.

## Actual preserved archive check, 2026-12-26

The already independently pinned M2600 source archive for revision
`cfef44906081f482399c09091abc7791266f6b2c` was reopened with existing ZIP
SHA-256 `84b2a8e417425a09a857302d3cbc802cd804969df85e755b5913b8e9e22cdfff` and
inventory SHA-256 `d5b051f114f74ce8df9f056b75aafa6c648e2ff2af4d6113798bc8eb8a50711c`.
Two exact local paired observations (verified package summary plus committed
source release preflight) were identical, 3431 bytes,
SHA-256 `027694cc248972076268d456b6810bf6e59ae7b302d4691741f9e86972fad8d6`.
Both classify absent conventional root license candidates, and the prior
archive's legacy manifest bit remains false. No original archive, marker,
prior source receipt or historical source commitment changed.

Generated adverse cases demonstrate legacy prefix false positives,
nested and nonconventional names, empty/blank text, binary bytes,
oversize refusal, case-insensitive recognized names and exact source
vs dirty checkout independence. Positive candidate-text cases retain
all no-clearance warnings. This is a technical presentation correction,
not legal advice, permission, licensing approval, or a release.
