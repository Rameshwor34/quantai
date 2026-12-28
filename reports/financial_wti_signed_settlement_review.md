# B68 — Actual signed WTI settlement evidence, futures variation and archive rollover

**Q061–064, Q101, Q103, Q109, Q115, Q117, Q118.** A bounded documentary
review of the May 2020 NYMEX WTI contract; not a trade, a historical
strategy backtest, an actual broker or clearing ledger, or an investment
return. No order routing, market account, proprietary dataset or
original source file is included.

## Source evidence and contract identity

The [CFTC November 2020 staff report](https://www.cftc.gov/media/5296/InterimStaffReportNYMEX_WTICrudeOil/download)
(especially sections III.B/III.C and IV.A), and its
[public release](https://www.cftc.gov/PressRoom/PressReleases/8315-20)
describe the May 2020 physical-delivery WTI contract's closing settlement
on April 17/20/21: 18.27, -37.63, and 10.01 USD/barrel. April 21 is the
expiration day, not the negative settlement day. The CFTC confirms a
contract multiplier of 1,000 barrels and Cushing delivery; a CME
[contract specification](https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude/specs)
confirms 0.01 USD per barrel as a tick ($10 per contract). The
[CFTC separate cleared derivatives study](https://www.cftc.gov/media/5971/InterimStaffClearedDerivativesMarket0420_0621/download)
explicitly excludes the April 21 relative price-change result on the
negative-to-positive transition from a gains ranking. The EIA's
[May 2020 report](https://www.eia.gov/outlooks/steo/archives/May20.pdf)
also confirms the negative April 20 future settlement; its
[storage and liquidity analysis](https://www.eia.gov/todayinenergy/detail.php?id=43495)
distinguishes nearby expiry from other oil benchmarks. The CFTC study
does not establish individual causal trading explanations.

For the same three date labels, independently formatted US EIA
[Contract 1 history](https://www.eia.gov/dnav/pet/hist/RCLC1D.htm),
[Contract 2 history](https://www.eia.gov/dnav/pet/hist/rclc2D.htm)
and [Cushing WTI spot history](https://www.eia.gov/dnav/pet/hist/RWTCD.htm)
were reviewed. The [EIA table definitions](https://www.eia.gov/dnav/pet/TblDefs/pet_pri_fut_tbldef2.asp)
identify sequential delivery-month aliases and a 2:30 p.m. official closing
price basis. CFTC documentation independently identifies the actual May
contract expiration on April 21. We do not extrapolate daily contract
identities outside these explicitly checked four trade-date labels (April
17, 20, 21, 22). The [EIA futures table](https://www.eia.gov/dnav/pet/PET_PRI_FUT_S1_D.htm)
states prices beyond April 5, 2024 are not available; a fresh archive
page release label does not establish new observations. This is dated
provider coverage evidence, not a complete incident history or a
successful replacement feed.

A minimal manually reviewed factual witness, not a downloaded series
or a reproduction of commercial source tables:

| Date label | Named May USD/bbl | CFTC May minus June USD/bbl | EIA spot USD/bbl |
|---|---:|---:|---:|
| 2020-04-17 | 18.27 | -6.76 | 18.31 |
| 2020-04-20 | -37.63 | -58.06 | -36.98 |
| 2020-04-21 | 10.01 | -1.56 | 8.91 |

Inversion of the CFTC stated calendar differences implies June reference
levels 25.03, 20.43, 11.57; all three independently displayed EIA next
contract labels match exactly, as do all three EIA front labels against
the CFTC named May reference. Six price comparisons and six bounded
alias identity checks are documented. This is concordance between two
government publications based on the same NYMEX underlying prices, not
independent venue ticks or licensed live exchange data. The exact original
provider/strategy receipt times, bid/ask, fees, exchange messages, company
positions and historical revisions are not verified. EIA source notes
identify NYMEX as upstream; commercial redistribution and product-use
rights are not inferred from public availability. The small factual
reference points support this documentary check only; no raw price files,
charts, copied data tables, market-order streams or restricted datasets
are committed.

## Signed arithmetic and identity boundary

The typed unit registry now admits three **additional distinct kinds**:
named futures settlement quote (integer signed settlement ticks),
commodity spot reference (exact displayed cents, not a spot execution
tick), and oriented near-minus-deferred futures spread quote (distinct
contract IDs, signed spread ticks). Same numerical scale does not permit
interchange across kinds, identities or orientation. The pre-existing
positive-domain equity, index and FX rules remain. Previous receipt
schema and all prior kind conversions remain byte-compatible; the B54
CPI typed report re-runs with identical SHA-256
`74c3600b8584b45d2e8fd813ccdd16b093c3bec9c2f4c3dc651509e6c158db76`.

For a **stipulated** fixed signed contract count q, reference mark P
in USD/barrel and multiplier B = 1,000 barrels, cash-equivalent mark
change is q × B × (P_t − P_prev). No broker cash movement is assumed.
Signed price differences are retained, not treated as negative total
investment returns or missing rows.

| Documentary mark interval | Long one hypothetical contract | Short one hypothetical contract |
|---|---:|---:|
| Apr 17 to Apr 20 | -$55,900 | +$55,900 |
| Apr 20 to Apr 21 | +$47,640 | -$47,640 |
| Sum of two hypothetical differences | -$8,260 | +$8,260 |

Even a single hypothetical contract can have a daily cash-equivalent
mark change larger than a deposit. Neither the actual collateral,
margin obligations/schedule, account eligibility, trade execution nor
maintenance/replenishment are known. No funded return denominator is
given. Positive-only price relative changes are not portfolio returns;
the actual two signed transitions remain null for relative and log
return. The April 21 mark is explicitly at the last trade boundary.
No actual variation settlement, delivery, post-expiration continuation
or liquidation is inferred.

The same-label future minus spot references are -0.04, -0.65 and +1.10
USD/barrel, not synchronized prices or an executable arbitrage.

At the next reviewed April 22 label, EIA Contract 1 is now June, with
a reported reference of 13.78. Subtracting the previous front alias
(10.01 May) incorrectly yields 3.77 USD/barrel; comparing the same
June named contract (11.57 to 13.78) gives 2.21. The 1.56 difference is
the alias/roll identity effect, not a realized roll profit or carry
return. The typed compatibility gate rejects May-to-June substitution.
The second-slot alias becomes July upon expiry, but no July result is
used. No generic front-contract continuation beyond checked dates.

## Test evidence

`python scripts/audit_signed_crude_quote.py` executes entirely offline
using documentary facts with source links above. Repeated stdout
SHA-256 `70adb8929c84a0858ecc2e963db8e4858c567c33ac0718e88c3e526d4d024c59`
identical; 12 direct independent Decimal mark/spread/spot arithmetic
checks, six archive quote comparisons and six identity comparisons.
Full Ruff passed; 94 tests (54 new signed-domain/roll cases, 28 existing
typed economics, 12 existing paper variation tests), zero failures/skips.
No old raw public artifacts, financial campaign, release, or actual
customer records changed.

Q061/Q062/Q064 retain scoped implementation; real named contract and
alias facts add evidence without a trading replay. Q063 remains partial
because actual physical delivery and counterparties remain unverified.
Q101/Q103 retain partial independent-source and historical receipt gates.
Q109/Q117 gain a bounded actual discontinued archive note and exact
delivery-month mapping, not all-provider migrations, outage recovery,
or full history. Q115/Q118 remain partial for cross-asset integration and
admission on real rights-cleared datasets; signed crude price domains
and actual zero-crossing witness are implemented without weakening the
positive-equity rules.
