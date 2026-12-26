import json
import subprocess

import pytest

from quantai.research import product_scope_readiness as r


def test_generated_probe_direct_metadata_states():
    exact=[{"lock_status":"exact","range_met":True}]
    drift=[{"lock_status":"version_drift","range_met":True}]
    missing=[{"lock_status":"missing","range_met":False}]
    assert r.route_state(exact,"fixed_generated_probe_pass")["state"]=="generated_probe_pass_exact_direct_metadata_only"
    assert r.route_state(drift,"fixed_generated_probe_pass")["state"]=="generated_probe_pass_but_exact_lock_not_established"
    assert r.route_state(missing,"fixed_generated_probe_failed")["state"]=="probe_not_established"
    assert r.route_state(exact,"not_probed")["state"]=="metadata_only_not_runtime_verified"
    assert not r.route_state(exact,"fixed_generated_probe_pass")["full_feature_or_transitive_readiness_verified"]


def test_closed_probe_commands_and_network_guard():
    assert set(r.SNIPPETS)=={"numeric_tabular","small_ml_cpu","small_convex_solver","generated_api_factory"}
    with pytest.raises(ValueError):
        r.child("unprobed_ml_graph_rendering")
    namespace={}
    # Do not add a process-wide audit hook in the test process.
    exec(r.GUARD.replace("sys.addaudithook(guard)",""),namespace)
    with pytest.raises(PermissionError):
        namespace["guard"]("socket.__new__",())
    with pytest.raises(PermissionError):
        namespace["guard"]("subprocess.Popen",())


def test_actual_lightweight_sklearn_probe():
    pytest.importorskip("sklearn")
    assert r.child("small_ml_cpu")=="fixed_generated_probe_pass"


def test_worker_timeout_and_unexpected_stdout_not_pass(monkeypatch):
    def fail(*a,**kw):
        raise subprocess.TimeoutExpired("probe",80)
    monkeypatch.setattr(r.subprocess,"run",fail)
    assert r.child("numeric_tabular")=="probe_unavailable_or_timeout"
    monkeypatch.setattr(r.subprocess,"run",lambda *a,**kw:subprocess.CompletedProcess([],0,b"unexpected",b""))
    assert r.child("numeric_tabular")=="fixed_generated_probe_failed"


def test_api_materializes_exact_generated_only_path_set(tmp_path,monkeypatch):
    monkeypatch.setattr(r.bundle,"sources",lambda *a:{"src/quantai/__init__.py":b"# generated test"})
    monkeypatch.setattr(r.npm,"git_blob",lambda repo,rev,n:b"synthetic")
    def worker(lane,root):
        assert lane=="generated_api_factory"
        assert {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}=={
            "src/quantai/__init__.py",*r.API_FILES,*("tests/fixtures/"+n for n in r.FIXTURE_NAMES)}
        return "fixed_generated_probe_pass"
    monkeypatch.setattr(r,"child",worker)
    state,ev=r.api_probe(tmp_path,"a"*40)
    assert state=="fixed_generated_probe_pass" and ev["four_generated_response_families_completed"]
    assert not ev["actual_http_or_public_server_started"]


def test_api_probe_failure_not_completed(tmp_path,monkeypatch):
    monkeypatch.setattr(r.bundle,"sources",lambda *a:{"src/quantai/__init__.py":b"# generated"})
    monkeypatch.setattr(r.npm,"git_blob",lambda *a:b"generated")
    monkeypatch.setattr(r,"child",lambda *a:"fixed_generated_probe_failed")
    _,ev=r.api_probe(tmp_path,"a"*40)
    assert not ev["four_generated_response_families_completed"]


def test_static_inventory_only_never_build_or_hydration(tmp_path,monkeypatch):
    monkeypatch.setattr(r.static,"committed_scope",lambda *a:(["/"],{},{"route_catalog_sha256":"a"*64}))
    monkeypatch.setattr(r.static,"inventory",lambda *a:({"index.html":b"generated"},{"/":"index.html"},[]))
    result=r.web_static(tmp_path,"a"*40,tmp_path)
    assert result["status"]=="current_route_and_public_data_inventory_matched"
    assert not result["build_provenance_verified"] and not result["hydration_verified"] and not result["server_started"]


