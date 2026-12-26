"""Private local noncommercial BoE monthly nominal spot archive admission/coverage."""
from __future__ import annotations

import calendar
import hashlib
import io
import json
import re
import stat
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path, PurePosixPath
from statistics import median
from xml.etree import ElementTree as ET

from quantai.data import ecb_reference_fx as ecb
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.research import treasury_current_coverage as treasury

SOURCE="https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalmonthedata.zip"
INFO="https://www.bankofengland.co.uk/statistics/yield-curves"
TERMS="https://www.bankofengland.co.uk/legal"
METH="https://www.bankofengland.co.uk/statistics/yield-curves/terminology-and-concepts"
ARCHIVE_SHA="0888b43080f19404ee9cd5df2d71b1351957f2830e81a2b819a4895a0c13fc76"
RECEIPT_SHA="217967c2e16cc60ad3c863adcb1c2f5e7bac617b0344962f1da154fb706b9833"
PINS=(
 ("GLC Nominal month end data_1970 to 2015.xlsx",2746456,1822198,"e3f058e7a8f9d61db55cae70178919961d7a2a9bcc85410f71e14461d9888ce1",date(1970,1,31),date(2015,12,31),50,552),
 ("GLC Nominal month end data_2016 to 2024.xlsx",1778223,646735,"0aaea5a7e43c8a9d1d4ac55a174a1d4455390ea8ab40c4ddda248089b5a789cc",date(2016,1,31),date(2024,12,31),80,108),
 ("GLC Nominal month end data_2025 to present.xlsx",109613,104962,"3dbf17601e953bad2e3b5f483256615ac303375f708d176e6ba7c619e9736799",date(2025,1,31),date(2026,11,30),80,23),
)
X="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R="{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
P="{http://schemas.openxmlformats.org/package/2006/relationships}"
EPOCH=date(1899,12,30)
WINDOWS=((date(1970,1,31),date(1989,12,31)),(date(1990,1,31),date(1999,12,31)),
         (date(2000,1,31),date(2009,12,31)),(date(2010,1,31),date(2019,12,31)),
         (date(2020,1,31),date(2024,12,31)),(date(2025,1,31),date(2026,11,30)))


def pin_read(path:Path,sha:str,cap:int)->bytes:
    _checked_local_path(path,exists=True)
    raw=read_bounded(path,cap)
    if hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError("source pin mismatch")
    return raw


def utc(value:str)->datetime:
    d=datetime.fromisoformat(value)
    if d.utcoffset()!=timedelta(0) or d.isoformat()!=value:
        raise ValueError("UTC clock")
    return d


def receipt(root:Path)->dict:
    obj=json.loads(pin_read(root/"boe-curve-receipt.json",RECEIPT_SHA,4096))
    if (set(obj)!={"source","method","request_start_utc","status","bytes","sha256","response_complete_utc","content_type"}
            or obj["source"]!=SOURCE or obj["method"]!="GET" or obj["status"]!=200 or obj["bytes"]!=2574415
            or obj["sha256"]!=ARCHIVE_SHA or obj["content_type"]!="application/x-zip-compressed"):
        raise ValueError("exact capture receipt")
    if utc(obj["request_start_utc"])>utc(obj["response_complete_utc"]):
        raise ValueError("capture chronology")
    return obj


def validate_zip(z:zipfile.ZipFile,limit:int,per_file:int,count:int)->dict:
    infos=z.infolist()
    if not 0<len(infos)<=count or sum(i.file_size for i in infos)>limit:
        raise ValueError("ZIP expanded bounds")
    files={}
    lower=set()
    for i in infos:
        p=PurePosixPath(i.filename)
        if (i.filename!=i.orig_filename or p.is_absolute() or str(p)!=i.filename or "\\" in i.filename or ":" in i.filename
                or any(v in {".",".."} for v in p.parts) or i.filename.lower() in lower or i.is_dir()
                or i.flag_bits&1 or stat.S_ISLNK(i.external_attr>>16) or i.file_size>per_file
                or i.compress_type not in {zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED}
                or "externallinks" in i.filename.lower() or "vbaproject" in i.filename.lower()):
            raise ValueError("unsafe ZIP member")
        files[i.filename]=i
        lower.add(i.filename.lower())
    return files


def xml(raw:bytes)->ET.Element:
    if not raw or len(raw)>5_000_000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("unsafe XML")
    if b"\x00" in raw:
        raise ValueError("only UTF-8 XML admitted")
    raw.decode("utf-8")
    return ET.fromstring(raw)


def col(ref:str,num:int)->int:
    m=re.fullmatch(r"([A-Z]{1,3})([1-9]\d{0,4})",ref)
    if not m or int(m.group(2))!=num:
        raise ValueError("cell coordinate mismatch")
    out=0
    for x in m.group(1):
        out=out*26+ord(x)-64
    return out


def end_of_month(d:date)->date:
    return d.replace(day=calendar.monthrange(d.year,d.month)[1])


def axis(first:date,last:date)->tuple[date,...]:
    out=[]
    d=first
    while d<=last:
        out.append(d)
        d=end_of_month(d+timedelta(days=1))
    return tuple(out)


def serial(value:str)->date:
    if not re.fullmatch(r"[1-9]\d{0,5}",value):
        raise ValueError("integer Excel date required")
    d=EPOCH+timedelta(days=int(value))
    if not 0<=(end_of_month(d)-d).days<=3:
        raise ValueError("expected published near-month-end label")
    return d


def value(cell:ET.Element)->str|None:
    if cell.find(X+"f") is not None or cell.find(X+"is") is not None:
        raise ValueError("formulas/inline strings not accepted")
    v=cell.findall(X+"v")
    if len(v)>1:
        raise ValueError("duplicate value")
    return v[0].text if v else None


def number(s:str)->Decimal:
    if not re.fullmatch(r"-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[Ee][+-]?\d+)?",s) or len(s)>48:
        raise ValueError("invalid annual numeric quote")
    d=Decimal(s)
    if not d.is_finite() or abs(d)>100 or abs(d.as_tuple().exponent)>100:
        raise ValueError("annual quote bound")
    return d


def sheet_parse(raw:bytes,strings:list[str],first:date,last:date,tenors:int)->dict[date,dict]:
    root=xml(raw)
    if root.tag!=X+"worksheet" or root.find(X+"sheetData") is None:
        raise ValueError("wrong selected sheet")
    rows={}
    previous=0
    result={}
    for node in root.find(X+"sheetData"):
        if node.tag!=X+"row":
            raise ValueError("unexpected sheetData object")
        n=int(node.attrib["r"])
        if n<=previous or n>5000:
            raise ValueError("row sequence")
        previous=n
        cells={}
        for c in node:
            if c.tag!=X+"c":
                raise ValueError("unexpected worksheet row child")
            j=col(c.attrib["r"],n)
            if j in cells or j>128:
                raise ValueError("duplicate/outside column")
            v=value(c)
            cells[j]=(c.attrib.get("t"),v)
        real={k:v for k,v in cells.items() if v[1] is not None}
        if n<=4:
            rows[n]=real
            continue
        if not real:
            continue
        if 1 not in real or real[1][0] is not None or any(k>tenors+1 for k in real):
            raise ValueError("unregistered data row")
        d=serial(real[1][1])
        month=end_of_month(d)
        if month in result:
            raise ValueError("duplicate month-end")
        vals={"native_date":d}
        for j in range(2,tenors+2):
            cell=real.get(j)
            if cell is not None:
                if cell[0] is not None:
                    raise ValueError("non-numeric spot value")
                vals[j-1]=number(cell[1])
            else:
                vals[j-1]=None
        result[month]=vals
    def shared(entry:tuple)->str:
        if entry[0]!="s" or not entry[1].isdigit():
            raise ValueError("header string reference")
        return strings[int(entry[1])]
    if (set(rows)!={1,2,3,4} or set(rows[1])!={2} or shared(rows[1][2])!="UK nominal spot curve"
            or rows[2] or set(rows[3])!={1} or shared(rows[3][1])!="Maturity"
            or set(rows[4])!=set(range(1,tenors+2)) or shared(rows[4][1])!="years:"):
        raise ValueError("selected nominal spot sheet/header")
    if any(rows[4][j][0] is not None or number(rows[4][j][1])!=Decimal(j-1)/2 for j in range(2,tenors+2)):
        raise ValueError("maturity axis differs")
    if tuple(result)!=axis(first,last):
        raise ValueError("month sequence and coverage mismatch")
    return result


def workbook(raw:bytes,first:date,last:date,tenors:int)->dict:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=validate_zip(z,16_000_000,5_000_000,30)
        required={"xl/workbook.xml","xl/_rels/workbook.xml.rels","xl/sharedStrings.xml","xl/worksheets/sheet5.xml"}
        if not required<=set(files):
            raise ValueError("missing workbook parts")
        for name in files:
            if name.endswith(".rels"):
                doc=xml(z.read(name))
                if any(i.attrib.get("TargetMode")=="External" for i in doc):
                    raise ValueError("external workbook relationship")
        w=xml(z.read("xl/workbook.xml"))
        attrs=w.find(X+"workbookPr").attrib
        if attrs.get("date1904","0") not in {"0","false"}:
            raise ValueError("unsupported date epoch")
        sheets=w.find(X+"sheets")
        wanted=("info","1. fwds, short end","2. fwd curve","3. spot, short end","4. spot curve")
        if tuple(item.attrib["name"] for item in sheets)!=wanted or sheets[-1].attrib[R+"id"]!="rId5":
            raise ValueError("workbook nominal sheet inventory")
        rel=xml(z.read("xl/_rels/workbook.xml.rels"))
        matches=[i for i in rel.findall(P+"Relationship") if i.attrib["Id"]=="rId5"]
        if len(matches)!=1 or matches[0].attrib["Target"]!="worksheets/sheet5.xml":
            raise ValueError("spot relationship identity")
        shared=xml(z.read("xl/sharedStrings.xml"))
        strings=["".join(x.itertext()) for x in shared.findall(X+"si")]
        return sheet_parse(z.read("xl/worksheets/sheet5.xml"),strings,first,last,tenors)


def load(root:Path)->tuple[dict,dict,list]:
    info=receipt(root)
    raw=pin_read(root/"glcnominalmonthedata.zip",ARCHIVE_SHA,4_000_000)
    if len(raw)!=info["bytes"]:
        raise ValueError("outer size")
    data={}
    summaries=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=validate_zip(z,5_000_000,3_000_000,3)
        if set(files)!={v[0] for v in PINS}:
            raise ValueError("unexpected archive members")
        for name,n,compressed,sha,first,last,tenors,count in PINS:
            i=files[name]
            if i.file_size!=n or i.compress_size!=compressed:
                raise ValueError("outer member size")
            payload=z.read(i)
            if hashlib.sha256(payload).hexdigest()!=sha:
                raise ValueError("workbook pin")
            rows=workbook(payload,first,last,tenors)
            if len(rows)!=count or set(rows)&set(data):
                raise ValueError("workbook labels")
            summaries.append({"member":name,"sha256":sha,"bytes":n,"month_labels":len(rows),
                              "first_calendar_label":first.isoformat(),"last_calendar_label":last.isoformat(),
                              "tenor_grid_half_year_steps":tenors,"native_month_end_offset_days":dict(Counter(str((d-v["native_date"]).days) for d,v in rows.items())),"native_weekend_labels":sum(v["native_date"].weekday()>=5 for v in rows.values()),"missing_2year":sum(v[4] is None for v in rows.values()),
                              "missing_10year":sum(v[20] is None for v in rows.values()),
                              "available_25year":sum(v.get(50) is not None for v in rows.values()),
                              "available_40year":sum(v.get(80) is not None for v in rows.values())})
            data.update(rows)
    if tuple(data)!=axis(PINS[0][4],PINS[-1][5]):
        raise ValueError("combined calendar sequence")
    return data,info,summaries


def month_last(rows:dict)->dict:
    result={}
    for d in sorted(rows):
        result[end_of_month(d)]=(d,rows[d])
    return result


def slope_summary(values:list[Decimal])->dict:
    if not values:
        return {"count":0,"median_annual_bp_rounded_tenth":None,"negative":0,"zero":0,"positive":0}
    levels=[Fraction(v) for v in values]
    m=median(levels)*1000
    return {"count":len(values),"median_annual_bp_rounded_tenth":round(m),
            "negative":sum(v<0 for v in levels),"zero":sum(v==0 for v in levels),"positive":sum(v>0 for v in levels)}


def window(uk:dict,us:dict,fx:dict,start:date,end:date)->dict:
    dates={d for d in uk if start<=d<=end}
    u={d for d in dates if d in us and all(us[d][1].get(k) is not None for k in ("2 Yr","10 Yr"))}
    f={d for d in dates if d in fx and ecb.cross_rate(fx[d][1],"USD","GBP") is not None}
    k={d for d in dates if uk[d].get(4) is not None and uk[d].get(20) is not None}
    both=k&u
    joint=both&f
    states=Counter(f"{int(d in k)}{int(d in u)}{int(d in f)}" for d in dates)
    if any(us[d][0]>d for d in u) or any(fx[d][0]>d for d in f):
        raise ValueError("future month anchor")
    return {"start":start.isoformat(),"end":end.isoformat(),"UK_calendar_labels":len(dates),"UK_2y10y_complete":len(k),
            "US_latest_within_month_2y10y_complete":len(u),"ECB_latest_within_month_USD_GBP_complete":len(f),
            "UK_US_common_months":len(both),"joint_UK_US_ECB_months":len(joint),"coverage_partition_UK_US_ECB":dict(states),
            "US_native_date_equals_UK_calendar_label":sum(us[d][0]==d for d in both),
            "US_native_date_equals_UK_native_label":sum(us[d][0]==uk[d]["native_date"] for d in both),
            "UK_native_month_end_offset_days":dict(Counter(str((d-uk[d]["native_date"]).days) for d in dates)),
            "ECB_native_date_equals_UK_calendar_label":sum(fx[d][0]==d for d in joint),
            "ECB_native_date_equals_UK_native_label":sum(fx[d][0]==uk[d]["native_date"] for d in joint),
            "US_month_end_offset_days":dict(Counter(str((d-us[d][0]).days) for d in both)),
            "ECB_month_end_offset_days":dict(Counter(str((d-fx[d][0]).days) for d in joint)),
            "UK_spot_10y_minus_2y_private_summary":slope_summary([uk[d][20]-uk[d][4] for d in sorted(both)]),
            "US_par_10y_minus_2y_private_summary":slope_summary([us[d][1]["10 Yr"]-us[d][1]["2 Yr"] for d in sorted(both)]),
            "actual_capture_only_historical_support":0}


def receipt_bytes(boe:Path,old_root:Path,current_root:Path,ecb_root:Path)->bytes:
    uk,meta,books=load(boe)
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root/name,exists=True)
    old=tsy.load_pinned_sources(old_root)
    values,_=treasury.load(current_root)
    nominal,_,boundary=treasury.combine(old,values)
    for name in ("eurofxref-hist.zip","ecb-source-receipt.json"):
        _checked_local_path(ecb_root/name,exists=True)
    ref=ecb.load_archive(ecb_root/"eurofxref-hist.zip",ecb_root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    result={"schema":"quantai-boe-monthly-spot-reference-v1","classification":"private noncommercial research; actual monthly nominal curve",
            "sources":{"source":SOURCE,"index":INFO,"methodology":METH,"legal":TERMS,"source_receipt_sha256":RECEIPT_SHA,
                       "capture":meta,"workbooks":books,"Treasury_archive_sha256":tsy.RECEIPT_SHA256,
                       "Treasury_current_sha256":treasury.RECEIPT_SHA,"Treasury_boundary":boundary,
                       "ECB_archive_sha256":ref.zip_digest,"ECB_receipt_sha256":ref.receipt_digest,
                       "rights":"BoE archive internal personal noncommercial only; third-party permissions unresolved; keep aggregate private, no redistribution"},
            "protocol":{"UK_curve":"selected 4. spot curve sheet, nominal annual continuously compounded fitted spot yields; not instantaneous forwards",
                        "UK_month":"native near-month-end workbook label mapped to calendar month-end only, preserved native label; historic weekend labels not verified trading/event date",
                        "US_curve":"latest native daily par 2/10-year quote in same calendar month, no exact date equality presumed",
                        "FX":"latest ECB native USD/GBP cross within month, contextual support only; no currency conversion of yields",
                        "bounds":"no interpolation, no fallback to older complete quote, missing maturities retained",
                        "basis":"private separate within-country slope descriptive summaries; do not subtract differing UK spot vs US par conventions",
                        "published_precision":"private median annual basis points rounded to tenth, not assertion of market precision",
                        "publication":"monthly archive close of second working day; daily curve typically next business day noon; source revision history unknown",
                        "notice":"daily publication pause 2026-12-18 through 2027-01-04, source provider switch from Dec18 curve; no Dec monthly row observed"},
            "windows":[window(uk,month_last(nominal),month_last({r.day:r for r in ref.rows}),a,b) for a,b in WINDOWS],
            "limitations":["BoE fitted quote native monthly labels vary between calendar end and near month-end and can be nontrading dates; actual valuation timestamp unknown",
                           "additional short/long tenor grid and missingness differ by vintage; no quoted equivalence or actual returns",
                           "existing source snapshots retrieved Dec26 2026 after historical dates, no first issue proof",
                           "BoE source terms separate archive from database OGL, third-party input rights remain unresolved"],
            "claims":{"actual_new_source":True,"historical_as_issued_verified":False,"independent_price_validation":False,
                      "cross_sovereign_quote_equivalence":False,"forecast_or_edge":False,"investment_signal":False,
                      "actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
