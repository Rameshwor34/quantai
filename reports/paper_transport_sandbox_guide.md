# Generated in-memory paper sandbox compatibility contract (M1497–1504)

This is a **transport protocol prerequisite**, not a broker adapter or live/paper brokerage capability. Only hand-planned generated wire frames in memory and an independently pinned synthetic neutral source export. No sockets, localhost listener, HTTP, websocket, credentials, URLs, endpoints, broker account, real order, live market data, actual execution, spend or network access. No real execution flag or external transport implemented. A downstream implementation would require its own provider-specific contract, authentication, regulatory and safety review, separately authorized access and testing; this witness proves none of those.

## Eight acceptance-tested milestones

| Milestone | Addition | Industry/research relevance |
|---|---|---|
| M1497 | Strict generated-only plan, bounded four frame types, exact independent export/signal/quote/native-receipt pins and source-receipt rederivation. | Reproducible neutral transport interoperability without external service dependency. |
| M1498 | In-memory command intent ledger with immutable command IDs and payload equality, distinct submit/cancel IDs for one order refused. | Idempotent retry discipline so ambiguous delivery cannot create duplicate synthetic intent. |
| M1499 | Explicit wire sequence and monotonic delivery clocks; source-sequence/digest and observation-time gates; duplicate source delivery nonmutating. | Separates local delivery order from source lifecycle, refuses future/altered/out-of-order evidence. |
| M1500 | Source submit must match prior exact intent and its clock; explicit source ack/reject/partial/executed/cancel/expiry state observed only from pinned events. | No inferred acceptance, fictitious fill or source outcome caused by a client action. |
| M1501 | Timeout ambiguity and same-ID retries; cancellation only against known accepted-open/partial state, never infer cancelled or rejected from timeout. | Clear ambiguous intent resolution and race-handling semantics. Terminal source evidence resolves local uncertainty but cannot prove cancel causality. |
| M1502 | Explicit contiguous recovery batch with all references validated before state commit; noncontiguous/digest/future/intent mismatch refuses the whole batch. | No partial recovery adoption or silently reordering source history. |
| M1503 | Exact prefix checkpoint recomposition and continuation equals uninterrupted trace; incomplete delivery full ledger null, complete neutral ledger exactly matches M1417. | Deterministic restart proof and independent financial accounting on known generated events. |
| M1504 | Bounded aggregate no-raw-ID receipt, source/trace digests, exclusive local output and pinned verification; 14 focused tests. | Portable, auditable regression evidence with no external network or sensitive actor/account material. |

## Contract

The only plan mode is `generated-in-memory-only`. Frames are `command`, `timeout`, `deliver`, and `recover`. The declared wire sequence is contiguous; delivery timestamps monotonically advance or stay equal by explicit sequence. Commands are local intent records, not transmitted. Submit includes a strict command identifier, order identifier, symbol, buy/sell side, integer lots, limit cents and TIF. Cancel includes distinct command identifier for an existing known open order. An exact retry of the same command ID/payload is idempotent even after timeout; reused command ID with changed payload, and separate command IDs proposing duplicate submit/cancel for the same order, are refused. Cancellation without known acceptance or after terminal state is refused. No retry dispatch, source selection or hidden order action occurs.

A timeout marks a pending command as ambiguous, not rejected or acknowledged. Repeated timeout preserves ambiguity. An explicit source submit must match the previously recorded submit intent, and its source observation clock cannot precede the original intent delivery clock. An explicit ACK/REJECT resolves submit uncertainty. The command is not declared cancelled because a cancel intent was recorded or timed out. A matching terminal lifecycle event can establish that order's observed terminal state and resolve local exposure uncertainty; this does not prove the attempted cancel caused it or that a provider even received the request. A redundant timeout after observed resolution is ignored.

