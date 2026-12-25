import hashlib
import json
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from quantai.mine.economic import EconomicScenario, Maintenance, TariffChange, daily_ledger
from quantai.mine.economic_risk import (
    MINE_RISK_PROTOCOL,
    common_innovations,
    conditional_economic_risk,
    economic_policy,
    paired_economic_risk,
    reconcile_economic_ledger,
    reward_regime,
    run_mine_risk_study,
)


def test_common_paths_stress_step_ratio_and_repeatability():
    a,b=common_innovations(days=90,paths=16,seed=42)
    x,y=common_innovations(days=90,paths=16,seed=42)
    np.testing.assert_array_equal(a,x)
    np.testing.assert_array_equal(b,y)
    base,shock,joint=MINE_RISK_PROTOCOL["regimes"]
    r=reward_regime(a,b,regime=base)
    s=reward_regime(a,b,regime=shock)
    t=reward_regime(a,b,regime=joint)
    np.testing.assert_allclose(r[:30],s[:30])
    np.testing.assert_allclose(r[:30],t[:30])
    np.testing.assert_allclose(s[30:]/r[30:],.65/1.4)
    np.testing.assert_allclose(t[30:]/r[30:],.75/1.25*.5)
    np.testing.assert_allclose(r[0],.12)
    with pytest.raises(ValueError):
        common_innovations(days=0,paths=16,seed=42)


def test_calendar_physics_discount_and_cash_oracle():
    start=date(2027,1,1)
    policy=EconomicScenario(rig="s21_pro",uptime=.5,auxiliary_active_fraction=.1,standby_fraction=.2,
                            fixed_usd_day=1.,tariff=(TariffChange(start,.1),TariffChange(start+timedelta(days=1),.2)),
                            maintenance=(Maintenance(start+timedelta(days=1),1.,5.),),
                            capex_usd=10.,opening_cash_usd=20.,annual_discount_rate=.1)
    reward=np.full((2,2),.1)
    ledger=daily_ledger(start,reward,policy)
    expected_energy_0=234*15*.024*(.5*1.1+.5*.2)
    expected_energy_1=234*15*.024*.2
    assert ledger.energy_kwh.tolist()==pytest.approx([expected_energy_0,expected_energy_1])
    rev=11.7
    cost0=expected_energy_0*.1+1
    cost1=expected_energy_1*.2+6
    npv=-10+rev/(1.1**(1/365))-cost0-cost1/(1.1**(1/365))
    assert ledger.discounted_npv.tolist()==pytest.approx([npv,npv])
    assert reconcile_economic_ledger(ledger,reward)["passes"]
    assert not reconcile_economic_ledger(replace(ledger,energy_kwh=ledger.energy_kwh+1),reward)["passes"]


def test_signed_loss_tail_and_right_censored_payback():
    start=date(2027,1,1)
    s=EconomicScenario(rig="s21_pro",tariff=(TariffChange(start,0.),),capex_usd=100.,opening_cash_usd=100.)
    reward=np.array([[1.,0.],[0.,0.]])
    ledger=daily_ledger(start,reward,s)
    r=conditional_economic_risk(ledger,alpha=.5)
    assert r["negative_npv_fraction"]==.5
    assert r["signed_npv_loss_tail"]["signed_loss_es_usd"]==pytest.approx(100.)
    assert r["payback"]["recovered_count"]==1
    assert r["payback"]["right_censored_count"]==1
    assert r["payback"]["first_day_given_recovered"]["median"]==1
    assert r["shortfall"]["ever_fraction"]==0.
    zero=daily_ledger(start,reward,replace(s,capex_usd=0.))
    assert conditional_economic_risk(zero)["payback"]["defined"] is False


def test_reserve_does_not_change_profit_and_tariff_stress_dated():
    s=date.fromisoformat(MINE_RISK_PROTOCOL["start"])
    regime=MINE_RISK_PROTOCOL["regimes"][2]
    a=economic_policy(s,"reference_operation",regime)
    b=economic_policy(s,"higher_reserve",regime)
    assert a.tariff[0].usd_kwh==.065
    assert a.tariff[1].effective==s+timedelta(days=30)
    assert a.tariff[1].usd_kwh==pytest.approx(.1125)
    reward=np.full((90,8),.04)
    old=daily_ledger(s,reward,a)
    new=daily_ledger(s,reward,b)
    np.testing.assert_array_equal(old.discounted_npv,new.discounted_npv)
    r=paired_economic_risk(old,new)
    assert r["npv_delta_usd"]["mean"]==0.
    assert r["shortfall_indicator_delta"]["mean"]<=0.
    assert np.allclose(new.closing_balance-old.closing_balance,350.)


def test_all_fixed_cases_reconcile_and_strict_receipt_repeatable():
    a=run_mine_risk_study()
    b=run_mine_risk_study()
    assert a==b
    assert len(a["rows"])==9
    assert len(a["paired_comparisons"])==12
    for row in a["rows"]:
        assert row["reconciliation"]["passes"]
        assert row["risk"]["n_paths"]==256
        pay=row["risk"]["payback"]
        assert pay["recovered_count"]+pay["right_censored_count"]==256
    report={k:v for k,v in a.items() if k!="receipt_sha256"}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==a["receipt_sha256"]
