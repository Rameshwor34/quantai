from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.research.macro_evidence_calibration import Error, calibrate, frac, interval, raw_prediction


def cohort(quarters=(2020,2021,2022,2023),n=10,diffs=(0,1,-1,2)):
    return [Error(date(y,1,1)+timedelta(days=i),"A",1000,1000+diffs[j],1100,Fraction(diffs[j]))
            for j,y in enumerate(quarters) for i in range(n)]


def expected(errors):
    n=len(errors)
    if n<20:
        return {"targets":n,"suppressed":True}
    b=sum(e.rounded_baseline for e in errors)
    m=sum(e.rounded_macro for e in errors)
    z=sum(e.rounded_zero for e in errors)
    return {"targets":n,"suppressed":False,"macro_minus_comparator_error_total_ticks":{"no_macro_ridge":m-b},
            "mae_ticks":{"no_macro_ridge":round(Fraction(b,n)),"macro_ridge":round(Fraction(m,n)),"zero":round(Fraction(z,n))}}


@pytest.mark.parametrize("value,bounds",[(Fraction(1,3),[333,334]),(Fraction(-1,3),[-334,-333]),(Fraction(1),[1000,1000]),
                                          (Fraction(0),[0,0]),(Fraction(-1,2000),[-1,0])])
def test_exact_outward_bounds(value,bounds):
    assert interval(value)==bounds


def test_fraction_export():
    assert frac(Fraction(2,4))==[1,2]


def test_sparse_no_fake_inference():
    errors=cohort(quarters=(2020,),n=9)
    assert calibrate(errors,expected(errors))=={"targets":9,"suppressed":True}


def test_drop_two_and_exact_effect():
    errors=cohort()
    result=calibrate(errors,expected(errors))
    assert result["macro_minus_no_macro_exact_mean_ticks"]==[1,2]
    assert result["separate_displayed_MAE_difference_ticks"]==0
    assert result["display_minus_exact_ticks"]==[-1,2]
    assert result["drop_two_quarters_valid"]==6
    assert result["drop_two_quarters_insufficient"]==0
    assert result["drop_two_quarters_exact_min_max_mean_delta_ticks"]==[[-1,2],[3,2]]
    assert result["conservative_unrounded_support_abs_bound_ticks"]==[7,2]
    assert result["finite_support_within_margin_even_generic_quantization_bound"]
    assert not result["finite_support_within_one_tick"]


def test_three_quarters_drop_two_cannot_keep_minimum():
    errors=cohort(quarters=(2020,2021,2022),n=10)
    result=calibrate(errors,expected(errors))
    assert result["drop_two_quarters_valid"]==0
    assert result["drop_two_quarters_insufficient"]==3
    assert result["drop_two_quarters_exact_min_max_mean_delta_ticks"] is None
    assert not result["drop_two_support_available"]


def test_unequal_quarter_weights():
    errors=cohort(quarters=(2020,),n=20,diffs=(0,))+cohort(quarters=(2021,),n=5,diffs=(10,))
    result=calibrate(errors,expected(errors))
    assert result["macro_minus_no_macro_exact_mean_ticks"]==[2,1]
    assert result["equal_quarter_weight_mean_delta_ticks"]==[5,1]


def test_threshold_not_statistical():
    errors=cohort(diffs=(99,99,99,99))
    result=calibrate(errors,expected(errors))
    assert result["finite_support_within_practical_margin"]
    assert not result["finite_support_within_margin_even_generic_quantization_bound"]
    assert "not statistical" in result["interpretation"]


def test_raw_precision_bound_and_wrong_quantization():
    errors=cohort(diffs=(0,0,0,0))
    errors[0]=Error(errors[0].day,"A",1000,1000,1100,Fraction(3,2))
    result=calibrate(errors,expected(errors))
    assert result["max_per_row_quantization_effect_millitick_bounds"]==[1500,1500]
    assert result["fixed_model_unrounded_mean_delta_millitick_bounds"]==[37,38]
    errors[0]=Error(errors[0].day,"A",1000,1000,1100,Fraction(2001,1000))
    with pytest.raises(ValueError):
        calibrate(errors,expected(errors))


def test_exact_prior_total_and_support_tamper_blocked():
    errors=cohort()
    p=expected(errors)
    p["macro_minus_comparator_error_total_ticks"]["no_macro_ridge"]+=1
    with pytest.raises(ValueError):
        calibrate(errors,p)
    p=expected(errors)
    p["targets"]+=1
    with pytest.raises(ValueError):
        calibrate(errors,p)


def test_mixed_code_or_duplicate_rejected():
    errors=cohort()
    errors[-1]=errors[0]
    with pytest.raises(ValueError):
        calibrate(errors,expected(errors))
    errors=cohort()
    e=errors[-1]
    errors[-1]=Error(e.day,"B",e.rounded_baseline,e.rounded_macro,e.rounded_zero,e.unrounded_delta)
    with pytest.raises(ValueError):
        calibrate(errors,expected(errors))


def test_exact_raw_prediction_and_arity():
    assert raw_prediction((10000,1000),(Fraction(1,3),Fraction(-1,2)))==Fraction(85000,3)
    with pytest.raises(ValueError):
        raw_prediction((10000,),(Fraction(1),Fraction(2)))


def test_sparse_claim_mismatch():
    errors=cohort(quarters=(2020,),n=5)
    with pytest.raises(ValueError):
        calibrate(errors,{"targets":5,"suppressed":False})


def test_prior_displayed_mae_mismatch():
    errors=cohort()
    p=expected(errors)
    p["mae_ticks"]["macro_ridge"]+=1
    with pytest.raises(ValueError):
        calibrate(errors,p)
