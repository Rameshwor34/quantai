# Private neutral market OHLCV support audit (M1361–M1368)

This local adapter admits explicitly normalized customer-owned or authorized
market OHLCV data, not a vendor feed or a raw proprietary export. Generated
fixture demonstrates the exact neutral interchange contract. No actual customer
data, license clearance, API, market forecast, trading or data redistribution.
The user must verify source rights, exact units, corporate-action basis,
and whether the declared timestamps are independently supported.

## Format

Use the ASCII comma-separated header exactly:

    instrument,bar_start_utc,bar_end_utc,available_at_utc,open,high,low,close,volume

Rows have no quoted, scientific-notation, whitespace-trimmed or missing cells;
consistent LF or CRLF only; strict increasing (UTC bar start, instrument)
order without duplicates. Identifier syntax is 1–64 restricted ASCII characters.
All five numbers use bounded decimal strings (15 integer, 12 fractional digits)
with positive prices, low <= min(open,close) <= max(open,close) <= high,
and nonnegative volume. A real zero volume remains distinct from an absent row.
No split/dividend adjustment, currency conversion, contract multiplier or
volume units are inferred by this adapter.

Metadata is a separate bounded strict ASCII JSON object and must match
tests/fixtures/private_market_ohlcv_metadata_synthetic.json. Exact source scope,
price adjustment basis, raw reported volume basis, UTC, interval, calendar,
grid start/end, capture time and instrument-specific currency and volume unit
are mandatory. Supported units: shares, base-asset units, contracts; uppercase
currency-code syntax is not a verified ISO lookup. Units are retained privately
per instrument, never summed across instruments.

Interval: 1m, 5m, 15m, 1h and 1d, aligned to UTC epoch boundaries.
Calendar: UTC calendar grid, or UTC nominal weekday daily grid (1d only).
A bar is [start,end), where end = start + interval. Metadata's exclusive grid
end is not itself a bar start; the entire grid must end no later than capture.
Nominal weekdays are not exchange holidays, actual exchange sessions, DST,
or a vendor entitlement. NYSE-local/DST, irregular bars, futures multiplier
normalization, holiday calendars, missing prices, quotes and corporate-action
events are unsupported. No conversion or inferred market activity.

Each row must satisfy end <= declared available_at <= capture. Capture-only
means rows are unavailable before the supplied capture timestamp. Retrospective
declared row availability explicitly uses the unverified availability labels,
not as-issued evidence. Split-adjusted and total-return-adjusted capture vintage
are rejected under retrospective row mode: historical adjusted prices can
reflect later events. Even raw source data can contain revisions; no historical
first-release claim. The typed immutable AvailablePanel exposes only rows
admitted by the chosen clock, with exact fractions, UTC timestamps,
currency/unit, basis and explicit unverified historical status. It is an in-memory
private API, not a file exporter or registered training pipeline.
All source rows are still validated, including rows beyond requested as-of.
The audit reports completion, missing cells in capture, completed-but-unavailable,
future observed, full/partial/zero matched slots and per-instrument support range;
audit counts describe the captured source and are not deployable features.
No missing or future rows are imputed; no model, return, correlation or trading
forecast is run.

Bounds: CSV 2 MiB, metadata 64 KiB, 8192 rows, 128 instruments, 50,000 raw grid
slots and 2,000,000 completed/declared grid cells. Both fixture files have exact
independently retained SHA-256 pins:

- CSV (.txt fixture contains neutral CSV): e6f82dd099c0af60bd7c99c26889d614974d963ddfbfdf4c8ec8f8d089d32e2b, 585 bytes.
- Metadata: 8c94e266988fef612b76be1746dd11c186a7bf15fce17e069e035b74936e546a, 719 bytes.

    python -I scripts/audit_private_market_ohlcv.py --csv tests/fixtures/private_market_ohlcv_synthetic.txt --metadata tests/fixtures/private_market_ohlcv_metadata_synthetic.json --expected-csv-sha256 e6f82dd099c0af60bd7c99c26889d614974d963ddfbfdf4c8ec8f8d089d32e2b --expected-metadata-sha256 8c94e266988fef612b76be1746dd11c186a7bf15fce17e069e035b74936e546a --clock retrospective_declared_row_availability --as-of-utc 2026-01-03T12:00:00Z

Default output is aggregate-only and no files written. Optional --write-receipt
PATH atomically creates a new local private receipt without replacing existing
files. --verify-receipt PATH and --expected-receipt-sha256 PIN verify the exact
bytes, both independent input pins and full recomputation with the same
clock/cutoff. A pin proves identity, not source authenticity, permission,
calibration, profitability or as-issued timing. Aggregate counts and digests
may still be sensitive; do not publish private sources or outputs.

| Milestone | Acceptance and value |
|---|---|
| M1361 | Exact bounded neutral schema, rights declaration, independently pinned CSV and metadata before parsing; auditable user-owned source identity |
| M1362 | Strict UTC interval/grid and nominal calendar declaration; unique time/instrument admission without inferred exchange schedule |
| M1363 | Exact positive OHLC order and decimal nonnegative volume, explicit per-instrument currency/units; invalid candle corruption fails closed |
| M1364 | Capture-only versus retrospective row availability, no adjusted price leakage in retrospective mode; explicit unverified as-issued boundary |
| M1365 | Immutable typed AvailablePanel for future private research, exact as-of filtering without volume or price imputation |
| M1366 | Separately counted missing/late/future/zero-volume and common support across instruments; defensible comparative research sample coverage |
| M1367 | Deterministic private aggregate output, canonical body hash, opt-in no-replace write and pinned verification; reproducible evidence without raw rows |
| M1368 | Generated fixture with delayed release, gaps, two currency/unit pairs; 38 regression tests, Ruff and repeated exact CLI receipt witnesses |

## Generated acceptance evidence

Four UTC daily slots, two instruments, eight declared cells, six observed,
two gaps, one real zero-volume row. At January 3 12:00 UTC the retrospective
declaration yields two available cells, one fully matched slot, one completed
late row, one missing completed cell, three future observed cells; capture-only
yields zero available before capture. At capture both clocks permit the six
observations (still two gaps), two fully matched and two partially matched slots.
No instrument or price raw row is in receipts. Two fresh isolated CLI subprocess
runs for each of three cases had byte-identical outputs:

| Clock / cutoff | Receipt bytes | SHA-256 |
|---|---:|---|
| Retrospective Jan 3 12:00Z | 1998 | 994cb2ebdb824242409714d1ba42979642893edec436456cc7d11af9f06633ea |
| Capture-only Jan 3 12:00Z | 1971 | 556e2cadecf1a1aeb8cd68b60c8ddc7344017b5d52dbedea324683545a4e3d1c |
| Capture-only Jan 6 00:00Z | 1971 | 8fe281e7bf51c02f9d901c7e9a83f99faf50d172f38027cf36442472053e3ba4 |

These are synthetic descriptive support witnesses, not actual tradable assets,
registered holdout results, financial advice, nor independent publication clocks.
