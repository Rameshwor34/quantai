"""Adversarial neutral lifecycle and independently pinned comparison tests."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_export_audit.compare import compare
from quantai.paper_export_audit.lifecycle import reconstruct
from quantai.paper_export_audit.model import parse_export
from quantai.paper_export_audit.replay import load_inputs, receipt_bytes, verify_receipt

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
EXPORT="fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb"
SIGNALS="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QUOTES="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"
PAPER="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_neutral_export.json",EXPORT,FIX/"multi_paper_signals.json",SIGNALS,
                       FIX/"multi_paper_quotes.json",QUOTES,PAPER)


def _change(inputs,sequence,**values):
    data=copy.deepcopy(inputs[0])
    for row in data["rows"]:
        if row["sequence"]==sequence:
            row.update(values)
    return data


def test_complete_matches_native_quantities_and_cash(inputs):
    r=compare(*inputs)
    assert r["comparison"]["status"]=="exact_complete_match"
    assert r["comparison"]["known_matching_prefix_rows"]==24
    a=r["export_audit"]
    assert a["raw_rows"]==26 and a["unique_rows"]==24 and a["idempotent_duplicate_rows"]==2
    n=a["full_export_totals"]
    assert (n["requested_lots"],n["accepted_lots"],n["executed_lots"],n["rejected_lots"])==(19,11,9,8)
    assert n["closed_unfilled_lots"]==2 and n["open_accepted_unfilled_lots"]==0
    assert n["cash_cents"]==3467 and n["fees_cents"]==18
    assert n["holdings_lots"]=={"ALPHA":2,"BETA":1}


def test_gap_quarantines_suffix_no_full_total(inputs):
    data=copy.deepcopy(inputs[0])
    data["rows"]=[r for r in data["rows"] if r["sequence"]!=9]
    r=compare(data,*inputs[1:])
    a=r["export_audit"]
    assert a["first_missing_sequence"]==9 and a["quarantined_after_gap_rows"]==15
    assert a["known_prefix"]["executed_lots"]==0 and a["known_prefix"]["cash_cents"]==6000
    assert a["full_export_totals"] is None and r["comparison"]["complete_ledger_matches_expected"] is None
    assert r["comparison"]["status"]=="known_prefix_match_full_unknown"


def test_prefix_unacknowledged_not_rejected(inputs):
    data=copy.deepcopy(inputs[0])
    data["coverage"]="prefix"
    data["rows"]=[r for r in data["rows"] if r["sequence"]<=1]
    r=compare(data,*inputs[1:])["export_audit"]
    assert r["known_prefix"]["unacknowledged_lots"]==4
    assert r["known_prefix"]["rejected_lots"]==0 and r["known_prefix"]["accepted_lots"]==0
    assert r["full_export_totals"] is None


def test_duplicate_conflicting_id_rejects(inputs):
    data=copy.deepcopy(inputs[0])
    data["rows"][-1]["lots"]=5
    with pytest.raises(ValueError,match="conflicting export event"):
        reconstruct(data)


def test_duplicate_sequence_different_id_rejects(inputs):
    data=copy.deepcopy(inputs[0])
    data["rows"][-1]["event_id"]="other"
    with pytest.raises(ValueError,match="conflicting source sequence"):
        reconstruct(data)


def test_backward_clock_and_source_sequence_rejected(inputs):
    data=_change(inputs,10,source_at="2026-01-01T09:00:06Z")
    with pytest.raises(ValueError,match="nonmonotone"):
        reconstruct(data)
    data=copy.deepcopy(inputs[0])
    data["rows"][2],data["rows"][3]=data["rows"][3],data["rows"][2]
    with pytest.raises(ValueError,match="nonmonotone"):
        reconstruct(data)


def test_fill_before_ack_not_inferred(inputs):
    data=_change(inputs,2,kind="partial",lots=1,price_cents=1000,gross_cents=1000,fee_cents=2)
    with pytest.raises(ValueError,match="fill requires acknowledged"):
        reconstruct(data)


def test_partial_cannot_mislabel_final_fill(inputs):
    data=_change(inputs,9,kind="executed")
    with pytest.raises(ValueError,match="label inconsistent"):
        reconstruct(data)


def test_wrong_fill_principal_or_limit_rejects(inputs):
    with pytest.raises(ValueError,match="principal"):
        reconstruct(_change(inputs,9,gross_cents=501))
    with pytest.raises(ValueError,match="limit"):
        reconstruct(_change(inputs,9,price_cents=501,gross_cents=501))


def test_valid_different_fee_detected_not_repaired(inputs):
    data=_change(inputs,9,fee_cents=3)
    r=compare(data,*inputs[1:])
    assert r["comparison"]["status"]=="mismatch"
    assert r["comparison"]["first_difference_ordinal"]==9
    assert r["comparison"]["complete_ledger_matches_expected"] is False
    assert r["export_audit"]["full_export_totals"]["cash_cents"]==3466


def test_terminal_status_not_inferred_from_quote(inputs):
    data=_change(inputs,11,kind="partial")
    with pytest.raises(ValueError,match="label inconsistent"):
        reconstruct(data)


def test_foreign_schema_and_extra_fields_rejected(inputs):
    data=copy.deepcopy(inputs[0])
    data["mode"]="live-broker"
    with pytest.raises(ValueError):
        parse_export(data)
    data=_change(inputs,9,broker_account="not-supported")
    with pytest.raises(ValueError):
        parse_export(data)


def test_expected_source_and_portfolio_identity_refused(inputs):
    with pytest.raises(ValueError):
        compare(*inputs[:-1],"0"*64)
    data=copy.deepcopy(inputs[0])
    data["initial_cash_cents"]=7000
    with pytest.raises(ValueError,match="initial cash"):
        compare(data,*inputs[1:])


def test_pin_and_exact_receipt(inputs,tmp_path):
    with pytest.raises(ValueError):
        load_inputs(FIX/"paper_neutral_export.json","0"*64,FIX/"multi_paper_signals.json",SIGNALS,
                    FIX/"multi_paper_quotes.json",QUOTES,PAPER)
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    assert b'"event_id"' not in raw and b'"order_id"' not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["comparison"]["status"]=="exact_complete_match"
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_export.py"),"run",
         "--export",str(FIX/"paper_neutral_export.json"),"--expected-export-sha256",EXPORT,
         "--signals",str(FIX/"multi_paper_signals.json"),"--expected-signals-sha256",SIGNALS,
         "--quotes",str(FIX/"multi_paper_quotes.json"),"--expected-quotes-sha256",QUOTES,
         "--expected-paper-receipt-sha256",PAPER,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
