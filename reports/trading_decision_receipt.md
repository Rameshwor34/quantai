# Trading Desk local decision evidence

The Trading Desk can produce a versioned browser-local JSON receipt for the
current hypothetical review. It preserves the declared ticket, source kind
(fictional demo or user-declared), optional venue/source labels, quote event
and optional capture clocks, review device time, declared depth, arithmetic
outcomes, blocking issues and match scenario. Integer cents and units are
encoded as decimal strings. Missing capture time is not inferred.

A snapshot is taken from the visible review at the time of explicit download.
It is not an order instruction, trade record, authentication token or broker
acknowledgment. No data is submitted or stored automatically. The JSON
contains the declared symbol, prices, cash and units; treat it as private and
share only with authorized reviewers. Do not enter account identifiers or
credentials.

Import validates the bounded 16 KiB UTF-8 document, exact field schema,
canonical bytes and SHA-256. It recomputes the decision and match using
the recorded time rather than today's clock. This is appropriate for
historical decision replay but not for an executable ticket or current quote
freshness. Imported receipts never populate the order inputs or change
account state. An attacker who can rewrite both input and digest can create
another internally consistent receipt: authenticity, identity, authorization,
external venue/session rules and market truth remain unresolved.

Fictional demo receipts remain fictional even when edited. Venue/source
labels and timestamps are self-declared. Capture ordering is checked only
when supplied; device and exchange clocks are not independently synchronized.
The receipt format is versioned and will reject incompatible implementations
rather than silently changing financial semantics. Before a production
workflow, independently verify quote/data rights, security master, clock
synchronization, broker account identity, settlement, permissions, signed
intent, reconciliation and user-controlled execution.
