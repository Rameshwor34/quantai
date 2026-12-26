"""Strict generated quote envelopes and explicit source/unit metadata."""
from __future__ import annotations

import calendar
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from fractions import Fraction

MAX_ENVELOPES=10000
MAX_STREAMS=32
MAX_FIXTURE_BYTES=4*1024*1024
MAX_PAYLOAD_BYTES=4096
NS=10**9
SOURCE="alpaca-doc-shaped-generated"
SCHEMA_FEEDS={
    "stock-v2":{"iex","sip","delayed_sip"},
    "stock-v3":{"euroctp","xetr","xhkg","xlon","xsau"},
    "crypto-v1beta3":{"us","us-1","eu-1"},
}
_CLOCK=re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]{1,9}))?Z\Z")
_DECIMAL=re.compile(r"(0|[1-9][0-9]{0,11})(?:\.[0-9]{1,9})?\Z")
_INTEGER_TEXT=re.compile(r"(0|[1-9][0-9]{0,11})\Z")
_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}\Z")
_US=re.compile(r"[A-Z][A-Z0-9.]{0,15}\Z")
_V3=re.compile(r"([A-Z0-9][A-Z0-9.]{0,15}):([A-Z0-9]{4})\Z")
_CRYPTO=re.compile(r"([A-Z0-9]{1,12})/([A-Z]{3})\Z")
_CURR=re.compile(r"[A-Z]{3}\Z")
_PAPER=re.compile(r"[A-Z][A-Z0-9_-]{0,15}\Z")


def bounded_int(value,name,low=0,high=10**12):
    if type(value) is not int or not low<=value<=high:
        raise ValueError(f"invalid bounded integer {name}")
    return value


def exact_fields(value,names):
    if type(value) is not dict or set(value)!=set(names):
        raise ValueError("unexpected or missing fields")
    return value


def choice(value,allowed,name):
    if type(value) is not str or value not in allowed:
        raise ValueError(f"invalid {name}")
    return value


