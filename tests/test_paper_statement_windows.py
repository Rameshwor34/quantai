"""Hand-oracle and adversarial local statement-window checks."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_statement_windows.replay import load_inputs, receipt_bytes, verify
from quantai.paper_statement_windows.review import review_window, study
from quantai.quote_stream.model import canonical, clock

FIX=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="58fcdab6de5d64f4e12b316e96d05859d58a758655f21ac37b7e28731725bb71"
S="632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c"
A="216a3f64254e3fde7bcc05778b186c254c1bb7d08fd38cd46d3a8a99828b814e"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_statement_windows.json",P,FIX/"paper_provider_readonly.json",S,
                       FIX/"paper_activity_readonly.json",A)


def digest(v):
    return hashlib.sha256(canonical(v)+b"\n").hexdigest()


def variants(inputs,*,plan=None,status=None,activity=None):
    p,s,a=(deepcopy(inputs[i]) if v is None else v for i,v in enumerate((plan,status,activity)))
    a["provider_status_file_sha256"]=digest(s)
    p["status_file_sha256"]=digest(s)
    p["activity_file_sha256"]=digest(a)
    return study(p,s,a,digest(p),digest(s),digest(a))


def test_two_capture_directions(inputs):
    first,second,unknown,*_=study(*inputs)["windows"]
    assert first["quantity_comparison_counts"]["pending_or_unknown_activity_capture"]==2
    assert second["quantity_comparison_counts"]["pending_status_capture"]==2
    assert unknown["quantity_comparison_counts"]["unknown_quarantine_or_status"]==1
    assert first["conditional_generated_ledger"] is second["conditional_generated_ledger"] is None


def test_independent_fee_windows_and_cash(inputs):
    end,pending,late,closed=study(*inputs)["windows"][-4:]
    assert end["matched_explicit_shares"]==9
    assert (end["matched_buy_principal_cents"],end["matched_sell_principal_cents"])==(5000,2485)
    assert end["explicit_fee_debit_observed_cents"] is None
    assert pending["explicit_fee_debit_observed_cents"]==late["explicit_fee_debit_observed_cents"]==10
    assert pending["fee_status"]=="pending_declared_fee_window"
    assert late["fee_status"]=="unknown_fee_scope_or_late_capture"
    assert late["fee_reference_cents_as_of"] is None
    assert all(w["conditional_generated_ledger"] is None for w in (end,pending,late))
    assert closed["activity_outcome_counts"]["idempotent_activity_redelivery"]==2
    assert closed["conditional_generated_ledger"]=={"cash_cents":3467,"positions_shares":{"ALPHA":2,"BETA":1},
                                                       "aggregate_fee_cents":18}


def test_future_append_does_not_change_past_diagnostic(inputs):
    p,s,a=deepcopy(inputs[:3])
    early=p["windows"][0]
    due=clock(p["fee_due_at"])[0]
    expected=review_window(early,s,a,due)
    a["activities"][-2]["record"]["net_amount"]="-0.70"
    s["snapshots"][-1]["record"]["status"]="new"
    assert review_window(early,s,a,due)==expected


def test_wrong_pin_and_future_reference_rejected(inputs):
    with pytest.raises(ValueError,match="pin"):
        study(*inputs[:3],"0"*64,*inputs[4:])
    p=deepcopy(inputs[0])
    p["windows"][0]["fee_reference"]={"observed_at":"2026-01-02T09:00:03Z","aggregate_fee_cents":18}
    with pytest.raises(ValueError,match="fee reference"):
        variants(inputs,plan=p)


def test_coverage_cannot_upgrade_partial_source(inputs):
    a=deepcopy(inputs[2])
    a["fee_coverage"]="partial_generated_scope"
    with pytest.raises(ValueError,match="complete activity window"):
        variants(inputs,activity=a)


def test_coverage_cannot_upgrade_early_capture(inputs):
    p=deepcopy(inputs[0])
    p["windows"][0]["fill_coverage"]="complete"
    with pytest.raises(ValueError,match="complete activity window"):
        variants(inputs,plan=p)


def test_late_correction_blocks_ledger_without_retroactive_fee_rewrite(inputs):
    a=deepcopy(inputs[2])
    row=deepcopy(a["activities"][-2])
    row["record"]["id"]="20260102090000000::10000000-0000-4000-8000-000000000009"
    row["record"]["activity_type"]="CORR"
    row["delivery_ordinal"]=11
    row["observed_at"]="2026-01-02T09:00:03Z"
    a["activities"].append(row)
    result=variants(inputs,activity=a)["windows"]
    assert result[-2]==study(*inputs)["windows"][-2]
    assert result[-1]["fee_status"]=="unknown_conflict_or_unsupported_activity"
    assert result[-1]["conditional_generated_ledger"] is None


def test_explicit_fee_discrepancy_not_silent_zero(inputs):
    p=deepcopy(inputs[0])
    p["windows"][-1]["fee_reference"]["aggregate_fee_cents"]=19
    result=variants(inputs,plan=p)["windows"][-1]
    assert result["fee_status"]=="explicit_fee_discrepancy"
    assert result["explicit_fee_debit_observed_cents"]==18
    assert result["conditional_generated_ledger"] is None


def test_missing_fill_not_inferred(inputs):
    a=deepcopy(inputs[2])
    a["activities"].pop(0)
    a["activities"].pop(1)
    for i,v in enumerate(a["activities"],1):
        v["delivery_ordinal"]=i
    result=variants(inputs,activity=a)["windows"][-1]
    assert result["quarantined_activity_order_count"]==1
    assert result["matched_explicit_shares"]==7
    assert result["conditional_generated_ledger"] is None


def test_complete_fee_conflict_has_unknown_total(inputs):
    a=deepcopy(inputs[2])
    a["activities"][-1]["record"]["net_amount"]="-0.20"
    result=variants(inputs,activity=a)["windows"][-1]
    assert result["explicit_fee_debit_observed_cents"] is None
    assert result["fee_status"]=="unknown_conflict_or_unsupported_activity"
    assert result["conditional_generated_ledger"] is None


def test_distinct_cut_and_review_validation(inputs):
    p=deepcopy(inputs[0])
    p["windows"][0]["activity_cut"]="2026-01-02T09:00:03Z"
    with pytest.raises(ValueError,match="future capture"):
        variants(inputs,plan=p)


def test_exact_receipt_and_tampering(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"witness.json"
    f.write_bytes(raw)
    expected=hashlib.sha256(raw).hexdigest()
    assert verify(f,expected,*inputs)["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"3467",b"3468"))
    with pytest.raises(ValueError,match="recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
