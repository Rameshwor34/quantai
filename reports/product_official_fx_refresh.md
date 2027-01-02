# Official published market context: ECB daily FX

Dec 31, 2026 — next increment after the verified replay/recovery build. This is
a bounded **direct current publication retrieval**, not streaming or executable
market data, new backtest evidence, real trading, or an equity/crypto integration.

## Source, rights and actual verification

- [ECB reference exchange rates and methodology](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html):
  ordinarily published around 16:00 CET on working days except TARGET closures,
  intended for information, not transactions. Publication dates may be revised.
- [ECB statistics reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html):
  free commercial/noncommercial reuse of ESCB statistics in standard formats
  with source acknowledgement and unmodified statistics/metadata; third-party
  data excluded without originator permission. The selected ECB-authored series
  identify source agency 4F0. Original byte export preserves metadata and
  explicitly attributes ECB statistics; no inferred license for other series.
- Fixed [official SDMX CSV endpoint](https://data-api.ecb.europa.eu/service/data/EXR/D.USD+GBP+JPY+CHF.EUR.SP00.A?format=csvdata&lastNObservations=5):
  D.USD/GBP/JPY/CHF.EUR.SP00.A only. Actual HTTPS response with Origin set to
  the project web origin returned HTTP 200, text/csv, access-control-allow-origin
  *, 4,589 bytes, SHA-256
  c196f67897ffee3d0dcb22aa9d4d7cc39596d5fbd9a7de314c4c1fc0c9c7d9fc.
  HTTP Date 2026-12-31 11:15:20 UTC; Last-Modified
  2026-12-30 14:57:03 UTC (server metadata, not observation publication proof).
  Each of four currencies has five normal declared observations on
  2026-12-23, 24, 28, 29, 30, with exact decimal strings. A standard-library CSV
  review and the TypeScript decoder independently checked 20 rows.
  No source data are bundled in the app or pushed; actual source download
  remains local to the retrieval session, with explicit user export available.

## Engineering and limitation repairs

The new interactive panel in Market Terminal performs a single explicit
read-only GET, no credentials, no referrer, no URI supplied by users, no
redirects, no automatic polling, no background cache, no upload. A 15-second
timeout, 30-second per-mounted-panel cooldown, 32 KiB streamed response
ceiling, exact series/unit/frequency/confidentiality/source/observation checks,
strict CSV quoting, normal positive decimal rate and precision checks, calendar
validation, distinct currency/date and five-per-series bounds with no missing
series prevent silent substitution. Failure or clear withholds the capture;
generation cancellation prevents late results replacing current state. A
SHA-256 of exact raw bytes is computed only on an admitted secure-context
response; original CSV and a separate provenance receipt are explicit exports.

The four cards show the exact latest available rate, date and calendar age.
An older-than-three-calendar-day date, response older than 15 minutes or
backward device clock withholds the headline rate; published history is still
clearly labeled. These thresholds are conservative UI policies, not exchange
session or market-quality guarantees. No weekend/holiday fill, no same-time
cross-asset substitution, no claim of authentic device clock/historical
arrival time, no model training or trade signal, no connection to tape replay or
execution code. The Windows preview CSP explicitly admits only the fixed
HTTPS ECB origin in addition to self; no new bridge privilege, remote app
navigation, permissions or arbitrary host. Android/iOS network availability,
actual current-data fetching and Blob download behavior require physical
testing even if builds pass. Browser export is not guaranteed on all native hosts.

## Remaining requested market connections

| Market | Verified source option and current limit | Required next gate |
|---|---|---|
| Bitcoin | [Coin Metrics community archives](https://github.com/coinmetrics/data/blob/master/LICENSE) CC BY-NC 4.0; [community API](https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md) noncommercial only. [Coinbase market data terms](https://www.coinbase.com/legal/market_data) limit external/derived and ML use. [Pyth July 2026 upgrade](https://www.pyth.network/blog/the-pyth-core-upgrade) now requires paid access. | License covering intended commercial display and any training; Nepal crypto transaction restrictions remain separate. Read-only research only. No provider access or trading endpoints enabled. |
| US equities | [Alpaca Market Data FAQ](https://docs.alpaca.markets/us/docs/market-data-faq): free real-time IEX is only one venue, not consolidated SIP. Credentials and terms/rights required. | Provider-authorized account and contracted coverage/redistribution plus quote/order semantics. No credential collection, subscription, account creation or order action. |
| S&P 500 | [FRED series notes](https://fred.stlouisfed.org/series/SP500) close-only data, copyright pre-approval; [S&P data licensing](https://www.spglobal.com/spdji/en/about-us/data-index-licensing/) separate rights. | Approved real-time external display, index value not trade/fill or total return. No scraping or disguised ETF substitute. |
| NEPSE | [NEPSE terms](https://nepalstock.com.np/terms-of-use) restrict use, external copying/storage and publication. | Written authorization/approved vendor and actual event/session data, do not scrape around restrictions. |
| Open official context | ECB FX current daily reference supports free authorized reuse within stated conditions. | Continue independent historical/vintage, physical host and quality validation; not substitutes for live trades. |

No finding in the 320-item financial-validity tracker is closed by this
increment. All earlier historical artifacts remain untouched. Production
launch, physical devices, signed packages, store payments, commercial data
rights, independent actual-market calibration and execution control remain
separate gates. This work is on the existing review branch only.

### Network/host fallback and verification boundary

The initial isolated Chromium actual-source click did not complete. Explicitly
using the environment's configured HTTPS proxy produced
`net::ERR_CERT_AUTHORITY_INVALID`; the application retained no result. TLS
verification was not disabled. Direct system HTTPS retrieval above succeeded
and the decoder admitted the actual response. To address this real portability
limitation, the separate local CSV importer verifies an independently supplied
SHA-256, rechecks the same structural contract, and visibly marks its clock as
local import, not source receipt. The current headline is withheld; the
historical observations can be inspected and the unmodified bytes exported.
The pin is not proof of publisher identity. No connection attempts, fake
source data, or permission escalation substitute for actual authorized data.

### Completed local checks

- Actual HTTP source bytes independently admitted by the TypeScript decoder (20
  observations, four currencies) and separately parsed by Python's CSV reader.
- JS tests: 17 invalid shape/value/date/unit/size/encoding controls, exact
  response/export digest, five hostile HTTP/size cases, local-pin success and
  mismatch, explicit GET/auth/referrer/cache/redirect settings.
- Native source-contract test suite: 33/33 unit cases; denies any additional
  desktop origin/wildcard/cleartext and retains zero bridge permissions.
- Scoped candidate web export: three real Chromium 152 viewport journeys
  (320, 390, 1440) with generated intercepted success, exactly two explicit
  requests including a 503 control, exact exports, actual downloaded ECB
  CSV pinned local import and byte-for-byte re-export, incorrect pin rejection,
  no silent retrieval on mount/reload/clear/import; three prior market-terminal
  replay/recovery journeys also passed. Browser actual HTTPS success not
  established; the generated route and imported source are explicitly separate.
- Public demo receipt preserved (323 pinned artifacts,
  ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418).
- Final root build: production static export and type checking passed; all
  three Chromium viewport journeys including actual downloaded file import
  and identical CSV re-export passed. The actual local file SHA-256 was
  c196f67897ffee3d0dcb22aa9d4d7cc39596d5fbd9a7de314c4c1fc0c9c7d9fc in
  every viewport. Root browser receipt SHA-256
  e8d01e27fc01f36a94bf9f78d66c11efcdd61001a581ed3b2dcc4230e524bc5f.
  Scoped candidate receipt SHA-256
  755b1d94edc8c6f8de55c87240f8aa7d9153349b72d32f1a7b6adc5ec8284481.
  Both exports preserved all historical public artifacts. Final exact scoped
  build plus native targets are the hosted CI gates; no final native test or
  store claim is made from these local results.
