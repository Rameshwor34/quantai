"""Synthetic paired dependence/metric interval controls; no actual market data."""
import hashlib
import json
from datetime import date, timedelta

import numpy as np
import pytest

from quantai.validate.paired_metric_intervals import (
    BATCH,
    DRAWS,
    SCHEMA,
    _native_point,
    _series_metrics,
    block_indices,
    review,
)


def pin(blob):
    return hashlib.sha256(blob).hexdigest()


def fixture(n=504, identical=False, constant=False):
    rng = np.random.default_rng(816)
    common = active = 0.
    a, b = [], []
    for _ in range(n):
        common = .65*common + .005*rng.normal()
        active = .75*active + .0015*rng.normal()
        base = .0002+common
        b.append(0. if constant else base)
        a.append((0. if constant else base) if identical or constant else base+.00015+active)
    dates = [(date(2025, 1, 1)+timedelta(days=i)).isoformat() for i in range(n)]
    source = "date,strategy_return,benchmark_return\n"+"\n".join(
        f"{d},{x:.10f},{y:.10f}" for d, x, y in zip(dates, a, b, strict=True))+"\n"
    plan = {"schema": SCHEMA, "scope": "generated_only",
            "return_basis": "both_reported_net_no_additional_cost", "clock": "calendar_daily",
            "expected_dates": dates,
            "calendar_basis": "independently_pinned_caller_declared_expected_dates_unverified",
            "evaluation_status": "descriptive_fixed_cohort_not_registered_holdout"}
    return source.encode(), plan


def run(source=None, plan=None, **opts):
    s, p = fixture(**opts)
    source = s if source is None else source
    plan = json.dumps(p if plan is None else plan, sort_keys=True).encode()
    return review(source, plan, expected_source_sha256=pin(source), expected_plan_sha256=pin(plan))


@pytest.fixture(scope="module")
def full():
    return run()


def test_batch_formula_matches_native_point_and_independent_path():
    x = np.array([.10, -.20, .05, -.08, .15, -.03, .02])
    result = _series_metrics(x[None, :], 252)
    point = _native_point(x, 252)
    for key, v in point.items():
        assert result[key][0] == pytest.approx(v, abs=1e-12)
    path = np.cumprod(np.r_[1., 1+x])
    assert result["cohort_max_drawdown_depth"][0] == pytest.approx(max(1-path/np.maximum.accumulate(path)))
    assert result["cohort_compound_return"][0] == pytest.approx(path[-1]-1)


def test_block_indices_do_not_wrap_and_pair_alignment_exact():
    rng = np.random.default_rng(11)
    indices = block_indices(168, 21, BATCH, rng)
    assert indices.shape == (BATCH, 168)
    assert indices.min() >= 0 and indices.max() < 168
    chunks = indices.reshape(BATCH, -1, 21)
    assert np.all(np.diff(chunks, axis=2) == 1)
    a, b = np.arange(168), np.arange(168)+1000
    assert np.all(b[indices]-a[indices] == 1000)


def test_full_fixed_dates_tail_and_dependence_scenarios(full):
    assert full["observations"] == 504 and full["first_date"] == "2025-01-01"
    assert full["last_date"] == "2026-05-19"
    assert full["nominal_tail_mass"] == pytest.approx(25.2)
    assert [s["block_length"] for s in full["block_scenarios"]] == [1, 5, 21, 63]
    for s in full["block_scenarios"]:
        assert s["status"] == "computed_scenario"
        for arm in s["intervals"].values():
            for v in arm.values():
                assert v["valid_draws"] == DRAWS
                assert v["status"] == "conditional_resampling_percentile_range"
                assert v["lower"] <= v["upper"]
    m = full["point_metrics"]
    assert m["strategy_minus_benchmark"]["annual_arithmetic_mean"] == pytest.approx(
        m["active"]["annual_arithmetic_mean_difference"], abs=1e-12)
    assert not full["registered_holdout_or_coverage_verified"]
    assert run() == full


