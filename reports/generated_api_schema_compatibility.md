# Generated API schema compatibility review (M2265–2272)

This offline, versioned compatibility policy is specific to the fixed synthetic generated-only OpenAPI v1 contract, not the public market API or JSON Schema in general. It binds independent exact SHA-256 pins for both byte inputs and anchors the left side to the previously reviewed fixture eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af. A new baseline requires explicit policy revision, not just a new checksum. The current factory has no server launch or public mount.

## Acceptance gates

| Milestone | Added operational capability |
|---|---|
| M2265 | Bounded, strict independently pinned schema inputs and frozen policy version; prevents silent replacement of the compatibility baseline. |
| M2266 | Normalize reviewed local references, object property inventory, required, enum and oneOf order; ignore only designated documentation annotations. |
| M2267 | Detect version/route/operation/discriminator/request-body changes and HTTP status or response binding changes; helps consumers identify changed dispatch. |
| M2268 | Separate request-side accepted-input widening from response-side promised-output narrowing, using exact integer scalar bounds; flag opposite direction as breaking. |
| M2269 | Treat fixed units, family, fixture identity, source scope/declarations, native/preflight statuses and safety constants as breaking changes even when one-sided schema set inclusion might hold. |
| M2270 | Reject unsupported semantics (remote refs, extra schema keywords, unknown regex, unknown media, duplicate keys, invalid scalar bounds); classify open object widths and unrecognized optional request fields as unknown, not endorsement. |
| M2271 | Produce deterministic categorical review with independent source pins, no candidate-only property labels or constraint values, local no-overwrite output and exact pinned replay. |
| M2272 | Replay the actual generated factory schema twice without a server and test separately constructed mutation controls; no external service, customer data, trade or deployment. |

## Policy interpretation

- **normalized_schema_equal:** normalized supported schema equal, not runtime correctness. Exact bytes are reported independently.
- **directional_schema_change_review_required:** supported one-sided mathematical schema compatibility only; existing exact-pin clients may still reject the changed contract, and fixture runtime declarations may be stricter. Never auto-promote.
- **unknown_review_required:** unsupported or ambiguous semantics; no conclusion. Explicitly unsupported candidate structures yield one bounded categorical reason instead of echoing arbitrary input.
- **breaking_change:** known incompatible change found. Other unknown reasons can coexist and remain visible. Any change to a fixed units/declaration/status/safety field is conservatively breaking. Status additions are breaking for the existing strict consumer. Added response props are breaking for a closed consumer. Removed props are conservatively breaking, even where a hypothetical general schema client might tolerate an optional removal.
- Only fixed closed objects and scalar string/integer/boolean fields are understood, with finite bounded integers, literal/enum, length, exact known regex and simple numeric bounds; no inferred schema equivalence for compositions, new routes, extra components, external references, unknown regex, defaults, formats or extensions. The policy deliberately does not prove general JSON Schema subsumption, pattern-language inclusion, cross-field runtime semantics, client acceptance, security, or deployment authority. Exact pins from the caller do not authenticate a publisher.

## Local CLI

Use the reviewed fixture and separately pinned local candidate. Inspect the status; a successful command means a review receipt was produced, not that a change passed promotion.

```powershell
python scripts/review_generated_api_schema.py --baseline tests/fixtures/generated_validation_openapi_v1.json --baseline-sha256 eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af --candidate <candidate.json> --candidate-sha256 <independent-candidate-sha256> --write-review <new-local-review.json>
```

To reproduce, pass the same inputs with --verify-review and --review-sha256 instead of --write-review. The receipt path must not already exist for a new write. No schema downloads, server connection, customer input or package installation.

## Actual local generated witness

Two independently instantiated factories returned exact canonical OpenAPI bytes equal to the reviewed repository fixture. Two separate synthetic candidate constructions and analyses produced identical review bytes on Windows:

| Scenario | Candidate SHA-256 | Review SHA-256 | Bytes |
|---|---|---|---:|
| Exact factory schema | eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af | f10f81d32f56288043bca49662257cd6d944c6f9f2da22a3cd585f06ceade088 | 509 |
| Horizon max narrowed to 60 | 1ede0a65bae9b440a5952c0f35aa61bfa67963ab306dbb7395adbf2d3b0012cb | 69ebd573813c78e72d2b9923fbec50cf24b74a098d4dba1ae0fbb1c11161b4d1 | 617 |
| Horizon max widened to 20000 | a5946493b8247ebadd2f2082248b5dd08280216e5d492d99e14493b30edb1dd8 | 168c38ad4309f60b9b78e1dff5a1323325cf994284a220dd177bc73b7ddbddd9 | 655 |
| Unknown object width enabled | 306b1cc90f73dd8fcde96a85655df6af041a06d3f9ec5bb2fe8c4b2fc24fcd8e | 5c003939174e31e793a69edd0697824f93cf9eacdfd73ff3cc798073544c3e18 | 611 |

The candidate changes are synthetic controls, not changes to the running service or a proposed extension of forecast limits. The generated fixture remained unchanged. All four statuses are as described above. Focused generated tests exercise annotations, requiredness, units/status/enum changes, unknown schema width, malformed semantics, wrong pins, duplicates and replay. No customer data, external network, actual trading, payment, public deployment, or assertion of independent model validation.
