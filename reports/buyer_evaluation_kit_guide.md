# Prospective buyer offline evaluation kit

## What it is

A narrow, fixed source snapshot for locally rehearsing the four
design-partner workflows (paired NAV, executed-fill reconciliation, fixed
portfolio valuation, stipulated stress and stress review). This is smaller
than the full public source package, which contains historical evidence,
and is not a wheel or a dependency installation. It has exactly 37 admitted
committed source files, including four explicitly generated JSON fixtures,
the relevant guide, conservative source policy, and CLI dependencies.
The generated evaluation scope notice and package manifest are also included.
No third-party historical raw or processed prices, market records, customer
records, model weights, external dependencies, .git, or credentials enter it.

This is a prospective design-partner rehearsal, not a customer contract,
commercial redistribution or permission to use the software. There is no
root license file admitted at the selected snapshot; absence is not a grant.
The builder intentionally rejects a later root LICENSE, COPYING or NOTICE
until the allowlist/rights policy is reviewed. Obtain separate rights and
product review before externally sharing the archive or selling anything.
No customer benefit, adoption, revenue, valuation, market performance or
execution capability is certified by this tool.

## Build from an independently trusted local commit

The trusted invoking checkout contains the builder; it is not itself bundled.
Use a complete 40-character lowercase commit hash from a separately trusted
local Git repository, not a branch name. Build exact committed bytes, not
working-tree state. The fixed path allowlist is explicit in the source.
Choose a fresh filename and an already existing local parent:

    python -I -S -B scripts/build_buyer_evaluation_kit.py build --repo <local-repo> --revision <trusted-commit> --archive <fresh-file.zip>

Record the CLI's archive SHA-256 independently. Repeat into another fresh
filename; ZIPs are stored, fixed timestamp, fixed mode, canonical inventory
and order. Byte identity is tested locally, not a universal promise about
different toolchain versions.

    python -I -S -B scripts/build_buyer_evaluation_kit.py verify --archive <file.zip> --expected-archive-sha256 <independent-archive-pin>

This verifies the exact deterministic archive envelope and file manifest.
It does NOT establish source authenticity, Git parity, executable safety or
permission based on the hash alone. Do not run code supplied by an untrusted
party even if they also supply a matching hash.

## Rehearse and verify extracted tree

Only the explicit rehearsal compares every admitted code/doc/fixture blob
against the separately trusted local commit before executing the fixed
generated acceptance script. This requires local Git at the trusted builder
but not in the extracted kit. It extracts validated entries individually
into a fresh directory, checks the full tree, and runs the generated
acceptance twice and verifies both runs with isolated Python
-I -S -B (no site packages, no dependency downloads or Git in the extracted tree).
Before running them, a separate scratch tree populated directly from the trusted
Git blobs produces and verifies a same-runtime native generated reference.
Independent exact hand oracles check the paired NAV endpoints, ledger cash and
inventory, baseline valuation and three scenario changes. Both extracted
runs must match all seven reference files exactly. The archived v1
reference hash is the historical Windows witness, not a requirement that
native binary64 log1p/expm1 implementations produce identical bytes on Linux.
A changed fixture, oracle, source dependency or same-runtime output fails closed.

    python -I -S -B scripts/build_buyer_evaluation_kit.py rehearse --repo <local-repo> --revision <trusted-commit> --archive <file.zip> --expected-archive-sha256 <independent-archive-pin> --directory <fresh-local-directory>

Record the returned rehearsal SHA independently. An independent verifier recomputes the reference solely from trusted Git
blobs in separate scratch and checks exact source parity, full extracted tree,
both native inventories and the exact same-runtime generated completion digest.
It never executes the extracted tree:

    python -I -S -B scripts/build_buyer_evaluation_kit.py verify-rehearsal --repo <local-repo> --revision <trusted-commit> --archive <file.zip> --expected-archive-sha256 <independent-archive-pin> --directory <existing-extraction> --expected-rehearsal-sha256 <independent-rehearsal-pin>

The completion marker is written last; any interrupted or failed extraction
can leave partial files and must not be considered verified. Do not overwrite
or repair an existing directory with the tool. Preserve it locally for
diagnosis and rerun into a fresh path. The verifier rejects extra or missing files/directories, tampered receipts
and changed source. It recomputes trusted source arithmetic and checks bytes,
not historical execution claims; historical extracted execution itself must
be observed through an actual rehearsal. A historical receipt can be exactly
verified only on a compatible runtime; never silently reseal an old receipt. Source and destination must be local
and trusted; the implementation does not defend against concurrent malicious
processes with the same filesystem privileges.

The supplied EVALUATION_SCOPE.md explains how to run the generated demo
directly after independent provenance/rights review. The extracted source
still contains its local workflow implementation, but this kit deliberately
executes only checked-in generated data. Do not upload private data or report
this as a real pilot. Use acceptance outcomes, format coverage and actual
customer observations only if separately measured and authorized.
