# US equity and Bitcoin data: private, no-cost provider evaluation (2027-01-01)

## Source and restrictions
The [Twelve Data trial documentation](https://support.twelvedata.com/en/articles/5335783-trial) permits evaluation with trial symbols and a public demo API key. The [API introduction](https://twelvedata.com/docs/introduction/libraries) documents the REST endpoint, demo key, errors and need to keep private keys secret. [Individual pricing](https://twelvedata.com/pricing) and [business pricing](https://twelvedata.com/pricing-business) distinguish personal/internal evaluation from commercial external display. The provider's [data usage guidance](https://support.twelvedata.com/en/articles/18932660-how-you-can-use-the-data) distinguishes display from redistribution, including exports. Its [US equity coverage documentation](https://support.twelvedata.com/en/articles/9935903-us-stock-market-data) describes the default feed as a sample of approximately 5% of US trading volume, not a consolidated feed; exchange-specific entitlements still apply. No free commercial redistribution or paid app license is established.

Consequently this is a local developer diagnostic **not connected to the public Market Terminal**. No user key or account, data subscription, trade or wallet is needed. The fixed documented demo GET requests only the trial symbols AAPL and BTC/USD, daily interval, maximum five observations. No redirects, no repeating polling, TLS validation, fixed origin, bounded response, exact declared identity, checks of positive decimal OHLC and row ordering, finite precision and clock checks. The script requires explicit `--private-trial`. It emits source-free contract metadata and a byte digest, not prices, volume, OHLC rows, downloadable data or a normalized trade tape. No raw data were saved, placed in git, or given to customers. This is access and response-schema evaluation, not a legal determination, prediction, order system or coverage verification.

## Actual provider response (system HTTPS, not a fixture)
Two read-only initial schema checks and two implementation-verification calls, no credentials except public demo token. Final redacted diagnostic runs on Jan 1, 2027 UTC:

| Symbol | Response bytes | Receipt UTC | Native date labels (bounds) | Scope |
|---|---:|---|---|---|
| AAPL | 791 | 03:16:31.373126 | 5, 2026-12-24 to 2026-12-31 | provider-declared NASDAQ, USD, New York civil date; volume field present |
| BTC/USD | 658 | 03:16:33.276571 | 5, 2026-12-28 to 2027-01-01 | provider-declared Binance, USD, UTC date; no volume field |

Response SHA-256: AAPL `0b1d4e8bde7ec70b3ff56d884fa09854a759888fa69084c9b697041766ccf2ed`; BTC/USD `4a2b4579e35ac19dbc122a86eef327a17a4bc2ac3f6c6207c5c42234dcf73332`. Both final HTTP responses succeeded and matched the newly registered strict contract; identical bytes to the initial inspection. Both had a row for the applicable capture civil date; neither claimed final or current by this probe. In particular the Jan 1 BTC daily observation may still be developing. The historical publication time, independent price verification, actual exchange input coverage, full completeness, licensed display and streaming are not established. AAPL is a single company, not the S&P 500 index; a vendor crypto price is not execution and carries no transaction authorization in Nepal. No raw price values are disclosed.

## Run locally
`python scripts/probe_twelvedata_trial.py --symbol AAPL --private-trial`

`python scripts/probe_twelvedata_trial.py --symbol BTC/USD --private-trial`

Only rerun deliberately for evaluation. Wrong schema/status/identity, stale applicability assumptions, malformed dates/duplicates, invalid decimal fields or missing/extra bar fields fail closed rather than fabricating prices. No HTTP/network dependency in the generated automated tests. Contract gate checks 20 tests, including bounded one-shot request and no redirects. Neither data export nor public browser access is added. Commercial trial escalation requires the correct verified rights and source operator authorization, not a scrape or reuse of a public demo key as a production credential.

## NEPSE and S&P 500 remain separate
[NEPSE site terms](https://nepalstock.com.np/terms-of-use) restrict copying and redistribution without written permission. [Source Code MDP](https://sourcecode.com.np/product/mdp) asserts licensed data availability, and its [public documentation](https://data.smartwealthpro.com/documentation/) requires credentials. User approval has been requested for a no-cost sandbox inquiry, not a purchase; no contact has occurred. Independent exchange authorization, timestamps, sequence/recovery and written permitted use remain gates. The S&P 500 requires index-provider licensing rather than substituting an equity or ETF. No claims of public streaming or production/store readiness.
