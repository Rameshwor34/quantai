"""Effective recipe identity and comparison with exact legacy receipt preservation."""
from __future__ import annotations

import copy
import json

import pytest
from fastapi.testclient import TestClient

from quantai_api import consumer_batch as batch
from quantai_api import main, recipe_cli
from quantai_api.consumer_contract import admit_consumer, execute_local_declared
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.offline_client import _GETS, _POSTS, ClientContractError
from quantai_api.recipe_document import conditional_document, draft_document, import_document
from quantai_api.result_document import (
    aggregate_result,
    compare_equivalent_results,
    compare_results,
    verify_result,
)
from quantai_api.semantic_recipe import effective_fingerprint, recipe_equivalence


@pytest.fixture(scope="module")
def consumer():
    schema = main.app.openapi()
    inventory = contract_inventory(schema)
    return admit_consumer(canonical_json(schema),inventory,expected_sha256=inventory["canonical_schema_sha256"])


def doc(consumer,method,route,**kwargs):
    return draft_document(consumer.admitted,{"method":method,"route":route,**kwargs})


def identity(consumer,document):
    return effective_fingerprint(import_document(consumer.admitted,document))


def entry(client,consumer,document,parent=None):
    report = execute_local_declared(client,consumer,import_document(consumer.admitted,document))
    kwargs = {} if parent is None else {"parent_document":parent["document"],"parent_result":parent["result"]}
    return {"document":document,"result":aggregate_result(consumer.admitted,document,report["receipt"],**kwargs),**kwargs}


@pytest.mark.parametrize("method,route,left,right",[
    ("GET","/runs",{"query":{"splitter":"pwf"}},{"query":{"splitter":"purged_walk_forward","offset":0,"limit":50}}),
    ("POST","/runs",{"body":{"universe":"crypto","model":"ridge"}},
     {"body":{"universe":"crypto","model":"ridge","splitter":"purged_walk_forward","seed":42,"cost_bps":5}}),
    ("POST","/mine/operating-cost",{"body":{}},{"body":{"uptime":1.0,"tariff":.06,"rig":"s21_pro"}}),
])
def test_effective_vs_wire_and_existing_result_integrity(consumer,method,route,left,right):
    a,b = doc(consumer,method,route,**left),doc(consumer,method,route,**right)
    assert a["recipe_sha256"] != b["recipe_sha256"]
    assert identity(consumer,a)==identity(consumer,b)
    review=recipe_equivalence(consumer.admitted,a,b)
    assert review["same_effective_inputs"] and not review["same_exact_recipe"]
    assert review["same_conditional_precondition"]
    assert "uptime" not in json.dumps(review)
    with TestClient(main.app) as client:
        ar,br=entry(client,consumer,a),entry(client,consumer,b)
    with pytest.raises(ClientContractError,match="incompatible"):
        compare_results(consumer.admitted,ar,br)
    comparison=compare_equivalent_results(consumer.admitted,ar,br)
    assert comparison["representation_digest_match"] and not comparison["numeric_outcome_comparison_available"]
    assert comparison["exact_recipe_digests"]==[a["recipe_sha256"],b["recipe_sha256"]]
    assert verify_result(consumer.admitted,a,ar["result"])==ar["result"]


def test_actual_catalogue_conditional_equivalence_preserves_lineage(consumer):
    a=doc(consumer,"GET","/runs",query={"limit":2})
    b=doc(consumer,"GET","/runs",query={"limit":2,"offset":0})
    with TestClient(main.app) as client:
        original=entry(client,consumer,a)
        prior=entry(client,consumer,b)
        conditional=conditional_document(consumer.admitted,b,prior["result"]["receipt"])
        unchanged=entry(client,consumer,conditional,parent=prior)
    comparison=compare_equivalent_results(consumer.admitted,original,unchanged)
    assert comparison["status_codes"]==[200,304]
    assert comparison["representation_digest_match"] and comparison["representation_bytes"]==[858,858]
    assert comparison["transmitted_bytes"]==[858,0]
    assert original["result"]["receipt"]["response_sha256"]=="c3e6da78a4c3239e1a5fac5efb2b952ba77d2209d607e380d0aaade0f02a2b23"
    assert not recipe_equivalence(consumer.admitted,a,conditional)["same_conditional_precondition"]


def test_meaningful_sensitivity_override_omission_preserved(consumer):
    # Both requests have valid nonempty variants. Explicit null resets subsidy
    # rather than inheriting the baseline subsidy.
    a=doc(consumer,"POST","/mine/sensitivity",body={"baseline":{"subsidy":1.0},"variants":{"case":{"tariff":.07}}})
    b=doc(consumer,"POST","/mine/sensitivity",body={"baseline":{"subsidy":1.0},"variants":{"case":{"tariff":.07,"subsidy":None}}})
    assert identity(consumer,a)!=identity(consumer,b)
    c=doc(consumer,"POST","/mine/sensitivity",body={"baseline":{"subsidy":1.0,"seed":42},"variants":{"case":{"tariff":.07}}})
    assert identity(consumer,a)==identity(consumer,c)


