"""Pin two exact annex files and compare explicit scientific outputs, not bytes blindly."""
import copy
import json
from pathlib import Path

import pytest

from quantai.research.synthetic_annex import canonical, sha
from quantai.research.synthetic_replay_comparison import compare_annexes, compare_summary, discrete_design

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "reports/synthetic_witness_annex.json"
PIN = "94f13b36b86bcd81b633cdc1c909637d4cd293cca9de009bd0eb258953cdb378"


def data():
    return json.loads(REF.read_bytes())


def write_candidate(x, tmp_path):
    value = {k: v for k, v in x.items() if k != "content_sha256"}
    wire = canonical(value | {"content_sha256": sha(canonical(value))}) + b"\n"
    p = tmp_path / "candidate.json"
    p.write_bytes(wire)
    return p, sha(wire)


def test_exact_same_annex_reports_all_four_families():
    v = compare_annexes(ROOT, REF, REF, reference_sha256=PIN, candidate_sha256=PIN)
    assert v["matched"] and v["individual_file_byte_identity"]
    assert set(v["summary_comparison"]) == {"conformal", "covariance", "graph", "selective"}
    assert all(x["max_absolute_difference"] == 0 for x in v["summary_comparison"].values())
    assert v["summary_comparison"]["covariance"]["bound_only"] == 1


def test_runtime_metadata_not_claimed_identical(tmp_path):
    x = data()
    x["runtime"]["platform"] = "test-runtime"
    p, pin = write_candidate(x, tmp_path)
    v = compare_annexes(ROOT, REF, p, reference_sha256=PIN, candidate_sha256=pin)
    assert v["matched"] and not v["individual_file_byte_identity"]
    assert v["reference_runtime"] != v["candidate_runtime"]


def test_fixed_numeric_policy_and_solver_bound():
    a = data()["summary"]
    b = copy.deepcopy(a)
    b["covariance"]["max_scaled_gap"] = 0.
    b["conformal"]["stationary"]["absolute_split"]["coverage"] += 1e-13
    assert compare_summary(a, b)["conformal"]["max_absolute_difference"] > 0
    b["conformal"]["stationary"]["absolute_split"]["coverage"] += 1e-8
    with pytest.raises(ValueError, match="tolerance"):
        compare_summary(a, b)
    b = copy.deepcopy(a)
    b["covariance"]["max_scaled_gap"] = 1e-6
    with pytest.raises(ValueError, match="certificate"):
        compare_summary(a, b)


def test_discrete_counts_and_missing_summary_fields_refuse():
    a = data()["summary"]
    b = copy.deepcopy(a)
    b["graph"]["trials"] -= 1
    with pytest.raises(ValueError, match="discrete"):
        compare_summary(a, b)
    b = copy.deepcopy(a)
    b["selective"]["stationary"].pop("known_risk")
    with pytest.raises(ValueError, match="keys"):
        compare_summary(a, b)


def test_discrete_signature_detects_group_count_not_in_summary(tmp_path):
    x = data()
    w = x["witnesses"]["selective"]
    w["cells"][0]["risk_threshold_counts"]["0.5"] += 1
    assert discrete_design(x["witnesses"]) != discrete_design(data()["witnesses"])
    w.pop("receipt_sha256")
    w["receipt_sha256"] = sha(canonical(w))
    p, pin = write_candidate(x, tmp_path)
    with pytest.raises(ValueError, match="exact discrete"):
        compare_annexes(ROOT, REF, p, reference_sha256=PIN, candidate_sha256=pin)


def test_candidate_independent_pin_required(tmp_path):
    p, _ = write_candidate(data(), tmp_path)
    with pytest.raises(ValueError, match="independent hash"):
        compare_annexes(ROOT, REF, p, reference_sha256=PIN, candidate_sha256="0" * 64)
