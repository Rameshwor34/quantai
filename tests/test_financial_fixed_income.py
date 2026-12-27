"""Independent hand checks for explicit model-only bond cashflows and curve."""
from __future__ import annotations

import copy
import json
from datetime import date

import pytest

from quantai.research.fixed_income import (
    FixedCouponBond,
    bootstrap_par_curve,
    holding_period,
    price_bond,
    rate_risk,
)
from scripts.audit_fixed_income_scenario import audit, main


def curve(start="2025-01-31",rate=400):
    grids={
        "2025-01-31":["2025-07-31","2026-01-31","2026-07-31","2027-01-31"],
        "2025-04-30":["2025-10-31","2026-04-30","2026-10-31","2027-04-30"],
        "2025-10-31":["2026-04-30","2026-10-31","2027-04-30","2027-10-31"],
        "2027-01-31":["2027-07-31","2028-01-31","2028-07-31","2029-01-31"]}
    return {"as_of":start,"currency":"USD","frequency":2,"par_grid":[{"date":d,"annual_par_bp":rate} for d in grids[start]]}


BOND={"currency":"USD","face":100.,"frequency":2,"annual_coupon_bp":400.,
      "coupon_boundaries":["2025-01-31","2025-07-31","2026-01-31","2026-07-31","2027-01-31"]}


def fixture():
    return {"schema":"quantai-fixed-income-scenario-v1","data_scope":"stipulated_model_scenario",
            "opening_curve":curve(),"bond":BOND,"holding_end":"2025-10-31","closing_curve":curve("2025-10-31",500),
            "annual_effective_reinvestment_bp":300,"risk_bump_bp":1,"parallel_scenario_bp":[-100,100],"reinvestment_sensitivity_bp":[0,300,600]}


def test_flat_par_grid_bootstrap_and_par_bond():
    c=bootstrap_par_curve(**curve())
    assert c.factors==pytest.approx([1.02**-i for i in range(1,5)])
    b=FixedCouponBond.parse(BOND)
    out=price_bond(b,c)
    assert out["dirty"]==pytest.approx(100) and out["clean"]==pytest.approx(100)
    assert out["accrued"]==0 and out["clean_dirty_residual"]==0
    n=bootstrap_par_curve(**curve(rate=-100))
    assert n.factors[-1]>1


def test_actual_days_clean_dirty_and_coupon_boundary():
    b=FixedCouponBond.parse(BOND)
    c=bootstrap_par_curve(**curve("2025-04-30"))
    p=price_bond(b,c)
    frac=(date(2025,4,30)-date(2025,1,31)).days/(date(2025,7,31)-date(2025,1,31)).days
    assert p["accrued"]==pytest.approx(2*frac)
    assert p["dirty"]==pytest.approx(p["clean"]+p["accrued"])
    assert b.accrued(date(2025,7,31))==0


def test_frozen_curve_roll_cashflow_and_separate_rate_move():
    b=FixedCouponBond.parse(BOND)
    op=bootstrap_par_curve(**curve())
    cl=bootstrap_par_curve(**curve("2025-10-31",500))
    r=holding_period(b,op,end="2025-10-31",annual_effective_reinvestment_bp=300,closing=cl)
    assert r["coupon_cash"]==pytest.approx(2.) and r["principal_cash"]==0
    assert r["stipulated_reinvestment_interest"]==pytest.approx(2*(1.03**(92/365)-1))
    assert r["rate_move_pnl"]<0 and r["frozen_identity_residual"]==pytest.approx(0,abs=1e-10)
    assert r["closing_identity_residual"]==pytest.approx(0,abs=1e-10)
    assert r["closing_curve_model_pnl"]==pytest.approx(r["frozen_curve_model_pnl"]+r["rate_move_pnl"])
    no_close=holding_period(b,op,end="2025-10-31",annual_effective_reinvestment_bp=0)
    assert no_close["closing_curve_model_return"] is None and no_close["realized_return_verified"] is False


