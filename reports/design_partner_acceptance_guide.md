# Offline design-partner acceptance rehearsal

## Purpose and boundaries

Use this local workflow to rehearse four separate customer-controlled tasks:
paired NAV returns, exact reconciliation of reported executed fills, marked
fixed long-only portfolio valuation, and explicitly prescribed portfolio price
and FX sensitivity. It also runs the native original-source stress reviewer
in both JSON and static HTML. These are not linked accounts or matched
periods: the kit does not reconcile ledger balances against NAV or valuation,
and does not infer any independent price, broker execution, or trade signal.
No live orders, network, credentials or paid dependency is needed.

The generated demo is a functional witness, not an actual customer, sale,
market performance claim, willingness-to-pay result or compliance approval.
The local manifest mode accepts self-declared source classes and explicit
pins but does not authenticate them. Native aggregate receipts may reveal
financial metrics: retain locally; review and obtain permission before sharing.
The top-level completion manifest includes source commitments and categorical
status, but no account, source filename, dates, amounts or instrument IDs.

## Generated rehearsal (no inputs to prepare)

From repository root, with the project environment active:

    python scripts/run_design_partner_acceptance.py run --generated-demo --directory artifacts/acceptance-a

Create the ignored artifacts directory if absent. Output directories must be
fresh. Record the CLI's completion SHA-256 separately. Recompute with:

    python scripts/run_design_partner_acceptance.py verify --generated-demo --directory artifacts/acceptance-a --expected-completion-sha256 <recorded-sha>

Run again into a second fresh directory. On a compatible runtime all seven
files must be identical; do not compare elapsed seconds. The generated mode
admits the exact independently pinned checked-in fixture bytes. A changed
fixture, including newline conversion, is deliberately rejected.

The deterministic completion includes four statuses and six output file
commitments. The separate operational observation is wall-clock elapsed
seconds for the command including local I/O; it is not a speed target, service
level, benchmark against competing products, or customer savings.

## Private source mode

Only use data you own or have explicit authorization to process. Create a
local folder outside the checkout (or within ignored data/artifacts), place
four JSON files next to the input manifest, and record all SHA-256 values
independently. Use the source schemas documented in the existing paired
equity curve, executed fill, private portfolio and private stress guides.
A local manifest has exactly these fields, replacing example pins with
actual lower-case 64-character SHA-256 strings:

    {
      "schema": "quantai-design-partner-input-v1",
      "sources": {
        "nav": {"file":"nav.json","sha256":"<pin>","source_class":"unknown-source"},
        "ledger": {"file":"ledger.json","sha256":"<pin>","source_class":"unknown-source"},
        "portfolio": {"file":"portfolio.json","sha256":"<pin>","source_class":"customer-rights-required"},
        "scenarios": {"file":"scenarios.json","sha256":"<pin>","source_class":"customer-rights-required"}
      }
    }

The only classes are unknown-source, customer-rights-required and
synthetic-fixture. No one can declare commercial clearance through this
manifest. No filenames outside the sibling directory, symbolic/reparse
paths, reused digests or unbounded input are admitted. The four tables have
the native byte limits (512 KiB, 1 MiB, portfolio bound, 256 KiB respectively);
the manifest is at most 8 KiB. Read and pin the manifest separately before
starting. Local mode never upgrades itself into the checked-in generated demo.

    python scripts/run_design_partner_acceptance.py run --manifest <local-manifest> --expected-manifest-sha256 <recorded-input-pin> --directory <fresh-local-output-dir>

    python scripts/run_design_partner_acceptance.py verify --manifest <local-manifest> --expected-manifest-sha256 <recorded-input-pin> --directory <existing-output-dir> --expected-completion-sha256 <recorded-output-pin>

## Acceptance and failure handling

Check the categorical gate separately from verified file identity. A
supported_arithmetic_pass means all four native arithmetic workflows
completed with matched declared ledger snapshots, a complete valuation and
stress sensitivity; no source authenticity or account linkage is asserted.
A withheld_or_mismatch result is a successful trustworthy report of a NAV
gap, a declared snapshot mismatch, or incomplete valuation/stress, not a
successful customer acceptance. Inspect the native categorical status first
and privately resolve missing/unmatched or contradictory source data.

Malformed or mutated source data fails before directory creation. File
creation is no-overwrite; native outputs are written and re-read first,
then the completion manifest is written last and the exact inventory re-read.
I/O failures may leave a partial directory; preserve it for local diagnosis.
Never treat presence of a directory or completion file alone as success:
verify against the original independent pins and exact inventory. Retry into a
fresh directory only; the tool never deletes or repairs partial files.

## Generated acceptance witness

Independent hand checks on the generated data: starting/ending paired NAV
implies strategy return -19/250 and benchmark return 49/5000; reported cash
reconciliation is 1000-50+15-0.3=964.7; three inventory balances match.
Fixed-basket baseline is 20700 base minor units. The three hypothetical
scenario changes are 0, -3857/10 and 11650 base minor units. These separate
fixtures are not one actual account. The generated acceptance JSON hashes
the exact native outputs without disclosing the values in the manifest.

Potential design-partner acceptance conversation: ask whether the four
supported formats match the user's existing exports; have them review data
ownership, local handling and missingness; let the user choose whether to
test independently on authorized private inputs. Record actual workflow fit,
time and willingness to pay only if separately observed and permitted.
Nothing in this kit records customer adoption or projects a valuation.
