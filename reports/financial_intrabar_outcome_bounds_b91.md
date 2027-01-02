# B91 — Q107: intrabar ambiguity and event-order examination

The original audit Q107 (PDF page 18) identifies that daily OHLCV does not determine
the sequence of intraday stop and limit triggers. It asks for event data where available
and interval ambiguity otherwise. Existing private OHLCV admission and cash-funded
execution lanes do not resolve that sequence. This additive fictional lane does not
alter a historic campaign, its returns, backtest assumptions, or production order path.

## Explicit model and information boundary

The input is a single opening **fictional long position**, integer positive prices in minor
currency units per unit and an exact integer number of units. Basis is a stipulated accounting
basis, not assumed to equal bar open. The protective threshold is strictly below the target;
both thresholds and position must be stipulated at a decision clock strictly before the bar.
Require coherent OHLC, a strictly advancing bar, outcome availability at or after bar end
and no later than evaluation. These are declared integer clocks, not proof of historical access.

This simplified price-trigger model treats the first observed print at or below the stop as
an immediate modeled disposition at that observed print; the first observed print at
or above the target as a modeled disposition at the **fixed limit** (no assumed price
improvement, even for an opening gap). It applies a fixed per-unit exit fee once. A position
with neither event stays open, is marked at close, and incurs no hypothetical exit fee.
Its mark-from-basis P&L is not a realized trade profit. Outputs are gross of other
friction, funding and tax; they are accounting bounds conditional on the stipulated trigger
and fee conventions, not actual executable price bounds. Quotes, order queue, spread,
liquidity, slippage, market impact, market access, borrow, partial fills, cancellation,
take-profit fill certainty, settlement and order placement are not established or modeled.
No real order, live execution, negative-price contract, short position or leverage.

## Bounds from the bar, without inventing an OHLC path

The first print is the open; if it already triggers either threshold, it takes precedence
over every later print. An opening gap through the stop is modeled at the open, not at the
more favorable stop threshold. A gap above the target keeps the conservative fixed limit
convention. Otherwise the open is strictly between the thresholds:

- If low reaches/passes the stop, the first triggering print can be as low as the low;
  an observed print at the threshold is also consistent with the bar. No continuous price
  path is assumed. The modeled stop-disposition value interval is [low, stop].
- If high reaches/passes the target, target-first is feasible. Its value is the fixed
  target price by stipulation, not an actual fill guarantee.
- If both excursions occur, either first-trigger order can be consistent with the same OHLC.
  Construct a path from the in-between open to either chosen triggering print, then reach
  both extrema and the observed close. There is no basis for choosing the favorable outcome.
- If neither occurs, mark the open position at close.

The result retains each possible outcome with its own price and P&L endpoints, plus the
overall min/max. This combined interval is an envelope, not a claim that all intermediate
P&L values occur. It separately flags uncertainty about first-trigger order and about the
price of the triggering stop print. Unknown liquidity is not replaced with a fictitious
optimistic intrabar path.

## Declared ordered events, when supplied

Optional caller-declared complete print tape: strictly contiguous sequence identity,
nondecreasing event times within the same bar, explicit availability no earlier than bar
end and no later than evaluation, plus exact equality between tape-derived first/max/min/last
and admitted OHLC. Equal event times need distinct ordered sequence identities; the
assistant does not invent their relative order. Missing completeness declaration, late tape,
unexpected sequence, wrong OHLC or invalid timestamp fail closed; no fallback to selecting a
preferred outcome. The first modeled trigger is now identifiable **conditional on that tape**.
The completeness declaration is not independently authenticated. Actual market fills remain
unverified even if a valid sequence is supplied. No real or licensed event tape was acquired.

## Generated results and independent exhaustive examination

Run:

```sh
python scripts/audit_intrabar_outcome_bounds.py --input scripts/fixtures/intrabar_outcome_bounds.synthetic.json
```

Example generated OHLC 100 / 112 / 88 / 104; prior stipulated basis 100, quantity 10,
stop 95, target 110, exit fee 1 per unit. Same bar permits a stop disposition in
[88,95], modeled P&L [-130,-60], or fixed target disposition 110, modeled P&L +90.
The overall conditional envelope [-130,+90] is not a single realized result. It remains
path-ambiguous. Two explicitly generated tapes with identical OHLC but different ordering
resolve to -130 or +90 respectively. A third tape with stop first at 95 resolves to -60.
Opening 90 resolves to -110, opening 112 resolves to +90 without price improvement.
A no-trigger bar closing 104 marks the position +40 and retains it without exit fee.

Independent exhaustive test enumerates all 15,625 sequences of six prints on a 5-price
integer grid; groups them into 105 distinct OHLC tuples and calculates first-trigger
outcomes using an independent path-scanning reference. Every outcome-specific minimum
and maximum, and every overall P&L endpoint, agrees with the analytic implementation.
Other tests cover boundary clocks, same-timestamp declared sequence order, wrong
or incomplete tape, threshold equality/open gap, cost monotonicity, stop-only price
ambiguity, fixed target-only convention, invalid bar/position and no-trigger marking.
CLI has bounded nonsymlink JSON input with duplicate-key and nonfinite rejection.
Generated stdout SHA-256 `96c2d9141cb6fa6787d3ac87a360d5dca6c6b7f042874c6c88d1b8a7aaf8f073`.

Q107 remains **partial** pending actual authorized event/quote evidence, order-book
reconciliation and integration into a separately predeclared costed study. This implements
the requested ambiguity fallback in an independent fictional research lane; no prior return
or public data artifact changes.

**68/68 distinct focused local cases passed**, comprising 38 new intrabar tests, four
existing financial execution tests and all 26 mandatory leakage tests, including LSTM.
No errors, failures or skips; 32.589 seconds. JUnit SHA-256
`05e3d702f72ecef8100b1900ff078c469eef6b61dc6b55a91551c8f36e71ebaf`.
Full repository Ruff clean. Exact public historical artifact diff against main is empty.
