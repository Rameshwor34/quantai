# Private portfolio intake and exact local snapshot (M1153–M1160)

This workflow is for **customer-owned, fixed, long-only portfolios valued locally**.
It does not connect to a broker or a market-data vendor, place orders, calculate
realized trading returns, provide investment advice, or establish the right to
redistribute supplied prices. No paid packages or APIs are required. The public
example is entirely generated; do not publish your actual input or aggregate
receipt to GitHub, a shared folder, or a public dashboard.

## Try the supplied generated example

From the repository root, use a local Python 3.12 interpreter:

~~~powershell
python -I -S -B scripts/validate_private_portfolio.py create scripts/fixtures/private_portfolio_intake_demo.json
~~~

This prints an aggregate snapshot to the local console, without creating any
output files. To retain a receipt, choose an **existing** local output parent
outside public source control and a new filename:

~~~powershell
python -I -S -B scripts/validate_private_portfolio.py create scripts/fixtures/private_portfolio_intake_demo.json --out artifacts/private-portfolio-demo-fresh.json
~~~

The CLI cannot overwrite an existing receipt. Record the receipt file SHA-256
independently and use it with the original input to verify exact recomputation:

~~~powershell
$pin=(Get-FileHash artifacts/private-portfolio-demo-fresh.json -Algorithm SHA256).Hash.ToLower()
python -I -S -B scripts/validate_private_portfolio.py verify scripts/fixtures/private_portfolio_intake_demo.json --receipt artifacts/private-portfolio-demo-fresh.json --expected-sha256 $pin
~~~

The digest is byte identity, **not** a digital signature or independent proof of
accurate prices, data rights, balance ownership or genuine market information
availability. A newly calculated digest for demonstration is not a historical
independent attestation.

## Prepare your own local JSON

Make a private copy of the generated example and replace only its example data.
All keys shown in it are required, with no extra fields. Keep the source JSON
under 512 KiB and avoid links/reparse points. Currency codes are declared,
three-uppercase-letter identifiers: specify the number of minor decimal digits
your account/provider actually uses (0–4). Codes and precision are **not**
automatically inferred or authenticated against ISO 4217.

- Keep the explicit schema, offline mode and fixed-long-only holding basis.
  Supply a declared base currency and another declared anchor currency, even if
  no anchor conversion is needed. Use the cash/positions snapshot clock as
  the valuation clock; both must be identical canonical UTC timestamps.
- Cash balances use decimal strings in each currency's **major** units,
  e.g. USD digits 2 and "100.00" represent exactly 10,000 USD minor units.
  JPY digits 0 and "1000" represent exactly 1,000 stated minor units.
  Cash must be nonnegative. Duplicated cash currency rows are rejected.
- Each position has a unique declared instrument identifier (uppercase
  letters, digits, underscores and hyphens, first character a letter).
  Supply positive decimal quantities and units per lot. Thus a quantity of
  "1.5" units with a lot size of "0.5" admits exactly 3 lots; a quantity
  of "1.55" with that lot size is rejected rather than rounded.
- Use a price basis of "major_per_unit" or "major_per_lot" on each position
  and its mark. With price "10.00" major per unit and a lot size of "0.5",
  the native valuation mark is 500 minor units per lot in a 2-digit currency.
  Price "0.01" for the same lot would produce half a minor unit and is rejected.
  For price "11.00" major per lot there is no lot-size multiplication.
  The nested mark currency and price basis must match the holding. If no mark
  is available, use the JSON literal null for the entire nested mark.
- FX quote decimal "1.2" with from EUR and to USD means 1.2 USD major units
  per 1 EUR major unit. It is not a quote per 100 EUR. Each unordered pair
  appears at most once; conflicting reciprocal rows are refused. Decimal
  strings have at most 18 integer digits and 12 fractional digits, without
  exponents or commas. Reduced FX numerator and denominator must each fit the
  native engine's 1e9 bound. Cash and per-lot marks fit 1e12 minor units;
  lots fit 1e6 per position. At most 16 currencies and 64 positions are admitted.
- Every supplied local mark and FX rate has an event clock and observation
  clock in canonical UTC seconds; event <= observed <= valuation. Quotes
  observed in the future are rejected, even if unrelated to a current holding.
  Freshness uses valuation minus event clock, with explicit maximum ages
  from 1 second to 31 days. Stale quotes remain documented as unavailable;
  no forward-fill, estimate or new quote is generated.

## How valuation and missingness work

Let quantity be q underlying units and a declared lot size be l. Require
n = q/l to be an exact positive integer. For a major-unit mark p, and currency
minor precision d, require m = p*l*10^d to be an exact positive integer when
the quote is per underlying unit. For a mark per lot, require m = p*10^d.
The native fixed-basket engine values n*m local minor units exactly.

With rate R base-major per local-major and base precision b, the native
factor is R*10^b/10^d base minor per local minor. Use a fresh direct quote or
its exact reciprocal; if unavailable, use only the declared two-fresh-edge
anchor route. If a direct quote and alternate anchor route disagree, keep
the direct route and disclose disagreement, not an arbitrage claim.
Every active currency must be fully covered. A stale/unavailable position
mark or missing fresh FX path yields null whole-portfolio NAV, cash/position
split and all currency weights. A complete unaffected currency can retain
its own value; it is not silently promoted to total NAV.

When NAV is complete, exposures use weights w(c)=V(c)/NAV,
with exact rational numerators/denominators serialized as strings. Currency
denomination concentration HHI = sum w(c)^2 and non-base currency fraction
measure denomination of the marked basket, not underlying macro exposure,
cashflow risk, VaR, liquidity, or future losses. The existing engine's
historical opening clock is an internal unused placeholder for this adapter:
only the supplied valuation instant is evaluated. No opening-to-closing
attribution or performance is claimed.

## Generated arithmetic oracle

The sample has synthetic USD, EUR, JPY and GBP active balances plus inactive
CAD. EUR 1.5 units at a half-unit lot size become 3 lots, EUR 500 cents/lot.
The JPY path uses EUR/JPY reciprocal then EUR/USD; the GBP-to-USD rate
uses reciprocal USD-to-GBP. Base currency is USD with 2 minor digits.

| Currency | Exact value (USD minor units) |
|---|---:|
| USD | 10,000 |
| EUR | 4,200 |
| JPY | 3,750 |
| GBP | 2,750 |
| CAD | 0 |
| Total | 20,700 |

Total cash is 13,150 USD minor units; position valuation is 7,550. Non-base
denomination fraction is 107/207. The example tests stale direct FX fallback,
direct/anchor disagreement, unsupported quotes, fractional base minor units
without rounding, missing marks, and restrictive input checks.

| Milestone | Deliverable |
|---|---|
| M1153 | Human-readable bounded private JSON schema, exact required fields and clocks |
| M1154 | Declared currency precision and exact decimal cash-to-minor admission |
| M1155 | Integer lot conversion, consistent quote basis and exact mark representation |
| M1156 | Duplicate, FX orientation, observed-clock and freshness gate |
| M1157 | Native exact current-snapshot reuse, route diagnostics and null complete NAV |
| M1158 | Rational currency valuation, cash/position split and denomination concentration |
| M1159 | Aggregate-only receipt, local opt-in no-overwrite CLI and pinned source recomputation |
| M1160 | Generated onboarding example, independent arithmetic, hostile-input and privacy tests |
