# Generated multi-venue status reconciliation and uncertainty boundary (M1673–1680)

Existing M1497–1504 already tests single-source transport idempotency, out-of-order/future receipts, acknowledgement and cancellation ambiguity, and M1537–1544 covers single-source incident recovery. This distinct extension tests independent synthetic venue/session evidence, isolated ledgers and a hypothetical failover review boundary. No actual venue, broker, socket, credential, routing, real orders, fills, fees, live market or actual financial action. A manual-review eligibility label is never rerouting authorization, a recommendation, or an actual order.

## Eight acceptance-tested milestones

| Milestone | Addition | Research/industry relevance |
|---|---|---|
| M1673 | Strict pinned generated fixture, explicit venue/epoch namespace, independent symbol/cash account scope and global observed wire ordering. | Avoid conflating separate venue identities and states. |
| M1674 | Per-venue event-ID and sequence dedup; exact repeats nonmutating; unknown epoch/conflicting sequence or event claims quarantine that venue. | Prevent double accounting and contradictory source status silently overwriting evidence. |
| M1675 | Explicit source clock/arrival, future or out-of-order refusal, all-or-nothing contiguous recovery from declared prefix; contradiction quarantine persists. | Causal uncertainty boundary rather than sorting or guessing missing acknowledgement/fill/cancel. |
| M1676 | Explicit source watermark through exact contiguous known sequence/time and age; new source claim after watermark requires renewed evidence; late unique claim at/before prior complete watermark quarantines. | Distinguish known historical terminal state from fresh, confirmed source status. |
| M1677 | Independent isolated long-only ledger per venue and second explicit event/dedup arithmetic audit; separate requested/accepted/filled/rejected/open/closed quantities, cash, principal, fee, inventory. | No combining cash/positions or borrowing capacity across independent venues. |
| M1678 | Hypothetical failover review requires fresh complete status for both venues, confirmed source terminal/residual, unique logical intent across venues, target no unresolved known order, matching instrument and isolated principal/inventory feasibility. | Prevent re-routing on uncertainty or duplicate intent; no actual action, all conditions true only manual review. |
| M1679 | Fixed adversarial fixture exercises gap, recovery, source duplicate, future claim, same instrument/order ID across venues, logical-intent collision, expired watermark and contradictory ACK/REJECT; future append prefix invariant. | Tests what should and should not be known from local synthetic evidence. |
| M1680 | Bounded aggregate receipt, exact source pin, fresh output only, repeat verification and 13 focused tests. | Deterministic local audit handoff. |

## Contract

Venues are generated local namespaces with explicit epoch; source sequence and event ID scoped independently to each venue. Same local order/event IDs in distinct venues do not imply same logical order. Separate logical intent ID carried by explicit submit allows cross-venue duplicate-intent detection. No cross-venue funds or inventory transfer. Source observations have explicit market/source UTC clock no later than observed delivery clock; explicit wire sequence determines equal-time ordering. Exact duplicate deliveries do not alter known ledger. A gap or future claim remains unresolved until exact contiguous source rows delivered; all recovery batch events must validate before source prefix adoption, with no sorting or missing inference. A contradictory event ID/sequence, epoch, source-clock reversal, lifecycle/account contradiction or previously asserted complete watermark violated by late unique source claim taints only that venue for this fixed run; later claims cannot silently remove it.

Watermark is an explicit generated source assertion of complete known sequence through source time. It must agree with contiguous prefix, source highwater and monotone clock. It expires after declared three seconds, and new explicit event invalidates previous watermark. There is no trusted live stream or broker assertion. A terminal word in historical known prefix is not fresh confirmed status when watermark stale, gap present or contradiction tainted; review reports unknown and null confirmed residual. An exact known cash/holdings prefix may still be reported as prefix; current ledger-at-fresh-watermark is null in uncertainty. No inference that timed-out/unknown order is cancelled. Lifecycle quantities, explicit fill principal/fee and cash checked independently per venue; no quote-induced fill or inferred acknowledgement.

Review requires source and target independently fresh complete; source terminal confirmed (cancel/reject/expire/executed); logical intent occurs only at source, even a rejected duplicate intent elsewhere blocks conservative review; target has no known unresolved accepted/unacknowledged quantity, supports instrument, and independently has cash for residual limit notional or inventory for residual sell. This is a necessary historical principal/inventory check only, not sufficient execution/risk/fee/market authorization. If all pass and residual positive, manual-review eligibility; if residual zero no remaining intent; otherwise hold. Actual reroute authorization and actual order performed always false. No orders generated in response to review; every status row predeclared independently in fixture.

## Actual generated witness

Two generated namespaces each start fictional 1,000¢, both symbol A and local-order/ev-1 IDs (independent by venue). Primary submit four lots, two explicit partial fills of one lot each at 100¢ with 1¢ fee each; cancel terminal two unfilled lots. Secondary independent submit two lots, explicit completed fill at 50¢ with 2¢ fee. Source gap before primary terminal evidence leaves it unknown; explicit recovery rows4–5 resolves exact prefix. The six generated review frames:

| Wire | Evidence | Review result |
|---:|---|---|
| 9 | Primary cancel claim received over missing sequence4; exact source prefix incomplete. | Hold unknown; terminal and residual null. |
| 14 | Contiguous recovery4–5, fresh independent venue watermarks, primary cancel confirmed residual2, target independent resources sufficient. | Eligible for manual review only; no routing. |
| 19 | Secondary explicitly generated submit/reject for same logical intent, both fresh. | Hold duplicate logical intent; primary terminal still confirmed. |
| 20 | Both watermarks expired, no fresh confirmation. | Hold unknown; confirmed terminal/residual null. |
| 27 | Primary second intent ACK then conflicting REJECT of same event/sequence; later cancellation not adopted. | Hold unknown, primary tainted. |
| 28 | Query original primary intent after later source contradiction. | Prior historical cancel no longer current confirmed status, hold unknown. |

Final primary known prefix seven source rows, cash798¢, A2, fee2¢, known open2 and closed2; current complete ledger null due quarantine. Secondary five known source rows, cash898¢, A2, fee2¢, fresh complete watermark, no open/unacknowledged lots. Never combine these separate ledgers. Independent event/cash audit passed both. Cutoff before recovery exact prefix remains unchanged after future append. No market evidence or actual brokerage claim.

- Base read-only checkout 21840682b3a8049a47bb1d3db4d4f2d74c1d08a3
- Fixture file SHA-256 ccebd993a57efeb10abb858cc1d1b6962f3761c3726120269cf580e6b8d1fa91
- Canonical fixture body 52e165de3ac4fa755c4e98a45f9a29b7432ca74237a9abf63c8e7571ed82cebc
- Two isolated CLI outputs byte-identical 9,356 bytes, SHA-256 f5ba3ba2fc478064623f69bafd20799dd55ef8864a8ff78c44d12da5391b707e
- Independently verified body 0a80a9c41831e1fd7e474202a61e29b23c3d9182acab4331e347695a99047923
- 13 focused tests, 0.66s; Ruff clean.

## Local replay

```powershell
python -I -B scripts/audit_paper_status_reconciliation.py run `
  --fixture scripts/fixtures/paper_status_reconciliation.json `
  --expected-fixture-sha256 ccebd993a57efeb10abb858cc1d1b6962f3761c3726120269cf580e6b8d1fa91 `
  --out venue-status-new.json
```

Verify with same fixture/pin, replace run by verify and output with --receipt venue-status-new.json --expected-receipt-sha256 f5ba3ba2fc478064623f69bafd20799dd55ef8864a8ff78c44d12da5391b707e. No existing file overwrite, no actual source access or routing.
