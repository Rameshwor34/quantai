"""Independent exact signed-target feasibility, covariance and funding witnesses."""

from __future__ import annotations

import itertools
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.portfolio.signed_target_grid import audit

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "scripts/fixtures/financial_signed_target_grid_synthetic.json"


def data():
    return json.loads(FIXTURE.read_bytes())


def run(d=None):
    return audit(FIXTURE.read_bytes() if d is None else json.dumps(d).encode())


def f(v):
    return None if v is None else Fraction(int(v["numerator"]), int(v["denominator"]))


def selected(r):
    return r["minimum_prior_variance_signed_grid_target"]


def test_exact_funded_market_neutral_witness_and_constrained_tie():
    r = run()
    t = selected(r)
    assert r["status"] == "complete_grid_minimum_prior_variance"
    assert r["enumeration"]["declared_grid_candidate_count"] == 294
    assert r["enumeration"]["enumerated_count"] == 294
    assert r["enumeration"]["feasible_count"] == 8
    assert r["enumeration"]["long_only_feasible_count"] == 0
    assert r["minimum_prior_variance_long_only_subset_same_mandate"] is None
    assert t["weights_bps"] == {"FICT_A": -7500, "FICT_B": 7500, "FICT_C": 0}
    assert t["gross_bps"] == 15000 and t["net_bps"] == 0
    assert t["long_bps"] == t["short_liability_bps"] == 7500
    assert t["debt_principal_bps"] == 2500
    assert t["restricted_short_proceeds_bps"] == 7500
    assert t["minimum_posted_collateral_bps"] == 3750
    assert t["free_cash_bps"] == 1250
    assert f(t["required_collateral_bps"]) == f(t["eligible_collateral_bps"]) == 11250
    assert (
        t["long_bps"]
        + t["free_cash_bps"]
        + t["restricted_short_proceeds_bps"]
        + t["minimum_posted_collateral_bps"]
        - t["short_liability_bps"]
        - t["debt_principal_bps"]
        == 10000
    )
    assert f(t["prior_period_variance"]) == Fraction(27, 80000000)
    assert f(t["prior_mean_risky_return"]) == 0
    assert f(t["stipulated_period_financing_carry"]["net"]) == Fraction(-3, 8000)
    assert f(t["prior_mean_plus_stipulated_carry_diagnostic"]) == Fraction(-3, 8000)
    assert t["separate_B21_normalized_book_witness"]["base_B21_stipulated_constraints_within"]
    ref = r["explicit_reference"]
    assert ref["feasible"] and f(ref["prior_period_variance"]) == f(t["prior_period_variance"])
    assert f(ref["stipulated_period_financing_carry"]["net"]) == Fraction(-9, 40000)
    # Objective is exact historical variance, not selection based on modeled carry.
    assert r["all_cash_zero_debt_comparator"]["feasible"] is False
    assert r["all_cash_zero_debt_comparator"]["prior_period_variance"] is None


def test_independent_complete_brute_force_from_weighted_return_series():
    d = data()
    rows = [
        tuple(row["returns_bps"][k] for k in ("FICT_A", "FICT_B", "FICT_C")) for row in d["prior"]["rows"]
    ]
    witnesses = []
    for w in itertools.product(range(-7500, 7501, 2500), range(-7500, 7501, 2500), [0, 2500]):
        L = sum(max(0, v) for v in w)
        S = sum(max(0, -v) for v in w)
        if L + S != 15000 or L - S != 0:
            continue
        for debt in (0, 2500, 5000):
            posted = (S + 1) // 2
            free = 10000 + debt - L - posted
            if free < 1000:
                continue
            x = [sum(Fraction(a * b, 10000**2) for a, b in zip(w, row, strict=True)) for row in rows]
            mu = sum(x) / len(x)
            var = sum((v - mu) ** 2 for v in x) / (len(x) - 1)
            witnesses.append((var, debt, L + S, w))
    best = min(witnesses)
    r = run()
    t = selected(r)
    assert len(witnesses) == r["enumeration"]["feasible_count"]
    assert best == (
        f(t["prior_period_variance"]),
        t["debt_principal_bps"],
        t["gross_bps"],
        tuple(t["weights_bps"].values()),
    )


