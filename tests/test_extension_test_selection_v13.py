"""Exact test selection receipt controls, including an actual nested pytest run."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.research.evidence_bundle import FIXED_DOCS
from quantai.research.test_selection import (
    digest,
    junit_identity_summary,
    read_selection,
    reconcile_selection,
    selection_document,
)
from quantai.research.test_selection import test_identity as node_identity
from quantai.research.test_validation_receipt import produce_receipt

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def fixture_repo(tmp_path):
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
    (r/"reports/public_artifact_receipt.json").write_text(json.dumps({"files":entries,"file_count":1,"snapshot_sha256":digest(entries)}))
    (r/"tests/leakage").mkdir(parents=True)
    (r/"tests/test_sample.py").write_text('import pytest\n@pytest.mark.parametrize("x", ["a::b", "c[d]"])\ndef test_value(x):\n    assert x\nclass TestNested:\n    def test_ok(self):\n        assert True\n')
    (r/"tests/leakage/test_guard.py").write_text('import pytest\n@pytest.mark.parametrize("i", range(26))\ndef test_guard(i):\n    assert i >= 0\n')
    (r/"pytest.ini").write_text("[pytest]\njunit_family=xunit2\n")
    (r/".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    subprocess.run(["git","add","."],cwd=r,check=True)
    subprocess.run(["git","-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","fixture"],cwd=r,check=True)
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=r,text=True).strip()
    return r,rev


def run_profile(repo,rev,tmp_path,profile,extra=()):
    output=tmp_path/f"{profile}.selection.json"
    xml=tmp_path/f"{profile}.junit.xml"
    args=[sys.executable,"-B","-m","pytest","-q","-p","no:cacheprovider","-p","quantai.research.test_selection",f"--quantai-selection-output={output}",f"--quantai-selection-profile={profile}",f"--quantai-selection-revision={rev}",f"--junitxml={xml}"]
    args+=(["tests","--ignore=tests/leakage"] if profile=="unit" else ["tests/leakage"])
    env={**os.environ,"PYTHONPATH":str(ROOT/"src"),"PYTHONDONTWRITEBYTECODE":"1","PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1"}
    env.pop("PYTEST_ADDOPTS",None)
    result=subprocess.run([*args,*extra],cwd=repo,env=env,capture_output=True,text=True,timeout=40)
    return result,output,xml


def test_exact_opaque_parameter_and_class_identity():
    assert node_identity("tests/test_x.py::TestGroup::test_case[a::b[c]]","unit")==("tests.test_x.TestGroup","test_case[a::b[c]]")
    with pytest.raises(ValueError,match="outside"):
        node_identity("tests/leakage/test_x.py::test_case","unit")
    with pytest.raises(ValueError,match="unsupported"):
        node_identity("tests/../test_x.py::test_case","unit")


def test_duplicate_and_dirty_selection_refused(fixture_repo):
    repo,rev=fixture_repo
    with pytest.raises(ValueError,match="duplicate"):
        selection_document(repo,rev,"unit",["tests/test_sample.py::test_value"]*2)
    (repo/"unexpected.txt").write_text("dirty")
    with pytest.raises(ValueError,match="clean"):
        selection_document(repo,rev,"unit",["tests/test_sample.py::test_value"])


def test_actual_full_profile_reconciliation_and_same_count_tamper(fixture_repo,tmp_path):
    repo,rev=fixture_repo
    u,us,ux=run_profile(repo,rev,tmp_path,"unit")
    leak,ls,lx=run_profile(repo,rev,tmp_path,"leakage")
    assert u.returncode==0,u.stdout+u.stderr
    assert leak.returncode==0,leak.stdout+leak.stderr
    assert read_selection(us,rev,"unit")[0]["count"]==3
    assert read_selection(ls,rev,"leakage")[0]["count"]==26
    receipt=tmp_path/"validation.json"
    receipt.write_text(json.dumps(produce_receipt(repo,rev,ux,lx,profile="full-ci")))
    result=reconcile_selection(receipt,us,ls,ux,lx,expected_validation_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest())
    assert result["total_reported"]==29 and result["passed"]==29 and result["selection_matches_junit"]
    assert "test_case" not in json.dumps(result) and "test_sample" not in json.dumps(result)
    tampered=json.loads(us.read_text())
    tampered.pop("content_sha256")
    tampered["identity_sha256"]="b"*64
    tampered["content_sha256"]=digest(tampered)
    us.write_text(json.dumps(tampered))
    with pytest.raises(ValueError,match="identities differ"):
        reconcile_selection(receipt,us,ls,ux,lx,expected_validation_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest())


def test_filtered_profile_rejected(fixture_repo,tmp_path):
    repo,rev=fixture_repo
    result,selection,_=run_profile(repo,rev,tmp_path,"unit",("-k","test_ok"))
    assert result.returncode!=0 and "filters are forbidden" in result.stderr
    assert not selection.exists()


def test_duplicate_junit_identity_refused(tmp_path):
    p=tmp_path/"bad.xml"
    p.write_text('<testsuite><testcase classname="a" name="b"/><testcase classname="a" name="b"/></testsuite>')
    with pytest.raises(ValueError,match="duplicate"):
        junit_identity_summary(p)
