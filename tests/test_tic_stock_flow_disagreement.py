"""Generated exact stock-flow sign cross-tabs, block and subgroup contracts."""
from fractions import Fraction

import pytest

from quantai.research import tic_stock_flow_disagreement as m


@pytest.mark.parametrize(("v","s"),[(-7,"negative"),(0,"zero"),(9,"positive")])
def test_signs(v,s):
    assert m.sign(v)==s


@pytest.mark.parametrize(("month","quarter"),[("2024-01","2024Q1"),("2024-03","2024Q1"),("2024-04","2024Q2"),
    ("2024-09","2024Q3"),("2024-12","2024Q4")])
def test_quarter(month,quarter):
    assert m.quarter(month)==quarter


def test_invalid_quarter():
    with pytest.raises(ValueError):
        m.quarter("2026-11")


def test_exact_observation():
    p={"2024-01":(100,None,None,None,None,None,None),"2024-02":(110,-2,None,None,5,None,None)}
    assert m.observation(p,"2024-02","2024-01")== (10,-2,5,7)
    assert m.observation(p,"2024-02","2024-02") is None


@pytest.mark.parametrize("row",[(None,1,80,1,1,20,0),(100,None,80,1,1,20,0),(100,1,80,1,None,20,0)])
def test_missing_not_imputed(row):
    p={"2024-01":(100,None,None,None,None,None,None),"2024-02":row}
    assert m.observation(p,"2024-02","2024-01") is None


def test_direction_matrix_and_paired_change():
    data=[(10,-2,5,7),(-10,-2,5,-13),(0,0,0,0),(1,0,0,1)]
    a=m.direction(data)
    assert a["n"]==4
    assert a["net_sign_agree"]==2 and a["net_plus_valuation_sign_agree"]==2
    assert a["valuation_representation_improves_agreement"]==1
    assert a["valuation_representation_worsens_agreement"]==1
    assert a["paired_agreement_difference"]==[0,1]
    assert a["delta_vs_net_sign_matrix"]["positive|negative"]==1
    assert a["delta_vs_net_plus_valuation_sign_matrix"]["negative|positive"]==1
    assert sum(a["delta_vs_net_sign_matrix"].values())==4
    assert sum(a["delta_vs_net_plus_valuation_sign_matrix"].values())==4


def test_robust_common_rounding_excludes_ties():
    a=m.direction([(2,1,1,0),(1,1,2,-2),(2,0,2,0),(5,2,-1,4)])
    assert a["illustrative_half_display_tick_robust_common_support"]==1
    assert a["robust_common_net_agree"]==a["robust_common_net_plus_valuation_agree"]==1


def test_invalid_decomposition():
    with pytest.raises(ValueError):
        m.direction([(1,2,3,4)])


def test_empty_no_fraction():
    a=m.direction([])
    assert a["n"]==0 and a["net_sign_agreement_fraction"] is None
    assert a["paired_agreement_difference"] is None


def test_calendar_block_not_pointwise():
    items={f"2024-{i:02}":(1,-1,3,-1) for i in range(1,10)}
    a=m.leave_quarter_out(items)
    assert a["supported_leave_one_quarter_out"]==3
    assert all(x["remaining_n"]==6 for x in a["blocks"])
    assert a["paired_difference_min"]==a["paired_difference_max"]==[1,1]


def test_sparse_quarters_withhold_range():
    a=m.leave_quarter_out({"2024-01":(1,1,0,0),"2024-02":(1,1,0,0)})
    assert a["paired_difference_min"] is None
    assert a["supported_leave_one_quarter_out"]==0


def test_window_boundary_no_prior():
    p={"2023-01":(100,0,80,0,0,20,0),"2023-02":(90,-5,70,-5,-10,20,0),
        "2023-03":(100,2,80,2,3,20,0)}
    a=m.window(p,*m.WINDOWS[0])
    assert a["eligible_adjacent"]==1
    assert a["ineligible_nonboundary"]==21


def test_window_free_selection_rejected():
    with pytest.raises(ValueError):
        m.window({},"2023-03","2024-12")


def test_exact_subgroup_bridge():
    months=[d for d in m.tic.axis() if "2023-02"<=d<="2024-12"]
    # Subgroup other residual signs oppose even though grand native identity holds.
    p1={d:(40+i*2,1,30+i*2,1,0,10,0) for i,d in enumerate(months)}
    p2={d:(60+i,3,40+i,3,0,20,0) for i,d in enumerate(months)}
    p0={d:tuple(a+b for a,b in zip(p1[d],p2[d],strict=True)) for d in months}
    a=m.subgroup_bridge({"99996":("",p0),"99990":("",p1),"99991":("",p2)},*m.WINDOWS[0])
    assert all(v["exact_zero"]==23 for v in a["grand_minus_official_nonofficial_native"].values())
    assert all(v["exact_zero"]==22 for v in a["grand_minus_official_nonofficial_adjacent"].values())
    assert a["other_residual_opposing_subgroup_signs"]=={"complete":22,"count":22}


def test_exact_rational_fraction():
    assert Fraction(*m.rat(-2,6))==Fraction(-1,3)
    assert m.rat(0,0) is None
