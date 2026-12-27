# Financial audit B15 — drawdown gaps and validated chart NAV

Q174: the PDF identifies a zero-filled chart helper that can flatten missing
returns through a loss episode. The defect existed both in the shared
`equity_curve` helper and in the campaign export, which independently
zero-filled all three series, computed net drawdown without the initial
unit peak, and displayed only every fifth observation. The legacy engine
itself also imputes missing held returns and incomplete equal-weight
benchmark returns; replacing only the chart's final fill would not detect
those already-imputed values.

## New path and support propagation

`validated_nav_path` is a cashflow-free simple-return chart computation.
Its unit opening NAV is included as an initial peak. It aligns to the
declared expected observation calendar, keeps explicitly observed zero
returns distinct from missing/unsupported returns, and preserves the
exact known prefix. At an absent, rejected, unsupported or numerically
unrepresentable return, both NAV and drawdown become unknown, and later
returns cannot restore the absolute wealth or historical running peak.
No fabricated flat return, omitted date, carry, or unanchored continuation.
A genuine -100% observation has NAV zero and drawdown -100%; subsequent
returns require recapitalization and are withheld. A separate reconciled
cashflow ledger or independently established path would be needed to
evaluate a broken history. This helper alone cannot certify that the
input calendar or returns are authentic.

The legacy backtest now retains the number of missing held-asset
observations by date, in addition to the existing aggregate count; this
does not change any original numerical backtest output. Campaign
chart admission masks a strategy date when an actually held asset's
return has been imputed, and masks the benchmark if any declared
equal-weight member return is unsupported or there is no member.
This distinguishes a finite available-member mean from complete
declared-member support. It does not certify an official benchmark,
listing history, event adjustments, liquidity, real fills, or costs.
Recovery v2 explicitly persists the two boolean support paths under a
source/identity checksum. Old recovery inputs lacking per-date support
cannot claim validated paths; their identity-bound prior receipts remain
historical.

## Export and rendering

New Lab chart records have schema `cashflow_free_nav_path_v1` and every
expected observation date, with explicit status arrays for gross, net
and benchmark. JSON null represents unknown NAV/drawdown. The full
negative net drawdown path is calculated from the very same admitted
net NAV and initial peak. Full-window maximum drawdown is withheld if
net support is incomplete. A complete path must reconcile its maximum
to the reported run metric. Existing stored campaign metrics are
not re-certified by the chart. Future holdout exports use the same
NAV-support path; no holdout was opened or rerun here.

The Python public artifact and API validators and the TypeScript
consumer enforce identical date/length support, gap/ruin-state
transitions, finite values, running-peak drawdown, and full-path
maximum consistency. The browser displays explicit unavailable values,
gap date and reason, accessible support tables, and no line connection
or conversion of a null drawdown into 0%. Comparisons with incomplete
new chart paths are withheld. Frozen historical weekly chart payloads
remain supported and visibly identified as legacy, not as validated
paths. No historical artifact bytes, headline results, trial logs,
holdout receipts, or deployment workflows are changed.

## Evidence boundary

All new tests use generated returns or existing published synthetic
snapshots. They cover first-period loss, independently calculated NAV
and peak, calendar holes, held/unheld missingness, partial-member
benchmark support, invalid returns, numerical overflow/underflow,
ruin, status tampering and cross-runtime Python/TypeScript parity.
The public data receipt remains the exact 323-file historical snapshot
(288 runs and 24 portfolio risk results). No real market history,
commercial data rights, or new performance claim is established.

The locked Next.js dependency install, TypeScript check, production static
build, and historical run/risk browser-runtime validators were exercised.
The optional rendered headless smoke could not launch: the system
Chromium launcher had no browser executable and the Playwright browser
was not installed. Thus this milestone asserts build and runtime-contract
verification, not a fresh visual-browser rendering check.

Final combined focused regression: 362 distinct tests passed, including
the gap-aware chart, Python-to-Node parity, API and store contracts,
recovery identity and support, existing financial metrics/engine,
public release verification and all six leakage files. The existing
browser-runtime suite also accepted all 288 legacy run and 24 risk
records; the pinned M240 web contract passed after fetching its exact
historical source revision. Ruff passed for all changed Python files.
