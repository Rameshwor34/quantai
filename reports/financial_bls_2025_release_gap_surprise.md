# Q055/Q103/Q104/Q114 — archived CPI-U proxy surprises across the 2025 release gap

This extends, but does **not replace**, [DOT-F22's 2024 archived-headline versus revised-capture comparison](financial_bls_archived_release_revision.md). Scope is actual public US headline CPI-U documents, not a market-consensus expectation series, genuine pre-release forecast, investment signal or global macro data. The earlier private revised-series comparison remains separate and unchanged; the laptop is offline, so this new lane uses **only archived release headline facts**, not a later revised CPI series or a reconstructed unavailable month.

## Source and clock evidence

Source: U.S. Bureau of Labor Statistics (BLS). [BLS copyright information](https://www.bls.gov/opub/copyright-information.htm) permits reuse of agency public-domain material, except previously copyrighted photos/illustrations, and requests attribution. The [official archived release index](https://www.bls.gov/bls/news-release/cpi.htm) distinguishes archived publications from subsequently revised data and explicitly records no October 2025 CPI release because of the funding lapse.

The separate [2025 factual transcription](../scripts/fixtures/bls_cpi_u_release_2025.public.json) records exactly 12 native reference-month labels in chronological order. On 27 December 2026 each of 11 published documents' month, release ID, 8:30 ET documented embargo and headline horizon/value was independently cross-checked between official page-1 PDFs and official archived HTML; both direct links are attached to each factual row. The PDF transcript search for a reissue note returned no matching text for the 11 documents; this is not proof of no correction or historical original-byte identity. No news release prose, photographs, logo, figures, third-party articles or raw original PDFs/HTML are bundled. The 2024 transcription stays byte-for-byte at its earlier pinned SHA-256; original reissue notes remain verbatim coded as before.

Specific source evidence of the gap:

- [September 2025 release (PDF)](https://www.bls.gov/news.release/archives/cpi_10242025.pdf#page=1) has documented embargo October 24, 2025, and a one-month value.
- The [archive index](https://www.bls.gov/bls/news-release/cpi.htm) records October 2025 was not published. No fictitious embargo, value or release ID was supplied.
- [November 2025 release (PDF)](https://www.bls.gov/news.release/archives/cpi_12182025.pdf#page=1) reports a **two-month** September–November change (20 bp), not the one-month target. It is retained separately with start month and source, never halved, interpolated, or used as a monthly forecast feature or label.
- [December 2025 release (PDF)](https://www.bls.gov/news.release/archives/cpi_01132026.pdf#page=1) has a one-month December change, but the two simple preceding-month forecast rules cannot consume an absent/nonmonthly November or October.

Every published document's exact ET offset is validated against the New York timezone, including daylight-saving changes, converted to UTC and checked against release ID year and archive link date. The published month and release document embargo are distinct from actual first publication, original receipt, later archive access and current review date. The review date explicitly describes the 2026 archived presentation; it is not authenticated historical availability. The previous 2024 original-version limitations still apply. No archive date is relabeled strategy first availability.

## Fixed release-only proxy and actual support

The evaluation axis is **all 24 native month labels in 2024–2025**, not a compressed sequence of available values. The prior prediction rules are carried unchanged from the previous 2024 comparison: immediate prior month's archived one-month headline (persistence) and equal-weight mean of the last **three consecutive native reference months** with one-month archived values. The retrospective issue proxy is 24 UTC hours before the target document's embargo. Every prior archived document must have documented embargo strictly before that proxy; equality withholds. No inference of an actual forecast issued that day, or of its calendar schedule being known then. Missing releases, wrong horizon, clock mismatch and gaps withhold; never fill a missing row with a revised CPI level, a two-month average, or the latest usable headline. Emit the exact prior reference month labels and documentary age in elapsed seconds when supported, not a claim that a stale previous observed CPI was fresh.

For each supported same-unit forecast proxy, error = archived headline minus proxy in bp; report MAE, MSE in bp² and signed bias (actual minus proxy). Score only matched support where both forecasts exist; report per-rule support even when not common. Fixed entire 2025 extension is retrospective, not independently preregistered or a genuinely unseen test; no choice of favorable months or metric.

## Observed public-source results

| Fixed cohort | Native labels | One-month targets | Persistence support | Three-month support | Common support | Persistence MAE (bp) | Prior-three MAE (bp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2024 (unchanged older proxy) | 12 | 12 | 11 | 9 | 9 | 100/9 ≈ 11.11 | 430/27 ≈ 15.93 |
| 2025 | 12 | 10 | 9 | 9 | 9 | 170/9 ≈ 18.89 | 130/9 ≈ 14.44 |
| Combined | 24 | 22 | 20 | 18 | 18 | 15 | 410/27 ≈ 15.19 |

2025 has one absent release and one two-month-only headline. December retains the actual monthly target but no eligible contiguous priors. On these nine 2025 common months, the prior-three MAE is lower than persistence; 2024 has the reverse ranking. However 2025 squared error slightly favors persistence (1300/3 versus 35300/81 bp²), an illustration that even the chosen loss function changes the conclusion. In the combined cohort both MAEs are close; no significance, stable forecasting advantage, equivalence, market surprise or return effect follows. The 2024 calculation reproduces exactly its old nine matched MAEs.

Independent arithmetic using the 2024 original public numeric sequence and the actual verified 2025 native sequence separately reconciled all 36 paired proxy errors and 18 cohort loss/bias statistics. Two fresh isolated CLI invocations produced byte-identical stdout SHA-256 `fe6d6bf9062ce9cf64db07b364d279660cda34b40cbd5772ac90a85ebea4c3bd`, canonical body `3c251b7e07e8a1258221ebd9d977ff75175daeee45a81830db06ae3b6ba72361`. Prior 2024 fixture pin `43f846d0e34a50b889c46bc222e12b4ea131cb5d5c857f678b24716c310f7775` unchanged; new 2025 factual transcription pin `0dd0883d126854896e550e5fe89b16fbe9655970080beda2f519a00d16149b1c`.

## Reproduce

```text
python -I -B scripts/audit_bls_release_gap_surprise.py --archive-2024 scripts/fixtures/bls_cpi_u_release_2024.public.json --archive-2025 scripts/fixtures/bls_cpi_u_release_2025.public.json
```

Both exact attributed release transcription pins verified before scoring. No later BLS API capture, licensed market expectation, asset prices or private dataset used. No unauthorized source or market data retrieval. This extends actual vintage-document/natural missing-release evidence relevant to Q055, Q103, Q104 and Q114, which remain partial because true historical provider receipt/revision clocks, authentic pre-release consensus, broader source contexts and genuinely prospective evaluation still remain external. No financial recommendation, crypto or real market trade.

Verification at B43 base 5960801514900bc7dfdf061c28697a9d97393793: 13 focused tests, 78 total passing including existing BLS macro source, CPI lag/commodity and regime negative-control suites; new Python files Ruff clean. One existing AnyIO pytest deprecation warning. Full hosted CI not triggered for this review push.
