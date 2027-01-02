"""Generated weights, exact rational bounds, independent LP oracle."""

import hashlib
import json
from fractions import Fraction as F

import pytest
from scipy.optimize import linprog

from quantai.research import h10_weight_rounding_sensitivity as m


def generated():
    old_names, new_names = m.COMMON + m.OLD_ONLY, m.COMMON + m.NEW_ONLY

    def weight(names, x):
        return 39 if x in names[:13] else 38 if x in names else None

    return {
        "schema": m.SCHEMA,
        "mode": "generated_only",
        "source": m.SOURCE,
        "source_pdf": m.PDF,
        "table": 2,
        "old_basis_year": 2016,
        "new_basis_year": 2017,
        "rows": [
            {
                "economy": name,
                "old_tenth_pp": weight(old_names, name),
                "new_tenth_pp": weight(new_names, name),
            }
            for name in m.AXIS
        ],
    }


def raw_doc(doc):
    raw = json.dumps(doc).encode()
    return raw, hashlib.sha256(raw).hexdigest()


def test_exact_feasible_weight_mass_and_invariant_uniform_shock():
    raw, pin = raw_doc(generated())
    r = m.audit(raw, pin, generated=True)
    for name in ("old_feasible_point", "new_feasible_point"):
        assert sum(map(F, r[name].values())) == 1
    assert r["old_displayed_weight_sum_unit"] == r["new_displayed_weight_sum_unit"] == "1001/1000"
    assert (
        r["old_member_count"],
        r["new_member_count"],
        r["common_member_count"],
        r["union_member_count"],
    ) == (26, 26, 25, 27)
    x = r["scenarios"][0]
    assert all(
        x[k] == "100" for k in ("old_min_log_bp", "old_max_log_bp", "new_min_log_bp", "new_max_log_bp")
    )
    assert x["difference_min_log_bp"] == x["difference_max_log_bp"] == "0"
    assert not r["actual_fx_movements_used"] and not r["realized_return_established"]
    assert not r["causal_methodology_attribution_established"]


def test_lp_oracle_matches_every_scenario_and_both_versions():
    raw, pin = raw_doc(generated())
    old, new = m.parse(raw, pin, generated=True)
    r = m.audit(raw, pin, generated=True)
    for cell, shock in zip(r["scenarios"], m.scenarios().values(), strict=True):
        c = [float(shock[k]) for k in m.AXIS]
        for label, weights in (("old", old), ("new", new)):
            lo, hi, _ = m.feasible(weights)
            bounds = [(float(lo[k]), float(hi[k])) for k in m.AXIS]
            for direction, key in [(1, "min"), (-1, "max")]:
                result = linprog(
                    [direction * x for x in c], A_eq=[[1] * len(c)], b_eq=[1], bounds=bounds, method="highs"
                )
                assert result.success
                assert direction * result.fun == pytest.approx(
                    float(F(cell[f"{label}_{key}_log_bp"])), abs=1e-9
                )
        assert F(cell["difference_min_log_bp"]) == F(cell["new_min_log_bp"]) - F(cell["old_max_log_bp"])
        assert F(cell["difference_max_log_bp"]) == F(cell["new_max_log_bp"]) - F(cell["old_min_log_bp"])
        assert sum(
            F(cell[k])
            for k in (
                "membership_addition_contribution_log_bp",
                "membership_removal_contribution_log_bp",
                "common_reweight_contribution_log_bp",
            )
        ) == F(cell["new_minus_old_feasible_point_log_bp"])


def test_new_removed_and_neither_are_not_missing_imputations():
    r = m.audit(*raw_doc(generated()), generated=True)
    cells = {x["scenario"]: x for x in r["scenarios"]}
    assert cells["vietnam_only"]["old_min_log_bp"] == "0"
    assert F(cells["vietnam_only"]["difference_min_log_bp"]) > 0
    assert cells["venezuela_only"]["new_max_log_bp"] == "0"
    assert F(cells["venezuela_only"]["difference_max_log_bp"]) < 0
    assert all(r["old_feasible_point"][k] == r["new_feasible_point"][k] == "0" for k in m.NEITHER)


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "duplicate",
        "member_blank",
        "nonmember_filled",
        "infeasible",
        "source",
        "basis",
        "bad_type",
        "extra",
    ],
)
def test_invalid_input_fails(case):
    x = generated()
    if case == "missing":
        x["rows"].pop()
    elif case == "duplicate":
        x["rows"][1]["economy"] = x["rows"][0]["economy"]
    elif case == "member_blank":
        x["rows"][0]["old_tenth_pp"] = None
    elif case == "nonmember_filled":
        x["rows"][-1]["new_tenth_pp"] = 0
    elif case == "infeasible":
        x["rows"][0]["old_tenth_pp"] = 100
    elif case == "source":
        x["source"] = "https://example.invalid/"
    elif case == "basis":
        x["new_basis_year"] = 2016
    elif case == "bad_type":
        x["rows"][0]["new_tenth_pp"] = True
    else:
        x["rows"][0]["price"] = 3
    with pytest.raises(ValueError):
        m.audit(*raw_doc(x), generated=True)


def test_pin_mode_and_no_raw_fields_in_default():
    raw, pin = raw_doc(generated())
    with pytest.raises(ValueError, match="pin"):
        m.audit(raw + b" ", pin, generated=True)
    with pytest.raises(ValueError, match="identity"):
        m.audit(raw, pin)
    r = m.audit(raw, pin, generated=True)
    summary = m.redacted(r, json.dumps(r).encode())
    assert not summary["commercial_rights_certified"]
    assert "scenarios" not in summary and "old_feasible_point" not in summary


def test_tight_box_checks_and_extrema():
    raw = {"one": F(1, 2), "two": F(1, 2), "not_member": None}
    lo, hi, point = m.feasible(raw)
    assert sum(point.values()) == 1
    shocks = {"one": F(100), "two": F(-100), "not_member": F(900)}
    low, wlow = m.extrema(lo, hi, shocks, maximize=False)
    high, whigh = m.extrema(lo, hi, shocks, maximize=True)
    assert low == F(-1, 10) and high == F(1, 10)
    assert wlow["not_member"] == whigh["not_member"] == 0
    with pytest.raises(ValueError):
        m.feasible({"one": F(1, 100)})
    with pytest.raises(ValueError):
        m.extrema(lo, hi, {"one": F(0)}, maximize=False)
