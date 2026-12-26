"""Frozen binary64 numerical-portability contract for generated forecast validation."""
from __future__ import annotations

import platform
import sys
from decimal import ROUND_DOWN, localcontext
from fractions import Fraction
from math import nextafter
from pathlib import Path

from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research import external_forecast_validation as forecast
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.validation_change_control import bounded_json, digest, fields, pin, pinned_read, require

CONTRACT = "quantai-forecast-binary64-portability-v1"
CAPTURE = "quantai-forecast-binary64-observation-v1"
REVIEW = "quantai-forecast-binary64-review-v1"
PRODUCER = "c47b70f160281659b006078225f3bb3de676a0d0c3f1497b34e149320815662b"
FIXTURE = "2f4e3253997e649729b2e9a40439a7fbce8de4eaeac094094a06026bca0940a4"
ORACLE = "acb62e3030d788ffe022fb8f0a6941b6f1e369026de8e0c1b0e00913e030cd7a"
MAX_BYTES = 16384
LOW = float.fromhex("0x1.0c6f7a0b5ed8dp-20")
HIGH = float.fromhex("0x1.ffffde7210be9p-1")
NATIVE = {
    1: "ddf97652a7ad773a078cf8e30ff77a548c982c3f53bf950b4904b26834604ce9",
    2: "a6d208edee8b659742ce674f1348798cc49744502dc16f7bf35da724b59444a6",
    3: "08a9da6b79dd7f9ccc1f768505c0115a2daf3fe2f1430780775e9f31e536ba6c",
    4: "6bdf019b94a4d41015bff660e4a34cca9c6b77c70ec8210ee516e3f54fdddd07",
    5: "b7a8122c4f0d23be9a4f8884e018460ac48eb1149396cbbaeaae2d75c821aec7",
}
ASSERTIONS = {"actual_customer_data_used": False, "full_domain_correct_rounding_established": False,
              "runtime_identity_authenticated": False, "cross_platform_all_module_equivalence_established": False,
              "actual_independent_validation": False, "trade_authorized": False}


def _runtime():
    return {"system": platform.system(), "machine": platform.machine(), "implementation": sys.implementation.name,
            "python_version": list(sys.version_info[:3]), "float_radix": sys.float_info.radix,
            "float_mant_dig": sys.float_info.mant_dig, "float_max_exp": sys.float_info.max_exp,
            "byteorder": sys.byteorder}


def _check_runtime(runtime):
    fields(runtime, {"system", "machine", "implementation", "python_version", "float_radix", "float_mant_dig",
                     "float_max_exp", "byteorder"})
    version = runtime["python_version"]
    require(runtime["system"] in ("Windows", "Linux") and runtime["machine"] in ("AMD64", "x86_64")
            and runtime["implementation"] == "cpython" and type(version) is list and len(version) == 3
            and all(type(n) is int and 0 <= n <= 999 for n in version) and version[:2] == [3, 12]
            and type(runtime["float_radix"]) is int and runtime["float_radix"] == 2
            and type(runtime["float_mant_dig"]) is int and runtime["float_mant_dig"] == 53
            and type(runtime["float_max_exp"]) is int and runtime["float_max_exp"] == 1024
            and runtime["byteorder"] == "little", "unsupported numerical portability runtime scope")


def probabilities():
    """Predeclared finite corpus: exact dyadic grid and binary64 neighbours."""
    seeds = (LOW, 0.05, 0.1, 0.2, 0.35, 0.45, 0.5, 0.55, 0.75, 0.85, 0.9, 0.95, HIGH)
    values = {0.0, 1.0, nextafter(0.0, 1.0), nextafter(1.0, 0.0)}
    values.update(i/64 for i in range(1, 64))
    for p in seeds:
        values.update((nextafter(p, 0.0), p, nextafter(p, 1.0)))
    return tuple(sorted(values))


