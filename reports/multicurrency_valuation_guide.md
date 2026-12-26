# Fixed-basket multi-currency valuation (M1089–M1096)

This is a separate offline valuation tool, not a broker, account system, or
extension of the existing USD paper order lifecycle. It operates on a **fixed
long-only basket** and does not execute or recommend real trades. The included
USD/EUR/JPY/GBP fixture is generated for an independent arithmetic oracle; a
user-supplied fixture is not intrinsically authenticated. No live feed,
foreign-exchange transaction, borrowing, account funding, CFD, derivatives,
netting, short positions, or leverage is implemented. No paid dependencies.

| Milestone | Deliverable | Research/industry value |
|---|---|---|
| M1089 | Exact declared currency metadata, long-only bounded cash and fixed quantities | Explicit units and refusal of negative cash or allocations |
| M1090 | Market event and observed clock distinction; strict stream direction and time | Causal as-observed selection, no future records or anonymous rate orientation |
| M1091 | Direct/inverse and declared single-anchor cross conversion | Transparent route and reciprocal arithmetic without arbitrary graph routing |
| M1092 | Exact minor-unit NAV and currency coverage, null full NAV on stale/missing mark/rate | Prevents invented valuation and cross-currency unit errors |
| M1093 | Exact fixed-basket mark-to-mark local price, opening FX, cash FX, and cross term | Explainable valuation change and mathematically reconciled attribution |
| M1094 | Predeclared exact closing currency-level local price/FX shocks | Diagnostic sensitivities with fixed cash, without asserting forecasts |
| M1095 | Independent arithmetic, JPY zero-digit, freshness/route, future-tail and malformed-input tests | Demonstrates known-law arithmetic and failure handling |
| M1096 | Bounded canonical aggregate receipt, local no-overwrite CLI and independent pinned replay | Portable exact evidence, no credentials or external execution |

## Mathematical contract

Let the currency's declared number of minor digits be d(c), the base currency's
digits be d(b), q(i) a positive fixed integer position quantity, p(i,t) its
observed positive integer local minor-unit mark, and C(c) the nonnegative
integer cash balance in local minor units. For a fresh observed FX path with
major-to-major rate R(c,t) (base major per local major), the minor-unit conversion
factor is

```
s(c,t) = R(c,t) * 10^d(b) / 10^d(c)
P(c,t) = sum_i q(i) * p(i,t)
V(c,t) = (C(c) + P(c,t)) * s(c,t)
NAV(t) = sum_c V(c,t)
```

All arithmetic uses integer and rational Fraction operations, not float prices,
FX rates or rounded minor units. Every exported rational numerator and
denominator is a decimal string. USD 2 digits and JPY 0 digits in this fixture
are explicit metadata; declared codes/precision in other fixtures are not
externally ISO-4217 validated. Price/FX ratios are positive. No financeability,
actual settlement, allocation optimization or borrowing is inferred.

For each currency let deltaP = P(c,1)-P(c,0) and deltaS = s(c,1)-s(c,0).
The exact change is

```
V(c,1)-V(c,0)
    = deltaP * s(c,0)                     local price effect (opening FX)
    + C(c) * deltaS                       opening cash FX
    + P(c,0) * deltaS                     opening position FX
    + deltaP * deltaS                     price/FX interaction
```

This is a mark-to-mark fixed-basket decomposition, not historical acquisition
cost-basis or realized trade P&L. It cannot characterize flows, fees or
transaction returns. If a path label changes between dates, the resulting FX
difference also reflects route selection. The residual is checked exactly.

Local scenario multipliers shock only closing position marks, not cash;
FX multipliers shock the resolved closing rate for that currency, not its
underlying market quotes or route. Combined currencies are independent
stipulated sensitivities, not coherent arbitrage-free market forecasts.
The output can have fractional base minor units; it is analytical only.

## Observed-clock rules and limits

