import copy
import math
from datetime import date, datetime

import pytest

from quantai.research.derivative_economics import Option
from quantai.research.normal_forward_option import (
    NORMAL_VOL_UNIT,
    documented_cme_lc_regime,
    implied_normal_vol,
    normal_forward_option,
    signed_call_slice_report,
)


def value(f=-5, k=0, t=.25, df=.98, vol=20, kind="call"):
    return normal_forward_option(kind=kind, forward=f, strike=k, years=t, discount=df,
                                 normal_vol=vol, normal_vol_unit=NORMAL_VOL_UNIT)


@pytest.mark.parametrize(("f", "k"), [(-10, -15), (-5, 0), (0, 0), (4, -4), (15, 20)])
def test_signed_parity_and_translation_invariance(f, k):
    c, p = value(f, k), value(f, k, kind="put")
    assert c["premium_per_barrel"] - p["premium_per_barrel"] == pytest.approx(.98*(f-k), abs=1e-12)
    assert c["premium_per_barrel"] == pytest.approx(value(f+20, k+20)["premium_per_barrel"])
    assert c["forward_delta"] - p["forward_delta"] == pytest.approx(.98)
    assert c["forward_gamma"] == p["forward_gamma"]
    assert c["vega_per_absolute_vol_unit"] == p["vega_per_absolute_vol_unit"]
    assert c["actual_option_quote"] is None


@pytest.mark.parametrize("kind", ["call", "put"])
@pytest.mark.parametrize(("f", "k"), [(-5, -10), (-5, 0), (0, 0), (5, -3)])
def test_forward_greeks_via_finite_differences(kind, f, k):
    h = 1e-3
    x = value(f, k, kind=kind)
    lo = value(f-h, k, kind=kind)["premium_per_barrel"]
    hi = value(f+h, k, kind=kind)["premium_per_barrel"]
    p = x["premium_per_barrel"]
    assert x["forward_delta"] == pytest.approx((hi-lo)/(2*h), rel=1e-7, abs=1e-8)
    assert x["forward_gamma"] == pytest.approx((hi-2*p+lo)/(h*h), rel=1e-5, abs=1e-7)
    vlo = value(f, k, vol=20-h, kind=kind)["premium_per_barrel"]
    vhi = value(f, k, vol=20+h, kind=kind)["premium_per_barrel"]
    assert x["vega_per_absolute_vol_unit"] == pytest.approx((vhi-vlo)/(2*h), rel=1e-7)


def test_atm_zero_forward_and_strike_nonzero_premium():
    x = value(0, 0, t=.25, df=.98, vol=20)
    assert x["premium_per_barrel"] == pytest.approx(.98*10/math.sqrt(2*math.pi))
    assert x["forward_delta"] == .49
    assert x["upper_bound_from_positive_underlying_not_applicable"] is True
    assert x["lognormal_volatility"] is None


@pytest.mark.parametrize(("f", "k", "kind"), [(-5, -10, "call"), (-5, 0, "put"), (0, 0, "call")])
def test_zero_vol_deterministic_no_invented_greeks(f, k, kind):
    r = value(f, k, vol=0, kind=kind)
    assert r["premium_per_barrel"] == pytest.approx(.98*max((f-k)*(1 if kind=="call" else -1), 0))
    assert r["forward_delta"] is r["forward_gamma"] is r["vega_per_absolute_vol_unit"] is None


@pytest.mark.parametrize("args", [
    {"normal_vol_unit": "fraction_per_sqrt_year"}, {"normal_vol": -1},
    {"normal_vol": True}, {"normal_vol": 1e-12}, {"forward": math.nan},
    {"strike": math.inf}, {"years": 0}, {"years": -1}, {"discount": 0},
    {"kind": "american_call"},
])
def test_signed_model_rejects_bad_inputs_and_wrong_units(args):
    base = dict(kind="call", forward=-5, strike=0, years=.25, discount=.98,
                normal_vol=20, normal_vol_unit=NORMAL_VOL_UNIT)
    with pytest.raises(ValueError):
        normal_forward_option(**(base | args))


@pytest.mark.parametrize(("f", "k", "kind", "vol"), [(-5, -10, "call", 12), (-5, 0, "put", 20),
                                                     (0, 0, "call", 9), (5, -3, "put", 15)])
def test_implied_normal_vol_signed_round_trip(f, k, kind, vol):
    p = value(f, k, vol=vol, kind=kind)["premium_per_barrel"]
    x = implied_normal_vol(kind=kind, forward=f, strike=k, years=.25, discount=.98,
                           target_premium=p, max_normal_vol=100, normal_vol_unit=NORMAL_VOL_UNIT)
    assert x["status"] == "stipulated_bounded_inversion"
    assert x["implied_normal_vol"] == pytest.approx(vol, rel=1e-9)
    assert x["implied_lognormal_vol"] is None


@pytest.mark.parametrize(("premium", "status"), [(4.0, "withheld_below_intrinsic"),
                                                  (4.9, "withheld_intrinsic_boundary_not_identified"),
                                                  (1000, "withheld_outside_open_volatility_bracket")])
def test_iv_refuses_bad_boundaries(premium, status):
    x = implied_normal_vol(kind="call", forward=-5, strike=-10, years=.25, discount=.98,
                           target_premium=premium, max_normal_vol=100, normal_vol_unit=NORMAL_VOL_UNIT)
    assert x["status"] == status and x["implied_normal_vol"] is None


