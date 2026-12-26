# Strict binary64 forecast numerical portability contract (M2513–2520)

After correcting the hosted Linux one-ULP log-loss difference (see forecast_log_loss_portability.md), this is a separate numerical portability harness. It checks a larger frozen, mathematically specified binary64 corpus and all five historical native fixture receipt pins, rather than simply rerunning generic generated SDK acceptance or applying a floating-point tolerance. No existing fixture, historical receipt or expected native digest is changed.

## Eight acceptance gates

| Milestone | Capability |
|---|---|
| M2513 | Explicit versioned contract for exact corrected forecast producer SHA c47b70f160281659b006078225f3bb3de676a0d0c3f1497b34e149320815662b and generated fixture SHA 2f4e3253997e649729b2e9a40439a7fbce8de4eaeac094094a06026bca0940a4. Stale source or wrong fixture refuses before arithmetic. |
| M2514 | Frozen finite corpus of 104 unique binary64 probabilities: dyadic grid, decimal anchors, neighbours and extremes including both clip boundaries, each evaluated with labels 0 and 1. Ordered 208-case oracle commitment, no runtime auto-refresh. |
| M2515 | Separate exact rational log enclosure with range reduction, atanh series and rigorous positive-tail bound; binary64 conversion of both bounds must agree. Independent rational reproduction of prescribed Brier subtraction/multiply and clip flag. |
| M2516 | Exact per-case comparison of normal and deliberately low-precision/ROUND_DOWN ambient Decimal contexts, including the historical 0.45/label 0 failure and probability endpoints; zero tolerance. |
| M2517 | Actual generated native forecast receipt replay over fixed block lengths 1–5, horizon 60 and cutoff 2024-01-17T02:00:00Z, checked against unchanged historical exact expected digests. |
| M2518 | Each supported runtime independently captures its measured binary64 metadata and aggregate exact commitments, canonical hashed observation, no actual customer data, no path/hostname/raw user values. |
| M2519 | Strict independent pinned Windows/Linux observation comparison, canonical ordering, reject resealed mismatches, same declared runtime class, unsupported metadata, overclaims, unknown fields, wrong pin or nonzero oracle mismatch. Deterministic local no-overwrite output and exact review replay. |
| M2520 | Actual two Windows and two Linux CLI captures and two exact comparison runs using already-installed Python or existing local Linux image, independent CLI pinned review verification and 22 focused hostile tests. |

## Oracle definition and scope

The probability corpus comprises i/64 for i = 1..63, explicit zero/one, their adjacent representable interior values, and thirteen decimal anchors (including both clip boundaries) with immediate neighbours; duplicates removed and sorted by float. The exact generation and expected digest are fixed in source. The target loss uses the exact rational representation of the already clipped binary64 probability. For x in (0,1], scale by powers of 2 into [1,2], keeping the integer exponent. With z=(x-1)/(x+1), ln(x)=2 sum_{n=0}^infinity z^(2n+1)/(2n+1). The 70-term lower bound has nonnegative omitted tail bounded by 2 z^141 / [141(1-z^2)]; the analogous exact ln(2) interval handles the scaling exponent. If the exact rational lower/upper loss bounds round to the same binary64, the enclosed mathematical result must round to that same value. The Brier oracle independently rounds the exact rational subtraction once and exact square once, matching the declared operation sequence. The clip flag has separately specified exact binary64 bounds. No use of the producer's Decimal ln implementation inside the reference.

A reference conclusion is confined to these 208 predeclared cases and the five fixture variants. A frozen commitment differing on a future runtime or source edit is an explicit review failure, not permission to refresh. No claim of full-domain correct rounding, hardware/compiler-wide equivalence, authenticity of asserted runtime observations, independent empirical model validation, trading readiness, commercial rights or all-module portability. Runtime scope restricts CPython 3.12 on Windows AMD64 or Linux x86_64 with little-endian IEEE-style 53-bit binary64 parameters; other runtime metadata is withheld rather than assumed supported. A caller could forge a platform label and re-seal commitments, so the comparator is not remote attestation; actual distinct runs remain necessary. Exact source file bytes are pinned, not normalized line endings.

## Local CLI

Run this command in each compatible independently controlled runtime using the repository's corrected source and exact existing generated fixture. It performs local math only.

```powershell
python scripts/review_forecast_numerical_portability.py capture --fixture tests/fixtures/external_forecasts_synthetic.txt --write-observation <fresh-local-observation.json>
python scripts/review_forecast_numerical_portability.py compare --left <windows-observation.json> --left-sha256 <independent-windows-sha> --right <linux-observation.json> --right-sha256 <independent-linux-sha> --write-review <fresh-local-review.json>
```

For exact verification repeat compare with --verify-review and --review-sha256 replacing --write-review. Capture exit 3 is a produced but failed numerical contract, exit 2 is invalid input/runtime or review refusal; exit 0 is a successful scoped result only. The program does not install packages, create containers, contact networks, or alter historical evidence. The local Linux witness below used an already available Python image explicitly invoked independently with no pull/no network, read-only source and stage-code mounts, bounded CPU/RAM and a separate output directory; existing Docker services were not changed.

## Actual independent observations

Two actual Windows CPython 3.12.10/AMD64 CLI captures and two actual Linux CPython 3.12.16/x86_64 disposable-image CLI captures each checked 208 normal and 208 low-context cases, all exact oracle bits including Brier and clipping, zero mismatch. Each of five native fixture hashes remained identical to the historical exact expected pin. The independently repeated captures per runtime and reversed-order comparisons were byte-identical:

| Evidence | SHA-256 | Bytes |
|---|---|---:|
| Ordered independent oracle commitment | acb62e3030d788ffe022fb8f0a6941b6f1e369026de8e0c1b0e00913e030cd7a | ordered corpus digest |
| Windows capture | 664397bc9046aa641a4d541ffab7247d2caed13a3601d8dd07b7aebaeb9870bb | 2197 |
| Linux capture | 7af04a573026ae1ba7e2f76c6e5ed96096958e55ce2113531829765a9a3b5566 | 2196 |
| Exact comparison | f0ae299a9fc54f495d60c4036d2d14ebf4e68c3ac3dbd995021166c8dcd813b9 | 1737 |

The separately pinned CLI review verification returned true. 22 focused tests cover actual current runtime capture, exact oracle/receipt commitments, simulated metadata-only counterpart for unit comparison (not evidence of foreign execution), resealed numeric/pin/scope/metadata tampering, ULP mutation detected by both oracle capture and comparison, wrong fixture refusal before oracle, exact review order and no overwrite. The actual independent Linux/Windows witness above is separate from the simulated unit counterpart. No new packages, downloads, paid services, public deployment or actual financial execution.
