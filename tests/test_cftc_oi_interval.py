from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.data import cftc_oi_ridge as ridge
from quantai.research import cftc_oi_interval as interval


def examples(start=date(2023,1,1),n=20,code="A"):
    return [ridge.Example(start+timedelta(days=i),code,100*i,(0,0,0,0,0),0,0) for i in range(n)]


BETA=(Fraction(0),)*6


def previous(items):
    n=len(items)
    return {"targets":n,"suppressed":n<20,"mae_ticks":{
        k:round(Fraction(sum(abs(e.y-interval.centers(e,BETA)[k]) for e in items),n))
        for k in interval.NAMES} if n else {}}


@pytest.mark.parametrize("n,rank",[(20,19),(46,43),(99,90),(100,91)])
def test_exact_rank(n,rank):
    c=interval.calibration(list(range(n)))
    assert c is not None and c.rank==rank and c.radius==rank-1


@pytest.mark.parametrize("values", [[],[1]*19])
def test_insufficient_calibration(values):
    assert interval.calibration(values) is None


@pytest.mark.parametrize("values", [[-1],[True],[1.2]])
def test_calibration_requires_absolute_integer(values):
    with pytest.raises(ValueError):
        interval.calibration(values)


def test_calibration_only_2023_and_unique_contract():
    with pytest.raises(ValueError):
        interval.calibrate(examples(date(2024,1,1)),BETA)
    rows=examples()
    rows[-1]=rows[0]
    with pytest.raises(ValueError):
        interval.calibrate(rows,BETA)
    rows=examples()
    rows[-1]=examples(date(2023,2,1),1,"B")[0]
    with pytest.raises(ValueError):
        interval.calibrate(rows,BETA)


def test_ties_calibration_rank():
    c=interval.calibration([2]*46)
    assert c is not None and c.radius==2 and c.rank==43


@pytest.mark.parametrize("y,center,radius,want",[(0,5,5,(10,"covered",False)),(10,5,5,(10,"covered",False)),
                                                (11,5,5,(30,"above",False)),(-1,5,5,(30,"below",False)),
                                                (0,-1000000,10,(20+20*999990,"above",True))])
def test_exact_score_and_endpoint_inclusion(y,center,radius,want):
    assert interval.score(y,center,radius)==want


def test_invalid_score_radius():
    with pytest.raises(ValueError):
        interval.score(0,0,-1)


def test_evaluate_reports_exact_fraction_and_scores():
    cal=interval.calibrate(examples(),BETA)
    items=examples(date(2024,1,1),20)
    result=interval.evaluate(items,BETA,cal,previous(items))
    for key in interval.NAMES:
        p=result["intervals"][key]
        assert p["covered"]==19 and p["above"]==1 and p["below"]==0
        assert p["coverage_fraction"]==[19,20]
        assert p["observed_minus_nominal_coverage_fraction"]==[1,20]
        assert p["width_ticks"]==3600
        assert p["interval_score_sum_ticks"]==74000
        assert p["mean_interval_score_ticks"]==[3700,1]
        assert p["quarter_coverage_min_max_fraction"]==[[19,20],[19,20]]


def test_sparse_evaluation_suppressed():
    items=examples(date(2024,1,1),19)
    assert interval.evaluate(items,BETA,interval.calibrate(examples(),BETA),previous(items))["suppressed"]


def test_prior_support_and_point_result_mismatch_blocked():
    items=examples(date(2024,1,1))
    cal=interval.calibrate(examples(),BETA)
    prev=previous(items)
    prev["targets"]+=1
    with pytest.raises(ValueError):
        interval.evaluate(items,BETA,cal,prev)
    prev=previous(items)
    prev["mae_ticks"]["zero"]+=1
    with pytest.raises(ValueError):
        interval.evaluate(items,BETA,cal,prev)


def test_evaluation_cannot_use_calibration_year():
    items=examples()
    with pytest.raises(ValueError):
        interval.evaluate(items,BETA,interval.calibrate(items,BETA),previous(items))


def test_quarter_range_omits_small_cells_without_omitting_overall():
    items=examples(date(2024,3,28),20)
    result=interval.evaluate(items,BETA,interval.calibrate(examples(),BETA),previous(items))
    p=result["intervals"]["zero"]
    assert p["targets"]==20 and p["sparse_quarters_omitted_from_range"]==1 and p["quarters_at_least5"]==1
