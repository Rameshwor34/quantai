# Private portfolio hypothetical stress intake (M1265–M1272)

This offline risk workflow takes two explicit local JSON files: a private
fixed long-only portfolio admitted by M1153–M1160 and an independent
hypothetical scenario document. No data or orders leave the process.
It is deterministic arithmetic, **not** a forecast, stress probability,
approved risk model, executable FX or equity quote, liquidation valuation,
realized P&L, or recommendation. No liabilities, leverage, trades,
liquidity/fees, margin or actual settlement are inferred. The supplied demos
are generated, not customer portfolios.

## Local onboarding

From the repository root, preview the existing generated portfolio and
the generated stress inputs without writing a file:

~~~powershell
python -I -S -B scripts/validate_private_portfolio_stress.py create --portfolio scripts/fixtures/private_portfolio_intake_demo.json --scenarios scripts/fixtures/private_portfolio_stress_demo.json
~~~

Retain an aggregate receipt only by selecting an existing private output
parent and a fresh path:

~~~powershell
python -I -S -B scripts/validate_private_portfolio_stress.py create --portfolio scripts/fixtures/private_portfolio_intake_demo.json --scenarios scripts/fixtures/private_portfolio_stress_demo.json --out artifacts/generated-stress-fresh.json
~~~

The same input bytes deterministically produce the same canonical output.
The CLI uses exclusive no-overwrite publication; it refuses an existing
output. Record all three file digests independently and verify against both
original source files:

~~~powershell
$p=(Get-FileHash scripts/fixtures/private_portfolio_intake_demo.json -Algorithm SHA256).Hash.ToLower()
$s=(Get-FileHash scripts/fixtures/private_portfolio_stress_demo.json -Algorithm SHA256).Hash.ToLower()
$r=(Get-FileHash artifacts/generated-stress-fresh.json -Algorithm SHA256).Hash.ToLower()
python -I -S -B scripts/validate_private_portfolio_stress.py verify --portfolio scripts/fixtures/private_portfolio_intake_demo.json --scenarios scripts/fixtures/private_portfolio_stress_demo.json --receipt artifacts/generated-stress-fresh.json --expected-portfolio-sha256 $p --expected-scenarios-sha256 $s --expected-receipt-sha256 $r
~~~

Digests calculated during onboarding demonstrate exact byte checks; they are
not external signatures or independent authentication of the supplied
holdings, prices, clocks, FX, scenario model, or data rights. Actual portfolio
inputs and resulting **aggregates remain financially private**. Do not commit
them to a public repository or upload them to an external service.

### Define shocks unambiguously

Keep the input schema, hypothetical mode, portfolio base currency, explicit
percentage units, FX direction, multiplicative overlay convention, and
unlisted-shocks-zero declaration in the generated JSON. Every key is required;
extra fields, duplicate JSON keys, duplicate shock rows or unsupported values
are refused. Maximum 256 KiB scenario file, 16 scenarios, sequential integer
scenario IDs starting at 1. A scenario with all three empty arrays is the
documented no-shock control.

- Currency-price shocks apply to every **position** denominated in that declared
  currency, not cash. An empty holding-currency group is not accepted as
  a local-price shock target.
- Instrument-price shocks apply only to the named held instrument. Its local
  price multiplier composes with the currency multiplier multiplicatively,
  not by replacement. For example −10% currency and +20% instrument yield
  0.9×1.2 = 1.08 of the original local mark.
- FX shocks apply to both local cash and marked positions of active nonbase
  currencies. The factor is expressly base-major currency per local-major
  currency. A −5% EUR FX shock in a USD-base portfolio multiplies resolved
  USD-per-EUR by 0.95. It does not shock EUR-per-USD by 0.95. Base FX and
  inactive currency FX shocks are rejected. The existing direct/reciprocal/
  anchor resolution is retained rather than recalculated with fictional quotes.
- Enter percentage numbers as plain decimal strings (no exponent, comma,
  leading plus, JSON numeric float or nonfinite token), at most six fractional
  digits. Bounds are strictly greater than −100% and at most +500%, yielding
  strictly positive factors. Fraction conversion is exact. This domain does
  not admit zero price, write-off or liability cases.
- Unlisted shock entries explicitly mean zero percent. There is no fitted
  probability model, scenario ranking, stochastic estimate or suggested shock.

