"""Generated borrow evidence, local conservation and collateral diagnostic rules."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_borrow_evidence.model import parse_fixture
from quantai.paper_borrow_evidence.replay import load_inputs, receipt_bytes, verify
from quantai.paper_borrow_evidence.review import evaluate, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="44e2d42e5b9bb9de09ad408d10d30658a960351b72191661af94cfd44357385d"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_borrow_evidence.json",P)


def variant(d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest())


def test_locate_is_not_borrow_or_short_claim(inputs):
    first,normal,*_=study(*inputs)["windows"]
    assert first["locate_units_issued"]==6 and first["observed_borrowed_units"]==0
    assert first["observed_short_units"]==0 and first["unconsumed_unexpired_locate_units"]==6
    assert normal["observed_borrowed_units"]==4 and normal["observed_short_units"]==3
    assert normal["unused_borrowed_units"]==1


def test_fictional_collateral_threshold_adverse_mark_and_stale(inputs):
    normal,adverse,stale,fresh=study(*inputs)["windows"][1:5]
    assert normal["fictional_required_posted_collateral_cents"]==450
    assert normal["fictional_collateral_state"]=="fictional_threshold_met_only"
    assert adverse["fictional_required_posted_collateral_cents"]==900
    assert adverse["fictional_collateral_state"]=="fictional_posted_collateral_shortfall"
    assert stale["short_liability_proxy_cents"] is None
    assert stale["recalled_outstanding_units"]==4
    assert fresh["fictional_required_posted_collateral_cents"]==540


def test_recall_does_not_cover_or_return_and_partial_claims(inputs):
    stale,_,partial,small=study(*inputs)["windows"][3:7]
    assert stale["observed_short_units"]==3 and stale["observed_returned_units"]==0
    assert partial["observed_short_units"]==1 and partial["observed_returned_units"]==3
    assert partial["recalled_outstanding_units"]==1
    assert small["fictional_required_posted_collateral_cents"]==180
    assert small["fictional_collateral_state"]=="fictional_threshold_met_only"
    assert small["review_status"]=="withheld_unknown_recall_or_collateral"


def test_restricted_proceeds_no_release_and_explicit_fee(inputs):
    pending,final=study(*inputs)["windows"][-2:]
    assert pending["conditional_generated_cash_ledger"] is None
    assert final["conditional_generated_cash_ledger"]=={"free_cash_cents":9148,"posted_collateral_cents":500,
                                                       "restricted_short_proceeds_cents":300,"total_cash_cents":9948}
    assert final["supplied_short_claim_units"]==final["supplied_cover_claim_units"]==3
    assert final["observed_borrowed_units"]==final["observed_returned_units"]==4
    assert final["explicit_borrow_fee_debit_cents"]==7
    assert final["outcome_counts"]["idempotent_claim_redelivery"]==1
    assert final["unconsumed_expired_locate_units"]==2


def test_borrow_after_expiry_not_assumed(inputs):
    d=deepcopy(inputs[0])
    d["events"][0]["expires_at"]="2026-01-09T09:00:02Z"
    final=variant(d)["windows"][-1]
    assert final["outcome_counts"]["borrow_without_valid_prior_locate_or_capacity_unknown"]==1
    assert final["observed_borrowed_units"]==0
    assert final["conditional_generated_cash_ledger"] is None


def test_short_claim_not_backed_by_explicit_borrow(inputs):
    d=deepcopy(inputs[0])
    d["events"][2]["units"]=5
    r=variant(d)["windows"][1]
    assert r["outcome_counts"]["short_claim_exceeds_borrow_or_recalled_unknown"]==1
    assert r["conditional_generated_cash_ledger"] is None


def test_return_exceeds_unused_inventory_not_inferred(inputs):
    d=deepcopy(inputs[0])
    d["events"][8]["units"]=4
    r=variant(d)["windows"][5]
    assert r["outcome_counts"]["return_exceeds_unused_borrow_unknown"]==1
    assert r["observed_returned_units"]==0
    assert r["conditional_generated_cash_ledger"] is None


def test_late_recall_does_not_rewrite_prior_review(inputs):
    d=deepcopy(inputs[0])
    w=d["reviews"][2]
    expected=evaluate(d,w)
    d["events"][5]["units"]=1
    assert evaluate(d,w)==expected


def test_conflicting_fee_not_double_debited(inputs):
    d=deepcopy(inputs[0])
    d["events"][-1]["fee_cents"]=8
    r=variant(d)["windows"][-1]
    assert r["outcome_counts"]["conflicting_claim_identity"]==1
    assert r["explicit_borrow_fee_debit_cents"]==0
    assert r["conditional_generated_cash_ledger"] is None


def test_future_source_and_fee_type_rejected(inputs):
    d=deepcopy(inputs[0])
    d["events"][2]["source_at"]="2026-01-09T09:00:04Z"
    with pytest.raises(ValueError,match="future source"):
        parse_fixture(d)
    d=deepcopy(inputs[0])
    d["events"][2]["fee_cents"]=True
    with pytest.raises(ValueError,match="explicit fee"):
        parse_fixture(d)


def test_independent_source_pin_and_non_live_scope(inputs):
    with pytest.raises(ValueError,match="fixture differs"):
        study(inputs[0],"0"*64)
    r=study(*inputs)
    assert r["actual_execution_authorized"] is False
    assert r["borrow_rate_or_fee_accrual_inferred"] is False
    assert r["restricted_proceeds_release_inferred"] is False
    assert all(w["actual_order_authorized"] is False for w in r["windows"])


def test_receipt_recompute_and_tamper(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert verify(f,pin,*inputs)["actual_execution_authorized"] is False
    f.write_bytes(raw.replace(b"9948",b"9949"))
    with pytest.raises(ValueError,match="exact generated claim"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
