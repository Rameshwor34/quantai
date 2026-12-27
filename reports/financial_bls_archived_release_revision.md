# Actual archived CPI headline versus later revised CPI (DOT-F22)

Audit Q041, Q055, Q059, Q104/Q114. Source: U.S. Bureau of Labor
Statistics (BLS). The agency's [copyright information](https://www.bls.gov/opub/copyright-information.htm)
states that its published material is public domain except for previously
copyrighted photographs and illustrations, and requests source attribution.
The compact committed JSON transcribes twelve numerical CPI-U all-items
seasonally adjusted one-month changes from official archived news-release
PDFs, each with a release ID, documented embargo clock, direct page-1 link,
and reissue note. No page text, original graphic, photographs, or third-party
market prices are bundled. The archive pages were checked 27 December 2026;
this is not a byte capture or observation from the original release moment.
BLS [archive index](https://www.bls.gov/bls/news-release/cpi.htm) distinguishes
archived releases from data updated for later revisions.

The two reissued documents note changes outside the CPI-U headline
(May release corrected CPI-W prose, June corrected inpatient-hospital service
rows); original-version bytes are not independently available in this study.
New York local document embargo clocks are converted, including DST, to UTC;
the result is a documented clock, never a proven original receipt timestamp.
Exact later archived CPI levels are from the existing pinned BLS API
capture, completed 26 December 2026. Revisions can reflect changed seasonal
adjustment, not provider error.

For each month, later monthly change in bp is 10000*(index_t/index_(t-1)-1).
Compare the exact rational change with the archive's rounded headline (10 bp
display increments); differences strictly exceeding 5 bp are outside the
reported headline rounding interval. Missing exact prior month withholds
the calculation. Separate simple persistence and fixed prior-three-archive mean
forecast-like baselines use only earlier archive values on a matched support
of nine months; errors are in bp. No market consensus is available; neither
baseline is a release-time market surprise, a prospective validation or
a return forecast. No assets, trading, or strategy selection involved.

## Actual comparison

- Twelve reference months (January–December 2024), twelve matching later
  exact adjacent CPI ratios; two reissued archive documents.
- Four differences exceed the 5-bp headline display half-step: April, June,
  October and December. This is a historical revision/measurement-vintage
  difference, **not** an alleged data error.
- Nine identical-support retrospective model baseline observations:
  prior-release persistence mean absolute error 100/9 bp (~11.11);
  prior-three-release mean MAE 430/27 bp (~15.93). No significance,
  market consensus, forecast superiority or other-maturity claim follows.

Actual CLI twice, byte-identical local output 12,892 bytes (Windows stdout
line endings), SHA-256
`b564e19fe090f0fa03a810fbf0ef334c696309f29cbb4fb45adf56c85c3464d7`.
Independent review of four differences and the nine matched persistence errors
reconciled. Scoped Ruff passed. No new test suite ran.

    python scripts/audit_bls_headline_revision.py --release-transcription scripts/fixtures/bls_cpi_u_release_2024.public.json --expected-transcription-sha256 43f846d0e34a50b889c46bc222e12b4ea131cb5d5c857f678b24716c310f7775 --bls-source-dir LOCAL_PINNED_BLS_CAPTURE

The release data JSON is an attributed public-domain factual transcription,
not a fictional fixture. The later API capture remains in the user's local
archive; source-byte and source-receipt validation uses the existing native
BLS parser. Source release-clock, capture and revision provenance are kept
distinct. Q041/Q055/Q059 remain partial/external where applicable:
actual original historical availability, market expectation series,
international releases, provider clock/message evidence, and a pre-registered
prospective experiment remain open. Do not substitute this one-year US
study for a global-market or trade execution dataset.
