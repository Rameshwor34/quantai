"""Local prospective CFTC OI baseline registry; no actual forecasts issued by tests."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import stat
import zipfile
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from quantai.data import cftc_current_bridge as current
from quantai.data import cftc_oi_ridge as ridge
from quantai.data import cftc_position_panel as history
from quantai.data import cftc_position_source as base
from quantai.paper.journal import _checked_local_path, read_bounded

FIXTURE = "generated_fixture"
LOCAL = "authorized_local_operator_declared"
HEADER = tuple(f"fixture_col_{i}" for i in range(87))
FIX_HEADER = hashlib.sha256("\x1f".join(HEADER).encode()).hexdigest()
LIMIT, EXPANDED = 4_000_000, 8_000_000
DEVELOPMENT = {
    "historical_CFTC_bridge_sha256": ridge.CURRENT_REFERENCE_PIN,
    "revised_OI_baseline_receipt_sha256": "3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075",
    "negative_macro_extension_receipt_sha256": "b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52",
    "training_years_in_prior_study": [2019,2020,2021,2022],
    "this_registry_policy": "zero and persistence only; no fitting or parameter update; macro rejected",
}


def _unique(pairs):
    d = {}
    for k,v in pairs:
        if k in d:
            raise ValueError("duplicate JSON key")
        d[k]=v
    return d


def canonical(v: dict) -> bytes:
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def hash_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def pin(raw: bytes, sha: str) -> None:
    if not isinstance(sha,str) or not re.fullmatch(r"[0-9a-f]{64}",sha) or hash_bytes(raw)!=sha:
        raise ValueError("independent digest mismatch")


def json_object(raw: bytes) -> dict:
    d=json.loads(raw,object_pairs_hook=_unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
    if type(d) is not dict:
        raise ValueError("exact object required")
    return d


def utc(text: str) -> datetime:
    if not isinstance(text,str):
        raise ValueError("explicit UTC clock")
    dt=datetime.fromisoformat(text)
    if dt.utcoffset()!=timedelta(0) or dt.isoformat()!=text:
        raise ValueError("canonical UTC clock")
    return dt


def day_label(text: str) -> date:
    if not isinstance(text,str):
        raise ValueError("explicit ISO date")
    d=date.fromisoformat(text)
    if d.isoformat()!=text:
        raise ValueError("canonical ISO date")
    return d


def source_url(year: int, mode: str) -> str:
    if mode==FIXTURE:
        return f"fixture://generated-tff/{year}"
    if mode==LOCAL:
        return f"https://www.cftc.gov/files/dea/history/fut_fin_txt_{year}.zip"
    raise ValueError("unknown source mode")


def capture(raw: bytes, receipt: bytes, receipt_sha: str, mode: str) -> tuple[dict,datetime]:
    pin(receipt,receipt_sha)
    item=json_object(receipt)
    if set(item)!={"mode","source","report_year","bytes","sha256","captured_utc","status"}:
        raise ValueError("capture receipt schema")
    y=item["report_year"]
    if type(y) is not int or not 2027<=y<=2100 or item["mode"]!=mode or item["source"]!=source_url(y,mode):
        raise ValueError("capture scope/year mismatch")
    if item["status"]!=("generated" if mode==FIXTURE else 200) or type(item["bytes"]) is not int or item["bytes"]!=len(raw):
        raise ValueError("capture status/size mismatch")
    pin(raw,item["sha256"])
    return item,utc(item["captured_utc"])


def parse_archive(raw: bytes, year: int, captured: datetime, mode: str) -> dict[tuple[str,date],base.Row]:
    if not 0<len(raw)<=LIMIT:
        raise ValueError("archive bounds")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        m=z.infolist()
        if len(m)!=1:
            raise ValueError("exact one TFF payload")
        item=m[0]
        if (item.filename!="FinFutYY.txt" or item.orig_filename!=item.filename or item.is_dir()
                or item.flag_bits&1 or stat.S_ISLNK(item.external_attr>>16)
                or item.compress_type not in {zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED}
                or not 0<item.file_size<=EXPANDED):
            raise ValueError("unsafe TFF payload")
        with z.open(item) as f:
            payload=f.read(EXPANDED+1)
        if len(payload)!=item.file_size:
            raise ValueError("TFF payload size")
    reader=csv.reader(io.StringIO(payload.decode("utf-8-sig"),newline=""),strict=True)
    h=next(reader,[])
    expected=FIX_HEADER if mode==FIXTURE else base.SPECS[1].header_sha if mode==LOCAL else None
    if len(h)!=87 or len(set(h))!=87 or hash_bytes("\x1f".join(h).encode())!=expected:
        raise ValueError("unregistered TFF header; future schema change requires new reviewed contract")
    rows={}
    for cells in reader:
        if len(cells)!=87 or len(rows)>=20_000:
            raise ValueError("TFF row bounds")
        d=day_label(cells[2])
        if d>captured.date():
            raise ValueError("report label after claimed capture")
        r=current.parse_current_row(cells,year,frozenset({d}))
        key=(r.code,r.day)
        if key in rows:
            raise ValueError("duplicate code/date")
        rows[key]=r
    if not rows:
        raise ValueError("empty TFF payload")
    return rows


def registration_spec(raw: bytes, sha: str) -> tuple[dict,date,datetime,datetime]:
    pin(raw,sha)
    s=json_object(raw)
    if set(s)!={"mode","contract_code","target_label","issue_utc","scheduled_release_utc","schedule_source","schedule_checked_utc"}:
        raise ValueError("registration schema")
    if s["mode"] not in {FIXTURE,LOCAL} or s["contract_code"] not in ridge.CODES:
        raise ValueError("registration mode/contract")
    target=day_label(s["target_label"])
    issue,release,checked=(utc(s[k]) for k in ("issue_utc","scheduled_release_utc","schedule_checked_utc"))
    if (target.year<2027 or target.weekday()!=1 or target.year!=(target-timedelta(days=21)).year
            or issue!=datetime.combine(target,time.min,UTC)
            or not issue<release<=issue+timedelta(days=14) or checked>=issue):
        raise ValueError("registered weekly issue/release chronology")
    if s["schedule_source"]!=("fixture://generated-weekly-schedule" if s["mode"]==FIXTURE else base.SCHEDULE):
        raise ValueError("schedule source declaration")
    return s,target,issue,release


def selected(rows: dict, code: str, day: date) -> base.Row:
    r=rows.get((code,day))
    if r is None or any(r.errors):
        raise ValueError("missing or unreconciled exact registered row")
    return r


def exact_chain(rows: dict, code: str, labels: list[date]) -> None:
    if any((b-a).days!=7 for a,b in zip(labels[:-1],labels[1:],strict=True)):
        raise ValueError("nonweekly registered chain")
    observed={d for c,d in rows if c==code and labels[0]<=d<=labels[-1]}
    if observed!=set(labels):
        raise ValueError("missing or intervening report label; weekly target unsupported")


def ident(r: base.Row) -> str:
    return hash_bytes(canonical({"code":r.code,"identity":r.identity,"units":r.units}))


def implementation_pins() -> dict:
    """Require identical code contents (LF normalized only) during replay."""
    paths={"registry":Path(__file__),"native_TFF_parser":Path(current.__file__),
           "native_source":Path(base.__file__),"native_comparability":Path(history.__file__),
           "native_persistence":Path(ridge.__file__)}
    return {name:hash_bytes(read_bounded(path,2_000_000).replace(b"\r\n",b"\n")) for name,path in paths.items()}


def envelope(payload: dict) -> bytes:
    return canonical({"payload":payload,"sha256":hash_bytes(canonical(payload))})+b"\n"


def freeze(spec: bytes,spec_sha: str, prior_blob: bytes,prior_receipt: bytes,prior_receipt_sha: str,
           created: datetime) -> bytes:
    s,target,issue,release=registration_spec(spec,spec_sha)
    meta,captured=capture(prior_blob,prior_receipt,prior_receipt_sha,s["mode"])
    if (created.utcoffset()!=timedelta(0) or not captured<=created<issue
            or utc(s["schedule_checked_utc"])>created or meta["report_year"]!=target.year):
        raise ValueError("registration must precede issue; source must already be captured")
    rows=parse_archive(prior_blob,target.year,captured,s["mode"])
    latest=target-timedelta(days=14)
    earlier=target-timedelta(days=21)
    if not latest+timedelta(days=ridge.LAG_DAYS)<target or (target-timedelta(days=7))+timedelta(days=ridge.LAG_DAYS)<target:
        raise ValueError("fixed feature delay broken")
    # Entire input snapshot must predate ineligible predictor date; no silent
    # reading of d-7 or target values, even if new weekly reporting changes.
    if max(d for _,d in rows)>latest:
        raise ValueError("prior snapshot includes an ineligible future feature label")
    exact_chain(rows,s["contract_code"],[earlier,latest])
    a,b=(selected(rows,s["contract_code"],d) for d in (earlier,latest))
    if not history.same(a,b):
        raise ValueError("incomparable registered feature pair")
    p={"schema":"quantai-CFTC-OI-prospective-packet-v1","mode":s["mode"],
       "registration_spec_sha256":spec_sha,"prior_capture_receipt_sha256":prior_receipt_sha,
       "prior_source_sha256":meta["sha256"],"prior_capture_utc":captured.isoformat(),"created_utc":created.isoformat(),
       "issue_utc":issue.isoformat(),"target_label":target.isoformat(),"scheduled_release_utc":release.isoformat(),
       "contract_code":s["contract_code"],"feature_identity_sha256":ident(b),
       "feature_labels":[earlier.isoformat(),latest.isoformat()],
       "target_labels":[(target-timedelta(days=7)).isoformat(),target.isoformat()],
       "model_commitment":DEVELOPMENT,"implementation_lf_sha256":implementation_pins(),"feature_lag_days":ridge.LAG_DAYS,"target_ticks_per_percentage_point":ridge.SCALE,
       "predictions_ticks":{"zero":0,"persistence":ridge.ratio_ticks(a.oi,b.oi)},
       "claims":{"actual_as_issued_verified":False,"external_timestamp_verified":False,
                 "financial_recommendation":False,"actual_order":False,"commercial_clearance":False}}
    return envelope(p)


def evaluate(packet: bytes, packet_sha: str, spec: bytes,spec_sha: str,prior_blob: bytes,prior_receipt: bytes,
             prior_receipt_sha: str, outcome_blob: bytes,outcome_receipt: bytes,outcome_receipt_sha: str,
             evaluated: datetime) -> bytes:
    pin(packet,packet_sha)
    obj=json_object(packet)
    if set(obj)!={"payload","sha256"}:
        raise ValueError("packet envelope")
    p=obj["payload"]
    pin(canonical(p),obj["sha256"])
    if envelope(p)!=packet or freeze(spec,spec_sha,prior_blob,prior_receipt,prior_receipt_sha,utc(p["created_utc"]))!=packet:
        raise ValueError("frozen packet independent recomposition mismatch")
    s,target,issue,release=registration_spec(spec,spec_sha)
    meta,captured=capture(outcome_blob,outcome_receipt,outcome_receipt_sha,s["mode"])
    if (evaluated.utcoffset()!=timedelta(0) or not release<=captured<=evaluated or target.year!=meta["report_year"]
            or captured<=utc(p["prior_capture_utc"]) or meta["sha256"]==p["prior_source_sha256"]):
        raise ValueError("later outcome snapshot chronology/identity required")
    rows=parse_archive(outcome_blob,target.year,captured,s["mode"])
    prior_meta,prior_time=capture(prior_blob,prior_receipt,prior_receipt_sha,s["mode"])
    prior=parse_archive(prior_blob,prior_meta["report_year"],prior_time,s["mode"])
    code=s["contract_code"]
    labels=[target-timedelta(days=i) for i in (21,14,7,0)]
    old=[selected(prior,code,d) for d in labels[:2]]
    exact_chain(rows,code,labels)
    late=[selected(rows,code,d) for d in labels]
    if any(ident(r)!=p["feature_identity_sha256"] for r in (*old,*late)):
        raise ValueError("outcome contract identity changed")
    if not all(history.same(a,b) for a,b in zip(late[:-1],late[1:],strict=True)):
        raise ValueError("incomparable or unreconciled outcome chain")
    realized=ridge.ratio_ticks(late[-2].oi,late[-1].oi)
    result={"schema":"quantai-CFTC-OI-prospective-evaluation-v1","mode":s["mode"],
            "packet_sha256":packet_sha,"outcome_source_sha256":meta["sha256"],"outcome_capture_receipt_sha256":outcome_receipt_sha,
            "outcome_capture_utc":captured.isoformat(),"evaluated_utc":evaluated.isoformat(),
            "target_label":target.isoformat(),"contract_code":code,"target_ticks_per_percentage_point":ridge.SCALE,
            "absolute_error_ticks":{k:abs(realized-v) for k,v in p["predictions_ticks"].items()},
            "prior_feature_OI_revision_count":sum(a.oi!=b.oi for a,b in zip(old,late[:2],strict=True)),
            "source_clock_classification":"operator-declared capture clocks; independent byte pins, not signed historical as-issued proof",
            "claims":{"externally_timestamped":False,"actual_as_issued_verified":False,"historical_first_release_verified":False,
                      "financial_recommendation":False,"actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    return envelope(result)


def local_bytes(path: Path, cap: int) -> bytes:
    _checked_local_path(path,exists=True)
    return read_bounded(path,cap)
