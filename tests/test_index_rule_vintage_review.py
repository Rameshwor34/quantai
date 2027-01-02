from datetime import date, datetime
from fractions import Fraction
from itertools import product

import pytest

from quantai.research.index_rule_vintage_review import (
    RESTRICTION,
    REVERSAL,
    REVIEW_END,
    OrdinaryCandidate,
    documentary_addition_status,
    fixed_cohort_change,
    interval_segments,
    ordinary_dimension,
    vintage,
)


@pytest.mark.parametrize("family", ["SP1500", "SP500", "SP400", "SP600"])
def test_rule_boundaries_and_no_extrapolation(family):
    assert vintage(family, date(2017, 7, 30)) is None
    assert vintage(family, RESTRICTION) == "2017_restriction"
    assert vintage(family, date(2023, 4, 16)) == "2017_restriction"
    assert vintage(family, REVERSAL) == "2023_reversal"
    assert vintage(family, REVIEW_END) == "2023_reversal"
    assert vintage(family, date(2023, 9, 19)) is None


@pytest.mark.parametrize("family", ["SP500_EQUAL_WEIGHT", "SP_TOTAL_MARKET", "SP_GLOBAL_BMI", "UNKNOWN"])
def test_no_transfer_to_unreviewed_index(family):
    assert vintage(family, REVERSAL) is None


@pytest.mark.parametrize(("structure", "tracking", "pre", "post"), [
    ("single", False, True, True), ("multiple", False, False, True),
    ("single", True, False, False), ("multiple", True, False, False),
    ("unknown", False, None, True), ("unknown", True, False, False),
    ("single", None, None, None), ("multiple", None, False, None),
    ("unknown", None, None, None),
])
def test_ordinary_dimension_only(structure, tracking, pre, post):
    for d, expected in ((date(2023, 4, 16), pre), (REVERSAL, post)):
        x = ordinary_dimension("SP500", d, path="outside_candidate", structure=structure,
                               tracking=tracking)
        assert x["ordinary_share_dimension_pass"] is expected
        assert x["actual_index_membership"] is None
        assert x["ordinary_full_eligibility"] is None
        assert x["actual_receipt_utc"] is x["actual_publication_utc"] is None
        assert x["boundary_day_clock_unresolved"] == (d == REVERSAL)


@pytest.mark.parametrize("path", ["incumbent_2017", "component_migration", "spinoff",
                                  "mandatory_new_class", "unknown"])
@pytest.mark.parametrize("day", [RESTRICTION, REVERSAL])
def test_no_outside_rule_imposed_on_special_paths(path, day):
    x = ordinary_dimension("SP500", day, path=path, structure="multiple", tracking=False)
    assert x["ordinary_share_dimension_pass"] is None
    assert x["actual_index_membership"] is None


def test_interval_split_all_documentary_boundaries():
    x = interval_segments("SP500", date(2017, 7, 30), date(2023, 9, 19))
    assert [r["vintage"] for r in x["segments"]] == [None, "2017_restriction", "2023_reversal", None]
    assert x["segments"][1]["from"] == "2017-07-31" and x["segments"][1]["through"] == "2023-04-16"
    assert x["segments"][2]["from"] == "2023-04-17" and x["segments"][2]["through"] == "2023-09-18"
    assert not x["single_reviewed_share_rule"] and x["actual_benchmark_return_comparable"] is None


def test_same_share_rule_not_return_comparability():
    x = interval_segments("SP500", date(2023, 4, 18), date(2023, 4, 19))
    assert x["single_reviewed_share_rule"] and x["actual_benchmark_return_comparable"] is None


def test_unreviewed_index_interval():
    assert not interval_segments("UNREVIEWED", RESTRICTION, REVERSAL)["single_reviewed_share_rule"]


@pytest.mark.parametrize("bad", [None, "2023-04-17", datetime(2023, 4, 17)])
def test_exact_date_type_not_fictitious_instant(bad):
    with pytest.raises(ValueError):
        vintage("SP500", bad)


def create_cohort():
    return (OrdinaryCandidate("SINGLE", "single", False, "0.30"),
            OrdinaryCandidate("MULTIPLE", "multiple", False, "0.35"),
            OrdinaryCandidate("TRACK", "multiple", True, "0.10"),
            OrdinaryCandidate("UNKNOWN_CLASS", "unknown", False, "0.15"),
            OrdinaryCandidate("UNKNOWN_TRACK", "multiple", None, "0.10"))


def test_fixed_cohort_all_shared_states_exact_oracle():
    x = fixed_cohort_change(create_cohort())
    states = [(Fraction("0.3") + Fraction("0.15") * single,
               Fraction("0.8") + Fraction("0.1") * not_tracking)
              for single, not_tracking in product((0, 1), repeat=2)]
    assert x["before_bounds"] == ["3/10", "9/20"]
    assert x["after_bounds"] == ["4/5", "9/10"]
    assert x["paired_change_bounds"] == [
        str(min(b - a for a, b in states)), str(max(b - a for a, b in states))]
    assert x["membership_change"] is x["financial_attribution"] is None


def test_paired_unknown_tracking_single_class_no_change():
    # Unknown tracking is persistent across methodologies. Independent
    # subtraction of marginal ranges would spuriously allow ±100 points.
    x = fixed_cohort_change((OrdinaryCandidate("ONE", "single", None, "1"),))
    assert x["before_bounds"] == x["after_bounds"] == ["0", "1"]
    assert x["paired_change_bounds"] == ["0", "0"]


@pytest.mark.parametrize("cohort", [
    (),
    (OrdinaryCandidate("X", "single", False, "0.5"),),
    (OrdinaryCandidate("X", "single", False, "0.5"), OrdinaryCandidate("X", "multiple", False, "0.5")),
])
def test_invalid_fixed_cohort(cohort):
    with pytest.raises(ValueError):
        fixed_cohort_change(cohort)


@pytest.mark.parametrize("weight", ["0", "-0.1", "1.01", "0.0000000000001", 0.5, "NaN"])
def test_weight_is_exact_positive_fraction(weight):
    with pytest.raises(ValueError):
        OrdinaryCandidate("X", "single", False, weight)


@pytest.mark.parametrize(("day", "status"), [
    (date(2023, 8, 31), "notice_not_yet_dated"),
    (date(2023, 9, 1), "announcement_day_intraday_order_unknown"),
    (date(2023, 9, 15), "announced_future_addition_not_actual_membership"),
    (date(2023, 9, 18), "scheduled_date_reached_actual_membership_unverified"),
    (date(2023, 9, 20), "scheduled_date_reached_actual_membership_unverified"),
])
def test_announcement_not_membership(day, status):
    assert documentary_addition_status(date(2023, 9, 1), date(2023, 9, 18), day) == status


def test_date_order_guard():
    with pytest.raises(ValueError):
        documentary_addition_status(REVERSAL, RESTRICTION, REVERSAL)
    with pytest.raises(ValueError):
        interval_segments("SP500", REVERSAL, RESTRICTION)
