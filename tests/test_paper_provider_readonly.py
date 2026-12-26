"""Generated provider-like read-only evidence tests; no provider access."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_provider_readonly.adapter import adapt, observation
from quantai.paper_provider_readonly.compare import study
from quantai.paper_provider_readonly.model import parse_fixture
from quantai.paper_provider_readonly.replay import load_inputs, receipt_bytes, verify_receipt
from quantai.quote_stream.model import canonical

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
DATA="632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c"
NEUTRAL="fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb"
SIGNALS="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QUOTES="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"
PAPER="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"
NEUTRAL_RECEIPT="56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_provider_readonly.json",DATA,FIX/"paper_neutral_export.json",NEUTRAL,
                       FIX/"multi_paper_signals.json",SIGNALS,FIX/"multi_paper_quotes.json",QUOTES,PAPER,NEUTRAL_RECEIPT)


def variant(inputs,data):
    pin=hashlib.sha256(canonical(data)+b"\n").hexdigest()
    return study(data,*inputs[1:4],pin,*inputs[5:])


def renumber(data):
    for i,r in enumerate(data["snapshots"],1):
        r["delivery_ordinal"]=i
    return data


def test_exact_generated_final_snapshot_oracle(inputs):
    r=study(*inputs)
    a,c=r["adapter"],r["comparison"]
    assert c["comparison_status"]=="exact_generated_snapshot_match"
    assert c["comparison_counts"]=={"reported_status_quantity_average_match":8}
    assert c["expected_explicit_filled_shares"]==c["matched_identity_reported_cumulative_shares"]==9
    assert a["latest_state_counts"]=={"reported_terminal_canceled":2,"reported_terminal_filled":2,"reported_terminal_rejected":4}
    assert not c["actual_fill_or_cash_ledger_inferred"] and a["fill_events_created"]==0


def test_duplicate_older_pending_and_unknown_states(inputs):
    a,_=adapt(inputs[0])
    assert a["raw_snapshot_rows"]==21 and a["latest_unquarantined_orders"]==8
    assert a["outcome_counts"]=={"idempotent_snapshot_redelivery":1,"older_snapshot_ignored":1,"status_observation_admitted":19}
    assert a["all_reported_state_counts"]["unknown_provider_status"]==1
    assert a["all_reported_state_counts"]["pending_cancel_unconfirmed"]==1


def test_pending_cancel_never_terminal_or_delta_event(inputs):
    d=inputs[0]
    item=next(v for v in d["snapshots"] if v["record"]["status"]=="pending_cancel")
    o=observation(item["record"],item["observed_at"])
    assert o["neutral_reported_state"]=="pending_cancel_unconfirmed" and not o["reported_terminal"]
    assert o["reported_cumulative_filled_shares"]==2 and o["reported_unfilled_quantity_arithmetic"]==1
    assert not o["creates_lifecycle_event"] and not o["creates_fill_event"] and not o["ledger_effect_available"]


def test_unknown_latest_status_not_rejection_or_cancel(inputs):
    d=copy.deepcopy(inputs[0])
    last=next(v for v in d["snapshots"] if v["record"]["client_order_id"]=="after-halt-b")
    last["record"]["status"]="new_unsupported_state"
    r=variant(inputs,d)["comparison"]
    assert r["unknown_expected_order_count"]==1 and r["known_discrepancy_order_count"]==0


def test_missing_snapshot_or_incomplete_coverage_remains_unknown(inputs):
    d=copy.deepcopy(inputs[0])
    d["snapshots"]=[v for v in d["snapshots"] if v["record"]["client_order_id"]!="after-halt-b"]
    r=variant(inputs,renumber(d))["comparison"]
    assert r["comparison_counts"]["missing_or_quarantined_snapshot_unknown"]==1
    assert r["comparison_status"]=="review_required_incomplete_or_different"
    d=copy.deepcopy(inputs[0])
    d["coverage"]="partial_generated_order_set"
    assert variant(inputs,d)["comparison"]["comparison_status"]=="review_required_incomplete_or_different"


def test_old_latest_snapshot_not_compared_to_future_terminal(inputs):
    d=copy.deepcopy(inputs[0])
    d["snapshots"]=[v for v in d["snapshots"] if not
                    (v["record"]["client_order_id"]=="buy-a" and v["record"]["status"]=="filled")]
    r=variant(inputs,renumber(d))["comparison"]
    assert r["comparison_counts"]["snapshot_precedes_expected_source_unknown"]==1


def test_same_updated_conflict_quarantines_order(inputs):
    d=copy.deepcopy(inputs[0])
    duplicate=copy.deepcopy(d["snapshots"][6])
    duplicate["record"]["filled_qty"]="1"
    duplicate["observed_at"]="2026-01-01T09:00:08.200000000Z"
    d["snapshots"].insert(8,duplicate)
    a,_=adapt(renumber(d))
    assert a["quarantined_provider_identity_count"]==1
    assert a["outcome_counts"]["same_update_conflict_quarantine"]==1


def test_client_id_conflicting_provider_uuid_quarantines_both(inputs):
    d=copy.deepcopy(inputs[0])
    extra=copy.deepcopy(d["snapshots"][-1])
    extra["record"]["id"]="00000000-0000-4000-8000-000000000099"
    d["snapshots"].append(extra)
    a,_=adapt(renumber(d))
    assert a["quarantined_provider_identity_count"]==2
    assert a["outcome_counts"]["client_identity_conflict_quarantine"]==1


def test_terminal_reopen_and_cumulative_decrease_refused(inputs):
    d=copy.deepcopy(inputs[0])
    extra=copy.deepcopy(d["snapshots"][-1])
    extra["record"]["status"]="new"
    extra["record"]["updated_at"]="2026-01-01T09:00:20Z"
    extra["observed_at"]="2026-01-01T09:00:20Z"
    d["snapshots"].append(extra)
    a,_=adapt(renumber(d))
    assert a["outcome_counts"]["cumulative_or_terminal_conflict_quarantine"]==1
    d=copy.deepcopy(inputs[0])
    row=next(v for v in d["snapshots"] if v["record"]["status"]=="future_provider_state")
    row["record"]["filled_qty"]="1"
    a,_=adapt(d)
    assert a["outcome_counts"]["cumulative_or_terminal_conflict_quarantine"]==1


def test_exact_average_difference_not_reconstructed(inputs):
    d=copy.deepcopy(inputs[0])
    row=next(v for v in d["snapshots"] if v["record"]["client_order_id"]=="sell-a" and v["record"]["status"]=="canceled")
    row["record"]["filled_avg_price"]="9.95000001"
    r=variant(inputs,d)["comparison"]
    assert r["status_quantity_match_average_not_exact_count"]==1
    assert not r["actual_fill_or_cash_ledger_inferred"]


def test_fractional_notional_market_real_environment_and_missing_field_rejected(inputs):
    for k,val in [("qty","4.5"),("qty",4),("notional","40"),("type","market"),("legs",[{}])]:
        d=copy.deepcopy(inputs[0])
        d["snapshots"][0]["record"][k]=val
        with pytest.raises(ValueError):
            parse_fixture(d)
    d=copy.deepcopy(inputs[0])
    d["environment"]="live"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=copy.deepcopy(inputs[0])
    del d["snapshots"][0]["record"]["filled_qty"]
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_future_and_fractional_cent_limit_rejected(inputs):
    d=copy.deepcopy(inputs[0])
    d["snapshots"][0]["record"]["updated_at"]="2026-01-01T09:00:03Z"
    with pytest.raises(ValueError,match="future"):
        parse_fixture(d)
    d=copy.deepcopy(inputs[0])
    d["snapshots"][0]["record"]["limit_price"]="10.001"
    with pytest.raises(ValueError,match="cent"):
        parse_fixture(d)


def test_exact_pin_and_no_raw_snapshot_ids(inputs,tmp_path):
    with pytest.raises(ValueError):
        study(*inputs[:-1],"0"*64)
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    for field in (b'"provider_order_id"',b'"client_order_id"',b'"filled_avg_price"'):
        assert field not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["comparison"]["expected_neutral_orders"]==8
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_provider_readonly.py"),"run",
         "--fixture",str(FIX/"paper_provider_readonly.json"),"--expected-fixture-sha256",DATA,
         "--neutral",str(FIX/"paper_neutral_export.json"),"--expected-neutral-sha256",NEUTRAL,
         "--signals",str(FIX/"multi_paper_signals.json"),"--expected-signals-sha256",SIGNALS,
         "--quotes",str(FIX/"multi_paper_quotes.json"),"--expected-quotes-sha256",QUOTES,
         "--expected-paper-receipt-sha256",PAPER,"--expected-neutral-receipt-sha256",NEUTRAL_RECEIPT,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
