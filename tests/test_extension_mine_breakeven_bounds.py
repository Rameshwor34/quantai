import copy
import importlib.util
import json
from pathlib import Path

import pytest

from quantai.mine.breakeven_identification import (
    CONSTANT,
    break_even_box,
    compare_correlated_scenarios,
    daily_box,
    daily_point,
    market_reward_bounds,
    paired_rig_box,
    synthetic_inputs,
    synthetic_witness,
)
from quantai.mine.simulator import revenue_per_ths_day

spec=importlib.util.spec_from_file_location("breakeven_cli",Path(__file__).resolve().parents[1]/"scripts"/"audit_mine_breakeven_bounds.py")
cli=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def market():
    return {"price":.1,"difficulty":CONSTANT,"subsidy":1.,"fee_share":0.,"pool_fee":0.}


def hardware():
    return {"hashrate_ths":100.,"efficiency_j_th":20.,"uptime":1.,
            "auxiliary_active_fraction":0.,"standby_fraction":0.,"fixed_cost_usd_day":2.}


def box(obj):
    return {k:[v,v] for k,v in obj.items()}


def test_hand_daily_energy_reward_and_signed_tariff():
    m,h=market(),hardware()
    r=daily_point(m,h,tariff=.2)
    assert r["reward_usd_ths_day"]==pytest.approx(.1)
    assert r["reward_usd_ths_day"]==pytest.approx(revenue_per_ths_day(**m))
    assert r["energy_kwh_day"]==pytest.approx(48.)
    assert r["revenue_usd_day"]==pytest.approx(10.)
    assert r["margin_usd_day"]==pytest.approx(-1.6)
    assert r["signed_break_even_tariff_usd_kwh"]==pytest.approx(1/6)
    assert break_even_box(box(m),box(h))["signed_break_even_tariff_usd_kwh_bounds"]==pytest.approx([1/6,1/6])


def test_market_monotone_endpoints_and_negative_threshold_sign():
    m=box(market())
    m["price"]=[.1,.2]
    m["pool_fee"]=[0.,.5]
    assert market_reward_bounds(m)==pytest.approx([.05,.2])
    h=hardware()
    h["fixed_cost_usd_day"]=30.
    r=break_even_box(m,box(h))
    assert r["signed_break_even_tariff_usd_kwh_bounds"]==pytest.approx([-25/48,-10/48])
    assert r["nonnegative_break_even_status"]=="none"


def test_zero_energy_and_mixed_zero_box():
    h=hardware()|{"uptime":0.,"standby_fraction":0.}
    r=daily_point(market(),h,tariff=.2)
    assert r["energy_kwh_day"]==0 and r["signed_break_even_tariff_usd_kwh"] is None
    assert r["break_even_status"]=="tariff_independent_negative"
    hbox=box(h)
    hbox["uptime"]=[0.,1.]
    with pytest.raises(ValueError,match="strictly positive energy"):
        break_even_box(box(market()),hbox)
    assert daily_box(box(market()),hbox,tariff=.2)["daily_bounds"]["energy_kwh_day"][0]==0.


def test_cartesian_conservative_relative_to_joint_scenarios():
    m=market()
    h=hardware()
    r=compare_correlated_scenarios([{"market":m,"hardware":h|{"efficiency_j_th":15.}},
                                    {"market":m|{"price":.2},"hardware":h}],tariff=.2)
    assert r["finite_margin_bounds"]==pytest.approx([.8,8.4])
    assert r["box_margin_bounds"]==pytest.approx([-1.6,10.8])
    assert r["additional_cartesian_margin_width"]==pytest.approx(4.8)
    assert r["finite_margin_sign"]=="all_strictly_positive" and r["box_margin_sign"]=="mixed_sign"


def test_paired_contrast_and_equal_energy_case():
    m=box(market())
    common={"uptime":[1.,1.],"auxiliary_active_fraction":[0.,0.],"standby_fraction":[0.,0.],"tariff":[.1,.3]}
    a={"hashrate_ths":100.,"efficiency_j_th":20.,"fixed_cost_usd_day":2.}
    b={"hashrate_ths":120.,"efficiency_j_th":15.,"fixed_cost_usd_day":3.}
    r=paired_rig_box(m,common,a,b)
    assert r["paired_b_minus_a_margin_bounds"]==pytest.approx([1.48,2.44])
    assert r["energy_difference_b_minus_a_bounds"]==pytest.approx([-4.8,-4.8])
    assert r["signed_crossover_tariff_bounds"]==pytest.approx([-1/4.8,-1/4.8])
    lo,hi=r["naive_independent_margin_difference_interval"]
    assert lo<1.48<2.44<hi
    same=paired_rig_box(m,common,a,a|{"fixed_cost_usd_day":3.})
    assert same["crossover_status"]=="equal_energy_tariff_independent"
    assert same["paired_b_minus_a_margin_bounds"]==[-1.,-1.]


def test_exhaustive_interior_grid_witness_and_validation():
    r=synthetic_witness()
    assert r["violations"]==0 and r["interior_grid_quantity_checks"]==13122
    m,h=synthetic_inputs()
    bad=copy.deepcopy(h)
    bad["uptime"]=[.8,.2]
    with pytest.raises(ValueError,match="reversed"):
        daily_box(m,bad,tariff=.2)
    bad=copy.deepcopy(m)
    bad["price"]=[True,1.]
    with pytest.raises(ValueError,match="real number"):
        market_reward_bounds(bad)
    with pytest.raises(ValueError):
        daily_box(m,h,tariff=float("nan"))


def test_strict_cli_schema(tmp_path):
    p=tmp_path/"scenario.json"
    m,h=synthetic_inputs()
    p.write_text(json.dumps({"market_box":m,"hardware_box":h,"tariff":.2,"joint_scenarios":None,"paired":None}))
    x,digest=cli.read_input(p)
    assert len(digest)==64 and daily_box(x["market_box"],x["hardware_box"],tariff=x["tariff"])["evaluated_vertices"]>0
    p.write_text('{"tariff":0.2,"tariff":0.3}')
    with pytest.raises(ValueError,match="duplicate"):
        cli.read_input(p)
