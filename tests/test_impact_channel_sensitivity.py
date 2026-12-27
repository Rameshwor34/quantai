"""Independent generated price-response and exact fixed-path ledger witnesses."""

from __future__ import annotations

import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.backtest.impact_channel_sensitivity import _fit, _root, audit

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "scripts/fixtures/financial_impact_channel_synthetic.json"


def data():
    return json.loads(FIXTURE.read_bytes())


def run(d=None):
    return audit(FIXTURE.read_bytes() if d is None else json.dumps(d).encode())


def f(v):
    return None if v is None else Fraction(int(v["numerator"]), int(v["denominator"]))


def fits(r):
    return r["calibration"]["temporary_forms_fixed_no_evaluation_selection"]


def path(r, k):
    return r["fixed_path_profiles"][k]


def test_independent_exact_generated_coefficients_and_later_error():
    r = run()
    a = fits(r)
    assert r["calibration"]["fit_count"] == 6 and r["calibration"]["evaluation_count"] == 4
    assert f(a["persistent_linear"]["coefficient_bps"]) == 200
    assert f(a["temporary_sqrt_participation"]["coefficient_bps"]) == 150
    # For abs participation .01,.04,.09 twice the independent linear
    # numerator = 2*(.15+1.2+4.05)=10.8; denominator=.0196.
    assert f(a["temporary_linear"]["coefficient_bps"]) == Fraction(27000, 49)
    assert f(a["persistent_linear"]["evaluation"]["mean_squared_error_bps2"]) == 2
    assert f(a["persistent_zero_comparator"]["evaluation"]["mean_squared_error_bps2"]) == 1062
    assert f(a["temporary_sqrt_participation"]["evaluation"]["mean_squared_error_bps2"]) == Fraction(3, 4)
    assert f(a["temporary_linear"]["evaluation"]["mean_squared_error_bps2"]) == Fraction(11714013, 9604)
    assert r["actual_market_impact_calibrated"] is False
    assert r["actual_trade_or_order_performed"] is False


def test_target_evaluation_changes_scores_not_prior_fit_or_fixed_path():
    d = data()
    base = run(d)
    d["observations"][-1]["execution_price_minor"] += 100
    d["observations"][-1]["observed_post_mid_minor"] += 10
    changed = run(d)
    assert (
        base["calibration"]["fit_response_receipt_sha256"]
        == changed["calibration"]["fit_response_receipt_sha256"]
    )
    for k in fits(base):
        assert fits(base)[k]["coefficient_bps"] == fits(changed)[k]["coefficient_bps"]
    assert (
        fits(base)["temporary_sqrt_participation"]["evaluation"]
        != fits(changed)["temporary_sqrt_participation"]["evaluation"]
    )
    assert base["fixed_path_profiles"] == changed["fixed_path_profiles"]


def test_independent_permanent_roundtrip_cancellation_temporary_loss_and_decay():
    r = run()
    base = path(r, "ZERO_IMPACT_SAME_FEES_SPREAD")
    perm = path(r, "PERSISTENT_ONLY")
    # Fixed round trip ends zero units and constant cumulative signed
    # trade size; linear permanent response cancels in terminal cash
    # even though intervening mark NAV and execution differ.
    assert base["rows"][-1]["closing_units"] == perm["rows"][-1]["closing_units"] == 0
    assert f(perm["rows"][-1]["ending_persistent_state_minor"]) == 0
    assert f(perm["full_path_impacted_marked_nav_minor"]) == 9993980
    assert f(base["full_path_impacted_marked_nav_minor"]) == 9993980
    assert (
        perm["rows"][0]["closing_impacted_marked_nav_minor"]
        != base["rows"][0]["closing_impacted_marked_nav_minor"]
    )
    root = path(r, "ROOT_TEMP_ONLY")
    # q=100 -> temp 15; q=400 -> temp 30; 2 trades at each.
    assert (
        f(root["component_totals_on_completed_prefix_minor"]["temporary_shortfall"])
        == 2 * 100 * 15 + 2 * 400 * 30
    )
    assert (
        f(
            r["matched_comparison_vs_zero_impact"]["ROOT_TEMP_ONLY"][
                "full_path_nav_difference_vs_zero_impact_minor"
            ]
        )
        == -27000
    )
    assert (
        f(
            r["matched_comparison_vs_zero_impact"]["JOINT_ROOT"][
                "full_path_nav_difference_vs_zero_impact_minor"
            ]
        )
        == -27000
    )
    assert f(
        r["matched_comparison_vs_zero_impact"]["JOINT_LINEAR"][
            "full_path_nav_difference_vs_zero_impact_minor"
        ]
    ) == Fraction(-918000, 49)
    assert (
        f(
            r["matched_comparison_vs_zero_impact"]["JOINT_ROOT_HALF_CARRYOVER_SENSITIVITY"][
                "full_path_nav_difference_vs_zero_impact_minor"
            ]
        )
        == -28600
    )
    assert (
        f(path(r, "JOINT_ROOT_HALF_CARRYOVER_SENSITIVITY")["rows"][1]["decay_carryover_mark_pnl_minor"])
        == -100
    )


