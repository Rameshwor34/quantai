"""Generated-only guarded execution and existing job artifact parity."""
import json

import pytest
from test_sdk_local_jobs import make_case

from quantai import sdk_guarded_generated_run as g
from quantai import sdk_local_jobs as jobs
from quantai import sdk_resource_budget as budget
from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest


def selection(root, indices=(0, 2, 3, 4, 8, 11)):
    manifest, _ = make_case(root)
    doc = json.loads(manifest.read_bytes())
    doc["jobs"] = [doc["jobs"][i] for i in indices]
    raw = canonical(doc)+b"\n"
    manifest.write_bytes(raw)
    return manifest, digest(raw)


def reviewed(case, **overrides):
    policy = canonical({"schema": budget.POLICY, "manifest_sha256": case[1], **budget.LIMITS, **overrides})
    ppin = digest(policy)
    receipt = budget.compose(*case, policy, ppin)
    return (*case, policy, ppin, receipt, digest(receipt))


@pytest.fixture
def case(tmp_path):
    return selection(tmp_path/"sources")


def tripwire(monkeypatch):
    def forbidden(*a, **kw):
        pytest.fail("native scoring must not run")
    monkeypatch.setattr(jobs, "_sdk_request", forbidden)


def test_dry_review_no_dispatch(case, monkeypatch):
    tripwire(monkeypatch)
    data = reviewed(case)
    raw = g.guarded(*data)
    assert raw == g.guarded(*data)
    r = json.loads(raw)
    assert r["status"] == "review_ready_execution_not_requested"
    assert r["native_job_run"] is None and not r["explicit_generated_execution_requested"]
    assert not any(r["assertions"].values())


def test_exact_native_parity_and_repeat(case, tmp_path):
    data = reviewed(case)
    a, b = tmp_path/"native-a", tmp_path/"native-b"
    raw = g.guarded(*data, execute=True, output=a)
    assert raw == g.guarded(*data, execute=True, output=b)
    r = json.loads(raw)
    files, completion = jobs.compose(*case)
    assert (a/jobs.COMPLETE).read_bytes() == completion
    assert {(f.name, f.read_bytes()) for f in a.iterdir()} == {(f.name,f.read_bytes()) for f in b.iterdir()}
    assert {p.name for p in a.iterdir()} == set(files)|{jobs.COMPLETE}
    assert r["native_job_run"]["job_run_sha256"] == digest(completion)
    assert r["native_job_run"]["native_dispatch_attempt_count"] == 5
    assert r["native_job_run"]["actual_logical_output_bytes"] == sum(p.stat().st_size for p in a.iterdir())
    assert r["native_job_run"]["actual_logical_output_bytes"] <= r["logical_output_reservation_bytes"]
    assert jobs.verify(*case, a, digest(completion))["exact_local_recomputation"]
    assert not any(r["assertions"].values())


@pytest.mark.parametrize("override", [{"max_total_referenced_input_bytes": 1}, {"max_total_primary_records": 1},
                                      {"max_output_reservation_bytes": 1}])
def test_withheld_budget_no_dispatch(case, tmp_path, monkeypatch, override):
    tripwire(monkeypatch)
    data = reviewed(case, **override)
    out = tmp_path/"must-not-exist"
    with pytest.raises(ValueError):
        g.guarded(*data, execute=True, output=out)
    assert not out.exists()


def test_changed_manifest_refused(case, tmp_path, monkeypatch):
    tripwire(monkeypatch)
    data = reviewed(case)
    case[0].write_bytes(case[0].read_bytes()+b" ")
    out = tmp_path/"must-not-exist"
    with pytest.raises(ValueError):
        g.guarded(*data, execute=True, output=out)
    assert not out.exists()