def test_static_mismatch_withheld(tmp_path,monkeypatch):
    def bad(*a):
        raise ValueError("route mismatch")
    monkeypatch.setattr(r.static,"committed_scope",bad)
    assert r.web_static(tmp_path,"a"*40,tmp_path)["status"]=="current_committed_export_inventory_not_established"


def fixture_doc():
    return {"schema":"quantai-private-product-feature-readiness-v1",
            "feature_lanes":{k:r.route_state([{"lock_status":"exact","range_met":True}],"not_probed") for k in r.LANES},
            "optional_existing_static_export":{"status":"current_committed_export_inventory_not_established"},
            "authorization":dict(r.AUTH)}


@pytest.fixture
def context(tmp_path,monkeypatch):
    for n in ("extract","support","static"):
        (tmp_path/n).mkdir()
    core=r.Core("a"*40,tmp_path/"a.zip","b"*64,tmp_path/"extract","c"*64,tmp_path/"support","d"*64)
    monkeypatch.setattr(r,"compose",lambda *a:fixture_doc())
    return tmp_path,"f"*40,core,tmp_path/"static"


def test_exact_output_repeat_and_no_overwrite(context,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    result=r.create(*context,a)
    assert r.create(*context,b)==result
    assert r.verify(*context,a,result["readiness_sha256"])["verified"]
    assert not any(json.loads((a/r.JSON).read_bytes())["authorization"].values())
    with pytest.raises(FileExistsError):
        r.create(*context,a)
    with pytest.raises(ValueError):
        r.verify(*context,a,"0"*64)
    (a/r.GUIDE).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        r.verify(*context,a,result["readiness_sha256"])


def test_metadata_state_change_requires_new_report(context,tmp_path,monkeypatch):
    out=tmp_path/"a"
    result=r.create(*context,out)
    d=fixture_doc()
    d["optional_existing_static_export"]["status"]="changed"
    monkeypatch.setattr(r,"compose",lambda *a:d)
    with pytest.raises(ValueError,match="differs"):
        r.verify(*context,out,result["readiness_sha256"])


def test_output_inside_original_evidence_refused(context):
    with pytest.raises(ValueError):
        r.create(*context,context[2].extraction/"never")

def test_checkout_static_input_does_not_require_artifact_output_scope(tmp_path, monkeypatch):
    # apps/web/out is an existing read-only input, not an output destination.
    monkeypatch.setattr(r.paths, "ROOT", tmp_path)
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    extraction = artifacts / "extract"
    support = artifacts / "support"
    static_root = tmp_path / "apps" / "web" / "out"
    for directory in (extraction, support, static_root):
        directory.mkdir(parents=True)
    core = r.Core("a"*40, artifacts/"a.zip", "b"*64, extraction, "c"*64, support, "d"*64)
    monkeypatch.setattr(r, "compose", lambda *a: fixture_doc())
    output = artifacts/"readiness"
    result = r.create(tmp_path, "f"*40, core, static_root, output)
    assert r.verify(tmp_path, "f"*40, core, static_root, output, result["readiness_sha256"])["verified"]
    with pytest.raises(ValueError):
        r.create(tmp_path, "f"*40, core, static_root, static_root/"no-output")

def test_existing_checkout_static_inventory_uses_read_only_admission(tmp_path, monkeypatch):
    monkeypatch.setattr(r.paths, "ROOT", tmp_path)
    static_root = tmp_path / "apps" / "web" / "out"
    static_root.mkdir(parents=True)
    monkeypatch.setattr(r.static, "committed_scope", lambda *a: (["/"], {}, {"route_catalog_sha256": "a"*64}))

    def inventory(root, routes, expected):
        assert root == static_root
        return {"index.html": b"generated"}, {"/": "index.html"}, []

    monkeypatch.setattr(r.static, "inventory", inventory)
    result = r.web_static(tmp_path, "a"*40, static_root)
    assert result["status"] == "current_route_and_public_data_inventory_matched"
    assert not result["build_provenance_verified"] and not result["hydration_verified"]
    assert r.web_static(tmp_path, "a"*40, static_root/"missing")["status"] == "current_committed_export_inventory_not_established"
