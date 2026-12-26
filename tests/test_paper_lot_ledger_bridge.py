import hashlib
from pathlib import Path

import pytest

from quantai.paper_lot_ledger_bridge.replay import load_inputs, receipt_bytes, study, verify
from quantai.quote_stream.model import canonical, sha, strict_json

ROOT=Path(__file__).resolve().parents[1]/"scripts/fixtures"
PLAN=ROOT/"paper_lot_ledger_bridge_plan.json"
LOT=ROOT/"paper_lot_ledger_bridge_lots.json"
FILL=ROOT/"paper_lot_ledger_bridge_fills.json"
PIN="4736e4e04c3c72a76398e20aa1d4b1b716b7889e2e18626db1ac62909143c31e"


def fixture():
    return load_inputs(PLAN,PIN,LOT,FILL)


def altered(fill_change=None,lot_change=None):
    p,_,lot,raw=fixture()
    fill=strict_json(raw)
    if fill_change:
        fill_change(fill)
    if lot_change:
        lot_change(lot)
    raw=canonical(fill)+b"\n"
    p["fill_fixture_sha256"]=hashlib.sha256(raw).hexdigest()
    p["lot_fixture_sha256"]=hashlib.sha256(canonical(lot)+b"\n").hexdigest()
    return p,hashlib.sha256(canonical(p)+b"\n").hexdigest(),lot,raw


def test_independent_native_receipts_exact_ledger_cost_bridge():
    r=study(*fixture())
    assert r["cross_reconciliation"]=="matched_generated_scope"
    assert r["native_snapshot_status"]=="matched_declared_snapshots"
    assert r["lot_review_complete"]
    assert r["event_comparison"]["exact"]
    assert r["event_comparison"]["shared"]==4
    bridge=r["cash_cost_bridge"]
    assert bridge["cash_change_minor"]=={"numerator":"-43","denominator":"1"}
    assert bridge["net_less_disposed_cost_minor"]=={"numerator":"257","denominator":"1"}
    assert bridge["remaining_acquisition_cost_minor"]=={"numerator":"300","denominator":"1"}
    assert bridge["remaining_units"]==3


def test_offsetting_event_mismatch_same_snapshot_and_native_totals():
    def change(f):
        f["fills"][2]["price"]="1.21"
        f["fills"][3]["price"]="1.09"
    r=study(*altered(change))
    assert r["native_snapshot_status"]=="matched_declared_snapshots"
    assert r["lot_review_complete"]
    assert r["event_comparison"]["field_mismatch_counts"]["gross_minor"]==2
    assert r["cash_cost_bridge"] is None
    assert r["cross_reconciliation"]=="withheld"


def test_offsetting_fee_mismatch_even_same_cash_and_inventory():
    def change(f):
        f["fills"][2]["fee"]="0.01"
        f["fills"][3]["fee"]="0.01"
    r=study(*altered(change))
    assert r["native_snapshot_status"]=="matched_declared_snapshots"
    assert r["event_comparison"]["field_mismatch_counts"]["fee_minor"]==2
    assert r["cash_cost_bridge"] is None


def test_exact_identity_not_totals_only():
    def change(f):
        f["fills"][2]["fill_id"]="different"
    r=study(*altered(change))
    assert r["event_comparison"]["lot_only"]==r["event_comparison"]["fill_only"]==1
    assert not r["event_comparison"]["exact"]


def test_native_fractional_minor_unsupported_even_when_total_same():
    def change(f):
        f["fills"][2]["price"]="1.205"
        f["fills"][3]["price"]="1.095"
        # These gross notionals are whole minor; instead a fractional fee pair.
        f["fills"][2]["fee"]="0.015"
        f["fills"][3]["fee"]="0.005"
    r=study(*altered(change))
    assert r["native_snapshot_status"]=="matched_declared_snapshots"
    assert r["event_comparison"]["unrepresentable_fill_count"]==2
    assert r["cash_cost_bridge"] is None


def test_exact_clock_and_asof_scope_required():
    def change(f):
        f["fills"][2]["timestamp"]="2026-01-05T14:00:05.000001Z"
    r=study(*altered(change))
    assert r["event_comparison"]["field_mismatch_counts"]["timestamp_ns"]==1
    assert r["cash_cost_bridge"] is None
    def window(f):
        f["closing"]["timestamp"]="2026-01-05T14:00:12Z"
    r=study(*altered(window))
    assert not r["scope_compatible"]
    assert r["event_comparison"] is None


def test_native_snapshot_mismatch_disables_bridge():
    def change(f):
        f["closing"]["cash"]="9.58"
    r=study(*altered(change))
    assert r["event_comparison"]["exact"]
    assert r["native_snapshot_status"]=="snapshot_mismatch"
    assert r["cash_cost_bridge"] is None


def test_lot_missing_allocation_withholds_even_if_fill_exact():
    def change(lot):
        lot["events"]=lot["events"][:-2]
        lot["reviews"][0]["through_ordinal"]=len(lot["events"])
    r=study(*altered(lot_change=change))
    assert not r["lot_review_complete"]
    assert r["event_comparison"]["exact"]
    assert r["cash_cost_bridge"] is None


def test_no_nonzero_opening_inventory_or_currency_mixing():
    def change(f):
        f["opening"]["inventory"]["ALPHA"]="1"
        f["closing"]["inventory"]["ALPHA"]="4"
    r=study(*altered(change))
    assert not r["scope_compatible"]
    assert r["cash_cost_bridge"] is None
    def currency(f):
        f["currency"]="JPY"
        for row in f["fills"]:
            row["currency"]="JPY"
    assert not study(*altered(currency))["scope_compatible"]


def test_prior_nonrepresentable_notional_not_silently_approximated():
    def change(lot):
        lot["events"][0]["gross_minor"]=100
        lot["events"][0]["fee_minor"]=1
    r=study(*altered(lot_change=change))
    assert r["lot_review_complete"]
    assert r["event_comparison"]["field_mismatch_counts"]["gross_minor"]==1
    assert r["event_comparison"]["field_mismatch_counts"]["fee_minor"]==1
    assert r["cash_cost_bridge"] is None


def test_independent_plan_and_source_pin_checks(tmp_path):
    with pytest.raises(ValueError):
        load_inputs(PLAN,"0"*64,LOT,FILL)
    p,pin,lot,raw=fixture()
    lot["events"][0]["fee_minor"]=999
    with pytest.raises(ValueError):
        study(p,pin,lot,raw)
    changed=tmp_path/"fill.json"
    changed.write_bytes(FILL.read_bytes()+b" ")
    with pytest.raises(ValueError):
        load_inputs(PLAN,PIN,LOT,changed)


def test_exact_receipt_verify_and_no_actual_authority(tmp_path):
    raw=receipt_bytes(*fixture())
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    r=verify(p,hashlib.sha256(raw).hexdigest(),*fixture())
    b=r.pop("receipt_sha256")
    assert b==sha(r)
    assert not r["actual_financial_account_verified"]
    assert not r["trade_or_lot_selection_performed"]
    r["actual_financial_account_verified"]=True
    changed=canonical(r)+b"\n"
    p.write_bytes(changed)
    with pytest.raises(ValueError):
        verify(p,hashlib.sha256(changed).hexdigest(),*fixture())
