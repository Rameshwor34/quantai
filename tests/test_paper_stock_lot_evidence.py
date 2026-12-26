import copy
import hashlib
from pathlib import Path

import pytest

from quantai.paper_stock_lot_evidence.model import load_fixture, parse_fixture
from quantai.paper_stock_lot_evidence.replay import receipt_bytes, verify
from quantai.paper_stock_lot_evidence.review import study
from quantai.quote_stream.model import canonical, sha

FIXTURE=Path(__file__).resolve().parents[1]/"scripts/fixtures/paper_stock_lot_evidence.json"
PIN="f64611afbdc26b79e0deeb0bda52c4307541a077fa77ede5d3afe0a14aba0939"


def fixture():
    return load_fixture(FIXTURE,PIN)


def reviews(d=None):
    return study(fixture() if d is None else d,PIN)["reviews"]


def test_exact_fractional_allocated_cost_and_conservation():
    a=reviews()[2]["scopes"][0]
    assert a["complete_lot_reconciliation"] is True
    first,second=a["disposals"]
    assert first["allocated_cost_minor"]=={"numerator":"401","denominator":"3"}
    assert first["net_less_cost_minor"]=={"numerator":"313","denominator":"3"}
    assert second["allocated_cost_minor"]=={"numerator":"202","denominator":"3"}
    total=a["totals"]
    assert total["original_acquisition_cost_minor"]==501
    assert total["disposed_cost_minor"]=={"numerator":"201","denominator":"1"}
    assert total["remaining_cost_minor"]=={"numerator":"300","denominator":"1"}
    assert total["remaining_units"]==3
    assert total["net_proceeds_minor"]==458
    assert total["net_less_disposed_cost_minor"]=={"numerator":"257","denominator":"1"}


def test_missing_earlier_allocation_blocks_later_and_preserves_prefix():
    a=reviews()[1]["scopes"][0]
    assert a["totals"] is None
    assert [r["status"] for r in a["disposals"]]==["missing_explicit_allocation","prior_unresolved_disposal"]
    assert reviews()[2]["scopes"][0]["complete_lot_reconciliation"] is True


def test_overconsumption_after_exact_close_withholds_aggregate():
    a=reviews()[3]["scopes"][0]
    assert a["disposals"][2]["status"]=="allocation_exceeds_remaining_units"
    assert a["totals"] is None
    assert a["duplicate_deliveries"]["allocation"]==1


def test_same_symbol_currency_scopes_are_independent_and_partial():
    a=reviews()[3]["scopes"][1]
    assert a["complete_lot_reconciliation"] is True
    assert a["minor_units"]==0
    assert a["totals"]["remaining_units"]==1
    assert a["totals"]["net_less_disposed_cost_minor"]=={"numerator":"20","denominator":"1"}
    assert reviews()[-1]["scopes"][1]["totals"] is None


def test_allocation_bad_quantities_and_unknown_lot():
    d=fixture()
    d["events"][8]["lots"][0]["units"]=2
    d["events"][9]["lots"][0]["units"]=2
    assert reviews(d)[2]["scopes"][0]["disposals"][0]["status"]=="allocation_quantity_mismatch"
    d=fixture()
    d["events"][8]["lots"][0]["lot_id"]="j1"
    d["events"][9]["lots"][0]["lot_id"]="j1"
    assert reviews(d)[2]["scopes"][0]["disposals"][0]["status"]=="unknown_acquisition_lot"


def test_no_future_or_equal_time_acquisition():
    d=fixture()
    d["events"][0]["source_at"]="2026-01-05T14:00:05Z"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    # Late acquisition claim sourced at same time as disposal.
    row=d["events"].pop(0)
    row["source_at"]=row["observed_at"]="2026-01-05T14:00:05Z"
    d["events"].insert(2,row)
    for i,r in enumerate(d["events"],1):
        r["ordinal"]=i
    d["reviews"]=d["reviews"][1:]
    assert reviews(d)[1]["scopes"][0]["disposals"][0]["status"]=="lot_not_strictly_prior_to_disposal"


def test_conflicting_allocations_orphan_and_source_clock():
    d=fixture()
    d["events"][9]["lots"][0]["units"]=2
    assert reviews(d)[2]["scopes"][0]["disposals"][0]["status"]=="conflicting_allocation"
    d=fixture()
    d["events"][5]["disposal_id"]="unknown"
    assert reviews(d)[2]["scopes"][0]["orphan_allocation_targets"]==1
    assert reviews(d)[2]["scopes"][0]["totals"] is None
    d=fixture()
    for r in d["events"][8:10]:
        r["source_at"]="2026-01-05T14:00:04Z"
    assert reviews(d)[2]["scopes"][0]["disposals"][0]["status"]=="allocation_source_precedes_disposal"


def test_conflicting_disposal_and_ambiguous_timing():
    d=fixture()
    d["events"][4]["id"]="s1"
    assert reviews(d)[2]["scopes"][0]["conflicting_disposals"]==1
    assert reviews(d)[2]["scopes"][0]["totals"] is None
    d=fixture()
    d["events"][4]["source_at"]="2026-01-05T14:00:05Z"
    assert reviews(d)[2]["scopes"][0]["disposals"][0]["status"]=="ambiguous_disposal_source_clock"


def test_strict_opening_units_and_unique_allocation_lot():
    d=fixture()
    d["scopes"][0]["opening_state"]="unknown"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][0]["units"]=True
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][8]["lots"][1]["lot_id"]="a1"
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_complete_initial_scope_no_implicit_sale():
    a=reviews()[0]["scopes"][0]["totals"]
    assert a["acquired_units"]==a["remaining_units"]==7
    assert a["disposed_units"]==0
    assert a["remaining_cost_minor"]=={"numerator":"501","denominator":"1"}


def test_prefix_and_source_pin():
    d=fixture()
    sub=copy.deepcopy(d)
    sub["events"]=sub["events"][:8]
    sub["reviews"]=sub["reviews"][:2]
    assert reviews(sub)==reviews(d)[:2]
    d["reviews"][0]["through_ordinal"]=2
    with pytest.raises(ValueError):
        parse_fixture(d)
    with pytest.raises(ValueError):
        load_fixture(FIXTURE,"0"*64)


def test_receipt_exact_non_authority(tmp_path):
    raw=receipt_bytes(fixture(),PIN)
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    r=verify(p,hashlib.sha256(raw).hexdigest(),fixture(),PIN)
    body=r.pop("receipt_sha256")
    assert body==sha(r)
    assert not any(r[k] for k in ("lot_selection_performed","tax_basis_certified","actual_trades_performed"))
    r["lot_selection_performed"]=True
    changed=canonical(r)+b"\n"
    p.write_bytes(changed)
    with pytest.raises(ValueError):
        verify(p,hashlib.sha256(changed).hexdigest(),fixture(),PIN)
