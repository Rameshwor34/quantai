# Local immediate-or-cancel paper rehearsal

The Trading Desk can stage one immutable declared ticket and depth ladder
in browser memory. It is not a broker order, not the existing pinned
Paper Lab receipt, and not a persistent portfolio simulator.

- Staging requires local ticket checks and a valid price ladder. The
  rehearsal expires on a declared device-clock lifetime of 1–300 seconds.
  For a buy it reserves limit principal plus rounded aggregate fee. For
  a sell it reserves units plus a cash fee computed at the greater of
  limit and declared best bid. This avoids treating sale proceeds as
  settled cash or underestimating the stipulated fee at a better bid.
- The user may explicitly model one immediate match on the frozen
  snapshot, cancel the rehearsal, or allow expiry. Match rechecks quote
  freshness, ticket validity, the original ordered ladder, and reserve
  sufficiency. The unmatched remainder closes rather than waiting for an
  unknown second snapshot. No later quotes, queue or time priority are
  inferred.
- Terminal states reject repeated match/cancel attempts; backward device
  clocks do not change state. Expiry takes precedence at its boundary.
  The reserve difference between initial reserve and modeled spent
  resources is released, with no effect on any real or other simulated
  account. Settlement exclusions remain intact.
- Each session shows at most two ordered events: stage and terminal
  transition. Editing the live ladder does not mutate the frozen one;
  editing the ticket or leaving the page discards the session. This is
  not durable/idempotent across tabs, reloads, or processes. There is no
  account concurrency, partial settlement, multi-snapshot execution,
  cancel/replace race, or broker acknowledgment.

The existing offline Paper Lab is a pinned richer lifecycle replay.
This browser rehearsal does not modify that fixture or assert parity with
its engine. A future authorized paper/sandbox bridge must reconcile
identities, exact reservations over concurrent orders, observed fills,
terminal states and settlement before real user-controlled execution.
