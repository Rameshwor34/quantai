"""Reviewed revision source archive gates; synthetic small archive controls."""
import json

import pytest

from quantai import sdk_extracted_source_ci as s
from quantai.paper.model import canonical
from quantai.research.public_source_package import canonical as archive_canonical
from quantai.research.public_source_package import sha, write_package
from quantai.research.validation_change_control import digest


@pytest.fixture
def witness(tmp_path,monkeypatch):
    """Real package/extraction; controlled child and CI result only in this small unit fixture."""
    data=b'{"synthetic":true}'
    entries={"index.json":{"bytes":len(data),"sha256":sha(data)}}
    files={
        "README.md":b"reviewed", "pyproject.toml":b"[project]", "requirements.lock":b"selected",
        "scripts/run_sdk_acceptance_ci.py":b"unit fixture child",
        "src/quantai/sdk_offline_ci_runner.py":b"unit fixture runner",
        "tests/fixtures/"+s.ci.RECIPE_NAME:b"unit fixture recipe",
        "apps/web/public/data/index.json":data,
        "reports/public_artifact_receipt.json":archive_canonical(
            {"files":entries,"file_count":1,"snapshot_sha256":sha(archive_canonical(entries))}),
    }
    archive=tmp_path/"tiny.zip"
    revision="a"*40
    manifest=write_package(archive,revision,files,{name:0o100644 for name in files})
    pin=sha(archive.read_bytes())
    runtime={"implementation":"synthetic unit fixture","python_version":[1,2,3]}
    for key,val in {
        "REVISION": revision, "ARCHIVE": pin, "INVENTORY":manifest["source_inventory_sha256"],
        "SOURCE_FILES":len(files), "SOURCE_BYTES":sum(map(len,files.values())),
        "ARCHIVE_BYTES":archive.stat().st_size,"RUNTIME":digest(canonical(runtime)),
        "LOCK":sha(files["requirements.lock"]),"PROJECT":sha(files["pyproject.toml"]),
        "RUNNER":sha(files["scripts/run_sdk_acceptance_ci.py"]),
        "MODULE":sha(files["src/quantai/sdk_offline_ci_runner.py"]),
    }.items():
        monkeypatch.setattr(s,key,val)
    monkeypatch.setattr(s.ci,"RECIPE",sha(files["tests/fixtures/"+s.ci.RECIPE_NAME]))
    monkeypatch.setattr(s,"profile",lambda:runtime)
    seen=[]
    def origin(source):
        assert not (source/".git").exists()
        seen.append("origin")
    def execute(source,out):
        assert not (source/".git").exists()
        seen.append("run")
        out.mkdir()
    readback={"verified":True,"ci_review_sha256":s.CI_REVIEW,"native_files":19,
              "process_history_authenticated":False,"native_scoring_run":False}
    monkeypatch.setattr(s,"_origin",origin)
    monkeypatch.setattr(s,"_execute",execute)
    monkeypatch.setattr(s.ci,"verify",lambda *a:readback)
    return (archive,revision,pin,manifest["source_inventory_sha256"]),seen


def test_real_source_package_scope_and_repeat(witness,tmp_path):
    args,seen=witness
    a,b=tmp_path/"first",tmp_path/"second"
    raw=s.run(*args,a,execute=True)
    assert raw==s.run(*args,b,execute=True)
    doc=json.loads(raw)
    assert seen==["origin","run"]*2
    assert doc["status"]=="extracted_source_generated_ci_passed"
    assert not any(doc["assertions"].values())
    assert s.verify(*args,a,digest(raw))["verified"]
    assert seen==["origin","run"]*2


@pytest.mark.parametrize("role", [1,2,3])
def test_wrong_reviewed_revision_or_pins(witness,tmp_path,role):
    args,seen=witness
    changed=list(args)
    changed[role]="0"*(40 if role==1 else 64)
    dest=tmp_path/"never"
    with pytest.raises(ValueError):
        s.run(*changed,dest,execute=True)
    assert not seen and not dest.exists()


def test_runtime_mismatch_no_extraction(witness,tmp_path,monkeypatch):
    args,seen=witness
    monkeypatch.setattr(s,"profile",lambda:{"new":"unreviewed"})
    out=tmp_path/"never"
    with pytest.raises(ValueError):
        s.run(*args,out,execute=True)
    assert not seen and not out.exists()


@pytest.mark.parametrize("role", ["same_size","extra","marker","source_receipt"])
def test_stale_source_or_receipt_refused(witness,tmp_path,role):
    args,seen=witness
    out=tmp_path/"reviewed"
    raw=s.run(*args,out,execute=True)
    if role=="same_size":
        p=out/"source/README.md"
        p.write_bytes(b"reviewXX")
    elif role=="extra":
        (out/"source/extra.py").write_bytes(b"extra")
    elif role=="marker":
        (out/"source/.quantai-extraction-receipt.json").write_bytes(b"{}")
    else:
        (out/s.COMPLETE).write_bytes(raw+b"x")
    with pytest.raises((ValueError,OSError)):
        s.verify(*args,out,digest(raw))


def test_source_changed_after_run_no_completion(witness,tmp_path,monkeypatch):
    args,seen=witness
    def mutate(source,out):
        out.mkdir()
        (source/"README.md").write_bytes(b"modified")
    monkeypatch.setattr(s,"_execute",mutate)
    out=tmp_path/"refused"
    with pytest.raises(ValueError):
        s.run(*args,out,execute=True)
    assert not (out/s.COMPLETE).exists()


def test_archive_changed_same_length(witness,tmp_path):
    args,seen=witness
    raw=args[0].read_bytes()
    args[0].write_bytes(bytes([raw[0]^1])+raw[1:])
    out=tmp_path/"never"
    with pytest.raises(ValueError):
        s.run(*args,out,execute=True)
    assert not out.exists() and not seen


def test_explicit_fresh_run(witness,tmp_path):
    args,seen=witness
    with pytest.raises(ValueError):
        s.run(*args,tmp_path/"not-executed")
    out=tmp_path/"existing"
    out.mkdir()
    with pytest.raises(FileExistsError):
        s.run(*args,out,execute=True)
    assert not seen


def test_origin_wrong_location_or_profile(monkeypatch,tmp_path):
    for result in ({"source_origin_verified":False,"runtime_profile_sha256":s.RUNTIME},
                   {"source_origin_verified":True,"runtime_profile_sha256":"0"*64}):
        monkeypatch.setattr(s.ci,"_capture",lambda *a, result=result:canonical(result))
        with pytest.raises(ValueError):
            s._origin(tmp_path)


def test_source_archive_without_runtime_runner_refused(witness,tmp_path,monkeypatch):
    args,seen=witness
    # Exact reviewed archive is valid, but incompatible runtime entrypoint pin
    # must refuse before any import-origin or execution child.
    monkeypatch.setattr(s,"RUNNER","0"*64)
    out=tmp_path/"entrypoint-failed"
    with pytest.raises(ValueError):
        s.run(*args,out,execute=True)
    assert not seen and not (out/s.COMPLETE).exists()
