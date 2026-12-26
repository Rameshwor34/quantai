# Local Python validation SDK (M1865–1872)

For teams integrating QuantAI into an existing local Python research workflow without running an HTTP service, this module provides explicit typed entry points around the existing native engines. No new financial calculation, automatic family detection or cross-family ranking. No API key, network, account connection, order interface, cost or deployment. It uses the installed QuantAI environment; the library is a local interface, not a new separately packaged distribution.

## Interface

```python
from pathlib import Path
from quantai import local_validation_sdk as qa

# Supply a separately recorded digest from your own controlled source records.
# This pin establishes byte identity, not source authenticity or commercial rights.
source = qa.PinnedBytes.read(Path("my-neutral-paired-returns.txt"), "<separate-lowercase-sha256>")
request = qa.StrategyRequest(source, basis="net", clock="calendar_daily")
try:
    result = qa.run_strategy(request)
    print(result.status)  # a descriptive support category, not a favorable result
    qa.save_private_receipt(result, Path("new-local-native-receipt.json"))
    qa.save_redacted_summary(result, Path("new-local-redacted-summary.json"))
except qa.LocalValidationError as error:
    print(error.code, error.remediation)  # categorical, not raw native exception text
```

The following pairs recompute exactly the native engine's receipt bytes, with no alternative metric implementation:

- `StrategyRequest(source, basis, clock)`, run_strategy / verify_strategy.
- `ForecastRequest(source, horizon_minutes, as_of_utc, block_length_issue_clusters)`, run_forecast / verify_forecast.
- `PortfolioRequest(source)`, run_portfolio / verify_portfolio. Native neutral JSON only.
- `FillRequest(source)`, run_fill / verify_fill. Native executed-fill ledger JSON only; no actual execution or orders inferred.

The source is an immutable typed PinnedBytes (in-memory exact bytes, or read a bounded regular local file using its independently recorded SHA-256). No automatic source detection, reformatting, coercion, repair or schema bridging. Existing adapters remain responsible for other source formats. Per-family native byte limits and typed declaration checks apply. A caller cannot substitute a dict, raw string, different request type or coerced boolean integer for a required typed value. Native receipt status comes from the existing bounded aggregate envelope checks; withheld portfolio or forecast support and inconsistent ledger reconciliation remain explicit rather than converted to success.

Verify against an existing independently pinned exact native receipt:

```python
recorded = qa.PinnedBytes.read(Path("new-local-native-receipt.json"),
                              "<separately-recorded-receipt-sha256>")
verified = qa.verify_strategy(request, recorded)
assert verified.verification == "exact_recomputed_receipt_identity"
```

Receipt verification confirms exact local recomputation on the supplied request and pins, not provenance, independence, market prices, model quality, prospective skill, valuation certification, approval, or permission to trade. Compatibility depends on the original numerical runtime and native contract. A pinned byte difference is an explicit error, never silently accepted.

## Optional workflows

`run_preflight(PreflightRequest(explicit_family, source, optional_metadata))` calls only the existing private parser/envelope diagnostics; it does not run any scoring, valuation or fill reconciliation. Verify using verify_preflight. Missing metadata or invalid source shape can validly generate a blocked diagnostic receipt. Pin mismatch or illegal types fail before parsing.

`run_change_control(ChangeControlRequest(prior_manifest_path, prior_pin, current_manifest_path, current_pin))` wraps the existing independently pinned two-revision governance workflow. Verify using verify_change_control. Its SDK status is history packaged/no pooled decision; inspect the private per-family native history for each remediation, rather than treating the wrapper as one combined pass. Existing source rights, handoff and evidence dossier remain complementary; no automatic approval, dispatch, remediation or review.

## Privacy and output boundary

Native receipt bytes and exact digest are available in the typed result for local developer integration. Native receipts may contain sensitive aggregate results; never treat them as a public shareable artifact. The separate deterministic redacted summary includes only fixed family, result kind, status, receipt digest commitment, verification category and explicit false claims, no original source hash, private paths, row identities, dates, financial amounts, returns or metrics. Result/source byte and source pin fields are excluded from repr. Stable LocalValidationError messages avoid arbitrary native text and suppress displayed exception chaining; do not log private sources or local paths. This is not a process sandbox or anonymization guarantee; even an aggregate receipt digest can identify a collection.

Explicit save methods use the native atomic no-overwrite local writer. No automatic write on computation or verification; no implicit output file overwrite. A typed result is not an authenticated attestation. Retain independent pins and original source bytes separately. The generated tests demonstrate no socket connect/resolve calls.

## Generated parity witness

Tests use only existing generated neutral fixtures; `python -m pytest -q tests/test_local_validation_sdk.py` (35 passed, Ruff clean). Each four-family native byte result matched the existing engine and exact recomputation; two redacted summary computations after verification were byte-identical:

| Family | Native bytes / SHA-256 | Redacted verified bytes / SHA-256 |
| --- | --- | --- |
| strategy | 2169 / 86462482e720e3566311c7503631061728879b86ebb8625496432648f3e5954b | 781 / ff5027985cb2a7a0c4cacf87789c84abface0797f0af1a33fe6ae88031a9c150 |
| forecast | 6065 / a6d208edee8b659742ce674f1348798cc49744502dc16f7bf35da724b59444a6 | 781 / 634513fe65cbc8ed2ba1e68e5d0fd7c2277712415ed62e1612f8831f67b208de |
| portfolio | 4272 / be94d26292e1443d05f6d6c088914100743cff8fa187159fc264f5a145d03b4e | 781 / 9fd0189e1f72c29f3add208c83551417672749797183dca7d42cd55fc5d33f8b |
| fill | 1428 / 4078f56b3a085f52e92808e34f783136a050803c774ee93b53ce7e98feca2837 | 774 / 8f3135d1a1d35d500dd6b842cb5b43bf8200732be1516f5fd5f001c5e22a0e63 |

The redacted hashes are for the verified result category, not the initial computed category. Sample return and forecast inputs are artificial; no real customer, investment, trading, traction or economic outcome inferred.

## Eight acceptance criteria

1. Strict immutable pinned-byte input and bounded local read: source identity reproducible.
2. Explicit typed four-family procedures: safer developer integration, no guessed schema.
3. Exact native calculation and receipt parity: avoids separate conflicting financial implementations.
4. Explicit withheld, reconciliation and failure status: prevents unsupported metric claims.
5. Independent digest-and-byte replay for each family: reproducible local research.
6. Optional parser-only preflight and native change-control wrapper: connects onboarding and governance without dispatch.
7. Categorical safe errors, redacted summary with fixed claims, explicit no-overwrite local save: responsible developer handoff.
8. 35 generated positive/adversarial, socket-refusal and native/summary deterministic repeat tests: evidence of integration behavior, no live or paid service.
