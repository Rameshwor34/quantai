# Private cross-family source schema preflight (M1745–M1752)

The existing project launcher composes three validated strategy, forecast,
and portfolio workflows; it is not a detailed import-format diagnostic and
does not include execution fills. This independent bounded local preflight
helps teams correct neutral source metadata and schema problems before they
run the designated native workflow. It never runs strategy/forecast scoring,
portfolio valuation, fill cash/inventory reconciliation, model, orders or
external lookup. It is not a generic broker, vendor, Excel or arbitrary
file converter. All evidence is generated.

## Supported scope and use

Explicitly choose strategy, forecast, portfolio or fill. The expected family
is never inferred from source and never automatically switched. Recognized
exact CSV headers and versioned neutral JSON schema can identify a *different*
known family for a safe categorical wrong-family diagnostic; an unknown or
malformed format can remain unknown. In particular, this preflight accepts
native portfolio JSON, not individual CSV portfolio tables (use the neutral
table adapter separately before this diagnostic). It accepts the neutral
executed-fill ledger JSON, not broker fills exports or order instructions.

Prepare the separate strict JSON metadata file as described by the appropriate
generated import_preflight_*_metadata_synthetic.json in tests/fixtures:

- schema quantai-private-import-preflight-metadata-v1, explicit family;
- source_authorization is user_owned_or_authorized or unknown_or_not_verified.
  Neither verifies rights. Unknown is reported as rights_review_required on
  otherwise admitted input and never granted actual validation clearance;
- declarations strategy: gross/net basis, business_daily/calendar_daily clock;
  forecast: integer horizon_minutes, canonical UTC as_of_utc, bounded integer
  block_length_issue_clusters; portfolio: offline-valuation mode and
  fixed_long_only_no_liabilities basis; fill: actual_reported_executions_not_orders,
  fills_and_fees_only_no_other_movements. Embedded declared portfolio/fill
  fields must agree with metadata. No missing values inferred.

For CSV exact header, recognized required columns, optional strategy turnover,
header order, duplicate/unknown/missing fields, row bounds, row width and
blank required cells are diagnosed. Forecast label/availability/probability
abstention semantics are delegated to the existing native parser. For JSON,
explicit type/object/list shape, required/unknown nested fields, strict
duplicate keys, integer lexical syntax and bounded structure are inspected.
Portfolio nested mark null is permitted as the exact source's absence
declaration (not a valuation). Fill instrument IDs, snapshot inventory set,
explicit fill fields, sequence and chronological timestamp window, bounded
lexical exact numeric text are diagnosed without executing any balance replay.

After structural admission and compatible metadata, the original native
parse/admission function runs for strategy / forecast / portfolio, not the
scoring or valuation function. This may diagnose native numeric/date/unit/
availability/horizon/order issues using fixed categorical remediation only.
Fill native strict envelope admission runs but full fill parser/replay is
intentionally not called, so reports envelope_only_requires_reconciliation.
A ready status means only candidate admissibility for the designated later
native validator, not proof of actual validation, NAV, reconciliation,
forecast performance, as-issued timing, security or rights. Do not treat
metadata authority declaration or byte pins as commercial source clearance.

Bound input by exact family cap (strategy 256KiB, forecast/portfolio 512KiB,
fill 1MiB); metadata 16KiB; JSON max 16 depth and 100000 enumerated values,
strict ASCII subset, reject unsupported numeric JSON tokens and duplicate
decoded keys. Categorical issue list is bounded; repeated known-field
defects counted. No source or metadata hash, file paths, arbitrary keys,
instrument names, source values, dates, balances, row-level errors,
source exceptions or labels are echoed. Only fixed known schema field names,
counts, status codes and static remedial actions are emitted. Counts and
byte sizes may still be sensitive; do not publish private diagnostic data.
Optional separately retained source/metadata SHA-256 compared before parsing;
a mismatch blocks that source rather than silently reparsing. Not supplied
is explicit and never independent identity.

## CLI

