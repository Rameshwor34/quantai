from datetime import date, datetime
from fractions import Fraction

import pytest

from quantai.research.reit_reported_distribution_review import (
    TaxAllocation,
    amount,
    compare_noncash_quote_measure,
    compare_tax_allocations,
    distribution_media_review,
    documented_classification_at,
)

REALTY_COMMON="CUSIP-756109104"


def allocation(**kw):
    return TaxAllocation(**(dict(security_id=REALTY_COMMON,year=2021,document_day=date(2022,1,28),
                                  gross_reported="4.8927123",ordinary="1.5146899",
                                  capital_gain="0.0854609",nondividend="3.2925615",
                                  section1250="0.0649153",section897="0.0854609")|kw))


def test_primary_buckets_reconcile_and_subset_overlap_not_additive():
    a=allocation()
    assert sum(a.primary()[k] for k in ("ordinary","capital_gain","nondividend"))==a.primary()["gross_reported"]
    assert amount(a.section1250)+amount(a.section897)>a.primary()["capital_gain"]  # overlapping subfields
    assert a.primary()["gross_reported"]==Fraction("4.8927123")


@pytest.mark.parametrize("kw", [{"ordinary":"1.5146900"},{"gross_reported":"0"},{"section1250":"0.09"},
                               {"section897":"0.09"},{"qualified":"1.6"},{"section199a":"2"},
                               {"document_day":date(2021,12,31)},{"document_day":datetime(2022,1,28)},
                               {"year":True}])
def test_invalid_primary_subfield_or_document_date_rejected(kw):
    with pytest.raises(ValueError):
        allocation(**kw)


@pytest.mark.parametrize("v",[-1,1,False,"-0.1","1.123456789","NaN","1e2","01.00"])
def test_exact_nonnegative_per_share_decimal(v):
    with pytest.raises(ValueError):
        amount(v)


def test_actual_same_day_source_precision_conflict_retained():
    a=allocation()
    b=allocation(ordinary="1.5146900",nondividend="3.2925614",section1250="0.0649155")
    result=compare_tax_allocations(a,b)
    assert result["signed_differences"]["ordinary"]=="1/10000000"
    assert result["signed_differences"]["nondividend"]=="-1/10000000"
    assert result["signed_differences"]["section1250"]=="1/5000000"
    assert result["signed_differences"]["gross_reported"]=="0"
    assert result["authoritative_record_selection"] is None


def test_unknown_nested_fields_not_assumed_zero():
    a=allocation()
    b=allocation(section1250=None,section199a="1.5146899")
    r=compare_tax_allocations(a,b)
    assert "section1250" in r["unpaired_fields"] and "section199a" in r["unpaired_fields"]
    assert "section1250" not in r["signed_differences"]


@pytest.mark.parametrize("other",[allocation(security_id="CUSIP-84860W300"),
                                  allocation(security_id="CUSIP-756109880"),
                                  allocation(year=2020)])
def test_distinct_year_or_security_no_identity_splice(other):
    with pytest.raises(ValueError):
        compare_tax_allocations(allocation(),other)


@pytest.mark.parametrize(("label","expected"),[
    (date(2021,12,31),"document_dated_later_than_evaluation"),
    (date(2022,1,28),"same_day_publication_order_unknown"),
    (date(2022,1,29),"retrospective_document_precedes_label_not_actual_receipt"),
])
def test_document_not_retroactively_available(label,expected):
    x=documented_classification_at(allocation(),label)
    assert x["status"]==expected
    assert x["actual_historical_strategy_availability_verified"] is False
    assert x["actual_tax_liability"] is None
    assert (x["retrospective_primary_classification"] is not None)==(label>date(2022,1,28))


def media(**kw):
    return distribution_media_review(**(dict(allocation=allocation(),paid_cash_per_share="2.8330",
        distinct_reported_noncash_value_per_share="2.0597123",opening_payable_per_share=None,
        closing_payable_per_share=None,hypothetical_fixed_units=100)|kw))


def test_noncash_tax_distribution_not_paid_cash():
    x=media()
    assert x["hypothetical_paid_cash"]=="2833/10"
    assert Fraction(x["hypothetical_reported_tax_measure_not_cash"])==Fraction("489.27123")
    assert x["complete_media_partition_matches"] is True
    assert x["actual_cash_receipt"] is x["actual_total_return"] is x["cash_only_tax_split"] is None


def test_missing_or_mismatched_noncash_does_not_become_verified_media():
    assert media(distinct_reported_noncash_value_per_share=None)["complete_media_partition_matches"] is None
    assert media(distinct_reported_noncash_value_per_share="2.060")["complete_media_partition_matches"] is False


def test_year_end_payable_separate_from_cash_and_tax_measure():
    a=TaxAllocation(REALTY_COMMON,2024,date(2025,1,28),"3.1255","2.1759803","0","0.9495197")
    x=media(allocation=a,paid_cash_per_share="3.1255",distinct_reported_noncash_value_per_share=None,
            opening_payable_per_share="0.2565",closing_payable_per_share="0.2640")
    assert Fraction(x["issuer_paid_cash_per_share"])==Fraction("3.1255")
    assert Fraction(x["hypothetical_cash_plus_change_in_payable_not_actual_declarations"])==Fraction("3.133")
    assert Fraction(x["known_closing_payable_per_share_not_paid_this_year"])==Fraction("0.264")
    assert x["complete_media_partition_matches"] is None


def test_quote_reference_measure_discrepancy_not_cash_fraction_or_tax_basis():
    x=compare_noncash_quote_measure(ratio=Fraction(1,10),issuer_reference_per_child="20.6272",
                                   reported_measure_per_parent="2.0597123")
    assert Fraction(x["conditional_ratio_times_child_reference"])==Fraction("2.06272")
    assert Fraction(x["reported_minus_conditional_reference"])==Fraction("-0.0030077")
    assert x["actual_fractional_cash"] is x["actual_market_return"] is x["authoritative_reconciliation"] is None


@pytest.mark.parametrize("units",[0,-1,True,1.5,1000001])
def test_fixed_hypothetical_units_are_explicit(units):
    with pytest.raises(ValueError):
        media(hypothetical_fixed_units=units)
