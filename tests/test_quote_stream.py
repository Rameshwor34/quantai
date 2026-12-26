"""Generated quote schemas and exact paper-admission/replay controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.quote_stream.admission import Admission
from quantai.quote_stream.model import (
    Envelope,
    Fixture,
    canonical,
    clock,
    normalize,
    parse_fixture,
    strict_json,
)
from quantai.quote_stream.paper_adapter import project_quote
from quantai.quote_stream.replay import load_fixture, receipt_bytes, replay, verify_receipt

ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/"scripts/fixtures/quote_stream_demo.json"
PIN="df257f0e0e0da07dc01d17d36237ddfd7bd6071ec8dc5ceaf14938461b218e91"


def fixture():
    return load_fixture(DEMO,PIN)


def stream(key):
    return next(s for s in fixture().streams if s.stream_id==key)


def time(n,frac=""):
    return f"2026-01-01T09:00:{n:02d}{frac}Z"


def stock(n,bid=12.34,ask=12.35,bs=1,ask_size=2,symbol="DEMO",frac=""):
    return {"T":"q","S":symbol,"bx":"U","bp":bid,"bs":bs,"ax":"Q","ap":ask,
            "as":ask_size,"c":["R"],"z":"C","t":time(n,frac)}


def envelope(key,arrival,payload):
    return Envelope(key,arrival,payload if type(payload) is str else json.dumps(payload,separators=(",",":")))


def test_exact_fixture_schema_generated_only_metadata():
    f=fixture()
    assert len(f.streams)==6 and len(f.envelopes)==26
    assert parse_fixture(f.document())==f
    with pytest.raises(ValueError,match="pin"):
        load_fixture(DEMO,"0"*64)
    with pytest.raises(ValueError):
        parse_fixture({**f.document(),"mode":"live"})
    with pytest.raises(ValueError):
        parse_fixture({**f.document(),"credential":"secret"})
    with pytest.raises(ValueError,match="duplicate"):
        Fixture(f.streams+(replace(f.streams[0],stream_id="duplicate"),),f.envelopes)
    with pytest.raises(ValueError,match="undeclared"):
        Fixture(f.streams,(Envelope("unknown",time(0),"{}"),))


def test_provider_size_metadata_and_v3_mic_validation():
    us=stream("us-iex")
    with pytest.raises(ValueError):
        replace(us,size_unit="shares")
    with pytest.raises(ValueError):
        replace(us,size_unit_contract="unknown")
    with pytest.raises(ValueError):
        replace(us,price_currency="EUR")
    v3=stream("intl-xlon")
    with pytest.raises(ValueError,match="MIC"):
        replace(v3,wire_symbol="DEMO:XETR")
    with pytest.raises(ValueError,match="zero-padded"):
        replace(v3,feed="xhkg",wire_symbol="0700:XHKG")
    assert replace(v3,feed="xhkg",wire_symbol="700:XHKG",price_currency="HKD").wire_symbol=="700:XHKG"
    with pytest.raises(ValueError,match="multiplier"):
        replace(v3,source_units_per_size=100)
    with pytest.raises(ValueError,match="currency"):
        replace(stream("crypto-us"),price_currency="EUR")
    with pytest.raises(ValueError):
        replace(us,feed="unknown")
    with pytest.raises(ValueError):
        replace(us,source="alpaca-live")


def test_nanos_exact_no_float_and_strict_clock_bounds():
    ns,value=clock(time(1,".123456789"))
    assert value==time(1,".123456789")
    assert clock(time(1,".123456790"))[0]-ns==1
    assert clock(time(1))[0]==clock(time(1,".000000000"))[0]
    for invalid in ("2026-01-01T09:00:01.1234567890Z","2026-01-01T09:00:01+00:00",
                    "2026-01-01T09:00:60Z","2026-02-31T09:00:01Z","1900-01-01T00:00:00Z"):
        with pytest.raises(ValueError):
            clock(invalid)


def test_three_doc_shaped_parsers_exact_decimal_and_native_size():
    f=fixture()
    examples={s.stream_id:next(e for e in f.envelopes if e.stream_id==s.stream_id) for s in f.streams}
    a=normalize(stream("us-iex"),examples["us-iex"])
    assert (a.bid,a.ask)==(Fraction(617,50),Fraction(247,20))
    assert (a.bid_native_units,a.ask_native_units)==(100,200)
    v3=normalize(stream("intl-xlon"),examples["intl-xlon"])
    assert (v3.bid,v3.ask)==(Fraction(2103,25),Fraction(4207,50))
    assert (v3.bid_native_units,v3.ask_native_units)==(350,200)
    assert v3.arrival_ns-v3.event_ns==376543213
    crypto=normalize(stream("crypto-us"),examples["crypto-us"])
    assert (crypto.bid,crypto.ask)==(Fraction(17859,50000),Fraction(3581,10000))
    assert (crypto.bid_native_units,crypto.ask_native_units)==(2,3)
    with pytest.raises(ValueError,match="clock"):
        replace(a,event_ns=a.event_ns+1)


def test_wire_malformed_fail_closed_no_hidden_fields_or_float_sizes():
    s=stream("us-iex")
    good=json.dumps(stock(1),separators=(",",":"))
    examples=[good.replace('"bp":12.34','"bp":1.234e1'),good.replace('"bp":12.34','"bp":NaN'),
              good.replace('"bp":12.34','"bp":true'),good.replace('"bp":12.34','"bp":"12.34"'),
              good.replace('"bs":1','"bs":1.0'),good.replace('"bp":12.34','"bp":-12.34'),
              good.replace('"bs":1','"bs":1,"bs":2'),json.dumps({**stock(1),"sequence":1}),
              json.dumps({**stock(1),"S":"OTHER"}),json.dumps({**stock(1),"T":"t"})]
    for bad in examples:
        with pytest.raises(ValueError):
            normalize(s,envelope(s.stream_id,time(2),bad))
    v3=stream("intl-xlon")
    valid={"T":"q","S":v3.wire_symbol,"bp":"84.12","ap":"84.14","bs":"3","as":"2","t":time(1)}
    for key,value in (("bp",84.12),("bs",3),("bs","3.0"),("ap","01.2"),("ap","1e2")):
        with pytest.raises(ValueError):
            normalize(v3,envelope(v3.stream_id,time(2),{**valid,key:value}))


def test_duplicate_conflict_and_independent_feed_state():
    f=fixture()
    iex=Admission(stream("us-iex"))
    first=next(e for e in f.envelopes if e.stream_id=="us-iex")
    quote=iex.admit(first)[1]
    assert quote is not None
    messages=[e for e in f.envelopes if e.stream_id=="us-iex"][:4]
    assert [iex.admit(e)[0] for e in messages[1:]]==["duplicate_exact_wire","duplicate_semantic","timestamp_conflict"]
    assert iex.counts["admitted"]==1 and quote.bid==Fraction(617,50)
    sip=Admission(stream("us-sip"))
    identical=next(e for e in f.envelopes if e.stream_id=="us-sip")
    status,other=sip.admit(identical)
    assert status=="admitted" and other.bid==quote.bid
    assert other.content_sha256!=quote.content_sha256
    assert sip.counts["admitted"]==1


def test_future_recovery_arrival_order_market_highwater_and_no_poison():
    s=stream("us-iex")
    gate=Admission(s)
    def admit(event,arrive,**kwargs):
        return gate.admit(envelope(s.stream_id,time(arrive),stock(event,**kwargs)))[0]
    assert admit(5,1)=="future_event"
    assert admit(5,5)=="admitted"  # impossible early arrival did not poison identity
    assert admit(6,5)=="arrival_nonincreasing"
    assert admit(6,6,bid=12.36)=="crossed_quote"
    assert admit(4,7)=="market_out_of_order"
    assert admit(6,8)=="timestamp_conflict"  # same market time cannot replace invalid quote
    assert admit(7,9)=="admitted"  # exact 2-second freshness boundary
    assert admit(8,11)=="stale_quote"
    assert admit(12,12,bs=0)=="zero_side"
    assert admit(13,13,bid=0)=="zero_side"
    assert admit(14,14,bid=12.34,ask=12.34)=="admitted"  # locked quote, not crossed
    assert gate.counts["admitted"]==3


def test_paper_exact_per_lot_cents_and_capacity_cap_no_truncation():
    f=fixture()
    s=stream("us-iex")
    normal=normalize(s,f.envelopes[0])
    status,q=project_quote(s,normal)
    assert status=="converted"
    assert q.bid_cents==12340 and q.ask_cents==12350
    assert q.bid_capacity_lots==q.ask_capacity_lots==8
    assert q.event_at==time(0) and q.observed_at==time(1)
    nano=normalize(s,envelope(s.stream_id,time(2,".000000001"),stock(2)))
    assert project_quote(s,nano)==("subsecond_clock",None)
    fractional=normalize(s,envelope(s.stream_id,time(3),stock(3,bid=12.3405)))
    assert project_quote(s,fractional)==("fractional_price_cents",None)
    off=normalize(s,envelope(s.stream_id,time(4),stock(4,bid=12.341)))
    assert project_quote(s,off)==("off_tick",None)
    odd=stream("us-odd")
    odd_q=normalize(odd,envelope(odd.stream_id,time(5),stock(5,symbol="ODD")))
    assert project_quote(odd,odd_q)==("fractional_lots",None)
    with pytest.raises(ValueError):
        project_quote(s,odd_q)


def test_crypto_fractional_decimal_precision_and_non_usd_refusal():
    f=fixture()
    cr=stream("crypto-us")
    events=[e for e in f.envelopes if e.stream_id==cr.stream_id]
    assert [project_quote(cr,normalize(cr,e))[0] for e in events]==[
        "fractional_price_cents","fractional_lots","converted","subsecond_clock"]
    intq=project_quote(cr,normalize(cr,events[2]))[1]
    assert (intq.bid_cents,intq.ask_cents,intq.bid_capacity_lots,intq.ask_capacity_lots)==(35,36,2,2)
    x=stream("intl-xetr")
    q=normalize(x,next(e for e in f.envelopes if e.stream_id==x.stream_id))
    assert project_quote(x,q)==("non_usd",None)


def test_independent_admission_and_projection_partition_oracle():
    result=replay(fixture())
    assert result["envelope_count"]==26
    assert result["admission_counts"]=={
        "admitted":14,"arrival_nonincreasing":1,"malformed_payload":2,"future_event":1,
        "duplicate_exact_wire":1,"duplicate_semantic":1,"timestamp_conflict":1,"market_out_of_order":1,
        "stale_quote":1,"zero_side":2,"crossed_quote":1}
    assert result["paper_projection_counts"]=={
        "converted":4,"non_usd":2,"subsecond_clock":2,"fractional_price_cents":2,
        "off_tick":1,"fractional_lots":2,"paper_bounds":1}
    assert result["paper_quote_replay_count"]==4 and result["paper_orders"]==result["paper_fills"]==0
    assert result["quote_sequence_gap_status"]=="unknown_no_quote_sequence_id"
    assert not result["feed_equivalence_asserted"]
    by={v["stream_id"]:v for v in result["source_streams"]}
    assert by["us-iex"]["paper_quote_replay_count"]==2 and by["us-sip"]["paper_quote_replay_count"]==1
    assert by["us-iex"]["admitted_sequence_sha256"]!=by["us-sip"]["admitted_sequence_sha256"]
    assert by["crypto-us"]["paper_quote_replay_count"]==1
    assert by["intl-xlon"]["paper_quote_replay_count"]==0


def test_invalid_future_suffix_cannot_rewrite_prior_emitted_quote_state():
    f=fixture()
    before=Fixture(f.streams,f.envelopes[:1])
    row=next(r for r in replay(before)["source_streams"] if r["stream_id"]=="us-iex")
    extra=envelope("us-iex",time(2),stock(0,bid=99,ask=99))
    after=Fixture(f.streams,before.envelopes+(extra,))
    other=next(r for r in replay(after)["source_streams"] if r["stream_id"]=="us-iex")
    assert other["counts"]["timestamp_conflict"]==1
    assert row["admitted_sequence_sha256"]==other["admitted_sequence_sha256"]
    assert row["paper_quote_sequence_sha256"]==other["paper_quote_sequence_sha256"]


def test_aggregate_receipt_byte_determinism_and_tamper(tmp_path):
    f=fixture()
    raw=receipt_bytes(f)
    assert raw==receipt_bytes(f)
    assert b"payload_json" not in raw and b'"wire_symbol"' not in raw and b'"bp"' not in raw
    path=tmp_path/"receipt.json"
    path.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert verify_receipt(path,f,pin)==replay(f)
    changed=strict_json(raw)
    changed["paper_quote_replay_count"]+=1
    altered=canonical(changed)+b"\n"
    path.write_bytes(altered)
    with pytest.raises(ValueError,match="replay"):
        verify_receipt(path,f,hashlib.sha256(altered).hexdigest())


def test_actual_local_cli_fresh_no_overwrite_and_verify(tmp_path):
    f=tmp_path/"receipt.json"
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts/audit_quote_stream.py")]
    args=["--fixture",str(DEMO),"--expected-fixture-sha256",PIN]
    result=subprocess.run(cmd+["run",*args,"--out",str(f)],capture_output=True,text=True,check=False)
    assert result.returncode==0,result.stderr
    raw=f.read_bytes()
    result=subprocess.run(cmd+["verify",*args,"--receipt",str(f),"--expected-receipt-sha256",
                              hashlib.sha256(raw).hexdigest()],capture_output=True,text=True,check=False)
    assert result.returncode==0,result.stderr
    result=subprocess.run(cmd+["run",*args,"--out",str(f)],capture_output=True,text=True,check=False)
    assert result.returncode!=0 and f.read_bytes()==raw
