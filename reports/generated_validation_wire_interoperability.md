# Cross-language local generated wire interoperability (M2225–2232)

The factory-only generated validation API and Python TestClient client already verify independent local SDK arithmetic and exact generated receipt bytes. This adds the distinct external-language integration point: a **standalone offline Node verifier** of a versioned generated wire capture and independently pinned native expectations from the Python SDK. It tests exact Python-to-JavaScript wire serialization, generated source/metadata identity, unit/status semantics and receipt byte integrity. No npm packages, server, network client, external HTTP, browser upload, arbitrary endpoint, real private data, deployment or trading.

The Node verifier does **not** implement native portfolio/strategy/forecast arithmetic, does not approximate financial values, and does not regenerate Python floating-point JSON canonicalization. Native, preflight and summary receipt bytes are compared by independent cryptographic expectations from a separately computed actual local Python SDK call. The Node client validates type/scope/input/status cross-links without reinterpreting a return or balance as a metric of another family. A supplied expectation is a caller-pinned commitment, not authenticated third-party evidence. This demonstrates cross-client wire contract interoperability, not independent model/market validation.

## 1. Capture fixed synthetic wire and independent expectations

Use existing reviewed exact generated fixture API. Only the four fixed existing synthetic source/metadata bytes in tests/fixtures are loaded by the factory. No raw data paths or payloads are sent as HTTP request values. This captures actual FastAPI request canonical bytes and exact ASGI response body bytes via the existing admitted TestClient transport. The independent SDK expected response is computed separately from the ASGI request path on the same pinned generated fixture. Capture compares generated response JSON to that independent expectation before writing.

```text
python scripts/capture_generated_validation_wire.py --openapi tests/fixtures/generated_validation_openapi_v1.json --openapi-sha256 eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af --output-dir artifacts/generated-wire-capture-one
```

New local directory only, exact readback, capture marker last, no overwrite. Ten files: four fixed request/response pairs, sdk-expectations.json (separately computed generated native/preflight/summary byte commitments), and wire-capture.json (bounded wire roles, request/response digests and fixed HTTP status/content type/cache/contract header). Generated values are artificial; this mechanism never admits actual private source input. Keep raw wire captures local unless they are deliberately reviewed generated-only artifacts; do not replace historical evidence or re-pin changed input merely to pass. Record the capture and expectation hashes separately before invoking the Node verifier.

## 2. Independently verify wire in Node

```text
node scripts/verify_generated_validation_wire.cjs --schema tests/fixtures/generated_validation_openapi_v1.json --schema-sha256 eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af --capture artifacts/generated-wire-capture-one/wire-capture.json --capture-sha256 <separately-recorded-capture-pin> --expectations artifacts/generated-wire-capture-one/sdk-expectations.json --expectations-sha256 <separately-recorded-SDK-expectations-pin> --write-review artifacts/generated-wire-node-review.json
```

Only Node built-in filesystem/path/crypto/UTF-8 utilities, no dependency install, network transport or framework runtime. The script also exports review(options), strictJson, canonical and sha for local developer testing. Its review function receives five explicit independent schema/capture/expectation file identities and their pinned content commitments. The generated review can be verified by running the same command with --verify-review artifacts/generated-wire-node-review.json --expected-review-sha256 <separate-review-pin> instead of --write-review; default writes canonical review bytes to stdout. Explicit write is local no-overwrite and digest readback.

Version 1 accepts only the exact reviewed machine-readable OpenAPI schema SHA-256 (8941 bytes, canonical schema fixture). It verifies generated route, operation and family-discriminated request union; the exact digest attests the reviewed schema representation, not a newly invented contract. The verifier freezes the four known synthetic source/metadata pins, family fixture IDs, explicit declaration sets and units/status categories, not arbitrary request contents.

