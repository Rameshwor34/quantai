# Current captured official CFTC TFF archive bridge (M1513–1520)

This is a one-time current official archive capture, not a live feed, price or return forecast, executable quote, trade signal or order. It extends the established 2019–24 research baseline without pretending that annual archives are historical real-time vintages. No commercial distribution or valuation claim.

## Official sources and exact acquisition manifest

- [Annual compressed files](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm)
- [CFTC web policy](https://www.cftc.gov/WebPolicy/index.htm) and [public-domain/third-party content caveat](https://www.cftc.gov/sites/default/files/cftc/cftcprivacy.htm)
- [Current release schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm)
- [December 16, 2026 semiweekly launch announcement](https://www.cftc.gov/PressRoom/PressReleases/9336-26)

Official sources checked 2026-12-26. The stated semiweekly publication began December 16 on Monday December 14 data, then Wednesday reports for Monday observations, Friday reports for Wednesday observations, at 15:30 Eastern, subject to holiday adjustments. The official tentative December 2026 schedule lists Dec 4, 11, 16, 18, 23, 30; no release is scheduled on Christmas Day. Do not assume any exact as-of date for the next Dec 30 release from this capture. Acknowledgement and applicable data-rights review required. No raw records distributed.

Two exact official ZIP URLs requested once, successful, without account or fees, combined 1,380,673 B (<5 MB).

| Archive | Bytes | SHA-256 | Response completed UTC |
|---|---:|---|---|
| [fut_fin_txt_2025.zip](https://www.cftc.gov/files/dea/history/fut_fin_txt_2025.zip) | 627068 | 2ea0cda6395f7dd6501c27422be3763e1f2f5b41b768cfd36b871f092a07d438 | 2026-12-26T06:33:58.911447+00:00 |
| [fut_fin_txt_2026.zip](https://www.cftc.gov/files/dea/history/fut_fin_txt_2026.zip) | 753605 | 6764523977fba58b2ac186812642a372f00f3d21053d30413a6c0a6e655de4ab | 2026-12-26T06:33:59.054954+00:00 |

Source receipt cftc-fin-2025-2026-receipt.json SHA-256 7a302e262b2481ee3023d7ebf9384bcfdc94ff33e2bd72c8a63df009afe8c122, records exact request start and response-completion UTC. Raw ZIPs and receipt stored privately outside Git checkout. Complete source bytes were observed by the response completion time; this is not an earlier first-publication clock or evidence of durable disk availability at that microsecond. Expanded bodies, member lengths and full CSV headers separately pinned. No redirects, retries, credential or paid access.

## Reproduce offline

```powershell
python scripts/audit_cftc_current_bridge.py --current-source-dir "C:\private\cftc-current-private" --historical-source-dir "C:\private\cftc-multiyear-private" --receipt "C:\private-output\current-cftc.json"
python scripts/audit_cftc_current_bridge.py --current-source-dir "C:\private\cftc-current-private" --historical-source-dir "C:\private\cftc-multiyear-private" --receipt "C:\private-output\current-cftc.json" --verify-sha256 <printed-digest>
```

Both source folders may also be the same explicitly specified private directory containing all required source files and receipts. Historical 2019–24 source manifest is defined in prior cftc_position_panel guide; independently rerun and pin full prior aggregate SHA d74b9fb2752acca5d6e57bc37fcbd7ec1847dfc15a5cb7ff83d626a3e9674087, rather than trust a saved prior summary. Exact current source receipt, compressed/expanded payload, member, schema, source-date and market-count pins checked. Both runs can use stdlib-only Python -I -S -B. New output only; no network in CLI or raw record copy.

## Current coverage and chronology

Actual 2025 archive = 3,686 rows, 92 identifiers, 52 report labels, 108 nonzero exact reconciliation residual rows. Actual 2026 as captured = 4,680 rows, 112 identifiers, 52 report labels, 118 quarantines. All these 226 identity residual rows occur in the three consolidated codes 12460+, 13874+, 20974+; max absolute residual two contracts. No correction or causation claim. The 2026 calendar-year archive is partial through the captured latest source label, not full-year completeness. Current selected market codes EUR FX 099741, BTC 133741, micro BTC 133742, E-mini S&P 500 13874A all have 52 matched-reconciled labels in both 2025 and 2026, and latest 2026 labels all present and reconciled. Historical code counts and common support are retained separately by year. Unit and identity metadata compared per code; don't convert derivatives to common notional. The micro BTC code has two distinct provider market/region/commodity identity triplets in both new years despite stable literal unit label, unlike one in earlier observed years. Do not bridge identity transitions or infer their economic cause.

2025 report-label intervals: 49 x 7d, one 6d, one 8d. 2026 intervals as captured: 48 x 7d, one 6d transition, one 2d and one 5d semiweekly. The new as-of observations Dec 14, 16, 21 are explicitly admitted; they are not normalized to weekly labels. Within each year and code, exact adjacent original report-label comparisons (no skipping missing reports) separate interval length and transition phase; compare provider OI change with exact count difference only if identity/unit and reconciliation match. Each year's micro BTC series has one 7-day identity-transition pair excluded; all other 406 comparable pairs across both years and selected codes match printed changes. This is data integrity, not price prediction.

## Capture-only issue and freshness guard

Before exact 2026 response completion (including a one-microsecond-prior test), the specific archive snapshot is not yet observed; no row information returned. At and after response completion, capture is observed, but the latest captured report label only is used. Dec 21 report label is five calendar days old at capture and matches tentative Dec 23 release under published cadence. All five due mapped December source dates are present. Distinguish observed expected source label from verified historical publication timestamp; no late/missing data claim on this evidence. Dec 30 is the next tentative schedule date. A query simulated at that future due instant returns refresh required for our old snapshot, not a claim that the provider has missed a release. Missing known expected label is reported as unobserved in captured archive, not asserted late. Future freshness check requires a newly authorized capture. No retrospective release emulation or historical availability reconstruction in this bridge.

Final 15,510-byte local aggregate receipt exactly repeated twice and verified from both original source sets, SHA-256 6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d; inner aggregate digest dfb7c64bfbcdca415bca365dc32ae11d73eb6b5dadb0e172eee3c2aa004db244. No raw OI snapshot, return, price target, customer economics or operational authorization. No actual market account/order or paid tool.
