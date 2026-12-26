"""Independent generated local replays and explicitly artificial perturbations."""
import json
import math
from pathlib import Path

import pytest

from quantai import local_validation_sdk as sdk
from quantai.paper.model import canonical
from quantai.research import runtime_equivalence as eq
from quantai.research.external_strategy_validation import receipt_bytes as strategy_receipt
from quantai.research.validation_change_control import FAMILIES, digest

FIX = Path(__file__).parent / "fixtures"


def generated(family):
    # SDK fixture helper calls the actual independent native receipt producer.
    from runpy import run_path
    helper = run_path(str(Path(__file__).parent / "test_local_validation_sdk.py"))["generated"]
    req, raw, result, verify = helper("fill" if family == "ledger" else family)
    return raw, verify(req, sdk.PinnedBytes(raw, digest(raw))).receipt


def policy(family, absolute="0.000000000001", relative="0.000000000001"):
    return canonical({
        "schema": eq.POLICY, "family": family, "norm": eq.NORM,
        "tolerances": {name: {"absolute": absolute, "relative": relative} for name in eq.PATHS[family]},
    }) + b"\n"


def compare(family, a, b, p=None):
    p = p if p is not None else policy(family)
    return eq.compare(family, a, digest(a), b, digest(b), p, digest(p))


def perturb(family, raw, mutate):
    """Generate a new artificial test envelope; never modifies the native fixture."""
    doc = json.loads(raw)
    checksum = FAMILIES[family][2]
    del doc[checksum]
    mutate(doc)
    return canonical({**doc, checksum: digest(canonical(doc))}) + b"\n"


@pytest.mark.parametrize("family", eq.PATHS)
def test_actual_native_two_replays_exact(family):
    a, b = generated(family)
    result = compare(family, a, b)
    assert result["decision"] == "exact_receipt_bytes_identical"
    assert not any(result["assertions"].values())
    assert all(v["outside"] == 0 for v in result["float_group_counts"].values())


def test_small_generated_float_drift():
    a, _ = generated("strategy")
    b = perturb("strategy", a, lambda d: d["strategy"].update(total_return=math.nextafter(d["strategy"]["total_return"], math.inf)))
    result = compare("strategy", a, b)
    assert result["decision"] == "within_predeclared_float_tolerance_only"
    assert result["float_group_counts"]["return_metrics"]["within"] == 1
    reverse = compare("strategy", b, a)
    assert reverse["decision"] == result["decision"]
    assert reverse["float_group_counts"] == result["float_group_counts"]


def test_difference_outside_tolerance():
    a, _ = generated("strategy")
    b = perturb("strategy", a, lambda d: d["strategy"].update(total_return=d["strategy"]["total_return"]+0.000001))
    result = compare("strategy", a, b)
    assert result["decision"] == "not_equivalent_outside_tolerance"


def test_zero_tolerance_requires_exact_float_representation():
    a, _ = generated("strategy")
    b = perturb("strategy", a, lambda d: d["strategy"].update(total_return=math.nextafter(d["strategy"]["total_return"], math.inf)))
    assert compare("strategy", a, b, policy("strategy", "0", "0"))["decision"] == "not_equivalent_outside_tolerance"


def test_forecast_small_metric_drift():
    a, _ = generated("forecast")
    b = perturb("forecast", a, lambda d: d["model"].update(brier=math.nextafter(d["model"]["brier"], math.inf)))
    result = compare("forecast", a, b)
    assert result["decision"] == "within_predeclared_float_tolerance_only"
    assert result["float_group_counts"]["score_metrics"]["within"] == 1


def test_compatible_cost_scenarios_float_whitelist():
    source = b"date,strategy_return,benchmark_return,turnover\n2026-01-02,0.01,0.005,0.2\n2026-01-03,-0.02,-0.01,0.3\n"
    a = strategy_receipt(source, basis="gross", clock="calendar_daily")
    b = perturb("strategy", a, lambda d: d["cost_sensitivity"]["scenarios"][2]["strategy"].update(
        total_return=math.nextafter(d["cost_sensitivity"]["scenarios"][2]["strategy"]["total_return"], math.inf)))
    result = compare("strategy", a, b)
    assert result["decision"] == "within_predeclared_float_tolerance_only"
    assert result["float_group_counts"]["cost_metrics"]["within"] == 1