Delivery frames reference exact pinned synthetic source sequence and canonical source record SHA-256. Source rows have explicitly declared contiguous local export sequence and simulated observation clocks; these assumptions are not a universal vendor protocol. A future source observation, unknown/digest-mismatched reference or out-of-order unseen row is refused. A precisely repeated known row is idempotent. Recovery must explicitly reference the next complete contiguous batch, maximum 32 rows. All rows must match pinned source and pass existing neutral lifecycle/ledger validation before any state adoption; if invalid, no partial commit. A later valid recovery can continue the known prefix. No missing record guessed, no source timestamps shifted, no sorting to repair gaps. Source contents remain unchanged.

Checkpoint is a digest commitment and aggregate at a declared earlier wire boundary; no mutable serialized state trusted. Recovery replays the original pinned prefix and compares the digest/trace before continuing the original suffix. The two in-memory paths equal uninterrupted output. This is deterministic prefix recomposition, not a durable database, actual crash-recovery guarantee, network timeout model, or transport-level exactly-once delivery guarantee. The export is a generated authoritative fixture, not proof of actual execution. Exact integer cash/fees/quantity audit is inherited from neutral export and compared independently; partial source coverage means complete ledger null.

## Actual generated witness

44 explicit wire frames, checkpoint at 36. At checkpoint 19 known source lifecycle rows, eight recorded intents (seven submit and one cancel), one ambiguous cancel, known-prefix cash 2,974¢, eight executed lots, full ledger null. Final all 24 source rows known, nine intent records (eight submit, one cancel), four explicit submit ACK, four explicit submit REJECT, one terminal observed but cause unknown, no unresolved timeout state. Two idempotent command retries, one source redelivery, two out-of-order source refusals and two successful contiguous recovery batches; one future source refusal, one digest mismatch, one conflicting command ID refusal, one distinct cancel ID refusal, one cancellation before known ACK refusal, one noncontiguous recovery refusal, two timeout ambiguity observations, one timeout after observed resolution ignored. The unchanged native source ledger has requested 19, accepted 11, executed nine, rejected eight, cancelled residual two, final cash 3,467¢, fee 18¢, ALPHA2/BETA1. No actual execution or broker data.

- Plan file SHA-256: `b24c49e6f3b73dfc65656434ad3d8bd8aee0ba2e9a5d828d8d0e38a73dc1de2a`
- Canonical plan body: `74fefb1ac17546ea2e444488b0069b31c4b06e4f5c09dc54b8d28a2f78d9f95c`
- Neutral source receipt rederived: `56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12`
- Two isolated `-I -B` CLI receipts byte-identical, 4,521 bytes, file SHA-256 `395f9777c3cfe63e19b5816505205bc107b1c4879bc5fcff62b3afa18143e675`
- Independently verified body SHA-256 `e4a3cf283c0529f4d95613050e62c8af2f99700b5a9b3cb9dcf08a7524a3912d`
- 14 focused tests passed, 1.19s; Ruff clean.

## Reproduce locally

```powershell
python -I -B scripts/audit_paper_transport.py run `
  --plan scripts/fixtures/paper_transport_sandbox_plan.json `
  --expected-plan-sha256 b24c49e6f3b73dfc65656434ad3d8bd8aee0ba2e9a5d828d8d0e38a73dc1de2a `
  --export scripts/fixtures/paper_neutral_export.json `
  --expected-export-sha256 fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb `
  --signals scripts/fixtures/multi_paper_signals.json `
  --expected-signals-sha256 67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d `
  --quotes scripts/fixtures/multi_paper_quotes.json `
  --expected-quotes-sha256 3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0 `
  --expected-paper-receipt-sha256 3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a `
  --out transport-new.json
```

Use the same pins, replace `run` with `verify`, and use `--receipt transport-new.json --expected-receipt-sha256 395f9777c3cfe63e19b5816505205bc107b1c4879bc5fcff62b3afa18143e675` instead of `--out` for independent exact re-verification. No existing output overwritten. No transport outside local process memory.