def test_restricted_short_proceeds_do_not_fund_the_long_or_posted_cash():
    d = data()
    d["mandate"].update(maximum_debt_bps=0, debt_grid_bps=[0])
    r = run(d)
    assert r["status"] == "no_feasible_target_on_complete_grid"
    assert r["enumeration"]["feasible_count"] == 0
    assert selected(r) is None
    # A reference claiming zero debt has -1250 free, even though
    # 7500 short-sale proceeds are an owned but restricted pocket.
    d["reference"]["debt_bps"] = 0
    a = run(d)["explicit_reference"]
    assert a["free_cash_bps"] == -1250
    assert a["restricted_short_proceeds_bps"] == 7500
    assert "free_cash_floor_or_funding_deficit" in a["violations"]


def test_stale_or_future_short_claims_disable_short_not_long():
    d = data()
    d["assets"][0]["borrow"]["observed_at"] = d["decision_at"]
    r = run(d)
    assert r["assets"]["FICT_A"]["borrow_status"] == "not_strictly_prior_observed"
    assert r["assets"]["FICT_A"]["prior_observed_stipulated_claim"] is None
    assert selected(r)["weights_bps"] == {"FICT_A": 7500, "FICT_B": -7500, "FICT_C": 0}
    d["assets"][0]["borrow"]["observed_at"] = "2026-01-07T13:00:00Z"
    d["assets"][0]["borrow"]["source_at"] = "2026-01-05T00:00:00Z"
    r = run(d)
    assert r["assets"]["FICT_A"]["borrow_status"] == "stale_stipulated_borrow_claim"
    assert selected(r)["weights_bps"]["FICT_A"] == 7500


def test_unknown_or_zero_eligible_cash_withhold_forced_signed_target():
    d = data()
    d["assets"][0]["borrow"] = None
    d["assets"][1]["borrow"] = None
    r = run(d)
    assert r["status"] == "no_feasible_target_on_complete_grid"
    assert selected(r) is None
    d = data()
    d["mandate"]["posted_collateral_eligible_bps"] = 0
    r = run(d)
    assert r["status"] == "no_feasible_target_on_complete_grid"
    assert "no_finite_posted_cash_at_zero_eligibility" in r["explicit_reference"]["violations"]
    assert r["explicit_reference"]["minimum_posted_collateral_bps"] is None


def test_haircut_and_minimum_cash_rounded_up_in_exact_normalized_units():
    d = data()
    d["mandate"]["short_collateral_ratio_bps"] = 15001
    d["mandate"]["posted_collateral_eligible_bps"] = 8000
    t = selected(run(d))
    assert t["debt_principal_bps"] == 5000
    c = t["minimum_posted_collateral_bps"]
    assert c == 4689
    req = f(t["required_collateral_bps"])
    assert req == Fraction(45003, 4)
    assert Fraction(c - 1) * Fraction(8, 10) + 7500 < req <= Fraction(c) * Fraction(8, 10) + 7500
    assert t["free_cash_bps"] == 10000 + 5000 - 7500 - c
    assert t["separate_B21_normalized_book_witness"]["base_B21_stipulated_constraints_within"]


def test_candidate_bound_fail_closed_without_prefix_optimization():
    d = data()
    d["mandate"]["maximum_candidates"] = 293
    r = run(d)
    assert r["status"] == "withheld_grid_above_declared_bound"
    assert r["enumeration"]["declared_grid_candidate_count"] == 294
    assert r["enumeration"]["enumerated_count"] == 0
    assert r["enumeration"]["feasible_count"] is None and selected(r) is None
    assert r["explicit_reference"]["feasible"]  # independently evaluated, not a selected prefix


def test_normalized_all_cash_when_actually_permitted():
    d = data()
    d["mandate"].update(
        gross_min_bps=0, gross_max_bps=0, net_min_bps=0, net_max_bps=0, minimum_free_cash_bps=0
    )
    r = run(d)
    t = selected(r)
    assert t["weights_bps"] == {"FICT_A": 0, "FICT_B": 0, "FICT_C": 0}
    assert t["debt_principal_bps"] == 0 and t["free_cash_bps"] == 10000
    assert f(t["prior_period_variance"]) == 0
    assert t["separate_B21_normalized_book_witness"]["base_B21_stipulated_constraints_within"]


