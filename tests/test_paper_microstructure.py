"""Hand-generated causal venue proxy tests; no actual matching or execution."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_microstructure.model import load_fixture, parse_fixture
from quantai.paper_microstructure.replay import check_fills, receipt_bytes, replay, study, verify_receipt

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"/"paper_microstructure.json"
PIN="497b3eb9f90ca41119e71ceba90d7a3d1d98e4e04d30d19332a6ade8f3360edd"


@pytest.fixture(scope="module")
def data():
    return load_fixture(FIX,PIN)


def _quote(trace,at):
    return next(r for r in trace if r["kind"]=="quote" and r["at_ms"]==at)


def test_hand_ack_priority_queue_capacity(data):
    t=replay(data).trace
    assert _quote(t,6)["filled"]==[]
    q=_quote(t,7)
    assert [(f["order_id"],f["lots"]) for f in q["filled"]]==[("a-fast",3)]
    assert q["queue_consumed"]==1 and q["buy_capacity_used"]==4
    q=_quote(t,9)
    assert [(f["order_id"],f["lots"]) for f in q["filled"]]==[("a-slow",1)]
    assert q["queue_consumed"]==1 and q["buy_capacity_used"]==2


def test_cancel_latency_partial_and_terminal_race(data):
    t=replay(data).trace
    assert _quote(t,11)["filled"][0]["lots"]==1
    assert _quote(t,14)["filled"]==[]
    cancel=next(v for v in t if v["outcome"]=="cancel_effective")
    assert cancel["at_ms"]==14 and cancel["cancelled_lots"]==2
    assert _quote(t,22)["filled"][0]["lots"]==1
    assert next(v for v in t if v["outcome"]=="cancel_race_already_terminal")["at_ms"]==23


def test_no_cross_symbol_and_declared_queue_ahead(data):
    t=replay(data).trace
    assert _quote(t,8)["filled"]==[]
    q=_quote(t,15)
    assert q["queue_consumed"]==1
    assert all(f["symbol"]=="B" for f in q["filled"])
    assert sum(f["lots"] for f in q["filled"])==2


def test_stale_wrong_future_conflict_no_fill(data):
    t=replay(data).trace
    expected={25:"crossed_or_stale_quote_quarantined",28:"wrong_source_ignored",31:"duplicate_quote_ignored",
              32:"conflicting_quote_quarantined",35:"future_quote_quarantined"}
    for at,reason in expected.items():
        q=_quote(t,at)
        assert q["outcome"]==reason and not q.get("filled")
    assert sum(v["outcome"]=="ack_rejected_missing_or_stale_mark" for v in t)==3


def test_ack_reservations_cash_and_inventory(data):
    r=study(data)
    a,b=r["prefix"],r["full"]
    assert a["reserved_cash_cents"]==200 and a["open_unfilled_lots"]==2
    assert b["reserved_cash_cents"]==b["reserved_sell_lots"]==0
    assert b["outcome_counts"]["ack_rejected_cash"]==1
    assert b["outcome_counts"]["ack_rejected_inventory"]==1
    assert b["requested_lots"]==120==b["rejected_lots"]+b["filled_lots"]+b["cancelled_unfilled_lots"]


def test_exact_full_ledger_and_prefix(data):
    r=study(data)
    f=r["full"]
    assert r["future_append_prefix_equal"] and r["full_fill_audit"]["independent_fifo_queue_reconciled"]
    assert f["cash_cents"]==4703==5000-600+303
    assert f["holdings_lots"]=={"A":2,"B":2}
    assert (f["filled_lots"],f["queue_proxy_consumed_lots"])==(10,3)
    assert r["full_fill_audit"]["quantity_weighted_ms"]["submit_to_ack_lot_ms"]==14
    assert r["full_fill_audit"]["quantity_weighted_ms"]["ack_to_market_lot_ms"]==29
    assert not r["actual_execution_implemented"]


def test_nonzero_market_observation_delay_variant(data):
    a=copy.deepcopy(data)
    q=next(e for e in a["events"] if e["at_ms"]==7)
    q["market_ms"]=6
    r=study(a)
    assert r["full_fill_audit"]["quantity_weighted_ms"]["market_to_observed_lot_ms"]==3
    assert r["full"]["cash_cents"]==4703


def test_independent_fill_oracle_detects_tamper(data):
    e=replay(data)
    q=_quote(e.trace,7)
    q["filled"][0]["lots"]=2
    with pytest.raises(ArithmeticError,match="FIFO"):
        check_fills(data,e)


def test_off_tick_and_clock_duplicates_rejected(data):
    a=copy.deepcopy(data)
    a["events"][1]["at_ms"]=a["events"][0]["at_ms"]
    with pytest.raises(ValueError,match="strictly increase"):
        parse_fixture(a)
    a=copy.deepcopy(data)
    a["instruments"][0]["tick_cents"]=2
    with pytest.raises(ValueError,match="tick"):
        parse_fixture(a)


def test_no_real_mode_or_extra_transport_field(data):
    a=copy.deepcopy(data)
    a["mode"]="live"
    with pytest.raises(ValueError):
        parse_fixture(a)
    a=copy.deepcopy(data)
    a["events"][0]["endpoint"]="not-supported"
    with pytest.raises(ValueError):
        parse_fixture(a)


def test_independent_pin_and_repeat(data,tmp_path):
    with pytest.raises(ValueError):
        load_fixture(FIX,"0"*64)
    raw=receipt_bytes(data)
    assert raw==receipt_bytes(data) and b'"order_id"' not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),data)["future_append_prefix_equal"]
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),data)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_microstructure.py"),"run",
         "--fixture",str(FIX),"--expected-fixture-sha256",PIN,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
