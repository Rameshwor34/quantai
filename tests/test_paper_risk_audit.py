"""Hand thresholds, recovery, source-aware replay and local no-overwrite tests."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest

from quantai.multi_paper.schedule import schedule
from quantai.paper_risk_audit.audit import audit, recovery_oracle, run_audit
from quantai.paper_risk_audit.breaker import Breaker, Limits, breached, portfolio_nav
from quantai.paper_risk_audit.replay import load_inputs, receipt_bytes, verify_receipt

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
PLAN="74b97457d84a893bec51a780cce6c3eacc77febdf786bd94e1116a2e55153b7b"
SIGNALS="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QUOTES="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"
L=Limits(50,100,10,2)


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_risk_plan.json",PLAN,FIX/"multi_paper_signals.json",SIGNALS,
                       FIX/"multi_paper_quotes.json",QUOTES)


def test_exact_inclusive_threshold():
    assert not breached(10000,9951,50)
    assert breached(10000,9950,50)
    assert not breached(10001,9951,50)
    assert breached(10001,9950,50)
    assert not breached(10000,11000,50)


def test_policy_frozen_no_override():
    with pytest.raises(FrozenInstanceError):
        L.daily_loss_bps=100
    with pytest.raises(ValueError):
        Limits(True,100,10,2)
    b=Breaker(L)
    assert not hasattr(b,"override")


def test_portfolio_two_symbols_and_missing_mark():
    assert portfolio_nav(1000,{"A":2,"B":3},{"A":100,"B":200})==(1800,())
    assert portfolio_nav(1000,{"A":2,"B":3},{"A":100})==(None,("B",))
    assert portfolio_nav(1000,{"A":0},{})==(1000,())
    with pytest.raises(ValueError):
        portfolio_nav(1000,{"A":-1},{"A":100})


def test_daily_latch_same_day_no_override():
    b=Breaker(L)
    assert b.observe("2026-01-01T00:00:00Z",10000)["allow_next_baseline_intent"]
    r=b.observe("2026-01-01T00:00:01Z",9950)
    assert r["flags"]==["daily_loss"]
    assert not b.observe("2026-01-01T00:00:02Z",11000)["allow_next_baseline_intent"]
    assert not b.observe("2026-01-01T00:00:03Z",12000)["allow_next_baseline_intent"]


def test_peak_retained_across_days_recovery_requires_below_both():
    b=Breaker(L)
    b.observe("2026-01-01T00:00:00Z",10000)
    b.observe("2026-01-01T00:00:01Z",9900)
    r=b.observe("2026-01-02T00:00:00Z",9900)
    assert r["daily_reference_cents"]==9900 and r["peak_nav_cents"]==10000
    assert r["flags"]==["peak_drawdown"]
    assert not b.observe("2026-01-02T00:00:01Z",10000)["allow_next_baseline_intent"]
    assert not b.observe("2026-01-03T00:00:00Z",10000)["allow_next_baseline_intent"]
    assert b.observe("2026-01-03T00:00:01Z",10000)["allow_next_baseline_intent"]


def test_unknown_marks_reset_recovery_and_not_peak():
    b=Breaker(L)
    b.observe("2026-01-01T00:00:00Z",10000)
    u=b.observe("2026-01-01T00:00:01Z",None)
    assert u["peak_nav_cents"]==u["daily_reference_cents"]==10000
    assert not b.allowed
    b.observe("2026-01-01T00:00:02Z",10000)
    assert not b.allowed
    b.observe("2026-01-01T00:00:03Z",None)
    b.observe("2026-01-01T00:00:04Z",10000)
    assert not b.allowed
    b.observe("2026-01-01T00:00:05Z",10000)
    assert b.allowed


def test_pre_action_breach_cannot_be_hidden_by_baseline_recovery():
    b=Breaker(L)
    b.observe("2026-01-01T00:00:00Z",10000)
    r=b.observe("2026-01-01T00:00:01Z",10000,pre_nav=9950)
    assert "daily_loss" in r["flags"] and not b.allowed
    assert r["nav_cents"]==10000


def test_first_daily_reference_pre_action_and_single_tick():
    b=Breaker(L)
    r=b.observe("2026-01-01T00:00:00Z",9950,pre_nav=10000)
    assert r["daily_reference_cents"]==10000 and not b.allowed
    b.observe("2026-01-02T00:00:00Z",10000,pre_nav=10000)
    assert not b.allowed
    b.observe("2026-01-02T00:00:01Z",10000,pre_nav=None)
    assert not b.allowed and b.recovery==0


def test_zero_nav_and_clock_rejected():
    b=Breaker(L)
    assert not b.observe("2026-01-01T00:00:00Z",0)["allow_next_baseline_intent"]
    with pytest.raises(ValueError):
        b.observe("2026-01-01T00:00:00Z",10000)
    assert b.loss_latched_day=="2026-01-01"


def test_oracle_multiday():
    assert recovery_oracle(L)["allowed_vector"]==[True,False,False,False,False,True,False,False,True]


def test_source_audit_base_and_prefix(inputs):
    r=run_audit(*inputs)
    assert r["causal_shadow_prefix_equal"] and not r["override_permitted"]
    assert r["full"]["baseline_receipt_sha256"]=="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"
    assert r["full"]["ending_baseline_cash_cents"]==3467
    assert r["full"]["ending_baseline_holdings_lots"]=={"ALPHA":2,"BETA":1}
    assert r["full"]["baseline_fees_cents"]==18
    assert r["full"]["unknown_nav_samples"]==7
    assert r["full"]["final_nav_cents"] is None
    assert r["full"]["native_submit_shadow_counts"]=={"would_allow":4,"would_block":4}
    assert r["full"]["baseline_fill_events_during_shadow_block"]==4


def test_tampered_baseline_rejected(inputs):
    plan,s,q,_,_=inputs
    w=schedule(s,q)
    trace=copy.deepcopy(w.paper_trace)
    next(v for v in trace if v["result"]["fills"])["result"]["fills"][0]["fee_cents"]+=1
    with pytest.raises(ArithmeticError):
        audit(s,q,plan.limits,replace(w,paper_trace=trace))


def test_policy_pin_and_receipt_recompute(inputs,tmp_path):
    with pytest.raises(ValueError):
        load_inputs(FIX/"paper_risk_plan.json","0"*64,FIX/"multi_paper_signals.json",SIGNALS,
                    FIX/"multi_paper_quotes.json",QUOTES)
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs) and b'"signal_id"' not in raw and b'"order_id"' not in raw
    p=tmp_path/"audit.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["causal_shadow_prefix_equal"]
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_risk.py"),"run",
         "--plan",str(FIX/"paper_risk_plan.json"),"--expected-plan-sha256",PLAN,
         "--signals",str(FIX/"multi_paper_signals.json"),"--expected-signals-sha256",SIGNALS,
         "--quotes",str(FIX/"multi_paper_quotes.json"),"--expected-quotes-sha256",QUOTES,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