def test_maturity_principal_counted_once():
    b=FixedCouponBond.parse(BOND)
    op=bootstrap_par_curve(**curve())
    r=holding_period(b,op,end="2027-01-31",annual_effective_reinvestment_bp=0)
    assert r["principal_cash"]==100 and r["coupon_cash"]==8
    assert r["closing_frozen_curve_dirty"]==0
    assert r["frozen_curve_model_return"]==pytest.approx(.08)
    assert r["frozen_identity_residual"]==pytest.approx(0,abs=1e-10)


def test_duration_convexity_and_key_rate_sum():
    c=bootstrap_par_curve(**curve())
    b=FixedCouponBond.parse(BOND)
    r=rate_risk(b,c,scenario_bp=[-100,100])
    assert r["parallel_dv01"]>0
    assert r["parallel_stress_decomposition"][0]["exact_model_price_change"]>0
    assert r["parallel_stress_decomposition"][1]["exact_model_price_change"]<0
    for row in r["parallel_stress_decomposition"]:
        assert row["exact_model_price_change"]==pytest.approx(row["duration_component"]+row["convexity_component"]+row["higher_order_residual"])
    assert r["duration_continuous_zero_shift"]==pytest.approx(r["finite_difference_duration"],rel=1e-7)
    assert r["convexity_continuous_zero_shift"]==pytest.approx(r["finite_difference_convexity"],rel=1e-7)
    assert r["sum_key_dv01_minus_parallel"]==pytest.approx(0,abs=1e-8)
    assert len(r["key_rate_dv01"])==4


def test_missing_par_grid_stub_currency_and_curve_extrapolation_block():
    p=curve()
    del p["par_grid"][1]
    with pytest.raises(ValueError,match="complete regular"):
        bootstrap_par_curve(**p)
    p=curve()
    p["par_grid"][1]["annual_par_bp"]=10000000
    with pytest.raises(ValueError,match="invalid nonpositive"):
        bootstrap_par_curve(**p)
    d=copy.deepcopy(BOND)
    del d["coupon_boundaries"][2]
    with pytest.raises(ValueError,match="complete regular"):
        FixedCouponBond.parse(d)
    d=copy.deepcopy(BOND)
    d["coupon_boundaries"].append("2027-07-31")
    with pytest.raises(ValueError,match="outside curve support"):
        price_bond(FixedCouponBond.parse(d),bootstrap_par_curve(**curve()))
    d=copy.deepcopy(BOND)
    d["currency"]="EUR"
    with pytest.raises(ValueError,match="currency"):
        price_bond(FixedCouponBond.parse(d),bootstrap_par_curve(**curve()))


def test_cli_scope_and_identity(tmp_path,capsys):
    p=fixture()
    path=tmp_path/"synthetic.json"
    path.write_text(json.dumps(p))
    assert main(["--input",str(path)])==0
    out=json.loads(capsys.readouterr().out)
    assert out==audit(p)
    assert out["holding_period_model"]["realized_return_verified"] is False
    sr=out["reinvestment_sensitivity"]
    assert sr[0]["coupon_and_principal_reinvestment_interest"]==0
    assert sr[2]["frozen_curve_model_return"]>sr[1]["frozen_curve_model_return"]>sr[0]["frozen_curve_model_return"]
    p["data_scope"]="actual_treasury"
    with pytest.raises(ValueError,match="model-only"):
        audit(p)


def test_native_short_grid_support_does_not_bridge_missing_tenor():
    from datetime import UTC, datetime
    from decimal import Decimal

    from quantai.data.treasury_macro import Archive
    from quantai.research.fixed_income import short_treasury_par_grid_support

    cols=("6 Mo","1 Yr","2 Yr")
    d=Archive("nominal",cols,{date(2025,1,2):{"6 Mo":Decimal("4.05"),"1 Yr":Decimal("4.2"),"2 Yr":Decimal("4.3")},
                             date(2025,1,3):{"6 Mo":None,"1 Yr":Decimal("4.2"),"2 Yr":Decimal("4.3")}},
              datetime(2026,1,1,tzinfo=UTC))
    r=short_treasury_par_grid_support(d)
    assert r["conditional_one_year_grid_supported"]==1 and r["missing_required_quotes"]==1
    assert r["two_year_no_interpolation_supported"] is False
    assert r["max_conditional_par_repricing_residual"]<1e-12