def test_different_input_not_compared():
    a, _ = generated("strategy")
    b = perturb("strategy", a, lambda d: d["input"].update(sha256="0"*64))
    result = compare("strategy", a, b)
    assert result["decision"] == "unknown_incompatible_receipts"
    assert result["float_group_counts"] is None
    assert result["exact_difference_categories"]["input_identity_changed"] == 1


def test_changed_declarations_not_compared():
    source = (FIX / "import_preflight_strategy_synthetic.txt").read_bytes()
    a = strategy_receipt(source, basis="net", clock="calendar_daily")
    b = strategy_receipt(source, basis="gross", clock="calendar_daily")
    result = compare("strategy", a, b)
    assert result["decision"] == "unknown_incompatible_receipts"
    assert result["float_group_counts"] is None


def test_changed_support_with_same_declared_input_not_compared():
    source = (FIX / "import_preflight_strategy_synthetic.txt").read_bytes()
    a = strategy_receipt(source, basis="net", clock="calendar_daily")
    altered = b"\n".join(source.splitlines()[:-1])+b"\n"
    second = strategy_receipt(altered, basis="net", clock="calendar_daily")
    b = perturb("strategy", second, lambda d: d.update(input=json.loads(a)["input"]))
    result = compare("strategy", a, b)
    assert result["decision"] == "unknown_incompatible_receipts"
    assert result["exact_difference_categories"]["reported_support_changed"] > 0
    assert result["float_group_counts"] is None


def test_null_support_change_not_tolerated():
    a, _ = generated("strategy")
    b = perturb("strategy", a, lambda d: d["strategy"].update(sharpe_zero_rf=None))
    result = compare("strategy", a, b)
    assert result["decision"] == "unknown_incompatible_receipts"
    assert result["float_group_counts"] is None


def test_number_type_change_not_tolerated():
    a, _ = generated("strategy")
    b = perturb("strategy", a, lambda d: d["strategy"].update(total_return=1))
    result = compare("strategy", a, b)
    assert result["decision"] == "unknown_incompatible_receipts"


def test_exact_zero_transition_not_tolerated():
    source = b"date,strategy_return,benchmark_return\n2026-01-02,0.01,0.01\n2026-01-03,-0.01,-0.01\n"
    a = strategy_receipt(source, basis="net", clock="calendar_daily")
    b = perturb("strategy", a, lambda d: d["strategy"].update(annual_mean_return=1e-15))
    assert compare("strategy", a, b)["decision"] == "not_equivalent_outside_tolerance"


def test_sign_crossing_not_tolerated():
    # Explicitly artificial same-input frames, to exercise comparison rule.
    native, _ = generated("strategy")
    a = perturb("strategy", native, lambda d: d["strategy"].update(annual_mean_return=1e-15))
    b = perturb("strategy", native, lambda d: d["strategy"].update(annual_mean_return=-1e-15))
    assert compare("strategy", a, b)["decision"] == "not_equivalent_outside_tolerance"


@pytest.mark.parametrize("family,key", [("portfolio", "nav_base_minor"), ("ledger", "opening")])
def test_exact_rational_not_rounded(family, key):
    a, _ = generated(family)
    def mutate(d):
        row = d["complete_portfolio"] if family == "portfolio" else d["cash"]
        value = row[key]
        if type(value) is dict:
            value["numerator"] = str(int(value["numerator"]) + 1)
        else:
            row[key] = "100000000000000000000000001/100000000000000000000000"
    b = perturb(family, a, mutate)
    result = compare(family, a, b)
    assert result["decision"] == "not_equivalent_exact_fields"
    assert result["exact_difference_categories"]["exact_financial_or_rational_fields_changed"] > 0
    assert result["float_group_counts"] == {}


@pytest.mark.parametrize("absolute,relative", [("0.00001", "0"), ("-0.1", "0"), ("1e-12", "0"),
                                             ("0", "0.0000000000000000001"), (1e-12, "0")])
