from fractions import Fraction as F

import pytest

from quantai.research.election_merger_review import (
    aggregate_cash_election,
    approximate_consideration,
    conditional_excluded_weight,
)


def aggregate(**changes):
    # Fictional counts with intentionally approximate issuer fraction.
    args = dict(requested_approx=300, accepted=200, cash_per_share=F(12),
                reported_approx_fraction=F("0.67"), aggregate_payable=F(2400))
    return aggregate_cash_election(**(args | changes))


def test_aggregate_accepted_vs_approximate_reported_factor():
    x = aggregate()
    assert x["aggregate_payable"] == 2400
    assert x["arithmetic_fraction_from_approx_count"] == F(2, 3)
    assert x["published_fraction_times_approx_count_less_accepted"] == 1
    assert x["oversubscribed"] and not x["account_allocation_certified"]
    assert x["actual_account_settlement"] is None


@pytest.mark.parametrize("change", [
    {"accepted": 301}, {"aggregate_payable": F(2399)}, {"requested_approx": 0},
    {"reported_approx_fraction": F(2)}, {"cash_per_share": 12.0},
])
def test_aggregate_fail_closed(change):
    with pytest.raises(ValueError):
        aggregate(**change)


def consideration(**change):
    args = dict(cash_per_old_share=F(12), successor_share_ratio=F(2), election="cash",
                cash_fraction=F(2, 3), successor_mark=F(8))
    return approximate_consideration(**(args | change))


def test_mixed_proration_not_last_price_exit_or_settlement():
    x = consideration()
    assert x["cash_entitlement_per_old_share"] == 8
    assert x["successor_entitlement_per_old_share"] == F(2, 3)
    assert x["conditional_value_per_old_share"] == F(40, 3)
    assert x["settled_cash"] is None and x["settled_successor_shares"] is None


@pytest.mark.parametrize("election", ["stock", "no_election"])
def test_default_stock_not_cash(election):
    x = consideration(election=election, cash_fraction=None, successor_mark=None)
    assert x["cash_entitlement_per_old_share"] == 0
    assert x["successor_entitlement_per_old_share"] == 2
    assert x["conditional_value_per_old_share"] is None


def test_unknown_withholds_all_entitlement_values():
    x = consideration(election="unknown", cash_fraction=None)
    assert x["conditional_value_per_old_share"] is None
    assert x["cash_entitlement_per_old_share"] is None


@pytest.mark.parametrize("change", [
    {"cash_fraction": None}, {"cash_fraction": F(-1)}, {"election": "stock"},
    {"election": "unknown"}, {"successor_mark": F(-1)}, {"successor_share_ratio": F(0)},
])
def test_missing_or_conflicting_election_refused(change):
    with pytest.raises(ValueError):
        consideration(**change)


def test_conditional_nav_contribution_is_fraction_not_rescaled_survivors():
    x = conditional_excluded_weight(old_reference_price=F(10), conditional_entitlement_value=F(8),
                                    opening_weight=F("0.01"))
    assert x["conditional_opening_nav_contribution"] == F("-0.002")
    assert x["actual_opening_weight"] is None
    assert x["actual_realized_return"] is None


def test_no_full_cash_assumption_when_successor_unpriced():
    assert consideration(successor_mark=None)["conditional_value_per_old_share"] is None
    assert consideration(cash_fraction=F(1), successor_mark=None)["conditional_value_per_old_share"] == 12


def test_actual_manual_source_review_keeps_missing_evidence_null():
    from scripts.audit_paramount_election_review import review

    x = review()
    assert x["class_b"]["aggregate_payable"] == "4288338180"
    assert x["class_b"]["published_fraction_times_approx_count_less_accepted"] != "0"
    assert x["class_a_approx_count_cash_residual"] == "-867/100"
    assert x["actual_return"] is None and x["actual_successor_mark"] is None
    assert x["actual_opening_weight"] is None and x["actual_historical_price_feed_receipt"] is None
    assert len(x["conditional_only"]) == 12
