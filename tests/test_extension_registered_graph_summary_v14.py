"""Independent arithmetic and trust-boundary tests for the public graph summary."""
import copy
import json
from pathlib import Path

import pytest

from quantai.research.evidence_bundle import REGISTERED_GRAPH_SUMMARY, _manifest, allowed_path
from quantai.research.registered_graph_summary import (
    MODELS,
    build_summary,
    canonical,
    read_pinned,
    sha,
    validate_summary,
)

ROOT=Path(__file__).resolve().parents[1]
PUBLIC_SHA="f8f948f786ffddf24a85958f932f2c6161e834bc75f43d41874539613af82460"


@pytest.fixture
def summary():
    return read_pinned(ROOT/REGISTERED_GRAPH_SUMMARY,PUBLIC_SHA)


def reseal(value):
    value["content_sha256"]=sha(canonical({k:v for k,v in value.items() if k!="content_sha256"}))
    return value


def test_actual_published_summary_known_support_and_registered_arithmetic(summary):
    r=validate_summary(summary)
    assert r["registered_pairs"]==30
    assert r["known_support"]["pooled"]=={"n":16670,"n_illicit":1083}
    assert r["known_support"]["post_drift"]=={"n":6687,"n_illicit":169}
    assert r["h3"]["pooled"]["gap_mean"]==pytest.approx(-.2989998059399777)
    assert r["h3"]["post_drift"]["gap_mean"]==pytest.approx(.00007984823147849166)
    assert not any(row["rejected_h3"] for row in r["h3"].values())
    assert summary["model_mean_f1_ranked_pooled"][0]["model"]=="lightgbm"
    assert summary["model_mean_f1_ranked_pooled"][0]["pooled_mean_f1"]==pytest.approx(.7726992237624819)
    assert allowed_path(REGISTERED_GRAPH_SUMMARY)
    assert not allowed_path("reports/raw_graph_scores.json")


@pytest.mark.parametrize("tamper,match",[
    (lambda x:x["h3"]["pooled"].update(gap_mean=.1),"H3 arithmetic"),
    (lambda x:x["h3"]["post_drift"].update(rejected_h3=True),"H3 decision"),
    (lambda x:x["per_seed_f1"]["pooled"]["gcn"].pop("0"),"seed grid"),
    (lambda x:x["known_support"]["post_drift"].update(n=1),"both classes"),
    (lambda x:x["model_mean_f1_ranked_pooled"][0].update(pooled_mean_f1=.1),"ranked model arithmetic"),
    (lambda x:x.update(raw_scores=[.5]),"unexpected public summary"),
])
def test_resealed_tampering_refused(summary,tamper,match):
    tamper(summary)
    with pytest.raises(ValueError,match=match):
        validate_summary(reseal(summary))


def fixture_inputs(summary,tmp_path):
    # Explicitly synthetic reconstruction of two aggregate structures ONLY, using
    # the public per-seed witness as test values; not an alternate real replay.
    aggregation={"h3":summary["h3"],"leaderboard":[{"model":r["model"],"f1_illicit":r["pooled_mean_f1"],"f1_post_drift":r["post_drift_mean_f1"]}
                 for r in summary["model_mean_f1_ranked_pooled"]]}
    for window,field in (("pooled","per_model_seed"),("post_drift","per_model_seed_post_drift")):
        aggregation[field]={m:{s:{"f1_illicit":v,**summary["known_support"][window]} for s,v in ms.items()}
                            for m,ms in summary["per_seed_f1"][window].items()}
    final={"complete":True,"decision_valid":True,"completed_pairs":30,"planned_pairs":30,
           "consolidated":aggregation,"manifest":{"protocol":{"models":list(MODELS),"default_seeds":list(range(5)),
           "train_steps":[1,34],"test_steps":[35,49],"drift_step":43,"threshold":.5,"primary_metric":"illicit F1"},
           "graph_summary":summary["graph_counts"]|{"name":"elliptic"},"known_class_support":summary["known_support"],
           "graph_sha256":"1"*64,"implementation":{"source_sha256":"2"*64}}}
    f=tmp_path/"synthetic-final.json"
    f.write_bytes(canonical(final))
    family={"complete":True,"comparisons_released":True,"source_input_and_class_support_verified":True,
            "completed_pairs":30,"expected_pairs":30,"checkpoint_sha256":"3"*64,"registered_aggregation":copy.deepcopy(aggregation),
            "final_consolidation_parity":{"verified":True,"file_sha256":sha(f.read_bytes())},"private_path":"not-public","raw_scores":[.123]}
    a=tmp_path/"synthetic-family.json"
    a.write_bytes(canonical(family))
    return f,a,family


def test_pinned_builder_minimizes_and_reconciles(summary,tmp_path):
    final,family,_=fixture_inputs(summary,tmp_path)
    kwargs={"final_sha256":sha(final.read_bytes()),"family_sha256":sha(family.read_bytes()),"checkpoint_sha256":"3"*64,"frozen_revision":"a"*40}
    value=build_summary(final,family,**kwargs)
    assert value==build_summary(final,family,**kwargs)
    assert "not-public" not in json.dumps(value) and "raw_scores" not in json.dumps(value)
    assert validate_summary(value)["verified"]
    with pytest.raises(ValueError,match="digest differs"):
        build_summary(final,family,**(kwargs|{"family_sha256":"b"*64}))


def test_incomplete_or_mismatched_family_refuses(summary,tmp_path):
    final,family,body=fixture_inputs(summary,tmp_path)
    body["completed_pairs"]=29
    family.write_bytes(canonical(body))
    with pytest.raises(ValueError,match="audit incomplete"):
        build_summary(final,family,final_sha256=sha(final.read_bytes()),family_sha256=sha(family.read_bytes()),checkpoint_sha256="3"*64,frozen_revision="a"*40)


def test_optional_evidence_bundle_summary_validated(summary):
    reports={"reports/public_artifact_receipt.json":canonical({"snapshot_sha256":"f"*64}),
             "reports/extension_40_milestones.md":("\n".join(f"| M{i} | deliverable | value |" for i in range(1,41))).encode()}
    old=_manifest("a"*40,reports)
    assert "registered_graph_summary" not in old
    reports[REGISTERED_GRAPH_SUMMARY]=(ROOT/REGISTERED_GRAPH_SUMMARY).read_bytes()
    new=_manifest("a"*40,reports)
    assert new["registered_graph_summary"]["sha256"]==PUBLIC_SHA
    assert new["registered_graph_summary"]["registered_pairs"]==30
    summary["h3"]["pooled"]["gap_mean"]=.25
    reports[REGISTERED_GRAPH_SUMMARY]=canonical(reseal(summary))
    with pytest.raises(ValueError,match="H3 arithmetic"):
        _manifest("a"*40,reports)
