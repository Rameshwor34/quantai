"""Generated exact local source chronology and hostile history controls."""
import json

import pytest
from test_release_test_handoff import chain as make_chain
from test_release_test_handoff import commit, git, write, write_json

from quantai.research import release_evidence_ledger as ledger
from quantai.research import release_test_handoff as h
from quantai.research.public_source_package import build_package
from quantai.research.validation_change_control import digest


@pytest.fixture
def history(tmp_path):
    first=make_chain.__wrapped__(tmp_path)
    repo, rev, _, _, _, evidence, pins, platform=first
    first_path=tmp_path/"handoff1.json"
    first_path.write_bytes(h.review(*first))
    write(repo,"README.md",b"changed source documentation")
    second_rev=commit(repo,"generated successor")
    archive=tmp_path/"source2.zip"
    manifest=build_package(repo,second_rev,archive)
    second_evidence=tmp_path/"evidence2"
    second_evidence.mkdir()
    new_pins={}
    for scope in ("unit","leakage"):
        xml=second_evidence/f"{scope}.xml"
        xml.write_bytes((evidence/f"{scope}.xml").read_bytes())
        new_pins[f"{scope}_xml"]=digest(xml.read_bytes())
        # Existing selection captures collection identities, not source-dependent
        # hash changes. Reproduce the exact producer for the fixture node list.
        nodes=["tests/test_private_example.py::test_generated_example",
               "tests/test_extension_store_content.py::test_links_rejected_and_optional_absence"] if scope=="unit" else [
               f"tests/leakage/test_generated.py::test_{i:02d}" for i in range(26)]
        new_pins[f"{scope}_selection"]=write_json(second_evidence/f"{scope}-selection.json",
                                h.selection.selection_document(repo,second_rev,scope,nodes))
    v=h.validation.produce_receipt(repo,second_rev,second_evidence/"unit.xml",second_evidence/"leakage.xml",profile="full-ci")
    new_pins["validation"]=write_json(second_evidence/"validation.json",v)
    selection=h.selection.reconcile_selection(second_evidence/"validation.json",second_evidence/"unit-selection.json",
        second_evidence/"leakage-selection.json",second_evidence/"unit.xml",second_evidence/"leakage.xml",
        expected_validation_sha256=new_pins["validation"])
    new_pins["reconciliation"]=write_json(second_evidence/"selection-reconciliation.json",selection)
    skip=h.skips.admit_skips(second_evidence/"validation.json",second_evidence/"selection-reconciliation.json",
        second_evidence/"unit.xml",second_evidence/"leakage.xml",platform=platform,
        expected_validation_sha256=new_pins["validation"],expected_selection_sha256=new_pins["reconciliation"])
    new_pins["skip_policy"]=write_json(second_evidence/"skip-policy.json",skip)
    second=(repo,second_rev,archive,digest(archive.read_bytes()),manifest["source_inventory_sha256"],
            second_evidence,new_pins,platform)
    second_path=tmp_path/"handoff2.json"
    second_path.write_bytes(h.review(*second))
    def row(args,path):
        _, revision, arc, arc_sha, inventory, ev, evidence_pins, runner=args
        return {"revision":revision,"archive":arc.name,"archive_sha256":arc_sha,"inventory_sha256":inventory,
                "evidence_dir":ev.name,"evidence_pins":evidence_pins,"platform":runner,"handoff":path.name,
                "handoff_sha256":digest(path.read_bytes())}
    rows=[row(first,first_path),row(second,second_path)]
    return repo,tmp_path,rows


def recipe(base,rows,name="recipe.json"):
    path=base/name
    return path,write_json(path,{"schema":ledger.RECIPE,"entries":rows})


def test_exact_append(history):
    repo,base,rows=history
    prior=ledger.build(repo,base,*recipe(base,rows[:1]))
    path=base/"prior.json"
    ledger.persist(path,prior)
    args=(repo,base,*recipe(base,rows))
    opts={"predecessor":path,"predecessor_pin":digest(prior)}
    result=ledger.build(*args,**opts)
    assert result==ledger.build(*args,**opts)
    doc=json.loads(result)
    assert doc["entries"][0]==json.loads(prior)["entries"][0]
    assert doc["entries"][1]["previous_entry_sha256"]==doc["entries"][0]["entry_sha256"]
    assert doc["entries"][1]["linear_ancestry_from_prior"]["commit_count"]==1
    assert doc["entries"][0]["evidence_role_pins"]["unit_xml"]==doc["entries"][1]["evidence_role_pins"]["unit_xml"]
    assert not any(doc["assertions"].values()) and b"PRIVATE_TRACE_SENTINEL" not in result
    out=base/"ledger.json"
    ledger.persist(out,result)
    assert ledger.verify(*args,out,digest(result),**opts)["verified"]
    with pytest.raises((OSError,ValueError)):
        ledger.persist(out,result)
    with pytest.raises(ValueError,match="predecessor"):
        ledger.build(*args,predecessor=out,predecessor_pin=digest(result))


@pytest.mark.parametrize("mutation",["duplicate","reverse","wrong_pin","escape","unapproved_genesis"])
def test_hostile(history,mutation):
    repo,base,rows=history
    prior=ledger.build(repo,base,*recipe(base,rows[:1]))
    path=base/"prior.json"
    path.write_bytes(prior)
    if mutation=="duplicate":
        rows=rows[:1]*2
    elif mutation=="reverse":
        rows.reverse()
    elif mutation=="wrong_pin":
        rows[1]["handoff_sha256"]="f"*64
    elif mutation=="escape":
        rows[1]["archive"]="../source2.zip"
    opts={} if mutation=="unapproved_genesis" else {"predecessor":path,"predecessor_pin":digest(prior)}
    with pytest.raises(ValueError):
        ledger.build(repo,base,*recipe(base,rows),**opts)


def test_divergent_lineage(history):
    repo,base,rows=history
    git(repo,"checkout","--detach",rows[0]["revision"])
    write(repo,"README.md",b"divergent peer")
    fork=commit(repo,"divergent generated peer")
    with pytest.raises(ValueError,match="nonlinear"):
        ledger._ancestry(repo,rows[1]["revision"],fork)
    with pytest.raises(ValueError,match="bounded"):
        ledger._ancestry(repo,rows[1]["revision"],rows[0]["revision"])