def test_identical_paired_series_gaps_zero_not_separate_intervals():
    r = run(n=168, identical=True)
    for s in r["block_scenarios"][:3]:
        for key, value in s["intervals"]["strategy_minus_benchmark"].items():
            if "empirical_" in key:
                assert value["status"] == "withheld_thin_nominal_tail_support"
            else:
                assert value["lower"] == value["upper"] == 0.
        assert s["intervals"]["active"]["annualized_information_ratio"]["valid_draws"] == 0
    assert r["block_scenarios"][-1]["status"] == "withheld_fewer_than_eight_full_blocks"


def test_constant_sharpe_is_not_zero_or_silently_filtered():
    r = run(n=168, constant=True)
    assert r["point_metrics"]["strategy"]["annualized_zero_rf_sharpe"] is None
    for s in r["block_scenarios"][:3]:
        v = s["intervals"]["strategy"]["annualized_zero_rf_sharpe"]
        assert v["valid_draws"] == 0 and v["lower"] is None and v["upper"] is None
        assert v["status"] == "withheld_undefined_or_out_of_domain_draws"
        d = s["intervals"]["strategy"]["cohort_max_drawdown_depth"]
        assert d["lower"] == d["upper"] == 0.


@pytest.mark.parametrize("case", ["missing", "duplicate", "nonfinite", "expected_gap", "wrong_basis",
                                  "wrong_pin", "too_short", "gross"])
def test_bad_input_fails_closed(case):
    source, plan = fixture(n=168)
    if case == "missing":
        source = b"\n".join(source.splitlines()[:-1])+b"\n"
    elif case == "duplicate":
        lines = source.splitlines()
        source = b"\n".join([*lines[:2], lines[1], *lines[2:]])+b"\n"
    elif case == "nonfinite":
        lines = source.splitlines()
        lines[1] = b"2025-01-01,nan,0"
        source = b"\n".join(lines)+b"\n"
    elif case == "expected_gap":
        plan["expected_dates"].pop(10)
    elif case == "wrong_basis":
        plan["calendar_basis"] = "inferred"
    elif case == "too_short":
        source, plan = fixture(n=167)
    elif case == "gross":
        plan["return_basis"] = "gross"
    plan_blob = json.dumps(plan, sort_keys=True).encode()
    with pytest.raises(ValueError):
        review(source, plan_blob, expected_source_sha256=pin(source),
               expected_plan_sha256="a"*64 if case == "wrong_pin" else pin(plan_blob))


def test_cli_redacted_summary_private_receipt_and_pinned_replay(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    source, plan = fixture(n=168)
    plan_blob = json.dumps(plan, sort_keys=True).encode()
    source_file, plan_file = tmp_path/"source.txt", tmp_path/"plan.json"
    source_file.write_bytes(source)
    plan_file.write_bytes(plan_blob)
    script = Path(__file__).resolve().parents[1]/"scripts/audit_paired_metric_intervals.py"
    command = [sys.executable, "-I", "-B", str(script), "--source", str(source_file),
               "--plan", str(plan_file), "--expected-source-sha256", pin(source),
               "--expected-plan-sha256", pin(plan_blob)]
    default = subprocess.run(command, check=True, capture_output=True, text=True)
    summary = json.loads(default.stdout)
    assert summary["computed_scenario_count"] == 3 and summary["withheld_scenario_count"] == 1
    assert "annual_" not in default.stdout and "2025-01-01" not in default.stdout
    receipt = tmp_path/"receipt.json"
    write = subprocess.run([*command, "--write-private-receipt", str(receipt)], check=True, capture_output=True)
    assert json.loads(write.stdout)["receipt_sha256"] == summary["receipt_sha256"] == pin(receipt.read_bytes())
    assert json.loads(receipt.read_bytes()) == run(n=168)
    verify = [*command, "--verify-private-receipt", str(receipt),
              "--expected-receipt-sha256", summary["receipt_sha256"]]
    assert json.loads(subprocess.run(verify, check=True, capture_output=True).stdout)["verified"]
    assert subprocess.run([*command, "--write-private-receipt", str(receipt)], capture_output=True).returncode == 2
    receipt.write_bytes(receipt.read_bytes()+b" ")
    assert subprocess.run(verify, capture_output=True).returncode == 2
