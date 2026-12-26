import json
from datetime import date
from decimal import Decimal
from fractions import Fraction

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research import singapore_monetary_survey as r

A,B,C=date(2025,1,31),date(2025,2,28),date(2025,3,31)


def synthetic():
    labels=[r.field(d)for d in reversed(r.axis())]
    start="/api/action/datastore_search?resource_id="+r.RESOURCE
    fields=[{"type":"text","id":"DataSeries"},*({"type":"numeric","id":k}for k in labels),{"type":"int4","id":"_id"}]
    rows=[{"_id":i,"DataSeries":n,**{k:"1.0"for k in labels}} for i,n in enumerate(r.SERIES,1)]
    return {"success":True,"result":{"resource_id":r.RESOURCE,"fields":fields,"records":rows,
                                      "_links":{"start":start,"next":start+"&offset=100"},"total":11}}


def enc(x):
    return json.dumps(x).encode()


@pytest.mark.parametrize("token,want",[("1",10),("1.2",12),("-1.2",-12),("0",0)])
def test_stock_exact_units(token,want):
    assert r.stock(token)==want


@pytest.mark.parametrize("token",[1,True,"NA","1.23","1e3",None," 1","01"])
def test_stock_rejects_invalid(token):
    with pytest.raises(ValueError):
        r.stock(token)


def test_exact_all_64_months_and_11_rows():
    panel=r.parse(enc(synthetic()))
    assert len(panel)==64 and set(panel)==set(r.axis())
    assert len(panel[r.START])==11 and all(v==10 for v in panel[r.END])


def test_duplicate_series_and_missing_record():
    d=synthetic()
    d["result"]["records"][-1]=d["result"]["records"][0]
    with pytest.raises(ValueError):
        r.parse(enc(d))
    d=synthetic()
    d["result"]["records"].pop()
    with pytest.raises(ValueError):
        r.parse(enc(d))


def test_mutated_field_month_and_resource_rejected():
    d=synthetic()
    d["result"]["fields"][1]["id"]="2026Nov"
    with pytest.raises(ValueError):
        r.parse(enc(d))
    d=synthetic()
    d["result"]["resource_id"]="bad"
    with pytest.raises(ValueError):
        r.parse(enc(d))


def test_duplicate_json_nonfinite():
    with pytest.raises(ValueError):
        r.decode(b'{"success":true,"success":false}')
    with pytest.raises(ValueError):
        r.decode(b'{"x":NaN}')


def test_accounting_identity_and_tolerance():
    balanced=(30,70,100,80,30,50,10,40,10,30,-10)
    assert set(r.residuals(balanced).values())=={0}
    adjusted=list(balanced)
    adjusted[4]+=1
    info=r.reconcile({A:tuple(adjusted)})
    assert info["out_of_rounding_bound_months"]==0
    assert info["residual_histogram_ticks"]["credit_minus_government_and_private"]=={"-1":1}
    adjusted[4]+=1
    assert r.reconcile({A:tuple(adjusted)})["out_of_rounding_bound_months"]==1


def test_bad_residual_arity():
    with pytest.raises(ValueError):
        r.residuals((1,2,3))


def test_same_month_no_fallback_and_stock_delta():
    p={A:(0,0,100,80,30,50,0,40,0,40,-20),B:(0,0,110,90,30,60,0,40,0,40,-20)}
    q={A:{"2 Yr":Decimal("2"),"10 Yr":Decimal("3")},
       date(2025,2,27):{"2 Yr":Decimal("2"),"10 Yr":Decimal("3")},
       B:{"2 Yr":None,"10 Yr":Decimal("3")}}
    fx={A:ReferenceRow(A,{"USD":Fraction(1),"SGD":Fraction(1)}),
        B:ReferenceRow(B,{"USD":Fraction(1),"SGD":Fraction(1)})}
    w=r.window(p,r.month_last(q),r.month_last(fx),A,B)
    assert w["stock_months"]==2 and w["joint_complete"]==1
    assert w["joint_previous_stock_month_present"]==0
    q[B]["2 Yr"]=Decimal("2")
    w=r.window(p,r.month_last(q),r.month_last(fx),A,B)
    assert w["joint_complete"]==2 and w["joint_previous_stock_month_present"]==1
    assert w["M2_stock_change_ticks_joint"]["median_ticks"]==[10,1]
    assert w["actual_capture_only_historical_support"]==0


def test_observed_gap_no_delta():
    p={A:(0,)*11,C:(1,)*11}
    q={C:{"2 Yr":Decimal("2"),"10 Yr":Decimal("3")}}
    fx={C:ReferenceRow(C,{"USD":Fraction(1),"SGD":Fraction(1)})}
    w=r.window(p,r.month_last(q),r.month_last(fx),C,C)
    assert w["joint_complete"]==1 and w["joint_previous_stock_month_present"]==0
    assert w["M2_stock_change_ticks_joint"]["median_ticks"] is None


def test_fractional_median():
    assert r.summary([-1,0])["median_ticks"]==[-1,2]