def test_each_path_cash_inventory_and_signed_shortfall_reconcile():
    r = run()
    d = data()
    for p in r["fixed_path_profiles"].values():
        cash = Fraction(d["replay"]["opening_cash_minor"])
        units = d["replay"]["opening_units"]
        nav = cash + units * d["replay"]["opening_external_mid_minor"]
        for row, step in zip(p["rows"], d["replay"]["steps"], strict=True):
            q0 = step["signed_units"]
            if q0:
                cash -= q0 * f(row["modeled_execution_minor_per_unit"]) + step["fee_minor"]
            units += q0
            assert f(row["closing_cash_minor"]) == cash and row["closing_units"] == units
            assert f(row["closing_impacted_marked_nav_minor"]) == cash + units * f(
                row["post_impact_mid_minor"]
            )
            assert f(row["closing_reference_marked_nav_minor"]) == cash + units * f(row["external_mid_minor"])
            assert sum(f(v) for v in row["shortfall_components_minor"].values()) == f(
                row["signed_shortfall_vs_external_mid_minor"]
            )
            nav += (
                f(row["external_mark_movement_pnl_minor"])
                + f(row["decay_carryover_mark_pnl_minor"])
                + f(row["within_step_persistent_mark_bridge_minor"])
                - f(row["shortfall_components_minor"]["temporary_shortfall"])
                - f(row["shortfall_components_minor"]["half_spread_shortfall"])
                - step["fee_minor"]
            )
            assert nav == f(row["closing_impacted_marked_nav_minor"])


def test_fixed_path_cash_shortage_withholds_no_substitute_execution():
    d = data()
    d["replay"]["opening_cash_minor"] = 1001000
    r = run(d)
    root = path(r, "JOINT_ROOT")
    assert root["status"] == "withheld_unresolved_fixed_path"
    assert root["completed_steps"] == 0
    assert root["blocker"]["status"] == "withheld_inventory_or_cash_deficit"
    assert root["rows"] == []
    assert root["full_path_impacted_marked_nav_minor"] is None
    cmp = r["matched_comparison_vs_zero_impact"]["JOINT_ROOT"]
    assert cmp["full_path_nav_difference_vs_zero_impact_minor"] is None
    assert cmp["matched_completed_prefix_steps"] == 0


def test_preset_sell_with_no_opening_inventory_never_creates_short():
    d = data()
    d["replay"]["steps"][0]["signed_units"] = -100
    r = run(d)
    assert all(
        v["completed_steps"] == 0 and v["blocker"]["status"] == "withheld_inventory_or_cash_deficit"
        for v in r["fixed_path_profiles"].values()
    )


def test_exact_nonnegative_boundary_and_round_half_up_sqrt():
    assert _fit([Fraction(1), Fraction(2)], [Fraction(-3), Fraction(-2)]) == 0
    assert _root(Fraction(1, 10)) == Fraction(316228, 1000000)
    x = Fraction(246913, 2000000)
    assert _root(x * x) == Fraction(123457, 1000000)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(classification="actual_market_execution"),
        lambda d: d.update(instrument="REAL_ASSET"),
        lambda d: d["liquidity_reference"].update(observed_at=d["fit_freeze_at"]),
        lambda d: d["liquidity_reference"].update(adv_units=0),
        lambda d: d["observations"][0].update(observed_at=d["fit_freeze_at"]),
        lambda d: d["observations"][0].update(pre_mid_observed_at=d["observations"][0]["event_at"]),
        lambda d: d["observations"][0].update(response_at="2026-01-01T02:00:00Z"),
        lambda d: d["observations"][0].update(signed_units=0),
        lambda d: d["observations"][0].update(signed_units=2501),
        lambda d: d["observations"][0].update(half_spread_minor=-1),
        lambda d: d["observations"][0].update(stipulated_no_action_post_mid_minor=0),
        lambda d: d["observations"][0].update(cohort="evaluation"),
        lambda d: d["observations"][-1].update(observed_at=d["reporting_cutoff"]),
        lambda d: d["expected_fit_ids"].pop(),
        lambda d: d["expected_evaluation_ids"].pop(),
        lambda d: d["observations"].pop(),
        lambda d: d["replay"]["steps"].pop(),
        lambda d: d["replay"]["steps"][1].update(fee_minor=1),
        lambda d: d["replay"]["steps"][0].update(
            external_mid_observed_at=d["replay"]["steps"][0]["event_at"]
        ),
    ],
)
def test_hostile_clock_and_prespecified_roster_contract(mutate):
    d = data()
    mutate(d)
    with pytest.raises(ValueError):
        run(d)


