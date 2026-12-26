"""Known forward paper scheduling, source pins, causal prefix and ledger checks."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from quantai.forward_paper.model import fixture_bytes, parse_fixture
from quantai.forward_paper.replay import load_pair, load_signals, receipt_bytes, verify_receipt
from quantai.forward_paper.schedule import schedule
from quantai.quote_stream.model import Envelope, canonical, sha, strict_json

ROOT=Path(__file__).resolve().parents[1]
SIGNALS=ROOT/"scripts/fixtures/forward_paper_signals.json"
QUOTES=ROOT/"scripts/fixtures/forward_paper_quotes.json"
S_PIN="19ca2f73c6eda9db5d5f46f08ae9d5abd9acab0a875522ad76864a38bc48faf5"
Q_PIN="4632e21af67990d15685f3e82bdaa0d1106e3f462cd76bfbbfdc2ff31daf3fbe"


def fixture():
    return load_pair(SIGNALS,S_PIN,QUOTES,Q_PIN)


def repin(original,quotes,**changes):
    return replace(original,quote_fixture_sha256=sha(quotes.document()),
                   quote_fixture_file_sha256=hashlib.sha256(canonical(quotes.document())+b"\n").hexdigest(),**changes)


def stamp(n):
    return f"2026-01-01T09:00:{n:02d}Z"


def test_strict_two_fixture_pins_and_wrong_stream():
    s,q=fixture()
    assert parse_fixture(s.document())==s
    with pytest.raises(ValueError,match="signal fixture"):
        load_signals(SIGNALS,"0"*64)
    with pytest.raises(ValueError,match="quote file pin"):
        load_pair(SIGNALS,S_PIN,QUOTES,"0"*64)
    with pytest.raises(ValueError,match="canonical identity"):
        schedule(replace(s,quote_fixture_sha256="0"*64),q)
    with pytest.raises(ValueError,match="selected stream"):
        schedule(replace(s,feed="sip"),q)
    with pytest.raises(ValueError):
        parse_fixture({**s.document(),"mode":"broker"})
    with pytest.raises(ValueError):
        parse_fixture({**s.document(),"credential":"not-supported"})
    for bad in (True,0,-1,1.5,10**9):
        with pytest.raises(ValueError):
            replace(s.signals[0],lots=bad)
    with pytest.raises(ValueError):
        replace(s.signals[0],issued_at="2026-01-01T09:00:01.001Z")
    with pytest.raises(ValueError):
        replace(s.signals[0],evidence_sha256="bad")
    with pytest.raises(ValueError):
        replace(s.signals[9],lots=1)


def test_generated_schedule_complete_hand_partition():
    s,q=fixture()
    w=schedule(s,q)
    r=w.receipt
    assert r["signals"]==21==sum(r["signal_counts"].values())
    assert r["signal_counts"]=={
        "paper_submitted":2,"paper_risk_rejected":2,"halted":1,"redundant_halt":1,
        "halt_priority_collision":1,"quote_clock_collision":1,"signal_clock_collision":2,
        "signal_arrival_out_of_order":1,"duplicate_signal":1,"conflicting_signal":1,
        "wrong_source_identity":1,"issue_after_availability":1,"stale_signal":1,
        "latest_quote_unusable":1,"evidence_not_before_issue":1,"evidence_identity_mismatch":1,
        "stale_evidence":1,"off_tick_signal":1}
    assert r["selected_envelopes"]==10 and r["ignored_other_stream_envelopes"]==1
    assert r["quote_admission_counts"]["admitted"]==9 and r["quote_admission_counts"]["crossed_quote"]==1
    assert r["quote_projection_counts"]["converted"]==8 and r["quote_projection_counts"]["subsecond_clock"]==1
    assert r["paper_quotes_applied"]==7 and r["paper_quotes_suppressed_by_halt_tie"]==1
    assert r["paper_risk_reasons"]=={"order_notional_limit":1,"paper_halted":1}


def test_actual_paper_ledger_hand_oracle_and_halt_without_liquidation():
    w=schedule(*fixture())
    r=w.receipt["paper_summary_at_last_engine_event"]
    fills=[(f["side"],f["lots"],f["price_cents"]) for row in w.paper_trace for f in row["result"]["fills"]]
    assert fills==[("buy",2,1000),("buy",2,1000),("buy",1,1000),("sell",2,995)]
    assert r["principal_buy_cents"]==5000 and r["principal_sell_cents"]==1990
    assert r["fees_cents"]==14 and r["ending_cash_cents"]==100000-5000+1990-14==96976
    assert r["ending_bid_nav_cents"]==96976+3*990==99946
    assert r["states"]=={"cancelled":1,"expired":0,"filled":1,"open":0,"partial":0,"rejected":2}
    assert r["requested_lots"]==109==r["filled_lots"]+r["rejected_lots"]+r["closed_unfilled_lots"]+r["open_unfilled_lots"]
    assert r["cash_residual_cents"]==r["max_position_residual_lots"]==0
    assert r["max_reserved_cash_cents"]==5010 and r["reserved_cash_cents"]==0
    assert r["halted"] and r["filled_lots"]==7 and r["closed_unfilled_lots"]==1
    assert w.receipt["last_engine_clock"]==stamp(15)
    assert w.receipt["forward_terminal_nav_cents"] is None


def test_no_same_market_time_fill_even_later_arrival_and_no_timestamp_shift():
    w=schedule(*fixture())
    quote2=next(v for v in w.paper_trace if v["event"]["kind"]=="quote" and v["event"]["event_at"]==stamp(2))
    assert quote2["event"]["observed_at"]==stamp(3) and not quote2["result"]["fills"]
    assert w.receipt["same_market_time_open_order_observations_no_fill"]==1
    orders={}
    clocks=[]
    for row in w.paper_trace:
        event=row["event"]
        clock=event.get("at",event.get("observed_at"))
        clocks.append(clock)
        if event["kind"]=="submit":
            orders[event["command_id"]]=event["at"]
        for fill in row["result"]["fills"]:
            assert event["event_at"]>orders[fill["order_id"]]
    assert clocks==sorted(set(clocks))
    assert stamp(13) in clocks
    assert not any(v["event"]["kind"]=="quote" and v["event"]["observed_at"]==stamp(13)
                   for v in w.paper_trace)
    assert next(v for v in w.paper_trace if v["event"]["kind"]=="halt")["event"]["at"]==stamp(13)


def test_every_forward_rejection_is_no_paper_submit_and_duplicates_no_replacement():
    w=schedule(*fixture())
    emitted=[v["event"]["command_id"] for v in w.paper_trace if v["event"]["kind"]=="submit"]
    assert emitted==["buy-A","risk-large","sell-A","after-halt"]
    rows=[v for v in w.decision_trace if v["signal_id"]=="buy-A"]
    assert [v["status"] for v in rows]==["paper_submitted","duplicate_signal","conflicting_signal"]
    assert rows[0]["identity_sha256"]==rows[1]["identity_sha256"]!=rows[2]["identity_sha256"]
    decision={r["signal_id"]:r["status"] for r in w.decision_trace}
    assert decision["same-issue"]=="evidence_not_before_issue"
    assert decision["wrong-evidence"]=="evidence_identity_mismatch"
    assert decision["wrong-feed"]=="wrong_source_identity"
    assert decision["stale-evidence"]=="stale_evidence"
    assert decision["bad-latest"]=="latest_quote_unusable"
    assert decision["quote-tie"]=="quote_clock_collision"
    assert decision["collision-1"]==decision["collision-2"]=="signal_clock_collision"
    assert decision["halt-submit"]=="halt_priority_collision"


def test_strictly_future_suffix_cannot_change_prior_decisions_or_actual_fills():
    s,q=fixture()
    prefix_quotes=replace(q,envelopes=q.envelopes[:6])  # through 08 seconds
    prefix=repin(s,prefix_quotes,signals=s.signals[:7])  # through sell at 10
    p=schedule(prefix,prefix_quotes)
    full=schedule(s,q)
    assert full.decision_trace[:len(p.decision_trace)]==p.decision_trace
    assert full.paper_trace[:len(p.paper_trace)]==p.paper_trace
    assert p.receipt["paper_summary_at_last_engine_event"]["filled_lots"]==5
    assert p.receipt["paper_summary_at_last_engine_event"]["open_unfilled_lots"]==3


def test_out_of_order_append_cannot_reinsert_historical_decision_or_quote():
    s,q=fixture()
    full=schedule(s,q)
    late_quote=replace(q.envelopes[0],arrival_at=stamp(1))
    appended_quotes=replace(q,envelopes=q.envelopes+(late_quote,))
    late_signal=replace(s.signals[0],signal_id="extra-late",available_at=stamp(1))
    more=repin(s,appended_quotes,signals=s.signals+(late_signal,))
    result=schedule(more,appended_quotes)
    assert result.paper_trace==full.paper_trace
    assert result.decision_trace[:len(full.decision_trace)]==full.decision_trace
    assert result.receipt["signal_counts"]["signal_arrival_out_of_order"]==2
    assert result.receipt["quote_admission_counts"]["arrival_nonincreasing"]==1


def test_duplicate_quote_does_not_refresh_evidence_and_invalid_latest_blocks():
    s,q=fixture()
    first=q.envelopes[0]
    duplicate=replace(first,arrival_at=stamp(1))
    tape=replace(q,envelopes=(first,duplicate))
    original=repin(s,tape,signals=(s.signals[0],))
    allowed=schedule(original,tape)
    assert allowed.receipt["signal_counts"]["paper_submitted"]==1
    assert allowed.receipt["quote_admission_counts"]["duplicate_exact_wire"]==1
    # Same original evidence cannot be refreshed by a duplicate delivered at 5.
    at5=replace(first,arrival_at=stamp(5))
    tape2=replace(q,envelopes=(first,at5))
    at6=replace(s.signals[0],issued_at=stamp(6),available_at=stamp(6))
    late=repin(s,tape2,signals=(at6,))
    assert schedule(late,tape2).receipt["signal_counts"]["stale_evidence"]==1
    malformed=Envelope(first.stream_id,stamp(1),"{}")
    tape3=replace(q,envelopes=(first,malformed))
    bad=repin(s,tape3,signals=(s.signals[0],))
    assert schedule(bad,tape3).receipt["signal_counts"]["latest_quote_unusable"]==1


def test_quote_observed_between_issue_and_availability_cannot_validate_old_signal():
    s,q=fixture()
    # The q4 observation arrives after the named q0 evidence and original
    # issue time 01. Available at 05, signal would use a newer observation
    # if not rejected; relax signal age to isolate the issue-clock gate.
    tape=replace(q,envelopes=(q.envelopes[0],q.envelopes[3]))
    late=replace(s.signals[0],available_at=stamp(5))
    candidate=repin(s,tape,signals=(late,),max_signal_age_seconds=10)
    assert schedule(candidate,tape).receipt["signal_counts"]["evidence_not_before_issue"]==1


def test_halt_tie_without_quote_evidence_and_same_clock_all_submissions_refused():
    s,q=fixture()
    h=s.signals[9]
    h2=replace(h,signal_id="second-halt")
    tape=replace(q,envelopes=(q.envelopes[0],q.envelopes[7]))
    # Use no order submission: halt is an explicit safety control, even with
    # missing quote evidence, one selected halt and one redundant.
    candidate=repin(s,tape,signals=(h,h2))
    result=schedule(candidate,tape)
    assert result.receipt["signal_counts"]["halted"]==1
    assert result.receipt["signal_counts"]["redundant_halt"]==1
    assert result.receipt["paper_quotes_suppressed_by_halt_tie"]==1
    assert result.receipt["paper_summary_at_last_engine_event"]["filled_lots"]==0


def test_receipt_aggregate_only_deterministic_and_tamper(tmp_path):
    s,q=fixture()
    raw=receipt_bytes(s,q)
    assert raw==receipt_bytes(s,q)
    assert b'"signal_id"' not in raw and b'"order_id"' not in raw and b'"wire_symbol"' not in raw
    path=tmp_path/"receipt.json"
    path.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert verify_receipt(path,s,q,pin)==schedule(s,q).receipt
    altered=strict_json(raw)
    altered["paper_quotes_applied"]+=1
    b=canonical(altered)+b"\n"
    path.write_bytes(b)
    with pytest.raises(ValueError,match="replay"):
        verify_receipt(path,s,q,hashlib.sha256(b).hexdigest())


def test_actual_cli_two_pins_no_overwrite_and_verify(tmp_path):
    out=tmp_path/"receipt.json"
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts/audit_forward_paper.py")]
    args=["--signals",str(SIGNALS),"--expected-signals-sha256",S_PIN,
          "--quotes",str(QUOTES),"--expected-quotes-sha256",Q_PIN]
    r=subprocess.run(cmd+["run",*args,"--out",str(out)],capture_output=True,text=True,check=False)
    assert r.returncode==0,r.stderr
    raw=out.read_bytes()
    r=subprocess.run(cmd+["verify",*args,"--receipt",str(out),"--expected-receipt-sha256",
                          hashlib.sha256(raw).hexdigest()],capture_output=True,text=True,check=False)
    assert r.returncode==0,r.stderr
    r=subprocess.run(cmd+["run",*args,"--out",str(out)],capture_output=True,text=True,check=False)
    assert r.returncode!=0 and out.read_bytes()==raw
    assert fixture_bytes(fixture()[0])==SIGNALS.read_bytes()


def test_real_paper_cash_and_inventory_reservations_are_not_bypassed():
    s,q=fixture()
    constrained=replace(s,policy=replace(s.policy,initial_cash_cents=500))
    result=schedule(constrained,q)
    assert result.receipt["paper_risk_reasons"]["insufficient_unreserved_cash"]==1
    assert result.receipt["paper_risk_reasons"]["insufficient_unreserved_lots"]==1
    assert result.receipt["paper_summary_at_last_engine_event"]["filled_lots"]==0
    assert result.receipt["forward_terminal_nav_cents"]==500


def test_same_ticker_other_feed_hash_is_not_selected_evidence():
    from quantai.quote_stream.model import normalize
    s,q=fixture()
    other=normalize(q.streams[1],q.envelopes[1])
    tape=replace(q,envelopes=q.envelopes[:2])
    bad=replace(s.signals[0],evidence_sha256=other.content_sha256)
    result=schedule(repin(s,tape,signals=(bad,)),tape)
    assert result.receipt["signal_counts"]["evidence_identity_mismatch"]==1
    assert result.receipt["paper_summary_at_last_engine_event"]["distinct_orders"]==0
