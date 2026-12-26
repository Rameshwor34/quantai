"""Exact hypothetical unit economics hand oracles and failure controls."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from quantai.research import pilot_unit_economics as calc

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/"scripts/fixtures/pilot_unit_economics_demo.json"
UNKNOWN=ROOT/"scripts/fixtures/pilot_unit_economics_unknown_rights_demo.json"


def case():
    return json.loads(FIXTURE.read_bytes())


def encode(p):
    return calc.canonical(p)+b"\n"


def test_independent_hand_oracle_current_and_expected():
    d=calc.calculate(FIXTURE.read_bytes())
    assert not any(d["authorization"].values())
    assert d["mode"]=="generated_hypothetical_example"
    cur=d["current_month"]
    assert cur["recurring_revenue_minor"]=="400000"
    assert cur["infrastructure_cash_minor"]=="55000"
    assert cur["known_rights_cash_subtotal_minor"]=="15500"
    assert cur["full_cash_cost_minor"]=="90500"
    assert cur["support_hours_exact"]=="17/4"
    assert cur["support_opportunity_cost_minor"]=="85000"
    assert cur["economic_total_cost_minor"]=="175500"
    assert cur["cash_surplus_minor"]=="309500" and cur["economic_surplus_minor"]=="224500"
    assert cur["cash_margin_fraction"]=="619/800" and cur["economic_margin_fraction"]=="449/800"
    assert cur["per_paid_cash_contribution_minor"]=="89000"
    assert cur["per_paid_economic_contribution_minor"]=="79000"
    assert cur["cash_break_even"]["minimum_integer_paid_accounts"]==1
    assert cur["economic_break_even"]["minimum_integer_paid_accounts"]==2
    assert d["next_month_expected_accounts"]=={
        "retained_paid_exact":"3","converted_trial_exact":"3/4","expected_total_paid_exact":"15/4"}
    nxt=d["next_month_expected"]
    assert nxt["recurring_revenue_minor"]=="375000"
    assert nxt["full_cash_cost_minor"]=="82250"
    assert nxt["support_hours_exact"]=="31/8"
    assert nxt["support_opportunity_cost_minor"]=="77500"
    assert nxt["cash_surplus_minor"]=="292750" and nxt["economic_surplus_minor"]=="215250"


def test_unknown_rights_no_margin_or_break_even():
    d=calc.calculate(UNKNOWN.read_bytes())
    assert d["unknown_rights_cost_fields"]==["fixed_monthly_minor"]
    for period in ("current_month","next_month_expected"):
        r=d[period]
        assert r["rights_cost_status"]=="unknown_withheld"
        assert r["known_cash_subtotal_minor"] is not None
        for key in ("full_cash_cost_minor","economic_total_cost_minor","cash_surplus_minor","economic_surplus_minor",
                    "cash_margin_fraction","economic_margin_fraction","per_paid_cash_contribution_minor",
                    "per_paid_economic_contribution_minor"):
            assert r[key] is None
        assert r["cash_break_even"]["status"]=="withheld_unknown_rights_cost"
        assert r["economic_break_even"]["minimum_integer_paid_accounts"] is None


def test_negative_and_zero_margin_different_from_undefined():
    p=case()
    p["monthly_fee_minor"]=11000
    r=calc.calculate(encode(p))["current_month"]
    assert r["cash_surplus_minor"]=="-46500"
    assert r["cash_margin_fraction"]=="-93/88"
    assert r["cash_break_even"]["status"]=="no_finite_threshold_nonpositive_contribution"
    p["monthly_fee_minor"]=0
    r=calc.calculate(encode(p))["current_month"]
    assert r["cash_margin_fraction"] is None and r["margin_status"]=="undefined_zero_revenue"
    # No trial/fixed burden and fee exactly equals direct cost.
    p["accounts"]["current_trial"]=0
    p["cash"]["fixed_monthly_minor"]=0
    p["rights"]["fixed_monthly_minor"]=0
    p["monthly_fee_minor"]=11000
    r=calc.calculate(encode(p))["current_month"]
    assert r["cash_surplus_minor"]=="0" and r["cash_margin_fraction"]=="0"
    assert r["cash_break_even"]=={"status":"zero_burden_nonpositive_contribution",
                                  "minimum_integer_paid_accounts":0,"positive_contribution":False}
    assert r["economic_surplus_minor"]=="-70000"


def test_ceiling_exact_not_round_to_nearest():
    p=case()
    p["cash"]["fixed_monthly_minor"]=100001
    p["rights"]["fixed_monthly_minor"]=0
    p["accounts"]["current_trial"]=0
    p["monthly_fee_minor"]=60001
    r=calc.calculate(encode(p))["current_month"]
    # 100001 / 49001 is greater than 2, must ceil to 3.
    assert r["cash_break_even"]["minimum_integer_paid_accounts"]==3


def test_known_zero_rights_cost_does_not_grant_rights():
    p=case()
    for key in ("fixed_monthly_minor","paid_per_account_minor","trial_per_account_minor"):
        p["rights"][key]=0
    d=calc.calculate(encode(p))
    assert d["current_month"]["rights_cost_status"]=="hypothetical_complete"
    assert d["current_month"]["known_rights_cash_subtotal_minor"]=="0"
    assert d["authorization"]["data_rights_granted"] is False


@pytest.mark.parametrize("mutate",[
    lambda p:p.update(schema="bad"),
    lambda p:p.update(mode="actual"),
    lambda p:p.update(customer_name="secret"),
    lambda p:p["currency"].update(code="BTC"),
    lambda p:p["currency"].update(minor_digits=0),
    lambda p:p["currency"].update(minor_digits=True),
    lambda p:p["currency"].update(fx_policy="convert"),
    lambda p:p["accounts"].update(existing_paid=True),
    lambda p:p["accounts"].update(existing_paid=-1),
    lambda p:p["accounts"].update(existing_paid=calc.MAX_ACCOUNTS+1),
    lambda p:p["accounts"].update(trial_conversion_bps=10001),
    lambda p:p["accounts"].update(paid_retention_bps=0.5),
    lambda p:p.update(monthly_fee_minor=1.25),
    lambda p:p.update(monthly_fee_minor=calc.MAX_MINOR+1),
    lambda p:p["cash"].update(fixed_monthly_minor=None),
    lambda p:p["cash"].update(paid_infrastructure_minor=-1),
    lambda p:p["support"].update(fixed_hours=-1),
    lambda p:p["support"].update(fixed_hours="1e2"),
    lambda p:p["support"].update(fixed_hours="1.12345"),
    lambda p:p["support"].update(fixed_hours="100001"),
    lambda p:p["support"].update(hourly_opportunity_cost_minor=True),
    lambda p:p["rights"].update(rights_clearance="approved"),
    lambda p:p["rights"].pop("fixed_monthly_minor"),
    lambda p:p["rights"].update(paid_per_account_minor=-1),
])
def test_invalid_scenario_refused(mutate):
    p=case()
    mutate(p)
    with pytest.raises(ValueError):
        calc.calculate(encode(p))


def test_zero_paid_accounts_no_division_by_zero():
    p=case()
    p["accounts"].update(existing_paid=0,current_trial=0,next_month_trial=0)
    d=calc.calculate(encode(p))
    r=d["current_month"]
    assert r["recurring_revenue_minor"]=="0"
    assert r["cash_surplus_minor"]=="-30000"
    assert r["cash_margin_fraction"] is None


def test_fractional_expected_no_rounding():
    p=case()
    p["accounts"].update(existing_paid=1,current_trial=1,paid_retention_bps=3333,trial_conversion_bps=3333)
    d=calc.calculate(encode(p))
    assert d["next_month_expected_accounts"]["expected_total_paid_exact"]=="3333/5000"
    assert d["next_month_expected"]["recurring_revenue_minor"]=="66660"


@pytest.fixture
def stored(tmp_path):
    p=tmp_path/"scenario.json"
    p.write_bytes(FIXTURE.read_bytes())
    return tmp_path,p,calc.paths._sha(p.read_bytes())


def test_exact_repeat_redaction_and_no_overwrite(stored):
    t,p,pin=stored
    a,b=t/"a",t/"b"
    first,second=calc.create(a,p,pin),calc.create(b,p,pin)
    assert first==second
    assert {x.name:x.read_bytes() for x in a.iterdir()}=={x.name:x.read_bytes() for x in b.iterdir()}
    assert calc.verify(a,first["receipt_sha256"],p,pin)==first
    html=(a/calc.HTML).read_bytes()
    assert pin.encode() not in html and b"scenario.json" not in html
    assert b"customer forecast" in html and b"<script" not in html
    with pytest.raises(FileExistsError):
        calc.create(a,p,pin)


@pytest.mark.parametrize("mutation",["extra","missing","html","json","resealed"])
def test_output_tamper(stored,mutation):
    t,p,pin=stored
    out=t/"out"
    proof=calc.create(out,p,pin)["receipt_sha256"]
    if mutation=="extra":
        (out/"other").write_bytes(b"x")
    elif mutation=="missing":
        (out/calc.HTML).unlink()
    elif mutation=="html":
        (out/calc.HTML).write_bytes(b"x")
    else:
        (out/calc.JSON).write_bytes(b"{}")
        if mutation=="resealed":
            proof=calc.paths._sha(b"{}")
    with pytest.raises((ValueError,OSError)):
        calc.verify(out,proof,p,pin)


def test_source_pin_tamper_no_output(stored):
    t,p,pin=stored
    p.write_bytes(b"{}")
    with pytest.raises(ValueError):
        calc.create(t/"out",p,pin)
    assert not(t/"out").exists()


def test_partial_write_no_completion(stored,monkeypatch):
    t,p,pin=stored
    original=calc.write_receipt
    def fail(path,blob):
        if path.name==calc.JSON:
            raise OSError("injected")
        original(path,blob)
    monkeypatch.setattr(calc,"write_receipt",fail)
    out=t/"out"
    with pytest.raises(OSError):
        calc.create(out,p,pin)
    assert (out/calc.HTML).exists()
    assert not(out/calc.JSON).exists()
    with pytest.raises(OSError):
        calc.verify(out,"0"*64,p,pin)
