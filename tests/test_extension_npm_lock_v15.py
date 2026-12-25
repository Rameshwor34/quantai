"""Bounded npm v3 lock, source metadata and observed package checks."""
import base64
import copy
import json

import pytest

from quantai.research.npm_lock_audit import audit_npm_lock, canonical, resolve_edge, sha

REV="a"*40
SRI="sha512-"+base64.b64encode(bytes(range(64))).decode()
HOST={"platform":"win32","arch":"x64","libc":"unknown"}


def record(name,version="1.0.0",**kw):
    return {"version":version,"resolved":f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz","integrity":SRI,**kw}


@pytest.fixture
def fixture():
    root={"name":"fixture","version":"1.0.0","dependencies":{"a":"^1.0.0"},"devDependencies":{"b":"^1.0.0"}}
    lock={"name":"fixture","version":"1.0.0","lockfileVersion":3,"packages":{"":copy.deepcopy(root),
        "node_modules/a":record("a",dependencies={"c":"^2.0.0"},optionalDependencies={"os-other":"1.0.0"},peerDependencies={"missing-peer":"*"},peerDependenciesMeta={"missing-peer":{"optional":True},"orphan":{"optional":True}}),
        "node_modules/b":record("b",dependencies={"c":"^1.0.0"},dev=True),
        "node_modules/c":record("c"),"node_modules/a/node_modules/c":record("c","2.0.0"),
        "node_modules/os-other":record("os-other",optional=True,os=["linux"],cpu=["arm64"])}}
    return root,lock


def run(fixture,**kw):
    root,lock=fixture
    return audit_npm_lock(canonical(lock),canonical(root),revision=REV,**kw)


def test_nested_path_and_optional_peer(fixture):
    r=run(fixture)
    assert r["package_count"]==5 and r["unique_package_names"]==4
    assert r["multi_version_names"]=={"c":["1.0.0","2.0.0"]}
    assert r["edge_counts"]=={"lock_path_found":5,"optional_absent":1}
    assert r["orphan_peer_metadata"]==[{"from":"node_modules/a","name":"orphan"}]
    assert resolve_edge("node_modules/a","c",fixture[1]["packages"])=="node_modules/a/node_modules/c"
    assert resolve_edge("node_modules/a","c",fixture[1]["packages"],peer=True)=="node_modules/c"
    assert r==run(fixture)
    assert r["content_sha256"]==sha(canonical({k:v for k,v in r.items() if k!="content_sha256"}))


def test_observed_version_and_platform_disposition(fixture,tmp_path):
    for path,entry in fixture[1]["packages"].items():
        if not path or path=="node_modules/os-other" or path=="node_modules/b":
            continue
        p=tmp_path/path/"package.json"
        p.parent.mkdir(parents=True)
        p.write_bytes(canonical({"name":path.split("/node_modules/")[-1].removeprefix("node_modules/"),"version":entry["version"] if path!="node_modules/c" else "8.0.0"}))
    result=run(fixture,web_root=tmp_path,host=HOST)
    assert result["observed_counts"]=={"exact_version":2,"optional_platform_absent":1,"required_absent":1,"version_drift":1}
    assert result["observation_host"]==HOST


@pytest.mark.parametrize("mutation,match",[
    (lambda r,lk:lk["packages"]["node_modules/a"].update(integrity="sha512-AAAA"),"SHA512"),
    (lambda r,lk:lk["packages"]["node_modules/a"].update(resolved="https://example.invalid/a/-/a-1.0.0.tgz"),"registry source"),
    (lambda r,lk:lk["packages"]["node_modules/a"].update(resolved="https://secret@registry.npmjs.org/a/-/a-1.0.0.tgz"),"registry source"),
    (lambda r,lk:lk["packages"].update({"node_modules/../a":record("a")}),"unsafe npm"),
    (lambda r,lk:r["dependencies"].update(a="^9.0.0"),"root project/lock"),
    (lambda r,lk:lk["packages"]["node_modules/a"].update(link=True),"linked or aliased"),
    (lambda r,lk:lk["packages"]["node_modules/a"].update(os=[{}]),"platform constraint"),
])
def test_invalid_or_hostile_lock_refused(fixture,mutation,match):
    mutation(*fixture)
    with pytest.raises(ValueError,match=match):
        run(fixture)


def test_duplicate_json_property_refused(fixture):
    root,lock=fixture
    blob=canonical(lock).replace(b'"lockfileVersion":3',b'"lockfileVersion":3,"lockfileVersion":3')
    with pytest.raises(ValueError,match="duplicate JSON"):
        audit_npm_lock(blob,json.dumps(root).encode(),revision=REV)
