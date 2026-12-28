"""Private, exact-pinned comparative evidence: output aggregates, never source rows."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import nyfed_funding_reference as fed  # noqa: E402
from quantai.research.sofr_methodology_vintage_review import (  # noqa: E402
    FictionalDvpTrade,
    compare_indicative,
    fictional_trim_review,
    methodology_label,
)

INDICATIVE_SHA="5366d238cb38dabb604f877da2bb27bea80243e0e8cab4f7383463ebee1763e8"
OFFICIAL_SHA="184a02a0fb727d6c19eff07ae875201f285899c8d5db92a6cb76f9be7e2a13ba"
Q="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
CAPTURE= datetime(2026,12,28,2,32,tzinfo=UTC)  # conservative post-download minute label


def pinned(path:Path,digest:str,expected_bytes:int):
    with path.open("rb") as f:
        raw=f.read(expected_bytes+1)
    if len(raw)!=expected_bytes or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("private source byte count or SHA256 mismatch")
    return raw


def display_rate(raw:Decimal) -> tuple[int,Decimal]:
    # Source cells explicitly use Excel 0.00 decimal format. Permit only tiny serialization residue,
    # never arbitrary market quote rounding or an actual finer-precision datum.
    if not raw.is_finite():
        raise ValueError("nonfinite source number")
    rounded=raw.quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    residual=abs(raw-rounded)
    if residual>Decimal("1e-12"):
        raise ValueError("source value exceeds decimal-display serialization tolerance")
    return fed.bp(rounded),residual


def read_indicative(path:Path)->tuple[dict,dict]:
    from io import BytesIO
    # Exact-pinned OOXML workbook, bounded archive members, no formulas evaluated.
    raw=pinned(path,INDICATIVE_SHA,39929)
    with ZipFile(BytesIO(raw)) as z:
        for name in ("xl/workbook.xml","xl/worksheets/sheet1.xml","xl/sharedStrings.xml","xl/styles.xml"):
            if z.getinfo(name).file_size>250000:
                raise ValueError("unbounded source workbook member")
        w=ET.fromstring(z.read("xl/workbook.xml"))
        if w.find(Q+"workbookPr").get("date1904") not in (None,"0"):
            raise ValueError("unexpected Excel date system")
        shared=ET.fromstring(z.read("xl/sharedStrings.xml"))
        strings=["".join(t.text or "" for t in s.iter(Q+"t")) for s in shared]
        sheet=ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        styles=ET.fromstring(z.read("xl/styles.xml"))
        if styles.find(Q+"cellXfs")[10].get("numFmtId")!="2":
            raise ValueError("source rate display is not two decimal places")
    rows={int(r.get("r")):r for r in sheet.findall(Q+"sheetData/"+Q+"row")}
    header={c.get("r"):strings[int(c.findtext(Q+"v"))] for c in rows[6].findall(Q+"c")
            if c.get("r") in ("A6","B6","C6")}
    if header!={"A6":"Date","B6":"Rate","C6":"Volume"}:
        raise ValueError("unexpected source workbook columns")
    result={}
    last=None
    residuals=[]
    for i in range(7,1123):
        cells={c.get("r"):c for c in rows[i].findall(Q+"c")}
        values=[]
        for col in "ABC":
            c=cells[f"{col}{i}"]
            if c.get("t") is not None or c.find(Q+"f") is not None:
                raise ValueError("explicit stored numeric cell required")
            values.append(Decimal(c.findtext(Q+"v")))
        serial,rate,volume=values
        if (serial!=serial.to_integral_value() or volume!=volume.to_integral_value()
                or not volume>0):
            raise ValueError("explicit whole Excel date and positive rounded USD billion volume")
        day=date(1899,12,30)+timedelta(days=int(serial))
        if last is not None and day<=last:
            raise ValueError("strictly ascending unique indicative dates")
        if cells[f"B{i}"].get("s")!="10":
            raise ValueError("unregistered source rate cell display format")
        result[day],residual=display_rate(rate)
        residuals.append(residual)
        last=day
    if len(result)!=1116:
        raise ValueError("unexpected source count")
    return result,{"nonzero_serialization_residual_count":sum(x!=0 for x in residuals),
                   "max_absolute_serialization_residual_percent":str(max(residuals))}


def audit(workbook:Path, official_json:Path)->dict:
    indicative,display=read_indicative(workbook)
    raw=pinned(official_json,OFFICIAL_SHA,236983)
    official_rows=fed.parse(raw,"SOFR",1117,CAPTURE)
    official={d:r.bp for d,r in official_rows.items()}
    result=compare_indicative(official,indicative)
    yearly={str(y):compare_indicative({d:v for d,v in official.items() if d.year==y},
                                    {d:v for d,v in indicative.items() if d.year==y}) for y in range(2020,2025)}
    both=indicative.keys()&official.keys()
    # Separate integer oracle: compare directly, no construction of the aggregate delta vector.
    assert result["same"]==sum(indicative[d]==official[d] for d in both)
    assert result["higher"]==sum(indicative[d]>official[d] for d in both)
    assert result["lower"]==sum(indicative[d]<official[d] for d in both)
    assert sum(x["matched"] for x in yearly.values())==result["matched"]
    assert result["official_only"]==1
    missing=official.keys()-indicative.keys()
    assert all(official_rows[d].footnote==2 and official_rows[d].percentiles is None for d in missing)
    return {
        "scope":"derived_aggregates_from_private_pinned_consultation_and_official_history",
        "comparison":result,"yearly_comparisons":yearly,"source_display_normalization":display,
        "official_only_with_footnote_2_missing_percentiles":len(missing),
        "actual_source_historical_receipt":None,
        "method_boundary":[methodology_label(date(2024,11,21),date(2024,11,22)),
                           methodology_label(date(2024,11,22),date(2024,11,25))],
        "fictional_tie_example":fictional_trim_review([
            FictionalDvpTrade("A",480,10,False),FictionalDvpTrade("B",490,12,False),
            FictionalDvpTrade("C",490,18,False),FictionalDvpTrade("D",500,60,False),
            FictionalDvpTrade("E",470,15,True)]),
    }


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("private_indicative_workbook",type=Path)
    p.add_argument("private_official_json",type=Path)
    args=p.parse_args()
    print(json.dumps(audit(args.private_indicative_workbook,args.private_official_json),sort_keys=True,indent=2))
