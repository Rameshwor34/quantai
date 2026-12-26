"""Official current Treasury XML bridge to prior 2024 archival context coverage."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from quantai.data import cftc_current_bridge as cot
from quantai.data import cftc_position_panel as panel
from quantai.data import cftc_position_source as cbase
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.research import treasury_cftc_regime_coverage as prev

RECEIPT="treasury-current-source-receipt.json"
RECEIPT_SHA="e067919c22fef33da8c699cfb90d45bb6fc00fe14912e4e97430e8c18a603a3d"
ENDPOINT="https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
A="{http://www.w3.org/2005/Atom}"
M="{http://schemas.microsoft.com/ado/2007/08/dataservices/metadata}"
D="{http://schemas.microsoft.com/ado/2007/08/dataservices}"
START_NEW=date(2025,2,18)
PINS={
 (2025,"nominal"):("cc5379ee3ddf6f0abc6af82804a67a1d0a85f9b9b5c2fcc9d6755615c2e56972",345104),
 (2025,"bill"):("0be6f2b3eb1f13e873a7cf26f26b6cf13709e8e45431dc875d66cbb3e474021e",909930),
 (2026,"nominal"):("30bfdcd34953656835b0cf72fbd16035722f52b12dda36d2c40851dd8d3c0815",380721),
 (2026,"bill"):("a2c1ee1f5313cc03f203c8b0d85feeec8c5be03a47d4d37e4e1cb98c77bd291f",954620),
}
NOM={
 "BC_1MONTH":"1 Mo","BC_1_5MONTH":"1.5 Mo","BC_2MONTH":"2 Mo","BC_3MONTH":"3 Mo","BC_4MONTH":"4 Mo",
 "BC_6MONTH":"6 Mo","BC_1YEAR":"1 Yr","BC_2YEAR":"2 Yr","BC_3YEAR":"3 Yr","BC_5YEAR":"5 Yr",
 "BC_7YEAR":"7 Yr","BC_10YEAR":"10 Yr","BC_20YEAR":"20 Yr","BC_30YEAR":"30 Yr",
}
WEEKS=(4,6,8,13,17,26,52)
BILL={f"ROUND_B1_{field}_{w}WK_2":f"{w} WEEKS {name}" for w in WEEKS
      for field,name in (("CLOSE","BANK DISCOUNT"),("YIELD","COUPON EQUIVALENT"))}


def source_url(year:int,key:str)->str:
    series={"nominal":"daily_treasury_yield_curve","bill":"daily_treasury_bill_rates"}[key]
    return f"{ENDPOINT}?data={series}&field_tdr_date_value={year}"


def canon_clock(text:str)->datetime:
    dt=datetime.fromisoformat(text.replace("Z","+00:00"))
    if dt.tzinfo is None or dt.utcoffset()!=timedelta(0):
        raise ValueError("UTC timestamp required")
    return dt


def date_value(node:ET.Element)->date:
    if node.attrib!={M+"type":"Edm.DateTime"} or node.text is None or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00",node.text):
        raise ValueError("noncanonical date field")
    return date.fromisoformat(node.text[:10])


def rate(node:ET.Element)->Decimal|None:
    if node.attrib=={M+"type":"Edm.Double",M+"null":"true"} and node.text is None:
        return None
    if node.attrib!={M+"type":"Edm.Double"} or node.text is None or not re.fullmatch(r"-?(?:0|[1-9]\d{0,2})(?:\.\d{1,2})?",node.text):
        raise ValueError("invalid annual percentage quotation")
    v=Decimal(node.text)
    if v < -100 or v >100:
        raise ValueError("rate outside bound")
    return v


def expected_fields(key:str,d:date,with_id:bool)->tuple[str,...]:
    new=d>=START_NEW
    weeks=tuple(w for w in WEEKS if w!=6 or new)
    if key=="nominal":
        return (("Id",) if with_id else ())+("NEW_DATE",)+tuple(k for k in NOM if k!="BC_1_5MONTH" or new)+("BC_30YEARDISPLAY",)
    if key=="bill":
        return ((("DailyTreasuryBillRateDataId",) if with_id else ())+("INDEX_DATE",)
                +tuple(f"ROUND_B1_{field}_{w}WK_2" for w in weeks for field in ("CLOSE","YIELD"))
                +("BOND_MKT_UNAVAIL_REASON",)+tuple(f"MATURITY_DATE_{w}WK" for w in weeks)
                +tuple(f"CUSIP_{w}WK" for w in weeks)+("QUOTE_DATE","CF_NEW_DATE")
                +tuple(f"CS_{w}WK_{field}_AVG" for w in weeks for field in ("CLOSE","YIELD"))+("CF_WEEK",))
    raise ValueError("unknown source key")


def parse(raw:bytes,year:int,key:str)->tuple[dict,dict]:
    if (year,key) not in PINS or not 0<len(raw)<=1_000_000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("unsafe or unregistered XML")
    feed=ET.fromstring(raw)
    title="DailyTreasuryYieldCurveRateData" if key=="nominal" else "DailyTreasuryBillRateData"
    if feed.tag!=A+"feed" or feed.findtext(A+"title")!=title:
        raise ValueError("feed identity mismatch")
    expected_root=("title","id","updated","link")
    children=list(feed)
    if tuple(x.tag for x in children[:4])!=tuple(A+k for k in expected_root) or any(x.tag!=A+"entry" for x in children[4:]):
        raise ValueError("unexpected feed layout or pagination")
    links=feed.findall(A+"link")
    if len(links)!=1 or links[0].attrib!={"rel":"self","title":title,"href":title}:
        raise ValueError("unexpected feed link")
    feed_updated=canon_clock(feed.findtext(A+"updated"))
    rows={}
    updates=[]
    ids=set()
    id_rows=0
    new_rows=0
    alternative_counts=Counter()
    previous=date.min
    for entry in children[4:]:
        fields=tuple(c.tag for c in entry)
        with_id=fields[0]==A+"id"
        expected=("id","title","updated","author","link","category","content") if with_id else ("title","updated","author","category","content")
        if fields!=tuple(A+k for k in expected) or (year==2026 and not with_id):
            raise ValueError("unexpected entry schema")
        updated=canon_clock(entry.findtext(A+"updated"))
        updates.append(updated)
        content=entry.find(A+"content")
        if content.attrib!={"type":"application/xml"} or len(content)!=1 or content[0].tag!=M+"properties":
            raise ValueError("unexpected XML content structure")
        elems=list(content[0])
        names=tuple(c.tag.removeprefix(D) for c in elems)
        if len(set(names))!=len(names) or any(not c.tag.startswith(D) or len(c) for c in elems):
            raise ValueError("duplicate or invalid data property")
        p=dict(zip(names,elems,strict=True))
        day=date_value(p["NEW_DATE" if key=="nominal" else "INDEX_DATE"])
        if day.year!=year or day.weekday()>=5 or day<=previous:
            raise ValueError("invalid, duplicate, or unordered quote label")
        previous=day
        if names!=expected_fields(key,day,with_id):
            raise ValueError("unexpected source property schema")
        if with_id:
            v=p["Id" if key=="nominal" else "DailyTreasuryBillRateDataId"]
            if v.attrib!={M+"type":"Edm.Int32"} or not v.text or not re.fullmatch(r"\d{1,12}",v.text) or v.text in ids:
                raise ValueError("bad or duplicate provider identity")
            ids.add(v.text)
            id_rows+=1
        if day>=START_NEW:
            new_rows+=1
        mapping=NOM if key=="nominal" else BILL
        result={name:rate(p[k]) if k in p else None for k,name in mapping.items()}
        if key=="nominal":
            if rate(p["BC_30YEARDISPLAY"])!=result["30 Yr"]:
                raise ValueError("30-year display disagrees with nominal field")
        else:
            if date_value(p["QUOTE_DATE"])!=day or p["CF_NEW_DATE"].text!=day.strftime("%m/%d/%Y"):
                raise ValueError("bill source date identities disagree")
            # The ROUND fields are the display-table quotations. CS_* is a
            # distinct alternate value, never substituted as an official quote.
            for basis,field in (("discount","CLOSE"),("coupon","YIELD")):
                x=rate(p[f"CS_13WK_{field}_AVG"])
                y=result["13 WEEKS BANK DISCOUNT" if basis=="discount" else "13 WEEKS COUPON EQUIVALENT"]
                alternative_counts[basis]+=x!=y
        rows[day]=result
    first=date(year,1,2)
    last=date(2025,12,31) if year==2025 else date(2026,12,24)
    if len(rows)!=(249 if year==2025 else 246) or min(rows)!=first or max(rows)!=last or max(updates)!=feed_updated:
        raise ValueError("pinned source coverage or feed update mismatch")
    return rows,{"labels":len(rows),"first_label":first.isoformat(),"last_label":last.isoformat(),
                 "rows_with_provider_integer_id":id_rows,"rows_with_new_2025_fields":new_rows,
                 "metadata_update_utc_min":min(updates).isoformat(),"metadata_update_utc_max":max(updates).isoformat(),
                 "distinct_entry_update_clocks":len(set(updates)),
                 "metadata_update_later_than_quote_calendar_day":sum(u.date()>d for d,u in zip(rows,updates,strict=True)),
                 "alternate_13wk_fields_differ_from_display_field":dict(alternative_counts)}


def load(root:Path)->tuple[dict,dict]:
    raw=read_bounded(root/RECEIPT,8192)
    if hashlib.sha256(raw).hexdigest()!=RECEIPT_SHA:
        raise ValueError("receipt SHA mismatch")
    receipt=json.loads(raw)
    if len(receipt)!=4:
        raise ValueError("receipt count")
    values={}
    info={}
    for (year,key),e in zip(PINS,receipt,strict=True):
        sha,size=PINS[year,key]
        if (e["year"]!=year or e["key"]!=key or e["sha256"]!=sha or e["bytes"]!=size
                or e["source"]!=source_url(year,key) or e["method"]!="GET" or e["status"]!=200):
            raise ValueError("receipt identity mismatch")
        start=canon_clock(e["request_start_utc"])
        end=canon_clock(e["response_complete_utc"])
        if start>end or end.date()!=date(2026,12,26):
            raise ValueError("invalid capture clock")
        payload=read_bounded(root/f"treasury-{key}-{year}.xml",1_000_000)
        if len(payload)!=size or hashlib.sha256(payload).hexdigest()!=sha:
            raise ValueError("payload identity mismatch")
        values[year,key],summary=parse(payload,year,key)
        if canon_clock(summary["metadata_update_utc_max"])>end:
            raise ValueError("metadata update after capture")
        info[f"{year}-{key}"]={"acquisition":e,"schema_coverage":summary}
    # Explicit independent rendered primary-source metadata anchors (published
    # page labels checked at acquisition); disambiguate ROUND vs CS fields.
    for y,d,want in ((2025,date(2025,2,14),(Decimal("4.22"),Decimal("4.32"))),
                     (2025,date(2025,12,31),(Decimal("3.57"),Decimal("3.65"))),
                     (2026,date(2026,12,24),(Decimal("4.34"),Decimal("4.45")))):
        r=values[y,"bill"][d]
        if (r["13 WEEKS BANK DISCOUNT"],r["13 WEEKS COUPON EQUIVALENT"])!=want:
            raise ValueError("bill display field mapping failed")
    return values,info


def quote_coverage(n:dict,b:dict)->dict:
    dates=set(n)&set(b)
    joint=[d for d in dates if all(n[d].get(k) is not None for k in ("2 Yr","10 Yr")) and
           all(b[d].get(k) is not None for k in ("13 WEEKS BANK DISCOUNT","13 WEEKS COUPON EQUIVALENT"))]
    return {"nominal_labels":len(n),"bill_labels":len(b),"date_intersection":len(dates),
            "selected_same_date_complete":len(joint),
            "latest_nominal_label":max(n).isoformat(),"latest_bill_label":max(b).isoformat(),
            "latest_common_complete_label":max(joint).isoformat() if joint else None,
            "nominal_per_field_missing":{k:sum(v.get(k) is None for v in n.values()) for k in NOM.values()},
            "bill_per_field_missing":{k:sum(v.get(k) is None for v in b.values()) for k in BILL.values()}}


def combine(old:dict,values:dict)->tuple[dict,dict,dict]:
    nominal=old["nominal"].rows
    bill=old["bill"].rows
    if set(old["nominal"].columns)!=set(NOM.values())-{"1.5 Mo"} or set(old["bill"].columns)!=set(BILL.values())-{"6 WEEKS BANK DISCOUNT","6 WEEKS COUPON EQUIVALENT"}:
        raise ValueError("old/new field crosswalk mismatch")
    n=dict(nominal)
    b=dict(bill)
    for year in (2025,2026):
        nn,bb=values[year,"nominal"],values[year,"bill"]
        if set(n)&set(nn) or set(b)&set(bb):
            raise ValueError("overlapping dates require separate vintage comparison")
        n.update(nn)
        b.update(bb)
    boundary={"last_prior_nominal_label":max(nominal).isoformat(),"first_extension_nominal_label":min(values[2025,"nominal"]).isoformat(),
              "overlapping_date_labels":0,"common_legacy_nominal_fields":len(old["nominal"].columns),
              "common_legacy_bill_fields":len(old["bill"].columns),"new_nominal_field":"1.5 Mo","new_bill_fields":2,
              "revision_agreement_not_tested_no_overlap":True}
    return n,b,boundary


def coverage_bridge(old_ctx:prev.TreasuryContext,new_ctx:prev.TreasuryContext,rows:list[cbase.Row],axes:dict)->dict:
    panels={c:{} for c in prev.CODES}
    for r in rows:
        if r.code in panels:
            if r.day in panels[r.code]:
                raise ValueError("duplicate selected CFTC report label")
            panels[r.code][r.day]=r
    result={}
    for year in (2025,2026):
        dates=axes[year]
        core=set.intersection(*({d for d in dates if prev.weekly_record(panels[c],d)[1] is not None} for c in prev.CORE))
        all4=set.intersection(*({d for d in dates if prev.weekly_record(panels[c],d)[1] is not None} for c in prev.CODES))
        summaries={}
        supports=[]
        for lag,cap in prev.SCENARIOS:
            before=Counter()
            after=Counter()
            supported=set()
            for d in dates:
                if d.weekday()!=1 or d>prev.LAST_WEEKLY:
                    continue
                issue=datetime.combine(d,time.min,UTC)
                x,_=old_ctx.lookup(issue,lag,cap)
                y,v=new_ctx.lookup(issue,lag,cap)
                before[x]+=1
                after[y]+=1
                if v is not None:
                    supported.add(d)
            supports.append(supported)
            summaries[f"lag{lag}_age{cap}"]={"old_archive_state_counts":dict(before),"extended_archive_state_counts":dict(after),
                                            "matched_core_targets":len(core&supported),"matched_all_four_targets":len(all4&supported)}
        common=set.intersection(*supports)
        result[str(year)]={"CFTC_only_core_targets":len(core),"CFTC_only_all_four_targets":len(all4),
                           "all_scenarios_new_treasury_labels":len(common),"common_core_targets":len(common&core),
                           "common_all_four_targets":len(common&all4),"scenarios":summaries,
                           "actual_capture_only_historical_issue_support":0}
    return result


def receipt_bytes(root:Path,old_root:Path,historical_root:Path,current_root:Path)->bytes:
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root/name,exists=True)
    old=tsy.load_pinned_sources(old_root)
    values,info=load(root)
    n,b,boundary=combine(old,values)
    bridge_pin=hashlib.sha256(cot.receipt_bytes(current_root,historical_root)).hexdigest()
    if bridge_pin!=prev.BRIDGE_SHA:
        raise ValueError("prior CFTC bridge changed")
    rows=[]
    axes={}
    for y in (2024,2025,2026):
        if y==2024:
            s=panel.spec(y)
            rows.extend(panel.parse_year(cbase.pinned(historical_root/s.file,s.sha,4_000_000),y))
        else:
            s=cot.spec(y)
            rows.extend(cot.parse_archive(cbase.pinned(current_root/s.file,s.sha,4_000_000),y))
            axes[y]=cot.axis(y)
    result={"schema":"quantai-treasury-current-coverage-v1",
            "status":"actual official 2025-26 XML coverage extension, local descriptive only",
            "sources":{"receipt_sha256":RECEIPT_SHA,"current_xml":info,"official_xml_docs":"https://home.treasury.gov/treasury-daily-interest-rate-xml-feed",
                       "new_field_notice":"https://home.treasury.gov/developer-notice-xml-changes",
                       "prior_treasury_receipt_sha256":tsy.RECEIPT_SHA256,"CFTC_reference_bridge_sha256":bridge_pin,
                       "rights":"conditional-review; Treasury site policies, government works and potential third-party rights; no raw redistribution"},
            "protocol":{"nominal_fields":"BC_* published fixed-maturity annual par yields; 30-year display checked",
                        "bill_fields":"ROUND_B1_CLOSE_* bank discount and ROUND_B1_YIELD_* coupon equivalent; CS_* alternatives not substituted",
                        "display_mapping_anchors":"2025-02-14,2025-12-31,2026-12-24 checked against official rendered bill table",
                        "new_fields_since":"2025-02-18; absent prior 31 labels, not zero",
                        "units":"annual percentage quotations, not holding-period risk-free return",
                        "metadata_update":"entry updated/feed updated are current XML metadata, not historical first release",
                        "coverage_bridge":"same M1696 exact CFTC weekly chain, lag1/2/7 NY-midnight and 7/10 age caps; only coverage no target metrics",
                        "actual_capture_only":"all response completions 2026-12-26 after all registered historical weekly issues"},
            "boundary":boundary,
            "coverage":{str(y):quote_coverage(values[y,"nominal"],values[y,"bill"]) for y in (2025,2026)},
            "extended_context_coverage":coverage_bridge(prev.TreasuryContext(old["nominal"].rows,old["bill"].rows),
                                                        prev.TreasuryContext(n,b),rows,axes),
            "claims":{"actual_current_data_acquired":True,"historical_as_issued_verified":False,
                      "historical_first_release_verified":False,"true_risk_free_return":False,"forecast_or_edge":False,
                      "investment_signal":False,"orders_authorized":False,"commercial_clearance":False,"raw_rows_exported":False},
            "limitations":["2026 observed through December 24, not full-year coverage",
                           "2025/26 source dates do not overlap archival 2024 dates; no revision agreement asserted",
                           "nominal and bill series have different quoting conventions, no synthetic substitution",
                           "hypothetical lag coverage not historical tradable context; actual capture-only issue support zero"]}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
