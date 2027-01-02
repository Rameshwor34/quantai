from fractions import Fraction

import pytest

from quantai.research.uncleared_swap_collateral_schedule import (
    Collateral,
    Terms,
    pool_review,
    value_asset,
)


def terms(kind="initial", counterparty="financial_end_user", **kw):
    return Terms(kind,counterparty,"USD",True,**kw)


def debt(kind="government_debt", denom="EUR", band="one_to_five", **kw):
    return Collateral(**(dict(id="ASSET",kind=kind,denomination=denom,settlement_value_minor=10000000,
                             eligibility_attested=True,issuer_prohibition_clear=True,maturity_band=band)|kw))


@pytest.mark.parametrize(("kind","band","bps"), [
    ("government_debt","lt_1",50),("government_debt","one_to_five",200),("government_debt","gt_5",400),
    ("corporate_debt","lt_1",100),("corporate_debt","one_to_five",400),("corporate_debt","gt_5",800)])
def test_actual_table_debt_bands_additive_currency_mismatch(kind,band,bps):
    asset=debt(kind=kind,band=band)
    r=value_asset(terms(single_designation_attested=False),asset)
    assert r["asset_haircut_bps"]==bps and r["fx_haircut_bps"]==800
    assert r["total_additive_haircut_bps"]==bps+800
    assert Fraction(r["recognized_value_minor_exact"])==Fraction(10000000*(10000-bps-800),10000)


@pytest.mark.parametrize(("kind","bps"),[("sp500_equity",1500),("sp1500_non_sp500_equity",2500),("gold",1500)])
def test_actual_table_other_conditional_categories(kind,bps):
    asset=Collateral("ASSET",kind,"USD",10000000,True,issuer_prohibition_clear=True if kind!="gold" else None)
    r=value_asset(terms(),asset)
    assert r["total_additive_haircut_bps"]==bps


def test_additive_not_sequential_multiplication():
    r=value_asset(terms(single_designation_attested=False),debt())
    assert r["recognized_value_minor_exact"]=="9000000"
    assert Fraction(10000000)*Fraction(98,100)*Fraction(92,100)==9016000


def test_initial_single_termination_currency_exception_attested():
    x=value_asset(terms(termination_currency="EUR",single_designation_attested=True),debt())
    assert x["total_additive_haircut_bps"]==200
    y=value_asset(terms(termination_currency="GBP",single_designation_attested=True),debt())
    assert y["total_additive_haircut_bps"]==1000
    assert value_asset(terms(),debt())["recognized_value_minor_exact"] is None
    with pytest.raises(ValueError):
        terms(single_designation_attested=True)


def cash(denom,major=None,available=True,**kw):
    return Collateral(**(dict(id="CASH",kind="cash",denomination=denom,settlement_value_minor=10000000,
                             eligibility_attested=True,immediately_available_cash=available,
                             major_currency_attested=major)|kw))


def test_cash_vm_major_currency_exception_vs_initial_haircut():
    a=cash("EUR",True)
    assert value_asset(terms("variation","swap_entity"),a)["total_additive_haircut_bps"]==0
    assert value_asset(terms(single_designation_attested=False),a)["total_additive_haircut_bps"]==800
    assert value_asset(terms("variation","financial_end_user"),a)["total_additive_haircut_bps"]==0
    assert value_asset(terms("variation","swap_entity"),cash("USD"))["total_additive_haircut_bps"]==0


def test_cash_mismatch_initial_termination_cash_exception_not_in_scope():
    a=cash("EUR",True)
    r=value_asset(terms(termination_currency="EUR",single_designation_attested=True),a)
    assert r["recognized_value_minor_exact"] is None


def test_vm_counterparty_non_cash_exclusion_vs_financial_end_user():
    a=debt()
    r=value_asset(terms("variation","swap_entity"),a)
    assert r["status"]=="conditionally_ineligible" and r["recognized_value_minor_exact"]=="0"
    r=value_asset(terms("variation","financial_end_user",termination_currency="EUR",single_designation_attested=True),a)
    assert r["total_additive_haircut_bps"]==1000 # IM exception cannot waive VM noncash mismatch


@pytest.mark.parametrize(("asset","expected"), [
    (cash("EUR",None),"withheld_unknown_or_outside_rule"),(cash("EUR",False),"conditionally_ineligible"),
    (cash("USD",available=None),"withheld_unknown_or_outside_rule"),
    (cash("USD",available=False),"conditionally_ineligible"),
    (debt(eligibility_attested=None),"withheld_unknown_or_outside_rule"),
    (debt(eligibility_attested=False),"conditionally_ineligible"),
    (debt(issuer_prohibition_clear=None),"withheld_unknown_or_outside_rule"),
    (debt(issuer_prohibition_clear=False),"conditionally_ineligible"),
])
def test_no_uncertain_eligibility_or_issuer_treated_as_known(asset,expected):
    assert value_asset(terms(single_designation_attested=False),asset)["status"]==expected


def test_rule_applicability_unknown_no_recognized_amount():
    t=Terms("initial","financial_end_user","USD",None)
    assert value_asset(t,debt())["recognized_value_minor_exact"] is None


def test_conditional_pool_sum_and_shortfall_no_cross_pool_netting():
    t=terms(single_designation_attested=False)
    a=debt(settlement_value_minor=10000000)
    b=cash("USD",settlement_value_minor=1000000)
    p=pool_review(t,(a,b),11000000,scope_complete=True)
    assert p["complete_recognized_value_minor_exact"]=="10000000"
    assert p["conditional_recognized_shortfall_minor_exact"]=="1000000"
    assert p["actual_margin_call"] is p["actual_fx_marks_or_funding"] is None
    assert p["cross_pool_netting"] is False


def test_partial_pool_never_zero_fills_unknown():
    p=pool_review(terms(single_designation_attested=False),(debt(eligibility_attested=None),cash("USD")),20000000,scope_complete=True)
    assert p["complete_recognized_value_minor_exact"] is p["conditional_recognized_shortfall_minor_exact"] is None
    assert p["known_conditional_recognized_subtotal_minor_exact"]=="10000000"
    with pytest.raises(ValueError):
        pool_review(terms(),(cash("USD"),cash("USD")),20000000,scope_complete=True)


def test_exact_fractional_minor_units_not_rounded():
    x=value_asset(terms(single_designation_attested=False),debt(denom="USD",band="lt_1",settlement_value_minor=1))
    assert x["recognized_value_minor_exact"]=="199/200"


@pytest.mark.parametrize("kw", [{"maturity_band":None},{"settlement_value_minor":True},{"kind":"unreviewed_fund"},
                                {"immediately_available_cash":True}])
def test_unreviewed_or_incompatible_asset_shape_rejected(kw):
    with pytest.raises(ValueError):
        debt(**kw)

def test_partial_declared_pool_coverage_withholds_full_credit():
    x=pool_review(terms(),(cash("USD"),),11000000,scope_complete=False)
    assert x["known_conditional_recognized_subtotal_minor_exact"]=="10000000"
    assert x["conditional_recognized_shortfall_minor_exact"] is None and x["complete_recognized_value_minor_exact"] is None


def test_usd_cash_vm_exception_with_other_currency_settlement():
    t=Terms("variation","swap_entity","EUR",True)
    assert value_asset(t,cash("USD"))["total_additive_haircut_bps"]==0
