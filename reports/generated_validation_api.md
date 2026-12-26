# Generated-only local validation API / SDK interoperability (M2185–2192)

The public QuantAI FastAPI demo intentionally serves published/precomputed evidence and bounded public research inputs. The private Python SDK accepts locally pinned validation data and should not upload that data into the public API. This developer integration example fills the narrower gap: a **separate factory-only generated-fixture ASGI app**, exact typed OpenAPI contract, and TestClient-only client independently verifying native result equality. The public quantai_api.main app/router is not modified or mounted with this route. No HTTP server is started, no public deployment, external networking, raw customer source payload, credentials, broker, payment or trade is supported.

## Generated fixture-only contract

Create the app with `create_generated_validation_app(fixture_directory)` in quantai_api.generated_validation. It loads exactly four existing reviewed synthetic fixture source files and their corresponding strict metadata files, each exact hardcoded SHA-256. A caller cannot add arbitrary sources, supply source paths or raw data to the API, choose another source digest, or silently replace a generated fixture; altered local fixture bytes prevent factory admission. These pinned test fixtures are in tests/fixtures. Factory code has no module-level ASGI app object or server command. It has an explicit generated TestClient host guard; not a network server or security sandbox for malicious Python code. Even a localhost TestClient base URL is refused for this contract, which expects the default trusted in-process client.

GET /openapi.json and POST /generated-validation/v1/run are the only admitted paths/methods. POST is a strict typed discriminated union on family, with exact required schema version, fixture ID, source and metadata SHA, explicit units, and family-specific declarations:
- strategy, strategy-synthetic-v1: daily_simple_fraction; basis and clock match pinned fixture.
- forecast, forecast-synthetic-v1: binary_event_probability; horizon_minutes, as_of_utc and block_length_issue_clusters match pinned fixture.
- portfolio, portfolio-synthetic-v1: declared_base_minor_exact_rationals; offline-valuation mode and fixed_long_only_no_liabilities basis.
- fill, fill-synthetic-v1: declared_account_currency_exact_rationals; reported-executions/not-orders and fills-and-fees-only declarations.

Units are scope labels, not conversions or comparability of different families. Request must exactly equal the reviewed generated fixture declaration; mismatched pins, units or declarations refuse. Explicit 'generated' source metadata is asserted authorization only, not verified ownership or market truth. No actual private data input is accepted. Response contains generated native receipt, parser-only preflight receipt and redacted summary as exact base64-encoded canonical bytes with each SHA-256, explicit family/unit/status and fixed false claims (actual independent validation, customer data, deployment, trades). Base64 is encoding, not privacy encryption. It is permitted here only because the four sources are pinned artificial fixtures.

The generated app reuses strict JSON/header validation and SDK methods. Canonical path, proper method, no query/credentials, identity encoding, explicit JSON content type and content length, bounded 4096-byte body/frames/deadline, duplicate/nonfinite/invalid shape refusal, strict Pydantic fields/types, fixed non-echo errors and private/no-store responses. No automatic recovery, arbitrary dispatch or data repair.

## Exact pinned OpenAPI and native parity client

Reviewed machine-readable schema: tests/fixtures/generated_validation_openapi_v1.json (8941 bytes, SHA-256 `eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af`, canonical JSON; no trailing newline). The client admits only existing exact TestClient local transport, refuses arbitrary HTTP clients/external URLs, reads and independently checks pinned canonical OpenAPI, validates local-only refs, exact generated route/version/operation/discriminator union. It sends exact generated fixture identity declarations (not source rows). It validates bounded response headers/body/schema, strict base64 encodings and digest commitments, independently replays local SDK generation on the same reviewed fixture pins, and compares exact native/preflight/summary bytes plus the entire expected unit/source/status response envelope. A response with authentic-looking re-sealed artificial digest is not accepted if any exact local bytes differ. Changing installed OpenAPI generator behavior requires explicit schema review/version update; a pin is never silently replaced.

Developer example (from checkout with existing Python/API dependencies; no server):

```python
from pathlib import Path
from starlette.testclient import TestClient
from quantai_api.generated_validation import create_generated_validation_app
from quantai_api.generated_validation_client import execute_generated

fixtures = Path("tests/fixtures")
reviewed_schema_pin = "eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af"
generated_app = create_generated_validation_app(fixtures)
with TestClient(generated_app) as local:
    result = execute_generated(local, fixtures, "forecast", reviewed_schema_pin)
    print(result.family, result.units, result.status, result.exact_native_bytes_verified)
```

