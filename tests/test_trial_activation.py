import pytest

from quantai.paper.model import canonical
from quantai.research import trial_activation as a


def q(eco,name,version,state=None):
    r={"ecosystem":eco,"name":name,"version":version}
    if state is not None:
        r["captured_result"]=state
    return r


def manifest():
    return {"schema":a.SCHEMA,"current_revision":"a"*40,"as_of_utc":"2026-12-26T09:00:00Z",
            "trial":None,"advisory":None,"python_candidate":None,"web_candidate":None}


def test_current_projection_no_old_version_transfer():
    current={"queries":[q("PyPI","p","2"),q("npm","n","2")]}
    old=[q("PyPI","p","1","no_matches_returned"),q("npm","n","1","matches_returned")]
    assert a.project_coverage(current,old,[])=={"PyPI":{"current_identity_unreviewed":1},
                                               "npm":{"current_identity_unreviewed":1}}


def test_exact_identity_matches_distinct_ecosystems():
    current={"queries":[q("PyPI","p","1"),q("npm","p","1")]}
    old=[q("PyPI","p","1","matches_returned")]
    assert a.project_coverage(current,old,[])=={"PyPI":{"matches_returned":1},"npm":{"current_identity_unreviewed":1}}


def test_candidate_applies_only_exact_declared_rows():
    current={"queries":[q("PyPI","p","1"),q("npm","n","2")]}
    old=[q("PyPI","p","1","matches_returned"),q("npm","n","1","matches_returned")]
    candidate=[q("npm","n","2","no_matches_returned")]
    assert a.project_coverage(current,old,candidate)=={"PyPI":{"matches_returned":1},"npm":{"no_matches_returned":1}}


@pytest.mark.parametrize("status",["pagination_incomplete","network_or_transport_unavailable","response_shape_unverified"])
def test_failed_evidence_not_clean(status):
    current={"queries":[q("npm","n","2")]}
    assert a.project_coverage(current,[],[q("npm","n","2",status)])["npm"]=={"current_identity_unreviewed":1}


def test_recorded_core_independent_of_optional_matches():
    c={"PyPI":{"matches_returned":2},"npm":{"matches_returned":3}}
    r=a.routes(c,{"recorded_installation":"heuristic_gates_met_not_execution"},None,None,{})
    assert r["generated_standard_library"]["status"]=="eligible_for_fresh_local_generated_preflight_only"
    assert r["optional_web"]["status"]=="blocked_declared_advisory_matches"
    assert r["optional_python_ml"]["status"]=="blocked_declared_advisory_matches"
    assert r["private_customer_input"]["status"].startswith("withheld")
    assert r["external_release"]["status"].startswith("withheld")


def test_no_current_evidence_unknown_even_with_candidate():
    r=a.routes({"PyPI":{},"npm":{"current_identity_unreviewed":2}},None,
               {"lock_matches_current_committed":False},None,{})
    assert r["optional_web"]["status"]=="withheld_current_identity_coverage"
    assert "not current" in r["optional_web"]["next"]


def test_all_no_matches_not_security_clearance():
    r=a.routes({"PyPI":{"no_matches_returned":1},"npm":{"no_matches_returned":1}},None,
               {"lock_matches_current_committed":True},None,{})
    assert r["optional_web"]["status"]=="eligible_for_separate_local_qa_not_security_clearance"
    assert r["external_release"]["status"].startswith("withheld")
    assert r["generated_standard_library"]["status"]=="withheld_no_recorded_generated_trial"


def test_unavailable_python_candidate_action():
    r=a.routes({"PyPI":{"matches_returned":1},"npm":{}},None,None,
               {"status":"current_declarations_match_recorded_candidate_review",
                "pillow":"candidate_not_found_at_official_registry_capture",
                "lightgbm_vendor_patched_release_established":False},{})
    assert "unavailable" in r["optional_python_ml"]["next"]
    assert "training-only" in r["optional_python_ml"]["next"]


@pytest.mark.parametrize("field,value",[("schema","wrong"),("current_revision","main"),("current_revision",False),
                                        ("as_of_utc","yesterday"),("extra","no")])
def test_manifest_strict(field,value):
    m=manifest()
    m[field]=value
    with pytest.raises(ValueError):
        a.parse(canonical(m))


def test_missing_evidence_is_explicit():
    assert a.parse(canonical(manifest()))["trial"] is None
    assert a._historical_advisory(None,None,"")[0]==[]
    assert a._web_candidate(None,None,None,"")[1] is None
    assert a._python_candidate(None,None,None,"") is None
    assert a._trial(None) is None


def test_relative_path_rejected():
    with pytest.raises(ValueError):
        a._path("relative.json")


def test_exact_output_no_overwrite_and_tamper(tmp_path,monkeypatch):
    blob=canonical({"authorization":a.AUTH})+b"\n"
    files={a.JSON:blob,a.HTML:b"html",a.PROOF:b"proof"}
    monkeypatch.setattr(a,"compose",lambda *args:files)
    d1,d2=tmp_path/"a",tmp_path/"b"
    first=a.create(d1)
    assert first==a.create(d2)
    assert a.verify(d1,first["private_proof_sha256"])==first
    with pytest.raises(ValueError):
        a.create(d1)
    (d1/a.JSON).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        a.verify(d1,first["private_proof_sha256"])
    with pytest.raises(ValueError):
        a.verify(d2,"0"*64)


def test_failed_input_no_partial_output(tmp_path,monkeypatch):
    def fail(*args):
        raise ValueError("bad pin")
    monkeypatch.setattr(a,"compose",fail)
    out=tmp_path/"missing"
    with pytest.raises(ValueError):
        a.create(out)
    assert not out.exists()


def test_private_paths_not_rendered():
    r=a.routes({"PyPI":{},"npm":{}},None,None,None,{})
    html=a.render({"activation_routes":r,"current_declared_version_coverage":{"PyPI":{},"npm":{}}})
    assert b"external shipment authorized" in html
    assert b"PRIVATE-activation-proof" not in html


def test_all_authorization_false():
    assert not any(a.AUTH.values())


@pytest.mark.parametrize("status",["no_matches_returned","pagination_incomplete","response_shape_unverified"])
def test_later_same_version_cannot_erase_prior_match(status):
    current={"queries":[q("npm","n","2")]}
    old=[q("npm","n","2","matches_returned")]
    later=[q("npm","n","2",status)]
    assert a.project_coverage(current,old,later)["npm"]=={"matches_returned":1}


def test_recorded_blocker_not_preflight_eligible():
    rows=a.routes({"PyPI":{},"npm":{}},{"recorded_installation":"blocked"},None,None,{})
    assert rows["generated_standard_library"]["status"]=="withheld_recorded_installation_blockers"


def test_directory_path_admission(tmp_path):
    d=tmp_path/"safe"
    d.mkdir()
    assert a._path(str(d),directory=True)==d
    with pytest.raises(ValueError):
        a._path(str(d))
