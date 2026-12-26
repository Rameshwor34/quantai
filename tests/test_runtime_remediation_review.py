import json

import pytest

from quantai.research import runtime_remediation_review as r


def test_exact_version_advisory_projection_no_alias_or_normalization():
    rows={("PyPI","fastapi","0.168.3"):{"captured_result":"no_matches_returned","advisories":[]},
          ("PyPI","torch","2.16.0"):{"captured_result":"no_matches_returned","advisories":[]},
          ("PyPI","lightgbm","4.7.0"):{"captured_result":"matches_returned","advisories":[{"id":"generated"}]}}
    assert r.exact_advisory(rows,"fastapi","0.168.3")["captured_match_count"]==0
    assert r.exact_advisory(rows,"fastapi","0.168.1")["captured_match_count"] is None
    assert r.exact_advisory(rows,"torch","2.16.0+cpu")["status"]=="exact_version_not_in_historical_declared_queries"
    assert r.exact_advisory(rows,"lightgbm","4.7.0")["captured_match_count"]==1
    assert r.exact_advisory(rows,"lightgbm",None)["status"]=="no_installed_version_declared"


def test_unknown_historical_capture_not_zero():
    rows={("PyPI","fastapi","0.168.3"):{"captured_result":"response_time_unverified","advisories":[]}}
    result=r.exact_advisory(rows,"fastapi","0.168.3")
    assert result["captured_match_count"] is None and "unknown" in result["status"]


@pytest.mark.parametrize("name,status", [("fastapi","version_drift"),("torch","version_drift"),
                                          ("lightgbm","exact"),("pillow","exact")])
def test_routes_never_auto_install_or_infer_current_security(name,status):
    missing={"status":"exact_version_not_in_historical_declared_queries","captured_match_count":None}
    matched={"status":"historical_matches_returned","captured_match_count":1}
    v=r.route(name,{"lock_status":status},{},matched,missing,{})
    assert v["runtime_drift_requires_resolution"]==(status!="exact")
    assert v["historical_advisory_match_requires_review"]
    assert v["historical_installed_coverage_missing"] and v["current_advisory_review_required"]
    assert not v["candidate_install_ready"] and not v["automatic_pin_refresh"]
    assert not v["installed_version_security_currently_established"]


def test_case_exact_current_source_inventory_reconstruction(tmp_path,monkeypatch):
    monkeypatch.setattr(r.bundle,"sources",lambda *a:{"src/quantai/__init__.py":b"# generated","reports/guide.md":b"ignored"})
    monkeypatch.setattr(r.npm,"git_blob",lambda repo,rev,name:name.encode())
    a,n=r.api_source_digest(tmp_path,"a"*40)
    assert n==1+len(r.scope.API_FILES)+len(r.scope.FIXTURE_NAMES)
    assert r.api_source_digest(tmp_path,"a"*40)==(a,n)
    monkeypatch.setattr(r.npm,"git_blob",lambda repo,rev,name:name.encode()+b"x")
    assert r.api_source_digest(tmp_path,"a"*40)[0]!=a


def test_actual_candidate_receipt_failure_withheld(monkeypatch,tmp_path):
    def refusal(*a):
        raise ValueError("scope changed")
    monkeypatch.setattr(r.candidate,"review",refusal)
    class H:
        candidate_capture=tmp_path/"capture.json"
        candidate_capture_pin="0"*64
    doc=r.registry_candidate(H(),b"project",b"lock")
    assert doc["status"]=="historical_candidate_scope_unverified" and not doc["installed"]


def fixture_doc():
    names={}
    for n in r.TARGETS:
        names[n]={"locked_version":"1.0","installed_metadata_version":"0.9","lock_status":"version_drift",
                  "locked_historical_advisory":{"status":"historical_no_matches_returned"},
                  "installed_historical_advisory":{"status":"exact_version_not_in_historical_declared_queries"},
                  "remediation":{"impact":"generated control only","required_next_action":"separate review"}}
    return {"schema":"quantai-private-runtime-remediation-review-v1","targets":names,"authorization":dict(r.AUTH)}


@pytest.fixture
def args(tmp_path,monkeypatch):
    monkeypatch.setattr(r,"compose",lambda *a:fixture_doc())
    return tmp_path,"a"*40,None


def test_local_report_exact_repeat_no_overwrite(args,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    result=r.create(*args,a)
    assert r.create(*args,b)==result
    assert r.verify(*args,a,result["remediation_sha256"])["verified"]
    assert not any(json.loads((a/r.JSON).read_bytes())["authorization"].values())
    assert not result["installation_authorized"]
    with pytest.raises(FileExistsError):
        r.create(*args,a)
    with pytest.raises(ValueError):
        r.verify(*args,b,"0"*64)
    (a/r.GUIDE).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        r.verify(*args,a,result["remediation_sha256"])


def test_changed_current_metadata_refuses_historical_review(args,tmp_path,monkeypatch):
    a=tmp_path/"a"
    result=r.create(*args,a)
    d=fixture_doc()
    d["targets"]["fastapi"]["installed_metadata_version"]="1.0"
    monkeypatch.setattr(r,"compose",lambda *a:d)
    with pytest.raises(ValueError,match="changed"):
        r.verify(*args,a,result["remediation_sha256"])