def _ln_interval(x: Fraction):
    require(1 <= x <= 2, "range reduction outside oracle")
    z = (x-1)/(x+1)
    power = z
    total = Fraction(0)
    for n in range(70):
        total += power/(2*n+1)
        power *= z*z
    lower = 2*total
    # Rigorous positive-tail upper bound; exact rational arithmetic only.
    return lower, lower + 2*power/(141*(1-z*z))


def _expected(p, y, ln2):
    clipped = max(LOW, min(HIGH, p))
    q = Fraction.from_float(clipped)
    x = q if y else 1-q
    exponent = 0
    while x < 1:
        x *= 2
        exponent += 1
    lo, hi = _ln_interval(x)
    a, b = exponent*ln2[0]-hi, exponent*ln2[1]-lo
    loss = float(a)
    require(loss.hex() == float(b).hex(), "oracle enclosure has no unique binary64 rounding")
    # Independently reproduce specified binary64 subtraction then multiply:
    # exact rational operations with one prescribed conversion after each.
    difference = float(Fraction.from_float(p)-y)
    brier = float(Fraction.from_float(difference)**2)
    return {"p": p.hex(), "label": y, "brier": brier.hex(), "log_loss": loss.hex(), "clipped": clipped != p}


def expected_rows():
    ln2 = _ln_interval(Fraction(2))
    return [_expected(p, y, ln2) for p in probabilities() for y in (0, 1)]


def _actual_row(p, y):
    brier, loss, clipped = forecast._loss(p, y)
    return {"p": p.hex(), "label": y, "brier": brier.hex(), "log_loss": loss.hex(), "clipped": clipped}


def _basis():
    expected = expected_rows()
    require(digest(canonical(expected)) == ORACLE, "frozen numerical oracle differs; explicit review required")
    return expected


def _native_rows(blob):
    result = []
    for block, expected in NATIVE.items():
        raw = forecast.receipt_bytes(blob, horizon_minutes=60, as_of="2024-01-17T02:00:00Z",
                                     block_length=block)
        result.append({"block_length": block, "expected_sha256": expected, "observed_sha256": digest(raw)})
    return result


def _seal(doc):
    raw = canonical({**doc, "content_sha256": digest(canonical(doc))})+b"\n"
    require(len(raw) <= MAX_BYTES, "numerical receipt limit exceeded")
    return raw


def capture(fixture: Path):
    """Run the reviewed implementation and a separate rational oracle locally."""
    pinned_read(Path(forecast.__file__), PRODUCER, 65536)
    blob = pinned_read(fixture, FIXTURE, forecast.MAX_BYTES)
    require(forecast.EPSILON == LOW and 1.0-forecast.EPSILON == HIGH, "producer clipping contract differs")
    runtime = _runtime()
    _check_runtime(runtime)
    expected = _basis()
    actual = [_actual_row(p, y) for p in probabilities() for y in (0, 1)]
    with localcontext() as context:
        context.prec = 3
        context.rounding = ROUND_DOWN
        ambient = [_actual_row(p, y) for p in probabilities() for y in (0, 1)]
        require(context.prec == 3 and context.rounding == ROUND_DOWN, "producer changed caller decimal context")
    failed = sum(a != b for a, b in zip(expected, actual, strict=True))
    context_failed = sum(a != b for a, b in zip(expected, ambient, strict=True))
    native = _native_rows(blob)
    passed = failed == context_failed == 0 and all(row["expected_sha256"] == row["observed_sha256"] for row in native)
    return _seal({"schema": CAPTURE, "contract": CONTRACT, "runtime": runtime,
                  "status": "exact_numerical_contract_passed" if passed else "exact_numerical_contract_failed",
                  "producer_source_sha256": PRODUCER, "fixture_sha256": FIXTURE, "oracle_sha256": ORACLE,
                  "observed_normal_sha256": digest(canonical(actual)),
                  "observed_low_precision_context_sha256": digest(canonical(ambient)),
                  "probability_count": len(probabilities()), "label_case_count": len(expected),
                  "oracle_mismatch_count": failed, "ambient_mismatch_count": context_failed,
                  "native_variants": native, "assertions": ASSERTIONS})