def test_reference_off_grid_is_not_feasible_comparator():
    d = data()
    d["reference"]["weights_bps"].update(FICT_A=7400, FICT_B=-7400)
    r = run(d)["explicit_reference"]
    assert not r["feasible"]
    assert "weight_off_grid:FICT_A" in r["violations"]
    assert r["prior_period_variance"] is None and r["separate_B21_normalized_book_witness"] is None


def test_asset_input_order_does_not_change_canonical_selection():
    d = data()
    d["assets"].reverse()
    a = run(d)
    b = run()
    assert a["canonical_asset_axis"] == b["canonical_asset_axis"]
    assert selected(a) == selected(b)
    assert (
        a["prior_support"]["sample_covariance_fraction_squared"]
        == b["prior_support"]["sample_covariance_fraction_squared"]
    )


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(classification="actual_signed_account"),
        lambda d: d["assets"][0].update(id="ACTUAL_ASSET"),
        lambda d: d["assets"][0]["borrow"].update(status="unknown", maximum_short_weight_bps=1),
        lambda d: d["assets"][0]["borrow"].update(source_at="2026-01-08T00:00:00Z"),
        lambda d: d["assets"][0]["borrow"].update(receipt_sha256="wrong"),
        lambda d: d["mandate"].update(observed_at=d["decision_at"]),
        lambda d: d["mandate"].update(effective_at="2026-01-09T00:00:00Z"),
        lambda d: d["mandate"].update(grid_step_bps=3333),
        lambda d: d["mandate"].update(debt_grid_bps=[2500, 5000]),
        lambda d: d["mandate"].update(debt_grid_bps=[0, 2500, 2500]),
        lambda d: d["mandate"].update(maximum_debt_bps=1000),
        lambda d: d["mandate"].update(net_min_bps=2000, net_max_bps=0),
        lambda d: d["prior"]["rows"].pop(),
        lambda d: d["prior"]["rows"][0].update(start_at="2026-01-01T00:01:00Z"),
        lambda d: d["prior"]["rows"][0].update(observed_at="2025-12-31T00:00:00Z"),
        lambda d: d["prior"]["rows"][-1].update(observed_at=d["decision_at"]),
        lambda d: d["prior"]["rows"][0]["returns_bps"].pop("FICT_C"),
        lambda d: d["prior"]["rows"][0]["returns_bps"].update(FICT_A=-10000),
        lambda d: d["prior"].update(max_end_to_decision_seconds=1),
        lambda d: d["carry"]["borrow_period_rate_bps"].update(FICT_A=-1),
        lambda d: d["reference"]["weights_bps"].update(FICT_A=True),
    ],
)
def test_hostile_clocks_complete_support_and_mandate_contract(mutate):
    d = data()
    mutate(d)
    with pytest.raises(ValueError):
        run(d)


def test_native_cli_repeat_and_markdown():
    cli = ROOT / "scripts/audit_signed_target_grid.py"
    arg = [sys.executable, str(cli), "--input", str(FIXTURE)]
    a = subprocess.run(arg, check=True, capture_output=True).stdout
    b = subprocess.run(arg, check=True, capture_output=True).stdout
    assert a == b and json.loads(a) == run()
    assert json.loads(a)["receipt_sha256"] == "55917cfe066933cd5b7ac18f32760b6beeb1c6ae984d9a15b7abdf82d256854e"
    md = subprocess.run(arg + ["--format", "markdown"], check=True, capture_output=True, text=True).stdout
    assert "Fictional" in md and "never spendable" in md and "Long-only subset" in md
    assert "Signed sample variance contributions" in md and "post-selection stress" in md


