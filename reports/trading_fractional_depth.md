# Fractional displayed-depth and rounding sensitivity

The separate fractional spot panel can now evaluate a hypothetical
opposing ladder of at most 20 explicit levels, in strictly worsening
price order with first level matching the declared best opposing quote.
Prices must be on the declared tick. Each visible quantity is rounded
down to the base step before taking the smaller of available quantity
and remaining requested quantity; prices outside the limit are ignored.
No missing quantity is imputed. Unknown is not zero.

For each matched level i, exact gross quote atoms are n_i / d, with the
same denominator from declared base and price scales. The aggregate model
first sums n_i and then rounds gross upward for buys, downward for sells;
variable fee rounds upward from aggregate exact gross, plus one fixed fee.
The comparison model rounds gross and variable fee separately for each
matched level and then adds the same one fixed fee. This isolates grouping
and settlement rounding; it is not a per-execution brokerage schedule.
Both operate on identical matched allocations, not different liquidity.
For a buy the incremental cost is alternate gross plus fee minus
aggregate gross plus fee. For a sell it is aggregate net gross less
alternate net gross. No unsettled proceeds are credited to available quote.

Exact aggregate matched notional exceeding the declared cap is withheld.
A partial match may fall below the original whole-order minimum; it is
flagged, not represented as venue acceptance. A match below one quote
settlement atom is withheld. An alternate negative quote balance is a
cost-sensitivity warning, not an approved account outcome. A real order
book could have different fee denomination, rounding, minimum partial
execution, maker/taker pricing, cancellation, queue and hidden liquidity.
No live source, transmission, settlement, or portfolio mutation exists.

The [matched two-venue comparison](trading_venue_comparison.md) extends this model to independently declared scenarios without routing. The user-declared fractional ticket model remains separate from the USD
whole-unit paper rehearsal and prior receipts. Future comparison with
authorized actual fills must independently establish instrument metadata,
entitlements, source clocks and account identities.
