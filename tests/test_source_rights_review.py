"""Conservative license-label routing tests and receipt integrity controls."""
from __future__ import annotations

import importlib.metadata
from email.message import Message
from pathlib import Path

import pytest

from quantai.research import source_rights_review as review

INV=review.inventory
REV="1"*40


@pytest.mark.parametrize("label,flag",[
    ("MIT","permissive_label_only"),("Apache 2.0","permissive_label_only"),
    ("LGPL-2.1-only","weak_copyleft_label_only"),("MPL-2.0","weak_copyleft_label_only"),
    ("GPL-2.0","strong_copyleft_label_only"),("GPL-3.0+","strong_copyleft_label_only"),
    ("AGPL-3.0","network_copyleft_label_only"),("AGPL-3.0-only","network_copyleft_label_only"),
    ("proprietary","proprietary_or_restricted_label_review"),("All rights reserved","proprietary_or_restricted_label_review"),
    ("UNLICENSED","explicit_no_license_label_review"),("CC-BY-NC-4.0","noncommercial_label_review"),
    ("CC0-1.0","public_domain_or_dedication_label_review"),("CC-BY-4.0","attribution_content_license_review"),
    ("BSD","family_unspecified_review"),
])
def test_recognized_distinct_labels(label,flag):
    result=review._evidence(label)
    assert result["state"]=="recognized_label"
    assert result["flags"]==[flag]


@pytest.mark.parametrize("label,state",[
    (None,"missing_label"),("unreported","missing_label"),("Unknown","missing_label"),
    ("private/custom path C:/Users/Secret/license.txt","unrecognized_label_review"),
    ("secret@example.test\nlicense text","unstructured_label_review"),
    ("x"*300,"unstructured_label_review"),("SEE LICENSE IN secret.txt","unrecognized_label_review"),
])
def test_unknown_raw_values_not_exported(label,state):
    result=review._evidence(label)
    assert result["state"]==state
    assert result["recognized_labels"]==result["flags"]==[]
    assert b"Secret" not in review.canonical(result)


def test_compound_routes_do_not_resolve_obligations():
    x=review._evidence("MIT OR AGPL-3.0-only")
    assert x["state"]=="compound_or_exception_review"
    assert x["flags"]==["network_copyleft_label_only","permissive_label_only"]
    y=review._evidence("Apache-2.0 WITH LLVM-exception AND LicenseRef-Unknown")
    assert y["state"]=="compound_unknown_atom_review"
    assert y["flags"]==["permissive_label_only"]
    assert "LicenseRef-Unknown" not in str(y)


def test_conflicting_labels_and_family_not_equated():
    x=review._summarize_evidence([review._evidence("MIT"),review._evidence("GPL-3.0-only")])
    assert x[0]=="multiple_label_metadata_review"
    y=review._classifier("License :: OSI Approved :: GNU General Public License v3 (GPLv3)")
    assert y["flags"]==["strong_copyleft_label_only"]


class Dist:
    def __init__(self,version,fields=()):
        self.version=version
        self._fields=fields

    @property
    def metadata(self):
        m=Message()
        for key,value in self._fields:
            m[key]=value
        return m


class NeverMetadata:
    version="1.0+local"
    @property
    def metadata(self):
        pytest.fail("nonexact metadata must not be consulted")


def components():
    def py(name,version):
        return {"bom-ref":"quantai:pypi:"+name+"@"+version,"name":name,"version":version}
    return {"components":[py("seen","1.0"),py("missing","1.0"),py("mismatch","2.0"),py("local","1.0"),
                          {"bom-ref":"quantai:npm:node_modules/pkg","name":"pkg","version":"1.0",
                           "properties":[{"name":"quantai:declared_license_metadata","value":"GPL-3.0-only"}]}]}


def dist(name):
    if name=="missing":
        raise importlib.metadata.PackageNotFoundError(name)
    if name=="seen":
        return Dist("1.0",[("License-Expression","MIT"),("License","secret@example.test\nsecret license text"),
                           ("Classifier","License :: OSI Approved :: MIT License"),("Author-email","ignored@example.test")])
    if name=="local":
        return NeverMetadata()
    return Dist("9.0",[("License","Proprietary")])


def test_exact_installed_vs_mismatch_missing_and_lock_metadata():
    rows=review._dependency_rows(components(),dist)
    lookup={r["name"]:r for r in rows}
    assert lookup["seen"]["metadata_source_status"]=="installed_exact_version_metadata"
    assert lookup["seen"]["routing_state"]=="mixed_recognized_unresolved_metadata_review"
    assert lookup["missing"]["metadata_source_status"]=="installed_distribution_missing"
    assert lookup["mismatch"]["routing_state"]=="exact_version_license_metadata_unavailable"
    assert lookup["mismatch"]["recognized_labels"]==[]
    assert lookup["local"]["metadata_source_status"]=="installed_nonexact_build_metadata_not_used"
    assert lookup["pkg"]["metadata_source_status"]=="declared_lock_license_metadata_only"
    assert lookup["pkg"]["recognized_label_flags"]==["strong_copyleft_label_only"]
    assert b"secret@example.test" not in review.canonical(rows)
    assert b"ignored@example.test" not in review.canonical(rows)


