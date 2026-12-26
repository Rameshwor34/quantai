# Private browser Evidence Desk (M1217–1224)

The local/static `/evidence-desk/` route accepts the distinct aggregate browser envelopes produced by **Validate strategy**, **Validate forecasts**, and **Validate portfolio**, plus the exact pinned M1080 paper fixture receipt. This is a private receipt-review workflow, not original-input validation, native dossier v1/v2 admission, source lineage verification, a broker terminal or a commercial authorization.

## Import and verify

- Select the expected family, supply an expected lowercase file SHA-256 obtained through a separate trusted route, and choose or drop one local aggregate receipt. The browser checks the supplied pin exactly. It cannot establish that the supplied pin was independently produced or that it corresponds to the real world.
- At most five distinct receipts are retained. Each strategy browser receipt is at most 64 KiB; other families at most 128 KiB. Duplicate files, wrong family, native-format input outside the exact pinned Paper Lab receipt, malformed or noncanonical JSON, duplicate decoded field aliases, mismatched internal digest and inconsistent bounded summary identities are refused.
- The paper family requires the exact independently known M1080 aggregate file pin, not arbitrary native paper receipts. Browser envelope ingestion is separate from the native aggregate dossier commands: neither format is automatically translated.
- Limited checks include return coverage and fee status, forecast paired and label-support partitions/calibration counts/ECE and gap/skill/interval status, and portfolio exact reduced rationals, active/missing states, direct/anchor labels, whole NAV nulls, complete cash/positions, weights and denomination concentration. Browser reports do not contain the raw returns, probabilities, market data, FX factors, or original fixture needed to establish these values from source. A consistently forged aggregate re-sealed under a newly supplied matching pin can pass; these checks do not establish integrity against that scenario.

## Generated examples, review and export

The four-example set runs the existing generated strategy, forecast and portfolio fixtures locally and loads the already pinned offline paper receipt. The generated-demo browser file pins are computed locally for these examples, not independent attestations. Generated example counts are 6 paired return observations, 33 issued forecast rows with 27 paired support, one fixed basket snapshot, and 18 paper events. Different units remain separate; receipt counts are per family and no pooled observation count or cross-family score is calculated.

The redacted browser-only dossier envelope `quantai-private-browser-evidence-desk-envelope-v1` commits to a sorted-key ECMAScript JSON aggregate body. Each item is represented by a fresh ordinal, family, pin-match class, reported unit and count, paired-support count if relevant, limited check/status and source-recomputed=false. It excludes input/file digests, filenames, paths, original dates, currency names, instruments, rates, balances, probabilities, valuation amounts and market-performance metrics. The summary digest is of the redacted report, not of any raw receipt.

Unknown provenance, rights, underlying source computations, availability, performance, execution quality, security and regulatory eligibility remain explicit. All commercial release, data redistribution, model performance, valuation, actual orders and security clearance flags are **false**. Missing receipt families are reported. Receipt presence is not a substitute for missing evidence.

The route reads only local files, does not call a network or write persistent browser storage, and retains reduced in-memory receipt facts rather than raw contents. Clear all, remove individual items or navigate away to discard the desk; JavaScript memory is not a secure erasure guarantee. A redacted summary can still disclose research activity or counts, so review before sharing. Print/export is intentionally opt-in. No external deployment or real customer files are involved.

## Test

`node apps/web/tests/extension-web-v31.cjs` verifies six aggregate variants, 32 hostile pin/frame/family/reseal controls and duplicate/capacity guards. `pytest tests/test_private_evidence_desk_web_parity.py` independently exercises native summary validators using decoded synthetic browser bodies, and exact generated private portfolio body/hash parity. It does not claim source recomputation by Evidence Desk itself. The optional `--browser` mode exercises a built static route in local offline Chrome.