The UTC event clock must not follow the observation clock. For each individual
mark stream or unordered FX pair, both clocks must strictly increase in the
fixture's order; FX orientation must be consistent per pair. At valuation,
only records observed no later than that clock are eligible, and freshness is
measured from the market event time. Stale values are not silently forward
filled. This is not a general correction/revision or reference-rate
publication-vintage reconstruction.

For direct or reciprocal quotes, source-to-base rate is selected on an
as-observed basis; if no fresh direct edge is available, a fresh two-edge
cross through the unique declared anchor is admitted. Each edge is separately
fresh; different clock times may coexist and are disclosed, not asserted
synchronous. If both direct and anchor routes exist, use the direct one and
record the alternate rate and difference; that difference is not an
arbitrage claim. No other path or >2-edge route is selected. Base identity
needs no quote. Inactive currency with zero cash/no positions contributes
zero without requiring FX. Missing/stale data for any *active* currency
makes full NAV and totals null; component diagnostics may remain available
for unaffected currencies. No partial value labelled whole portfolio NAV.

At most 16 currencies, 64 fixed positions, 4,096 mark records and 4,096 FX
records, 16 scenario definitions, a 4 MiB input and 256 KiB receipt. Exact
canonical JSON, independent file digest and exclusive new output path are
required. Local path checks reject symbolic/reparse paths and changed files,
not a hostile filesystem sandbox or external signature.

## Independent generated witness

* Opening NAV 23,500 USD cents and closing NAV 25,310 cents; +1,810 cents.
* EUR +1,300: +550 local price, +700 pure FX, +50 cross. JPY +150: −264
  local price, +450 pure FX, −36 cross. GBP +360: +250 local price, +100
  pure FX, +10 cross. USD zero change.
* Aggregate local price +536, pure FX +1,250 (cash +290 and position
  +960), cross +24, exact residual zero.
* Combined closing shock: NAV 25,150 cents (−160); no-shock NAV 25,310.
  GBP FX one-third shock: exact 70,210/3 cents (−5,720/3).
* JPY rate uses reciprocal EUR/JPY then EUR/USD; its opening factor is
  33/50 USD cents per JPY minor unit (one yen), not per 100 yen.
* A direct-route candidate disagrees with its anchor witness by 1/400 USD
  major per JPY major in a negative-control test. Direct remains selected;
  this is not trading evidence. A stale direct falls back only to the
  declared fresh anchor. Future-observation and stale mark/rate tests yield
  null full NAV, and an appended future suffix cannot alter prior valuation.

Focused stage-local suite **13 passing tests**; repository-configured Ruff
clean. Two isolated `python -I -B` replays yielded byte-identical 13,460-byte
receipts. File SHA-256
`4d8441b7605d8402c7193026c490f1578e9fec9932ae3409f829114617552e1e`.
Canonical receipt body SHA-256
`64ce8e3e4c823936322ed2d96c2c9c5e752cb89e3afc3b97a8f9189c0153c716`.
Canonical fixture body SHA-256
`9f1b249b7aecc22024ded923d744218bc3a4d41a04e297cd096a02a67321dd0d`.
Receipt aggregates by currency, selected FX path metadata and scenarios; no
individual instrument names, position rows, user portfolio, or raw market
datasets.

From repository root, choose an existing local output parent and a fresh file:

```powershell
$pin = '5827a3d3dc4c35b97af172615a239da5fea6a299100c71287dff5c4ec1431ad3'
python -I -B scripts/audit_multicurrency_valuation.py run --fixture scripts/fixtures/multicurrency_demo.json --expected-fixture-sha256 $pin --out artifacts/multicurrency-demo-fresh.json
python -I -B scripts/audit_multicurrency_valuation.py verify --fixture scripts/fixtures/multicurrency_demo.json --expected-fixture-sha256 $pin --receipt artifacts/multicurrency-demo-fresh.json --expected-receipt-sha256 4d8441b7605d8402c7193026c490f1578e9fec9932ae3409f829114617552e1e
```
