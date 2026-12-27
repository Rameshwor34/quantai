# Financial validity audit B5 — review every flagged equity discrepancy

Q108 cross-vendor verification sampling; Q003 independent corporate
action/adjustment evidence still outstanding. The existing historical
sampling audit remains unchanged. This is a distinct retrospective
candidate review, not a model, causal signal or restored historical
return panel.

## Method

Use the existing deterministic price-jump scan, including split-like
and apparent reverting spikes. Inspect every flagged candidate rather
than sampling tickers or discarding difficult observations. Compare the
primary jump against the second source only if its current and immediately
preceding *native observed date labels* exactly match. Computing returns
after an inner join could silently change a one-observation move into a
multi-session interval. If the previous labels disagree, do not compare.
No forward fill, level scaling, adjustment or inferred issuer identity.

Partition every candidate into agreement at the existing absolute simple
return tolerance of 0.005, disagreement, missing secondary current
label, missing predecessor, different predecessor, duplicate secondary
labels or invalid prices. A flagged spike's reverting leg is also
assessed separately, never counted as a second independent action.
Candidate identity, raw prices and dates are not exported by the
aggregate summary. Duplicate primary labels, nonpositive or nonfinite
primary prices and malformed/non-date labels fail rather than silently
change candidate membership.

Local operator entry point (already-authorized data and independently
trusted pins only):

    python scripts/review_flagged_equity_discrepancies.py --primary PANEL.parquet --comparison SOURCE.csv --primary-sha256 EXPECTED_PRIMARY_SHA --comparison-sha256 EXPECTED_SECONDARY_SHA --comparison-ticker-column Name --primary-source "declared primary source" --comparison-source "declared secondary source" --local-research-rights-declared

The CLI requires distinct source declarations and file pins and
rechecks both files after reading; source independence and rights are
not certified by a hash or declaration. Output remains local. No output
is automatically written to the historical panel, a public report,
or an investment strategy. Native dates are not proof of synchronized
market clocks or a complete exchange calendar.

## Actual local execution and test evidence

The existing desktop primary panel and membership files were checked
against their recorded manifest hashes. A fresh read-only schema and
membership check and candidate scan ran on that panel. The existing
IEX/Kaggle comparison capture was available locally; every flagged
primary candidate was assessed using the rule above, and the exact
new function independently reproduced the initial local comparison.
All file bytes were unchanged. The limited secondary overlap is an
evidence blocker, not evidence that unsupported rows are correct.
No suspect prices were automatically replaced or treated as split
adjustments or delisting recovery.

The raw and derived private source details stay local. No raw data,
real vendor-level reports, candidate records, or private receipt
are committed. This public report documents implementation and scope
only. The actual existing equity panel remains a restricted historical
research source, not a rights-cleared new holdout.

16 focused tests passed, including the existing vendor data-audit
checks. Synthetic fixtures cover agreement and disagreement, missing
secondary labels, differing predecessor, duplicate and invalid claims,
the reverting leg, bad primary prices, and a changed file pin.
All candidate events remain unresolved as corporate-action or issuer
evidence until authorized action/identity/price/settlement sources are
independently reconciled. Passing schema and membership checks is
not proof of correctly timed point-in-time membership or tradability.