def identifier(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("invalid stream id")
    return value


def clock(value):
    """Canonical UTC-only RFC3339 subset; retain all 0..9 fractional digits."""
    match=_CLOCK.fullmatch(value) if type(value) is str else None
    if not match:
        raise ValueError("UTC Z timestamp with at most nine fractional digits required")
    try:
        dt=datetime.strptime(match.group(1),"%Y-%m-%dT%H:%M:%S")
    except ValueError:
        raise ValueError("invalid UTC event/arrival date") from None
    if not 1970<=dt.year<=2100:
        raise ValueError("timestamp outside bounded range")
    fraction=(match.group(2) or "").ljust(9,"0")
    ns=calendar.timegm(dt.timetuple())*NS+int(fraction)
    return ns,match.group(1)+"."+fraction+"Z"


def canonical(value):
    return json.dumps(value,allow_nan=False,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode("ascii")


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _pairs(items):
    out={}
    for k,v in items:
        if k in out:
            raise ValueError("duplicate JSON field")
        out[k]=v
    return out


def _constant(_):
    raise ValueError("invalid JSON numeric constant")


def _decimal_text(value):
    if type(value) is not str or not _DECIMAL.fullmatch(value):
        raise ValueError("decimal must be unsigned non-exponential fixed notation within bound")
    return Fraction(Decimal(value))


def _wire_decimal(raw):
    _decimal_text(raw)
    return Decimal(raw)


def _wire_integer(raw):
    if not _INTEGER_TEXT.fullmatch(raw):
        raise ValueError("unsigned bounded integer required")
    return int(raw)


def strict_json(raw,*,maximum=MAX_FIXTURE_BYTES,wire=False):
    if type(raw) is not bytes or not 0<len(raw)<=maximum:
        raise ValueError("invalid bounded JSON byte count")
    kwargs={"object_pairs_hook":_pairs,"parse_constant":_constant}
    if wire:
        kwargs.update(parse_float=_wire_decimal,parse_int=_wire_integer)
    try:
        return json.loads(raw,**kwargs)
    except (UnicodeError,RecursionError,OverflowError) as exc:
        raise ValueError("invalid bounded JSON") from exc


def rational(value):
    value=Fraction(value)
    return {"numerator":str(value.numerator),"denominator":str(value.denominator)}


def validate_symbol(schema,feed,value,currency):
    if type(value) is not str:
        raise ValueError("wire symbol must be string")
    if schema=="stock-v2":
        if not _US.fullmatch(value) or currency!="USD":
            raise ValueError("unsupported US stock symbol/currency")
    elif schema=="stock-v3":
        match=_V3.fullmatch(value)
        if not match:
            raise ValueError("v3 ticker:MIC required")
        ticker,mic=match.groups()
        if feed!="euroctp" and mic!=feed.upper():
            raise ValueError("v3 symbol MIC outside feed")
        if mic=="XHKG" and ticker.isdigit() and len(ticker)>1 and ticker.startswith("0"):
            raise ValueError("zero-padded Hong Kong numeric ticker")
    else:
        match=_CRYPTO.fullmatch(value)
        if not match or match.group(2)!=currency:
            raise ValueError("crypto pair quote currency must match declared currency")


@dataclass(frozen=True,slots=True)
class Stream:
    stream_id:str
    source:str
    schema:str
    feed:str
    wire_symbol:str
    price_currency:str
    size_unit:str
    size_unit_contract:str
    source_units_per_size:int
    paper_symbol:str
    native_units_per_paper_lot:int
    paper_tick_cents_per_lot:int
    synthetic_capacity_limit_lots:int
    max_age_ns:int

    def __post_init__(self):
        identifier(self.stream_id)
        choice(self.source,{SOURCE},"generated source")
        choice(self.schema,set(SCHEMA_FEEDS),"quote schema")
        choice(self.feed,SCHEMA_FEEDS[self.schema],"feed")
        if type(self.price_currency) is not str or not _CURR.fullmatch(self.price_currency):
            raise ValueError("explicit price currency required")
        validate_symbol(self.schema,self.feed,self.wire_symbol,self.price_currency)
        allowed={"stock-v2":{"round-lots"},"stock-v3":{"shares","round-lots"},
                 "crypto-v1beta3":{"base-asset-units"}}[self.schema]
        choice(self.size_unit,allowed,"declared size unit")
        choice(self.size_unit_contract,{"generated-unit-declaration-v1"},"size unit contract")
        bounded_int(self.source_units_per_size,"source size multiplier",1,10**5)
        if self.size_unit!="round-lots" and self.source_units_per_size!=1:
            raise ValueError("unit size multiplier must be one except for explicit round lots")
        if type(self.paper_symbol) is not str or not _PAPER.fullmatch(self.paper_symbol):
            raise ValueError("explicit valid paper symbol required")
        bounded_int(self.native_units_per_paper_lot,"paper lot units",1,10**5)
        bounded_int(self.paper_tick_cents_per_lot,"paper tick cents per lot",1,10**6)
        bounded_int(self.synthetic_capacity_limit_lots,"synthetic per-side capacity",1,10**5)
        bounded_int(self.max_age_ns,"maximum age ns",1,3600*NS)


@dataclass(frozen=True,slots=True)
class Envelope:
    stream_id:str
    arrival_at:str
    payload_json:str

    def __post_init__(self):
        identifier(self.stream_id)
        clock(self.arrival_at)
        if (type(self.payload_json) is not str or not self.payload_json
                or len(self.payload_json)>MAX_PAYLOAD_BYTES):
            raise ValueError("invalid bounded payload string")
        try:
            raw=self.payload_json.encode("utf8")
        except UnicodeError as exc:
            raise ValueError("invalid payload encoding") from exc
        if len(raw)>MAX_PAYLOAD_BYTES:
            raise ValueError("payload exceeds byte bound")


@dataclass(frozen=True,slots=True)
class Fixture:
    streams:tuple[Stream,...]
    envelopes:tuple[Envelope,...]

    def __post_init__(self):
        if (type(self.streams) is not tuple or not 1<=len(self.streams)<=MAX_STREAMS
                or any(type(v) is not Stream for v in self.streams)
                or type(self.envelopes) is not tuple or not 1<=len(self.envelopes)<=MAX_ENVELOPES
                or any(type(v) is not Envelope for v in self.envelopes)):
            raise ValueError("invalid bounded typed fixture")
        ids={s.stream_id for s in self.streams}
        keys={(s.source,s.schema,s.feed,s.wire_symbol) for s in self.streams}
        if len(ids)!=len(self.streams) or len(keys)!=len(self.streams):
            raise ValueError("duplicate stream id or source/feed/instrument tuple")
        if any(e.stream_id not in ids for e in self.envelopes):
            raise ValueError("undeclared envelope stream")

    def document(self):
        return {"schema":"quantai.quote-stream.fixture.v1","mode":"generated-offline",
                "streams":[asdict(v) for v in self.streams],
                "envelopes":[asdict(v) for v in self.envelopes]}


def parse_fixture(value):
    exact_fields(value,{"schema","mode","streams","envelopes"})
    choice(value["schema"],{"quantai.quote-stream.fixture.v1"},"fixture schema")
    choice(value["mode"],{"generated-offline"},"fixture mode")
    if (type(value["streams"]) is not list or not 1<=len(value["streams"])<=MAX_STREAMS
            or type(value["envelopes"]) is not list or not 1<=len(value["envelopes"])<=MAX_ENVELOPES):
        raise ValueError("invalid bounded fixture arrays")
    return Fixture(tuple(Stream(**exact_fields(v,Stream.__dataclass_fields__)) for v in value["streams"]),
                   tuple(Envelope(**exact_fields(v,Envelope.__dataclass_fields__)) for v in value["envelopes"]))


@dataclass(frozen=True,slots=True)
class Normalized:
    stream_id:str
    event_ns:int
    event_at:str
    arrival_ns:int
    arrival_at:str
    bid:Fraction
    ask:Fraction
    bid_native_units:Fraction
    ask_native_units:Fraction
    metadata:tuple
    wire_sha256:str

    def __post_init__(self):
        identifier(self.stream_id)
        for ns,stamp in ((self.event_ns,self.event_at),(self.arrival_ns,self.arrival_at)):
            expected,canonical_stamp=clock(stamp)
            if type(ns) is not int or ns!=expected or stamp!=canonical_stamp:
                raise ValueError("inconsistent normalized nanosecond clock")
        for value in (self.bid,self.ask,self.bid_native_units,self.ask_native_units):
            if type(value) is not Fraction or not 0<=value<=10**17:
                raise ValueError("invalid normalized rational quote value")
        if type(self.metadata) is not tuple or type(self.wire_sha256) is not str or not re.fullmatch(
                r"[0-9a-f]{64}",self.wire_sha256):
            raise ValueError("invalid normalized metadata or digest")

    @property
    def content_sha256(self):
        # Arrival and wire lexical representation are deliberately excluded;
        # decimal and timestamp semantic equality is exact, not binary float.
        return sha({"stream_id":self.stream_id,"event_at":self.event_at,
                    "bid":rational(self.bid),"ask":rational(self.ask),
                    "bid_native_units":rational(self.bid_native_units),
                    "ask_native_units":rational(self.ask_native_units),"metadata":self.metadata})


def _number(value):
    if type(value) is int:
        return Fraction(bounded_int(value,"wire integer"))
    if type(value) is Decimal:
        return Fraction(value)  # lexical bound was enforced by parse_float
    raise ValueError("wire JSON numeric value required")


def _small_string(value):
    if type(value) is not str or not 1<=len(value)<=8 or not all("!"<=ch<="~" for ch in value):
        raise ValueError("unsupported bounded quote metadata")
    return value


def normalize(stream:Stream,envelope:Envelope)->Normalized:
    if type(stream) is not Stream or type(envelope) is not Envelope or stream.stream_id!=envelope.stream_id:
        raise ValueError("envelope stream mismatch")
    raw=envelope.payload_json.encode("utf8")
    v=strict_json(raw,maximum=MAX_PAYLOAD_BYTES,wire=True)
    common={"T","S","bp","bs","ap","as","t"}
    exact_fields(v,common|({"bx","ax","c","z"} if stream.schema=="stock-v2" else set()))
    if v["T"]!="q" or v["S"]!=stream.wire_symbol:
        raise ValueError("non-quote or mismatched declared symbol")
    event_ns,event_at=clock(v["t"])
    arrival_ns,arrival_at=clock(envelope.arrival_at)
    metadata=()
    if stream.schema=="stock-v2":
        prices=(_number(v["bp"]),_number(v["ap"]))
        sizes=(Fraction(bounded_int(v["bs"],"bid round lots")),Fraction(bounded_int(v["as"],"ask round lots")))
        if type(v["c"]) is not list or len(v["c"])>16:
            raise ValueError("invalid quote condition list")
        metadata=(_small_string(v["bx"]),_small_string(v["ax"]),
                  tuple(_small_string(x) for x in v["c"]),_small_string(v["z"]))
    elif stream.schema=="stock-v3":
        prices=(_decimal_text(v["bp"]),_decimal_text(v["ap"]))
        if any(type(v[k]) is not str or not _INTEGER_TEXT.fullmatch(v[k]) for k in ("bs","as")):
            raise ValueError("v3 integer-text size required")
        sizes=(Fraction(int(v["bs"])),Fraction(int(v["as"])))
    else:
        prices=(_number(v["bp"]),_number(v["ap"]))
        sizes=(_number(v["bs"]),_number(v["as"]))
    return Normalized(stream.stream_id,event_ns,event_at,arrival_ns,arrival_at,*prices,
                      sizes[0]*stream.source_units_per_size,sizes[1]*stream.source_units_per_size,
                      metadata,hashlib.sha256(raw).hexdigest())
