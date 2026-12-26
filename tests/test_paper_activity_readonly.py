"""Generated legacy activity import, explicit cumulative gaps and fee evidence tests."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_activity_readonly.compare import study
from quantai.paper_activity_readonly.model import parse_fixture
from quantai.paper_activity_readonly.replay import load_inputs, receipt_bytes, verify_receipt
from quantai.quote_stream.model import canonical

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
DATA="216a3f64254e3fde7bcc05778b186c254c1bb7d08fd38cd46d3a8a99828b814e"
STATUS="632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c"
STATUS_RECEIPT="b0940852fd47ba5fbb5afc16f432a349e2b6b0fe273ee728cc95d670a246fda8"
NEUTRAL="fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb"
NEUTRAL_RECEIPT="56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12"
SIGNALS="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QUOTES="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"
PAPER="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_activity_readonly.json",DATA,FIX/"paper_provider_readonly.json",STATUS,
                       FIX/"paper_neutral_export.json",NEUTRAL,FIX/"multi_paper_signals.json",SIGNALS,
                       FIX/"multi_paper_quotes.json",QUOTES,PAPER,NEUTRAL_RECEIPT,STATUS_RECEIPT)


def renumber(data):
    for i,r in enumerate(data["activities"],1):
        r["delivery_ordinal"]=i
    return data


def variant(inputs,data):
    pin=hashlib.sha256(canonical(data)+b"\n").hexdigest()
    return study(data,*inputs[1:5],pin,*inputs[6:])


def test_exact_explicit_fill_and_aggregate_fee_reconciliation(inputs):
    r=study(*inputs)
    a,c=r["adapter"],r["comparison"]
    assert a["raw_activity_rows"]==10 and a["unique_activity_ids"]==8
    assert a["outcome_counts"]["idempotent_activity_redelivery"]==2
    assert a["explicit_unique_fill_claim_shares"]==a["reported_cumulative_highwater_sum_diagnostic_shares"]==9
    assert c["exact_complete_generated_fill_match"]
    assert c["explicit_matched_fill_aggregates"]=={"explicit_delta_rows":6,"explicit_delta_shares":9,
                                                  "buy_principal_cents":5000,"sell_principal_cents":2485}
    assert c["fee_comparison"]=="exact_explicit_aggregate_fee_match"
    ledger=c["conditionally_reconciled_generated_account_ledger"]
    assert ledger["cash_cents"]==3467 and ledger["holdings_lots"]=={"ALPHA":2,"BETA":1}
    assert ledger["aggregate_fees_cents"]==18 and not ledger["per_fill_fee_attribution_available"]


def test_missing_first_partial_fill_not_inferred_from_cumulative(inputs):
    d=copy.deepcopy(inputs[0])
    first=d["activities"][0]["record"]["id"]
    d["activities"]=[r for r in d["activities"] if r["record"]["id"]!=first]
    r=variant(inputs,renumber(d))
    a,c=r["adapter"],r["comparison"]
    assert a["explicit_unique_fill_claim_shares"]==8
    assert a["reported_cumulative_highwater_sum_diagnostic_shares"]==9
    assert a["outcome_counts"]["cumulative_gap_or_conflict_unknown"]==1
    assert c["unknown_expected_explicit_fill_rows"]==2
    assert c["conditionally_reconciled_generated_account_ledger"] is None


def test_fee_absent_is_unknown_not_zero(inputs):
    d=copy.deepcopy(inputs[0])
    d["activities"]=[r for r in d["activities"] if r["record"]["activity_type"]!="FEE"]
    r=variant(inputs,renumber(d))
    assert r["adapter"]["explicit_fee_debit_observed_cents"] is None
    assert r["comparison"]["exact_complete_generated_fill_match"]
    assert r["comparison"]["fee_comparison"]=="unknown_incomplete_or_unsupported_fee_scope"
    assert r["comparison"]["conditionally_reconciled_generated_account_ledger"] is None


def test_partial_fee_scope_with_observed_sum_not_complete(inputs):
    d=copy.deepcopy(inputs[0])
    d["fee_coverage"]="partial_generated_scope"
    r=variant(inputs,d)
    assert r["adapter"]["explicit_fee_debit_observed_cents"]==18
    assert r["comparison"]["fee_comparison"]=="unknown_incomplete_or_unsupported_fee_scope"
    assert r["comparison"]["conditionally_reconciled_generated_account_ledger"] is None


def test_explicit_different_fee_total_not_silently_repaired(inputs):
    d=copy.deepcopy(inputs[0])
    for item in d["activities"]:
        row=item["record"]
        if row["activity_type"]=="FEE" and row["net_amount"]=="-0.08":
            row["net_amount"]="-0.09"
    r=variant(inputs,d)
    assert r["adapter"]["explicit_fee_debit_observed_cents"]==19
    assert r["comparison"]["fee_comparison"]=="explicit_aggregate_fee_discrepancy"
    assert r["comparison"]["conditionally_reconciled_generated_account_ledger"] is None


def test_correction_and_unknown_nontrade_block_ledger(inputs):
    for kind in ("CORR","CSD","UNKNOWN_KIND"):
        d=copy.deepcopy(inputs[0])
        item=copy.deepcopy(d["activities"][-1])
        item["record"].update(id="generated-other::10000000-0000-4000-8000-000000000099",activity_type=kind,net_amount="0.01")
        d["activities"].append(item)
        r=variant(inputs,renumber(d))
        assert r["adapter"]["unsupported_activity_count"]==1
        assert r["comparison"]["exact_complete_generated_fill_match"]
        assert r["comparison"]["conditionally_reconciled_generated_account_ledger"] is None


def test_fee_credit_unsupported_and_identity_conflict_unknown(inputs):
    d=copy.deepcopy(inputs[0])
    row=d["activities"][8]["record"]
    row["net_amount"]="0.08"
    r=variant(inputs,d)
    assert r["adapter"]["outcome_counts"]["unsupported_fee_credit"]==1
    assert r["comparison"]["conditionally_reconciled_generated_account_ledger"] is None
    d=copy.deepcopy(inputs[0])
    d["activities"][-1]["record"]["net_amount"]="-0.11"
    r=variant(inputs,d)
    assert r["adapter"]["fee_identity_conflict"] and r["adapter"]["explicit_fee_debit_observed_cents"] is None


def test_conflicting_fill_id_quarantines_order(inputs):
    d=copy.deepcopy(inputs[0])
    d["activities"][2]["record"]["price"]="4.99"
    r=variant(inputs,d)
    assert r["adapter"]["outcome_counts"]["conflicting_activity_identity"]==1
    assert r["adapter"]["quarantined_order_identity_count"]==1
    assert r["comparison"]["conditionally_reconciled_generated_account_ledger"] is None


def test_valid_changed_price_detects_exact_delta_discrepancy(inputs):
    d=copy.deepcopy(inputs[0])
    first=d["activities"][0]["record"]["id"]
    for item in d["activities"]:
        if item["record"]["id"]==first:
            item["record"]["price"]="4.99"
    r=variant(inputs,d)
    assert r["comparison"]["known_discrepancy_field_counts"]=={"price_cents_per_share":1}
    assert not r["comparison"]["exact_complete_generated_fill_match"]


def test_out_of_order_cumulative_no_repair(inputs):
    d=copy.deepcopy(inputs[0])
    a=d["activities"][0]
    b=d["activities"][3]
    a["record"],b["record"]=b["record"],a["record"]
    a["observed_at"]="2026-01-01T09:00:09Z"
    # Shift first few local delivery clocks to remain monotone; the later
    # unique fill remains earlier source transaction after cumulative gap.
    for item in d["activities"][:4]:
        item["observed_at"]="2026-01-01T09:00:09Z"
    r=variant(inputs,d)
    assert r["adapter"]["outcome_counts"]["cumulative_gap_or_conflict_unknown"]==1
    assert r["comparison"]["conditionally_reconciled_generated_account_ledger"] is None


def test_partial_account_scope_no_ledger_even_exact_fills_fees(inputs):
    d=copy.deepcopy(inputs[0])
    d["account_coverage"]="partial_generated_scope"
    r=variant(inputs,d)
    assert r["comparison"]["exact_complete_generated_fill_match"]
    assert r["comparison"]["fee_comparison"]=="exact_explicit_aggregate_fee_match"
    assert r["comparison"]["conditionally_reconciled_generated_account_ledger"] is None


def test_strict_subset_fractional_future_live_and_unsupported_fields(inputs):
    for key,value in (("qty","0.5"),("price","5.001"),("leaves_qty","0"),("transaction_time","2026-01-01T09:00:08Z")):
        d=copy.deepcopy(inputs[0])
        d["activities"][0]["record"][key]=value
        with pytest.raises(ValueError):
            parse_fixture(d)
    d=copy.deepcopy(inputs[0])
    d["environment"]="live"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=copy.deepcopy(inputs[0])
    d["activities"][0]["record"]["account_id"]="not-supported"
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_exact_receipt_and_identifiers_not_exposed(inputs,tmp_path):
    with pytest.raises(ValueError):
        study(*inputs[:-1],"0"*64)
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    for field in (b'"activity_id"',b'"provider_order_id"',b'"order_id"'):
        assert field not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["comparison"]["generated_account_scope_complete"]
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_activity_readonly.py"),"run",
         "--fixture",str(FIX/"paper_activity_readonly.json"),"--expected-fixture-sha256",DATA,
         "--status",str(FIX/"paper_provider_readonly.json"),"--expected-status-sha256",STATUS,
         "--neutral",str(FIX/"paper_neutral_export.json"),"--expected-neutral-sha256",NEUTRAL,
         "--signals",str(FIX/"multi_paper_signals.json"),"--expected-signals-sha256",SIGNALS,
         "--quotes",str(FIX/"multi_paper_quotes.json"),"--expected-quotes-sha256",QUOTES,
         "--expected-paper-receipt-sha256",PAPER,"--expected-neutral-receipt-sha256",NEUTRAL_RECEIPT,
         "--expected-status-receipt-sha256",STATUS_RECEIPT,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
