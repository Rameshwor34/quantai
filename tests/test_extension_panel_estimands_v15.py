"""Known-truth ragged cross-sectional panel witnesses."""
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quantai.validate import panel_estimands as pe


@pytest.fixture(scope="module")
def receipt():
    return pe.run_estimand_study()


def test_m567_matched_exact_keys_complete_declared_roster():
    values,roster=pe.generate_panel("ragged",.6,0.,0)
    candidate=(1+(-values).clip(lower=0)).rename("candidate")
    benchmark=(1+values.clip(lower=0)).rename("benchmark")
    d=pe.matched_loss_differences(candidate,benchmark)
    np.testing.assert_allclose(d,values,atol=1e-14)
    with pytest.raises(ValueError,match="matched"):
        pe.matched_loss_differences(candidate,benchmark.iloc[::-1])
    with pytest.raises(ValueError,match="missing"):
        pe.panel_date_means(values.iloc[:-1],roster,pe.SEEDS)


def test_m568_equal_date_seed_duplication_invariance():
    values,roster=pe.generate_panel("ragged",.6,0.,0)
    extra=values.copy()
    extra.index=pd.MultiIndex.from_tuples([(d,a,s+100) for d,a,s in values.index],names=values.index.names)
    doubled=pd.concat([values,extra]).sort_index()
    a=pe.estimates(values,roster,pe.SEEDS,bootstrap_seed=1)
    b=pe.estimates(doubled,roster,pe.SEEDS+tuple(s+100 for s in pe.SEEDS),bootstrap_seed=1)
    for method in ("equal_date_block_4","equal_date_block_12"):
        for field in ("estimate","lower","upper"):
            assert a["methods"][method][field]==pytest.approx(b["methods"][method][field],abs=1e-14)
    assert b["metadata"]["rows"]==2*a["metadata"]["rows"]
    assert b["metadata"]["dates"]==a["metadata"]["dates"]
    x,y=a["methods"]["pooled_iid_t"],b["methods"]["pooled_iid_t"]
    assert y["upper"]-y["lower"]<x["upper"]-x["lower"]


def test_m569_date_interval_and_weights_analytical():
    dates=pd.bdate_range("2020-01-01",periods=96)
    roster=pd.MultiIndex.from_tuples([(date,f"A{j:02d}") for i,date in enumerate(dates) for j in range(32 if i<48 else 8)],names=["date","asset"])
    index=pd.MultiIndex.from_tuples([(d,a,s) for d,a in roster for s in pe.SEEDS],names=["date","asset","seed"])
    vals=pd.Series([.3 if date<dates[48] else -.3 for date,_,_ in index],index=index)
    result=pe.estimates(vals,roster,pe.SEEDS,bootstrap_seed=1)
    assert result["methods"]["equal_date_block_4"]["estimate"]==pytest.approx(0,abs=1e-14)
    assert result["methods"]["pooled_iid_t"]["estimate"]==pytest.approx(.18)
    assert result["metadata"]["pooled_date_weight_max"]==pytest.approx(32/1920)
    assert result["metadata"]["equal_date_weight"]==pytest.approx(1/96)


def test_m570_known_dgp_truth_and_nested_draws():
    assert pe.truth("balanced",.2)=={"equal_calendar_dates":.2,"pooled_rows":.2}
    assert pe.truth("ragged",.2)=={"equal_calendar_dates":.2,"pooled_rows":.38}
    a,roster=pe.generate_panel("ragged",0.,0.,4)
    b,roster2=pe.generate_panel("ragged",0.,.2,4)
    assert roster.equals(roster2)
    np.testing.assert_allclose(b-a,.2,atol=1e-15)
    assert len(a)==5760 and len(roster)==1920


def test_m571_complete_mc_grid_estimand_bias(receipt):
    assert len(receipt["cells"])==8
    for cell in receipt["cells"]:
        assert cell["metadata"]["dates"]==96
        for method in cell["methods"].values():
            assert method["mean_interval_width"]["replicates"]==48
            for target in method["targets"].values():
                cov=target["coverage"]
                assert cov["replicates"]==48 and cov["mc_ci_low"]<=cov["rate"]<=cov["mc_ci_high"]
    ragged=next(c for c in receipt["cells"] if c["membership"]=="ragged" and c["ar"]==0 and c["mu"]==0)
    assert ragged["methods"]["pooled_iid_t"]["targets"]["equal_calendar_dates"]["estimation_bias"]["mean"]>.1
    assert abs(ragged["methods"]["equal_date_block_4"]["targets"]["equal_calendar_dates"]["estimation_bias"]["mean"])<.1


def test_m572_receipt_and_repeatable_panel(receipt):
    assert pe.verify_estimand_receipt(receipt)
    altered=deepcopy(receipt)
    altered["cells"][0]["mu"]=10
    assert not pe.verify_estimand_receipt(altered)
    vals,roster=pe.generate_panel("balanced",.6,.2,47)
    assert pe.estimates(vals,roster,pe.SEEDS,bootstrap_seed=5)==pe.estimates(vals,roster,pe.SEEDS,bootstrap_seed=5)
