"""Fixed generated stress grid, explicit timing, holdout and exact fill controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from quantai.multi_paper.schedule import schedule
from quantai.multi_paper_stress.model import (
    Capacity,
    Case,
    QuoteDisruption,
    SignalDelay,
    parse_plan,
    plan_bytes,
)
from quantai.multi_paper_stress.replay import load_inputs, load_plan, receipt_bytes, verify_receipt
from quantai.multi_paper_stress.study import audit_paper_events, run_study
from quantai.multi_paper_stress.transform import transform
from quantai.quote_stream.model import NS, canonical, clock

ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/"scripts/fixtures/multi_paper_stress_plan.json"
SIGNALS=ROOT/"scripts/fixtures/multi_paper_signals.json"
QUOTES=ROOT/"scripts/fixtures/multi_paper_quotes.json"
PP="641a3927fe2c516662ddf0d7758603b2e981ddec8f68cbfd818f9237ade84048"
SP="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QP="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"


def stamp(n):
    return f"2026-01-01T09:00:{n:02d}Z"


def fixture():
    return load_inputs(PLAN,PP,SIGNALS,SP,QUOTES,QP)


def cases():
    return {v["case"]["case_id"]:v for v in run_study(*fixture())["scenarios"]}


def mapped(result,key):
    return next(v for v in result["full"]["mapped_instruments"] if v["stream_id"]==key)


def summary(result):
    return result["full"]["paper_summary_at_last_engine_event"]


def test_exact_plan_and_independent_source_pair_pins():
    p,s,q,sp,qp=fixture()
    assert parse_plan(p.document())==p
    assert plan_bytes(p)==PLAN.read_bytes()
    with pytest.raises(ValueError,match="independent"):
        load_plan(PLAN,"0"*64)
    with pytest.raises(ValueError,match="source pair"):
        load_inputs(PLAN,PP,SIGNALS,"0"*64,QUOTES,QP)
    with pytest.raises(ValueError,match="pins"):
        run_study(p,s,q,sp,"0"*64)
    with pytest.raises(ValueError):
        parse_plan({**p.document(),"mode":"live"})
    with pytest.raises(ValueError):
        parse_plan({**p.document(),"credential":"x"})
    with pytest.raises(ValueError,match="duplicate stress"):
        replace(p,cases=p.cases+(replace(p.cases[1],case_id="duplicate"),))
    with pytest.raises(ValueError,match="first unchanged"):
        replace(p,cases=p.cases[::-1])
    with pytest.raises(ValueError,match="strictly after"):
        replace(p,cases=(p.cases[0],replace(p.cases[4],quote_disruption=
                                           replace(p.cases[4].quote_disruption,start_at=stamp(10)))))


def test_baseline_exact_uninterrupted_and_fixed_case_order_not_ranked():
    p,s,q,_,_=fixture()
    result=run_study(*fixture())
    assert result["cases_count"]==8 and result["selection_performed"] is False
    assert [r["case"]["case_id"] for r in result["scenarios"]]==[c.case_id for c in p.cases]
    base=result["scenarios"][0]
    assert base["full"]["receipt_sha256"]==schedule(s,q).receipt["receipt_sha256"]=="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"
    assert summary(base)["ending_cash_cents"]==3467 and summary(base)["filled_lots"]==9
    assert base["observed_holdout"]["principal_sell_cents"]==2485
    assert base["observed_holdout"]["fees_cents"]==6
    assert base["observed_holdout"]["cash_change_cents"]==2479


def test_fee_stress_independent_hand_arithmetic_no_hidden_market_changes():
    p,s,q,_,_=fixture()
    changed,eq,counts=transform(s,q,p.cases[1])
    assert eq==q and changed.signals==s.signals
    assert changed.policy.fee_cents_per_lot==10 and not counts["quote_market_payload_rewrites"]
    rows=cases()
    original,fee=summary(rows["BASE"]),summary(rows["FEE-HIGH"])
    assert fee["filled_lots"]==original["filled_lots"]==9
    assert fee["fees_cents"]==90 and original["fees_cents"]==18
    assert fee["ending_cash_cents"]==original["ending_cash_cents"]-(10-2)*9==3395
    assert rows["FEE-HIGH"]["observed_holdout"]["cash_change_cents"]==2455


def test_tight_gross_and_capacity_not_optimized_or_called_real_liquidity():
    r=cases()
    gross=r["GROSS-TIGHT"]["full"]["processed_engine_gross_proxy"]
    assert gross["max_known_cents"]==3500
    assert r["GROSS-TIGHT"]["full"]["paper_risk_reasons"]["gross_limit"]==1
    assert summary(r["GROSS-TIGHT"])["ending_cash_cents"]==4987
    assert r["CAP-LOW"]["independent_fill_checks"]["side_capacity_breaches"]==0
    assert mapped(r["CAP-LOW"],"alpha-iex")["buy_filled_lots"]==3
    assert summary(r["CAP-LOW"])["ending_cash_cents"]==3476
    assert r["CAP-LOW"]["observed_holdout"]["principal_buy_cents"]==1000


def test_prospective_outage_preserves_prefix_and_missing_beta_has_zero_holdout_fills():
    p,s,q,_,_=fixture()
    changed,tape,counts=transform(s,q,p.cases[4])
    assert counts["dropped_quote_rows"]==3 and len(tape.envelopes)==len(q.envelopes)-3
    assert changed.signals==s.signals and tape.streams==q.streams
    # Exact retained original rows preserve payload and clock representation.
    assert tape.envelopes==tuple(e for e in q.envelopes if not (
        e.stream_id=="beta-sip" and stamp(11)<=e.arrival_at<=stamp(18)))
    r=cases()["OUTAGE-B"]
    assert r["prefix_proof"]["prospective_only_baseline_prefix_equal"]
    assert r["independent_fill_checks"]["holdout_fill_events_by_stream"]["beta-sip"]==0
    assert mapped(r,"beta-sip")["sell_filled_lots"]==0
    assert summary(r)["ending_cash_cents"]==2974


def test_explicit_delay_keeps_market_payload_and_signal_identities_and_refuses_stale():
    p,s,q,_,_=fixture()
    changed,tape,counts=transform(s,q,p.cases[5])
    assert counts["delayed_quote_rows"]==3
    assert changed.signals==s.signals and len(q.envelopes)==len(tape.envelopes)
    deltas=[]
    for old,new in zip(q.envelopes,tape.envelopes,strict=True):
        assert old.payload_json==new.payload_json and old.stream_id==new.stream_id
        deltas.append(clock(new.arrival_at)[0]-clock(old.arrival_at)[0])
    assert deltas.count(12*NS)==3 and set(deltas)=={0,12*NS}
    r=cases()["DELAY-B"]
    assert r["prefix_proof"]["prospective_only_baseline_prefix_equal"]
    assert mapped(r,"beta-sip")["admission_counts"]["stale_quote"]==3
    assert mapped(r,"alpha-iex")["admission_counts"]["global_arrival_out_of_order"]==4
    assert r["independent_fill_checks"]["holdout_fill_events_by_stream"]["beta-sip"]==0
    assert r["independent_fill_checks"]["native_stale_quote_fills"]==0


def test_signal_delay_changes_only_availability_and_halt_cannot_be_overtaken():
    p,s,q,_,_=fixture()
    changed,tape,counts=transform(s,q,p.cases[6])
    assert tape==q and counts["delayed_submit_signals"]==1
    pairs=[(a,b) for a,b in zip(s.signals,changed.signals,strict=True) if a!=b]
    assert len(pairs)==1
    a,b=pairs[0]
    assert a.signal_id=="sell-b" and b.available_at==stamp(13)
    assert a.content_sha256==b.content_sha256 and a.issued_at==b.issued_at==stamp(12)
    assert replace(b,available_at=a.available_at)==a
    assert cases()["SIGNAL-LATE"]["full"]["signal_counts"]["signal_clock_collision"]==4
    bad=Case("halt-overtake",None,None,None,(),None,SignalDelay("beta-sip",stamp(12),stamp(12),10))
    with pytest.raises(ValueError,match="overtake"):
        transform(s,q,bad)


def test_every_scenario_causal_holdout_identity_and_no_selection():
    result=run_study(*fixture())
    for row in result["scenarios"]:
        proof=row["prefix_proof"]
        assert proof["chronological_decision_prefix_equal"] and proof["late_rejection_prefix_equal"] and proof["paper_event_prefix_equal"]
        a=row["independent_fill_checks"]
        assert a["source_stale_or_missing_applied_quotes"]==0
        assert a["native_stale_quote_fills"]==a["noncausal_or_cross_symbol_fills"]==a["side_capacity_breaches"]==0
        h=row["observed_holdout"]
        assert h["cash_change_cents"]==-h["principal_buy_cents"]+h["principal_sell_cents"]-h["fees_cents"]
        assert h["fill_events"]==a["holdout_fill_events"]
        assert sum(v["fill_events"] for v in h["instruments"])==h["fill_events"]
    combined=result["scenarios"][-1]
    assert summary(combined)["ending_cash_cents"]==6000 and summary(combined)["filled_lots"]==0
    assert combined["full"]["signal_counts"]["shared_exposure_quote_stale"]==1
    assert combined["observed_holdout"]["filled_lots"]==0
    assert result["selection_performed"] is False


def test_invalid_policy_and_unmatched_disruptions_fail_closed():
    p,s,q,_,_=fixture()
    for case in (Case("equal-fee",2,None,None,(),None,None),
                 Case("looser-gross",None,5001,None,(),None,None),
                 Case("looser-age",None,None,11,(),None,None),
                 Case("larger-cap",None,None,None,(Capacity("beta-sip",2),),None,None),
                 Case("alternate-cap",None,None,None,(Capacity("alpha-alt-sip",1),),None,None),
                 Case("no-quote-change",None,None,None,(),QuoteDisruption("beta-sip","drop",stamp(50),stamp(51),0),None),
                 Case("no-signal-change",None,None,None,(),None,SignalDelay("beta-sip",stamp(50),stamp(51),1))):
        with pytest.raises(ValueError):
            transform(s,q,case)


def test_invalid_cutoff_not_observed_and_noncontiguous_late_input():
    p,s,q,sp,qp=fixture()
    # Remove prospective cases to isolate cutoff mechanics.
    for at in ("2026-01-01T09:00:10.5Z",stamp(22)):
        bad=replace(p,cutoff_at=at,cases=p.cases[:2])
        with pytest.raises(ValueError):
            run_study(bad,s,q,sp,qp)


def test_independent_quote_and_fill_audit_detects_tampering():
    p,s,q,_,_=fixture()
    w=schedule(s,q)
    trace=list(w.paper_trace)
    i=next(i for i,r in enumerate(trace) if r["result"]["fills"])
    row=trace[i]
    changed={"event":{**row["event"],"ask_cents":row["event"]["ask_cents"]+5},"result":row["result"]}
    invalid=replace(w,paper_trace=tuple(trace[:i]+[changed]+trace[i+1:]))
    with pytest.raises(ArithmeticError,match="transformed input"):
        audit_paper_events(s,q,invalid,clock(p.cutoff_at)[0])
    fills=[{**row["result"]["fills"][0],"symbol":"OTHER"}]+row["result"]["fills"][1:]
    tamper={"event":row["event"],"result":{**row["result"],"fills":fills}}
    invalid2=replace(w,paper_trace=tuple(trace[:i]+[tamper]+trace[i+1:]))
    with pytest.raises(ArithmeticError,match="cross-symbol"):
        audit_paper_events(s,q,invalid2,clock(p.cutoff_at)[0])


def test_aggregate_receipt_exact_repeat_no_raw_and_tamper(tmp_path):
    f=fixture()
    raw=receipt_bytes(*f)
    assert raw==receipt_bytes(*f)
    assert b'"payload_json"' not in raw and b'"wire_symbol"' not in raw
    assert b'"signal_id"' not in raw and b'"order_id"' not in raw and b'"paper_trace"' not in raw
    path=tmp_path/"receipt.json"
    path.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert verify_receipt(path,pin,*f)==run_study(*f)
    v=json.loads(raw)
    v["selection_performed"]=True
    altered=canonical(v)+b"\n"
    path.write_bytes(altered)
    with pytest.raises(ValueError,match="replay"):
        verify_receipt(path,hashlib.sha256(altered).hexdigest(),*f)


def test_actual_local_cli_fresh_and_source_files_unchanged(tmp_path):
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts/audit_multi_paper_stress.py")]
    args=["--plan",str(PLAN),"--expected-plan-sha256",PP,"--signals",str(SIGNALS),
          "--expected-signals-sha256",SP,"--quotes",str(QUOTES),"--expected-quotes-sha256",QP]
    original={p:p.read_bytes() for p in (PLAN,SIGNALS,QUOTES)}
    out=tmp_path/"receipt.json"
    proc=subprocess.run(cmd+["run",*args,"--out",str(out)],capture_output=True,text=True,check=False)
    assert proc.returncode==0,proc.stderr
    raw=out.read_bytes()
    proc=subprocess.run(cmd+["verify",*args,"--receipt",str(out),"--expected-receipt-sha256",
                            hashlib.sha256(raw).hexdigest()],capture_output=True,text=True,check=False)
    assert proc.returncode==0,proc.stderr
    proc=subprocess.run(cmd+["run",*args,"--out",str(out)],capture_output=True,text=True,check=False)
    assert proc.returncode!=0 and out.read_bytes()==raw
    assert {p:p.read_bytes() for p in original}==original
