import io
import zipfile
from datetime import date
from decimal import Decimal
from fractions import Fraction

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research import boe_monthly_spot_reference as r

STRINGS=["UK nominal spot curve","Maturity","years:"]


def xcol(n):
    s=""
    while n:
        n,j=divmod(n-1,26)
        s=chr(j+65)+s
    return s


def cell(ref,value=None,typ=None):
    kind="" if typ is None else f' t="{typ}"'
    val="" if value is None else f"<v>{value}</v>"
    return f'<c r="{ref}"{kind}>{val}</c>'


def sheet(dates,tenors=20,alter=None):
    heads=["<row r=\"1\">"+cell("B1","0","s")+"</row>",'<row r="2"/>',
           '<row r="3">'+cell("A3","1","s")+"</row>",
           '<row r="4">'+cell("A4","2","s")+"".join(cell(xcol(j)+"4",str(Decimal(j-1)/2))for j in range(2,tenors+2))+"</row>"]
    rows=[]
    for i,d in enumerate(dates,5):
        rows.append(f'<row r="{i}">'+cell("A"+str(i),str((d-r.EPOCH).days))+
                    cell("E"+str(i),"2.5")+cell("U"+str(i),"3.75")+"</row>")
    text='<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+"".join(heads+rows)+'</sheetData></worksheet>'
    if alter:
        text=alter(text)
    return text.encode()


@pytest.mark.parametrize("d",[date(2024,6,28),date(2024,6,30),date(2026,11,30)])
def test_native_near_end_serial(d):
    assert r.serial(str((d-r.EPOCH).days))==d


def test_reject_midmonth_serial():
    with pytest.raises(ValueError):
        r.serial(str((date(2024,6,25)-r.EPOCH).days))


def test_native_date_preservation_and_complete_grid():
    first,last=date(2024,5,31),date(2024,6,30)
    data=r.sheet_parse(sheet([first,date(2024,6,28)]),STRINGS,first,last,20)
    assert list(data)==[first,last]
    assert data[last]["native_date"]==date(2024,6,28) and data[last][4]==Decimal("2.5")
    assert data[last][20]==Decimal("3.75") and data[last][1] is None


def test_missing_month_and_duplicate_same_month():
    first,last=date(2024,5,31),date(2024,6,30)
    for dates in ([first],[first,date(2024,6,28),last]):
        with pytest.raises(ValueError):
            r.sheet_parse(sheet(dates),STRINGS,first,last,20)


def test_header_identity_and_tenor_axis():
    d=date(2024,5,31)
    with pytest.raises(ValueError):
        r.sheet_parse(sheet([d]),["UK nominal forward curve","Maturity","years:"],d,d,20)
    with pytest.raises(ValueError):
        r.sheet_parse(sheet([d],alter=lambda x:x.replace('<c r="E4"><v>2</v>','<c r="E4"><v>2.1</v>')),STRINGS,d,d,20)


def test_formula_and_duplicate_cell():
    d=date(2024,5,31)
    for alter in (lambda x:x.replace("<v>2.5</v>","<f>1+1</f><v>2.5</v>"),
                  lambda x:x.replace('<c r="E5"><v>2.5</v></c>','<c r="E5"><v>2.5</v></c><c r="E5"><v>3</v></c>')):
        with pytest.raises(ValueError):
            r.sheet_parse(sheet([d],alter=alter),STRINGS,d,d,20)


@pytest.mark.parametrize("v",["NaN","Infinity","101","1e99999"])
def test_bad_numeric(v):
    with pytest.raises(ValueError):
        r.number(v)


def test_zero_and_negative_quote_are_valid():
    assert r.number("0")==0 and r.number("-0.25")==Decimal("-0.25")


def test_reject_xml_entities():
    with pytest.raises(ValueError):
        r.xml(b'<!DOCTYPE x [<!ENTITY a "bad">]><x>&a;</x>')


@pytest.mark.parametrize("name",["../a.xml","/a.xml","a\\b.xml","xl/externalLinks/a.xml","xl/vbaProject.bin"])
def test_unsafe_zip(name):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        z.writestr(name,b"x")
    raw=b.getvalue()
    if "\\" in name:
        raw=raw.replace(name.replace("\\","/").encode(),name.encode())
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        with pytest.raises(ValueError):
            r.validate_zip(z,100,100,2)


def test_latest_month_row_no_fallback():
    d1=date(2024,6,27)
    d2=date(2024,6,28)
    key=date(2024,6,30)
    uk={key:{"native_date":d2,4:Decimal("2"),20:Decimal("3")}}
    us=r.month_last({d1:{"2 Yr":Decimal("2"),"10 Yr":Decimal("3")},d2:{"2 Yr":None,"10 Yr":Decimal("3")}})
    fx=r.month_last({d2:ReferenceRow(d2,{"USD":Fraction(1),"GBP":Fraction(1)})})
    result=r.window(uk,us,fx,key,key)
    assert result["UK_US_common_months"]==0 and result["joint_UK_US_ECB_months"]==0


def test_native_same_date_is_not_calendar_end():
    native=date(2024,6,28)
    key=date(2024,6,30)
    uk={key:{"native_date":native,4:Decimal("2"),20:Decimal("3")}}
    us=r.month_last({native:{"2 Yr":Decimal("2"),"10 Yr":Decimal("3")}})
    fx=r.month_last({native:ReferenceRow(native,{"USD":Fraction(1),"GBP":Fraction(1)})})
    result=r.window(uk,us,fx,key,key)
    assert result["joint_UK_US_ECB_months"]==1
    assert result["US_native_date_equals_UK_native_label"]==1 and result["US_native_date_equals_UK_calendar_label"]==0
    assert result["actual_capture_only_historical_support"]==0

def test_utf16_rejected_before_entity_parse():
    with pytest.raises(ValueError):
        r.xml('<!DOCTYPE x [<!ENTITY a "bad">]><x>&a;</x>'.encode("utf-16"))
