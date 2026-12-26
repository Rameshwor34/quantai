import copy
import hashlib
from pathlib import Path

import pytest

from quantai.paper_futures_variation.model import load_fixture, parse_fixture
from quantai.paper_futures_variation.replay import receipt_bytes, verify
from quantai.paper_futures_variation.review import study
from quantai.quote_stream.model import canonical, sha

FIXTURE=Path(__file__).resolve().parents[1]/"scripts/fixtures/paper_futures_variation.json"
PIN="6b9a7d0562a0cd3af885c2ce4defba4006c21f314bc3a5d5e998f9aab699ab2b"


def fixture():
    return load_fixture(FIXTURE,PIN)


def reviews(d=None):
    return study(fixture() if d is None else d,PIN)["reviews"]


def test_exact_long_and_short_signed_tick_conversion():
    r=reviews()[1]["contracts"]
    assert r[0]["expected_signed_minor"]==1000
    assert r[1]["expected_signed_minor"]==120
    assert r[1]["minor_units"]==0
    assert all(c["all_elapsed_mark_periods_reconciled"] for c in r)


def test_missing_mark_is_not_inferred_from_cash_and_later_resolution():
    early,late,*_=reviews()
    short=early["contracts"][1]
    assert short["expected_signed_minor"] is None
    assert short["periods"][0]["observed_claim_signed_minor"]==120
    assert short["periods"][0]["status"]=="expected_unknown"
    assert late["contracts"][1]["matched_signed_minor"]==120


def test_due_missing_and_exact_cash_bridge():
    c=reviews()[2]["contracts"][0]
    assert c["expected_signed_minor"]==500
    assert c["matched_signed_minor"]==1000
    assert c["pending_signed_minor"]==-500
    assert c["gross_pending_payable_minor"]==500
    assert c["gross_pending_receivable_minor"]==0
    assert c["expected_equals_matched_plus_pending"] is True
    assert c["periods"][1]["status"]=="due_unobserved"


def test_late_cash_duplicate_and_explicit_zero():
    c=reviews()[3]["contracts"][0]
    assert c["matched_signed_minor"]==500
    assert c["pending_signed_minor"]==0
    assert c["duplicate_cash_deliveries"]==1
    assert c["periods"][1]["observed_cash_source_late"] is True
    c=reviews()[-1]["contracts"][0]
    assert c["periods"][2]["observed_claim_signed_minor"]==0
    assert c["periods"][2]["status"]=="matched"


def test_partial_and_amount_mismatch_withhold_reconciliation():
    partial,mismatch=reviews()[-2:]
    assert all(c["expected_signed_minor"] is None for c in partial["contracts"])
    short=mismatch["contracts"][1]
    assert short["expected_signed_minor"]==90
    assert short["matched_signed_minor"]==60
    assert short["periods"][2]["observed_claim_signed_minor"]==31
    assert short["periods"][2]["status"]=="cash_amount_mismatch"
    assert short["expected_equals_matched_plus_pending"] is None
    assert short["all_elapsed_mark_periods_reconciled"] is False


def test_missing_middle_mark_does_not_bridge_nonadjacent_periods():
    d=fixture()
    d["events"][6]["id"]="lm3"
    d["events"][6]["period"]=3
    d["events"][6]["source_at"]="2026-01-05T14:00:30Z"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    # Remove the mark observation, retaining explicit original period plan and tape order.
    d["events"].pop(6)
    for i,r in enumerate(d["events"],1):
        r["ordinal"]=i
    for w in d["reviews"]:
        if w["through_ordinal"]>7:
            w["through_ordinal"]-=1
    c=reviews(d)[-1]["contracts"][0]
    assert c["expected_signed_minor"] is None
    assert [r["expected_signed_minor"] for r in c["periods"]]==[1000,None,None]


def test_cash_identity_conflict_not_matched():
    d=fixture()
    d["events"][10]["signed_minor"]=-501
    c=reviews(d)[-1]["contracts"][0]
    assert c["periods"][1]["status"]=="conflicting_cash_claim"
    assert c["periods"][1]["observed_claim_signed_minor"] is None
    assert c["expected_equals_matched_plus_pending"] is None


def test_conflicting_adjacent_marks():
    d=fixture()
    # Turn later duplicate cash into a conflicting second observation of period 2 mark.
    d["events"][10]=dict(ordinal=11,id="conflicting-mark",kind="mark",contract="generated-long",
                         period=2,source_at="2026-01-05T14:00:20Z",observed_at="2026-01-05T14:00:26Z",
                         price_ticks=103)
    c=reviews(d)[-1]["contracts"][0]
    assert c["periods"][1]["expected_unknown_reason"]=="conflicting_adjacent_marks"
    assert c["periods"][2]["expected_unknown_reason"]=="conflicting_adjacent_marks"


def test_prefix_invariance_and_source_pin():
    d=fixture()
    prefix=copy.deepcopy(d)
    prefix["events"]=prefix["events"][:6]
    prefix["reviews"]=prefix["reviews"][:2]
    assert reviews(prefix)==reviews(d)[:2]
    with pytest.raises(ValueError):
        load_fixture(FIXTURE,"0"*64)


def test_strict_currency_multiplier_size_and_clock():
    for key,value in [("minor_units",0),("signed_contracts",True),("minor_per_tick_per_contract",0)]:
        d=fixture()
        d["contracts"][0][key]=value
        with pytest.raises(ValueError):
            parse_fixture(d)
    d=fixture()
    d["events"][3]["currency"]="JPY"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][3]["source_at"]="2026-01-05T14:00:10Z"
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_cut_and_clock_constraints():
    d=fixture()
    d["reviews"][0]["through_ordinal"]=4
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][2]["source_at"]="2026-01-05T14:00:11Z"
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_exact_recomputation_and_non_authority(tmp_path):
    d=fixture()
    raw=receipt_bytes(d,PIN)
    path=tmp_path/"receipt.json"
    path.write_bytes(raw)
    r=verify(path,hashlib.sha256(raw).hexdigest(),d,PIN)
    body=r.pop("receipt_sha256")
    assert body==sha(r)
    assert not any(r[k] for k in ("cash_transfer_performed","margin_computed","cross_currency_netting_performed"))
    r["margin_computed"]=True
    changed=canonical(r)+b"\n"
    path.write_bytes(changed)
    with pytest.raises(ValueError):
        verify(path,hashlib.sha256(changed).hexdigest(),d,PIN)
