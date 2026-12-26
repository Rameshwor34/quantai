# M2801-M2808: Native emerging factor annual rounding-feasibility audit

## Research question

Can a mismatch between compounding printed monthly returns and a separately
printed annual return be called a source error? This isolated current-edition
test measures a conservative arithmetic rounding envelope on the actual
native annual and monthly blocks. It is distinct from the prior regional
daily-to-monthly construction and risk/BTC attribution; it changes no
historical method or data and identifies no source defect. It exposes a
practical false-rejection risk if future product ingestion were to require
point equality between frequency-specific publications.

### M2801: independent actual source admission

Using existing Fama-French local archives only, the original pinned
`global_factor_source.load_sources` checks all four exact ZIPs, original
receipt, edition 202610, native factor schema and period blocks. Only
Emerging monthly and annual blocks are selected for this analysis. The
original capture receipt hash:
`aef99b4eda9b8d924f7d082e4a3008b1bb006b879e98a30be1ea30847319340b`.
Emerging ZIP hash:
`9cbfeab0e26c077d43521224d51bac760d012306f880cac5a394fe4ca37d2321`.
Other native pins are rechecked and recorded in the aggregate. No new
network or source conversion.

Source: [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/data_library.html),
[Emerging factors methodology](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5emerging.html).
Copyright Kenneth R. French and upstream data rights retained; local research
only. No commercial license or redistribution clearance established.

### M2802: frequency and support domain

Annual labels 1990-2025, fixed three 12-year cohorts 1990-2001,
2002-2013, 2014-2025. Exact twelve calendar month-start labels and finite
native values for each evaluated measure in that year, matching native
annual value, no filled data. RF can be evaluated independently; market
total and excess require complete RF and Mkt-RF support. No daily calendar
inference. July-Dec 1989 and partial 2026 are not annual observations. No
annual values inserted into a monthly history.

### M2803: exact return and rounding contract

All native printed values are simple USD percentage returns. For a
printed two-decimal value v, use the hypothetical nearest-hundredth closed
interval [v-0.005, v+0.005] percentage points. This is a stated mathematical
assumption, not an independently verified historical printing algorithm.
Use exact rational arithmetic. For each month monthly market-total return
interval is the sum of Mkt-RF and RF intervals. A twelve-month positive
gross-factor chain gives lower, middle, upper annual total and RF as

`100*(product(1 + v_i/100)-1)`

using each endpoint in sequence. Reject any nonpositive lower gross factor.
For annual excess construct conservative interval [total_lower-RF_upper,
total_upper-RF_lower]. Total/RF dependence is intentionally ignored, so
this outer envelope may be wider than the attainable interval. Native annual
Mkt-RF and RF each have the same independently defined print intervals;
native annual total interval adds both. Interval disjointness rules out
this rounding-only reconciliation under the stated assumptions; overlap
does not prove the same unrounded path or methodology. No rounding used to
decide interval boundaries.

### M2804: false-rejection controls

Compare pure exact point equality and then equality after rounding both
points to 0.01 percentage point using ties-to-even. Compare with the
conservative interval overlap result. Thus a point mismatch can be
distinguished from a rounding-inconsistent discrepancy. Separate each of
market total, RF, excess: no pooled units, no source error conclusion.

### M2805: long-short spread boundaries

SMB, HML, RMW, CMA only report support, never compound or sum them to
invent native annual portfolio-factor results. Underlying legs and their
rebalance histories are unavailable. Full monthly support does not imply
native annual support. Separate actual native annual values even if missing.

### M2806: actual aggregate result

448 monthly and 36 annual source labels. All 36 annual years have twelve
monthly labels and complete market/RF support. None of the 108
quantity-year exact central comparisons were equal. Even after re-rounding
to a cent of a percentage point, point differences across the three cohorts
were:
- market total: 6/12, 9/12, 8/12 (23/36);
- RF: 10/12, 8/12, 11/12 (29/36);
- market excess: 7/12, 9/12, 6/12 (22/36).

Yet in all 36 years, for all three quantities, the conservative monthly and
native annual intervals overlapped. Therefore rounding-only reconciliation
is **not ruled out** by this test; it does not establish that rounding is
the true explanation. No disjoint interval was found and there is no new
provider bug finding. Underlying frequency-specific construction or
revision details remain unverified. First cohort has all 12 years with
monthly SMB support but only nine native annual SMB values; two incomplete
RMW years and three incomplete CMA years also stay unfilled. Later cohorts
have all 12 native annual and full monthly long-short support, but no
annual spread reconstruction is attempted.

### M2807: test and implementation checks

21 focused synthetic tests, Ruff clean. Exact quote cent-bound, invalid
nonfinite/precision/type, positive gross factor, twelve-month requirement,
closed interval touching, disjoint both directions, bad interval,
conservative difference, point rounding distinction, complete, deliberately
disjoint annual control, missing market with independent RF, missing month,
missing annual spread, exact schema and fixed-year bounds. Demonstrates
the audit can reject a deliberately incompatible annual observation, not
a test that always passes.

### M2808: exact receipt replay

Existing project Python (includes existing package dependencies); from
repository root, supply the explicit directory of all four pinned ZIPs and
original source receipt:

```powershell
python -I -B scripts/audit_ff_annual_rounding.py --ff-source-dir 'C:\private\factors' --receipt 'C:\private\annual-1.json'
python -I -B scripts/audit_ff_annual_rounding.py --ff-source-dir 'C:\private\factors' --receipt 'C:\private\annual-2.json'
python -I -B scripts/audit_ff_annual_rounding.py --ff-source-dir 'C:\private\factors' --receipt 'C:\private\annual-1.json' --verify-sha256 ea047cfd6bfb92df7e63c28272d134c0deafdcf4ba7c4cff64be4379f8171df2
```

Two exact fresh receipts independently reproduce outer SHA-256
`ea047cfd6bfb92df7e63c28272d134c0deafdcf4ba7c4cff64be4379f8171df2`
and canonical pre-digest SHA-256
`3d6f96543531ee555f06d69e350ad385621d0adcb4c75fcdbf0fd04a175afaca`.
Exact external pin verification passed. Outputs consist only of aggregate
counts/classifications, no financial values, no original source rows.
Private evidence remains local. No market return forecast, trade, live
system, legal license determination, or original issue-time conclusion.

Practical value: any future source-validation importer should avoid
flagging rounded frequency-specific observations as corrupt solely because
their compound point values differ, and preserve separate evidence labels
and missingness instead of manufacturing frequency equivalence.
