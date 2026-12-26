"""Local generated package/test-chain fixtures and exact misleading-release refusals."""
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from quantai.research import release_test_handoff as h
from quantai.research.evidence_bundle import FIXED_DOCS
from quantai.research.public_source_package import (
    _open_verified,
    build_package,
    canonical,
    sha,
    write_package,
)
from quantai.research.validation_change_control import digest


def git(repo,*args):
    return subprocess.run(["git",*args],cwd=repo,check=True,capture_output=True,timeout=20).stdout


def write(repo,name,raw):
    path=repo/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(raw)
    return path


def commit(repo,label):
    git(repo,"add","-A")
    git(repo,"-c","user.name=Generated fixture","-c","user.email=generated@example.invalid","commit","-m",label)
    return git(repo,"rev-parse","HEAD").decode().strip()


def write_json(path,doc):
    path.write_bytes(json.dumps(doc,sort_keys=True,indent=2).encode()+b"\n")
    return digest(path.read_bytes())


@pytest.fixture
def chain(tmp_path):
    # Genuine local Git commits and actual existing receipt producers, but
    # intentionally generated XML, not claimed actual test execution.
    repo=tmp_path/"repo"
    repo.mkdir()
    git(repo,"init","-q")
    git(repo,"config","core.autocrlf","false")
    for name in FIXED_DOCS|{"pyproject.toml"}:
        write(repo,name,b"generated controlled source")
    for name,module in h.CHECKERS.items():
        write(repo,name,Path(module.__file__).read_bytes().replace(b"\r\n",b"\n"))
    raw=b'{"synthetic":true}'
    write(repo,"apps/web/public/data/index.json",raw)
    entries={"index.json":{"sha256":digest(raw),"bytes":len(raw)}}
    write(repo,"reports/public_artifact_receipt.json",canonical(
        {"files":entries,"file_count":1,"snapshot_sha256":sha(canonical(entries))}))
    revision=commit(repo,"generated source")
    archive=tmp_path/"source.zip"
    manifest=build_package(repo,revision,archive)
    evidence=tmp_path/"prior-reported-evidence"
    evidence.mkdir()
    pins={}
    unit_nodes=["tests/test_private_example.py::test_generated_example",
                "tests/test_extension_store_content.py::test_links_rejected_and_optional_absence"]
    leakage_nodes=[f"tests/leakage/test_generated.py::test_{i:02d}" for i in range(26)]
    for profile,nodes in (("unit",unit_nodes),("leakage",leakage_nodes)):
        root=ET.Element("testsuites")
        suite=ET.SubElement(root,"testsuite",tests=str(len(nodes)),failures="0",errors="0",
                          skipped="1" if profile=="unit" else "0",time="1")
        for index,node in enumerate(nodes):
            cls,name=h.selection.test_identity(node,profile)
            case=ET.SubElement(suite,"testcase",classname=cls,name=name)
            if profile=="unit" and index==1:
                reason=h.skips.POLICY[(cls,name)][0]
                ET.SubElement(case,"skipped",type="pytest.skip",message=reason).text="PRIVATE_TRACE_SENTINEL"
        xml=evidence/f"{profile}.xml"
        ET.ElementTree(root).write(xml,encoding="utf-8")
        pins[f"{profile}_xml"]=digest(xml.read_bytes())
        selected=h.selection.selection_document(repo,revision,profile,nodes)
        pins[f"{profile}_selection"]=write_json(evidence/f"{profile}-selection.json",selected)
    v=h.validation.produce_receipt(repo,revision,evidence/"unit.xml",evidence/"leakage.xml",profile="full-ci")
    pins["validation"]=write_json(evidence/"validation.json",v)
    s=h.selection.reconcile_selection(evidence/"validation.json",evidence/"unit-selection.json",
                                     evidence/"leakage-selection.json",evidence/"unit.xml",evidence/"leakage.xml",
                                     expected_validation_sha256=pins["validation"])
    pins["reconciliation"]=write_json(evidence/"selection-reconciliation.json",s)
    skip=h.skips.admit_skips(evidence/"validation.json",evidence/"selection-reconciliation.json",evidence/"unit.xml",
                           evidence/"leakage.xml",platform="win32",expected_validation_sha256=pins["validation"],
                           expected_selection_sha256=pins["reconciliation"])
    pins["skip_policy"]=write_json(evidence/"skip-policy.json",skip)
    return (repo,revision,archive,digest(archive.read_bytes()),manifest["source_inventory_sha256"],evidence,pins,"win32")


