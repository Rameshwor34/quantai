# M2761-M2768 — FX aggregation-order falsification

## Question and scope

Can an apparent monthly cross-currency level movement change simply because a
researcher averages reference-rate legs before division, rather than deriving
the daily cross before averaging? This is a concrete unit/aggregation trap, not
an identified bug in the existing ECB forecast pilot (which uses joint month-end
endpoints, not these arithmetic means), nor a proposal to substitute this
benchmark for an existing forecast. It is distinct from M2721-M2728 daily
session carry and predecessor mismatches: every comparison here uses the same
native label set and no forward fill. No model training or new network access.

## M2761: exact source and meaning

Only the existing ECB EUR reference rate historical archive and capture receipt
are admitted through the native bounded parser with independently pinned SHA-256:

- eurofxref-hist.zip: 94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd
- ecb-source-receipt.json: 9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8

Official reference: https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
Terms: https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html .
Reference rates are informational and not executable quotes. Rights remain
subject to ECB terms; private research only, no commercial clearance or raw
redistribution. The captured archive is not a historical first-issue archive.

## M2762: fixed support / currency identity

Register USD as the base and JPY, GBP, CHF, SGD, RUB as quote currencies
before evaluating the comparisons. Let x and y be respectively USD and selected
currency units per EUR. Every date-level ratio y/x therefore has selected
currency units per USD; x/y is the inverse. A month must be completed at actual
capture with at least 15 shared valid labels, and both currencies must be
present on every native row in that month. No missing value imputation,
unverified national calendar, alternate currency code join, or compressed
missing months. Chronology, EUR identity, native vs expected calendar month
counts and native vs eligible row counts are explicitly checked/reported.
Completeness means relative to captured native rows, not proof of all expected
official sessions.

## M2763: algebraic aggregation control

For n shared dates define A = sum(y/x)/n, B = mean(y)/mean(x), C = sum(x/y)/n
and D = 1/A. The ratio of averages (B) is in fact the x-weighted mean of daily
crosses, not the equal-day mean A; these only coincide under special conditions.
Independently, C >= D by convexity of 1/z (strict for nonconstant positive
daily crosses). All calculations and sign comparisons use exact rational
arithmetic; rounded parts per million magnitudes are local aggregate
diagnostics only and never drive classification. Synthetic test verifies
constant legs give equality and varying legs do not. This is not an FX return
chain, tradable price, or arbitrage proof.

## M2764: fixed cohorts and direction impact

1999-Jan through 2009-Dec, 2010-Jan through 2019-Dec, 2020-Jan through
2026-Nov. Compare exact signs of adjacent calendar-month changes in A vs B and
C vs D separately; never pair across unavailable months or cohort boundaries.
No pooling of quote units, no threshold selection, no statistical inference.

## M2765: explicit point-in-time control

Check every native row in each admitted month against native ECB synthetic
retrospective lag policy of 1, 2, 7 calendar days (local Europe/Berlin midnight
after the chosen number of days) at the fifth UTC day of following month.
This is a hypothetical release-delay sensitivity, not observed availability;
capture-only cannot establish any historical as-issued eligibility. Exclude
partial capture month. The target is a descriptor of a completed month; it is
never represented as a feature available before that month ended.

## M2766: actual findings (counts, no native or derived quote values)

7,165 source rows; 335 completed source months. For JPY, GBP, CHF, SGD the
strict support is 132/120/83 months in the three cohorts, with 131/119/82
adjacent pairs. RUB instead has 57/120/26 fully supported months and 56/119/25
adjacent pairs. Missingness before/after existing code coverage is retained
as missing; no RUB substitution. Every admitted pair-month has unequal A and B
and unequal C and D (1,543 supported pair-months); these are mathematically
different measures rather than interchangeable unit conversions. For
direction, ratio of means vs direct cross mean disagreed on four adjacent
pair-months (GBP two, JPY two); inverse-of-mean vs mean-of-inverse disagreed
on six (GBP two, JPY three, RUB one). No direction disagreement for CHF or SGD
in these cohorts despite nonidentical means. That is a useful negative result:
rounding, or even direction agreement, cannot certify algebraic equivalence.

For the four fully covered currencies all strict months are eligible at
lag1 and lag2 by the assumed day5 issue; lag7 falls to 20/18/12. RUB lag7 has
7/18/4 eligible months, vs 57/120/26 at lag1 and lag2. These are not actual
historical release-time counts. Scope is retrospective, not an untouched test
or a claim of market inefficiency, causal relationship, or forecasting skill.

## M2767: synthetic falsifications and focused verification

18 focused tests: exact cross/ratio and reciprocal algebra, constant-leg
control, missing base or quote, insufficient native support, reverse/duplicate
date, wrong month/EUR identity, invalid rational values, lag2 vs lag7 and
capture-boundary controls, nonadjacent month gap, exact direction independent
of display precision. Ruff clean. Existing package imports (including PyYAML)
are expected; not a dependency-free standalone tool.

## M2768: exact private receipt and local replay

On Windows with the existing project Python, from repository root:

```powershell
python -I -B scripts/audit_ecb_monthly_cross_aggregation.py --ecb-source-dir 'C:\private\ecb' --receipt 'C:\private\fx-month-1.json'
python -I -B scripts/audit_ecb_monthly_cross_aggregation.py --ecb-source-dir 'C:\private\ecb' --receipt 'C:\private\fx-month-2.json'
python -I -B scripts/audit_ecb_monthly_cross_aggregation.py --ecb-source-dir 'C:\private\ecb' --receipt 'C:\private\fx-month-1.json' --verify-sha256 4bd75500a3e3eca13a24ac5bb64602c60a93ba967728e4aced764b1137904f0b
```

Two independently computed fresh private receipts were byte-identical with
SHA-256 4bd75500a3e3eca13a24ac5bb64602c60a93ba967728e4aced764b1137904f0b ;
canonical interior SHA-256 a972286efe08c7f728dac6d3b3c972cc59b7339e73051148ffb13247ad346ad0 .
External-pin verification against existing receipt also passed. Source
payloads and actual derived aggregate magnitudes stay private. No network,
order authority, live forecast, financial recommendation or paid service.

Practical value: a future multicurrency research product should explicitly
type quote direction, aggregation order, native-calendar denominator and
historical availability, and fail closed when those contracts are not
equivalent. This audit provides reproducible counterexamples, not a new
investment strategy.
