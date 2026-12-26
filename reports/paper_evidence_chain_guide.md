# Generated execution evidence chain (M1953–1960)

A redacted, independently recomputed evidence pack for operational review, not another simulator or actual execution authority. It bridges existing M1768 status snapshots, M1840 explicit activity import, M1880 capture windows and M1920 revisions. The original neutral order timeline and generated native simulation remain their own independently pinned predecessor evidence. All sources are synthetic fixtures only.

| Milestone | Acceptance / value |
|---|---|
| M1953 | Bounded canonical chain plan with eight source file pins and six independent expected receipt body pins. Portable dependency manifest. |
| M1954 | Load each source through its existing bounded strict parser, independently rederive all four upstream receipts against the local source inputs, reject a changed expected body pin even when a replacement plan is rehashed. |
| M1955 | Explicitly link the same source identity, prior-window identity and predecessor receipt edges; no silent source substitution between status, activity, windows, revision. |
| M1956 | Require exact UTC capture/review chronology, full final capture horizon and revision later than the historical review. Earlier pending and unknown capture evidence stays represented. |
| M1957 | Five separate evidence gates: order identity, explicit fill and fee scope, order/quantity equality, prior ledger commitment agreement, and final complete window coverage. No financial recalculation or pooled safety score. |
| M1958 | Historical generated reconciliation label conditional on all gates; never promote it to a current account claim. Later revision with conflicts/corrections requires renewed review and withholds current reconciliation. |
| M1959 | Redacted aggregate-only normalized stage records with explicit known/negative/unknown evidence, source scope, clocks and predecessor digest links. No raw source order IDs, positions or cash values emitted. |
| M1960 | Exact bounded local receipt, exclusive new output, independently verified reproducibility; hand and adversarial checks for source substitution, capture mismatch, ledger/quantity mismatch, incomplete fee/status, body digest change and tampering. |

The fixture demonstrates eight matched generated order snapshots and six explicit activity deltas covering nine shares; all five historical gates pass at the complete historical review. All seven capture windows remain visible, including two earlier activity pending cases, two earlier status pending cases, unknown status and late fee scope. This historical claim does not survive as a current statement reconciliation: the later revision reports a changed claim, absent prior claim, conflicting identity, and unsupported CORR/BUST notices. The pack carries no actual ledger values, computes no new accounting amounts, and authorizes no account operation, routing, real trades, broker access, or spending. There is no safety readiness score.

Run from repository root with the existing local Python environment:

    python -I -B scripts/audit_paper_evidence_chain.py run --plan scripts/fixtures/paper_evidence_chain_plan.json --expected-plan-sha256 a334529fa4bbb99bd25aaffe44f6cff5c76fb522d79a16ce7f0df1c81c4aca6a --status scripts/fixtures/paper_provider_readonly.json --activity scripts/fixtures/paper_activity_readonly.json --neutral scripts/fixtures/paper_neutral_export.json --signals scripts/fixtures/multi_paper_signals.json --quotes scripts/fixtures/multi_paper_quotes.json --windows-plan scripts/fixtures/paper_statement_windows.json --revision-plan scripts/fixtures/paper_statement_revision_plan.json --revision-capture scripts/fixtures/paper_statement_revision_capture.json --out evidence.chain.receipt.json

To verify use the same pinned plan and exact local sources, with verify instead of run and replace --out by --receipt and --expected-receipt-sha256. The chain plan's independently pinned hash commits all eight source file hashes and six upstream receipt-body hashes; the receipt is a deterministic generated witness, not a signature or third-party account attestation.
