# B86 — Actual Federal Reserve G.5 correction and H.10 monthly reconciliation (Q041, Q101, Q103, Q115)

**Scope:** retrospective comparison of actual public Board document displays and arithmetic of monthly
reference rates; no executable FX quote, portfolio return, trading advice, original historical receipt,
or change to any frozen evaluation sample. These November 2026 values are not used for model training.
The user's future December CPI target remains unopened.

## Actual provider correction and surviving documents

The Board's [December 8, 2026 feed announcement](https://www.federalreserve.gov/feeds/H10.html) and
[DDP announcement](https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H10) expressly identify
incorrect November 2026 G.5 data for currencies and dollar indexes and incorrect DDP files associated
with the November 30 and December 7 H.10 releases. Correction is labeled December 8.
The archived first-release-label [G.5 December 1 document](https://www.federalreserve.gov/releases/g5/20261201/)
still displays one set of values while the [current corrected G.5 document](https://www.federalreserve.gov/releases/g5/current/)
displayed a December 8 release label at capture. The dated December 8 archive URL was not available
in the text reader; the current labeled document was captured instead. These are *two actual
current-capture document displays*, not original as-issued byte captures. The correction notice is a
documentary date label, not an authenticated intraday correction instant.

The notice names the H.10 downloadable files, not necessarily weekly HTML tables. No copy of either
incorrect original DDP file is available, and no numeric original DDP content or per-field correction
is reconstructed. In the observed current-capture G.5 displays, all three dollar indexes are identical
across the old and corrected date labels despite the broader notice mentioning indexes. Do not infer
that the indexes never contained an error: the archive may have been partially revised or the affected
values may have been in a separate publication product. The captured HTML results and the notice are
retained as different observations.

## Bounded source capture and native table check

Seven small official HTML documents, one public GET each observed UTC 2026-12-28 03:20:29–03:20:51,
all HTTP 200. The [Board disclaimer](https://www.federalreserve.gov/disclaimer.htm) distinguishes its
public-domain default from third-party or otherwise marked materials; give attribution, no upstream
feed redistribution or independent quote rights inferred. Raw HTML stays private, only derived
aggregate comparisons and source hashes are published.

| Document | Bytes | SHA-256 |
|---|---:|---|
| Dec1 [G.5](https://www.federalreserve.gov/releases/g5/20261201/) | 84,401 | `10ccc6a8053acdb077bc41f6f4718dcb39389247bab48851d285744f346bf425` |
| Dec8 labeled [G.5 current](https://www.federalreserve.gov/releases/g5/current/) | 84,401 | `8097134dc6d40f026a45fd244aa1ee881f804c822f3bc129aeed037b97416b0d` |
| [H.10 Nov9](https://www.federalreserve.gov/releases/h10/20261109/) | 84,851 | `749beb20ef9e96e464275e99e51399d92584c79061a2d75ea973373eed268cc3` |
| [H.10 Nov16](https://www.federalreserve.gov/releases/h10/20261116/) | 85,356 | `b0403b07e1e479940ea04919973560dfc9459ac3bcb35f3278a3b5239b9e536f` |
| [H.10 Nov23](https://www.federalreserve.gov/releases/h10/20261123/) | 85,356 | `721e79481969713ac9b1700fe86109bbe13d9deb4cc7e68e3cdc966820e65d10` |
| [H.10 Nov30](https://www.federalreserve.gov/releases/h10/20261130/) | 85,356 | `fa4d487c9feef78837058feaf4f9781fb7a0ffd1455e979547a13049e74216bc` |
| [H.10 Dec7](https://www.federalreserve.gov/releases/h10/20261207/) | 85,356 | `3605b36b79c239a8cb24ec90dc643ef905763cee8fa479280109fa194ec8c635` |

Seven exact table shapes, 23 currency rows + three index rows. All **858 native displayed data cells**
and table labels matched between the explicit stdlib HTML reader and independent lxml reader.
The old and corrected G.5 each include four monthly comparison columns. The five weekly
H.10 tables cover 21 explicit November weekday labels, with **19 numeric daily observations and
two ND labels (Nov11 and Nov26) per series**. Dec7's four December dates are excluded from the
November aggregation; no zero, forward fill, interpolation or calendar-day weighting is used.
Native rows retain their quote orientation: starred currency rows are USD per foreign unit,
other currency rows are foreign units per USD, and dollar indexes are unitless base levels.

## Actual observed correction magnitude

| Comparison | Count |
|---|---:|
| Changed November bilateral currency displays, old label vs corrected | **23/23** |
| Changed November dollar-index displays in two captured HTML documents | **0/3** |
| Changed three other monthly comparison columns | **0/78** |
| Old-labeled monthly values matching arithmetic mean of 19 captured daily displays at native 4 decimals | **3/26** |
| Corrected monthly values matching same arithmetic mean at native 4 decimals | **26/26** |

Maximum residual of a corrected displayed monthly value from the unrounded arithmetic mean of the
displayed daily values is exactly 9/190000 in its respective native unit (approximately 0.00004737),
within half of one four-decimal display unit. Every corrected result was independently reproduced
using Decimal arithmetic. No full unit-mismatched aggregate native level error is computed.

For bilateral rates the maximum absolute percentage-scaled native quote revision is **102.7472bp**,
observed in the Mexican peso row. When computing the conditional USD-conversion difference for a
fixed foreign currency amount, first orient each quote consistently: direct USD-per-unit quotes use
the new/old ratio, inverse quotes use old/new. The maximum absolute resulting conditional FX conversion
revision in this captured comparison is about **101.7023bp**. This is an error in reference conversion
if the old display were used, not an actual market return, trading loss or a valid quote.
No change to a prior portfolio, forecast or out-of-sample result has been inferred or computed from it.
No specific technical root cause is inferred from the observed display differences beyond the Board's notice.

## Implementation and tests

- `src/quantai/research/g5_correction_review.py`: explicit old/corrected native monthly columns, matched
  21 weekday labels with known ND, exact mean and rounding, quote orientation and non-conflation of
  monthly HTML, named H.10 DDP files and weekly HTML. Current archive labels not actual as-issued
  bytes or receipt; no invented original DDP records or revised historical signals.
- `scripts/audit_g5_correction_review.py`: exact seven private byte pins, explicit release label,
  complete matched rows, independent Decimal average oracle. Initial strict stdlib table parser rejected
  the three index rows because the source HTML uses optional/unclosed end tags; fixed explicit row/cell
  closing, verified all 858 native cells independently. This is HTML parsing correction, not imputing
  financial data. Repeated aggregate SHA-256
  `d1f6c9f7d4aea054e3b264bf12dcca1db824216884ceb43f66e3bdcfac46d7e2`.
- **53 tests passed**: 26 new + 18 endpoint clock + 9 earlier archive vintage cases, no failures,
  errors or skips; JUnit SHA
  `a38c877ea2323562d5b5b303fdeaf14fba29bdbf2c548333a348ca5d6f5384be`. Full Ruff clean.
  Actual source reconciliation has 26 independent Decimal average checks and 858 native cell crosschecks.

Q041 remains its prior ALFRED/series-rights external blocker; this Board archive evidence does not supply
ALFRED rights or vintage data. Q101/Q103/Q115 remain partial, because the actual original DDP files,
historical observation/publication/ingestion clocks, independent market truth, complete source lineage
and fully migrated market adapters remain unresolved. This is a factual original-labeled/current-display
correction comparison, not proof of all as-issued values or an error in market prices. No state promoted.
