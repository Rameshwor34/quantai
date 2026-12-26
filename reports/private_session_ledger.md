# Private explicit market session ledger (M1489–M1496)

Local neutral OHLCV admission against caller-declared session schedules.
This is not an official exchange calendar, calendar vendor integration, actual
holiday source, live market feed or trading tool. All inputs here are generated.
The separately pinned session ledger replaces the M1361 global calendar
metadata only for this adapter. Reuse the exact neutral M1361 CSV header,
bounded restricted decimal syntax, source rights declarations and availability
semantics. No inferred local timezone conversion, official exchange holidays,
holidays from weekdays, DST computation, session equivalence or actual market
data. Caller must independently verify authorized calendar and source inputs.

## Schema and local labels

The exact generated ledger is tests/fixtures/private_session_ledger_synthetic.json.
Three explicit rights/clock declarations (user source authorization, caller
calendar authorization and UTC) plus label and availability bases are mandatory.
Source and calendar capture UTC timestamps separately declared. Each calendar
declares a calendar ID, timezone label text, first and last session-date labels,
and every intervening local date (inclusive), without gaps, in chronological
order. The timezone label is descriptive only: it is NOT looked up, used to
reconstruct UTC, or authenticated. Each session ID is unique within its
calendar; its identity is (calendar ID, session ID), not UTC opening date.
Each local date is either open with explicit UTC start/end, caller-declared
holiday or caller-declared nontrading day with null bounds. Open intervals
are positive, non-overlapping within one calendar, at most 24h and plausibly
near the caller's date label; UTC boundary cannot determine local date uniquely.
Two UTC session openings can shift because caller supplied different values
(e.g. DST), and an overnight opening can belong to the following local date.
No inference of actual schedule accuracy. The current schema doesn't support
multiple separated session segments for one label, exchange breaks or
irregular final bars; split/restructure the neutral contract only with known
source semantics. Closed days have no bar slots.

Each instrument maps explicitly to a named calendar and interval, currency,
volume unit and price basis. 1m, 5m, 15m, 1h, 1d supported. Interval steps are
anchored at the corresponding declared session opening, not UTC epoch;
session duration must be exactly divisible, with no shortened final bar.
No unused calendars, unknown identifiers or duplicate instruments. Every
neutral CSV bar must exactly match its instrument's schedule and end bound,
ordered by (UTC start, instrument), with no extras/duplicates. Missing slots
are counted, never fabricated or interpolated. Exact OHLC validation and
nonnegative volume follow native neutral schema, with separate currencies and
volume units. Typed immutable SessionBar contains market bar, calendar/session
ID, caller date, explicit opening/closing timestamps and price basis; no raw
values or IDs exported by CLI. Future research may use private
available_session_panel only under a chosen clock; no return, FX conversion,
cross-instrument aggregation or forecast is performed.

## Clock and support

CSV availability requires end <= declared available_at <= source capture.
Capture-only requires both source and calendar capture at/before evaluation
cutoff. Retrospective declared rows and calendar mode is explicitly unverified
as-issued: calendar/source labels and rights may be inaccurate or revised;
adjusted capture-vintage prices are prohibited in retrospective mode. All CSV
rows including future/unavailable are structurally validated. Calendar schedule
may extend beyond source capture, but those future slots do not count as
missing in capture (separate uncompleted cells at source capture).
Completed-but-missing, completed-but-unavailable, future-observed, actual zero
volume, complete instrument/session and fully available completed instrument/session
coverage explicitly distinguished per calendar ordinal. The UTC overnight count
includes a 24h interval closing at midnight; it is not a market-specific
overnight-session statistic.

Bounds: source 2 MiB, ledger 512 KiB, 8192 rows, 128 instruments, 32 calendars,
2000 calendar date labels and 200,000 exact grid cells before materialization.
No actual market schedule verification, trading or forecast claim.

## Usage

