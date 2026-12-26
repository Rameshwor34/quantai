"""Generated bounded SDK resource admission without native scoring."""
import json

import pytest
from test_sdk_local_jobs import make_case

from quantai import sdk_local_jobs as jobs
from quantai import sdk_resource_budget as b
from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest


def selection(root, indices=(0, 1, 2, 3, 4, 8, 11)):
    manifest, _ = make_case(root)
    doc = json.loads(manifest.read_bytes())
    doc["jobs"] = [doc["jobs"][i] for i in indices]
    raw = canonical(doc)+b"\n"
    manifest.write_bytes(raw)
    return manifest, digest(raw)


def budget(pin, **changes):
    raw = canonical({"schema": b.POLICY, "manifest_sha256": pin, **b.LIMITS, **changes})
    return raw, digest(raw)


def run(case, **changes):
    return json.loads(b.compose(*case, *budget(case[1], **changes)))


@pytest.fixture
def case(tmp_path):
    return selection(tmp_path / "source")


def test_admission_and_repeats(case, monkeypatch):
    def forbidden(*a, **kw):
        pytest.fail("native scoring/dispatch forbidden")
    monkeypatch.setattr(jobs, "_job", forbidden)
    monkeypatch.setattr(jobs, "compose", forbidden)
    for name in ("run_strategy", "run_forecast", "run_portfolio", "run_fill"):
        monkeypatch.setattr(jobs.sdk, name, forbidden)
    report = run(case)
    assert report["status"] == "budget_and_preflight_admitted_review_required"
    assert not any(report["assertions"].values())
    assert report["job_count"] == 7
    assert all(row["pins_verified"] for row in report["jobs"])
    assert report["total_referenced_input_bytes"] == sum(r["input_bytes"] for r in report["jobs"])
    assert report["total_primary_records"] == sum(r["primary_records"] for r in report["jobs"])
    assert report["maximum_output_artifact_slots"] == 15
    assert report["maximum_logical_output_reservation_bytes"] == 15*jobs.MAX_OUTPUT
    assert report["jobs"][0]["source_bytes"] == report["jobs"][6]["source_bytes"]
    assert report["jobs"][0]["primary_records"] == report["jobs"][6]["primary_records"]
    assert b.compose(*case, *budget(case[1])) == b.compose(*case, *budget(case[1]))


@pytest.mark.parametrize(("key", "value", "reason"), [
    ("max_jobs", 1, "job_count_budget_exceeded"),
    ("max_total_referenced_input_bytes", 1, "aggregate_input_byte_budget_exceeded"),
    ("max_output_artifact_slots", 1, "output_artifact_slots_budget_exceeded"),
    ("max_output_reservation_bytes", 1, "output_reservation_budget_exceeded"),
    ("max_job_input_bytes", 1, "per_job_input_byte_budget_exceeded"),
])
def test_static_budget_refuses_before_payload_reads(case, monkeypatch, key, value, reason):
    def forbidden(*a, **kw):
        pytest.fail("payload read must not occur after static budget failure")
    monkeypatch.setattr(b, "_read", forbidden)
    r = run(case, **{key: value})
    assert not r["payload_reads_admitted_by_static_budget"]
    assert r["status"] == "resource_admission_withheld"
    all_issues = r["batch_issues"] + [issue for j in r["jobs"] for issue in j["issues"]]
    assert reason in all_issues
    assert r["total_primary_records"] is None


def test_exact_limits(case):
    r = run(case)
    exact = run(case, max_jobs=r["job_count"], max_job_input_bytes=max(j["input_bytes"] for j in r["jobs"]),
                max_total_referenced_input_bytes=r["total_referenced_input_bytes"],
                max_primary_records_per_job=max(j["primary_records"] for j in r["jobs"]),
                max_total_primary_records=r["total_primary_records"],
                max_output_artifact_slots=r["maximum_output_artifact_slots"],
                max_output_reservation_bytes=r["maximum_logical_output_reservation_bytes"])
    assert exact["status"] == "budget_and_preflight_admitted_review_required"


@pytest.mark.parametrize(("key", "reason"), [
    ("max_total_primary_records", "aggregate_primary_record_budget_exceeded"),
    ("max_primary_records_per_job", "per_job_primary_record_budget_exceeded"),
])
def test_record_bound_after_preflight(case, key, reason):
    r = run(case, **{key: 1})
    assert r["payload_reads_admitted_by_static_budget"]
    assert r["total_primary_records"] > 1
    assert r["status"] == "resource_admission_withheld"
    assert reason in r["batch_issues"]+[issue for j in r["jobs"] for issue in j["issues"]]


@pytest.mark.parametrize("index", [5, 6, 7, 9, 10])
def test_bad_input_or_rights_withheld(tmp_path, index):
    case = selection(tmp_path/"negative", (0, index))
    r = run(case)
    assert r["status"] == "resource_admission_withheld"
    assert r["total_primary_records"] is None
    assert r["jobs"][1]["issues"]


@pytest.mark.parametrize("key,val", [("max_jobs", True), ("max_jobs", 0), ("max_jobs", 13),
                                      ("max_output_reservation_bytes", 1.5)])
def test_bad_policy(case, key, val):
    with pytest.raises(ValueError):
        run(case, **{key: val})


def test_independent_policy_and_manifest_pins(case):
    raw, pin = budget(case[1])
    with pytest.raises(ValueError):
        b.compose(*case, raw, "0"*64)
    with pytest.raises(ValueError):
        b.compose(case[0], "0"*64, raw, pin)
    wrong, wrongpin = budget("1"*64)
    with pytest.raises(ValueError):
        b.compose(*case, wrong, wrongpin)


def test_changed_file_after_inventory(case, monkeypatch):
    real = b._read
    first = True
    def changed(snap):
        nonlocal first
        raw = real(snap)
        if first:
            first = False
            snap[0].write_bytes(raw+b"x")
        return raw
    monkeypatch.setattr(b, "_read", changed)
    r = run(case)
    assert r["status"] == "resource_admission_withheld"
    assert r["total_primary_records"] is None
    assert "source_inventory_changed" in r["jobs"][0]["issues"]


def test_receipt_redacted_and_local_replay(case, tmp_path):
    blob = b.compose(*case, *budget(case[1]))
    for forbidden in (b"PrivateStrategyName", b"strategy-data.txt", b"gross-meta.json", b"2024-01-17"):
        assert forbidden not in blob
    raw, sha = budget(case[1])
    policy = tmp_path/"policy.json"
    policy.write_bytes(raw)
    assert b.compose_paths(*case, policy, sha) == blob
    dest = tmp_path/"review.json"
    b.persist(dest, blob)
    assert dest.read_bytes() == blob
    with pytest.raises((OSError, ValueError)):
        b.persist(dest, blob)
