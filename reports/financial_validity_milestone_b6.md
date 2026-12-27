# Financial audit B6 — daily member-count versus benchmark-weight support

Q007 and Q019; Q005's independent membership reconciliation is still
outstanding. The legacy annual membership scenarios and published
historical results remain unchanged.

### Per-session data coverage

The new local function accepts a full candidate membership history, an
explicit observed calendar, and the fixed price panel. It uses the
existing effective snapshot selection with hard first/last snapshot
bounds. A session with no price rows remains in the denominator.
Each date reports expected members, priced members, members with
positive reported volume, missing count, and separate count fractions.
Sharing the prior validated price/volume-key admission with the
existing membership-vintage analysis preserves its default results.
Price presence does not certify adjusted total returns, tradability,
publication time or security identity.

A separately supplied daily weight table can describe declared true index
weights or a *distinctly labeled replication proxy*. It must match
native date and candidate membership labels, contain no duplicate or
off-calendar rows, and give finite nonnegative normalized decimal
fractions with at most 18 decimal places. Supplied mass and supplied
priced mass are reported without renormalization. Full benchmark/proxy
weight coverage is withheld unless every candidate has an explicit
weight and the supplied exact decimal mass equals one. A source with
no same-day weights is not carried forward. An annual fund filename
does not qualify as a daily weight. These declarations do not prove
independent source truth, commercial rights or first availability.

Synthetic hand witness: two members, one priced, weights .8 and .2:
member-count coverage is .5, declared weighted coverage is .8, not .5.
If only .8 and .1 are supplied, report their observed .9 total and
.8 priced mass, withhold full weight coverage; **never divide by .9**.
A no-price date with full weights could have zero covered weight;
a day with no supplied weights instead has unknown weight coverage.

### Local entry point

Use already-authorized files and independently trusted SHA-256 pins.
The explicit calendar must lie within the input history window.
An optional source-specific positive observation column selects
observed labels only and rejects nonmissing invalid observations.
Calendar source/admitted row counts and excluded panel rows are
reported, not silently discarded. No output is written automatically.

    python scripts/audit_daily_equity_coverage.py --history HISTORY.csv --history-sha256 EXPECTED_HISTORY_SHA --calendar SESSIONS.csv --calendar-sha256 EXPECTED_CALENDAR_SHA --calendar-source "declared observed-session source" --panel PANEL.parquet --panel-sha256 EXPECTED_PANEL_SHA --local-research-rights-declared

Optional flags: `--calendar-date-column`, `--calendar-observed-positive-column`,
`--weights DAILY_WEIGHTS.csv --weights-sha256 EXPECTED_WEIGHTS_SHA
--weight-basis declared_daily_index_weight` (or
`declared_daily_replication_proxy`). Weights are `date,ticker,weight`,
with a normalized fraction rather than a percent. Keep the returned
daily report private until rights are explicitly reviewed.

### Actual local verification

The existing desktop historic membership snapshot and price files and
the existing FRED index date-observation source were read without
modification; known hashes matched before and after. We restricted the
calendar explicitly to common coverage and used nonmissing index
date labels as a calendar proxy, not a certified exchange calendar.
The new function independently reproduced the initial local coverage
calculation. Complete count coverage was uncommon and no authentic
daily index weight source was available in this inspected workspace;
weight coverage was withheld on every observed session. A second
historical membership vintage was checked locally over its common
window: disagreement persists. The two archives are not independent
membership ground truth. Real source-derived detail remains private;
no outcomes or rows have been uploaded. This is not a corrected
historical backtest or a fresh prospective evaluation.

22 focused tests passed, including the existing membership-vintage and
annual weight-observability suites. Q007 date-level count support is
implemented and locally exercised; daily benchmark weight support
still awaits a source. Q019 now has a distinct daily weight/replication
proxy contract, not verified index weights. Q005 still requires a
lawfully usable independent dated effective membership source.
