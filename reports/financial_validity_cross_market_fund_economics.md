# Financial audit — cross-market fund, ADR and common-cutoff benchmark economics

This independent offline scenario complements B3's local/unhedged FX
return bridge and the separate declared session ledger. It does not
reuse a synthetic mark as market evidence, authorize trading, fabricate
a fund/ADR universe or obtain quotes from an external source. All
security identities, dates, returns, domicile labels, taxes, fees,
prices and rates in the supplied example are stipulated. No actual
fund, depositary, settlement, clearing or legal claim.

## Reproduce the complete local workflow

    python scripts/audit_cross_market_fund_economics.py --input scripts/fixtures/cross_market_fund_scenario.json

One reference comparison start/end UTC cutoff, later reporting cutoff,
base currency, mark-age threshold and explicit native close/status are
provided. Source and observation clocks are separate for market, NAV,
FX reference and optional bid/ask. Each reference mark has a positive
value, source no later than requested cutoff, and observation known
by reporting cutoff. If a NAV at the same valuation time is published
later, this supports descriptive as-of valuation, not knowability for
a trade at cutoff. Native local price returns remain explicitly tied
to the supplied native closing instants. Synchronous NAV/market
attribution requires equal native mark times and global freshness
at both endpoints; non-synchronous comparisons are withheld. No
asynchronous stale closes promoted to same-information returns.
Regular, half-day, closed and halted reference statuses are expressly
supplied; they do not infer a real exchange schedule.

## Fund economics

One modeled opening unit; explicitly supplied closing-unit ratio
(e.g. split-adjusted units, not inferred from prices); explicit
distribution completeness assertion. Each distribution specifies
identity, income or capital label, ex/pay/observation clocks, gross
local amount on opening unit basis, stipulated withholding fraction
and explicitly supplied local fee. No rates inferred from domicile;
not tax advice, no assumption of actual expense ratio or tax regime.
Separate modeled cash paid/receivable from entitlement accrued.
Pending net amount is an undiscounted supplied receivable, not
cash, fair value or payment proof. A late-observed entitlement
withholds common-cutoff portfolio return/quote-based calculations.
Cash is retained in local currency to closing reference mark; no
reinvestment, no interest on distributions, no official ETF total
return methodology, no double subtraction of expenses from NAV.

For matched market and NAV marks M0,N0,M1,N1 and declared closing
unit ratio u, price factors are u*M1/M0 and u*N1/N0. The opening and
closing premium are p_i=M_i/N_i-1. Conditional price-factor identity:

    u*M1/M0 = (u*N1/N0) * (1+p1)/(1+p0).

Gross holding-return gap additionally includes the distribution
denominator term D*(1/M0-1/N0), D gross entitlement on opening unit
basis. Net local accrued holding return includes stipulated taxes/fees.
Matched common-cutoff base returns convert opening and ending values
and retained local cash with explicit FX references; NAV/market/FX
source times must each equal the common requested start/end. There is
no synthetic filling of a price gap or benchmark support by dropping
a fund from the denominator.

Separate bid/ask illustration requires market and optional currency
conversion quotes known at the exact common modeled native close,
fresh and non-crossed; closed/halted sessions, missing, stale,
asynchronous, or late quotes withhold. USD-per-local bid/ask
semantics are explicit: entry ask in local x FX ask plus entry fee;
exit bid x closing units plus paid local entitlements after stipulated
withholding/fees, all converted at closing FX bid, less exit fee.
No trade/size/fill/settlement claim. Unpaid receivables are separately
valued at closing *reference* FX, and complete quote-based holding
return withheld while nonzero gross distribution remains pending.

## Common-cutoff basket and ADR comparison

A fixed opening weight one-period illustrative reference basket uses
exact positive integer bp weights summing 10,000; no intraperiod
rebalancing, no implied index membership. All fund components must
use the same measure (gross NAV vs gross market vs accrued net market);
mixing these bases rejects. Base cash component uses explicit simple
annual rate, ACT/360 or ACT/365F elapsed-time basis and known access
restriction; restricted/unknown cash withholds. Any missing
positive-weight input withholds basket aggregate, not automatic
renormalization. This is a first common-support reference holding
comparison, not actual asset-class benchmark data, dated index
constituents, multi-period strategy or comprehensive investability
policy.

An ADR reference comparison requires home shares-per-ADR rational
ratio, effective and observed clocks, ADR/home currencies, and
underlying price, ADR price and home-to-ADR reference FX all at
the same cutoff and known by it. Conditional bundle value =
home mark x home shares per ADR x ADR-per-home currency FX.
ADR mark relative to that bundle yields a reference premium.
Asynchronous or late reference inputs withhold; no inferred
fungibility, depositary fee, trading, arbitration or actual
cross-list identification/right.

## Executed CLI and arithmetic witness

Two independent CLI subprocess runs returned byte-identical 13,642 B,
SHA-256 01aeea2e0fda49d37fa28451749b930d6c43e314d4f4f2b42bfd87124c754ad2
on the local runtime. Independent direct arithmetic checks:

- Fictional EUR fund local market 100 -> 108, NAV 98 -> 110,
  paid distribution gross 3 (net 2.3), unpaid gross 1 (net 0.8).
  Market gross accrued holding return 12%, NAV gross 16.3265%,
  premium +2.0408% -> -1.8182%, gross-gap attribution residual
  under 1e-12. Reference FX 1.20 -> 1.10: gross market base
  return 2.6666667%, net accrued base 1.8416667%. NAV observed
  after both valuation endpoints, explicitly not known then.
- Hypothetical stipulated opening ask and FX ask 101*1.21+0.5 =
  122.71 base; closing bid and paid cash net (107+2.3)*1.09-0.5 =
  118.637 base. Pending net entitlement 0.8*1.10=0.88 base
  reference; complete quote-based holding return withheld.
- Fictional USD fund price 50->51 reference +2%, NAV 50->52
  reference +4%; entry ask and fee 50.15, exit bid net 50.85;
  modeled quote-based return 50.85/50.15-1. Explicit 2-for-1
  closing units and halved closing marks leave reference
  return unchanged.
- Fixed 50% EUR gross market base return, 30% USD gross market
  return and 20% stipulated USD simple 4% ACT/365F rate over
  31 days gives 2.0012785388% one-period reference basket
  return, matches independent weighted computation. Replacing
  a positive-weight fund with a 10-hours earlier native mark
  or using restricted cash withholds. Mixed NAV/market bases
  reject. Late quote and late entitlement separately withhold.
- Synchronous stipulated ADR 23 USD versus 2 home shares
  worth 10 EUR each with 1.10 USD/EUR: conditional bundle 22,
  reference premium 4.54545%. Separate Asia reference home
  prices at earlier native cutoff withhold parity.
- Ruff passes on two new Python files. No added tests or
  new full-suite run. No real data acquired or modified.

Q026/Q028/Q030–033/Q040 and Q016 advance scoped financial
accounting/clock semantics under supplied hypothetical inputs.
Actual licensed NAV/traded prices/ADR ratios, distribution and
withholding evidence, real trading calendars, broker quotes/
costs, multi-period benchmark/rebalancing and official
constituent histories remain outside this scenario. This does
not constitute real empirical cross-market validation or a
completion of those external prerequisites.
