from dataclasses import replace
from datetime import date, timedelta

import pytest

from quantai.data import cftc_position_panel as m
from quantai.data import cftc_position_source as b


def row(d, value=100, code="133741", units="(FIXTURE CONTRACTS)"):
    return b.Row(d,code,"FIXTURE",("CME","00","133"),units,value,{},(0,0,0,0),0)


def fixture_raw(day):
    s=m.spec(day.year)
    raw=["0"]*s.width
    raw[:8]=["FIXTURE",day.strftime("%y%m%d"),day.isoformat(),"133741","CME ","00","133 ","100"]
    for _,i,k in s.categories:
        raw[i],raw[i+1],raw[k]="10","10","5"
    raw[20:24]=["60","60","40","40"]
    raw[24]="0"
    raw[-6:]=["(FIXTURE CONTRACTS)","133741","CME ","133 ","X","FutOnly"]
    return raw


@pytest.mark.parametrize("year,count", [(2019,52),(2020,52),(2021,52),(2022,52),(2023,52),(2024,53)])
def test_year_axis(year,count):
    assert len(m.axis(year))==count
    assert all(d.year==year for d in m.axis(year))


@pytest.mark.parametrize("d", [date(2020,12,21),date(2023,7,3)])
def test_shifted_source_label_retained(d):
    assert m.parse_row(fixture_raw(d),d.year).day==d


@pytest.mark.parametrize("d",[date(2019,1,1),date(2020,12,22),date(2023,7,4)])
def test_unobserved_declared_label_rejected(d):
    with pytest.raises(ValueError):
        m.parse_row(fixture_raw(d),d.year)


def test_invalid_scope_and_identity():
    d=date(2021,1,5)
    raw=fixture_raw(d)
    raw[-1]="Combined"
    with pytest.raises(ValueError):
        m.parse_row(raw,d.year)
    raw=fixture_raw(d)
    raw[-4]="OTHER"
    with pytest.raises(ValueError):
        m.parse_row(raw,d.year)


def test_chain_lag_exact_week_predictors_no_lookahead():
    target=date(2024,2,6)
    dates=[target-timedelta(days=i*7) for i in range(5)]
    values=[120,100,80,40,20]
    panel={d:row(d,v) for d,v in zip(dates,values,strict=True)}
    kind,out=m.completed_week(panel,target)
    assert kind=="supported"
    assert out==(20*m.SCALE,{4:25*m.SCALE,8:100*m.SCALE,14:100*m.SCALE})
    panel[target]=row(target,130)
    assert m.completed_week(panel,target)[1][1]==out[1]


@pytest.mark.parametrize("problem",["missing","unit","identity","residual","cross_code"])
def test_chain_strict_support(problem):
    target=date(2024,2,6)
    panel={target-timedelta(days=7*i):row(target-timedelta(days=7*i)) for i in range(5)}
    d=target-timedelta(days=21)
    if problem=="missing":
        del panel[d]
        assert m.completed_week(panel,target)[0]=="missing_exact_week_chain"
    else:
        opts={"unit":{"units":"OTHER"},"identity":{"identity":("OTHER","00","133")},
              "residual":{"errors":(1,0,0,0)},"cross_code":{"code":"099741"}}
        panel[d]=replace(panel[d],**opts[problem])
        assert m.completed_week(panel,target)[0]=="noncomparable_chain"


def test_exact_percent_requires_adjacent():
    d=date(2024,2,6)
    with pytest.raises(ValueError):
        m.percent(row(d),row(d+timedelta(days=6)))
    assert m.percent(row(d,3),row(d+timedelta(days=7),4))==3333333333


def test_baseline_errors_and_suppression():
    cases=[(10,{4:12,8:0,14:-5})]*20
    assert m.errors(cases[:19])["suppressed"]
    result=m.errors(cases)
    assert result["zero_change_mae_ticks"]==10
    assert result["lagged_change_mae_ticks"]=={"4":2,"8":10,"14":15}
    assert result["lagged_minus_zero_absolute_error_total_ticks"]=={"4":-160,"8":0,"14":100}


def test_common_support_and_first_observed_not_listing():
    dates=m.axis(2024)[:30]
    panel=[row(d,100,code) for code in m.SELECTED for d in dates
           if code!="133742" or d>=dates[3]]
    result=m.study(panel)
    y=result["annual"]["2024"]
    assert y["core_three_common_reconciled_observation_labels"]==30
    assert y["all_four_common_reconciled_observation_labels"]==27
    assert y["core_three_common_weekly_targets"]==26
    assert y["all_four_common_weekly_targets"]==23
    assert y["selected"]["133742"]["observed"]==27
    assert result["observed_metadata_transitions"]["133742"]["first_observed_label"]==dates[3].isoformat()


def test_duplicate_multi_year_key():
    d=date(2024,1,2)
    with pytest.raises(ValueError,match="duplicate"):
        m.study([row(d),row(d)])


def test_missing_source(tmp_path):
    with pytest.raises((ValueError,OSError)):
        m.receipt_bytes(tmp_path)
