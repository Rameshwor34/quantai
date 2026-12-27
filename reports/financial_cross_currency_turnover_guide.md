# Q038: Cross-currency turnover proxy and missing FX support

    python scripts/audit_cross_currency_turnover.py --input scripts/fixtures/cross_currency_turnover.synthetic.json

Explicit fictional expected roster, raw local closing price in minor units, share volume and currency-specific minor units per major unit. Local close-times-volume is only a turnover/liquidity proxy, not exact executed trade notional. Base-major proxy = local-major proxy times the stipulated base-major / local-major FX reference ratio. No inverted or implicit cross rates. FX source clock must not exceed the bar close and FX availability must strictly precede decision issue. Late revisions cannot change earlier observations. Stale FX, absent raw bars or same-clock arrivals withhold conversion. The full roster ranking is withheld unless every expected row supports conversion; supported subset is ordered by exact converted amount, with asset identity only a deterministic tie-break.

Generated example: 120,000 JPY becomes 800 USD; 9,500 EUR becomes 10,450 USD; 10,000 USD stays 10,000 USD. Thus the supported subset is EU, US, JP. Direct local numerical ranking across incompatible currencies is invalid. UK lacks a fresh FX mark, CA's close is not yet available at the strict issue clock, and one expected asset has no bar. Three of six support the base proxy; full ranking withheld.

Reference FX is not executable, raw close is not the intraday execution-weighted average, and no observed cross-market liquidity claim follows. Actual rights-cleared venue-specific raw price/volume, trading calendars, security identity, source vintage and historical availability of appropriate FX marks remain required before real research.