The original native intake admits only exact fixed long-only positions and
cash, declared minor-digit precision, and observed/fresh marks/FX. When any
active mark is stale or absent or a fresh conversion path is unavailable,
whole-portfolio NAV is null. The stress workflow withholds **all scenario
monetary amounts**, including otherwise complete currencies; there is no
partial valuation promoted to a full stress.

## Exact decomposition and native reconciliation

For each currency let C be local cash in integer minor units, P_i the local
marked minor value of position i, P = sum P_i, s the existing exact base-minor
per local-minor conversion factor, g its currency-price multiplier, h_i the
instrument overlay multiplier, and f its FX multiplier.

~~~text
P_g = g * P
P_gh = g * sum(P_i * h_i)
V0 = (C + P) * s
V1 = (C + P_gh) * s * f
Delta = (P_g - P)*s                       currency-price effect at baseline FX
      + (P_gh - P_g)*s                    instrument overlay at baseline FX
      + C*s*(f - 1)                       cash FX
      + P*s*(f - 1)                       opening-position FX
      + (P_gh - P)*s*(f - 1)              combined price×FX interaction
~~~

The instrument overlay includes the local currency/instrument multiplication.
Its FX interaction is in the final term, not a duplicate local effect.
Every per-currency and aggregate cash/position split and total change
reconciles exactly; residual must equal zero. The adapter independently
runs the existing native currency-only scenario on the same baseline,
compares its per-currency and total stressed value to the local currency/FX
predecessor, then adds the instrument overlay at stressed FX. All outputs
are exact Fraction numerators and denominators serialized as decimal strings;
fractional base minor units are not rounded or mistaken for settlement units.

Only aggregate scenario IDs, currency codes, shock counts, currency-level
multipliers, missingness and currency-level monetary components are exported.
Instrument names, quantities, original price rows and raw instrument shock rows
are absent. The receipt's canonical body digest and source byte digests are
validated by recomputation, not a cryptographic signature.

## Independent generated witness

The source private-demo portfolio has base NAV 20,700 USD minor units.

| Scenario | Stressed NAV | Exact change (USD minor units) |
|---|---:|---:|
| 1 no shock | 20,700 | 0 |
| 2 currency + instrument + FX | 203143/10 | -3857/10 |
| 3 currency-only and FX | 32,350 | +11,650 |

In scenario 2, EUR positions are first shocked −10% then instrument overlay
+20%, while EUR FX loses 5%; EUR total change is -366/5. Its separate
currency-price effect -180, overlay +324, cash FX -120, baseline position
FX -90, and price×FX -36/5 sum exactly. JPY conversion +10% contributes
+375; GBP instrument −25% contributes -1375/2. The total stressed cash is
13,105 and position value 72093/10. Scenario 2's change fraction of baseline
is -3857/207000. No-op and currency-only oracle also reconcile exactly.

Two isolated generated-demo runs completed in 0.203 and 0.187 seconds and
produced identical 24,135-byte receipts, each independently verified
against the two original input pins and receipt pin. Portfolio-demo SHA:
1675960737a2cc37f5d5556fdd892c676381e7e8c9d78bffc23495c35eea00d7.
Scenario-demo SHA:
61d003f4ee3c35a261361835149d4a1c444dd93beaf3d49dd4c01b2212a7175e.
Receipts SHA:
**01ac6ca9f6e6026f58280805c2bc543954878646455474625c4b51ffc585c02f**.
Canonical body SHA:
**883ae24b0c77fbb17a76b2e77579672b8cb0e7d550896ab58f7036ca5bc3adb3**.
45 focused tests passed and repository-configured Ruff clean. Tests include
hand decomposition/interaction, different same-currency holdings, fractional
minor-unit stress at positive extreme, fixed-route FX, stale/missing null
gate, inadmissible inputs, opaque private keys, independent pins plus
tampered-source/receipt refusal, CLI no-overwrite and generic error output.

| Milestone | Deliverable and practical value |
|---|---|
| M1265 | Separate local private scenario JSON with declared orientation and bounds |
| M1266 | Exact currency/instrument/FX multipliers and strict keyed admission |
| M1267 | Native currency-only reconciliation plus multiplicative instrument overlay |
| M1268 | Complete-baseline gate and whole-scenario withholding on missingness |
| M1269 | Exact cash, position, price, FX and interaction contributions |
| M1270 | Aggregate privacy, exact body/source identities and independent pins |
| M1271 | Local no-overwrite CLI and two generated receipt replays |
| M1272 | Independent hand oracles, adversarial tests and local risk-intake guide |
