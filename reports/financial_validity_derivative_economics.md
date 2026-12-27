# Financial validity — modeled derivative, credit and funding economics

This independent offline extension responds to the economic-modeling portion of
Q044, Q050, Q052, Q058, Q061–Q072, Q076, Q078 and Q079 of the 320-item audit.
It complements B9's regular fixed-income valuation rather than replacing the
existing historical studies. The input scope is strictly
"stipulated_model_scenario": no real market quotes, fills, positions, collateral
or cash. These are not trading instructions, a recommendation, live/executable
pricing, an actual rate curve, regulatory margin, or commercial clearance.

## One local workflow

    python scripts/audit_derivative_economics.py --input scripts/fixtures/derivative_economics_scenario.json

This path produces one deterministic JSON record with input canonical SHA-256
and explicit convention-specific outputs. It does not write to a broker,
exchange, market-data API or external endpoint. Unknown/malformed fields fail;
stale option quotes, insufficient identified IV support and unmodeled expiry
settlement have explicit withheld status. The fixture is fictional and does not
represent historical or future market observations. Reports should remain
private unless actual data rights and release authorization are separately
established. No extra market-data purchase or acquisition.

### Option premium and risk

The European option benchmark uses continuous risk-free rate r, continuous
dividend yield q, ACT/365F T and annual volatility sigma:

    d1 = (log(S/K) + (r-q+sigma^2/2) T) / (sigma sqrt(T))
    d2 = d1 - sigma sqrt(T)
    call = S exp(-qT) N(d1) - K exp(-rT) N(d2)
    put = K exp(-rT) N(-d2) - S exp(-qT) N(-d1)

The price and frictionless European bounds are explicit; analytic delta/gamma,
vega per volatility percentage point, rho per 100 bp rate change and theta per
day of passage are stated in native premium currency per underlying unit.
Position amounts scale by signed contracts times units. Aggregate only on common
underlying, currency and valuation clock with the same supplied spot; no
cross-currency exposure netting. Exact simultaneous spot, volatility and rate
repricing is compared to the delta-gamma-vega-rho local approximation and its
residual, not mistaken for actual observed P&L. The scenario does not move time.

The American branch permits early exercise through a bounded CRR lattice and
reports same-tree European/American premiums at n and 2n steps to expose grid
effects. The finite-difference American risk figures use the fine tree and stated
bumps: spot +/-1%, volatility +/-1 percentage point, rate +/-10 bp, and one
elapsed day for theta where the model horizon remains positive. These are
grid-sensitive near exercise boundaries, not exact market Greeks. The tree
rejects invalid risk-neutral probabilities. No actual assignment or exercise
occurs; the prior expiry-only disposition evidence remains independent.

For a stipulated quote, require noncrossed bid/ask and separate ordered
source/observation/evaluation UTC clocks, maximum age, valuation-day match and
European no-arbitrage interval. European implied volatility at each endpoint
is a bracketed bisection solution within [0.01%, 300%] annual volatility,
with price-reconstruction check. Withhold stale or out-of-range/underidentified
endpoints; do not extrapolate. A midpoint is indicative, never asserted tradable.
No calibrated multi-strike surface, static-arbitrage chain cleaning, market
price discovery or term structure is claimed. American quotes are not inverted
using the European formula.

### FX forward/carry attribution

The quote direction is always base major currency units per foreign/local
unit. Stipulated continuously compounded rates over ACT/365F give covered
parity model forward F = S_open exp((r_base-r_local)T). The model sells a
fixed foreign notional N = opening_local_principal * supplied hedge_ratio
at maturity. For a local principal L and local total return R, the unhedged
ending base value is L(1+R)S_end and the modeled forward payoff is N(F-S_end).
Output separate opening-FX local P&L, principal FX translation, interaction,
forward carry N(F-S_open), forward spot offset N(S_open-S_end), and stipulated
terminal cost. These independently reconcile to hedged P&L. The denominator
is initial base asset value; not margin-adjusted or actual account return.
This does not assume a perfect hedge of unknown asset gains, apply a benchmark
reference quote as an executed price, or imply that rates were historically
observable or that covered parity held. No borrowing, collateral, mark-to-market
between opening and maturity or live FX integration.

### Futures roll and settlement model

Contracts declare underlying, currency shared across the modeled basket,
positive minor units per price tick and contract, expiry, last-trade date,
physical first notice or cash-settlement mode. Signed price ticks, including
negative marks, are supported and monetary reconciliation uses integers.
Daily held mark movement is:

    sum(q_previous * (settlement_now-settlement_previous) * cash_per_tick)

A stipulated signed position change at an expressly provided execution tick
adds delta_q * (settlement_now-execution_tick) * cash_per_tick, minus expressly
stipulated fees. A roll is the actual modeled close/open of two distinct
contracts; the near/deferred price difference is separated from P&L and never
booked as a fictitious gain. All previously held or traded contracts require
marks, margin schedule and explicit market state. No inferred holidays,
market fills or positions from a continuous adjusted price series.

Initial and maintenance margin are explicit per-session, per-contract
assumptions. The model sums gross requirements (no cross-margin offsets).
Opening/increasing/reversing legs require funded initial margin. A
closing-only batch may reduce exposures even below initial margin; remaining
shortfall is visible. A halted, locked or unknown-market trade withholds the
whole stipulated batch without inferring partial settlement; the existing
positions still incur the stipulated mark variation. Insufficient margin
and negative collateral do not cause fabricated liquidations. If a blocked
exit leaves an open position at physical first notice or last trade,
withhold the terminal ledger; actual clearing, delivery and expiry payment
are not modeled. Positions may remain open at an earlier reporting horizon.
No cross-currency collateral, collateral haircuts, portfolio margin or
venue-clearing model. This is scenario arithmetic rather than a broker
or regulatory margin simulator.

