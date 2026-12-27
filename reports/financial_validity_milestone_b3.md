# Financial validity audit B3 — unhedged common-currency return bridge

Audit source: QuantAI 320 Limitations (Q023, Q028); new offline replay lane only.
The original historical research and fixed-basket valuation are unchanged.

## New integration

The financial audit CLI accepts three optional fields together:

- `currency_conversion`: `asset_currencies` in exact asset-column order,
  `quote_direction: "base_per_local"`, `cost_currency` identical to the
  declared portfolio base currency, and
  `sigma_basis: "base_currency_period_return"`.
- `fx_open`, `fx_close`: date-by-asset matrices of base major units per
  one local major unit; explicit 1 for a base-currency asset. A foreign FX
  quote must be strictly positive and finite or missing. The preceding
  close and following open are the same valuation mark, including
  missingness. Instruments in the same currency share the same quote.

The existing `returns` matrix is now local-currency total returns if this
conversion is supplied; otherwise it remains the previously declared
common-currency total returns. Because the risky return entering both
static-weight and cash-funded execution engines is already converted,
fee and ADV notional inputs must be in the base currency. Volatility
must be defined on base-currency period returns; it is not automatically
converted or certified. Benchmark and reference cash returns still must
cover the same calendar and base currency.

For each cell, let L be local total return and F = close FX / open FX - 1.
The unhedged base return is (1+L)(1+F)-1 = L+F+LF. The cross term must
not be discarded. The code checks the identity and partitions support:
valid, missing FX only, missing local only, and missing both. A missing
converted held return is rejected by the existing financial replay.
No forward filling, arbitrary FX paths, or automatic hedging.

The local report gives per-asset paired full-horizon local and unhedged
base compound returns only where both legs have complete support, using
asset column indices. It withholds hedge-adjusted return rather than
pretending a perfect offset, and rejects inconsistent boundary marks.
Heterogeneous local returns are never pooled as a fictitious portfolio
return. The synthetic test with +10% local and -10% currency movement gives
-1% base return, not zero; the zero-friction cash-funded witness ends at
99 on 100 opening units. Reports are local research artifacts, not inputs
to public evidence exports.

In real-mode receipt admission, the FX fields are separate declared
lineage roles. The local return, FX, ADV and volatility row commitments
bind the base, local currency mapping and explicit quote/cost convention.
Opening FX must be declared observed no later than its initial/prior
valuation cutoff. Closing FX is a same-session outcome no later than the
evaluation cutoff. These are consistency gates, not independent proof of
publication, execution, or rights.

## Existing real evidence, checked separately

A read-only desktop inspection on 27 December rehashed the existing
private ECB source ZIP and receipt and NY Fed SOFR/OBFR JSONs and receipt.
All five SHA-256 values matched the existing pinned native-source
parsers. No new download, raw-data upload, source-row publication or
real equity experiment was performed.

See [ECB native archive](ecb_monthly_cross_aggregation_guide.md) and
[NY Fed funding reference](nyfed_funding_reference_guide.md) for the
existing source records. The archives are retrospective captures. The
NY Fed reference quotes are overnight annual rates, not realized returns,
and the ECB rate is indicative rather than executable. Neither hash
verification nor the date label proves historical first availability.
No local capture is reclassified as a market trade, live hedge,
licensed commercial dataset, or prospective strategy result. The local
files were not copied into the cloud checkout.

## Remaining gates

Q023: the unhedged translation and matched local performance inputs are
implemented; genuine base-currency evaluation and a separately specified
hedge payoff/cost path remain. Need one authorized non-US equity total
return cohort, dated FX observations, rights, causal timestamps and a
prospective registered sample. Q028: reference valuation is explicitly
separate from FX execution; bid/ask, venue/settlement and executable costs
are not inferred. No new price/FX or funding performance claims.
