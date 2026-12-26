# Wheel-specific rights boundary

A public source repository or Python wheel bearing a license metadata label
does not establish ownership, an applicable grant, permission to redistribute
third-party material, or authorization to ship. This tool addresses the
artifact-specific gap between the existing metadata-only source-rights
review and the local technical wheel witness.

Supply **independently retained** SHA-256 pins for the actual historical
wheel and its build receipt, and the exact source Git revision. The review
rechecks the wheel RECORD, exact committed module set/bytes, canonical
historical source archive and dependency lock identity against the old build
receipt. It checks the wheel's project identity and bounded license metadata
headers; duplicate and ambiguous headers/packaged notice basenames refuse.
The resulting receipt exposes recognized label categories and exact
source-declaration consistency, not raw text from unknown labels.

It separately matches recognized root license/notice files against actual
packaged notice bytes, lists unmatched or mismatched commitments, and counts
unresolved License-File header pointers. Root filename presence and exact
matching bytes do not establish a legal grant. The existing wheel file
allowlist excludes separate raw dataset files; it cannot rule out material
embedded in source or documentation, nor verify dependency license texts.
Source-data terms, derived products, redistribution, customer-data
permissions, dependencies and ownership require distinct review.

Optionally specify a **different exact candidate source revision**. Its root
file observations, Python metadata label, npm private declaration and source
data-rights policy identity are shown separately. No candidate wheel is
inferred, built or cleared from a prior package. No legal terms, license,
notice, repository visibility or distribution decision changes.

```powershell
python scripts/review_wheel_rights_boundary.py --repo . --revision <historical-revision> --wheel <wheel-file> --wheel-sha256 <wheel-pin> --package-receipt <old-receipt> --package-receipt-sha256 <receipt-pin> --candidate-revision <different-exact-revision> --write wheel-rights.json
# Repeat with --verify wheel-rights.json --receipt-sha256 <independent-pin> instead of --write.
```

## Actual historical artifact review, 2026-12-26

Two previously built byte-identical local wheels from exact source revision
`76215b3b67679c4d880c1eac63472cc634528046` were each independently reverified.
245,855 bytes; SHA-256
`09afb31e6e0a5088a56413036d54c64ae54b6ba4b44bc449e539176e9d97f468`.
The previously retained package receipt SHA-256 was
`14db1a24f33ecdcf5e61480ae602c8e6b37383d393bbf7526d7576bd68346324`.
Exact source module parity covered 79 modules; the canonical source archive
SHA-256 was `1c38a1248974eaea44b06e4a9de5465c3c3929c517ef796113ae0fe53dfa3711`.
The two rights-boundary reviews were identical, 4,044 bytes, SHA-256
`991fd674ad8662f730850cdfbc13f7f7834912220e378db4251ec6863fc8aa98`.

The artifact metadata has an exact legacy MIT *label*, matching source
project metadata. There are zero root license/notice files, zero packaged
license/notice files and zero License-File metadata headers. The historical
revision predates the later committed conservative commercial source policy.

The separate source-only candidate
`0bea885de93ba2f5b9c81f2cc4606f8b32055e3e` retains the MIT project
metadata label and npm private flag, with no root license/notice files.
It contains the exact registered commercial source policy, SHA-256
`aafd67994331e2ce2934cb2ade27deeb730b2e0bdedadd3bf63debdf4693207e`,
but no candidate wheel was supplied or verified. That policy is routing,
not proof of a grant or clearance for any data.

**External distribution and commercial release remain withheld.**
Establish contribution title and applicable rights through the existing
[rights decision kit](rights_decision_kit_guide.md), with explicit owner
decision and separate qualified rights review; review intended artifact
boundary, third-party obligations and separate source/derived-data terms.
Only afterward consider an exact new package and notice review. This is
a technical observation, not legal advice, compliance certification or
license recommendation. No build, install, network, publication or
commercial transaction was performed in this review.
