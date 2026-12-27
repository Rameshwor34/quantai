# Financial benchmark constituent replay and terminal fund lifecycle

Q019/Q007: B6's daily count vs declared weight coverage remains unchanged.
Q025: a caller-declared fund launch/closure and explicit paid-liquidation lane.
Q024: separate scoped ownership/currency-access declarations, not a legal
determination. Q026's existing cross-market NAV/market-premium accounting is
not duplicated. This lane consumes explicitly supplied *base-currency total
returns* and independently supplied dated opening weight claims. It neither
constructs those returns from vendor price data nor establishes real ETF
membership, index methodology, market cap/float, historical fund lifecycle,
actual foreign access, fees or trading.

## Exact opening and holding-period economics

The fixed contract is in
[scripts/fixtures/benchmark_constituent_replay.json](../scripts/fixtures/benchmark_constituent_replay.json).
Each research input has a declared daily index weight or replication-proxy
basis, common base currency, investor-profile reference, explicit session
frequency and a strictly ordered contiguous set of UTC intervals before
the reporting cutoff. Each rebalance has its own exact effective opening
instant and both claimed publication and observation strictly prior to the
start; equal-clock or missing targets are withheld. An explicit member set
includes separately identified currency cash; all constituent weights,
including zero weights, must be present and sum *exactly* to one. Partial
weight mass is not normalized and prior targets are not carried as actual
daily index holdings. A hold-drift period instead uses prior derived
closing weights, explicitly from the replay's economic history.

For opening fractions w_i and exact simple total returns r_i on the same
full interval and base-currency basis, the conditional reference return
is R=sum(w_i*r_i). Every positive-weight input needs same-period total
return support (with publication/observation before the reporting cutoff),
and an explicit declared launch already effective and known before
opening. Missing inputs preserve their weight mass and the observed
weighted contribution, but withhold R rather than divide by covered mass.
Currency conversion, split and cash-flow reinvestment assumptions for
ordinary total-return series must already be resolved by the caller's
source contract; here currency is the supplied base-return denomination,
not an assumption of issuer domicile or FX execution. Base cash requires
an admitted supplied return just like an asset; missing cash interest is
not automatically zero. Full normalized drift is w_i*(1+r_i)/(1+R);
a total loss has no closing weight denominator. Target turnover is the
half-sum of absolute target-minus-drift differences, not realized trade
turnover or transaction costs.

Fund lifecycle terms are explicit dated declarations, separate from a
market price history. A known future closure does not erase a fund from
the earlier cohort. If a fund closes during the period and paid terminal
liquidation exactly matches the common interval end, the conditional
terminal return = (liquidation cash + other actually stipulated paid
distribution on the same opening-unit basis) / opening base mark - 1.
No duplicate distribution amounts; these are separate caller-declared
components. The observed cash is unavailable before that settlement
endpoint and closure must already be known by the report. The resulting
closing wealth mass goes to base cash, not a surviving fund or last
quoted price. For unknown terminal settlement, an ordinary price-return
row cannot substitute: terminal return and downstream drift withheld.
No unpaid receivable discounting, actual ownership, valuation of an
unsettled claim or cross-jurisdiction entitlement inference. Settlement
at a different time needs a separately specified economic interval;
never move its cash to a convenient date.

A later explicit valid rebalance can yield an independent reference
period return but cannot restore an incomplete continuous wealth path.
Matched active return subtracts a separately declared reference benchmark's
same-period total return, not an estimated alpha. Compound wealth
difference and sample tracking-error variance need complete support;
the square root annualization is approximate and explicitly conditional
on the stipulated equal-session observation frequency, not a validation
under irregular/asynchronous sampling or serial dependence.

Opening positive-weight ownership and currency-conversion access is
separately counted from exact, strictly prior, bounded, venue- and
investor-profile-specific declared claims. No legal or source accuracy
inference, no assumed FX eligibility from local trading permission.
Restricted or unknown access withholds the access-qualified replication
illustration but does not remove a constituent from descriptive benchmark
returns. Even fully declared access is not execution, market depth,
licensing or a cost-adjusted replica.

## Executed CLI and independent economic checks

