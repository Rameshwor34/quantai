"""Exact documentary lineage and claim-class boundaries, not scientific validation."""
import copy
import json
from pathlib import Path

import pytest

from quantai.research import claim_ledger
from quantai.research.claim_ledger import build_registry, encode, sha, verify_registry

ROOT=Path(__file__).resolve().parents[1]
REV="5b7fc2014c80706a5cd532f3ef6e3a76bdd6352d"
FILE=ROOT/"reports/research_claim_registry.json"
FILE_SHA="ab79b8b3932817b0427c29489dd1709545e949f9eb2657ed0eb16e7cd75ff2ae"


def test_exact_actual_source_ledger_and_evidence_class_separation():
    r=verify_registry(ROOT,FILE,FILE_SHA)
    assert r["verified_documentary_lineage"] and r["claims"]==21 and r["source_paths"]==10
    assert len(r["classes"])==8
    value=build_registry(ROOT,REV)
    assert encode(value)==FILE.read_bytes()
    rows={x["id"]:x for x in value["claims"]}
    assert rows["historical-real"]["evidence_class"]=="historical_real_snapshot"
    assert rows["equity-synthetic-replay"]["evidence_class"]=="corrected_synthetic_reopened"
    assert rows["real-graph-corrected"]["evidence_class"]=="corrected_registered_real_replay"
    assert rows["portable-release"]["evidence_class"]=="engineering_verification"
    assert "not operational AML" in rows["real-graph-corrected"]["limit"]


@pytest.mark.parametrize("field,new",[("evidence_class","corrected_registered_real_replay"),("summary","guaranteed prospective performance"),("limit","no limitations"),("source_blob_sha256","f"*64)])
def test_resealed_changed_documentary_claim_refused(tmp_path,field,new):
    value=json.loads(FILE.read_bytes())
    value["claims"][0][field]=new
    value["content_sha256"]=sha(encode({k:v for k,v in value.items() if k!="content_sha256"}))
    p=tmp_path/"changed.json"
    p.write_bytes(encode(value))
    with pytest.raises(ValueError,match="exact source"):
        verify_registry(ROOT,p,sha(p.read_bytes()))


def test_anchor_position_tamper_refused(tmp_path):
    value=copy.deepcopy(json.loads(FILE.read_bytes()))
    value["claims"][0]["anchors"][0]["line"]+=1
    value["content_sha256"]=sha(encode({k:v for k,v in value.items() if k!="content_sha256"}))
    p=tmp_path/"bad.json"
    p.write_bytes(encode(value))
    with pytest.raises(ValueError,match="exact source"):
        verify_registry(ROOT,p,sha(p.read_bytes()))


@pytest.mark.parametrize("needle",["impossible intentionally absent anchor", "| M"])
def test_missing_or_ambiguous_source_anchor_fails_closed(monkeypatch,needle):
    monkeypatch.setattr(claim_ledger,"CLAIMS",(("test","synthetic_methodology","reports/extension_600_milestones.md",(needle,),"fixture","fixture"),))
    with pytest.raises(ValueError,match="missing or ambiguous"):
        build_registry(ROOT,REV)


def test_pinned_digest_required():
    with pytest.raises(ValueError,match="independently pinned"):
        verify_registry(ROOT,FILE,"0"*64)
