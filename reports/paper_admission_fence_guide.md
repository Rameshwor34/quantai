# Offline generated admission-fence evidence (M1993–2000)

Prior M1497 transport sandbox handles command IDs, M1680 compares source sessions and failover, M1753 acceptance examines exposure gates, M1960 chains historical evidence. This distinct module models local writer-epoch fencing around a restored identity registry after a crash, with immutable client/logical identity reservation and a separate source acknowledgement clock. It deliberately has no financial order payload, broker, transport, execution, positions, cash or account access. Reservations are only fictional local identifier records; no actual or simulated order is emitted.

| Milestone | Acceptance and relevance |
|---|---|
| M1993 | Strict bounded, pinned generated tape with explicit local ordinals, observation/source clocks and identity commitment fields. Audit replay scope. |
| M1994 | Immutable client and logical intent mapping, exact duplicate identity reservation idempotent, changed same client quarantined, second client for same logical intent refused, terminal state cannot release identity. Duplicate prevention. |
| M1995 | Monotonic writer epochs and exact previous checkpoint commitment; old writer refuses and new writer invalidates old coverage. Failed checkpoint/epoch is not accepted. Crash-restart concurrency witness, not a distributed lock. |
| M1996 | Timeout retains identity and unknown state; delayed source acknowledgement may be observed across local writer epochs but cannot grant writer authority; source versions exact and contiguous, prior exact redelivery idempotent, conflicting terminal/version/unknown identity quarantined. |
| M1997 | Explicit current-epoch registry coverage must contain the exact registered identity set, known source observation for each, bounded source age and no regressed coverage. Complete coverage cannot clear pending/open or conflicting identity. |
| M1998 | Independent uninterrupted and checkpoint/restored suffix traces/state must match exactly. This is an in-memory generated witness and not a durable filesystem/database, transaction or recovery service. |
| M1999 | Independently recompute prior M1960 evidence-chain receipt from all pinned sources. Even if local identity conditions pass, historical-only evidence and outstanding revision mean submission review remains withheld; no actual or simulated order or operational execution authority. |
| M2000 | Deterministic aggregate-only bounded receipt with independent verification, exclusive output, twelve focused tests including tampered checkpoint, stale and ambiguous states, duplicate after terminal, missing version, incomplete coverage and changed historical receipt. |

Generated 33-event tape: at checkpoint 6 a single identity is timeout-unknown; writer epoch 2 takes over via exact checkpoint commitment. Old writer and alternate client ID fail; same ID/payload is idempotent. Late ACK remains open and does not clear the gate, explicit terminal/canceled later permits local identity review only. The next identity receives delayed terminal rejection. A wrong-commitment takeover fails, contradictory terminal/version and unmatched source evidence quarantine identities; freshness expires. Final 2 reserved client/logical IDs, 3 quarantined identities, two terminal source claims retained only diagnostically. Three local reviews (3, 18, 26) meet local conditions; six others withheld; every one has submission_authorized=false because the independently rederived historical statement chain does not establish current account reconciliation. No automatic clearing, retry, cancel, fill, rerouting, registration on a broker, network, credentials, real data or paid dependency.

Run from repository root using existing local Python:

    python -I -B scripts/audit_paper_admission_fence.py run --fixture scripts/fixtures/paper_admission_fence.json --expected-fixture-sha256 c599fe714f50db6bd2b12af425a291bbdf3217856354b572a8a6c2f0b974d5b7 --chain-plan scripts/fixtures/paper_evidence_chain_plan.json --expected-chain-plan-sha256 a334529fa4bbb99bd25aaffe44f6cff5c76fb522d79a16ce7f0df1c81c4aca6a --source-dir scripts/fixtures --out admission.fence.receipt.json

Verify the same source inputs and pins, use verify instead of run, replace --out with --receipt and --expected-receipt-sha256. A fixture hash is not a signature or external provenance. All records generated exclusively for this test.
