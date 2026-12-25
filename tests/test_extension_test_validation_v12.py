"""Aggregate-only test receipt parsing and local trust-boundary tests."""

import hashlib
import json
import subprocess

import pytest

from quantai.research.evidence_bundle import FIXED_DOCS
from quantai.research.test_validation_receipt import produce_receipt, summarize_junit, verify_receipt


def xml(path, n, *, failures=0, skipped=0, declared=None):
    rows = "".join(f'<testcase classname="suite" name="test_{i}">'
                   + ("<failure>PRIVATE_TRACE</failure>" if i<failures else
                      "<skipped>PRIVATE_REASON</skipped>" if i<failures+skipped else "")
                   + "<system-out>PRIVATE_OUTPUT</system-out></testcase>" for i in range(n))
    path.write_text(f'<testsuites><testsuite tests="{n if declared is None else declared}" failures="{failures}" errors="0" skipped="{skipped}" time="1.0">{rows}</testsuite></testsuites>')


@pytest.fixture
def repo(tmp_path):
    r=tmp_path/"repo"
    r.mkdir()
    subprocess.run(["git","init","-q"],cwd=r,check=True)
    for name in FIXED_DOCS:
        p=r/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text("fixture")
    p=r/"apps/web/public/data"
    p.mkdir(parents=True)
    (p/"index.json").write_bytes(b"{}")
    entries={"index.json":{"bytes":2,"sha256":hashlib.sha256(b"{}").hexdigest()}}
    snapshot=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    (r/"reports/public_artifact_receipt.json").write_text(json.dumps({"files":entries,"file_count":1,"snapshot_sha256":snapshot}))
    subprocess.run(["git","add","."],cwd=r,check=True)
    subprocess.run(["git","-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","fixture"],cwd=r,check=True)
    revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=r,text=True).strip()
    return r,revision


def test_receipt_aggregate_no_log_leak(repo,tmp_path):
    r,rev=repo
    unit,leakage=tmp_path/"unit.xml",tmp_path/"leak.xml"
    xml(unit,3,skipped=1)
    xml(leakage,6)
    a=produce_receipt(r,rev,unit,leakage)
    assert a["total_tests"]==9 and a["total_passed"]==8 and a["total_skipped"]==1
    serialized=json.dumps(a)
    assert "PRIVATE" not in serialized and "test_0" not in serialized
    receipt=tmp_path/"receipt.json"
    receipt.write_text(serialized)
    v=verify_receipt(receipt,unit=unit,leakage=leakage)
    assert v["verified"] and v["unit_xml_verified"] and v["leakage_xml_verified"]


def test_counts_and_malicious_xml(tmp_path):
    p=tmp_path/"test.xml"
    xml(p,2,declared=3)
    with pytest.raises(ValueError,match="declared count"):
        summarize_junit(p)
    p.write_text('<!DOCTYPE x [<!ENTITY e "x">]><testsuites/>')
    with pytest.raises(ValueError,match="unsafe XML"):
        summarize_junit(p)


def test_failing_unit_or_incomplete_leakage_refused(repo,tmp_path):
    r,rev=repo
    unit,leakage=tmp_path/"unit.xml",tmp_path/"leak.xml"
    xml(unit,3,failures=1)
    xml(leakage,6)
    with pytest.raises(ValueError,match="failed or errored"):
        produce_receipt(r,rev,unit,leakage)
    xml(unit,3)
    xml(leakage,5)
    with pytest.raises(ValueError,match="mandatory leakage"):
        produce_receipt(r,rev,unit,leakage)


def test_altered_receipt_or_source_bytes(repo,tmp_path):
    r,rev=repo
    unit,leakage=tmp_path/"unit.xml",tmp_path/"leak.xml"
    xml(unit,3)
    xml(leakage,6)
    a=produce_receipt(r,rev,unit,leakage)
    p=tmp_path/"receipt.json"
    p.write_text(json.dumps(a))
    xml(unit,4)
    with pytest.raises(ValueError,match="JUnit bytes"):
        verify_receipt(p,unit=unit)
    a["total_tests"]+=1
    p.write_text(json.dumps(a))
    with pytest.raises(ValueError,match="content digest"):
        verify_receipt(p)


def test_duplicate_testcase_rejected(tmp_path):
    p=tmp_path/"test.xml"
    p.write_text('<testsuite tests="2" failures="0" errors="0" skipped="0"><testcase classname="x" name="x"/><testcase classname="x" name="x"/></testsuite>')
    with pytest.raises(ValueError,match="duplicate"):
        summarize_junit(p)

def test_full_ci_requires_current_leakage_case_count(repo,tmp_path):
    r,rev=repo
    unit,leakage=tmp_path/"unit.xml",tmp_path/"leak.xml"
    xml(unit,3)
    xml(leakage,6)
    with pytest.raises(ValueError,match="mandatory leakage"):
        produce_receipt(r,rev,unit,leakage,profile="full-ci")
    xml(leakage,26)
    assert produce_receipt(r,rev,unit,leakage,profile="full-ci")["total_tests"]==29
