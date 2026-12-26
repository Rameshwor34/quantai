"""Exact fixed-basket and independently hand-calculated currency witnesses."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.multicurrency.fx import conversion, minor_factor
from quantai.multicurrency.model import (
    Cash,
    Currency,
    Mark,
    Multiplier,
    Position,
    Rate,
    Scenario,
    canonical,
    parse_fixture,
    strict_json,
)
from quantai.multicurrency.replay import load_fixture, receipt_bytes, replay, verify_receipt
from quantai.multicurrency.scenario import scenario_result
from quantai.multicurrency.valuation import attribution, value_basket

ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/"scripts/fixtures/multicurrency_demo.json"
PIN="5827a3d3dc4c35b97af172615a239da5fea6a299100c71287dff5c4ec1431ad3"


def fixture():
    return load_fixture(DEMO,PIN)


def exact(v):
    return None if v is None else Fraction(int(v["numerator"]),int(v["denominator"]))


def curr(rows,currency):
    return next(row for row in rows if row["currency"] == currency)


def test_canonical_admission_and_units():
    f=fixture()
    assert len(f.currencies) == 4
    assert {v.code:v.minor_digits for v in f.currencies}["JPY"] == 0
    assert parse_fixture(f.document()) == f
    with pytest.raises(ValueError,match="pin"):
        load_fixture(DEMO,"0"*64)
    for change in ({"mode":"live"},{"password":"x"},{"cash":[{"currency":"USD","minor":-1}]}):
        with pytest.raises(ValueError):
            parse_fixture({**f.document(),**change})
    with pytest.raises(ValueError):
        strict_json(b'{"a":1,"a":2}')
    with pytest.raises(ValueError):
        strict_json(b'{"a":NaN}')
    for bad in (True,-1,1.2,10**13):
        with pytest.raises(ValueError):
            Cash("USD",bad)
    with pytest.raises(ValueError):
        Position("A","USD",-1)
    with pytest.raises(ValueError):
        Currency("JPY",5)
    with pytest.raises(ValueError):
        replace(f,cash=f.cash+(Cash("CAD",1),))
    with pytest.raises(ValueError):
        replace(f,cash=f.cash+(Cash("USD",1),))


def test_timestamp_admission_and_stream_order():
    f=fixture()
    with pytest.raises(ValueError,match="future"):
        replace(f.marks[0],observed_at="2026-01-01T15:59:00Z")
    with pytest.raises(ValueError,match="future"):
        replace(f.rates[0],observed_at="2026-01-01T16:04:00Z")
    with pytest.raises(ValueError):
        replace(f.rates[0],event_at="2026-01-01T16:05:00+00:00")
    with pytest.raises(ValueError,match="non-increasing"):
        replace(f,marks=f.marks+(f.marks[0],))
    reverse=Rate("USD","EUR","2026-01-03T16:05:00Z","2026-01-03T16:20:00Z",5,6)
    with pytest.raises(ValueError,match="orientation"):
        replace(f,rates=f.rates+(reverse,))
    with pytest.raises(ValueError,match="currency mismatch"):
        replace(f,marks=(replace(f.marks[0],currency="JPY"),)+f.marks[1:])


def test_direct_reciprocal_cross_and_minor_unit_direction():
    f=fixture()
    j=conversion(f,"JPY",f.opening_at)
    assert j.route == "fixed-anchor" and j.rate == Fraction(33,5000)
    assert [e.source_direction for e in j.edges] == ["reciprocal","as-published"]
    assert minor_factor(f,"JPY",j) == Fraction(33,50)
    assert conversion(f,"USD",f.opening_at).rate == 1
    assert minor_factor(f,"USD",conversion(f,"USD",f.opening_at)) == 1
    f2=replace(f,base_currency="JPY",scenarios=())
    usd_jpy=conversion(f2,"USD",f.opening_at)
    assert usd_jpy.route == "fixed-anchor"
    assert usd_jpy.rate == Fraction(5000,33)
    assert minor_factor(f2,"USD",usd_jpy) == Fraction(50,33)
    with pytest.raises(ValueError,match="unknown"):
        conversion(f,"CAD",f.opening_at)


def test_fresh_direct_preferred_and_cross_disagreement_visible():
    f=fixture()
    direct=Rate("JPY","USD","2026-01-02T16:05:00Z","2026-01-02T16:20:00Z",1,100)
    changed=replace(f,rates=f.rates+(direct,))
    assert conversion(changed,"JPY",f.opening_at).route == "fixed-anchor"
    chosen=conversion(changed,"JPY",f.closing_at)
    assert chosen.route == "direct" and chosen.rate == Fraction(1,100)
    assert chosen.alternate_rate == Fraction(3,400)
    assert exact(chosen.document()["direct_minus_anchor_major_rate"]) == Fraction(1,400)
    assert curr(attribution(changed)["currencies"],"JPY")["fx_route_label_changed"] is True


def test_stale_direct_fallback_only_to_declared_anchor():
    f=fixture()
    early=Rate("JPY","USD","2026-01-01T16:05:00Z","2026-01-01T16:20:00Z",1,100)
    changed=replace(f,rates=f.rates+(early,))
    assert conversion(changed,"JPY",f.opening_at).route == "direct"
    assert conversion(changed,"JPY",f.closing_at).route == "fixed-anchor"
    missing=replace(f,rates=tuple(r for r in f.rates if r.from_currency!="GBP")+
                    (Rate("GBP","JPY","2026-01-02T16:05:00Z","2026-01-02T16:20:00Z",200,1),))
    # GBP->JPY->EUR->USD exists but a >2-hop graph is intentionally not selected.
    assert conversion(missing,"GBP",f.closing_at).rate is None


def test_as_observed_no_future_marks_fx_null_whole_nav():
    f=fixture()
    later_mark=replace(f.marks[4],observed_at="2026-01-02T17:00:00Z")
    later_rate=replace(f.rates[3],observed_at="2026-01-02T17:00:00Z")
    bad_marks=replace(f,marks=f.marks[:4]+(later_mark,)+f.marks[5:])
    snapshot=value_basket(bad_marks,f.closing_at).document()
    assert snapshot["nav_complete"] is False and snapshot["nav_base_minor"] is None
    assert snapshot["missing_mark_count"] == 1
    assert curr(snapshot["currencies"],"JPY")["position_minor"] is None
    bad_rates=replace(f,rates=f.rates[:3]+(later_rate,)+f.rates[4:])
    snapshot=value_basket(bad_rates,f.closing_at).document()
    assert snapshot["nav_complete"] is False
    assert snapshot["missing_fx_currency_count"] == 2
    assert attribution(bad_rates)["total_change_base_minor"] is None
    assert scenario_result(bad_rates,bad_rates.scenarios[0])["stressed_nav_base_minor"] is None


def test_freshness_inclusive_boundary_and_inactive_currency():
    f=fixture()
    assert value_basket(f,"2026-01-01T17:00:00Z").nav_minor == 23500
    assert value_basket(f,"2026-01-01T17:00:01Z").nav_minor is None
    f2=replace(f,currencies=f.currencies+(Currency("CAD",2),))
    snapshot=value_basket(f2,f.closing_at)
    assert snapshot.nav_minor == 25310
    inactive=curr(snapshot.document()["currencies"],"CAD")
    assert inactive["active"] is False and exact(inactive["nav_base_minor"]) == 0
    assert inactive["fx"]["route"] == "inactive-no-conversion-required"


def test_independent_hand_nav_oracle():
    f=fixture()
    x0=value_basket(f,f.opening_at)
    x1=value_basket(f,f.closing_at)
    # Explicit per-holding arithmetic independent of implementation.
    assert x0.nav_minor == 10000+(2000+10*500)*Fraction(11,10)+(1000+20*200)*Fraction(33,50)+2*1000*Fraction(5,4)
    assert x1.nav_minor == 10000+(2000+10*550)*Fraction(6,5)+(1000+20*180)*Fraction(3,4)+2*1100*Fraction(13,10)
    assert (x0.nav_minor,x1.nav_minor) == (23500,25310)
    assert exact(curr(x1.document()["currencies"],"JPY")["local_total_minor"]) == 4600
    assert exact(curr(x1.document()["currencies"],"JPY")["nav_base_minor"]) == 3450


def test_exact_currency_level_attribution_cross_term_independent_oracle():
    result=attribution(fixture())
    local,fx,cross,total="local_price_base_minor","pure_fx_base_minor","price_fx_interaction_base_minor","total_change_base_minor"
    expected={"EUR":(550,700,50,1300),"JPY":(-264,450,-36,150),"GBP":(250,100,10,360),"USD":(0,0,0,0)}
    for currency,manual in expected.items():
        row=curr(result["currencies"],currency)
        assert tuple(exact(row[k]) for k in (local,fx,cross,total)) == manual
        assert exact(row["cash_fx_base_minor"])+exact(row["opening_position_fx_base_minor"]) == exact(row[fx])
        assert exact(row["reconciliation_residual_base_minor"]) == 0
    assert tuple(exact(result[k]) for k in (local,fx,cross,total)) == (536,1250,24,1810)
    assert exact(result["cash_fx_base_minor"]) == 290
    assert exact(result["opening_position_fx_base_minor"]) == 960
    assert exact(result["reconciliation_residual_base_minor"]) == 0


def test_independent_scenario_shocks_cash_unchanged_exact_fractional_minor():
    f=fixture()
    unchanged,combined,fractional=[scenario_result(f,s) for s in f.scenarios]
    assert exact(unchanged["stressed_nav_base_minor"]) == 25310 and exact(unchanged["change_base_minor"]) == 0
    manual=10000+(2000+5500*Fraction(9,10))*Fraction(6,5)*Fraction(19,20)+4600*Fraction(3,4)*Fraction(11,10)+2200*Fraction(6,5)*Fraction(13,10)
    assert exact(combined["stressed_nav_base_minor"]) == manual == 25150
    assert exact(combined["change_base_minor"]) == -160
    assert exact(fractional["stressed_nav_base_minor"]) == Fraction(70210,3)
    assert exact(fractional["change_base_minor"]) == Fraction(-5720,3)
    with pytest.raises(ValueError,match="registered"):
        scenario_result(f,Scenario("OTHER",(),()))
    with pytest.raises(ValueError,match="base currency"):
        replace(f,scenarios=(Scenario("INVALID",(),(Multiplier("USD",1,2),)),))
    with pytest.raises(ValueError):
        Multiplier("EUR",0,1)


def test_future_suffix_cannot_change_prior_valuation_or_shocks():
    f=fixture()
    after_mark=Mark("EU-DEMO","EUR","2026-01-03T16:00:00Z","2026-01-03T16:15:00Z",999)
    after_rate=Rate("EUR","USD","2026-01-03T16:05:00Z","2026-01-03T16:20:00Z",100,1)
    future=replace(f,marks=f.marks+(after_mark,),rates=f.rates+(after_rate,))
    for at in (f.opening_at,f.closing_at):
        assert value_basket(f,at).document() == value_basket(future,at).document()
    assert attribution(f) == attribution(future)
    for scenario in f.scenarios:
        assert scenario_result(f,scenario) == scenario_result(future,scenario)


def test_exact_receipt_aggregate_only_reproducible_and_tamper_detection(tmp_path):
    f=fixture()
    raw=receipt_bytes(f)
    assert raw == receipt_bytes(f)
    assert not any(symbol in raw for symbol in (b"EU-DEMO",b"JP-DEMO",b"GB-DEMO"))
    path=tmp_path/"receipt.json"
    path.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert verify_receipt(path,f,pin) == replay(f)
    tampered= strict_json(raw)
    tampered["closing"]["nav_base_minor"]["numerator"]="999"
    new=canonical(tampered)+b"\n"
    path.write_bytes(new)
    with pytest.raises(ValueError,match="replay"):
        verify_receipt(path,f,hashlib.sha256(new).hexdigest())


def test_actual_local_cli_fresh_receipt_verify_and_no_overwrite(tmp_path):
    path=tmp_path/"receipt.json"
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts/audit_multicurrency_valuation.py")]
    args=["--fixture",str(DEMO),"--expected-fixture-sha256",PIN]
    proc=subprocess.run(cmd+["run",*args,"--out",str(path)],capture_output=True,text=True,check=False)
    assert proc.returncode == 0, proc.stderr
    raw=path.read_bytes()
    proc=subprocess.run(cmd+["verify",*args,"--receipt",str(path),"--expected-receipt-sha256",
                             hashlib.sha256(raw).hexdigest()],capture_output=True,text=True,check=False)
    assert proc.returncode == 0, proc.stderr
    proc=subprocess.run(cmd+["run",*args,"--out",str(path)],capture_output=True,text=True,check=False)
    assert proc.returncode != 0 and path.read_bytes() == raw
