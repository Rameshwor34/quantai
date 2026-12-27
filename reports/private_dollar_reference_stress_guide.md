# Private dollar-reference collateral stress (DOT-F10)

Audit Q086, Q087, Q095 and Q105. This is a separate noncommercial
research-only diagnostic of daily archive reference values. It does not
identify stablecoin issuers, promise redemption, reconstruct first-available
market data, infer executable exchange prices or supply a commercial model.

The existing Coin Metrics community archive is CC BY-NC 4.0
([license](https://github.com/coinmetrics/data/blob/master/LICENSE)).
Retain attribution to Coin Metrics, Inc.; do not bundle raw or derived
values into a commercial product, publish private receipts, or infer any
commercial authorization. The script requires a private manifest with the
exact source archive Git identity and byte digest for each selected native
CSV. A hash does not independently authenticate the provider or establish
original publication time.

For each date t, stipulated par is 1 USD per unit. With observed dollar
reference p_t, downside is max(0, 1-p_t), not a tradable return. Report
conditional observed-day max/mean and inverse-CDF 95th percentile. Fixed
0.1%, 1%, 5% downside thresholds use the inclusive boundary. A missing day
interrupts an observed run; unresolved left/right/gap censoring is disclosed.
On the full intersection only, compare fixed equal par-unit reference
averages and simultaneous threshold counts. Pairwise ratios of daily
USD-reference values use only matching date support. Those ratios do not
establish same-time execution, liquidity, token interchangeability or a real
FX quote. No forward fill, ranking, market-cap weights or model selection.

Example private inputs: use an independently retained local authorized
manifest and original archive; the manifest is intentionally not bundled.
CLI:

    python scripts/audit_private_dollar_reference_stress.py --source-dir LOCAL_ARCHIVE/csv --manifest PRIVATE_MANIFEST.json --expected-manifest-sha256 PIN --out NEW_PRIVATE_REPORT.json

The manifest requires schema quantai.private-dollar-reference-stress.v1,
purpose private-noncommercial-retrospective-research, provider Coin Metrics,
Inc. community archive, source_archive_git_sha, window_start, window_end,
and two to six source objects with label, native filename and file_sha256.
Date windows are bounded, duplicate dates and malformed data are rejected,
and raw source bytes are prohibited from output. Results can still carry
sensitive or restricted derived financial observations.

Two local executions on existing source captures produced exact matching
private report bytes. No downloads or real trades occurred, and no report
values or source files are committed. Source-identity review and actual
rights, as-issued/venue quote evidence, issuer/contract classification,
independent cross-vendor corroboration and commercial reuse remain open.
In particular, extreme archive deviations must not be presented as verified
issuer depeg events without independent corroboration. This deliberately
does not convert descriptive historical price-reference evidence into
a calibrated future portfolio or liquidation model.
