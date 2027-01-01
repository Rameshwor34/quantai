# Matched two-venue execution comparison

This browser-local scenario compares two independently declared fractional
depth ladders under one identical economic intent. Venue A uses the
existing fractional ticket and ladder; Venue B declares its own bid, ask,
grid, fees, depth, cash, inventory, notional bounds and observation time.
Pair, side, quantity, limit and base/price/quote scales are shared exactly
as strings. Distinct venue labels are required. Matching ticker strings are
not proof of fungibility: the instrument and settlement convention must be
explicitly stipulated. No FX, custody conversion or capital transfers occur.

For user-declared inputs, both sources require self-declared review-use
rights. A fictional demo is never promoted to market evidence. Independent
observations must be individually fresh according to their ticket checks;
their absolute timestamp separation is constrained by an explicit
0–300 second skew tolerance. Device and venue clocks are not authenticated.
If either scenario is blocked, partial, unfilled, or below the declared
order minimum, net comparison is withheld. Full matched quantity must
agree at both venues; there is no split order or combined liquidity.

For buys, net comparative cost is aggregate modeled gross rounded upward
plus modeled quote fee. For sells, net comparative gross is aggregate
modeled gross rounded downward minus the modeled fee; it is not credited
to settled cash. A signed A-minus-B difference is reported only when all
local comparison gates agree. It is not an automatic venue preference,
routing instruction, best execution result or measured transaction cost.

Unknown market conditions, inaccessible venue balances, legal eligibility,
source entitlements, differing token settlement networks, price-time
priority, independent fill evidence, and real fees remain external gates.
A real comparative evaluation would preregister an authorized matched
intent sample and independent actual execution observations, explicitly
report missing coverage, and retain matched source identities and clocks.
