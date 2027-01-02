# Fractional spot precision

The Trading Desk has a separate local spot limit review with explicit base
asset, quote asset, base amount scale, price scale and quote settlement
scale, each scale independently 0–12 decimal places. It does not
infer venue rules, actual currency minor units, token identities, or
USD equivalence. No market or custody service is connected.

For base atomic amount q at scale b, integer price p at scale d, and
quote settlement scale c, gross notional in quote atoms is the exact
rational q*p*10^c / 10^(b+d). Tick and quantity-step checks occur in the
declared integer grids. Exact rational gross is compared to minimum and
maximum quote notional thresholds before any rounding. A sub-one-quote-atom
notional is withheld. Input size and output atoms are bounded.

For the full-limit hypothetical, a buy principal rounds upward, a sell
gross rounds downward, and the variable fee independently rounds upward
from exact gross times the whole declared basis-point rate divided by
10,000, plus one fixed quote fee. This is a stipulated convention, not a
verified exchange fee schedule. No credit to available base from unsettled
purchases or to settled quote from unsettled sales; sell fees require
settled quote balance. No margin, borrowing, shorting or FX conversion.

The fictional XCOIN/EUR example has 0.025 base units at a price of
1234.5678 EUR/base: exact gross 30.864195 EUR, floor 30.86 EUR, ceiling
30.87 EUR, and modeled fee 0.05 EUR at 10 bps plus 0.01 EUR fixed.
The modeled buy consumes 30.92 EUR; it does not establish a fill or price.
This example is generated and does not refer to any actual asset or quote.

Before integration with a market, independently verify instrument/venue
metadata, price and quantity scale, min/max rules, fee denomination and
rounding, observation clocks, rights, account custody and settlement.
A [separate fractional displayed-depth scenario](trading_fractional_depth.md) models declared prices and rounding sensitivity. No derivatives, market-data feed, portfolio
conversion or broker execution is implied. The prior USD whole-unit
receipt and paper rehearsal remain unchanged.