def test_real_local_cli_repeat_and_markdown():
    cli = ROOT / "scripts/audit_impact_channel_sensitivity.py"
    arg = [sys.executable, str(cli), "--input", str(FIXTURE)]
    a = subprocess.run(arg, check=True, capture_output=True).stdout
    b = subprocess.run(arg, check=True, capture_output=True).stdout
    assert a == b and json.loads(a) == run()
    assert (
        json.loads(a)["receipt_sha256"] == "ccf77d3ebcaacfb0a9156c02c4118e1889adccd0ee79320197b379b2350eb0d7"
    )
    md = subprocess.run(arg + ["--format", "markdown"], check=True, capture_output=True, text=True).stdout
    assert "Fictional" in md and "JOINT_ROOT" in md and "Full path difference vs zero impact" in md


def test_observation_level_channel_residuals_reconcile_held_scores():
    r = run()
    by = r["calibration"]["fictional_observation_level_diagnostics"]
    a = next(x for x in by if x["id"] == "FIT_0")
    assert f(a["signed_participation"]) == Fraction(1, 100)
    assert f(a["observed_fictional_persistent_response_bps"]) == 2
    assert f(a["observed_fictional_temporary_concession_bps"]) == 15
    assert f(a["prediction_minus_observed_bps"]["persistent_linear"]) == 0
    e = next(x for x in by if x["id"] == "EVALUATION_0")
    assert f(e["fixed_predictions_bps"]["persistent_linear"]) == 32
    assert f(e["observed_fictional_persistent_response_bps"]) == 34
    assert f(e["fixed_predictions_bps"]["temporary_sqrt_participation"]) == 60
    assert f(e["observed_fictional_temporary_concession_bps"]) == 61
    rows = [x for x in by if x["cohort"] == "evaluation"]
    for k in ("persistent_linear", "temporary_linear", "temporary_sqrt_participation"):
        err = [f(x["prediction_minus_observed_bps"][k]) for x in rows]
        assert sum(v * v for v in err) / len(err) == f(fits(r)[k]["evaluation"]["mean_squared_error_bps2"])


def test_nonpositive_model_price_stops_path_instead_of_clipping():
    d = data()
    for row in d["observations"]:
        if row["cohort"] != "fit":
            continue
        q0 = row["signed_units"]
        perm = 50000 * q0 // 10000
        temp = 3 * int(abs(q0) ** 0.5) // 2
        row["observed_post_mid_minor"] = row["stipulated_no_action_post_mid_minor"] + perm
        row["execution_price_minor"] = (
            row["pre_mid_minor"] + perm // 2 + (1 if q0 > 0 else -1) * (row["half_spread_minor"] + temp)
        )
    d["replay"]["opening_units"] = 2500
    d["replay"]["steps"][0]["signed_units"] = -2500
    p = path(run(d), "PERSISTENT_ONLY")
    assert p["completed_steps"] == 0
    assert p["blocker"]["status"] == "withheld_nonpositive_model_price"
    assert p["rows"] == []


def test_constant_reference_closed_roundtrip_zero_spread_and_fee_exact():
    d = data()
    for row in d["replay"]["steps"]:
        row["external_mid_minor"] = 10000
        row["half_spread_minor"] = 0
        row["fee_minor"] = 0
    r = run(d)
    assert f(path(r, "ZERO_IMPACT_SAME_FEES_SPREAD")["full_path_impacted_marked_nav_minor"]) == 10000000
    assert f(path(r, "PERSISTENT_ONLY")["full_path_impacted_marked_nav_minor"]) == 10000000
    assert f(path(r, "JOINT_ROOT")["full_path_impacted_marked_nav_minor"]) == 10000000 - 27000


def test_incomplete_later_path_only_compares_same_completed_prefix():
    d = data()
    d["replay"]["opening_cash_minor"] = 4010000
    r = run(d)
    assert path(r, "ZERO_IMPACT_SAME_FEES_SPREAD")["completed_steps"] == 5
    alt = path(r, "JOINT_ROOT")
    assert alt["completed_steps"] == 3
    cmp = r["matched_comparison_vs_zero_impact"]["JOINT_ROOT"]
    assert cmp["matched_completed_prefix_steps"] == 3
    assert f(cmp["last_matched_prefix_nav_difference_minor"]) == -3000
    assert cmp["full_path_nav_difference_vs_zero_impact_minor"] is None


def test_negative_fictional_concessions_retained_and_boundary_fit_zero():
    d = data()
    for row in d["observations"]:
        if row["cohort"] != "fit":
            continue
        q0 = row["signed_units"]
        response = row["observed_post_mid_minor"] - row["stipulated_no_action_post_mid_minor"]
        row["execution_price_minor"] = (
            row["pre_mid_minor"] + response // 2 + (1 if q0 > 0 else -1) * (row["half_spread_minor"] - 10)
        )
    r = run(d)
    assert r["calibration"]["negative_observed_temp_fit_count"] == 6
    assert f(fits(r)["temporary_linear"]["coefficient_bps"]) == 0
    assert f(fits(r)["temporary_sqrt_participation"]["coefficient_bps"]) == 0
    assert all(
        f(v["observed_fictional_temporary_concession_bps"]) == -10
        for v in r["calibration"]["fictional_observation_level_diagnostics"]
        if v["cohort"] == "fit"
    )
