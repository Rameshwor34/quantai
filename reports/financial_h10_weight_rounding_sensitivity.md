# Q037/Q101 — actual disclosed reference-index weight variants and bounded shock attribution

The [B49 vintage review](financial_h10_methodology_vintage_review.md) measures matched old/new H.10 documentary index changes but cannot isolate changes to the weighting scheme from composition, base, trade-data vintage or currency movements. This separate study holds a hypothetical currency shock vector constant while comparing the two *disclosed rounded* weight vectors. It tests the mechanics of exposure attribution without pretending to recover exact historical weights or tradeable portfolio returns.

## Exact source and version definitions

von Beschwitz, Bastian, Christopher G. Collins, and Deepa D. Datta (2019), [Revisions to the Federal Reserve Dollar Indexes](https://www.federalreserve.gov/econres/notes/feds-notes/revisions-to-the-federal-reserve-dollar-indexes-20190115.html), Table 2 and Sections III–IV; [official PDF table](https://www.federalreserve.gov/econres/notes/ifdp-notes/Revisions_to_the_Federal_Reserve_Dollar_Indexes_Jan_2019.pdf#page=7), DOI [10.17016/2573-2129.48](https://doi.org/10.17016/2573-2129.48). Board of Governors of the Federal Reserve System, [website disclaimer](https://www.federalreserve.gov/disclaimer.htm). Reviewed December 27, 2026 UTC. Both public official presentations agree on the Table 2 old/new cells. Source reports the legacy series weights were frozen on 2016 trade data; the displayed new weights use 2017 trade data. The comparison therefore jointly reflects different rules, observation years and membership: it is not an isolated causal estimate of adding services, nor a historical daily-weight panel.

Use all 31 economy labels in Table 2. There are 26 members per version, 25 in common, 27 in the union, and four documented nonmembers in both. Vietnam joins and Venezuela leaves. Nonmembership is explicit rather than confused with unknown or a missing active weight. The seven-economy AFE-labeled group is checked against Table 1 and held fixed in the stress, not inferred as an investment region. The prose reports the India increase as 0.7 percentage point while Table 2 displays an increase of 0.6, consistent with arithmetic on the displayed columns; retain the distinction without claiming that either source presentation is erroneous or reconstructing more precise weights. Only the two rounded weight columns and explicit membership drive the sensitivity. No actual exchange-rate input, daily index levels, proprietary benchmark source or full source document is embedded.

The actual transcription is kept in a local private receipt. Only documentary source identifiers, coverage, conditional study summaries and commitments appear publicly; no raw market observations or full weight table. The Board source is a public government methodology note, with no independent commercial permission asserted for other input sources or market datasets.

## Rounding-aware calculation

Displayed weights are in tenths of a percentage point, and their totals are 100.2% old and 100.1% new. They must not be used as exact unit weights or silently divided by an inconsistent total. Conditional on the common rounding convention (nearest 0.1pp), each active weight is allowed in the closed displayed value ±0.05pp box, intersected with [0,1]. Each nonmember has exactly zero exposure. Enforce Σw=1 separately for each version. Infeasible rounded vectors, wrong memberships, duplicate/missing rows, wrong year/source or unpinned bytes are rejected. These are deterministic rounding-consistency sets, **not** statistical confidence intervals, confirmed unrounded provider weights or exact portfolio constraints.

For one transparent feasible point, move each reported center fraction toward its available upper/lower bound in proportion to its remaining room until the sum is exactly one. Keep the choice labeled as one feasible point only. For each matched shock vector g in log basis points of foreign currency units per dollar, the hypothetical geometric index log change is Σwᵢgᵢ. Positive is USD appreciation, not an investment payoff. Exact rational extrema allocate residual unit weight to available coordinates in ascending/descending order of shock. Compute the new-minus-old conditional range as [min new − max old, max new − min old] under independent feasible boxes; simultaneous endpoint realizability follows from their separate constraints. The feasible-point difference is reconciled exactly into entrant, exit and common-member reweight contributions. No separately assumed joint rounding law, known constituent market moves or realized strategy P&L.

## Seven fixed conditional scenarios

Numerical summaries below are **hypothetical** log-bp sensitivity to common shocks based on the publicly disclosed rounded government weights, not sourced market movements or investment returns. All other unspecified shocks are zero. The AFE-labeled stress uses +100 log bp on the seven named AFE economies and −100 on the rest of the declared label axis. The mixed stress is China +150, euro area −100, Canada +50, Vietnam +200, Venezuela −200. These fixed stresses were not selected from market observations.

| Shock | Difference (one feasible point; new − old) | Conditional rounding bounds |
|---|---:|---:|
| Uniform USD +100 log bp | 0.000 | [0, 0] |
| China +100 | −5.396 | [−5.50, −5.30] |
| Euro area +100 | +1.404 | [+1.30, +1.50] |
| Vietnam +100 | +1.296 | [+1.25, +1.35] |
| Venezuela +100 | −0.192 | [−0.25, −0.15] |
| AFE-labeled group vs others | +10.254 | [+8.80, +11.60] |
| Fixed mixed | −5.669 | [−6.15, −5.15] |

Every admissible unit-weight vector transmits a uniform 100 log-bp shock as 100 log bp: no artificial exposure due to rounded sums. Every non-uniform scenario above has a sign-stable version difference under these particular rounding boxes. That demonstrates *conditional exposure sensitivity to the disclosed weight differences*, not model quality, measured market performance, effect significance or a causal structural break in historical financial returns. The selected feasible-point half-L1 weight difference is approximately 8.55%; a descriptive allocation difference, not executed turnover or cost.

## Reproduce and verify

```text
python -I -B scripts/audit_h10_weight_rounding_sensitivity.py --transcription <private-reviewed-json> --expected-sha256 <independent-local-pin> --local-research-rights-declared
```

Exact JSON schema: schema tag `quantai-h10-board-table2-weight-sensitivity-v1`, mode `private_board_table2_transcription`, the source and PDF URL constants, integer table=2, old_basis_year=2016/new_basis_year=2017, and all 31 economy records in the declared module axis with integer `old_tenth_pp`/`new_tenth_pp` (explicit null for documented nonmembers). A generated-only test mode is distinct and cannot impersonate a real intake. The private payload must match the separately supplied SHA-256 and be a bounded local file; stdout has only counts and commitments. Optional private output refuses overwrite. No network or automatic publication.

Actual input pin `8938292ca1b403cc81b2a9e63526424f5db26880457fa9bb49e4b693aae80ee9`; canonical private body `a5f8c38e85ab810a7acc17a55d38bb27ef8472aae79188d9f513ff172949026d`; whole private receipt `08adbc922f343d373941094a841f41582ab894f913cc083312b1d051d0384771`. Independent SciPy HiGHS linear programs constructed from the transcribed source weights reproduced all 28 extrema (seven scenarios × two versions × min/max) to 1e-9 log bp; seven exact contribution decompositions reconcile. Two fresh CLI runs gave identical redacted output SHA-256 `664568fa271f3306abf7d577651e21f760242eb5e6311e341259385afce34afd`. The actual transcriptions/receipts remain private and transient; the reproducible test suite uses separately invented weights.

Q037 remains partial: actual declared old/new index membership and weight methodology evidence plus conditional contribution bounds improve the reference example, but actual equity-index rule history, authorized full weights and synchronized market inputs, as-issued clock, independent replay, and causal historical attribution are unresolved. Q101 gains a concrete same-source rounded metadata cross-check, not independent vendor truth. This is not a portfolio benchmark or permission to trade.

Verification at B49 base ddad533ff727e0663f6d924badb01c98899e8589: 14 focused cases, 106 combined passing tests (including H.10 and CPI archive/precision suites and prior equivalence calibration); full-repository Ruff clean. One existing AnyIO pytest deprecation warning. No full hosted CI on the review branch.