Generated source SHA-256
349bf1dc0af10f488320f014754fd6e3d27c8bc7767fd1452928bb21b040066e (1077 bytes);
ledger SHA-256
4c5ccedbc1e473a9a8307a47b42188fbf16f5be17c2d96f045695e81dc394d75 (4035 bytes).

    python -I scripts/audit_private_session_ledger.py --source tests/fixtures/private_session_ohlcv_synthetic.txt --ledger tests/fixtures/private_session_ledger_synthetic.json --expected-source-sha256 349bf1dc0af10f488320f014754fd6e3d27c8bc7767fd1452928bb21b040066e --expected-ledger-sha256 4c5ccedbc1e473a9a8307a47b42188fbf16f5be17c2d96f045695e81dc394d75 --clock retrospective_declared_rows_and_calendar --as-of-utc 2026-03-09T14:00:00Z

Default stdout aggregate only. --write-receipt creates a new local private
receipt atomically without overwrite. --verify-receipt plus separate
--expected-receipt-sha256 recomputes exact bytes with same independent source
and session pins/cutoff. Pins establish byte identity, never rights or official
calendar accuracy. Private counts and digests may disclose information; do not
publish data or receipts without authority.

| Milestone | Acceptance and value |
|---|---|
| M1489 | Dual bounded independent source/session-ledger pins and exact rights schema; auditable declared calendar identity |
| M1490 | Caller-only contiguous local labels, explicit holidays/nontrading, unique session IDs and UTC bounds; avoids silently inventing holidays or DST |
| M1491 | Instrument-specific calendars/intervals/currency/volume/price basis, session-relative exact divisible grids, generated equity/crypto/overnight schedules |
| M1492 | Exact source OHLCV, bar-boundary and duplicate/extra checks; calendar mismatch fails closed, no missing bar repair |
| M1493 | Source/calendar capture conjunction and explicit retrospective unverified mode, adjusted vintage block; avoids false historical availability |
| M1494 | Private typed SessionBar plus per-calendar missing/late/future/zero/completed-instrument-session support; defensive research integration |
| M1495 | Aggregate receipts, no raw IDs/prices, deterministic two-repeat and private no-overwrite/independent verify CLI |
| M1496 | 31 focused generated tests, Ruff, mixed calendar witnesses across three clocks, operational guide; reproducible offline review |

## Actual generated witness

Synthetic equity calendar declares two 6.5h sessions with UTC opening shift
14:30 to 13:30 (caller-declared example), two nontrading days and one synthetic
holiday, which is NOT an actual exchange holiday claim. Equity grid 52
15-minute slots, four observed. 24/7-style generated crypto calendar five
explicit UTC daily sessions, five observed. Third overnight calendar label
Mar 9, opens Mar 8 22:00Z to Mar 9 01:00Z, three hourly slots, three observed.
Sixty total slots, twelve actual generated rows. Retrospective Mar 9 14:00Z:
eight available, one completed-but-late equity row, three future observed rows,
25 completed missing equity slots. At source capture Mar 11 12:00Z, calendar
capture later so capture-only zero; both captures known at Mar 12 00:00Z,
twelve available, 48 equity gaps remain. No imputation. Every final case was
repeated twice in separate CLI subprocesses, identical bytes.

| Clock / cutoff | Bytes | SHA-256 |
|---|---:|---|
| Retrospective 2026-03-09T14:00:00Z | 3294 | 83c0669cc62334fb80528df0319c0410e8361e26a530308678ec23a1ee9cb3a0 |
| Capture 2026-03-11T12:00:00Z | 3266 | 08bacb2d9414eaf992debd5b14f5535bde5eef1390b8c56bf590381479398c93 |
| Capture 2026-03-12T00:00:00Z | 3267 | 95cca3be25f20b59f53d167d2157ea8092260c42141adfd76bb11991088ccee6 |

31 focused tests and Ruff passed, including explicit shift, overnight local
label, wrong calendar/interval, unobserved future schedule, no overwrite and
pinned receipt recomputation. No actual customer data, paid, live or trading
activity and no external calendar authenticity established.