def _observation(raw, expected_pin):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES and digest(raw) == pin(expected_pin),
            "independently pinned observation required")
    doc = fields(bounded_json(raw), {"schema", "contract", "runtime", "status", "producer_source_sha256",
                                    "fixture_sha256", "oracle_sha256", "observed_normal_sha256",
                                    "observed_low_precision_context_sha256", "probability_count",
                                    "label_case_count", "oracle_mismatch_count", "ambient_mismatch_count",
                                    "native_variants", "assertions", "content_sha256"})
    content = dict(doc)
    content.pop("content_sha256")
    require(_seal(content) == raw, "observation exact canonical receipt mismatch")
    _check_runtime(doc["runtime"])
    require(doc["schema"] == CAPTURE and doc["contract"] == CONTRACT
            and doc["producer_source_sha256"] == PRODUCER and doc["fixture_sha256"] == FIXTURE
            and doc["oracle_sha256"] == ORACLE and doc["observed_normal_sha256"] == ORACLE
            and doc["observed_low_precision_context_sha256"] == ORACLE, "frozen numerical commitments differ")
    require(doc["status"] == "exact_numerical_contract_passed"
            and type(doc["probability_count"]) is int and doc["probability_count"] == len(probabilities())
            and type(doc["label_case_count"]) is int and doc["label_case_count"] == 2*len(probabilities())
            and type(doc["oracle_mismatch_count"]) is int and doc["oracle_mismatch_count"] == 0
            and type(doc["ambient_mismatch_count"]) is int and doc["ambient_mismatch_count"] == 0,
            "observation has unsupported or failed numerical cases")
    variants = doc["native_variants"]
    require(type(variants) is list and len(variants) == len(NATIVE), "native variant scope differs")
    for row, (block, expected) in zip(variants, NATIVE.items(), strict=True):
        fields(row, {"block_length", "expected_sha256", "observed_sha256"})
        require(type(row["block_length"]) is int and row["block_length"] == block
                and row["expected_sha256"] == expected and row["observed_sha256"] == expected,
                "frozen native receipt commitments differ")
    require(type(doc["assertions"]) is dict and set(doc["assertions"]) == set(ASSERTIONS)
            and all(v is False for v in doc["assertions"].values()), "observation overstates evidence")
    return doc


def compare(left: bytes, left_pin: str, right: bytes, right_pin: str):
    """Compare verified exact generated commitments, not asserted machine identity."""
    _basis()
    a, b = _observation(left, left_pin), _observation(right, right_pin)
    require({a["runtime"]["system"], b["runtime"]["system"]} == {"Windows", "Linux"},
            "distinct declared Windows and Linux observations required")
    by_system = {v["runtime"]["system"]: (v["runtime"], sha) for v, sha in ((a, left_pin), (b, right_pin))}
    return _seal({"schema": REVIEW, "contract": CONTRACT, "status": "exact_declared_cross_platform_match",
                  "observations": [{"runtime": by_system[system][0], "sha256": by_system[system][1]}
                                   for system in ("Windows", "Linux")],
                  "producer_source_sha256": PRODUCER, "fixture_sha256": FIXTURE,
                  "oracle_sha256": ORACLE, "label_case_count": a["label_case_count"],
                  "ambient_case_count": a["label_case_count"], "native_variant_count": len(NATIVE),
                  "native_exact_sha256": {str(k): v for k, v in NATIVE.items()}, "assertions": ASSERTIONS})


def compare_paths(left, left_pin, right, right_pin):
    return compare(pinned_read(left, left_pin, MAX_BYTES), left_pin,
                   pinned_read(right, right_pin, MAX_BYTES), right_pin)


def persist(path, raw):
    write_receipt(_checked_local_path(path, exists=False), raw)
