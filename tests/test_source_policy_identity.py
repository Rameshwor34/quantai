"""Exact reviewed policy identity at direct and file-backed assessment boundaries."""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from quantai.research import commercial_sources as c

POLICY=Path(__file__).resolve().parents[1]/"reports/commercial_source_policy.json"
GRAPH={"out":("binance-vision",),"binance-vision":()}


def test_registered_raw_and_canonical_identity():
    raw=POLICY.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==c.POLICY_SHA256
    policy=c.load_policy(POLICY)
    assert hashlib.sha256(c._canonical_policy(policy)).hexdigest()==c.POLICY_CONTENT_SHA256
    assert not c.assess_lineage(policy,GRAPH,"out")["synthetic_demo_candidate_only"]
    direct=json.loads(raw)
    assert c.assess_lineage(direct,GRAPH,"out")==c.assess_lineage(policy,GRAPH,"out")


@pytest.mark.parametrize("mutation",[
    lambda p:p["sources"][2].update({"class":"synthetic-fixture"}),
    lambda p:p["sources"].append(copy.deepcopy(p["sources"][2])),
    lambda p:p["sources"].pop(2),
    lambda p:p["sources"].reverse(),
    lambda p:p["sources"][2].update({"reason":"false synthetic label"}),
    lambda p:p.update(scope="other policy"),
])
def test_mutated_loaded_policy_direct_refusal(mutation):
    policy=c.load_policy(POLICY)
    mutation(policy)
    with pytest.raises(ValueError):
        c.assess_lineage(policy,GRAPH,"out")


def test_caller_pin_is_not_registered_identity(tmp_path):
    policy=c.load_policy(POLICY)
    next(r for r in policy["sources"] if r["id"]=="binance-vision")["class"]="synthetic-fixture"
    raw=json.dumps(policy,sort_keys=True).encode()
    path=tmp_path/"alternate.json"
    path.write_bytes(raw)
    inspected=c.load_policy(path,hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError,match="registered source policy content identity"):
        c.assess_lineage(inspected,GRAPH,"out")


def test_same_semantics_independently_pinned_reformat(tmp_path):
    policy=c.load_policy(POLICY)
    raw=json.dumps(policy,sort_keys=True,separators=(",",":")).encode()
    path=tmp_path/"reformatted.json"
    path.write_bytes(raw)
    assert hashlib.sha256(raw).hexdigest()!=c.POLICY_SHA256
    with pytest.raises(ValueError,match="digest mismatch"):
        c.load_policy(path)
    loaded=c.load_policy(path,hashlib.sha256(raw).hexdigest())
    assert c.assess_lineage(loaded,GRAPH,"out")==c.assess_lineage(policy,GRAPH,"out")


def test_bounded_raw_and_direct_policy(tmp_path):
    policy=c.load_policy(POLICY)
    policy["scope"]="x"*2049
    with pytest.raises(ValueError):
        c.assess_lineage(policy,GRAPH,"out")
    path=tmp_path/"oversize.json"
    raw=b"x"*(c.MAX_POLICY+1)
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        c.load_policy(path,hashlib.sha256(raw).hexdigest())


def test_registered_synthetic_still_only_demo_candidate():
    policy=c.load_policy(POLICY)
    output=c.assess_lineage(policy,{"x":("synthetic-fixture",),"synthetic-fixture":()},"x")
    assert output["synthetic_demo_candidate_only"] and not output["commercial_release_cleared"]
    mixed=c.assess_lineage(policy,{"x":("synthetic-fixture","customer-authorized-data"),"synthetic-fixture":(),
                                   "customer-authorized-data":()},"x")
    assert not mixed["synthetic_demo_candidate_only"] and not mixed["commercial_release_cleared"]