Generated strategy CSV SHA-256
320c006e742f342f555e2dcc6b74a80376d6eb29e0cd226a6b156a3d8e0f26fe
and strategy metadata pin
9bd04d831e786fd4f8aed127f97bbb0992ba2a2efb44452b71b45128e7a67a15.

    python -I scripts/preflight_private_import.py --family strategy --source tests/fixtures/import_preflight_strategy_synthetic.txt --metadata tests/fixtures/import_preflight_strategy_metadata_synthetic.json --expected-source-sha256 320c006e742f342f555e2dcc6b74a80376d6eb29e0cd226a6b156a3d8e0f26fe --expected-metadata-sha256 9bd04d831e786fd4f8aed127f97bbb0992ba2a2efb44452b71b45128e7a67a15

For forecast, existing external_forecasts_synthetic.txt; portfolio,
private_portfolio_table_native_synthetic.json; fill, executed_fill_ledger_synthetic.json.
Use matching generated metadata file. Explicit expected pins optional for an
initial diagnostic, not for a later native pinned production intake. Default
stdout only. --write-receipt creates a new private aggregate diagnostic
receipt without overwrite. --verify-receipt plus independently retained
--expected-receipt-sha256 reruns exact diagnostics on same source/config/pin
choices. Exit 0 means ready for designated validation (fill envelope only);
3 means blocked or rights review required; 2 invalid/bounded local read,
receipt pin mismatch or file operation. No automatic fix, auto-upload,
data mutation or native transaction calculation.

| Milestone | Acceptance and industry/research value |
|---|---|
| M1745 | Explicit four-family bounded neutral dispatch / wrong-family diagnostics, optional independent pins; no guessed workflow selection |
| M1746 | CSV header order, known missing columns, unknown counts, row width, blank required and line endings; actionable remediation without source echo |
| M1747 | Strict bounded JSON decoded duplicate/shape checks, nested portfolio marks and fill inventory/session fields, fill duplicate/sequence/window diagnostics |
| M1748 | Separate metadata schema/rights/declaration validation with exact invalid known field labels, embedded declaration cross-checks |
| M1749 | Native strategy/forecast/portfolio parser-only admission mapped to static remediations, fill envelope-only; no scoring, valuation or replay |
| M1750 | Distinct shape, declaration, native admission and source-rights states; deterministic private categorized report, no raw fields |
| M1751 | Bounded CLI, optional pinned input identity, atomic new receipt and independent recomputation without overwrite |
| M1752 | Generated valid and malformed/wrong-family examples, 34 focused controls, Ruff, six twice-repeated actual CLI witnesses |

## Actual generated acceptance

Each final generated CLI case executed twice in independent subprocesses;
byte-identical receipts:

| Case | Bytes | Receipt SHA-256 |
|---|---:|---|
| Strategy valid | 1122 | a9984edaa904b982ecd348180088cc4752b0977fcfb3819cce9cdfa2b9183bd0 |
| Forecast valid | 1124 | 9b2de59551f1bbdd8399147884113a900287a8502890b4ea2779864a483c2b39 |
| Portfolio valid | 1127 | 9e014f85499a072c51d585a9cd19eb719a93a14ab7141df3ef2fe5848aa6bbb8 |
| Fill valid envelope | 1118 | 7659e1bc3d82605c83d280a0e4fce640f612e3cb00a746b29f8b1390fe496759 |
| Wrong family (forecast supplied as strategy) | 1279 | 7c2a914bc52adedd1395f868e4cf50e139b40a080b86c337a48ca3c8b897df9f |
| Generated malformed header/unknown private-like field | 1659 | ade4b28cb4e50f9d583dbba576ee9d343d8932593b9b21584325c71d4397916c |

First three native parser-admitted/not-validated; fill envelope-only.
Wrong-family blocked before native parser. Malformed generated strategy
header reports required benchmark_return missing, one unknown field and
insufficient row count. The fake unknown field name and fake private value
are not in receipt. 34 focused adversarial/control tests passed, Ruff passed;
tests monkeypatch actual calculators and fill replay to fail if invoked.
Private no-overwrite and pin verification tested against generated fixture.
No real data, upload, broker, order, source acquisition, paid service or
commercial rights established.
