"""Strict local user-authorized paired NAV adapter for descriptive validation.

No broker connections, no external-flow adjustment, no interpolation, no price
or market data download, no claim of third-party raw result schema compatibility.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.research import external_strategy_validation as native

SCHEMA = "quantai-paired-equity-curve-v1"
RESULT_SCHEMA = "quantai-equity-curve-intake-receipt-v1"
MAX_SOURCE_BYTES = 512 * 1024
MAX_CONFIG_BYTES = 8192
MAX_OBSERVATIONS = native.MAX_ROWS + 1
MIN_OBSERVATIONS = native.MIN_ROWS + 1
BASE_COLUMNS = ("strategy_timestamp","benchmark_timestamp","strategy_nav","benchmark_nav",
                "strategy_external_flow","benchmark_external_flow")
TURNOVER_COLUMN = "strategy_turnover"
CONFIG_KEYS = {"schema","strategy_currency","benchmark_currency","strategy_basis","benchmark_basis",
               "clock","observation_time_utc","nav_units","external_cash_flows","turnover","source_authorization"}
NUMERIC = re.compile(r"-?(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,18})?\Z")
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
CURRENCY = re.compile(r"[A-Z]{3}\Z")
TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]\Z")


@dataclass(frozen=True, slots=True)
class Declaration:
    currency: str
    basis: str
    clock: str
    observation_time_utc: str
    turnover: bool

    def canonical(self) -> dict:
        return {"schema":SCHEMA,"strategy_currency":self.currency,"benchmark_currency":self.currency,
                "strategy_basis":self.basis,"benchmark_basis":self.basis,"clock":self.clock,
                "observation_time_utc":self.observation_time_utc,"nav_units":"declared_currency_units",
                "external_cash_flows":"none_declared_each_interval","turnover":"measured_one_way_notional_fraction_of_start_nav"if self.turnover else "not_provided",
                "source_authorization":"user_owned_or_authorized"}


@dataclass(frozen=True, slots=True)
class Point:
    when: datetime
    strategy_nav: Fraction
    benchmark_nav: Fraction
    turnover: Fraction | None


@dataclass(frozen=True, slots=True)
class InputCurve:
    declaration: Declaration
    points: tuple[Point,...]


@dataclass(frozen=True, slots=True)
class Intake:
    receipt: dict
    normalized: bytes | None


def _object(pairs:list[tuple[str,object]])->dict:
    out={}
    for k,v in pairs:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k]=v
    return out


def _bad_constant(_:str)->None:
    raise ValueError("nonfinite JSON constant")


def _json(blob:bytes,cap:int)->object:
    if type(blob)is not bytes or not 0<len(blob)<=cap:
        raise ValueError("empty or oversized JSON")
    try:
        return json.loads(blob.decode("ascii"),object_pairs_hook=_object,parse_constant=_bad_constant)
    except (UnicodeDecodeError,RecursionError)as exc:
        raise ValueError("invalid bounded ASCII JSON")from exc


def parse_declaration(obj:object)->Declaration:
    if not isinstance(obj,dict)or set(obj)!=CONFIG_KEYS or any(type(v)is not str for v in obj.values()):
        raise ValueError("unexpected exact declaration schema")
    if obj["schema"]!=SCHEMA or obj["nav_units"]!="declared_currency_units":
        raise ValueError("unsupported NAV schema/units")
    if obj["source_authorization"]!="user_owned_or_authorized":
        raise ValueError("explicit source authorization declaration required")
    if obj["external_cash_flows"]!="none_declared_each_interval":
        raise ValueError("known no external flows declaration required")
    if not CURRENCY.fullmatch(obj["strategy_currency"])or obj["strategy_currency"]!=obj["benchmark_currency"]:
        raise ValueError("matching explicit account/base currency required")
    if obj["strategy_basis"]not in("gross","net")or obj["strategy_basis"]!=obj["benchmark_basis"]:
        raise ValueError("matching explicit gross/net NAV basis required")
    if obj["clock"]not in("business_daily","calendar_daily")or not TIME.fullmatch(obj["observation_time_utc"]):
        raise ValueError("explicit daily clock and fixed UTC time required")
    if obj["turnover"]not in("measured_one_way_notional_fraction_of_start_nav","not_provided"):
        raise ValueError("explicit measured turnover declaration required")
    return Declaration(obj["strategy_currency"],obj["strategy_basis"],obj["clock"],obj["observation_time_utc"],
                       obj["turnover"]!="not_provided")


def _decimal(text:object)->Fraction:
    if type(text)is not str or not NUMERIC.fullmatch(text):
        raise ValueError("numeric field must be bounded canonical decimal string")
    return Fraction(text)


def _timestamp(text:object,config:Declaration)->datetime:
    if type(text)is not str or not TIMESTAMP.fullmatch(text):
        raise ValueError("noncanonical UTC observation timestamp")
    if text[11:19]!=config.observation_time_utc:
        raise ValueError("observation UTC time differs from declared fixed clock")
    try:
        value=datetime.fromisoformat(text[:-1]+"+00:00")
    except ValueError as exc:
        raise ValueError("invalid observation timestamp")from exc
    if not 1900<=value.year<=2199:
        raise ValueError("observation date outside bounded native chronology")
    if config.clock=="business_daily"and value.weekday()>=5:
        raise ValueError("weekend timestamp under business_daily clock")
    return value


def _point(obj:dict,config:Declaration,index:int)->Point:
    expected=set(BASE_COLUMNS)|({TURNOVER_COLUMN}if config.turnover else set())
    if set(obj)!=expected:
        raise ValueError("unexpected exact paired NAV row keys")
    a=_timestamp(obj["strategy_timestamp"],config)
    b=_timestamp(obj["benchmark_timestamp"],config)
    if a!=b:
        raise ValueError("strategy and benchmark timestamp mismatch")
    nav_a,nav_b=_decimal(obj["strategy_nav"]),_decimal(obj["benchmark_nav"])
    if nav_a<=0 or nav_b<=0:
        raise ValueError("both NAVs including initial NAV must be positive")
    # Nonzero explicit flows, including purported offsetting deposits/withdrawals,
    # are always blocked. Zero values and declarations establish only reported scope.
    if _decimal(obj["strategy_external_flow"])!=0 or _decimal(obj["benchmark_external_flow"])!=0:
        raise ValueError("nonzero reported external flow: cannot derive uncontaminated simple NAV returns")
    turnover=None
    if config.turnover:
        t=obj[TURNOVER_COLUMN]
        if index==0:
            if t is not None:
                raise ValueError("initial NAV anchor has no turnover interval")
        else:
            turnover=_decimal(t)
            if not 0<=turnover<=10:
                raise ValueError("measured turnover outside native interval domain")
    return Point(a,nav_a,nav_b,turnover)


def _curve(config:Declaration,rows:list[dict])->InputCurve:
    if not MIN_OBSERVATIONS<=len(rows)<=MAX_OBSERVATIONS:
        raise ValueError("paired NAV count outside bounds")
    points=[]
    for i,obj in enumerate(rows):
        if type(obj)is not dict:
            raise ValueError("paired row must be an object")
        p=_point(obj,config,i)
        if points and p.when<=points[-1].when:
            raise ValueError("timestamps must be strictly increasing unique paired observations")
        points.append(p)
    return InputCurve(config,tuple(points))


def parse_csv(blob:bytes,config_blob:bytes)->InputCurve:
    config=parse_declaration(_json(config_blob,MAX_CONFIG_BYTES))
    if type(blob)is not bytes or not 0<len(blob)<=MAX_SOURCE_BYTES:
        raise ValueError("empty or oversized paired NAV CSV")
    try:
        content=blob.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("paired NAV CSV must be ASCII")from exc
    if "\r"in content:
        if "\r"in content.replace("\r\n","")or "\n"in content.replace("\r\n",""):
            raise ValueError("inconsistent CSV line endings")
        content=content.replace("\r\n","\n")
    lines=content.split("\n")
    if lines[-1]=="":
        lines.pop()
    columns=(*BASE_COLUMNS,TURNOVER_COLUMN)if config.turnover else BASE_COLUMNS
    if not lines or tuple(lines[0].split(","))!=columns:
        raise ValueError("unexpected paired NAV CSV schema")
    if not MIN_OBSERVATIONS<=len(lines)-1<=MAX_OBSERVATIONS:
        raise ValueError("paired NAV count outside bounds")
    rows=[]
    for i,line in enumerate(lines[1:]):
        cells=line.split(",")
        if len(cells)!=len(columns):
            raise ValueError("malformed paired NAV CSV row")
        obj=dict(zip(columns,cells))
        if config.turnover and i==0 and obj[TURNOVER_COLUMN]=="":
            obj[TURNOVER_COLUMN]=None
        rows.append(obj)
    return _curve(config,rows)


def parse_json(blob:bytes)->InputCurve:
    obj=_json(blob,MAX_SOURCE_BYTES)
    if type(obj)is not dict or set(obj)!={"declarations","rows"}or type(obj["rows"])is not list:
        raise ValueError("unexpected paired NAV JSON envelope")
    return _curve(parse_declaration(obj["declarations"]),obj["rows"])


def _nominal_next(when:datetime,clock:str)->datetime:
    out=when+timedelta(days=1)
    if clock=="business_daily":
        while out.weekday()>=5:
            out+=timedelta(days=1)
    return out


def _coverage(curve:InputCurve)->dict:
    pts=curve.points
    gaps=missing=0
    for a,b in zip(pts,pts[1:]):
        expected=_nominal_next(a.when,curve.declaration.clock)
        count=0
        while expected<b.when:
            count+=1
            expected=_nominal_next(expected,curve.declaration.clock)
        if expected!=b.when:
            raise ValueError("nonaligned observation calendar")
        gaps+=int(count>0)
        missing+=count
    return {"paired_nav_observations":len(pts),"candidate_return_intervals":len(pts)-1,
            "contiguous_nominal_intervals":len(pts)-1-gaps,
            "gap_intervals":gaps,"missing_nominal_observation_slots":missing,
            "first_observation_utc":pts[0].when.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "last_observation_utc":pts[-1].when.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "scope":"fixed UTC calendar days or nominal weekdays only; no independent exchange holiday/session calendar"}


def _native_token(value:Fraction,*,turnover:bool=False)->tuple[str,Fraction]:
    if not (0<=value<=10 if turnover else -1<value<=10):
        raise ValueError("exact interval return/turnover outside native domain")
    encoded=float(value)
    if not math.isfinite(encoded) or (encoded==0 and value!=0):
        raise ValueError("native float overflow/underflow")
    if not (0<=encoded<=10 if turnover else -1<encoded<=10):
        raise ValueError("rounded native value outside domain; refuse nonpositive NAV")
    txt=format(encoded,".17g")
    # Use native parser itself below to verify tokens/round-trip, not inferred grammar.
    return txt,abs(Fraction.from_float(encoded)-value)


def _normalize(curve:InputCurve)->tuple[bytes,Fraction,Fraction|None]:
    config=curve.declaration
    cov=_coverage(curve)
    if cov["gap_intervals"]:
        raise ValueError("nominal observation gap: no normalized daily return series")
    header=native.TURNOVER_HEADER if config.turnover else native.BASE_HEADER
    lines=[header]
    s_error=b_error=Fraction(0)
    turnover_error=Fraction(0)if config.turnover else None
    for a,b in zip(curve.points,curve.points[1:]):
        # First paired NAV is the initial anchor; no manufactured first return.
        s,se=_native_token(b.strategy_nav/a.strategy_nav-1)
        r,re_err=_native_token(b.benchmark_nav/a.benchmark_nav-1)
        cells=[b.when.date().isoformat(),s,r]
        s_error=max(s_error,se)
        b_error=max(b_error,re_err)
        if config.turnover:
            if b.turnover is None:
                raise ValueError("declared turnover missing")
            txt,err=_native_token(b.turnover,turnover=True)
            cells.append(txt)
            turnover_error=max(turnover_error,err)
        lines.append(",".join(cells))
    blob=("\n".join(lines)+"\n").encode("ascii")
    # Native parser enforces its own domain, byte count, chronology, and return clock.
    parsed=native.parse_paired_csv(blob,clock=config.clock)
    if len(parsed.dates)!=len(curve.points)-1:
        raise ValueError("native adapter observation count mismatch")
    return blob,max(s_error,b_error),turnover_error


def _sha(blob:bytes)->str:
    return hashlib.sha256(blob).hexdigest()


def intake(source:bytes,*,source_format:str,config_blob:bytes|None=None)->Intake:
    if source_format=="csv"and config_blob is not None:
        curve=parse_csv(source,config_blob)
    elif source_format=="json"and config_blob is None:
        curve=parse_json(source)
    else:
        raise ValueError("explicit csv + declaration file or standalone paired JSON required")
    config=curve.declaration
    cov=_coverage(curve)
    body={"schema":RESULT_SCHEMA,"scope":"local user-declared NAV arithmetic only",
          "source":{"format":source_format,"sha256":_sha(source),"bytes":len(source),
                    "declaration_source_sha256":_sha(config_blob)if config_blob is not None else None,
                    "declaration_canonical_sha256":_sha(native.canonical_json(config.canonical()))},
          "declarations":config.canonical(),"coverage":cov,
          "controls":{"source_ownership_and_external_flows_user_declared_unverified":True,
                      "all_reported_external_flow_values_zero":True,"paired_timestamps_exact":True,
                      "currency_match_user_declared_no_fx_conversion":True,"initial_nav_anchor_not_return":True,
                      "return_ending_date_label":True,"no_interpolation_or_gap_compounding":True,
                      "no_market_data_forecast_or_trading":True},
          "normalization":None,"native_validation":None}
    normalized=None
    if cov["gap_intervals"]:
        body["status"]="blocked_nominal_gap"
    else:
        normalized,return_error,turnover_error=_normalize(curve)
        native_result=native.validate_csv(normalized,basis=config.basis,clock=config.clock)
        exact_s=curve.points[-1].strategy_nav/curve.points[0].strategy_nav-1
        exact_b=curve.points[-1].benchmark_nav/curve.points[0].benchmark_nav-1
        body["status"]="validated_local_arithmetic"
        body["normalization"]={"sha256":_sha(normalized),"bytes":len(normalized),
                               "return_intervals":len(curve.points)-1,"units":"daily_simple_fraction",
                               "exact_ratio_formula":"current_NAV / immediately_prior_contiguous_NAV - 1",
                               "encoding":"binary64 round-trip decimal; exact source ratios computed before encoding",
                               "maximum_abs_binary64_return_error":float(return_error),
                               "maximum_abs_binary64_turnover_error":float(turnover_error)if turnover_error is not None else None,
                               "native_receipt_sha256":_sha(native.canonical_json(native_result)+b"\n"),
                               "exact_endpoint_total_returns":{"strategy":str(exact_s),"benchmark":str(exact_b)},
                               "native_compounded_minus_exact_endpoint":{"strategy":native_result["strategy"]["total_return"]-float(exact_s),
                                                                          "benchmark":native_result["benchmark"]["total_return"]-float(exact_b)}}
        body["native_validation"]=native_result
    body["content_sha256"]=_sha(native.canonical_json(body))
    return Intake(body,normalized)


def receipt_bytes(result:Intake)->bytes:
    return native.canonical_json(result.receipt)+b"\n"


def verify_receipt(receipt:bytes,source:bytes,*,expected_sha256:str,source_format:str,config_blob:bytes|None=None)->dict:
    if not re.fullmatch(r"[0-9a-f]{64}",expected_sha256)or _sha(receipt)!=expected_sha256:
        raise ValueError("independently pinned receipt digest mismatch")
    if receipt_bytes(intake(source,source_format=source_format,config_blob=config_blob))!=receipt:
        raise ValueError("receipt differs from exact recomputation")
    return {"verified":True,"receipt_sha256":expected_sha256,"scope":"byte identity and paired NAV arithmetic only"}


def write_normalized(path:Path,result:Intake)->None:
    if result.normalized is None or result.receipt.get("status")!="validated_local_arithmetic":
        raise ValueError("blocked source has no normalized daily return output")
    if _sha(result.normalized)!=result.receipt["normalization"]["sha256"]:
        raise ValueError("normalized content digest mismatch")
    # Explicit opt-in only; existing native no-replace atomic writer protects all
    # preexisting destinations (including source/config); no unsafe fallback.
    native.write_receipt(path,result.normalized)
