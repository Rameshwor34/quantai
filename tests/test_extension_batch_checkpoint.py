"""Bounded portable batch chunk/resume witnesses; no raw response persistence."""
from __future__ import annotations

import copy
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from quantai_api import consumer_batch as batch
from quantai_api import main, recipe_cli
from quantai_api.consumer_contract import admit_consumer
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.offline_client import ClientContractError
from quantai_api.recipe_document import draft_document


@pytest.fixture(scope="module")
def consumer():
    schema = main.app.openapi()
    inventory = contract_inventory(schema)
    return admit_consumer(canonical_json(schema), inventory, expected_sha256=inventory["canonical_schema_sha256"])


def docs(consumer):
    return [draft_document(consumer.admitted,spec) for spec in (
        {"method":"GET","route":"/runs","query":{"limit":2}},
        {"method":"GET","route":"/runs/{run_id}","path_params":{"run_id":"non-existent"}},
        {"method":"POST","route":"/mine/operating-cost","body":{"uptime":.8}},
        {"method":"POST","route":"/portfolio/forecast/export","body":{"returns_set":"multi_asset"}},
    )]


@pytest.fixture
def client(monkeypatch):
    def forbidden(*args,**kwargs):
        pytest.fail("external network request")
    monkeypatch.setattr(httpx.HTTPTransport,"handle_request",forbidden)
    with TestClient(main.app) as client:
        yield client


def test_resume_continue_exact_prefix_and_canonical_metadata(client,consumer,monkeypatch):
    manifest = batch.draft_batch(consumer,docs(consumer),policy="continue")
    actual = batch.execute_local_declared
    calls = []
    def spy(client, consumer, recipe):
        calls.append(recipe.recipe_sha256)
        return actual(client,consumer,recipe)
    monkeypatch.setattr(batch,"execute_local_declared",spy)
    first = batch.execute_batch_chunk(client,consumer,manifest,max_attempts=1)
    assert first["next_index"] == 1 and not first["complete"] and len(calls)==1
    receipt = first["outcomes"][0]["consumer_report"]["receipt"]
    assert receipt["response_bytes"] == 858
    assert receipt["response_sha256"] == "c3e6da78a4c3239e1a5fac5efb2b952ba77d2209d607e380d0aaade0f02a2b23"
    portable = json.loads(canonical_json(first))
    review = batch.review_checkpoint(consumer,manifest,portable)
    assert review["metadata_integrity_verified"] and not review["execution_authenticity_verified"]
    assert not review["raw_response_reverified"] and len(calls)==1
    with pytest.raises(ClientContractError):
        batch.finish_checkpoint(consumer,manifest,portable)
    second = batch.execute_batch_chunk(client,consumer,manifest,checkpoint=portable,max_attempts=1)
    assert second["next_index"]==2 and second["counts"]["verified_error"]==1 and len(calls)==2
    finished = batch.execute_batch_chunk(client,consumer,manifest,checkpoint=second,max_attempts=6)
    assert finished["complete"] and finished["counts"]=={
        "verified_success":3,"verified_error":1,"verification_failure":0,"skipped":0}
    assert finished["outcomes"][:2]==second["outcomes"] and len(calls)==len(set(calls))==4
    assert finished["outcomes"][2]["consumer_report"]["receipt"]["response_sha256"] ==         "13832fbb4ad3fa1188eb98d48b62e3fd503e0e2f5795c8233c4e728cdf8fabf8"
    report = batch.finish_checkpoint(consumer,manifest,finished)
    assert report["outcomes"] == finished["outcomes"]
    assert batch.verify_batch_report(consumer,manifest,report)["metadata_integrity_verified"]
    second["outcomes"][0]["index"] = 99
    assert finished["outcomes"][0]["index"] == 0  # independent saved checkpoint
    with pytest.raises(ClientContractError,match="completed"):
        batch.execute_batch_chunk(client,consumer,manifest,checkpoint=finished)
    assert len(calls)==4


def test_stop_failure_marks_suffix_skipped_without_execution(client,consumer,monkeypatch):
    manifest = batch.draft_batch(consumer,docs(consumer),policy="stop")
    actual = batch.execute_local_declared
    calls = []
    def spy(client,consumer,recipe):
        calls.append(recipe.recipe_sha256)
        return actual(client,consumer,recipe)
    monkeypatch.setattr(batch,"execute_local_declared",spy)
    first = batch.execute_batch_chunk(client,consumer,manifest)
    finished = batch.execute_batch_chunk(client,consumer,manifest,checkpoint=first,max_attempts=1)
    assert finished["complete"] and finished["attempted_count"]==2
    assert [row["state"] for row in finished["outcomes"]] == ["verified_success","verified_error","skipped","skipped"]
    assert len(calls)==2
    assert batch.finish_checkpoint(consumer,manifest,finished)["counts"]["skipped"]==2


