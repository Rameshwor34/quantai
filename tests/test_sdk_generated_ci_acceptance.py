"""Fixed generated suite positive/negative contract and fail-stop controls."""
import json

import pytest
from test_sdk_local_jobs import make_case

from quantai import sdk_generated_ci_acceptance as suite
from quantai import sdk_guarded_generated_run as guard
from quantai import sdk_local_jobs as jobs
from quantai import sdk_resource_budget as budget
from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest


def make_suite(root):
    original, _ = make_case(root)
    doc = json.loads(original.read_bytes())
    def write(name, data):
        (root/name).write_bytes(data)
        return {"file": name, "sha256": digest(data)}
    def manifest(name, indices):
        local = canonical({"schema": jobs.SCHEMA, "jobs": [doc["jobs"][i] for i in indices]})+b"\n"
        return write(name, local)
    a = manifest("manifest-a.json", (0, 2, 3, 4, 8, 11))
    b = manifest("manifest-b.json", (2, 4, 8))
    def case(case_id, m, negative=None):
        override = {}
        if negative == "aggregate_input_byte_budget_exceeded":
            override["max_total_referenced_input_bytes"] = 1
        elif negative == "aggregate_primary_record_budget_exceeded":
            override["max_total_primary_records"] = 1
        raw = canonical({"schema": budget.POLICY, "manifest_sha256": m["sha256"], **budget.LIMITS, **override})
        p = write(case_id+"-budget.json", raw)
        data = budget.compose(root/m["file"], m["sha256"], raw, p["sha256"])
        admission = write(case_id+"-admission.json", data)
        if negative:
            ex = {"kind": "resource_withheld", "withhold_reason": negative}
        else:
            outputs, completion = jobs.compose(root/m["file"], m["sha256"])
            ex = {"kind":"native_exact", "job_run_sha256": digest(completion),
                  "native_dispatch_attempts": sum(j["native_dispatch_attempted"] for j in json.loads(completion)["jobs"]),
                  "output_files": len(outputs)+1}
        return {"case_id": case_id, "manifest": m, "budget": p, "admission": admission, "expectation": ex}
    rows = [case("first-positive", a), case("byte-negative", a, "aggregate_input_byte_budget_exceeded"),
            case("second-positive", b), case("row-negative", b, "aggregate_primary_record_budget_exceeded")]
    raw = canonical({"schema": suite.SPEC, "limits": {"max_total_jobs": suite.MAX_TOTAL_JOBS,
                    "max_total_payload_bytes": suite.MAX_TOTAL_PAYLOAD,
                    "max_total_logical_output_bytes": suite.MAX_TOTAL_RESERVATION+suite.MAX_REPORT},
                     "scenarios": rows})
    ref = write("suite.json", raw)
    return root/ref["file"], ref["sha256"]


@pytest.fixture
def case(tmp_path):
    return make_suite(tmp_path/"source")


def edit(case, mutate):
    doc = json.loads(case[0].read_bytes())
    mutate(doc)
    raw = canonical(doc)
    case[0].write_bytes(raw)
    return case[0], digest(raw)


