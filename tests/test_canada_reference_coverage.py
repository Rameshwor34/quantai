from datetime import date
from fractions import Fraction

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research.canada_reference_coverage import changes, date_panel, failure, valid_fx

A, B, C, D = (date(2025, 1, d) for d in range(1, 5))


def ref(day, cad=Fraction(3, 2), usd=Fraction(5, 4)):
    return ReferenceRow(day, {"USD": usd, "CAD": cad})


def quotes(two=2, ten=10):
    return {"2 Yr": two, "10 Yr": ten}


@pytest.mark.parametrize("cad,usd,yes", [(Fraction(3, 2), Fraction(5, 4), True),
                                          (None, Fraction(1), False),
                                          (Fraction(1), None, False), (None, None, False)])
def test_fx_leg(cad, usd, yes):
    assert valid_fx(ref(A, cad, usd)) is yes


def test_fx_reciprocal_integrity():
    with pytest.raises(ValueError):
        valid_fx(ref(A, Fraction(-1), Fraction(1)))


def test_changes_are_exact_prior_calendar_not_previous_report():
    observed, unknown = changes({A: 100, B: 200, D: 300}, A, D)
    assert observed == {B}
    assert unknown == 2


def test_boundary_prior_calendar_allowed_for_change_classification():
    assert changes({A: 1, B: 2}, B, B) == ({B}, 0)


def test_same_value_not_event():
    assert changes({A: 1, B: 1}, B, B) == (set(), 0)


def test_gap_no_assumed_change():
    assert changes({A: 1, C: 9}, C, C) == (set(), 1)


def test_exact_label_union_partitions():
    x = date_panel({A: 1, B: 1, C: 1}, {A: 1, B: 1}, {A: quotes(), B: quotes(None), C: quotes()},
                   {A: ref(A), B: ref(B), D: ref(D)}, A, D)
    assert x["label_union"] == 4
    assert x["joint_complete"] == 1
    assert sum(x["union_missingness_partition"].values()) == 4
    assert x["union_missingness_partition"] == {
        "Treasury_complete|FX_complete|both_policy": 1, "Treasury_incomplete|FX_complete|both_policy": 1,
        "Treasury_complete|FX_absent|one_policy": 1, "Treasury_absent|FX_complete|no_policy": 1}
    assert x["actual_historical_as_issued_support"] == 0


def test_events_and_pair_support_are_not_returns():
    x = date_panel({A: 1, B: 2, C: 3}, {A: 1, B: 2, C: 2},
                   {A: quotes(), B: quotes(), C: quotes()}, {A: ref(A), B: ref(B), C: ref(C)}, A, C)
    assert x["policy_change_label_support"]["both_observed"] == {
        "observed_change_labels": 1, "both_policy_changes_ascertainable": 1,
        "exact_joint_same_date": 1, "exact_joint_same_and_previous_calendar_day": 1}
    assert x["policy_change_label_support"]["US_observed_only"]["observed_change_labels"] == 1
    assert x["policy_change_label_support"]["Canada_observed_only"]["observed_change_labels"] == 0


def test_observed_only_may_mean_other_unknown():
    x = date_panel({A: 1, B: 2, C: 3}, {B: 2, C: 2}, {B: quotes(), C: quotes()},
                   {B: ref(B), C: ref(C)}, A, C)
    r = x["policy_change_label_support"]["US_observed_only"]
    assert r["observed_change_labels"] == 2
    assert r["both_policy_changes_ascertainable"] == 1
    assert r["exact_joint_same_date"] == 2
    assert r["exact_joint_same_and_previous_calendar_day"] == 1


def test_policy_change_bounds():
    x = date_panel({A: 1, B: 2}, {A: 2, B: 2}, {A: quotes(), B: quotes()},
                   {A: ref(A), B: ref(B)}, B, B)
    assert x["joint_complete"] == 1
    assert x["policy_change_label_support"]["US_observed_only"]["exact_joint_same_and_previous_calendar_day"] == 0


def test_null_tenor_and_missing_fx_remain_distinct():
    x = date_panel({A: 0, B: 0}, {A: 0, B: 0}, {A: quotes(None), B: quotes()},
                   {A: ref(A), B: ref(B, cad=None)}, A, B)
    assert x["joint_complete"] == 0
    assert x["latest_joint_label"] is None
    assert x["Treasury_selected_tenors_complete"] == 1
    assert x["ECB_USD_CAD_exact_cross_complete"] == 1


def test_invalid_window():
    with pytest.raises(ValueError):
        date_panel({}, {}, {}, {}, B, A)


@pytest.mark.parametrize("raw", [b"", b'{"status":200}', b"x" * 323])
def test_fake_or_tampered_source(raw):
    with pytest.raises(ValueError):
        failure(raw)