Entirely fictional eight-period fixture, canonical LF. Run from checkout
root with an authorized local output; the receipt contains potentially
private exact weights, instrument IDs and returns.

    python -B scripts/audit_benchmark_constituent_replay.py --input scripts/fixtures/benchmark_constituent_replay.json --expected-input-sha256 8c33c200e549d20e5fa04692db2d89a22318fda0031aef35f45e15fa7652f4cb --out NEW_PRIVATE_RECEIPT.json

Two exact 12,077-byte CLI receipts SHA-256
32f7bec8e81e03f418f9ab2046ae2d959796d780e6eabfe5cb54d4041461246e.
Exact hand witness:

| Fictional interval | Outcome |
|---|---|
| P1 opening .6 A, .3 B, .1 cash and +10%, 0%, 0% returns | +6%; A stays in cohort despite announced future closure |
| P2 hold prior drift, A pays 80 liquidation + 5 distribution against 100 opening mark | A -15%; basket -69/1060, closing normalized terminal A cash mass 561/991 |
| P2 post-settlement cash includes existing cash | 661/991 cash and 330/991 surviving B; A not silently retained |
| P3 held cash +.1%, B +2% | 7261/991000; continuous wealth 998261/1000000 |
| P4 supplied 25% weight for known but not-yet-launched C | Missing mass 1/4, full return withheld |
| P5 hold drift | Withheld because previous economic closing composition unsupported |
| P6 fresh complete opening weights after new launch, all access declared allowed | 151/5000, separate period only; no resumed continuous wealth |
| P7 opening target observed at effective instant | Withheld, no invented tie ordering |
| P8 supplied .9 total weight and missing explicit cash weight | Withheld, never normalize by .9 |

The fictional foreign-access restriction in P1–P4 withholds the
access-qualified illustration while preserving reference economics.
The eight-period run contains four matched active returns; full tracking
and continuous ending wealth are withheld. Independent three-period
prefix checked exactly: active-return sample variance
543882057529/8275996587000000, approximate stipulated 252-period annualized
tracking error .12868931372068437 (illustrative only; three periods cannot
establish a usable risk estimate). Prefix results equal full-run first
three rows. Four independent generated adverse controls: missing actual
terminal cash, ordinary zero return masquerading as a closure, missing
cash return, and overlapping contradictory access declarations. All
withheld the affected conclusion and retained explicitly known support.
Ruff with repository configuration passed; no new suite or model run.

## Actual local source limitation witness

Read only native first-line headers and ZIP partition metadata on two
already-held local Kaggle archives. No extraction, identifier output,
price/holding rows, source changes, new network access or legal clearance.

- Price-volume archive 515,591,518 bytes SHA-256
  d9317c8fb2d63b9b00db5f933b6c9639d2bf7ea3b918169bb5cec5903dce85a1.
  Its named ETFs partition lists 1,344 files and a second Data/ETFs partition
  lists 1,344; all 1,344 corresponding basenames share the recorded ZIP CRC
  and uncompressed size (not independent cryptographic byte equivalence).
  Do not count these partitions as 2,688 funds. All 1,344 native ETFs
  headers are Date,Open,High,Low,Close,Volume,OpenInt. No NAV, dated
  launch/closure/settlement, distribution/unit basis, stable security ID,
  source publication clock or rights field. First/last price does not
  demonstrate launch or a closed fund's final recovery.
- Annual holdings archive 185,600 bytes SHA-256
  5e352524d173054a193ce60b19c1fea479f3ca55f03bab052ef1c39d88d66c73.
  All 26 native files have Company,Weight,Ticker only. Filename annual
  convention does not prove daily weight, exact effective or availability
  timestamp. No NAV or independently dated corporate-action records.
- Private aggregate header observation 713 bytes SHA-256
  b7889b5252f3e0a1b03353d6507de9c80e7c46a41d19d523e76d098c12eb2426.
  Data register calls these source families local research/terms to check;
  a downloadable archive or schema does not certify legal commercial use.

Need an authorized source for actual fund/ETF life history and settlement,
daily index/ETF weights, exact base total return/FX and comparable reference
returns; independently review the source's time, rights, economic basis,
fund membership and prospective selection. This lane is an exact conditional
illustration with actual source deficiency evidence, not a revised real-market
campaign, verified index tracking, actual eligible foreign-market strategy or
sellable product.
