import hashlib
import json
from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from quantai.mine.economic import EconomicScenario, TariffChange, daily_ledger
from quantai.mine.liquidity_runway import (
    conditional_binomial,
    paired_requirement_comparison,
    required_opening_cash,
    reserve_witness,
    run_liquidity_runway_study,
    runway_summary,
)


def fixture():
    start=date(2027,1,1)
    policy=EconomicScenario(rig="s21_pro",tariff=(TariffChange(start,0.),),
                            fixed_usd_day=2.,capex_usd=10.,opening_cash_usd=13.)
    reward=np.array([[1/234,0.],[0.,0.]])
    return start,policy,reward


def test_analytic_required_cash_and_equal_boundary_no_breach():
    start,p,reward=fixture()
    ledger=daily_ledger(start,reward,p)
    assert required_opening_cash(ledger).tolist()==pytest.approx([13.,14.])
    assert ledger.first_liquidity_shortfall[0] is None
    assert ledger.first_liquidity_shortfall[1]==ledger.days[1]
    more=daily_ledger(start,reward,replace(p,opening_cash_usd=14.))
    assert more.first_liquidity_shortfall==(None,None)
    assert reserve_witness(ledger,more)["passes"]


def test_day_open_costs_count_before_same_day_reward():
    start,p,_=fixture()
    reward=np.array([[100/234],[0.]])
    ledger=daily_ledger(start,reward,replace(p,opening_cash_usd=11.))
    assert required_opening_cash(ledger)[0]==pytest.approx(12.)
    assert ledger.first_liquidity_shortfall[0]==start
    assert ledger.closing_balance[0,0]>0
    assert ledger.first_payback_day[0]==start


def test_runway_censoring_and_deficit_severity():
    start,p,reward=fixture()
    ledger=daily_ledger(start,reward,p)
    s=runway_summary(ledger,days=(1,2))
    assert s["first_shortfall_count"]==1
    assert s["right_censored_count"]==1
    assert s["first_shortfall_day_given_event"]["mean"]==2.
    assert [r["no_first_shortfall"]["count"] for r in s["no_first_shortfall_curve"]]==[2,1]
    assert s["maximum_opening_deficit_usd"]["max"]==pytest.approx(1.)
    assert s["days_in_opening_deficit"]["mean"]==.5
    with pytest.raises(ValueError):
        runway_summary(ledger,days=(2,1))


def test_exact_conditional_interval_endpoints_and_paired_requirement():
    zero=conditional_binomial(0,20)
    full=conditional_binomial(20,20)
    assert zero["conditional_exact_interval"]==pytest.approx([0.,1-.025**(1/20)])
    assert full["conditional_exact_interval"]==pytest.approx([.025**(1/20),1.])
    paired=paired_requirement_comparison(np.array([12.,14.]),np.array([13.,13.]),opening_cash_grid=[12.,13.])
    assert paired["cash_requirement_delta_usd"]["mean"]==0
    assert paired["fixed_cash_breach_indicator_deltas"][0]["variant_minus_reference"]["mean"]==.5
    assert paired["fixed_cash_breach_indicator_deltas"][1]["variant_minus_reference"]["mean"]==-.5


def test_only_cash_can_change_in_reserve_witness():
    start,p,reward=fixture()
    a=daily_ledger(start,reward,p)
    b=daily_ledger(start,reward,replace(p,fixed_usd_day=3.))
    with pytest.raises(ValueError,match="only opening cash"):
        reserve_witness(a,b)
    corrupted=replace(a,discounted_npv=a.discounted_npv+1.)
    assert not reserve_witness(a,corrupted)["passes"]


def test_actual_fixed_grid_reconciles_and_repeatable_receipt():
    a=run_liquidity_runway_study()
    assert a==run_liquidity_runway_study()
    assert len(a["rows"])==6
    assert len(a["paired_comparisons"])==7
    for row in a["rows"]:
        assert row["monotonic_breach_and_runway_paths"]
        assert len(row["reserve_scenarios"])==6
        counts=[r["runway"]["first_shortfall_count"] for r in row["reserve_scenarios"]]
        assert counts==sorted(counts,reverse=True)
        for r in row["reserve_scenarios"]:
            assert r["runway"]["first_shortfall_count"]+r["runway"]["right_censored_count"]==256
            assert r["reserve_witness"]["passes"]
            assert r["independent_ledger_reconciliation"]["passes"]
    report={k:v for k,v in a.items() if k!="receipt_sha256"}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==a["receipt_sha256"]
