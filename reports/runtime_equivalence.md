# Local SDK runtime evidence equivalence (M1945–1952)

This bounded tool compares two independently pinned existing native aggregate receipts under a separately pinned caller policy. It is built for a quant team investigating reproducibility differences after running the local SDK on compatible environments; it is not an alternative validator or a method to adjust one receipt until it agrees with another. Inputs are never edited, resealed, normalized to a rounded replacement, or exported as modified evidence. The review receipt is a separate deterministic categorical result.

No actual cross-operating-system run is claimed. The delivered proof independently recomputes native generated receipts twice on this local Windows environment and uses explicitly artificial copied test envelopes to exercise next-representable-float differences and hostile inputs. An artificially perturbed test envelope is not an independent runtime result.

## Compatibility before floating comparison

Explicit family (strategy, forecast, portfolio, ledger), independent SHA-256 for each receipt and independent policy SHA-256 are mandatory. Both original native canonical envelopes and their inner digest are independently checked using the existing native aggregate evidence verifier. Strategy and forecast enforce reviewed envelope and selected summary identities; portfolio and ledger checks are more limited: exact schema envelope and selected status consistency. No original source, model, row-level support or actual source processing is recomputed. Equal input digest and reported support are receipt declarations, not proof of true source identity or event-time availability.

The full receipt body is compared recursively excluding the separately checked inner checksum. Exact shapes, types, input digest and byte count, declarations, coverage, clocks, configuration, status, null/withheld state, counts, bin bounds, observed-frequency/coverage ratios, thresholds and rationale/provenance/limitations must agree. A difference in any required support/configuration field or exact type/shape yields `unknown_incompatible_receipts` before numeric comparison; numerical group counts are withheld. This prevents a comparison of different input, different supported rows, different evaluation clock or a numeric metric where one side withheld it.

Portfolio and ledger values are exact rational/integer/string/object fields, not tolerant floats. Exact textual rational representation remains part of the contract. Numeric differences on compatible exact fields yield `not_equivalent_exact_fields`, never an averaged or rounded reconciliation.

## Explicit bounded float policy

Example file for a strategy comparison:

```json
{
  "schema": "quantai-runtime-equivalence-policy-v1",
  "family": "strategy",
  "norm": "symmetric_absolute_plus_relative_max",
  "tolerances": {
    "return_metrics": {"absolute": "0.000000000001", "relative": "0.000000000001"},
    "cost_metrics": {"absolute": "0.000000000001", "relative": "0.000000000001"}
  }
}
```

For forecast, exact required groups are score_metrics, calibration_mean_probability, interval_endpoints. For portfolio and ledger, tolerances is exactly an empty object. Policy decimals must be strings (zero or ordinary nonnegative decimal with at most 18 places), bounded by 0.0000001 each. No arbitrary new groups, implicit default, unbounded tolerance or scientific-text coercion. Choose and record the policy pin before inspecting results. The tool verifies supplied policy identity, not the chronological pre-registration of a choice.

Whitelist only native binary64 metric paths: strategy total return/annual return/volatility/Sharpe/drawdown, paired difference/tracking error/information ratio, and corresponding supported cost-scenario metrics. Forecast Brier/clipped log loss/ECE, paired gaps and skill, calibration mean prediction, and bootstrap interval endpoints. Both observed values must be finite JSON float type; integer types, strings/rational values, booleans, nulls, fixed configuration values and support ratios are never admitted to float tolerance. Sign and exact-zero transitions, including differing signed zero representations, always fail even inside numeric tolerance.

For each compatible eligible same-sign nonzero pair, the exact acceptance inequality is

```text
abs(a - b) <= absolute_tolerance + relative_tolerance * max(abs(a), abs(b))
```

The binary64 values are converted to exact rational numbers and tolerance decimal strings to exact rationals before subtraction, multiplication and comparison. There is no rounded comparison, pooled error norm, average that conceals a failing metric or caller-visible private values. Bound applies per metric. Any one outside tolerance fails the comparison. A byte-identical independent pair reports exact_receipt_bytes_identical. If all changed eligible metrics pass and every exact field agrees, status is within_predeclared_float_tolerance_only, **not** exact evidence identity. Different exact fields and outside tolerance are distinct failures. Unknown incompatible is distinct from failure. Invalid native frame or pin is refused.

## Local CLI

```text
python scripts/review_runtime_equivalence.py --family strategy --left local/left.json --left-sha256 <left-pin> --right local/right.json --right-sha256 <right-pin> --policy local/policy.json --policy-sha256 <policy-pin> --write-review local/runtime-review.json
```

Use --verify-review local/runtime-review.json --expected-review-sha256 <separate-review-pin> instead of --write-review to independently reproduce exact review bytes. Default only writes to stdout; no overwrite on explicit write. Inputs are bounded local regular files; no symbolic, reparse, UNC or traversal path. Receipt lists only fixed categories/counts, family and receipt/policy digest commitments, no amounts, probabilities, returns, dates, original source digest, paths or per-field private financial values. Digest commitments can identify collections; share deliberately. This comparison is not a regulator audit, model quality certification, source authenticity proof, validation approval, valuation advice or investment decision.

## Verified generated evidence

30 focused generated tests, Ruff clean. Actual independent native strategy, forecast, portfolio and ledger SDK replays all exactly matched on this Windows environment. Artificial perturbations separately exercise one-nextafter metric within the preset tolerance, outside tolerance, exact type/null/zero/sign changes, exact rational changes, source/configuration/support mismatch, forbidden policy groups, invalid digest, nonfinite and wrong family. Forecast observed-frequency and coverage ratio tiny changes are incompatible (exact), while a compatible interval endpoint tiny change is tolerated. No Linux/macOS execution is claimed.

The four generated CLI comparison cases used the separately pinned strategy policy `27ca92e10ab06f13d542729515a053e0fbb3938f20c3e1b1c587f55c85c9d49b`. Each review was written twice to new files and the second independently pinned verifier confirmed exact bytes:

- Native identical replays: 1549 bytes, SHA-256 `dddc17a65345155695c3ab29acb24feefb16a6e9e18852091a3386486524fafc`.
- Artificial next-float within tolerance: 1559 bytes, `a7106592e8573b284bbe4d41cb44c0df260c5221a9022f3dc4b1c67d6974665b`.
- Artificial outside tolerance: 1552 bytes, `1063625b82657024d14eb0d72a58ec93efc1cbd5f09705528d460d80dd01b1e7`.
- Artificial mismatched declared input digest (metrics withheld): 1475 bytes, `27bc16d9a0d2334da9e31803b2eafa33b6227eb3738e89e4a6ee41d0128bb519`.

## Eight acceptance milestones

1. Explicit family, independently pinned native canonical envelopes and separately pinned tolerance policy: preserves source evidence identity.
2. Exact input/declaration/coverage/configuration compatibility before metric comparison: controls reproducibility comparisons.
3. Field whitelist for finite floating metrics only: distinguishes numeric rounding from exact support and rational fields.
4. Symmetric bounded exact rational policy arithmetic with sign/zero rejection: no rounding-away failure.
5. Separate exact, tolerance, exact-field failure, outside-tolerance failure and unknown-incompatible outcomes: audit-friendly semantics.
6. Privacy-conscious fixed categories/group counts without original financial values or source digests: portable internal review.
7. Immutable originals, no-overwrite independent review and exact verifier: defensible local evidence handling.
8. Actual generated independent SDK replays, synthetic perturbation/hostile controls, four twice-reproduced CLI reviews, 30/30 tests: useful same-environment evidence without invented cross-runtime claims.
