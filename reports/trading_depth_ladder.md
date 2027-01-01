# Declared price-ladder comparison

Trading Desk supports a separate one-snapshot scenario with at most 20
explicit opposing levels. It requires a valid local ticket, the first level
equal to its declared best opposing quote, strictly worsening distinct
prices, valid ticks, and nonnegative whole-unit depth at every level.
Zero depth is explicit; a blank or invalid level blocks the scenario.

For each price within the limit, the modeled allocation is the smaller of
remaining quantity and the level size rounded down to a whole lot. A
marketable buy consumes asks in increasing price order; a sell consumes
bids in decreasing price order. No quantity beyond declared depth is
assumed. The principal is the exact sum of integer-cent price times units.
The fee is one fixed charge on any nonzero match plus the aggregate
percentage charge rounded upward to a cent. This is not a per-execution
or per-venue fee schedule. Cash and available inventory remain constrained;
sales do not replenish settled cash and purchases do not replenish
available units. A better sell price may increase fees, so the full-limit
sell estimate is not an upper bound.

Modeled improvement is matched quantity times the limit minus matched
principal for buys, and the reverse for sells. This is a pre-fee
comparison with the limit only, not realized price improvement against a
market benchmark. The top-price-only comparator uses the same intent and
first declared level; additional modeled units measure the difference
under the two stipulated depth models, not observed execution quality.

No real book, amendments, queue position, price-time priority, hidden
liquidity, latency, competing interest, settlement or actual fills are
established. The ladder is outside the existing v1 receipt; it has no
durable lifecycle and does not change holdings. The next research gate is
a separate versioned ladder evidence receipt and an independently observed
authorized execution comparison, without rewriting v1 receipt semantics.
