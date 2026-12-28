"""Private pinned Board HTML documents, output only aggregate correction comparisons."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.g5_correction_review import (  # noqa: E402
    LABELS,
    aggregate,
    correction_label,
)

PINS={
    "g5-20261201.html":(84401,"10ccc6a8053acdb077bc41f6f4718dcb39389247bab48851d285744f346bf425"),
    "g5-current.html":(84401,"8097134dc6d40f026a45fd244aa1ee881f804c822f3bc129aeed037b97416b0d"),
    "h10-20261109.html":(84851,"749beb20ef9e96e464275e99e51399d92584c79061a2d75ea973373eed268cc3"),
    "h10-20261116.html":(85356,"b0403b07e1e479940ea04919973560dfc9459ac3bcb35f3278a3b5239b9e536f"),
    "h10-20261123.html":(85356,"721e79481969713ac9b1700fe86109bbe13d9deb4cc7e68e3cdc966820e65d10"),
    "h10-20261130.html":(85356,"fa4d487c9feef78837058feaf4f9781fb7a0ffd1455e979547a13049e74216bc"),
    "h10-20261207.html":(85356,"3605b36b79c239a8cb24ec90dc643ef905763cee8fa479280109fa194ec8c635"),
}


class NativeTable(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables=[]
        self.table=None
        self.row=None
        self.cell=None
        self.text=[]

    def finish_cell(self):
        if self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split()))
            self.cell=None

    def finish_row(self):
        if self.row is not None:
            self.finish_cell()
            self.table.append(self.row)
            self.row=None

    def handle_starttag(self,tag,attrs):
        if tag=="table":
            if self.table is not None:
                raise ValueError("nested table not supported")
            self.table=[]
        elif tag=="tr" and self.table is not None:
            self.finish_row()
            self.row=[]
        elif tag in ("th","td") and self.row is not None:
            self.finish_cell()
            self.cell=[]

    def handle_data(self,data):
        self.text.append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self,tag):
        if tag in ("th","td"):
            self.finish_cell()
        elif tag=="tr":
            self.finish_row()
        elif tag=="table" and self.table is not None:
            self.finish_row()
            self.tables.append(self.table)
            self.table=None


def load_table(path:Path,release_label:str):
    size,pin=PINS[path.name]
    with path.open("rb") as f:
        raw=f.read(size+1)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("exact private Board release-size and SHA pin")
    t=NativeTable()
    t.feed(raw.decode("utf-8"))
    text=" ".join(" ".join(t.text).split())
    if "Release Date: "+release_label not in text or len(t.tables)!=1 or len(t.tables[0])!=27:
        raise ValueError("unexpected Board release label or row structure")
    header,*records=t.tables[0]
    rows={}
    for r in records:
        if len(r)!=len(header) or tuple(r[:2]) in rows:
            raise ValueError("duplicate or mismatched native table row")
        rows[tuple(r[:2])]=tuple(r[2:])
    return tuple(header),rows


def audit(root):
    h,old=load_table(root/"g5-20261201.html","December 1, 2026")
    hc,new=load_table(root/"g5-current.html","December 8, 2026")
    assert h==hc==("COUNTRY","CURRENCY","November 2026","October 2026","September 2026","November 2025")
    daily={k:{} for k in old}
    for name,document in (("h10-20261109.html","November 9, 2026"),("h10-20261116.html","November 16, 2026"),
                          ("h10-20261123.html","November 23, 2026"),("h10-20261130.html","November 30, 2026"),
                          ("h10-20261207.html","December 7, 2026")):
        header,rows=load_table(root/name,document)
        assert header[:2]==("COUNTRY","CURRENCY") and len(header)==7 and rows.keys()==old.keys()
        for label in header[2:]:
            assert re.fullmatch(r"(Nov\.|Dec\.) [0-9]{1,2}",label)
        for k,values in rows.items():
            for label,x in zip(header[2:],values,strict=True):
                if label.startswith("Nov."):
                    day=date(2026,11,int(label.split()[1]))
                    if day in daily[k]:
                        raise ValueError("duplicate daily source label")
                    daily[k][day]=None if x=="ND" else x
    result=aggregate(old,new,daily)
    checks=0
    for k in new:
        vals=[Decimal(daily[k][d]) for d in LABELS if daily[k][d] is not None]
        assert len(vals)==19
        assert (sum(vals)/len(vals)).quantize(Decimal(".0001"),rounding=ROUND_HALF_UP)==Decimal(new[k][0])
        checks+=1
    assert result["currencies_changed"]==23 and result["indices_changed_in_captured_displays"]==0
    return {"scope":"actual_current_capture_of_original_labeled_and_corrected_Board_documents",
            "aggregate":result,"independent_decimal_average_checks":checks,
            "correction_channel_examples":[correction_label(k,date(2026,12,8)) for k in
               ("G5_monthly_HTML","H10_DDP_20261130","H10_DDP_20261207","H10_weekly_HTML")]}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("private_capture_dir",type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.private_capture_dir),sort_keys=True,indent=2))