@pytest.mark.parametrize("method,route,left,right",[
    ("POST","/mine/simulate",{"body":{"seed":42}},{"body":{"seed":43}}),
    ("GET","/runs",{"query":{"limit":1}},{"query":{"limit":2}}),
    ("POST","/execution/capacity",{"body":{"returns_set":"crypto_majors","participation_limits":[.01,.05]}},
     {"body":{"returns_set":"crypto_majors","participation_limits":[.05,.01]}}),
    ("GET","/runs/{run_id}",{"path_params":{"run_id":"run-a"}},{"path_params":{"run_id":"run-b"}}),
])
def test_distinct_effective_inputs(consumer,method,route,left,right):
    a,b=doc(consumer,method,route,**left),doc(consumer,method,route,**right)
    assert not recipe_equivalence(consumer.admitted,a,b)["same_effective_inputs"]


def test_new_batch_dedup_legacy_manifest_compatibility(consumer):
    a=doc(consumer,"GET","/runs",query={"limit":2})
    b=doc(consumer,"GET","/runs",query={"limit":2,"offset":0})
    with pytest.raises(ClientContractError,match="duplicate effective"):
        batch.draft_batch(consumer,[a,b])
    # Rebuild a valid pre-change v1 manifest exactly via its historic internal
    # constructor. It remains reviewable/valid; no migration or replay forced.
    legacy=batch._manifest(consumer,[{"document":a},{"document":b}],"stop")
    assert len(batch.verify_manifest(consumer,legacy))==2
    review=batch.review_effective_batch(consumer,legacy)
    assert review["effective_input_count"]==1 and review["duplicate_groups"][0]["indexes"]==[0,1]
    assert batch.review_batch(consumer,legacy)["manifest_sha256"]==legacy["manifest_sha256"]


def test_all_admitted_routes_have_effective_normalization(consumer):
    panel={"returns_set":"crypto_majors"}
    scenario={"tariff":[{"effective":"2025-01-01","usd_kwh":.06}]}
    witness={"start":"2025-01-01","days":2,"paths":1}
    post={
        "/runs":{"universe":"crypto","model":"ridge"}, "/portfolio/optimise":panel,
        "/mine/simulate":{}, "/portfolio/forecast":panel,"/portfolio/forecast/bootstrap":panel,
        "/portfolio/drawdowns":panel,"/portfolio/forecast/export":panel,"/mine/operating-cost":{},
        "/mine/sensitivity":{"variants":{"a":{"tariff":.07}}},"/portfolio/tail-compare":panel,
        "/portfolio/coverage-stress":panel|{"shocks":{"a":{"CRY00":.1}}},"/execution/capacity":panel,
        "/mine/economics":{"witness":witness,"scenario":scenario},
        "/mine/economics/compare":{"witness":witness,"baseline":scenario,"variant":scenario},
        "/mine/economics/export":{"witness":witness,"baseline":scenario,"variant":scenario},
    }
    assert set(post)==set(_POSTS)
    hashes=[]
    for route,body in post.items():
        hashes.append(identity(consumer,doc(consumer,"POST",route,body=body)))
    for route in _GETS:
        args={"path_params":{"run_id":"run-a"}} if route=="/runs/{run_id}" else              {"query":{"left":"run-a","right":"run-b"}} if route=="/runs/compare" else {}
        hashes.append(identity(consumer,doc(consumer,"GET",route,**args)))
    assert len(hashes)==len(set(hashes))==29


def test_invalid_document_and_incompatible_results_rejected(consumer):
    a=doc(consumer,"GET","/runs",query={"limit":1})
    b=doc(consumer,"GET","/runs",query={"limit":2})
    tampered=copy.deepcopy(a)
    tampered["recipe_sha256"]="0"*64
    with pytest.raises(ClientContractError):
        recipe_equivalence(consumer.admitted,tampered,b)
    with TestClient(main.app) as client:
        ar,br=entry(client,consumer,a),entry(client,consumer,b)
    with pytest.raises(ClientContractError,match="different effective"):
        compare_equivalent_results(consumer.admitted,ar,br)


def test_cli_review_and_equivalent_result_comparison(consumer,tmp_path,capsys):
    a=doc(consumer,"POST","/mine/operating-cost",body={"uptime":.8})
    b=doc(consumer,"POST","/mine/operating-cost",body={"uptime":.8,"tariff":.06})
    path=tmp_path/"input.json"
    def invoke(command,data):
        path.write_text(json.dumps(data),encoding="utf-8")
        assert recipe_cli.main([command,"--input",str(path)])==0
        return json.loads(capsys.readouterr().out)
    assert invoke("recipe-equivalence",{"left":a,"right":b})["same_effective_inputs"]
    with TestClient(main.app) as client:
        ar,br=entry(client,consumer,a),entry(client,consumer,b)
    result=invoke("compare-equivalent-results",{"left":ar,"right":br})
    assert result["representation_digest_match"]
    assert ar["result"]["receipt"]["response_sha256"]=="13832fbb4ad3fa1188eb98d48b62e3fd503e0e2f5795c8233c4e728cdf8fabf8"
    legacy=batch._manifest(consumer,[{"document":a},{"document":b}],"stop")
    assert invoke("batch-effective-review",legacy)["effective_input_count"]==1
