# Private OHLCV / CFTC context support bridge (M1441–M1448)

Local research-only bridge from neutral user-authorized OHLCV to exact pinned
CFTC futures-only 2024 report-date context. It establishes neither spot/futures
equivalence nor a trading feature, signal or forecast. CFTC official source
already acquired in M1433–M1440: see reports/cftc_position_source_guide.md,
[CFTC historical index](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm),
[Web Policy](https://www.cftc.gov/WebPolicy/index.htm) and
[Release Schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm).
Acknowledge CFTC, review third-party rights and disclaimers. No redistribution
or commercial clearance. No new downloads, credentials or paid services.

## Private input and mapping

Use the M1361 exact OHLCV CSV/metadata format and three independent SHA-256
pins, including separate mapping JSON. The generated fixtures demonstrate the
contract; rights, units, corporate-action and timing declarations remain
unverified. Map a declared user instrument explicitly to a fixed selected CFTC
family/code/category, one-to-one only, with local-research attribution and
context-only-not-equivalence declarations. Unmapped user bars are counted, not
guessed. No reuse of one family/code across multiple user instruments,
cross-family pooling, futures multiplier, spot conversion, currency or
physical-unit equivalence. Exact CFTC net contract share = (long-short)/OI.
OI contracts are not user volume, cash or notional. The available_context_panel
API returns immutable typed private ContextRow values (separate OHLCV and CFTC
context) through the pinned source loader; the CLI never exports raw rows,
positions, share values or user prices. Repeated bars using one report are not
independent; distinct mapped report count is tracked.

## Clock and support

The 2024 CFTC labels are Tuesday position report dates, not publication times.
Acquisition receipt timestamps are request start, not completion. Both exact
official archives were read, SHA-checked, expanded and parsed locally at
2026-12-26 06:12:35.171344 UTC. The bridge's observed-by floor rounds this up
to 2026-12-26 06:12:36 UTC. This is a conservative local validation witness,
not provider publication time, as-issued vintage, or independent historical
first-release knowledge. Capture-only cannot use the source before this
observed-by floor at user bar start; the 2024 archive is historical by then.
Retrospective declared-row mode uses explicitly unverified user availability
and fixed 14, 21 or 28 calendar-day proxy from report date 00:00 UTC. No proxy
establishes actual release or revision availability. At user bar start select
the latest nominal eligible canonical Tuesday label first, before looking up
the mapped code. Its age must be strictly less than seven days from eligibility;
no fallback to older missing/quarantined/unstable report. Count before-first,
outside-week, missing exact report, quarantine and unstable identity/unit
separately. A matched user bar is an already completed subsequent observation
by global evaluation cutoff, not known at bar start. No regression,
correlation, return or performance claim is made.

| Milestone | Acceptance and industry/research value |
|---|---|
| M1441 | Reuse exact dual-pinned native OHLCV admission; user rights, UTC/unit and corporate-action basis retained |
| M1442 | Independent exact mapping digest, fixed family/code/category and one-to-one relationship; prevents presumed equivalence |
| M1443 | Official pinned source acquisition and archive validation; actual conservative local observation floor |
| M1444 | Immutable private typed ContextRow, exact rational share and distinct reported-contract count; no notional conversion |
| M1445 | Explicit capture-only and 14/21/28-day proxy with bar-start eligibility; avoids source lookahead and as-issued overclaim |
| M1446 | Nominal report before lookup; missing, quarantine, unit identity and strict age withholding; no older report fallback |
| M1447 | Aggregate-only canonical receipt, distinct report count, private opt-in no-replace publication and independent pin recomputation |
| M1448 | Generated source controls, actual official archive support with generated OHLCV repeated across four clocks/lags; reproducible validation |

## Reproduce privately

Generated OHLCV fixture 1176 bytes SHA-256
3edf9d3cf5fc41ffa0a0f0e653cc6f853c5341cc36daad27d154a2c0e9991611;
metadata 989 bytes SHA
cd180eecefa029ea1f6a6b10c5a6a9339afc119cd45a8b7e8019d10a02d4a510;
mapping 639 bytes SHA
728a417f430bc1a7715af17dbb9667e6858a46aa2604c192a6ce924f48a1ab9b.
CFTC source acquisition receipt pin
2202df30aa10f5be64b80bf5da2d6f19c61b50e65c2e0379a8e755a2f48df5d0.
Source-dir must contain exact three privately retained CFTC files; do not add
them to Git.

    python -I scripts/audit_private_cftc_bridge.py --csv tests/fixtures/private_cftc_bridge_ohlcv_synthetic.txt --metadata tests/fixtures/private_cftc_bridge_metadata_synthetic.json --mapping tests/fixtures/private_cftc_bridge_mapping_synthetic.json --expected-csv-sha256 3edf9d3cf5fc41ffa0a0f0e653cc6f853c5341cc36daad27d154a2c0e9991611 --expected-metadata-sha256 cd180eecefa029ea1f6a6b10c5a6a9339afc119cd45a8b7e8019d10a02d4a510 --expected-mapping-sha256 728a417f430bc1a7715af17dbb9667e6858a46aa2604c192a6ce924f48a1ab9b --source-dir C:\private\cftc-source-private --clock retrospective_declared_row_availability --as-of-utc 2024-01-24T12:00:00Z --lag-days 14

Stdout aggregate only. Optional --write-receipt creates new private local file
atomically, no overwrite. --verify-receipt plus --expected-receipt-sha256
recomputes with independently pinned sources/mapping and same clocks.
Exit 2 blocked invalid scope/input/file. Actual receipt may still reveal private
support counts, so do not publish real customer receipts without authorization.

## Actual local aggregate witness: synthetic OHLCV + official CFTC

Twelve generated user bars, nine mapped, three unmapped. 14-day proxy:
three before first label, one missing micro-gold report, one quarantined
consolidated S&P report and four matches (four distinct reports). 21-day proxy:
six before first, one missing, one quarantine, one match. 28-day proxy:
nine before first, zero matches. Capture-only Jan 25 UTC: nine CFTC not observed
at historical bar start, zero matches despite available generated OHLCV.
Coverage changes with lag; not predictive evidence. No actual position counts,
shares or source raw bytes are printed or committed.

Every final case was independently repeated twice, byte-identical:

| Case | Bytes | Receipt SHA-256 |
|---|---:|---|
| Retro 14 | 3782 | c4f1d4a9972251daed748d50148f73b7bbad5de4c9ad55f0234f6dcc2b0c99e9 |
| Retro 21 | 3782 | 8b00b902ab625e410cfe3b9887eea84396062bf686ff68beca842d5e8842db84 |
| Retro 28 | 3782 | 4ba87fd75b927445149c58e242cd94f8708af7deb632d7babd72bafd90892c1c |
| Capture 14 | 3755 | 3482e62b4aaaf09bb55a4ddce7fa8226295812a2fa9f76e860a00deb1de29524 |

22 generated-focused tests and Ruff passed. Actual CLI opt-in write, attempted
overwrite blocked, and independent pinned recomputation verified using only the
generated OHLCV aggregate. CI generated controls do not require actual CFTC
archives. No actual customer data, source redistribution, commercial clearance,
live/paid activity, broker, orders or prediction.