def test_old_positive_domain_option_guard_still_refuses_signed_spot_or_strike():
    base = dict(instrument="OLD", underlying="OLD", currency="USD", style="european", kind="call",
                as_of="2026-01-01", expiration="2026-02-01", spot=5, strike=5,
                rate_bp=0, dividend_bp=0, volatility=.2, contracts=1, units_per_contract=1000)
    with pytest.raises(ValueError):
        Option(**(base | {"spot": -5}))
    with pytest.raises(ValueError):
        Option(**(base | {"strike": 0}))


@pytest.mark.parametrize(("d", "phase", "expected"), [
    (date(2020, 4, 20), "end_cycle", "prior_model_not_resolved_by_this_notice"),
    (date(2020, 4, 22), "pre_end_cycle", "before_stated_switch_margin_cycle"),
    (date(2020, 4, 22), "unknown", "activation_day_phase_unresolved"),
    (date(2020, 4, 22), "end_cycle", "documented_bachelier_margin_valuation_regime"),
    (date(2020, 8, 28), "unknown", "documented_bachelier_margin_valuation_regime"),
    (date(2020, 8, 31), "unknown", "documented_trade_date_reversion_prior_model_identity_unresolved"),
    (date(2020, 9, 1), "unknown", "after_bounded_documentary_review"),
])
@pytest.mark.parametrize("product", ["LC", "LO"])
def test_documentary_switch_and_reversion_not_historical_receipt(d, phase, expected, product):
    r = documented_cme_lc_regime(d, clearing_code=product, phase=phase)
    assert r["retrospective_documentary_regime"] == expected
    assert r["historical_receipt_utc"] is r["actual_contract_pricing"] is None
    assert r["historical_as_known_regime_verified"] is False


def test_futures_code_and_unknown_products_not_option_regime():
    for product in ("CL", "OTHER"):
        assert documented_cme_lc_regime(date(2020, 4, 22), clearing_code=product, phase="end_cycle")[
            "retrospective_documentary_regime"] == "unreviewed_product"
    with pytest.raises(ValueError):
        documented_cme_lc_regime(datetime(2020, 4, 22), clearing_code="LC", phase="end_cycle")


def grid():
    q = []
    for k in (-15, -10, -5, 0, 5):
        p = value(-5, k, vol=12)["premium_per_barrel"]
        q.append({"strike": k, "bid": max(0, p-.01), "ask": p+.01,
                  "source_at": "2026-12-01T11:59:30Z", "observed_at": "2026-12-01T11:59:31Z"})
    return {"schema": "quantai-signed-normal-call-slice-v1", "data_scope": "stipulated_signed_european_calls",
            "reference_id": "GENERATED", "evaluation_at": "2026-12-01T12:00:00Z",
            "max_age_seconds": 60, "forward": -5.0, "years": .25, "discount": .98,
            "normal_vol_unit": NORMAL_VOL_UNIT, "max_normal_vol": 100, "quotes": q}


def test_signed_call_slice_no_positive_forward_upper_bound():
    r = signed_call_slice_report(grid())
    assert r["status"] == "stipulated_finite_signed_grid_feasible"
    assert len(r["points"]) == 5 and r["actual_market_surface"] is None
    assert all(x["stipulated_grid_premium"] >= 0 for x in r["points"])
    assert r["constraint_residual"] < 1e-7
    slopes = [(b["stipulated_grid_premium"]-a["stipulated_grid_premium"])/(b["strike"]-a["strike"])
              for a,b in zip(r["points"][:-1],r["points"][1:],strict=True)]
    assert all(-.98-1e-8 <= slope <= 1e-8 for slope in slopes)
    assert all(b >= a-1e-8 for a,b in zip(slopes[:-1],slopes[1:],strict=True))


def test_single_expiry_grid_infeasible_increasing_calls():
    p = grid()
    p["quotes"] = [q | {"bid": 20+i, "ask": 20+i} for i, q in enumerate(p["quotes"])]
    x = signed_call_slice_report(p)
    assert x["status"] == "withheld_infeasible_signed_grid" and x["points"] is None


def test_intrinsic_disjoint_and_stale_grid_withheld():
    p = grid()
    p["quotes"][0].update(bid=0, ask=1)
    p["quotes"][1].update(source_at="2026-12-01T11:58:00Z")
    x = signed_call_slice_report(p)
    assert x["status"] == "withheld_stale_or_intrinsic"
    assert {z["reason"] for z in x["withheld"]} == {"stale_quote", "bid_ask_disjoint_from_intrinsic"}


def test_grid_bad_chronology_duplicate_strike_and_crossed_quote():
    p = grid()
    for mod in ({"source_at":"2026-12-01T12:01:00Z"}, {"strike": -10}, {"bid":1000}):
        altered = copy.deepcopy(p)
        altered["quotes"][0].update(mod)
        with pytest.raises(ValueError):
            signed_call_slice_report(altered)


def test_existing_positive_grid_retains_reported_numerical_witness():
    import json
    from pathlib import Path

    from quantai.research.option_chain_calibration import chain_report

    fixture = Path(__file__).resolve().parents[1] / "scripts/fixtures/option_chain_scenario.json"
    old = chain_report(json.loads(fixture.read_text()))
    assert old["status"] == "conditional_finite_grid_feasible"
    assert [p["model_call_native"] for p in old["fitted_points"]] == pytest.approx([21,9,2,23,9,4])
    assert old["constraints_count"] == 27
    assert old["sum_absolute_normalized_midpoint_adjustments"] == pytest.approx(.01)
    assert max(old["constraint_residual"].values()) < 1e-8
