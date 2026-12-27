# Financial validity audit — displayed-depth execution-cost comparison (B-depth1)

This is a **local conditional transaction-cost study**, not a live or historical
matching engine. It complements [cash-funded daily execution](financial_validity_milestone_b2.md),
[generated FIFO/ACK microstructure](paper_microstructure_guide.md), and
[generated multi-paper fill attribution](multi_paper_tca_guide.md): none are
replaced, and no existing research result or daily strategy weights are changed.
The new profile compares the SAME fixed intents on one declared instrument,
venue and currency under flat ex-fee bps, quote-side half-spread, and actual
arithmetic walking of the supplied displayed price levels. It never claims
actual fills, available capital, realized liquidity, maker status, market
impact, future profitability, or validated fees.

## Data and clocks

Inputs have schema `quantai-depth-cost-input-v1`, explicit source ID,
instrument/venue/denomination, quantity unit, integer minor-unit tick,
scope, local-use declaration, and time basis (generated relative milliseconds,
or caller-declared UTC epoch milliseconds). The latter is not proof of
market-data rights or original publication time. Use independently
rights-cleared locally held data only; no fetch, upload, account, or credential.
The [LOBSTER sample listing](https://php.lobsterdata.com/info/DataSamples.php)
offers a small AAPL five-level historical example, but sample-specific
research/commercial use rights and archive contents were not established.
The [current terms page](https://php.lobsterdata.com/termsAndConditions.php)
describes terms issued with a contract. No sample was downloaded or used.
No actual market observation appears in this fixture or report.

The bounded JSON fixture supplies: one declared source; a fixed fee/freshness
policy; strictly ordered book snapshots (separate event and observation clocks,
explicit continuous/auction/extended/halted/unavailable state, unique best-first
bid/ask price levels and displayed quantities); fixed order intents
(decision, arrival, horizon, side, size, explicit sequence and optional limit);
depth fractions (bps of each displayed level, rounded DOWN); and optional
hypothetical passive queue cases. There is a 4 MiB input limit, up to 20 levels
per side, explicit input and output bounds, and integer quantities. Tick
incompatibility, crossed/locked quote, malformed levels, duplicate identities,
ambiguous observations or reversed clock fail closed. Actual dated market
tick/price bands, currency precision finer than a minor unit, and
exchange-supplied session state are not modeled beyond the declared input.

At each decision, arrival and residual horizon pick the latest snapshot
strictly OBSERVED before that cutoff and fresh by its EVENT time. An
observation equal to the cutoff is excluded and flagged. An unavailable,
stale, noncontinuous or incomplete latest book cannot be replaced by the
previous favorable book. For a supported intent, walk only the opposite
quoted side, in price priority, at or within its stipulated limit. Record
any unfilled residual, do not extrapolate hidden levels. Same-side
intents at the same book snapshot share the capacity reduced by earlier
intents in explicit arrival/sequence order. A new observation resets
that pool; absent persistent exchange order identity this does NOT
establish cumulative real liquidity or a competition model across venues.
Different depth cases are independent counterfactuals with identical intents.

## Exact economics and matching

For side sign s = +1 buy / -1 sell, request Q, conditional displayed-walk
quantity q, decision midpoint d, latest arrival midpoint a, arrival
touch t, and displayed-walk principal P = sum(q_i p_i), the exact
minor-unit arithmetic is:

    arrival decision movement = s q (a - d)
    touch half-spread         = s q (t - a)
    depth increment           = s (P - q t)
    stipulated fee            = q f + P k / 10000
    executed shortfall        = s (P - q d) + stipulated fee
                              = movement + half-spread + depth increment + fee
    residual opportunity      = s (Q - q) (h - d)
    complete shortfall        = executed shortfall + residual opportunity

Here h is the last comparable fresh midpoint at the declared horizon.
If an unfilled residual has no such mark, complete shortfall is withheld.
A residual mark is not a fill or cash flow. With no supported fill,
executed friction is unknown rather than a measured zero. All fractions
are exact strings (e.g. "14311/1000" minor units), not binary floats.

On that SAME conditional q, flat ex-fee cost is q a b / 10000 with
hypothetical signed principal q a + s times flat cost; touch cost
uses q t. Each comparator applies the same explicitly stipulated taker
bps and per-unit fee to its own conditional principal. These are
friction formulas, not alternate executable quotes or valid fills.
Flat/touch/depth costs in basis points use q a as the denominator;
complete implementation shortfall uses Q d, including any marked
residual. The fixed-intent full-size comparator table excludes
incomplete, unfilled and withheld runs from between-model friction
statistics, but keeps ALL those statuses in coverage counts. Summaries
split buy/sell and fixed requested size, report signed mean and median
and nearest-rank p90 absolute depth-minus-flat differences, and
median/p90 depth friction with fees as purely stipulated break-even
friction excluding timing. Haircut-case comparisons use the exact same
full-size matched intent IDs on BOTH cases, not case-specific favorable
subsets. No strategy ranking or signal profitability is inferred.

Passive queue cases are independent assumption sensitivity, not
inferred fills from the displayed depth. For stipulated eligible contra
volume V, quantity Q and queue ahead interval [A_low, A_high], fixed
FIFO with no cancellations/no new priority implies conditional range
[min(Q,max(0,V-A_high)), min(Q,max(0,V-A_low))]. If eligible volume is
unknown (quote touch alone), return ignorance range [0,Q]. That range
does not establish feasibility or probability. Actual exchange order
priority, cancellations, hidden liquidity, eligible trade prints,
and venue-specific rules/fees are not available.

## Local generated arithmetic witness

Fixture has nine fixed hypothetical intents, seven generated snapshots,
and two fixed capacity cases (full vs 50% of displayed quantity), same
one-instrument USD example in integer minor units. The deliberately
large flat 100 bps, 10 bps assumed taker fee, and 1 minor unit/unit fee
are not proposed market calibrations.

| Fixed intent | Full display qty | Half display qty | Full case complete shortfall (minor units) |
|---|---:|---:|---:|
| BUY_FIRST | 3 / 3 | 3 / 3 | 14.311 |
| BUY_SHARED | 3 / 4 | 0 / 4 | 25.315 |
| BUY_UNFILLED | 0 / 2 | 0 / 2 | withheld (stale horizon) |
| SELL_FIRST | 3 / 3 | 3 / 3 | 2.301 |
| AUCTION | withheld | withheld | withheld |
| STALE | withheld | withheld | withheld |
| TIED | 1 / 1 | 1 / 1 | 6.205 |
| BUY_LATER | 3 / 3 | 3 / 3 | 12.609 |
| SELL_LATER | 3 / 3 | 3 / 3 | 12.591 |

Independent hand check: first order decision midpoint 100, arrival
midpoint 102; full walk 2*103+1*105=311, timing 6, half-spread 3,
depth increment 2, fee 3+311/1000=3.311, direct shortfall
311-300+3.311=14.311. The next 4-unit intent shares the prior ask
capacity, so only three remaining units at 105 are counted; direct
executed shortfall 18.315 plus one residual at horizon midpoint 107
versus decision midpoint 100 =25.315. At half depth, first buy
1*103+2*105=313 -> executed 16.313; next buy unfilled, complete
conditional opportunity 4*(107-100)=28, with no fee or execution.
First sell receives conditional principal 2*101+1*99=301, adverse
price difference -1 and fee 3.301 -> shortfall 2.301. The unknown
horizon case has null complete cost despite a valid arrival book.
Quote-tied arrival ignores the equal-clock quote. Queue example
Q=5,V=8,A in [2,7] gives conditional [1,5]; without V, [0,5].
For 3-unit buy class, four fixed intents include two withheld and
two common full-size supported across both scenarios; common-support
median incremental depth friction from half vs full is 5005/153 bps
(approximately 32.71 bps). This is a synthetic example of sensitivity
to stipulated liquidity, not an empirical dollar-cost or accuracy estimate.

## Reproduce

From QuantAI root with the existing environment, use a new private output
path (never overwrite). A caller-declared source report can still be sensitive.

```powershell
python -I -B scripts/audit_depth_cost.py --input scripts/fixtures/depth_cost_synthetic.json --expected-input-sha256 2cab98c2df6d48d77999cd6023ab33e29f900c92ddb32c21b4c2e8532cf37db5 --out NEW_PRIVATE_DEPTH_REPORT.json
```

Two independent final local CLI outputs were byte-identical:
35,713 bytes, SHA-256
`214a86971e2b230ff4da83b14d55f974f3430f57aeab7ac1b1aeb9a35415b5a6`.
Ruff passed on the two new Python sources. A separate arithmetic-only
read of the actual report reconciled principal, fees, timing, spread,
depth, signed sell, shared capacity and residual, auction/stale/tie
handling, fixed support and queue bounds. No new project-wide tests
were added or launched for this work; no private/real data was used.

## Audit register boundaries

This milestone advances modeled, conditional economics only; it does
not close empirical data or operational evidence. Q223 separate quoted
spread and stipulated fee; Q224 strict decision/arrival/horizon
information clocks but no real fill/ACK; Q225 conditional displayed
depth vs ADV proxy; Q227 timestamped spread; Q229 shared snapshot
capacity; Q230 implementation shortfall; Q232 passive queue uncertainty;
Q234 declared taker fee only; Q235 supported residual opportunity;
Q236 side/size separation; Q237 decision/arrival delay but no measured
acknowledgements; Q238 tick/limit guard but not dated exchange bands;
Q239 explicit session withholding; Q240 fixed support friction
sensitivity. These remain partial evidence gates. Q226 multi-session
persistence, Q228 permanent/temporary impact calibration, Q231 actual
intraday trade-price/VWAP/TWAP benchmark, Q233 venue routing and
fragmentation, and account/settlement evidence stay open.
A larger authorized study requires a fixed multi-session sampling
protocol, representative sizes and regimes, independent quote/event
clock provenance, venue fee rules and actual authorized execution
exports; no new market holdout or trading was run.
