# Financial audit B-venue1 — fictional cross-venue custody, denomination and transfer liquidity

Advances Q084, Q093–Q097, Q254; complements [generated cross-venue exposure review](paper_cross_venue_exposure_guide.md), [observed FX cash legs](paper_fx_cash_settlement_guide.md), [trade settlement boundaries](paper_settlement_boundary_guide.md), [linear perpetual funding](financial_validity_crypto_perpetual_economics.md) and [displayed-depth cost review](financial_validity_execution_depth.md). Those models remain unchanged. This profile adds native custody and in-flight claim economics, not new execution, pricing signals, brokerage connectivity or a trading strategy.

## Economic and evidence boundaries

**Generated research only.** Fictional assets COIN and USDQ, fictional venues and
test-chain names, stipulated venue states/quote/reference observations and exact
atomic-unit transfer claims. Nothing establishes issuer identity, solvency,
available real funds, blockchain finality, actual exchange rules, legally
permitted transfers, market-data rights, or investment returns. No data
acquisition, no wallet, no keys, network or exchange endpoints, no spending
or real action. No margin/derivatives logic (separate model), liabilities,
or account NAV; report nonnegative assets and modeled gross claims only.

### Native custody and transfer timing

Asset registry explicitly declares quantity precision (atomic units per major
unit), kind and network. Only fiat USD is the USD accounting identity; both
fictional token prices and fictional USDQ stable-token reference vary independently
from USD. All venue × asset opening balances must be provided, including explicit
zeros. Assets held at VENUE_A cannot be used by VENUE_B. No implicit FX conversion,
portfolio netting, cross-asset collateral, actual reserves or inter-venue funding.

Each declared transfer has one unchanged asset/network, isolated sending and
destination venue, net principal P, same-asset fee F, declared due timestamp,
and stipulated required confirmations/recovery interval. Request observation does
not change balances or imply reservation. A later observed debit must exactly
equal P+F and fit isolated source holdings. It decreases source-held amount by
P+F, creates an in-flight claim P and records F separately. A due or expected
arrival time never credits the destination. Only independent fictional receipt
of an explicit amount at/above stipulated confirmation threshold releases that
amount to the destination. Partial credits/returns/losses leave the remaining
claim in-flight. A provisional receipt with too few confirmations is a subset
of in-flight principal, not extra property or a credit. Explicit provisional
reorg clears the provisional claim, still no change in spendable quantity.
A later credit has its own independently observed clock. Return (source credit)
or explicitly declared loss after a debit similarly resolves stated principal;
fee is not returned. Provisional claim must be released or explicitly reversed
before another disposition. No inferred real chain confirmations, gas schedule,
finalized chain proofs, deep reorg after stipulated finality, bridges, assets with
fees in a different token, or exchange transfer guarantee.

All source events have separate UTC source and observation timestamps; observation
order is strictly increasing for transfers; each transfer's source-event sequence
is strictly causal. Each review uses only observations strictly before its
cutoff. No request/debit reversal, over-disposition, duplicate ID, wrong
network, insufficient local balance or ambiguous source/observation ordering
is silently accepted. For every review and each asset independently:

    opening_atomic = held_atomic + in_flight_atomic + explicit_fee_atomic + explicit_loss_atomic

Transfers never appear in both held and in-flight amounts; no cross-denomination
sums of atomic quantities. A requested-but-not-debited amount is not an in-flight
claim; it remains in held state, not added to gross claims. No unseen event is
fabricated, neither after due time nor from provisional receipt.

### Common-USD value, recovery, and liquidity

Supply a separate timestamped USD-per-major reference mark by asset; USD
identity is 1 exactly. A held quantity w atomic units with precision d has
gross reference value w / 10^d × USD mark. This is neither an executable
bid/ask nor a redemption or liquidation price. An in-flight principal is
valued separately on that same reference basis. Unavailable/stale source
marks withhold affected USD values, not native balances; the report separates
known subtotals, unknown-component count and complete amount. A marked gross
claim includes held + in-flight and is not a cash balance or NAV.