def test_changed_source_same_size_refused(case, tmp_path, monkeypatch):
    tripwire(monkeypatch)
    data = reviewed(case)
    source = case[0].parent/"strategy-data.txt"
    raw = source.read_bytes()
    source.write_bytes(bytes([raw[0]^1])+raw[1:])
    out = tmp_path/"must-not-exist"
    with pytest.raises(ValueError):
        g.guarded(*data, execute=True, output=out)
    assert not out.exists()


def test_nonapproved_generated_variant_refused_before_payload(case, tmp_path, monkeypatch):
    other = selection(tmp_path/"variant", (1,))
    data = reviewed(other)
    tripwire(monkeypatch)
    def forbidden(*a, **kw):
        pytest.fail("arbitrary source payload review must not occur")
    monkeypatch.setattr(budget, "compose", forbidden)
    with pytest.raises(ValueError):
        g.guarded(*data)


def test_independent_admission_pin_and_reseal(case, monkeypatch):
    tripwire(monkeypatch)
    data = reviewed(case)
    with pytest.raises(ValueError):
        g.guarded(*data[:-1], "0"*64)
    doc = json.loads(data[-2])
    doc["total_primary_records"] += 1
    doc.pop("content_sha256")
    altered = canonical({**doc, "content_sha256": digest(canonical(doc))})+b"\n"
    with pytest.raises(ValueError):
        g.guarded(*data[:-2], altered, digest(altered))


def test_capture_change_refused_before_all_native_dispatch(case, tmp_path, monkeypatch):
    tripwire(monkeypatch)
    data = reviewed(case)
    real = g._capture
    def change(*args):
        path = case[0].parent/"strategy-data.txt"
        path.write_bytes(path.read_bytes()+b"x")
        return real(*args)
    monkeypatch.setattr(g, "_capture", change)
    with pytest.raises(ValueError):
        g.guarded(*data, execute=True, output=tmp_path/"must-not-exist")


def test_immutable_capture_no_original_reads_during_dispatch(case, tmp_path, monkeypatch):
    data = reviewed(case)
    native = jobs.compose(*case)
    real = jobs._compose_schedule
    def changed(parent, schedule, expected, **kwargs):
        assert type(kwargs["captured"]) is tuple
        path = case[0].parent/"strategy-data.txt"
        path.write_bytes(b"changed after capture")
        return real(parent, schedule, expected, **kwargs)
    monkeypatch.setattr(jobs, "_compose_schedule", changed)
    out = tmp_path/"captured-only"
    result = json.loads(g.guarded(*data, execute=True, output=out))
    assert result["native_job_run"]["job_run_sha256"] == digest(native[1])


def test_no_overwrite_and_explicit_execute(case, tmp_path, monkeypatch):
    tripwire(monkeypatch)
    data = reviewed(case)
    with pytest.raises(ValueError):
        g.guarded(*data, output=tmp_path/"not-executed")
    with pytest.raises(ValueError):
        g.guarded(*data, execute=True)
    out = tmp_path/"existing"
    out.mkdir()
    with pytest.raises(FileExistsError):
        g.guarded(*data, execute=True, output=out)


def test_actual_logical_cap_before_publish(case, tmp_path, monkeypatch):
    data = reviewed(case)
    def too_big(*a, **kw):
        return {"oversized.json": b"x"*(jobs.MAX_OUTPUT+1)}, b"{}"
    monkeypatch.setattr(jobs, "_compose_schedule", too_big)
    out = tmp_path/"must-not-exist"
    with pytest.raises(ValueError):
        g.guarded(*data, execute=True, output=out)
    assert not out.exists()


def test_receipt_no_labels_and_native_metadata(case, tmp_path):
    data = reviewed(case)
    policy, admission = tmp_path/"budget.json", tmp_path/"admission.json"
    policy.write_bytes(data[2])
    admission.write_bytes(data[4])
    raw = g.guarded_paths(*case, policy, data[3], admission, data[5])
    assert raw == g.guarded(*data)
    for forbidden in (b"PrivateStrategyName", b"strategy-data.txt", b"2024-01-17", b"nav_base_minor"):
        assert forbidden not in raw
