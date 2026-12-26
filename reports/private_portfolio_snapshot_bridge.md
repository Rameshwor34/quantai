# Private unchanged-endpoint portfolio snapshot bridge (M1665–M1672)

Compare two independently pinned, authorized, complete single-snapshot holdings
valuations using existing native table intake. This is an exact endpoint mark
and FX reconciliation, not realized P&L, a return calculation, securities advice,
a flow or transaction reconstruction, operational finance system, or evidence
of no intraperiod activity. Equal endpoint holdings do not prove unchanged
holdings throughout the interval. Generated example only; no separate external
prices, true account balances or broker feed accessed.

## Inputs and withholding

Each prior/current endpoint separately uses the neutral M1569 CSV-table or
native JSON contract plus independently pinned explicit config and one pin per
source. See reports/private_portfolio_table_intake.md. Mix formats if needed;
each endpoint normalized and valued by existing exact native intake. All
cash currencies including zeros, marks (present or absent), directional FX
quotes, clocks, lot and price basis explicitly declared. The bridge requires:
identical currency set and minor digits; identical underlying unit quantities,
lot size, quote basis and instrument/currency identities; identical all-currency
cash balances; same declared base/anchor and maximum-age policy; strictly
increasing valuation time; complete native NAV at both ends.
Decimal text differences representing equal exact rational values are permitted.
No cash flow, positions added/removed, split/lot changes, currency changes,
new price/FX inference or economic-equivalence mapping. Even if native lot
counts happen to match, changed underlying quantity or lot size withholds.
Stale marks or unresolved FX withhold all amounts, not only affected currency.
Incompatible or incomplete endpoints report reason codes and coverage;
both endpoint NAVs, all attribution numbers and currency monetary rows are
withheld (null/empty). Byte identity and adapter/source digests are not account
ownership, quote authenticity or historical vintage evidence.

## Exact arithmetic

For a currency let C be unchanged cash, P0/P1 prior/current local position
minor-unit subtotals of the unchanged underlying basket, and R0/R1 exact
native base-minor per local-minor factors from supplied fresh FX routes.
For complete currency endpoints:
- prior NAV = (C+P0)*R0, current NAV = (C+P1)*R1
- local price effect = (P1-P0)*R0
- cash FX effect = C*(R1-R0)
- opening position FX effect = P0*(R1-R0)
- pure FX effect = sum of those two FX effects
- price-FX interaction = (P1-P0)*(R1-R0)
- change = current NAV - prior NAV = local price + pure FX + interaction

Instrument-level native per-lot mark deltas times unchanged lot counts are
summed and independently compared to P1-P0. Independent bridge arithmetic
is compared field-for-field to the existing native fixed-basket component
implementation; endpoint totals checked against exact native receipt NAV.
Aggregate residual must equal exact rational zero, not a tolerance. Inactive
currencies zero and independently checked against native zero components.
Monetary effects serialized as rational declared base minor units.
Report exact route-label changes separately (direct versus fixed-anchor etc);
a changed route is not proof of arbitrage. Source revisions and differing
mark observations can affect endpoint values. The bridge does not attribute
changes to actual trades, corporate actions or intraperiod cash flows, or
assert this is a continuous-path performance measure.

## Milestones and evidence

| Milestone | Research/industry value |
|---|---|
| M1665 | Reuse strict native CSV/JSON normalization and independent input/config pins per endpoint; traceable input and native aggregate lineage |
| M1666 | Underlying unit/lot/basis, explicit cash, identity/currency precision and fixed-policy checks; no false unchanged-portfolio assumption |
| M1667 | Increasing valuation clocks, each native endpoint fresh/complete; withhold both endpoint values and all amounts on incompatibility |
| M1668 | Exact independent local instrument mark delta and prior-factor price effect; no money rounding or inferred flows |
| M1669 | Separate cash FX, opening position FX, pure FX and price/FX interaction; exact zero residual, independent native component parity |
| M1670 | Currency-level private detail, route-label change disclosure and exact aggregate endpoint NAV reconciliation; not realized P&L |
| M1671 | Deterministic aggregate private receipt with original input/config, normalized/native/adapter pins; optional atomic no-overwrite and pinned verification |
| M1672 | Generated independent endpoints, signed price/FX matrix, withholding/route/identity controls and four twice-repeated actual CLI cases |

## Reproduce privately

Prior native synthetic file and config reuse M1569 existing fixtures:
- tests/fixtures/private_portfolio_table_native_synthetic.json
  SHA 44194616a9f9d6076eb279c1effe564a2883517d177434a28c1122359aa71342