Each venue has a declared current market state (continuous/outage/unknown),
withdrawal state (open/suspended/unknown), and custody impairment state with
a stipulated non-probabilistic recovery interval. Latest observation must
be strictly before review and source-event fresh; stale/absent/unavailable
evidence is never refreshed by prior favorable status. Normal custody requires
100% modeled recovery; impaired custody has a declared [low, high] fraction;
unknown custody withholds recovery. Multiply each venue's held reference value
by its declared interval. In-flight claims have separately stipulated
recovery fractions, not the destination's or source's custody recovery
assumed by default. Complete aggregate lower and upper are component-wise
sum if all required components are supported; not a joint probability,
default risk calibration, correlated stress estimate or externally verified
recovery. Venue concentration is share of held (not in-flight) gross USD
reference value, computed only on complete marked held support.

A suspended withdrawal state gives zero **conditional withdrawal capacity**
for that venue's asset holdings. Open + normal custody allows its modeled
held amount; other or stale status withholds that capacity. The model does
not infer actual availability, execution eligibility, venue-imposed withdrawal
limits, payment guarantees, enforceable withdrawal rights, or fungibility
even when case assumptions say open. In-flight has zero withdrawal capacity
even if overdue or provisionally observed. The hypothetical local withdrawal
needs are aggregated per declared venue and asset at each review, with
shortfall max(0, required - modeled local capacity) only when capacity
is known. Different currencies, assets and venues do not fund that shortfall.

### Quote denomination and fragmentation

For each explicitly declared venue/base/quote/source market pair, supply a
native bid and ask in quote-major per base-major, plus source/observed
clocks. Pair quotes are never pooled as a composite executable price.
USD-normalized bid/ask = native bid/ask × separately supplied USD-per-quote
reference. Pair observations require fresh quote, continuous venue market
status, noncrossed local bid/ask and comparable quote/translation clocks.
The separate cross-venue difference is max(normalized bid on venue A -
normalized ask on distinct venue B) over same base asset, only with two
supported venues and with all supporting pair/reference source clocks within
declared skew. Availability, quote and reference source times remain visible.
An apparent positive difference is **not** an arbitrage opportunity:
no execution, routing, depth, conversion fill, transfer arrival or fee
guarantees are inferred. Explicit outages and stale market state instead
withhold the pair reference. One generated scenario cannot establish 24/7
exchange availability, actual depeg, liquidity, market quality or market regime.

## Generated numerical illustration (nine as-of review times)

VENUE_A starts USD100, USDQ500, COIN2; VENUE_B starts USD50, USDQ100,
COIN1. Fictional USDQ USD reference 0.80, COIN USD reference 100; initial
gross reference USD930. Native A COIN/USDQ bid120/ask122 translates
to USD96/97.60; native B COIN/USD bid100/ask102. Supported apparent
reference difference USD2.40 initially (not executable), and withheld
when A's market state becomes outage. No assumption of a dollar peg.

A USDQ principal200 and fee2 debited, B COIN principal0.5 and fee0.01
debited, both independent, leaving A USDQ298, B COIN0.49. A custody
then impaired with stated recovery 50–80%, withdrawal suspended and
market outage. In-flight USDQ range 50–90% and COIN range 0–100% are
purely stipulated. B remains normal until status becomes stale. At second30,
held A USD538.40 and B USD179 = USD717.40; in-flight USD160 + USD50 =
USD210; gross USD927.40 after actual *fictional* fees (USD1.60 + USD1).
Recovery lower 538.4×0.5 + 179 + 160×0.5 + 0 = USD528.20; upper
538.4×0.8 + 179 + 160×0.9 + 50 = USD803.72. Conditional withdrawable
held is only USD179. B requires USDQ250 but holds USDQ100: local
shortfall USDQ150 despite positive global gross value. A USD20 withdrawal
requires USD20 unavailable under the suspension assumption.

