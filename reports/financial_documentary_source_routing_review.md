# B85 — Documentary source rights routing and forward private-input safeguard (Q102, Q304)

**Scope:** current engineering routing for the new documentary evidence, not a legal opinion, license grant,
commercial authorization, user-data permission, or source-contact instruction. No new dataset, account access,
external contact, costs or product publication. Review date 2026-12-28 UTC.

## Actual provider term reviews

The supplementary [pin-registered source ledger](documentary_source_routing.json) distinguishes 13 source
families rather than inferring a common entitlement from a public web URL.

- [Treasury Fiscal Data reuse terms](https://fiscaldata.treasury.gov/about-us/),
  [CFTC web policy](https://www.cftc.gov/WebPolicy/index.htm), and
  [Federal Reserve Board disclaimer](https://www.federalreserve.gov/disclaimer.htm): generally reusable
  public government data/documents, with separate non-government/third-party or indicated exceptions,
  attribution and no endorsement. The Board and the Federal Reserve Bank of New York are separate sources;
  this does not establish market-feed or execution rights.
- [NY Fed terms](https://www.newyorkfed.org/privacy/termsofuse): specific reference-rate conditions, notices,
  indemnification and licensed upstream data; hold exact bounded SOFR/indicative/index captures privately,
  no raw distribution or commercial feed clearance. Existing source notices in B77/B78 remain.
- [USCF sponsor terms](https://www.uscfinvestments.com/terms-of-use): restrict copying/distributing site
  material and grant bounded personal/internal access. No onward sponsor-display or commercial/derived data
  permission may be inferred. The B82 exact displayed market-like values now reside only in a local pinned
  input for current-head replay, not a public hardcoded executable point fixture; see below.
- [JPX terms](https://www.jpx.co.jp/english/term-of-use/index.html) specifically require prior permission
  or a paid contract for commercial data collection/secondary use. [NYSE connectivity documentation](https://beta.nyse.com/connectivity/documents)
  separates proprietary market-data contracts from public calendar descriptions. Dated calendar labels
  can support cautious documentary analysis, not a licensed stock quote, index or market-data product.
- [BNY ADR disclaimer](https://www.adrbny.com/dr_disclaimer.html) expressly points to rights assertions
  for CUSIP data; the single B83 depositary event notice is cited as documentary evidence, not an identifier
  database or a redistribution license. The exact underlying security code is no longer separately reproduced
  in the current B83 report.
- [Realty Income terms](https://www.realtyincome.com/terms-use),
  [Macy's legal notice](https://www.macysinc.com/legal-notices/Legal-Notice/default.aspx) and
  [Toyota terms](https://global.toyota/en/terms-of-use/) preserve issuer rights. Limited public factual
  arithmetic and citations do not authorize extraction, copying full tables, bulk use, resale,
  model training or paid analytics. Macy's site terms are particularly limited to personal/noncommercial
  access with restrictions on derivative and automated gathering. The issuer-specific reports retain
  documentary factual summaries, not website copies or full filings; commercial review remains required.
- [SEC public filing documentation](https://www.sec.gov/edgar/search/) and
  [SEC accessing-EDGAR guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
  do not make a previous 403 go away or permit a substitute data acquisition. Specific indexed public
  filing citations in earlier reports are separate from the unadmitted official company-concept API.
  Existing access refusals and legal rights requirements are preserved. No retry or bypass.

All cited reports continue to require permission for commercial/derived product use; rights are not
adjudicated here. No provider is contacted and no data-source entitlement is represented.

## Explicit routing and actual forward safeguard

The existing `reports/commercial_source_policy.json` has a pinned hash and is used by frozen research
receipts, buyer previews and the runtime source admission. It is **byte-identical** and not replaced by this
appendix. The supplementary ledger covers newly cited documentary source families only.
`src/quantai/research/documentary_source_routing.py` requires exact manifest SHA, unique registered IDs,
source/terms links and purpose. Unknown or previously blocked source IDs fail closed; all commercial internal,
paid customer, raw redistribution, derived-data export, identifier database, model training and acquisition
routes are blocked until separately reviewed. Pure local documentary review and narrowly scoped public
documentary summaries require manual source review; neither yields permission or historical receipt clearance.
Mixed lineage cannot turn a blocked source into an admitted source. No change to the historical product policy,
frozen data or campaign is made, and the appendix does not purport to enforce rights in every historical code path.

For B82, the exact source-valued point fixture previously used for reproducibility is now a private
normalized snapshot file, 354 bytes, SHA-256
`9d5492b35145c6c09f65e6ac96fcca0e0765926c95e20326927f737ae7f648d8`.
The current `scripts/audit_uso_documentary_basis.py` requires that explicit local file and checks
hash, byte count and schema; unavailable or altered files are rejected, not replaced with stale/public
hardcoded data. The derived historical receipt was rerun against the private source and matches B82
byte-for-byte, SHA-256
`48c4e864514182db2232e52334a853396dcddbfef475dbb8a21a31bb4459cd10`.
The current B82 public report omits the precise sponsor raw point values and keeps the aggregate
reconciliation, clock caution, regulatory facts, and source/pin traceability. No private snapshot,
source bytes or reconstructible local result is committed. Earlier review commits and original test
receipts remain intentionally unchanged; this is not retroactive deletion or commercial clearance.
Further publication/rights review must decide any historical-remediation needs before proceeding.
Current tests validate private pin rejection, while the actual local replay remains separately evidenced.

## Verification and disposition

- Ledger exact pin SHA-256
  `329be5f2bd498350a9e605931c3c7ba8577be06621dae115061c08710041bca3`; 13 families.
- 61 new documentary routing cases + 36 commodity pool + 38 ADR + 11 prior policy identity +
  8 prior CI policy drift = **154 passed**, no failures, errors or skips.
  JUnit SHA `1ea1cf93b861162ab506c2d286a98c4ddeeffdd7fd6eed5319acfcd7142e4412`.
  Exact old commercial-policy hash verified in tests; full Ruff clean.
- Local private replay preserves B82 exact receipt; missing/corrupt private snapshot fails instead of
  silently using a fabricated or previously public value. Original B84 integrated run remains unchanged.

Q102 and Q304 stay partial because source-specific actual ownership, permissions, underlying data rights,
jurisdiction and recipient/purpose terms all require independent review. Q301/Q302/Q303 remain blocked
external/legal; no permission, legal clearance, market-data provider agreement, commercial readiness,
or audit status promotion. All 320 original findings remain tracked.
