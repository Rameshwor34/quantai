import copy
import json

import pytest

from quantai.btcx.as_issued_graph import (
    as_issued_audit,
    fresh_prefix,
    incremental_prefixes,
    synthetic_events,
    synthetic_witness,
    validate_events,
)


def test_incremental_matches_independent_prefix_every_clock():
    events=synthetic_events()
    clocks=list(range(22))
    incremental=incremental_prefixes(events,clocks)
    for issue in clocks:
        assert incremental[issue]==fresh_prefix(events,issue)
    reversed_events={k:list(reversed(v)) for k,v in events.items()}
    assert incremental==incremental_prefixes(reversed_events,clocks)


def test_delayed_node_edge_revision_and_obsolete_late_revision():
    events=synthetic_events()
    a=fresh_prefix(events,5)
    assert "c" not in a["nodes"] and "bc" not in a["edges"]
    assert a["revisions"]["a"]==(0,0,.1)
    b=fresh_prefix(events,7)
    assert "c" in b["nodes"] and "bc" not in b["edges"]
    assert b["revisions"]["a"]==(6,6,.7)  # older effective revision arriving at 7 must not overwrite
    c=fresh_prefix(events,8)
    assert "bc" in c["edges"] and c["degree"]["c"]==1
    assert "cd" not in c["edges"]


def test_edge_available_before_endpoint_activates_only_after_both():
    events={"nodes":[{"id":"a","event":0,"available":0},{"id":"b","event":1,"available":5}],
            "edges":[{"id":"ab","src":"a","dst":"b","event":1,"available":2}],
            "features":[],"labels":[]}
    assert fresh_prefix(events,4)["edges"]==set()
    assert fresh_prefix(events,5)["edges"]=={"ab"}
    assert incremental_prefixes(events,[2,4,5])[5]==fresh_prefix(events,5)


def test_event_only_and_coarse_contamination_counts():
    r=as_issued_audit(synthetic_events(),[2,5,6],evaluate_at=12)
    row=r["rows"][0]
    assert row["issued_nodes"]==2 and row["issued_edges"]==1
    assert row["event_only_contamination"]["extra_nodes_delayed_availability"]==1
    assert row["event_only_contamination"]["extra_edges_delayed_or_endpoint_unobserved"]==1
    assert row["coarse_snapshot_contamination"]["extra_nodes_future_event"]==2
    assert row["coarse_snapshot_contamination"]["extra_edges_future_event"]==3
    assert row["coarse_snapshot_contamination"]["changed_revision_future_effective"]==2
    assert r["rows"][1]["event_only_contamination"]["changed_revision_delayed_available"]==2


def test_fixed_rule_same_issued_target_set_and_label_availability():
    r=as_issued_audit(synthetic_events(),[6,9,11],evaluate_at=12)
    for row in r["rows"]:
        ev=row["fixed_rule_evaluation"]
        assert len({v["issued_targets"] for v in ev.values()})==1
        assert len({v["evaluated_known"] for v in ev.values()})==1
        assert len({v["known_positive"] for v in ev.values()})==1
    assert r["rows"][0]["fixed_rule_evaluation"]["as_issued"]["unknown_at_evaluation"]==1
    assert r["rows"][-1]["fixed_rule_evaluation"]["as_issued"]["unknown_at_evaluation"]==2
    with pytest.raises(ValueError,match="evaluation"):
        as_issued_audit(synthetic_events(),[6],evaluate_at=5)


def test_late_future_and_row_order_invariance_public_aggregate():
    r=synthetic_witness()
    assert r["future_late_invariance_checks"]==6 and r["input_order_invariance_checks"]==6
    assert r["audit"]["prefix_parity_count"]==6 and r["violations"]==0
    text=json.dumps(r,allow_nan=False)
    assert '"id"' not in text and '"src"' not in text and '"dst"' not in text
    assert '"revisions"' not in text and '"predictions"' not in text


@pytest.mark.parametrize("kind,field,value",[
    ("nodes","available",-1),
    ("edges","event",0),
    ("edges","dst","absent"),
    ("features","available",-1),
    ("features","value",1.5),
    ("labels","value",2),
])
def test_invalid_event_chronology_or_schema(kind,field,value):
    events=copy.deepcopy(synthetic_events())
    events[kind][0][field]=value
    with pytest.raises(ValueError):
        validate_events(events)


def test_duplicate_feature_clock_and_invalid_issue_order():
    events=synthetic_events()
    events["features"].append(events["features"][0].copy())
    with pytest.raises(ValueError,match="duplicate"):
        validate_events(events)
    with pytest.raises(ValueError,match="ordered unique"):
        incremental_prefixes(synthetic_events(),[5,2])