def forbidden(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("native scoring or guard execution must not occur")
    monkeypatch.setattr(guard, "guarded_paths", fail)
    monkeypatch.setattr(jobs, "_sdk_request", fail)


def test_dry_and_all_preconditions(case, monkeypatch):
    forbidden(monkeypatch)
    raw = suite.run(*case)
    assert raw == suite.run(*case)
    r = json.loads(raw)
    assert r["status"] == "plan_ready_execution_not_requested"
    assert not any(r["assertions"].values())
    assert r["actual_known_native_logical_output_bytes"] is None


def test_exact_multi_run_and_native_inventory(case, tmp_path, monkeypatch):
    original = guard.guarded_paths
    calls = []
    def tracking(*args, **kwargs):
        calls.append(kwargs["output"].name)
        return original(*args, **kwargs)
    monkeypatch.setattr(guard, "guarded_paths", tracking)
    a,b = tmp_path/"out-a",tmp_path/"out-b"
    raw = suite.run(*case, execute=True, output=a)
    assert raw == suite.run(*case, execute=True, output=b)
    assert calls == ["case-0001","case-0003"]*2
    r = json.loads(raw)
    assert r["status"] == "suite_acceptance_passed"
    assert [row["status"] for row in r["cases"]] == [
        "exact_native_acceptance_matched", "expected_resource_withholding_no_dispatch",
        "exact_native_acceptance_matched", "expected_resource_withholding_no_dispatch"]
    assert {p.name for p in a.iterdir()} == {"case-0001","case-0003",suite.COMPLETE}
    assert (a/suite.COMPLETE).read_bytes() == raw
    assert not any(r["assertions"].values())
    assert r["actual_known_native_logical_output_bytes"] == sum(
        p.stat().st_size for sub in a.iterdir() if sub.is_dir() for p in sub.iterdir())
    assert {str(p.relative_to(a)): p.read_bytes() for p in a.rglob("*") if p.is_file()} == {
        str(p.relative_to(b)): p.read_bytes() for p in b.rglob("*") if p.is_file()}


@pytest.mark.parametrize("field,value",[("max_total_jobs",1),("max_total_payload_bytes",1),
                                        ("max_total_logical_output_bytes",suite.MAX_REPORT)])
def test_aggregate_capacity_before_any_execution(case,tmp_path,monkeypatch,field,value):
    forbidden(monkeypatch)
    changed=edit(case,lambda d: d["limits"].update({field:value}))
    out=tmp_path/"never-created"
    with pytest.raises(ValueError):
        suite.run(*changed,execute=True,output=out)
    assert not out.exists()


@pytest.mark.parametrize("mutation", ["bad_pin","wrong_reason","duplicate_case","unknown_kind","path_escape",
                                     "unknown_fixture", "positive_count_wrong", "no_negative"])
def test_unsafe_suite_refused(case,tmp_path,monkeypatch,mutation):
    forbidden(monkeypatch)
    def change(doc):
        rows=doc["scenarios"]
        if mutation=="bad_pin":
            rows[3]["admission"]["sha256"]="0"*64
        elif mutation=="wrong_reason":
            rows[1]["expectation"]["withhold_reason"]="aggregate_primary_record_budget_exceeded"
        elif mutation=="duplicate_case":
            rows[3]["case_id"]=rows[0]["case_id"].upper()
        elif mutation=="unknown_kind":
            rows[1]["expectation"]["kind"]="any_error_accepted"
        elif mutation=="path_escape":
            rows[1]["budget"]["file"]="../evil.json"
        elif mutation=="unknown_fixture":
            m=case[0].parent/rows[0]["manifest"]["file"]
            obj=json.loads(m.read_bytes())
            obj["jobs"][0]["source"]["sha256"]="0"*64
            raw=canonical(obj)
            m.write_bytes(raw)
            rows[0]["manifest"]["sha256"]=digest(raw)
        elif mutation=="positive_count_wrong":
            rows[0]["expectation"]["native_dispatch_attempts"]=1
        else:
            doc["scenarios"]=[rows[0],rows[2]]
    changed=edit(case,change)
    out=tmp_path/"never-created"
    with pytest.raises(ValueError):
        suite.run(*changed,execute=True,output=out)
    assert not out.exists()


def test_native_regression_mismatch_stops_remaining(case,tmp_path):
    changed=edit(case,lambda d:d["scenarios"][0]["expectation"].update({"job_run_sha256":"0"*64}))
    root=tmp_path/"failure"
    r=json.loads(suite.run(*changed,execute=True,output=root))
    assert r["status"]=="suite_acceptance_failed"
    assert r["cases"][0]["status"]=="native_expectation_mismatch"
    assert all(row["status"]=="not_run_after_failed_case" for row in r["cases"][1:])
    assert not (root/"case-0003").exists()


def test_explicit_execution_fresh_output(case,tmp_path,monkeypatch):
    forbidden(monkeypatch)
    with pytest.raises(ValueError):
        suite.run(*case,output=tmp_path/"no-run")
    with pytest.raises(ValueError):
        suite.run(*case,execute=True)
    existing=tmp_path/"existing"
    existing.mkdir()
    with pytest.raises(FileExistsError):
        suite.run(*case,execute=True,output=existing)


def test_redacted_summary(case):
    raw=suite.run(*case)
    for value in (b"first-positive",b"manifest-a.json",b"strategy-data.txt",b"PrivateStrategyName",
                  b"nav_base_minor",b"2024-01-17"):
        assert value not in raw


def test_negative_guard_acceptance_regression_fails_closed(case, tmp_path, monkeypatch):
    forbidden(monkeypatch)
    monkeypatch.setattr(guard, "guarded", lambda *a, **kw: b"incorrectly admitted")
    out = tmp_path/"never-created"
    with pytest.raises(ValueError):
        suite.run(*case, execute=True, output=out)
    assert not out.exists()

def test_frozen_recipe_materializer_and_expectations(tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path
    root = Path(__file__).parent.parent
    spec = importlib.util.spec_from_file_location("prepare_generated_suite", root/"scripts/prepare_sdk_generated_acceptance.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    dest = tmp_path/"recipe"
    with monkeypatch.context() as patch:
        forbidden(patch)
        prepared = module.prepare(root/"tests/fixtures", dest)
        assert not prepared["native_scoring_run"]
        assert prepared["materialized_files"] == 19
        with pytest.raises(FileExistsError):
            module.prepare(root/"tests/fixtures", dest)
    raw = suite.run(dest/"suite.json", prepared["suite_sha256"], execute=True, output=tmp_path/"frozen-run")
    assert digest(raw) == prepared["expected_report_sha256"]
