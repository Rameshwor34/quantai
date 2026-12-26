"""Real miniature archive gate controls; actual full observations are documented separately."""
import json

import pytest

from quantai.research import stdlib_source_portability as p
from quantai.research.public_source_extraction import _marker
from quantai.research.public_source_package import canonical, sha, write_package
from quantai.research.validation_change_control import digest


def runtime(system):
    machine, version, _ = p.RUNTIMES[system]
    return {"system":system,"machine":machine,"implementation":"cpython","python_version":version,
            "float_radix":2,"float_mant_dig":53,"float_max_exp":1024,"byteorder":"little"}


def pair():
    return p._seal(p._observation_doc(runtime("Windows"))),p._seal(p._observation_doc(runtime("Linux")))


def altered(raw, mutate):
    d=json.loads(raw)
    d.pop("content_sha256")
    mutate(d)
    return p._seal(d)


def test_comparison_deterministic_and_declared_classes():
    a,b=pair()
    raw=p.compare(a,digest(a),b,digest(b))
    assert raw==p.compare(b,digest(b),a,digest(a))
    assert not any(json.loads(raw)["assertions"].values())
    with pytest.raises(ValueError):
        p.compare(a,digest(a),a,digest(a))


@pytest.mark.parametrize("mutation",[
    lambda d:d.update({"revision":"0"*40}),
    lambda d:d.update({"archive_sha256":"0"*64}),
    lambda d:d.update({"source_inventory_sha256":"0"*64}),
    lambda d:d["runtime"].update({"python_version":[3,12,17]}),
    lambda d:d["origin_and_isolated_flags"].update({"no_site":False}),
    lambda d:d.update({"all_fixed_children_invoked_with_no_site":False}),
    lambda d:d.update({"numeric_observation_sha256":"0"*64}),
    lambda d:d.update({"frozen_suite_sha256":"0"*64}),
    lambda d:d["assertions"].update({"runtime_identity_authenticated":True}),
])
def test_resealed_claim_mismatch_refused(mutation):
    a,b=pair()
    c=altered(b,mutation)
    with pytest.raises(ValueError):
        p.compare(a,digest(a),c,digest(c))


def test_exact_independent_pin_and_nonoverwrite(tmp_path):
    a,b=pair()
    left,right,out=(tmp_path/x for x in ("left.json","right.json","review.json"))
    p.persist(left,a)
    p.persist(right,b)
    with pytest.raises(ValueError):
        p.compare_paths(left,"0"*64,right,digest(b))
    raw=p.compare_paths(left,digest(a),right,digest(b))
    p.persist(out,raw)
    with pytest.raises((OSError,ValueError)):
        p.persist(out,raw)


@pytest.fixture
def tiny(tmp_path,monkeypatch):
    data=b'{"synthetic":true}'
    entries={"index.json":{"bytes":len(data),"sha256":sha(data)}}
    files={"README.md":b"synth","requirements.lock":b"lock","pyproject.toml":b"project",
           "src/quantai/__init__.py":b"","src/quantai/research/external_forecast_validation.py":b"forecast",
           "tests/fixtures/external_forecasts_synthetic.txt":b"fixture",
           "tests/fixtures/"+p.ci.RECIPE_NAME:b"recipe","apps/web/public/data/index.json":data,
           "reports/public_artifact_receipt.json":canonical({"files":entries,"file_count":1,
                                                            "snapshot_sha256":sha(canonical(entries))})}
    z=tmp_path/"tiny.zip"
    rev="a"*40
    m=write_package(z,rev,files,{name:0o100644 for name in files})
    pin=sha(z.read_bytes())
    for key,value in {"REV":rev,"ARCHIVE":pin,"INVENTORY":m["source_inventory_sha256"],
                      "SOURCE_COUNT":len(files),"SOURCE_BYTES":sum(map(len,files.values())),
                      "ARCHIVE_BYTES":z.stat().st_size,"MARKER":_marker(m,pin)["content_sha256"]}.items():
        monkeypatch.setattr(p,key,value)
    monkeypatch.setattr(p.num,"PRODUCER",sha(files["src/quantai/research/external_forecast_validation.py"]))
    monkeypatch.setattr(p.num,"FIXTURE",sha(files["tests/fixtures/external_forecasts_synthetic.txt"]))
    monkeypatch.setattr(p.ci,"RECIPE",sha(files["tests/fixtures/"+p.ci.RECIPE_NAME]))
    monkeypatch.setattr(p.num,"_runtime",lambda:runtime("Windows"))
    seen=[]
    def origin(source):
        assert not (source/".git").exists()
        seen.append("origin")
        return p.ORIGIN_EXPECTED.copy()
    def generated(source,root,pin):
        seen.append("generated")
        (root/"inputs").mkdir()
        (root/"suite").mkdir()
        (root/"numerical.json").write_bytes(b"controlled generated result")
        return p._expected_result()
    monkeypatch.setattr(p,"_origin",origin)
    monkeypatch.setattr(p,"_generated",generated)
    return (z,rev,pin,m["source_inventory_sha256"]),seen


def test_real_tiny_package_extraction_and_repeat(tmp_path,tiny):
    args,seen=tiny
    a,b=tmp_path/"first",tmp_path/"second"
    raw=p.observe(*args,a,execute=True)
    assert raw==p.observe(*args,b,execute=True)
    assert seen==["origin","generated"]*2
    assert (a/p.COMPLETE).read_bytes()==raw


@pytest.mark.parametrize("index",[1,2,3])
def test_wrong_archive_revision_or_inventory_before_execution(tmp_path,tiny,index):
    args,seen=tiny
    changed=list(args)
    changed[index]="0"*(40 if index==1 else 64)
    out=tmp_path/"never"
    with pytest.raises(ValueError):
        p.observe(*changed,out,execute=True)
    assert not out.exists() and not seen


def test_source_change_after_generated_withholds_completion(tmp_path,tiny,monkeypatch):
    args,_=tiny
    def change(source,root,pin):
        (source/"README.md").write_bytes(b"changed")
        return p._expected_result()
    monkeypatch.setattr(p,"_generated",change)
    out=tmp_path/"failed"
    with pytest.raises(ValueError):
        p.observe(*args,out,execute=True)
    assert not (out/p.COMPLETE).exists()


def test_explicit_run_and_runtime_drift(tmp_path,tiny,monkeypatch):
    args,seen=tiny
    with pytest.raises(ValueError):
        p.observe(*args,tmp_path/"no-optin")
    changed=runtime("Windows")
    changed["python_version"]=[3,12,99]
    monkeypatch.setattr(p.num,"_runtime",lambda:changed)
    out=tmp_path/"unreviewed"
    with pytest.raises(ValueError):
        p.observe(*args,out,execute=True)
    assert not out.exists() and not seen


def test_actual_no_site_origin_in_separate_child(tmp_path):
    pkg=tmp_path/"src/quantai"
    pkg.mkdir(parents=True)
    (pkg/"__init__.py").write_text("",encoding="utf8")
    assert p._origin(tmp_path)==p.ORIGIN_EXPECTED