API directory and src must be on the Python import path (the provided script sets them). Reproducible all-four demonstration:

```text
python scripts/demo_generated_validation_api.py --openapi tests/fixtures/generated_validation_openapi_v1.json --openapi-sha256 eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af --write-receipt artifacts/generated-api-witness.json
```

For independent exact replay use --verify-receipt artifacts/generated-api-witness.json --expected-receipt-sha256 <separately-recorded-pin>. Explicit local output refuses overwrite; by default emits aggregate witness canonical JSON stdout. Witness contains only fixed artificial fixture source/metadata/native/preflight/summary digest commitments and categorical unit/status, no actual customer/market rows or returns. No network use by client; actual source calculations occur independently locally on fixed generated input. This is interoperability/reproducibility, not independent validation of data/model skill or any financial decision.

## Actual verified generated evidence

Two separate actual in-process app/TestClient example CLI executions produced identical 3144-byte aggregate witnesses SHA-256 `ae8eb93d93b37c589f8e9db81e2da347a86de61e3905bb189efdb3c2704bcaec`, independent CLI witness pin verify true.

| Family | Exact native receipt commitment | Independent parser-only preflight commitment | Computed-local redacted summary commitment |
| --- | --- | --- | --- |
| strategy | 86462482e720e3566311c7503631061728879b86ebb8625496432648f3e5954b | a9984edaa904b982ecd348180088cc4752b0977fcfb3819cce9cdfa2b9183bd0 | 5574240b9188acce3311156275c0f9c0724c36dec6c35d5598afd83518d7ca2a |
| forecast | a6d208edee8b659742ce674f1348798cc49744502dc16f7bf35da724b59444a6 | 9b2de59551f1bbdd8399147884113a900287a8502890b4ea2779864a483c2b39 | d8ae805e52857b15ebf95e027d6facaf2789bd6d2a9552d2b62d55b5da72f6e2 |
| portfolio | be94d26292e1443d05f6d6c088914100743cff8fa187159fc264f5a145d03b4e | 9e014f85499a072c51d585a9cd19eb719a93a14ab7141df3ef2fe5848aa6bbb8 | d0b3e45b3b649b70349e846be7b9d4f1b77868de7038424f7c6aa9d8d1cc8486 |
| fill | 4078f56b3a085f52e92808e34f783136a050803c774ee93b53ce7e98feca2837 | 7659e1bc3d82605c83d280a0e4fce640f612e3cb00a746b29f8b1390fe496759 | 0e441cfa477c05a714c128f0546e3da2b0e0176459950ab46b0360490ee75c0e |

30 focused tests passed, Ruff clean. Two existing dependency warnings observed: Starlette httpx TestClient deprecation and Mangum event-loop warning when importing existing public app to verify non-mounting. No dependency upgrades. Tests exercise exact schema fixture, native/preflight/summary parity for all four families, strict family/units/declaration/source/metadata pin mismatch, arbitrary raw-field refusal, hostile duplicate JSON/nonfinite/oversize/query/credential/content-type/path/method, non-default host and external-client refusal, tampered independently rehashed response, local source substitution refusal, no public route mount, and no external network calls during admitted in-process execution.

## Eight acceptance milestones

1. Separate generated-only app factory with exact four reviewed synthetic source/metadata pins; never public mount or data upload.
2. Strict discriminated four-family typed request including explicit unit/source/declaration identity and status response contract.
3. Bounded strict local JSON/framing/path/credential/host guards and fixed error messages; no raw data field.
4. Exact machine-readable pinned OpenAPI schema v1 and reviewed local route/ref compatibility checks.
5. Existing trusted TestClient-only transport, no external client or network fallback.
6. Independent local SDK recomputation and exact native/preflight/redacted-summary bytes plus unit/source/status envelope comparison; no alternative arithmetic.
7. Runnable local developer demonstration, exact independently pinned generated witness, no overwrite or deployment claims.
8. 30 focused positive/hostile tests and twice-exact all-four CLI witness verification; concrete native interoperability evidence on local generated inputs only.
