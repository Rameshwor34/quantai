import copy
import importlib.util
import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from quantai.mine.availability_alignment import (
    _extreme,
    _lp_extreme,
    affine_accounting,
    availability_bounds,
    exhaustive_synthetic_witness,
    shared_tariff_contrast,
    synthetic_scenario,
    validate_scenario,
)
from quantai.mine.economic import EconomicScenario, TariffChange, daily_ledger
from quantai.mine.rigs import get_rig

spec=importlib.util.spec_from_file_location("alignment_cli",Path(__file__).resolve().parents[1]/"scripts"/"audit_mine_availability_alignment.py")
cli=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def test_24h_affine_matches_daily_ledger():
    rig=get_rig("s21_pro")
    row={"name":"day","group":"g","duration_hours":24.,"hashrate_ths":rig["hashrate_ths"],
         "efficiency_j_th":rig["efficiency_j_th"],"reward_usd_ths_day":.1,"tariff_usd_kwh":.2,
         "auxiliary_active_fraction":.1,"standby_fraction":.25,"fixed_cost_usd":2.,"active_hours_range":[12.,12.]}
    start=date(2026,1,1)
    ledger=daily_ledger(start,np.array([[.1]]),EconomicScenario(rig="s21_pro",uptime=.5,
        auxiliary_active_fraction=.1,standby_fraction=.25,fixed_usd_day=2.,tariff=(TariffChange(start,.2),)))
    result=availability_bounds([row],{"g":[12.,12.]},12.)["quantity_bounds"]
    for name,actual in (("revenue_usd",ledger.revenue[0,0]),("energy_kwh",ledger.energy_kwh[0]),
                        ("electricity_cost_usd",ledger.electricity_cost[0]),("margin_usd",ledger.daily_net[0,0])):
        assert result[name]==pytest.approx([actual,actual])


def test_fractional_group_quota_greedy_matches_independent_lp():
    rows,_,_,_=synthetic_scenario()
    rows[0]["active_hours_range"]=[.25,.8]
    rows[4]["active_hours_range"]=[.1,.9]
    groups={"early":[.7,1.5],"late":[.8,2.2]}
    meta=validate_scenario(rows,groups,2.35)
    for _base,coef in affine_accounting(meta["intervals"]).values():
        for maximum in (False,True):
            assert _extreme(coef,meta,maximize=maximum)==pytest.approx(_lp_extreme(coef,meta,maximize=maximum))


def test_group_constraints_and_infeasible_total():
    rows,group,total,_=synthetic_scenario()
    with pytest.raises(ValueError,match="total active"):
        validate_scenario(rows,group,5.)
    bad=copy.deepcopy(rows)
    bad[0]["active_hours_range"]=[2.,2.]
    with pytest.raises(ValueError):
        validate_scenario(bad,group,total)
    with pytest.raises(ValueError,match="keys"):
        validate_scenario(rows,{"wrong":[1.,2.]},total)
    rows[0]["active_hours_range"]=[1.,1.]
    rows[1]["active_hours_range"]=[1.,1.]
    with pytest.raises(ValueError,match="quota incompatible"):
        validate_scenario(rows,{"early":[0.,1.],"late":[0.,3.]},3.)


def test_zero_total_activity_baseline_and_identical_tariffs():
    rows,_,_,_=synthetic_scenario()
    groups={"early":[0.,3.],"late":[0.,3.]}
    r=availability_bounds(rows,groups,0.)["quantity_bounds"]
    assert r["revenue_usd"]==[0.,0.]
    assert r["energy_kwh"]==[3.,3.]
    t=[r["tariff_usd_kwh"] for r in rows]
    c=shared_tariff_contrast(rows,groups,3.,t)
    assert c["shared_candidate_minus_reference_margin_bounds"]==[0.,0.]
    assert c["naive_independent_margin_difference_interval"][0]<0


def test_exhaustive_witness_and_equal_mean_alignment():
    r=exhaustive_synthetic_witness()
    assert r["feasible_binary_alignments"]==18
    assert r["analytic_lp_exhaustive_bound_checks"]==20
    assert r["violations"]==0
    c=r["shared_tariff_contrast"]
    assert c["reference_duration_weighted_mean_tariff"]==pytest.approx(c["candidate_duration_weighted_mean_tariff"])
    assert c["both_delta_signs_possible"]
    lo,hi=c["shared_candidate_minus_reference_margin_bounds"]
    a,b=c["naive_independent_margin_difference_interval"]
    assert a<=lo<0<hi<=b


def test_cli_strict_aggregate_input(tmp_path):
    p=tmp_path/"toy.json"
    rows,groups,total,tariffs=synthetic_scenario()
    p.write_text(json.dumps({"intervals":rows,"group_bounds":groups,"total_active_hours":total,"candidate_tariffs":tariffs}))
    data,digest=cli.read_input(p)
    assert len(digest)==64 and data["total_active_hours"]==3.
    p.write_text('{"intervals":[],"total_active_hours":0,"total_active_hours":1}')
    with pytest.raises(ValueError,match="duplicate"):
        cli.read_input(p)