@pytest.mark.parametrize("kind",["cursor","counts","manifest","digest","gap","receipt","state","foreign","extra"])
def test_tamper_preflight_no_execution(client,consumer,monkeypatch,kind):
    manifest = batch.draft_batch(consumer,docs(consumer),policy="continue")
    first = batch.execute_batch_chunk(client,consumer,manifest,max_attempts=2)
    bad = copy.deepcopy(first)
    if kind=="cursor":
        bad["next_index"]=3
    elif kind=="counts":
        bad["counts"]["verified_success"]=0
    elif kind=="manifest":
        bad["manifest_sha256"]="0"*64
    elif kind=="digest":
        bad["checkpoint_sha256"]="0"*64
    elif kind=="gap":
        bad["outcomes"].pop(0)
    elif kind=="receipt":
        bad["outcomes"][0]["consumer_report"]["receipt"]["response_sha256"]="0"*64
    elif kind=="state":
        bad["outcomes"][1]["state"]="skipped"
    elif kind=="foreign":
        manifest = batch.draft_batch(consumer,docs(consumer),policy="stop")
    else:
        bad["raw_response"]="not allowed"
    if kind not in ('digest','foreign'):
        bad['checkpoint_sha256'] = batch._sha({key:value for key,value in bad.items() if key!='checkpoint_sha256'})
    def no_call(*args):
        pytest.fail("tampered checkpoint attempted transport")
    monkeypatch.setattr(batch,"execute_local_declared",no_call)
    with pytest.raises(ClientContractError):
        batch.execute_batch_chunk(client,consumer,manifest,checkpoint=bad)


def test_conditional_lineage_survives_checkpoint_resume(client,consumer):
    manifest = batch.draft_batch(consumer,[docs(consumer)[0],docs(consumer)[2]],policy="stop")
    prior = batch.execute_batch(client,consumer,manifest)
    conditional = batch.prepare_conditional_batch(consumer,manifest,prior,[0])
    first = batch.execute_batch_chunk(client,consumer,conditional)
    result = first["outcomes"][0]["aggregate_result"]
    assert result["receipt"]["status_code"] == 304 and result["receipt"]["response_bytes"]==0
    assert result["effective_representation"]["bytes"]==858
    assert result["lineage"]["parent_result_sha256"]==prior["outcomes"][0]["aggregate_result"]["result_sha256"]
    terminal = batch.execute_batch_chunk(client,consumer,conditional,checkpoint=first)
    assert batch.finish_checkpoint(consumer,conditional,terminal)["counts"]["verified_success"]==2


@pytest.mark.parametrize("limit",[0,7,True,1.5])
def test_attempt_limit_validation(client,consumer,limit):
    with pytest.raises(ClientContractError):
        batch.execute_batch_chunk(client,consumer,batch.draft_batch(consumer,docs(consumer)),max_attempts=limit)


def test_cli_checkpoint_roundtrip(tmp_path,consumer,capsys):
    manifest = batch.draft_batch(consumer,[docs(consumer)[0],docs(consumer)[2]])
    path = tmp_path/"input.json"
    def invoke(name,data,*flags):
        path.write_text(json.dumps(data),encoding="utf-8")
        status = recipe_cli.main([name,"--input",str(path),*flags])
        captured = capsys.readouterr()
        return status,json.loads(captured.out) if captured.out else None
    initial = {"manifest":manifest}
    assert invoke("batch-checkpoint-execute",initial)[0]==2
    code,first = invoke("batch-checkpoint-execute",initial,"--execute-local","--max-attempts","1")
    assert code==0 and not first["complete"]
    envelope = initial|{"checkpoint":first}
    assert invoke("batch-checkpoint-review",envelope)[1]["metadata_integrity_verified"]
    assert invoke("batch-checkpoint-finish",envelope)[0]==2
    code,done = invoke("batch-checkpoint-execute",envelope,"--execute-local")
    assert code==0 and done["complete"]
    code,report = invoke("batch-checkpoint-finish",initial|{"checkpoint":done})
    assert code==0 and report["counts"]["verified_success"]==2
    assert invoke("batch-checkpoint-execute",initial|{"checkpoint":None},"--execute-local")[0]==2


def test_duplicate_reported_request_ids_rejected_even_if_metadata_rehashed(client,consumer):
    manifest = batch.draft_batch(consumer,[docs(consumer)[0],docs(consumer)[2]])
    checkpoint = batch.execute_batch_chunk(client,consumer,manifest,max_attempts=2)
    rows = copy.deepcopy(checkpoint["outcomes"])
    report = rows[1]["consumer_report"]
    receipt = report["receipt"]
    receipt["request_id"] = rows[0]["consumer_report"]["receipt"]["request_id"]
    report["consumer_report_sha256"] = batch._sha({key:value for key,value in report.items()
                                                   if key!="consumer_report_sha256"})
    rows[1]["aggregate_result"] = batch.aggregate_result(consumer.admitted,
        manifest["entries"][1]["document"],receipt)
    # Individually consistent receipts are still rejected if their claimed
    # distinct server attempts reuse the same reported correlation identity.
    assert len(batch._verify_outcomes(consumer,manifest,batch.verify_manifest(consumer,manifest),rows,complete=True))==2
    with pytest.raises(ClientContractError,match="duplicate reported"):
        batch._checkpoint(manifest,rows)