- tests/fixtures/private_portfolio_table_config_synthetic.json
  SHA 14b31385172d6d065cb34d09e03cf9b44a09aba53fdaf2084348d12c98ef5170

Current generated fixture:
- tests/fixtures/private_portfolio_snapshot_current_synthetic.json
  2766 bytes SHA fd447451dafaef49015d6a32e964e2206aa114db135f2939b73c2b7011144d4b
- tests/fixtures/private_portfolio_snapshot_current_config_synthetic.json
  614 bytes SHA ac28fd6492b704cf02656295cae7fae03e3857a28383e487092cb7fdc0c0a8eb

    python -I scripts/audit_private_portfolio_snapshot_bridge.py --prior-format native_json --prior-native-json tests/fixtures/private_portfolio_table_native_synthetic.json --prior-expected-native-json-sha256 44194616a9f9d6076eb279c1effe564a2883517d177434a28c1122359aa71342 --prior-config tests/fixtures/private_portfolio_table_config_synthetic.json --prior-expected-config-sha256 14b31385172d6d065cb34d09e03cf9b44a09aba53fdaf2084348d12c98ef5170 --current-format native_json --current-native-json tests/fixtures/private_portfolio_snapshot_current_synthetic.json --current-expected-native-json-sha256 fd447451dafaef49015d6a32e964e2206aa114db135f2939b73c2b7011144d4b --current-config tests/fixtures/private_portfolio_snapshot_current_config_synthetic.json --current-expected-config-sha256 ac28fd6492b704cf02656295cae7fae03e3857a28383e487092cb7fdc0c0a8eb

For CSV mode use --prior-format csv_tables (or --current-format) and each
of currencies,cash,holdings,marks,fx side-specific path and expected pin,
plus that side's config and config pin per M1569. No normalized or financial
files written by default. --write-receipt creates new private aggregate file
without overwrite; --verify-receipt plus --expected-receipt-sha256 verifies
independent pin and exact full recomputation. Exit 0 complete/verification,
3 structurally valid but withheld, 2 invalid pin/source/file operation.
Any aggregate with money is sensitive; do not publish actual personal receipts.

## Generated actual oracle and repeated evidence

Both holdings snapshots same 3 positions, five currencies, explicit cash, same
UTC time of day Jan 2 then Jan 3 2026. Current synthetic EUR/GBP/JPY marks and
FX changed, USD base, EUR anchor. Exact prior NAV 20700 and current NAV 23700
minor USD; delta 3000. Independent local price 385, cash FX 850, opening
position FX 4900/3, pure FX 7450/3, interaction 395/3, residual zero. Currency
changes EUR1500, JPY1450, GBP50, CAD/USD zero. These are generated
arithmetic witnesses, not profit, finance or performance evidence.

Four fresh CLI cases independently repeated twice, byte-identical:

| Case | Bytes | SHA-256 |
|---|---:|---|
| Native JSON → native JSON complete | 7122 | 7fc07db3d8ebadfae465db168f83347e91938a3e0ce5001628c94253f5e53404 |
| CSV prior → native JSON current complete (identical attribution) | 7508 | 1787490cf027ed37479adc71c587ee9957a78e8fa47fde86115c1461a4682439 |
| Generated temporary changed cash (withheld) | 3321 | e991713d384d97fbe9eed10a000523709b290fa66e6b0c009d2bbeddcb761e84 |
| Generated temporary missing current mark (withheld) | 3319 | 0cce63b23ed5cb83c6cbf299a0fd8d9103d290a7ec4afc287b175792869dac29 |

Changed cash temporary JSON canonical variant sets EUR cash to 21.00
SHA 93e10f7e72f7cf5ffe4bb386d10bd9d6940ad269dcea9ab32158e94fb3e895ba.
Missing mark temp variant sets first current position mark null
SHA 3c8953d1bb031851912c753b883fa6e4ff21f670a97b17448cc52547c5fb01e5.
Both cases exit 3 with all financial amounts withheld, no guessed flow.
28 focused tests including exact 3x3 signed price/FX matrix, unchanged exact
decimal equivalents, zero-change oracle, route changes without economic
difference, changed units/lot/currency/precision/base/age/clock and missing
marks/FX, exact pinned verification and atomic no-overwrite. Ruff passed.
No real customer files, network calls, actual financial orders, paid work or
source authenticity added.