def test_exact_committed_package_and_chain_replay(chain,tmp_path):
    raw=h.review(*chain)
    assert raw==h.review(*chain)
    doc=json.loads(raw)
    assert doc["tested_revision"]==chain[1]
    assert doc["reported_tests"]==28 and doc["reported_passed"]==27
    assert doc["admitted_skips_not_passes"]==1 and doc["mandatory_leakage_skips"]==0
    assert doc["reported_suites"]["leakage"]["passed"]==26
    assert doc["full_release_validation_required"] and not any(doc["assertions"].values())
    for hidden in (b"PRIVATE_TRACE_SENTINEL",b"test_generated_example",b"test_links_rejected",b"test_00",b"prior-reported-evidence"):
        assert hidden not in raw
    out=tmp_path/"handoff.json"
    h.persist(out,raw)
    assert h.verify(*chain,out,digest(raw))["verified"]
    with pytest.raises((OSError,ValueError)):
        h.persist(out,raw)


def test_stale_test_revision_not_current_docs_package(chain,tmp_path):
    repo=chain[0]
    write(repo,"README.md",b"new docs")
    new_rev=commit(repo,"docs only")
    archive=tmp_path/"new-source.zip"
    m=build_package(repo,new_rev,archive)
    newer=(repo,new_rev,archive,digest(archive.read_bytes()),m["source_inventory_sha256"],*chain[5:])
    with pytest.raises(ValueError,match="revision/profile/platform"):
        h.review(*newer)


def test_self_consistent_archive_with_falsely_reused_revision_refused(chain,tmp_path):
    repo,revision,archive,archive_pin,_,*rest=chain
    manifest,files=_open_verified(archive,archive_pin)
    files["README.md"]=b"modified but resealed"
    modes={name:row["mode"] for name,row in manifest["source_entries"].items()}
    forged=tmp_path/"resealed.zip"
    m=write_package(forged,revision,files,modes)
    with pytest.raises(ValueError,match="committed source"):
        h.review(repo,revision,forged,digest(forged.read_bytes()),m["source_inventory_sha256"],*rest)


@pytest.mark.parametrize(("role","field","replacement"), [
    ("validation","scope","resealed arbitrary scope"),
    ("reconciliation","scope","resealed selection scope"),
    ("skip_policy","scope","resealed skip scope"),
    ("validation","declared_profile","targeted-smoke"),
    ("skip_policy","declared_platform","linux"),
])
def test_resealed_aggregate_receipt_refused(chain,role,field,replacement):
    args=list(chain)
    pins=args[6].copy()
    path=args[5]/h.ROLES[role][0]
    body=json.loads(path.read_bytes())
    del body["content_sha256"]
    body[field]=replacement
    changed={**body,"content_sha256":h.selection.digest(body)}
    pins[role]=write_json(path,changed)
    args[6]=pins
    with pytest.raises(ValueError):
        h.review(*args)


def test_input_pins_wrong_platform_and_missing_role(chain):
    args=list(chain)
    pins=args[6].copy()
    pins["unit_xml"]="0"*64
    args[6]=pins
    with pytest.raises(ValueError):
        h.review(*args)
    with pytest.raises(ValueError):
        h.review(*chain[:-1],"linux")
    pins=chain[6].copy()
    del pins["leakage_selection"]
    args[6]=pins
    with pytest.raises(ValueError):
        h.review(*args)


def test_resealed_source_xml_does_not_match_prior_chain(chain):
    args=list(chain)
    pins=args[6].copy()
    path=args[5]/"unit.xml"
    path.write_bytes(path.read_bytes().replace(b"test_generated_example",b"test_unrelated_example"))
    pins["unit_xml"]=digest(path.read_bytes())
    args[6]=pins
    with pytest.raises(ValueError,match="validation receipt differs"):
        h.review(*args)


def test_checker_drift_is_not_historical_verification(chain,tmp_path,monkeypatch):
    changed=tmp_path/"changed_checker.py"
    changed.write_bytes(Path(h.validation.__file__).read_bytes()+b"\\n# changed")
    monkeypatch.setattr(h.validation,"__file__",str(changed))
    with pytest.raises(ValueError,match="checker differs"):
        h.review(*chain)
