# Generated non-atomic cancel/replace lineage review (M2425–2432)

Native paper engine supports submit, cancel and halt; existing provider status adapter explicitly excludes replacement lineage while transport sandbox supports submit/cancel. This separate module reviews a strict fictional non-atomic replace protocol from supplied observations only. It never emits a request, order, amendment, fill, acknowledgement or cancellation. It is not a venue protocol specification or a matching engine, and no price, fee, cash or queue data is used.

| Milestone | Acceptance / value |
|---|---|
| M2425 | Bounded canonical generated lifecycle tape with explicit event identities, source/observed clocks, contiguous local ordinals, as-of review cuts and independently pinned input. |
| M2426 | Distinguish root requested identity, explicit acknowledgement and externally supplied fill claims; source event must follow acknowledgement and not exceed active remainder. |
| M2427 | Non-atomic replace intent reserves a new successor identity but does not cancel or change predecessor quantity. Original remains active during pending intent, intervening supplied fill makes old replacement quantity stale; explicit rejection clears intent without cancel. |
| M2428 | Explicit predecessor terminal cancellation and exact residual required before successor ACK, matching intent and reserved successor ID, exact current residual, strictly later source and observed clock. Successor has its own acceptance clock, never inherited actual priority. |
| M2429 | Immutable identity reservation across rejected attempts and generations; exact duplicate idempotent, conflicting identity, premature/stale successor, fill after terminal or invalid reference quarantine affected scope without fabricating state. |
| M2430 | Exact root quantity partition: original requested = supplied filled + active/unacknowledged + terminal awaiting successor + final closed residual; transferred predecessor quantity counted once, including multi-generation test. |
| M2431 | Independently replay each as-of prefix and compare exact full prefix trace/state commitments; incomplete/tainted lineage conditional summary withheld. Aggregate bounded receipt, exclusive output, exact independent verification. |
| M2432 | Twelve targeted tests for replace race, stale residual, delayed/early ACK, wrong cancel residual, identity reuse, duplicate conflict, partial scope, two generations, receipt tamper and no actual order. |

Generated example root A requested10, first supplied fill3, pending replace7; further original fill2 leaves5 and makes pending7 stale. Explicit reject clears only replacement, no predecessor cancel. New intent5, explicit predecessor terminal residual5, then separately observed successor ACK5. The successor gets its own acceptance timestamp; supplied fill3 and final cancel remaining2 yield lineage 8 filled +2 final closed =10, never count predecessor transferred5 as closed. Exact duplicate successor ACK does not add another order. Separate root B requested6, pending replace6, successor ACK before known predecessor terminal is rejected/quarantined; later cancel does not silently clear that unknown status. Tests include stale7 successor after terminal5, and second generation transferring2 then supplied fill2, exact original requested10. No claims of actual queue priority, fill probability, trade or cash. All events fictional.

Run:

    python -I -B scripts/audit_paper_replace_lineage.py run --fixture scripts/fixtures/paper_replace_lineage.json --expected-fixture-sha256 62e79afeb144fb87406564532077c5709bcc8e5c7eb390f4664d2853bc5bcebe --out replace.lineage.receipt.json

Verify same source pin with verify and --receipt/--expected-receipt-sha256 instead of --out. No broker, credentials, actual order, real money, market data or network.