def test_root_label_is_not_root_file(monkeypatch,tmp_path):
    def blob(repo,revision,name):
        return b'[project]\nlicense={text="MIT"}\n' if name=="pyproject.toml" else b'{"private":true}'
    monkeypatch.setattr(review,"git_blob",blob)
    monkeypatch.setattr(review.release,"_batch_blobs",lambda repo,rows:{name:b"review required" for name in rows})
    missing=review._root(tmp_path,REV,{})
    assert missing["root_license_filename_status"]=="missing_root_license_file"
    assert missing["python_project_label"]["recognized_labels"]==["MIT"]
    present=review._root(tmp_path,REV,{"LICENSE.md":{},"NOTICE":{},"path/COPYING":{}})
    assert present["root_license_filename_status"]=="present_unreviewed"
    assert present["root_license_files"]==["LICENSE.md"]
    assert present["root_notice_files"]==["NOTICE"]


@pytest.fixture
def case(tmp_path,monkeypatch):
    p=tmp_path
    data=components()
    bom=p/"inventory.json"
    raw=INV.encode(data)
    bom.write_bytes(raw)
    pin=INV.sha(raw)
    source_policy=(Path(__file__).resolve().parents[1]/"reports/commercial_source_policy.json")
    policy_raw=source_policy.read_bytes()
    monkeypatch.setattr(review.release,"inspect_tree",lambda *args:{"README.md":{"oid":"1"*40,"bytes":10}})
    monkeypatch.setattr(INV,"build_inventory",lambda *args:data)
    monkeypatch.setattr(review,"git_blob",lambda *args:policy_raw if args[-1]=="reports/commercial_source_policy.json"
                        else b'[project]\nlicense={text="MIT"}\n' if args[-1]=="pyproject.toml" else b'{"private":true}')
    monkeypatch.setattr(review.release,"_batch_blobs",lambda *args:{})
    monkeypatch.setattr(review,"_dependency_rows",lambda bom:review_rows(bom))
    return p,(p/"repo",REV,bom,pin)


def review_rows(bom):
    # Deterministic synthetic labels for serialization tests; real collector tested above.
    return [{"ecosystem":"python","name":"private-package","declared_version":"1.0","installed_version":"1.0",
             "component_ref":"quantai:pypi:private-package@1.0","metadata_source_status":"installed_exact_version_metadata",
             "routing_state":"permissive_label_only","recognized_label_flags":["permissive_label_only"],
             "recognized_labels":["MIT"],"metadata_evidence":[]}]


def test_default_and_optin_exact_preview(case):
    p,args=case
    a,b,c=p/"a",p/"b",p/"c"
    first,second=review.create(a,*args),review.create(b,*args)
    assert first==second
    assert {f.name:f.read_bytes() for f in a.iterdir()}=={f.name:f.read_bytes() for f in b.iterdir()}
    assert review.verify(a,first["private_proof_sha256"],*args)==first
    assert not (a/review.DETAIL).exists()
    detailed=review.create(c,*args,include_private=True)
    assert (c/review.DETAIL).exists()
    assert b"private-package" in (c/review.DETAIL).read_bytes()
    assert review.verify(c,detailed["private_proof_sha256"],*args,include_private=True)==detailed
    for name in (review.SUMMARY,review.HTML):
        assert (a/name).read_bytes()==(c/name).read_bytes()
        assert b"private-package" not in (a/name).read_bytes()
        assert REV.encode() not in (a/name).read_bytes()
    with pytest.raises(ValueError):
        review.verify(c,detailed["private_proof_sha256"],*args)
    with pytest.raises(FileExistsError):
        review.create(a,*args)


@pytest.mark.parametrize("mutation",["extra","missing","summary","html","proof","resealed"])
def test_tamper(case,mutation):
    p,args=case
    out=p/"out"
    pin=review.create(out,*args)["private_proof_sha256"]
    if mutation=="extra":
        (out/"extra").write_bytes(b"x")
    elif mutation=="missing":
        (out/review.SUMMARY).unlink()
    elif mutation=="summary":
        (out/review.SUMMARY).write_bytes(b"{}")
    elif mutation=="html":
        (out/review.HTML).write_bytes(b"x")
    else:
        (out/review.PROOF).write_bytes(b"{}")
        if mutation=="resealed":
            pin=INV.sha(b"{}")
    with pytest.raises((ValueError,OSError)):
        review.verify(out,pin,*args)


def test_pinned_resealed_inventory_does_not_match_committed_sources(case):
    p,args=case
    args[2].write_bytes(b"{}")
    new=(*args[:3],INV.sha(b"{}"))
    with pytest.raises(ValueError):
        review.create(p/"out",*new)
    assert not (p/"out").exists()


def test_policy_changed_fails(case,monkeypatch):
    p,args=case
    original=review.git_blob
    monkeypatch.setattr(review,"git_blob",lambda *a:b"{}" if a[-1]=="reports/commercial_source_policy.json" else original(*a))
    with pytest.raises(ValueError):
        review.create(p/"out",*args)
    assert not (p/"out").exists()
