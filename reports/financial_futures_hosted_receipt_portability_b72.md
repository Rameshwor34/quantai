# B72 — Correct overly broad cross-runtime receipt assertion, keep exact futures ledger

## Observed failure (do not rewrite B69 evidence)

The B69 [hosted CI run 52204945878](https://github.com/Rameshwor34/quantai/actions/runs/52204945878)
passed web build and secret scan and failed its unit-test job on the
new `test_previous_generated_derivative_fixture_byte_preserved`.
The assertion compared the complete generated multi-derivative stdout
against the exact local runtime SHA
`bedd326a1ea86752ae797b98017fd12f6f56bd656986842de312bc6f44a2f35b`;
the hosted test reported SHA
`9a4085d61611117b843119fc37366fa89bc656d7868ddd6a52673b717bee78c4`.
The reported hash divergence establishes different serialized bytes,
not a demonstrated economic error in the futures pretrade gate. The
full derivative CLI includes floating-point option, FX, credit and swap
model outputs in addition to exact futures tick/money arithmetic. The
local and hosted runtimes differ; the logs do not show the complete
hosted receipt, so the exact contributing field is not asserted.

B69's original local same-runtime evidence remains accurate: pre/post
repair was byte-identical locally, and an additional rerun at B72 still
matches that complete same-runtime SHA exactly. However a new cross-
runtime assertion of the *whole* mixed floating/financial report was
incorrectly stronger than the futures ledger preservation objective.
The old CI failure must remain visible; no dependency changes, retry
mask, extra skips, CI-policy weakening, secret allowances or test
deselections are used.

## Narrow, directly relevant exact regression

Replace only the specific overly broad hash assertion. The test still
invokes the unchanged derivative CLI with the pinned old generated
fixture. It now extracts the entire futures ledger (all integer ticks,
money, positions, status/reasons, fee/variation and reconciliation
fields); the sole derived float in that section is checked separately
against the exact rational collateral return from opening 20,000 and
closing 19,920 minor units, -1/250. All other futures ledger fields
must produce precisely the 3,417-byte canonical JSON with sorted keys
and SHA-256 `45549bca23a10962274399c9654ed1ae56790b96dbe22171c71538c298bfdfc3`,
computed independently from B69's pre-edit local stdout. Thus the
actual economic subsystem under repair has *exact* byte-equivalent
content protection and independent numerical reconciliation without
subjecting unrelated floating-price models to an undocumented
cross-platform byte constraint. The old whole-report local receipt
and previously reported option, FX, credit and swap results remain
unaltered. Existing tests for those models still run.

No original fixture, futures code, source data, historical campaign,
public result, assertion on any pre-trade failure scenario or
application workflow was edited in B72.

## Actual verification and outstanding status

Full Ruff and one integrated *focused* run of 194 distinct cases:
27 pre-trade, 54 signed quotes, 12 paper variation, 55 normal options,
34 crude dispositions and 12 paper expiry. All passed, no failures,
skips or deselections. JUnit SHA-256
`4d87ba7ed1713df0f2cc6f12cc08ed6d9bb7fc120549026692aedbae06015b7f`.
This supersedes only the brittle CI assertion, not B69's earlier
local evidence or other financial gates. The exact new hosted PR CI
must be observed after push. Q293 partial remains: local source
workflow and receipt verification, no actual deployed SLA,
financial validity certification, or full environment equivalence.