def test_policy_tolerance_bound(absolute, relative):
    a, _ = generated("strategy")
    with pytest.raises(ValueError):
        compare("strategy", a, a, policy("strategy", absolute, relative))


def test_policy_forbidden_exact_group():
    p = json.loads(policy("portfolio"))
    p["tolerances"]["nav"] = {"absolute": "0", "relative": "0"}
    raw = canonical(p)
    a, _ = generated("portfolio")
    with pytest.raises(ValueError):
        compare("portfolio", a, a, raw)


def test_receipt_pin_and_checksum_not_bypassed():
    a, _ = generated("strategy")
    p = policy("strategy")
    with pytest.raises(ValueError):
        eq.compare("strategy", a, "0"*64, a, digest(a), p, digest(p))
    with pytest.raises(ValueError):
        eq.compare("strategy", a, digest(a), a, digest(a), p, "0"*64)
    b = json.loads(a)
    b["strategy"]["total_return"] += 1e-14
    raw = canonical(b)+b"\n"
    with pytest.raises(ValueError):
        compare("strategy", a, raw)


def test_nonfinite_and_wrong_family_rejected():
    a, _ = generated("strategy")
    nonfinite = a.replace(b'"total_return":', b'"total_return":NaN,"unused":', 1)
    with pytest.raises(ValueError):
        compare("strategy", a, nonfinite)
    b, _ = generated("forecast")
    with pytest.raises(ValueError):
        compare("strategy", a, b)


def test_redacted_and_repeat_and_no_overwrite(tmp_path):
    a, b = generated("strategy")
    paths = [tmp_path / name for name in ("left.json", "right.json", "policy.json")]
    p = policy("strategy")
    for path, raw in zip(paths, (a, b, p), strict=True):
        path.write_bytes(raw)
    arguments = ("strategy", paths[0], digest(a), paths[1], digest(b), paths[2], digest(p))
    first = eq.review_bytes(*arguments)
    assert first == eq.review_bytes(*arguments)
    for forbidden in (b"annual_mean_return", b"total_return", b"2026-01-02", b"left.json", b"input_sha256"):
        assert forbidden not in first
    body = json.loads(first)
    assert digest(canonical({k: v for k, v in body.items() if k != "content_sha256"})) == body["content_sha256"]
    out = tmp_path / "review.json"
    eq.persist(out, first)
    with pytest.raises(FileExistsError):
        eq.persist(out, b"replacement")
    assert out.read_bytes() == first
    assert paths[0].read_bytes() == a and paths[1].read_bytes() == b


def test_forecast_observed_frequency_is_exact_even_if_small_drift():
    a, _ = generated("forecast")
    def mutate(doc):
        row = next(v for v in doc["baseline"]["calibration_bins"] if v["count"] and 0 < v["observed_frequency"] < 1)
        row["observed_frequency"] = math.nextafter(row["observed_frequency"], math.inf)
    b = perturb("forecast", a, mutate)
    result = compare("forecast", a, b)
    assert result["decision"] == "unknown_incompatible_receipts"
    assert result["float_group_counts"] is None


def test_forecast_interval_endpoints_individually_compared():
    a, _ = generated("forecast")
    def mutate(doc):
        intervals = doc["uncertainty"]["brier_gap_interval"]
        intervals[0] = math.nextafter(intervals[0], -math.inf)
    b = perturb("forecast", a, mutate)
    result = compare("forecast", a, b)
    assert result["decision"] == "within_predeclared_float_tolerance_only"
    assert result["float_group_counts"]["interval_endpoints"]["within"] == 1


def test_exact_forecast_support_ratio_not_tolerated():
    a, _ = generated("forecast")
    def mutate(doc):
        row = doc["coverage"]["all_issued_support"]
        row["joint_coverage"] = math.nextafter(row["joint_coverage"], -math.inf)
    b = perturb("forecast", a, mutate)
    result = compare("forecast", a, b)
    assert result["decision"] == "unknown_incompatible_receipts"
    assert result["float_group_counts"] is None
