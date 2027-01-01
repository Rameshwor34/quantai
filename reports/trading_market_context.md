# Declared market and account qualification

The Trading Desk now has a separate local context review. It is neither
quote acquisition, an exchange calendar, a broker integration nor account
verification. The ticket still uses the narrow cash-equity USD whole-unit
model. No current market claim is inferred from a demo or historical data.

Market declarations require exact instrument and venue labels, explicit
continuous session, a self-declared real-time classification, review-use
rights, and a real UTC context observation timestamp within a user-chosen
1 to 3,600 second age bound. The observation cannot predate the quote event.
Unknown, delayed, closed, auction, halted, historical and fictional inputs
are withheld from the current-context check. These are declarations, not
market truth. Even a consistent declaration cannot authorize execution.

The account review reconciles only stipulated same-currency, same-label
aggregate amounts. Available settled cash is settled cash minus disjoint
reserved and restricted settled cash; available units are settled units
minus disjoint reserved and restricted settled units. Unsettled incoming
cash and units are explicit but never included in available resources.
Missing fields, overlaps, excessive restrictions, future/stale observation
times and difference versus the ticket withhold consistency. Gross
liabilities, margin, borrowing, multicurrency conversion, unsettled
outgoing obligations not included in reserves, and account-specific
settlement rules are not implemented. No independent account state exists.

Current qualification is a conjunction of local ticket arithmetic, declared
market context and declared resource reconciliation. It is intentionally
not an eligibility, permissions or authentication assertion. No user
access keys, account numbers, external requests, order submissions,
retention or data export are used. Context is not in existing receipts;
future schema versions need to bind source identity, clocks and rights
without changing earlier receipt semantics.

A real bridge must use authorized read-only credentials stored only in a
reviewed server boundary, establish exact account/instrument identity,
observation and receipt clocks, entitlement, settlement and reservations,
then reconcile independently before enabling any user-controlled execution.