def test_post_selection_stress_catches_funding_break_without_reoptimizing():
    r = run()
    t = selected(r)
    s = t["separate_B21_normalized_book_witness"]["post_selection_stress_diagnostics"][0]
    assert f(s["equity_nav_minor"]) == 6250
    assert f(s["long_market_value_minor"]) == 6000
    assert f(s["short_marked_liability_minor"]) == 9750
    assert f(s["gross_risky_exposure_to_equity"]) == Fraction(63, 25)
    assert f(s["net_risky_exposure_to_equity"]) == Fraction(-3, 5)
    assert f(s["debt_principal_to_equity"]) == Fraction(2, 5)
    assert f(s["eligible_collateral_minor"]) == Fraction(17625, 2)
    assert f(s["required_collateral_minor"]) == 14625
    assert f(s["collateral_shortfall_minor"]) == Fraction(11625, 2)
    assert f(s["free_cash_available_minor"]) == 1250
    assert s["hypothetical_cash_only_call"]["required_new_cash_minor"] == 7750
    assert s["hypothetical_cash_only_call"]["free_cash_gap_minor"] == 6500
    assert s["hypothetical_cash_only_call"]["cash_or_collateral_moved"] is False
    assert s["overall_status"] == "stipulated_limit_breached"
    d = data()
    d["stress_diagnostics"][0]["mark_shocks_bps"].update(FICT_A=10000, FICT_B=-9000)
    u = selected(run(d))
    assert u["weights_bps"] == t["weights_bps"] and u["prior_period_variance"] == t["prior_period_variance"]
    adverse = u["separate_B21_normalized_book_witness"]["post_selection_stress_diagnostics"][0]
    assert f(adverse["equity_nav_minor"]) == -4250
    assert adverse["gross_risky_exposure_to_equity"] is None
    assert adverse["net_risky_exposure_to_equity"] is None
    assert adverse["overall_status"] == "stipulated_limit_breached"


def test_future_or_incomplete_stress_is_rejected():
    d = data()
    d["stress_diagnostics"][0]["observed_at"] = d["decision_at"]
    with pytest.raises(ValueError, match="strictly prior stipulated stress"):
        run(d)
    d = data()
    d["stress_diagnostics"][0]["mark_shocks_bps"].pop("FICT_C")
    with pytest.raises(ValueError):
        run(d)


def test_signed_components_can_offset_and_reconcile_exactly():
    t = selected(run())
    # A variance 10560 bp², B variance 9100 bp², covariance 9800 bp².
    a = Fraction(-3, 4) * (-Fraction(3, 4) * 10560 + Fraction(3, 4) * 9800) / 10000**2
    b = Fraction(3, 4) * (-Fraction(3, 4) * 9800 + Fraction(3, 4) * 9100) / 10000**2
    assert f(t["signed_component_variance"]["FICT_A"]) == a
    assert f(t["signed_component_variance"]["FICT_B"]) == b
    assert a > 0 > b
    assert a + b == f(t["prior_period_variance"])
    assert f(t["signed_variance_shares"]["FICT_A"]) == Fraction(38, 3)
    assert f(t["signed_variance_shares"]["FICT_B"]) == Fraction(-35, 3)
    assert sum(f(v) for v in t["signed_variance_shares"].values()) == 1
    r = run()["enumeration"]
    assert sum(r["feasible_count_by_stipulated_debt_bps"].values()) == 8
    assert r["feasible_count_by_stipulated_debt_bps"]["0"] == 0


def test_zero_risk_share_undefined_even_with_feasible_cash_target():
    d = data()
    d["mandate"].update(gross_min_bps=0, gross_max_bps=0, net_min_bps=0, net_max_bps=0)
    t = selected(run(d))
    assert f(t["prior_period_variance"]) == 0
    assert t["signed_variance_shares"] is None
    assert all(f(x) == 0 for x in t["signed_component_variance"].values())


def test_net_short_signed_target_and_gross_distinct_no_debt_needed():
    d = data()
    d["mandate"].update(
        gross_min_bps=10000,
        gross_max_bps=10000,
        net_min_bps=-5000,
        net_max_bps=-5000,
        maximum_debt_bps=0,
        debt_grid_bps=[0],
    )
    t = selected(run(d))
    assert t["net_bps"] == -5000 and t["gross_bps"] == 10000
    assert t["long_bps"] == 2500 and t["short_liability_bps"] == 7500
    assert t["restricted_short_proceeds_bps"] == 7500
    assert t["minimum_posted_collateral_bps"] == 3750
    assert t["free_cash_bps"] == 3750
    assert t["debt_principal_bps"] == 0
    assert t["separate_B21_normalized_book_witness"]["base_B21_stipulated_constraints_within"]


