import copy
import hashlib
from pathlib import Path

import pytest

from quantai.paper_market_state_evidence.model import load_fixture, parse_fixture
from quantai.paper_market_state_evidence.replay import receipt_bytes, verify
from quantai.paper_market_state_evidence.review import study
from quantai.quote_stream.model import canonical, sha, strict_json

FIXTURE=Path(__file__).resolve().parents[1]/"scripts/fixtures/paper_market_state_evidence.json"
PIN="bc40440584bdce8f72cd809241731a1934e947f54785254c22412c24d44785c2"


def fixture():
    return load_fixture(FIXTURE,PIN)


def out(d=None):
    return study(fixture() if d is None else d,PIN)["reviews"]


def claim(scope,key):
    return next(r for r in scope["claims"] if r["claim_id"]==key)


def test_late_halt_changes_later_but_not_decision_clock():
    early,halt,*_=out()
    a=claim(early["scopes"][0],"ca1")
    b=claim(halt["scopes"][0],"ca1")
    assert a["review_clock"]["state"]=="compatible"
    assert a["decision_clock"]==b["decision_clock"]
    assert b["review_clock"]["reason"]=="halted"
    assert b["classification_changed"] is True
    assert claim(halt["scopes"][0],"ca2")["decision_clock"]["reason"]=="halted"


def test_explicit_sequence_gap_and_later_repair():
    early,halt,gap,partial,late=out()
    assert claim(gap["scopes"][0],"ca3")["review_clock"]["reason"]=="incomplete_status_sequence"
    assert claim(partial["scopes"][0],"ca3")["review_clock"]["reason"]=="partial_as_of_scope"
    assert claim(late["scopes"][0],"ca3")["decision_clock"]["reason"]=="incomplete_status_sequence"
    assert claim(late["scopes"][0],"ca3")["review_clock"]["state"]=="compatible"


def test_same_symbol_venues_not_pooled_staleness_and_conflict():
    _,halt,gap,_,late=out()
    assert claim(halt["scopes"][1],"cb1")["review_clock"]["state"]=="compatible"
    assert claim(gap["scopes"][1],"cb2")["review_clock"]["reason"]=="stale_prior_status"
    assert late["scopes"][1]["complete_claim_units"] is None
    assert claim(late["scopes"][1],"cb1")["units"] is None


def test_exact_unit_conservation_idempotency_and_equal_source_clock():
    scope=out()[-1]["scopes"][0]
    assert scope["uncontested_claim_units"]==15
    assert scope["classified_uncontested_units"]=={"compatible":9,"incompatible":5,"unknown":1}
    assert scope["duplicate_claim_deliveries"]==scope["duplicate_status_deliveries"]==1
    assert scope["complete_claim_units"]==15
    assert claim(scope,"ca5")["review_clock"]["reason"]=="same_source_clock_ambiguous"


def test_prefix_immutability():
    d=fixture()
    prior=out(d)[:3]
    changed=copy.deepcopy(d)
    changed["events"]=changed["events"][:9]
    changed["reviews"]=changed["reviews"][:3]
    assert out(changed)==prior
    for w in prior:
        assert w["prefix_sha256"]==sha(d["events"][:w["through_ordinal"]])


def test_scope_and_ordinal_refused():
    d=fixture()
    d["events"][0]["scope"]="wrong"
    with pytest.raises(ValueError,match="unknown"):
        parse_fixture(d)
    d=fixture()
    d["events"][1]["ordinal"]=False
    with pytest.raises(ValueError,match="ordinal"):
        parse_fixture(d)


def test_future_and_split_observation_clock_refused():
    d=fixture()
    d["events"][0]["source_at"]="2026-01-05T14:00:01Z"
    with pytest.raises(ValueError,match="clock|time"):
        parse_fixture(d)
    d=fixture()
    d["reviews"][0]["at"]="2026-01-05T14:00:05Z"
    with pytest.raises(ValueError,match="prefix"):
        parse_fixture(d)


def test_conflicting_status_identity_quarantines_scope():
    d=fixture()
    d["events"][-1]["state"]="halted"
    s=out(d)[-1]["scopes"][0]
    assert s["conflicting_status_identities"]==1
    assert s["classified_uncontested_units"]["unknown"]==15


def test_status_sequence_collision_and_nonmonotonic():
    d=fixture()
    d["events"][-1]["id"]="collision"
    assert claim(out(d)[-1]["scopes"][0],"ca1")["review_clock"]["reason"]=="conflicting_status_sequence"
    d=fixture()
    d["events"][9]["source_at"]="2026-01-05T14:00:01Z"
    assert claim(out(d)[-1]["scopes"][0],"ca1")["review_clock"]["reason"]=="nonmonotonic_status_clock"


def test_unsupported_and_auction_withhold_vs_incompatible():
    d=fixture()
    d["events"][12]["source_at"]="2026-01-05T14:00:08.500Z"
    assert claim(out(d)[-1]["scopes"][0],"ca5")["review_clock"]["reason"]=="auction_only"
    d["events"][9]["state"]="unsupported"
    assert claim(out(d)[-1]["scopes"][0],"ca5")["review_clock"]["reason"]=="unsupported_prior_status"


def test_pin_exact_replay_and_non_authority(tmp_path):
    d=fixture()
    with pytest.raises(ValueError,match="differs"):
        load_fixture(FIXTURE,"0"*64)
    raw=receipt_bytes(d,PIN)
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    filepin=hashlib.sha256(raw).hexdigest()
    r=verify(p,filepin,d,PIN)
    body=r.pop("receipt_sha256")
    assert body==sha(r)
    assert not any(r[k] for k in ("execution_authority","cancellation_inferred","fill_validity_certified"))
    r["execution_authority"]=True
    altered=canonical(r)+b"\n"
    p.write_bytes(altered)
    with pytest.raises(ValueError):
        verify(p,hashlib.sha256(altered).hexdigest(),d,PIN)


def test_strict_nested_json_and_quantities():
    with pytest.raises(ValueError):
        strict_json(b'{"x":1,"x":2}')
    d=fixture()
    d["events"][2]["units"]=True
    with pytest.raises(ValueError):
        parse_fixture(d)
