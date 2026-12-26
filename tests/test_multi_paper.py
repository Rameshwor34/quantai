"""Generated shared-account multi-instrument paper controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from quantai.multi_paper.model import Mapping, fixture_bytes, parse_fixture
from quantai.multi_paper.replay import load_pair, receipt_bytes, verify_receipt
from quantai.multi_paper.schedule import schedule
from quantai.quote_stream.model import Envelope, canonical, normalize, sha, strict_json

ROOT=Path(__file__).resolve().parents[1]
SIGNALS=ROOT/"scripts/fixtures/multi_paper_signals.json"
QUOTES=ROOT/"scripts/fixtures/multi_paper_quotes.json"
SP="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QP="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"


def stamp(n):
    return f"2026-01-01T09:00:{n:02d}Z"


def fixture():
    return load_pair(SIGNALS,SP,QUOTES,QP)


def repin(original,quotes,**changes):
    return replace(original,quote_fixture_file_sha256=hashlib.sha256(canonical(quotes.document())+b"\n").hexdigest(),
                   quote_fixture_sha256=sha(quotes.document()),**changes)


def mapped(receipt,key):
    return next(v for v in receipt["mapped_instruments"] if v["stream_id"]==key)


def signal_with_quote(signal,stream,envelope,at,*,id=None):
    normal=normalize(stream,envelope)
    return replace(signal,signal_id=id or signal.signal_id,issued_at=stamp(at),available_at=stamp(at),
                   evidence_sha256=normal.content_sha256,evidence_event_at=normal.event_at[:19]+"Z",
                   evidence_observed_at=normal.arrival_at[:19]+"Z")


def test_strict_two_pins_mapping_and_feed_uniqueness():
    s,q=fixture()
    assert parse_fixture(s.document())==s
    assert len(s.mappings)==2
    with pytest.raises(ValueError,match="quote file pin"):
        load_pair(SIGNALS,SP,QUOTES,"0"*64)
    with pytest.raises(ValueError,match="canonical"):
        schedule(replace(s,quote_fixture_sha256="0"*64),q)
    with pytest.raises(ValueError,match="duplicate"):
        replace(s,mappings=(s.mappings[0],replace(s.mappings[1],wire_symbol=s.mappings[0].wire_symbol)))
    with pytest.raises(ValueError,match="duplicate"):
        replace(s,mappings=(s.mappings[0],replace(s.mappings[1],paper_symbol=s.mappings[0].paper_symbol)))
    with pytest.raises(ValueError,match="mapped"):
        schedule(replace(s,mappings=(replace(s.mappings[0],feed="sip"),s.mappings[1])),q)
    with pytest.raises(ValueError,match="halt authority"):
        replace(s,halt_authority_stream_id="unknown")
    with pytest.raises(ValueError):
        parse_fixture({**s.document(),"mode":"live"})


def test_independent_shared_ledger_hand_oracle_and_per_instrument_reconcile():
    w=schedule(*fixture())
    r=w.receipt
    total=r["paper_summary_at_last_engine_event"]
    a,b=mapped(r,"alpha-iex"),mapped(r,"beta-sip")
    assert (a["buy_filled_lots"],a["sell_filled_lots"],a["ending_lots"])==(4,2,2)
    assert (b["buy_filled_lots"],b["sell_filled_lots"],b["ending_lots"])==(2,1,1)
    assert (a["buy_principal_cents"],a["sell_principal_cents"],a["fees_cents"])==(4000,1990,12)
    assert (b["buy_principal_cents"],b["sell_principal_cents"],b["fees_cents"])==(1000,495,6)
    assert total["ending_cash_cents"]==6000-5000+2485-18==3467
    assert total["ending_bid_nav_cents"]==3467+2*990+490==5937
    assert total["max_reserved_cash_cents"]==4*1002+2*502==5012
    assert total["reserved_cash_cents"]==a["reserved_sell_lots"]==b["reserved_sell_lots"]==0
    assert total["requested_lots"]==19==total["filled_lots"]+total["rejected_lots"]+total["closed_unfilled_lots"]
    assert total["filled_lots"]==9 and total["rejected_lots"]==8 and total["closed_unfilled_lots"]==2
    assert total["cash_residual_cents"]==total["max_position_residual_lots"]==0
    assert r["last_engine_clock"]==stamp(19) and r["forward_terminal_nav_cents"] is None
    assert r["processed_engine_gross_proxy"]=={"known_samples":20,"unknown_samples":0,"max_known_cents":5000}


def test_actual_shared_risk_gate_reasons_competing_orders_and_halt():
    w=schedule(*fixture())
    assert w.receipt["paper_risk_reasons"]=={
        "gross_limit":1,"insufficient_unreserved_cash":1,"insufficient_unreserved_lots":1,"paper_halted":1}
    records={r["signal_id"]:r for r in w.decision_trace if r["signal_id"]!="buy-a"}
    assert records["cash-b"]["reason"]=="insufficient_unreserved_cash"
    assert records["gross-b"]["reason"]=="gross_limit"
    assert records["oversell-a"]["reason"]=="insufficient_unreserved_lots"
    assert records["unauth-halt"]["status"]=="unauthorized_halt"
    assert records["after-halt-b"]["reason"]=="paper_halted"
    state=w.receipt["paper_summary_at_last_engine_event"]["states"]
    assert state=={"cancelled":2,"expired":0,"filled":2,"open":0,"partial":0,"rejected":4}


def test_actual_later_market_clock_fill_no_cross_symbol_and_independent_partials():
    w=schedule(*fixture())
    orders={}
    fills=[]
    clocks=[]
    for row in w.paper_trace:
        e=row["event"]
        clocks.append(e.get("at",e.get("observed_at")))
        if e["kind"]=="submit":
            orders[e["command_id"]]=e
        for fill in row["result"]["fills"]:
            o=orders[fill["order_id"]]
            assert fill["symbol"]==e["symbol"]==o["symbol"]
            assert e["event_at"]>o["at"]
            fills.append((fill["symbol"],fill["side"],fill["lots"],fill["price_cents"]))
    assert fills==[("BETA","buy",1,500),("ALPHA","buy",2,1000),("BETA","buy",1,500),
                   ("ALPHA","buy",2,1000),("ALPHA","sell",2,995),("BETA","sell",1,495)]
    assert clocks==sorted(set(clocks))
    same=next(r for r in w.paper_trace if r["event"].get("observed_at")==stamp(6))
    assert same["event"]["event_at"]==stamp(2) and not same["result"]["fills"]
    assert w.receipt["same_market_time_open_order_observations_no_fill"]==1


def test_global_ambiguity_and_halt_priority_never_shift_time():
    w=schedule(*fixture())
    r=w.receipt
    assert r["global_quote_collision_groups"]==1
    assert r["signal_counts"]["signal_clock_collision"]==2
    assert r["signal_counts"]["quote_clock_collision"]==1
    assert r["signal_counts"]["halt_priority_collision"]==1
    assert r["selected_quote_envelopes"]==18 and r["ignored_other_stream_envelopes"]==1
    assert mapped(r,"alpha-iex")["paper_quote_outcomes"]=={
        "applied":6,"global_quote_clock_collision":1,"halt_tie_suppression":1}
    assert mapped(r,"beta-sip")["paper_quote_outcomes"]=={
        "applied":5,"global_quote_clock_collision":1,"halt_tie_suppression":1}
    assert not any(v["event"].get("observed_at") in (stamp(16),stamp(20)) for v in w.paper_trace)
    assert next(v for v in w.paper_trace if v["event"]["kind"]=="halt")["event"]["at"]==stamp(16)


def test_strictly_future_suffix_cannot_change_prior_trace_and_sale_reservations():
    s,q=fixture()
    q0=replace(q,envelopes=q.envelopes[:8])
    s0=repin(s,q0,signals=s.signals[:7])
    early=schedule(s0,q0)
    full=schedule(s,q)
    assert full.paper_trace[:len(early.paper_trace)]==early.paper_trace
    assert full.decision_trace[:len(early.decision_trace)]==early.decision_trace
    r=early.receipt
    assert mapped(r,"alpha-iex")["reserved_sell_lots"]==3
    assert mapped(r,"beta-sip")["reserved_sell_lots"]==2
    assert r["paper_summary_at_last_engine_event"]["ending_cash_cents"]==988
    assert r["forward_terminal_nav_cents"]==5938


def test_invalid_latest_other_exposure_blocks_buy_and_pending_buy_projection():
    s,q=fixture()
    a0,alt,b1=q.envelopes[:3]
    crossed=json.loads(a0.payload_json)
    crossed.update(bp=10.05,ap=10.00,t=stamp(5))
    bad=Envelope(a0.stream_id,stamp(5),json.dumps(crossed))
    b7=q.envelopes[4]
    tape=replace(q,envelopes=(a0,alt,b1,bad,b7))
    extra=replace(s.signals[2],signal_id="new-b",issued_at=stamp(6),available_at=stamp(6),lots=1)
    candidate=repin(s,tape,signals=s.signals[:3]+(extra,))
    w=schedule(candidate,tape)
    assert w.receipt["signal_counts"]["shared_exposure_quote_unusable"]==1
    assert mapped(w.receipt,"beta-sip")["paper_quote_outcomes"]["shared_exposure_quote_unusable"]==1
    assert w.receipt["paper_summary_at_last_engine_event"]["filled_lots"]==0
    assert w.receipt["paper_summary_at_last_engine_event"]["reserved_cash_cents"]==5012


def test_stale_other_pending_exposure_refuses_new_buy():
    s,q=fixture()
    a0,alt,b1=q.envelopes[:3]
    b4_payload=json.loads(b1.payload_json)
    b4_payload["t"]=stamp(4)
    b4=Envelope(b1.stream_id,stamp(4),json.dumps(b4_payload))
    tape=replace(q,envelopes=(a0,alt,b4))
    first=replace(s.signals[0],issued_at=stamp(1),available_at=stamp(1))
    second=signal_with_quote(s.signals[2],q.streams[1],b4,5)
    candidate=repin(s,tape,signals=(first,second),max_evidence_age_seconds=3)
    w=schedule(candidate,tape)
    assert w.receipt["signal_counts"]["paper_submitted"]==1
    assert w.receipt["signal_counts"]["shared_exposure_quote_stale"]==1


def test_three_instruments_supported_but_shared_position_limit_applies():
    s,q=fixture()
    a0,alt,b1=q.envelopes[:3]
    c=replace(q.streams[1],stream_id="gamma-iex",wire_symbol="DEMC",feed="iex",paper_symbol="GAMMA")
    payload=json.loads(b1.payload_json)
    payload.update(S="DEMC",t=stamp(3),bp=1.95,ap=2.00)
    c3=Envelope(c.stream_id,stamp(3),json.dumps(payload))
    tape=replace(q,streams=q.streams+(c,),envelopes=(a0,alt,b1,c3))
    c_map=Mapping("STRATEGY-GAMMA",c.stream_id,c.source,c.schema,c.feed,c.wire_symbol,c.paper_symbol)
    candidate=replace(s.signals[2],signal_id="buy-c",stream_id=c.stream_id,wire_symbol=c.wire_symbol,
                      strategy_id=c_map.strategy_id,feed=c.feed,lots=1,limit_cents=200)
    candidate=signal_with_quote(candidate,c,c3,5)
    policy=replace(s.policy,initial_cash_cents=100000,max_gross_cents=100000,max_positions=2)
    f=repin(s,tape,mappings=s.mappings+(c_map,),signals=(s.signals[0],s.signals[2],candidate),policy=policy)
    assert schedule(f,tape).receipt["paper_risk_reasons"]=={"position_limit":1}
    three=replace(f,policy=replace(policy,max_positions=3))
    assert schedule(three,tape).receipt["signal_counts"]["paper_submitted"]==3


def test_same_ticker_other_feed_evidence_and_source_duplicate_conflict_refused():
    s,q=fixture()
    alternate=normalize(q.streams[2],q.envelopes[1])
    wrong=replace(s.signals[0],evidence_sha256=alternate.content_sha256)
    q0=replace(q,envelopes=q.envelopes[:3])
    w=schedule(repin(s,q0,signals=(wrong,)),q0)
    assert w.receipt["signal_counts"]["evidence_identity_mismatch"]==1
    r=schedule(s,q).receipt
    assert mapped(r,"alpha-iex")["admission_counts"]["timestamp_conflict"]==1
    assert mapped(r,"beta-sip")["admission_counts"]["duplicate_exact_wire"]==1
    assert mapped(r,"beta-sip")["admission_counts"]["global_arrival_out_of_order"]==1


def test_out_of_order_quote_and_signal_append_cannot_reinsert_old_events():
    s,q=fixture()
    old=schedule(s,q)
    extra=replace(q.envelopes[2],arrival_at=stamp(3))
    tape=replace(q,envelopes=q.envelopes+(extra,))
    late=replace(s.signals[0],signal_id="extra-late",available_at=stamp(2))
    w=schedule(repin(s,tape,signals=s.signals+(late,)),tape)
    assert w.paper_trace==old.paper_trace
    assert w.decision_trace[:len(old.decision_trace)]==old.decision_trace
    assert mapped(w.receipt,"beta-sip")["admission_counts"]["global_arrival_out_of_order"]==2


def test_exact_aggregate_receipt_no_raw_events_tamper(tmp_path):
    s,q=fixture()
    raw=receipt_bytes(s,q)
    assert raw==receipt_bytes(s,q)
    for token in (b'"signal_id"',b'"order_id"',b'"wire_symbol"',b'"payload_json"',b'"paper_trace"'):
        assert token not in raw
    path=tmp_path/"receipt.json"
    path.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert verify_receipt(path,s,q,pin)==schedule(s,q).receipt
    changed=strict_json(raw)
    changed["mapped_instruments"][0]["ending_lots"]+=1
    altered=canonical(changed)+b"\n"
    path.write_bytes(altered)
    with pytest.raises(ValueError,match="replay"):
        verify_receipt(path,s,q,hashlib.sha256(altered).hexdigest())


def test_actual_local_cli_fresh_path_and_exact_reverify(tmp_path):
    path=tmp_path/"receipt.json"
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts/audit_multi_paper.py")]
    args=["--signals",str(SIGNALS),"--expected-signals-sha256",SP,"--quotes",str(QUOTES),"--expected-quotes-sha256",QP]
    r=subprocess.run(cmd+["run",*args,"--out",str(path)],capture_output=True,text=True,check=False)
    assert r.returncode==0,r.stderr
    raw=path.read_bytes()
    r=subprocess.run(cmd+["verify",*args,"--receipt",str(path),"--expected-receipt-sha256",
                          hashlib.sha256(raw).hexdigest()],capture_output=True,text=True,check=False)
    assert r.returncode==0,r.stderr
    r=subprocess.run(cmd+["run",*args,"--out",str(path)],capture_output=True,text=True,check=False)
    assert r.returncode!=0 and path.read_bytes()==raw
    assert fixture_bytes(fixture()[0])==SIGNALS.read_bytes()


def test_issue_requires_strictly_prior_own_quote_not_post_issue_or_other_symbol():
    s,q=fixture()
    a0,alt,b1=q.envelopes[:3]
    base=replace(q,envelopes=(a0,alt,b1))
    same=replace(s.signals[2],issued_at=stamp(1),available_at=stamp(2))
    assert schedule(repin(s,base,signals=(same,)),base).receipt["signal_counts"]["evidence_not_before_issue"]==1
    # Another instrument's new quote is not a replacement for B's exact
    # previously observed evidence; it does not invalidate B by itself.
    payload=json.loads(a0.payload_json)
    payload["t"]=stamp(3)
    a3=Envelope(a0.stream_id,stamp(3),json.dumps(payload))
    tape=replace(q,envelopes=(a0,alt,b1,a3))
    intent=replace(s.signals[2],issued_at=stamp(2),available_at=stamp(4))
    assert schedule(repin(s,tape,signals=(intent,)),tape).receipt["signal_counts"]["paper_submitted"]==1
    payload=json.loads(b1.payload_json)
    payload["t"]=stamp(3)
    b3=Envelope(b1.stream_id,stamp(3),json.dumps(payload))
    tape2=replace(q,envelopes=(a0,alt,b1,b3))
    assert schedule(repin(s,tape2,signals=(intent,)),tape2).receipt["signal_counts"]["evidence_not_before_issue"]==1


def test_stale_and_future_issue_reject_without_native_order():
    s,q=fixture()
    tape=replace(q,envelopes=q.envelopes[:3])
    future=replace(s.signals[0],issued_at=stamp(3),available_at=stamp(2))
    stale=replace(s.signals[2],issued_at=stamp(2),available_at=stamp(6))
    r=schedule(repin(s,tape,signals=(future,stale)),tape).receipt
    assert r["signal_counts"]["issue_after_availability"]==r["signal_counts"]["stale_signal"]==1
    assert r["paper_summary_at_last_engine_event"]["distinct_orders"]==0