def test_constrained_long_only_subset_is_research_comparator_not_modification():
    d = data()
    d["mandate"].update(
        gross_min_bps=10000,
        gross_max_bps=10000,
        net_min_bps=10000,
        net_max_bps=10000,
        minimum_free_cash_bps=0,
        maximum_debt_bps=0,
        debt_grid_bps=[0],
    )
    r = run(d)
    assert r["enumeration"]["long_only_feasible_count"] == r["enumeration"]["feasible_count"] > 0
    assert selected(r) == r["minimum_prior_variance_long_only_subset_same_mandate"]
    t = selected(r)
    assert all(w >= 0 for w in t["weights_bps"].values())
    assert (
        t["short_liability_bps"]
        == t["restricted_short_proceeds_bps"]
        == t["minimum_posted_collateral_bps"]
        == 0
    )


def test_large_cartesian_candidate_bound_checked_without_partial_enumeration():
    d = data()
    d["mandate"]["grid_step_bps"] = 1
    r = run(d)
    assert r["enumeration"]["declared_grid_candidate_count"] > 10**10
    assert r["enumeration"]["enumerated_count"] == 0
    assert r["status"] == "withheld_grid_above_declared_bound"
    assert selected(r) is None


@pytest.mark.parametrize("seed", [7, 23, 61, 101])
def test_independent_fraction_brute_force_multiple_fixed_generated_books(seed):
    import random

    rng = random.Random(seed)
    d = data()
    p = d["mandate"]
    p.update(
        gross_min_bps=5000,
        gross_max_bps=15000,
        net_min_bps=-2500,
        net_max_bps=2500,
        minimum_free_cash_bps=rng.choice([0, 1000, 2500]),
        short_collateral_ratio_bps=rng.choice([10000, 12501, 15000]),
        restricted_proceeds_eligible_bps=rng.choice([5000, 10000]),
        posted_collateral_eligible_bps=rng.choice([5000, 8000, 10000]),
    )
    for row in d["prior"]["rows"]:
        row["returns_bps"] = {k: rng.randrange(-300, 301) for k in ("FICT_A", "FICT_B", "FICT_C")}
    rows = [tuple(x["returns_bps"][k] for k in ("FICT_A", "FICT_B", "FICT_C")) for x in d["prior"]["rows"]]
    possibilities = []
    for w in itertools.product(range(-7500, 7501, 2500), range(-7500, 7501, 2500), [0, 2500]):
        L = sum(max(0, x) for x in w)
        S = sum(max(0, -x) for x in w)
        if (
            not p["gross_min_bps"] <= L + S <= p["gross_max_bps"]
            or not p["net_min_bps"] <= L - S <= p["net_max_bps"]
        ):
            continue
        required = Fraction(S * p["short_collateral_ratio_bps"], 10000)
        eligible = Fraction(S * p["restricted_proceeds_eligible_bps"], 10000)
        raw = max(Fraction(0), required - eligible) / Fraction(p["posted_collateral_eligible_bps"], 10000)
        posted = -(-raw.numerator // raw.denominator)
        for debt in p["debt_grid_bps"]:
            if 10000 + debt - L - posted < p["minimum_free_cash_bps"]:
                continue
            path = [sum(Fraction(a * b, 10000**2) for a, b in zip(w, row, strict=True)) for row in rows]
            mean = sum(path) / len(path)
            variance = sum((x - mean) ** 2 for x in path) / (len(path) - 1)
            possibilities.append((variance, debt, L + S, w))
    report = run(d)
    assert report["enumeration"]["feasible_count"] == len(possibilities)
    if not possibilities:
        assert selected(report) is None
    else:
        t = selected(report)
        assert min(possibilities) == (
            f(t["prior_period_variance"]),
            t["debt_principal_bps"],
            t["gross_bps"],
            tuple(t["weights_bps"].values()),
        )
        assert max(p[0] for p in possibilities) == f(
            report["enumeration"]["maximum_feasible_prior_period_variance"]
        )