### Credit and interest-rate swap curves

Reuse B9's explicit positive discount-factor par grid, regular cashflows,
and log-linear discount interpolation with no extrapolation. A constant
nonnegative *stipulated* credit hazard lambda gives survival exp(-lambda*T).
Probability of default in each coupon interval is survival at the preceding
boundary less survival at the current one. The coupon/principal survives only
with survival probability; recovery is a stipulated fraction of face
paid at the default interval's coupon endpoint, no accrued coupon. Report
risk-free conditional PV, hazard/recovery sensitivity and probability-mass
reconciliation. This deliberately is not a calibrated hazard curve inferred
from credit spread, rating migration/default history or traded corporate
bond prices. No claim about actual default/recovery frequencies.

The separate dual-curve swap model uses explicit same-date same-currency
par-derived discount and projection assumptions. Fixed accrual rate and
direction are stipulated. The floating simple forward rate on each period
is (P_proj(start)/P_proj(end)-1)/accrual_fraction. Discount both cash flows
on the separate discount curve; report signed net PV, model par fixed
rate, and separate nonlinear discount/projection zero-rate shock scenarios.
ACT/360, ACT/365F, and Eurobond 30E/360 are explicit period conventions;
30E/360 is not U.S. 30/360 or ISDA 30E/360. No guessed schedules, curve
extrapolation, fixings, collateral, OIS overnight compounding, actual
funding spreads, business-day adjustment, accrued or historical reset cashflow.

## Direct execution and independent hand oracles

Same input produced two byte-identical CLI outputs (37,504 bytes, SHA-256
3e142bde7d6006a2bf36bb81c68469dbd97028b6a6cd2ab4fe3c04c6114b1848 on the
local CPython runtime; cross-platform decimal serialization not promised).
Independent analytic/arithmetic witness checks, not a new added test suite:

- S=K=100, r=5%, q=0, sigma=20%, T=1: European call 10.4505835722,
  put 5.5735260223; put-call parity within 1e-12 and delta independently
  matched by centered spot perturbation. 200-step American put 6.0863827499;
  same-tree European put 5.5635337099, early premium 0.52284904. American
  non-dividend call matched same-tree European within 1e-9. Quote
  [10.4,10.5] supported IV interval [0.1986517281,0.2013167016]; stale
  quote and below-bound quote withheld.
- FX S0=1.1, base r=5%, local r=2% and T=1 yields F=1.13349998735.
  Opening local principal 1,000 and 100% opening-principal hedge with
  10% local return, ending FX 1 and stipulated terminal fee 2:
  unhedged P&L 0 and hedged P&L 131.49998735 base units. Decomposition
  residual under 1e-10. A local return/FX reversal fixture also reconciles.
- Fictional cash-settled futures open, roll, locked mark, close:
  20,000 opening collateral -> 19,780 -> 20,340 -> 19,740 -> 19,920 minor
  units. Roll price gap 6 ticks is not cash P&L. Locked day withholds
  attempted expansion and retains two far contracts with maintenance shortfall
  160; exact final ledger residual zero. Shifting all price marks/execution
  ticks by -200 leaves exact P&L unchanged. Adverse exposure at last-trade
  date withholds terminal ledger rather than invent expiry cash.
- Flat 400 bp semiannual par curve: DF_i=1.02^(-i), risk-free modeled
  4% coupon bond price 100. At 200 bp hazard and 40% recovery, modeled
  97.6854163273 agrees with separately calculated discounted survival/default
  mass. Higher hazard and lower recovery reduce price in the fixed example.
- 400 bp discount, 500 bp projection flat semiannual par curves,
  1m model notional, fixed pay 400 bp, 30E/360 fixed accrual and ACT/360
  floating: modeled PV 19,038.64349337 agrees with
  1,000,000 * (0.025-0.02) * sum(1.02^(-i), i=1..4); par 500 bp.
  Projection-only +100bp and discount-only +100bp applied separately;
  pay-fixed valuation rises with projection shock in this fixed example.
- Ruff on the four new Python files passed. No existing tests added or
  altered and no full test rerun performed.

## Audit scope

Q044 extends the previously implemented day-count modeling with explicit
Eurobond 30E/360 for swaps, not all day-count conventions. Q050 has a scoped
credit default/recovery model; actual authorized spread/default evidence and
recovery timing remain. Q052/Q058 now support separate model projection and
discount curves with fixed/floating cashflows; verified rate curves,
entity-specific financing, coupons and actual swaps are absent. Q061/062/064
now have exact stipulated contract cash/roll/basis arithmetic, not a real
contract feed, continuous signal-series construction or actual performance.
Q063 models terms and withholds unsupported expiry or delivery. Q065/066/067
require explicit gross margins and market-lock scenarios; actual clearing
rules, accepted auctions, netting and venue state remain unverified. Q068/070
provide European and early-exercise model valuation. Q069/072 are partial:
stipulated European quote age, bounds, IV interval, not authorized option
surface/market prices. Q071 provides signed sensitivities by underlying,
and Q078 exact scenario repricing. Q076 adds fixed-principal FX forward
carry and hedged accounting; actual dated forward quotes, financing,
collateral and authorization remain. Q079 accounts one supplied same-day
atomic modeled futures batch, not legging or partially filled multi-leg
execution. All source- and market-evidence blockers remain outstanding.