The Node wire contract checks bounded strict UTF-8 JSON, duplicate key rejection, finite and safe integer cells, fixed fields, exact canonical request bytes, strict generated-only response envelope, approved fixture/units/status/source/metadata identity, false claims, exact wire metadata, canonical base64 decoding and digest equality to the separate independent SDK expectations. It verifies decoded native schema/scope/input digest and byte count, declared return/probability or portfolio/fill support subset, preflight identity and source/metadata byte counts (not original source hashes in the redacted preflight receipt), summary status/family/native receipt cross-link. Inner native digest syntax is checked, but the authoritative byte comparison is against the independently pinned SDK native, preflight and summary bytes. Node does not re-seal a native receipt or recalculate its Python canonical float body.

Local file reads are bounded regular-file identity/readback checked, no remote URLs, UNC or traversal components, symbolic paths, unknown/duplicate family filenames, arbitrary file names from index or hidden transport. Raw wire responses are restricted to the reviewed generated fixtures; aggregate review outputs only family/unit/status and exact source/metadata/request/response/receipt commitments, no financial values or source rows. Digest commitments can remain identifying; no customer-data or public-deployment clearance.

## Actual end-to-end verification

Two separate actual Python TestClient captures ran all four fixed generated native SDK cases. The two 10-file captured directories were byte-identical, and Node ran exact verification using independent expected SDK pins:
- Reviewed OpenAPI `eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af`.
- Wire capture index `bbe0191e154d9a90cfd61c7a7a7717fdce03c5b64e70f1c30dfe23935b4b39e6`.
- Independent SDK expectations `b04a8b20328f8582f93640d431ea9f875eb94c50afe452079ba4748c6c6adba7`.
- Two exact Node aggregate reviews 4011 bytes, SHA-256 `ee7f398c369e2aea9078b828f4d7c2371f7bb19215bd2091cdd49fc15a72de8b`; independently pinned CLI verification true.

Each four-family native receipt commitment matches the existing reviewed generated Python API/SDK witness: strategy `86462482e720e3566311c7503631061728879b86ebb8625496432648f3e5954b`, forecast `a6d208edee8b659742ce674f1348798cc49744502dc16f7bf35da724b59444a6`, portfolio `be94d26292e1443d05f6d6c088914100743cff8fa187159fc264f5a145d03b4e`, fill `4078f56b3a085f52e92808e34f783136a050803c774ee93b53ce7e98feca2837`. All corresponding parser-only preflight and redacted-summary receipt byte digests also matched independently expected Python SDK values.

27 focused generated Python-to-Node tests passed, Ruff clean. Node v24.17.0 verified on this local Windows environment (no claim that another Node/OS execution was run). Uses Node built-ins only; compatible syntax intended for Node 20+, with actual CI result to be observed separately. The normal existing Starlette TestClient deprecation warning was observed; no dependencies updated. Tests include two independent real captures, no-overwrite and pinned replay, hostile response units/status/source/metadata and false-claim fields, rehashed base64 native/preflight/summary changes, noncanonical Base64, duplicate/nonfinite/invalid UTF-8/BOM/trailing JSON, re-pinned wrong fixed request or native input, source/capture-role/header/path and schema/pin failures, and Node HTTP/HTTPS/net/fetch refusal control. The artificial altered captures used in negative tests are explicitly synthetic, not actual customer data or native arithmetic results.

## Eight acceptance gates

1. Fixed generated-only exact schema, pinned four-family identities and actual in-process Python capture, no raw user request payload.
2. Independent local native SDK expectation contract separated from raw wire capture, with independent hashes and declared bounds.
3. Standalone Node bounded regular-file verifier and strict duplicate/UTF-8/numeric JSON admission without package installation.
4. Exact generated request/runtime schema, fixture/units/metadata/declaration and safe wire header/status checks.
5. Exact canonical Base64 decoded receipt byte-digest match to independent SDK expectations, plus source/status/preflight/summary semantic cross-links.
6. Explicit no native arithmetic or original-source authenticity claim from JS, no financial values exported.
7. Deterministic privacy-conscious local review and exact independently pinned no-overwrite verifier.
8. Actual two exact Python→Node generated capture/review cycles, 27 hostile/positive tests and no network proof.