| Review time (seconds after opening) | Gross USD reference | Held USD reference | In-flight USD reference | Key outcome |
|---:|---:|---:|---:|---|
| 8 | 930 | 930 | 0 | Explicitly translated pair reference gap 2.40, not arbitrage |
| 15 | 930 | 930 | 0 | Requests only, no debit; B still short USDQ150 |
| 30 | 927.40 | 717.40 | 210 | A withdrawal suspended, B cash isolated |
| 35 | 927.40 | 717.40 | 210 | USDQ150 provisional subset; B remains short USDQ150 |
| 39 | 927.40 | 717.40 | 210 | Provisional reorg clears, no credit or lost principal inferred |
| 42 | 927.40 | 717.40 | 210 | USDQ transfer overdue, B status stale, complete liquidity withheld |
| 47 | 927.40 | 837.40 | 90 | USDQ150 explicitly credited at 3 stipulated confirmations and fresh normal B status; B local gap zero |
| 60 | 877.40 | 877.40 | 0 | USDQ50 explicit loss; COIN0.4 return, COIN0.1 loss; both claims resolved |
| 80 | withheld | withheld | 0 | USDQ reference explicitly unavailable; B custody/withdrawal unknown; no complete gross or available amount |

Final native USDQ: opening600 = held548 + fee2 + explicit loss50.
COIN: opening3 = held2.89 + fee0.01 + explicit loss0.10.
USD gross100+50 unchanged; conditional value at second60 =
USD150 + 548×0.8 + 2.89×100 = USD877.40. B holds USD50,
USDQ250, COIN0.89: modeled withdrawable held USD339.00
when fresh open/normal; A remains suspended. The apparent custody
haircut and in-flight uncertainty are not booked realized losses;
only independently supplied disposition amounts enter exact conservation.

## Local verification

Use the existing local Python from repository root and a fresh private output.
All source bytes entirely generated within the project.

```powershell
python -I -B scripts/audit_crypto_venue_liquidity.py --input scripts/fixtures/crypto_venue_liquidity.synthetic.json --expected-input-sha256 ffc61459a909105298bdaba4d437e9bebeaf8c217a4848478aba059e489bc6a3 --out NEW_PRIVATE_VENUE_LIQUIDITY.json
```

Two independent final CLI runs produced identical 121,937 bytes SHA-256
`f90b6e42649d618b1d496e4b854435267213d4a3ff4ea3074ced68a2bc369f2a`.
Ruff passed on both new Python files. A separate exact rational hand
read of the outputs verified all nine review clocks, native conservation,
reference USD gap, per-venue balances/recovery bounds, fees, provisional
and reversal, stale and unknown states, overdue principal, partial
credit, local need, return/loss and unavailable values. Isolated adverse controls rejected below-threshold credit, wrong gross debit and wrong pair source, preserved earlier review prefixes under a later loss change, and withheld pair comparison under tighter skew. No new test suites,
no real data, no accounts, no action.

## Register impact and remaining industry gaps

- Q084 partial: explicit venue/pair source/bid/ask clocks and normalized
  reference difference; actual permitted market data and fillability remain.
- Q093 partial: separately held, suspended and impaired custody with explicit
  hypothetical recovery/concentration; no actual solvency or redemption evidence.
- Q094 partial: UTC cutoff/freshness/explicit outage and unknown status;
  no monitored 24/7 availability, calendar gap or venue uptime study.
- Q095 partial: explicit quote denomination and causal USD reference
  transformation rather than assumed peg; actual timestamped sources and
  conversion costs unavailable.
- Q096 partial: isolated native balances and observed debit/credit,
  in-flight fees/arrival and overdue claim; actual withdrawal restrictions,
  bank/chain timing, contractual counterparties, venue rules and rights remain.
- Q097 partial: same-network declared fee and confirmation threshold,
  provisional reorg and observed resolution, no chain-specific real gas/token,
  deep reorg, chain-finality guarantees or empirical chain data.
- Q254 partial: local withdrawal need despite global positive marked claim,
  conditional capacity withheld on stale/unknown evidence; no real payout,
  investor withdrawals, account permissions or authority.
- Q253 related partial: unknown venue status withholds complete custody
  recovery/availability; no verified open order uniqueness or actual account-wide
  reconciliation. Q244 remains related but this is not a cash/position-reserve
  integration. No scope claims closed by this fictional example.
