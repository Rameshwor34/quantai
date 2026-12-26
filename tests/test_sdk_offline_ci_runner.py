"""Actual offline subprocess acceptance and artifact tamper/refusal controls."""
import json
import sys
from pathlib import Path

import pytest

from quantai import sdk_offline_ci_runner as ci
from quantai.research.validation_change_control import digest

ROOT = Path(__file__).resolve().parents[1]


def test_full_actual_rehearsal_and_verify(tmp_path, monkeypatch):
    a,b = tmp_path/"first-ci",tmp_path/"second-ci"
    raw = ci.run(ROOT,a,execute=True)
    exact = ci.run(ROOT,b,execute=True)
    assert raw == exact
    result = json.loads(raw)
    assert result["status"] == "offline_generated_ci_passed"
    assert all(row["status"] == "passed" for row in result["stages"])
    assert result["independent_artifact_readback"]["native_files"] == 19
    assert result["independent_artifact_readback"]["native_logical_bytes"] == 28519
    assert not any(result["assertions"].values())
    def forbidden(*a, **kw):
        pytest.fail("read-only verification must not launch a child")
    monkeypatch.setattr(ci,"_bounded_child",forbidden)
    assert ci.verify(ROOT,a,digest(raw)) == {
        "verified": True, "ci_review_sha256": digest(raw), "native_files": 19,
        "process_history_authenticated": False, "native_scoring_run": False}
    with pytest.raises(ValueError):
        ci.verify(ROOT,a,"0"*64)


@pytest.mark.parametrize("target", ["native_artifact","suite_receipt","input","extra","ci_receipt"])
def test_tampered_ci_artifacts_refused(tmp_path, target):
    work=tmp_path/"tamper-ci"
    receipt=ci.run(ROOT,work,execute=True)
    if target=="native_artifact":
        p=work/"outputs/case-0001/job-0001-preflight.json"
    elif target=="suite_receipt":
        p=work/"outputs/suite-review.json"
    elif target=="input":
        p=work/"inputs/strategy-data.txt"
    elif target=="extra":
        p=work/"outputs/case-0003/extra.json"
        p.write_bytes(b"{}")
        with pytest.raises(ValueError):
            ci.verify(ROOT,work,digest(receipt))
        return
    else:
        p=work/ci.COMPLETE
    p.write_bytes(p.read_bytes()+b"x")
    with pytest.raises(ValueError):
        ci.verify(ROOT,work,digest(receipt))


@pytest.mark.parametrize("failure", ["timeout","child_output_bound_exceeded","child_nonzero_exit","wrong_materialization"])
def test_fail_stop_after_first_child(tmp_path, monkeypatch, failure):
    calls=[]
    def child(root,script,args,seconds):
        calls.append(script)
        if failure=="wrong_materialization":
            return b"{}"
        raise ci.Refused(failure)
    monkeypatch.setattr(ci,"_bounded_child",child)
    work=tmp_path/"failed-ci"
    raw=ci.run(ROOT,work,execute=True)
    doc=json.loads(raw)
    assert doc["status"]=="offline_generated_ci_failed"
    assert calls==["prepare_sdk_generated_acceptance.py"]
    assert all(row["status"]=="not_run_after_failure" for row in doc["stages"][1:])
    assert not (work/"outputs").exists()


def test_exact_dry_gate_stops_native_execution(tmp_path,monkeypatch):
    actual=ci._bounded_child
    calls=[]
    def child(root,script,args,seconds):
        calls.append(script)
        if script=="run_sdk_generated_acceptance.py":
            return b"{}"
        return actual(root,script,args,seconds)
    monkeypatch.setattr(ci,"_bounded_child",child)
    work=tmp_path/"dry-fail"
    doc=json.loads(ci.run(ROOT,work,execute=True))
    assert doc["status"]=="offline_generated_ci_failed"
    assert calls==["prepare_sdk_generated_acceptance.py","run_sdk_generated_acceptance.py"]
    assert doc["stages"][2]["status"]=="not_run_after_failure"
    assert not (work/"outputs").exists()


@pytest.mark.parametrize(("code","expected"), [
    ("import time;time.sleep(5)","timeout"),
    ("import sys;sys.stdout.write('x'*50000)","child_output_bound_exceeded"),
    ("import sys;sys.stderr.write('x'*50000)","child_output_bound_exceeded"),
    ("raise SystemExit(7)","child_nonzero_exit"),
])
def test_real_child_timeout_overflow_exit(tmp_path,code,expected):
    with pytest.raises(ci.Refused) as exc:
        ci._capture([sys.executable,"-I","-B","-c",code],tmp_path,1 if expected=="timeout" else 10)
    assert exc.value.code == expected


def test_child_stdout_byte_exact(tmp_path):
    raw=ci._capture([sys.executable,"-I","-B","-c","import sys;sys.stdout.buffer.write(b'abc\\n')"],
                    tmp_path,10)
    assert raw==b"abc\n"


def test_explicit_fresh_and_bound_policy(tmp_path):
    with pytest.raises(ValueError):
        ci.run(ROOT,tmp_path/"no-opt-in")
    with pytest.raises(ValueError):
        ci.run(ROOT,tmp_path/"bad-policy",execute=True,stage_timeout=121)
    with pytest.raises(ValueError):
        ci.run(ROOT,tmp_path/"bad-total",execute=True,stage_timeout=10,total_timeout=9)
    exists=tmp_path/"already"
    exists.mkdir()
    with pytest.raises(FileExistsError):
        ci.run(ROOT,exists,execute=True)


def test_changed_frozen_recipe_no_child(tmp_path,monkeypatch):
    root=tmp_path/"changed-checkout"
    path=root/"tests/fixtures"
    path.mkdir(parents=True)
    (path/ci.RECIPE_NAME).write_bytes((ROOT/"tests/fixtures"/ci.RECIPE_NAME).read_bytes()+b"x")
    def forbidden(*a,**kw):
        pytest.fail("changed frozen recipe must refuse before launch")
    monkeypatch.setattr(ci,"_bounded_child",forbidden)
    out=tmp_path/"never"
    with pytest.raises(ValueError):
        ci.run(root,out,execute=True)
    assert not out.exists()
