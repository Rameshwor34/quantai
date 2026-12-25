import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from quantai.portfolio.tail_benchmarks import (
    exact_coverage_test,
    exact_hit_clustering,
    joint_var_es_score,
    paired_joint_score_comparison,
    stress_pnl_attribution,
    tail_model_forecasts,
)


def test_prior_only_ewma_and_historical_analytic_forecast():
    r=pd.Series([-.01,.02,-.03,.04,-.05])
    model=tail_model_forecasts(r,window=3,alpha=.95,decay=.5,method="ewma_normal")
    sigma=math.sqrt((.25*.01**2+.5*.02**2+.03**2)/1.75)
    assert model.iloc[0]["var"]==pytest.approx(norm.ppf(.95)*sigma)
    assert model.iloc[0]["es"]==pytest.approx(norm.pdf(norm.ppf(.95))*sigma/.05)
    assert model.iloc[0]["train_end"]==2
    changed=r.copy()
    changed.iloc[3:]=[100.,-100.]
    for method in ("ewma_normal","historical"):
        a=tail_model_forecasts(r,window=3,method=method)
        b=tail_model_forecasts(changed,window=3,method=method)
        assert a.iloc[0]["var"]==b.iloc[0]["var"]
        assert a.iloc[0]["es"]==b.iloc[0]["es"]


def test_fz_joint_expected_score_minimized_at_oracle_normal_tail():
    # Deterministic midpoint normal quantiles approximate continuous expectation.
    loss=norm.ppf((np.arange(10000)+.5)/10000)
    z=norm.ppf(.95)
    es=norm.pdf(z)/.05
    f=pd.DataFrame({"var":z,"es":es,"loss":loss})
    oracle=joint_var_es_score(f,alpha=.95).mean()
    assert oracle < joint_var_es_score(f.assign(es=es*1.5),alpha=.95).mean()
    assert oracle < joint_var_es_score(f.assign(var=z*.5),alpha=.95).mean()
    with pytest.raises(ValueError,match="positive"):
        joint_var_es_score(f.assign(var=-1.,es=0.),alpha=.95)


def test_exact_coverage_interval_boundary_and_tie_suppression():
    f=pd.DataFrame({"var":0.,"es":1.,"loss":[-1.]*20})
    d=exact_coverage_test(f,alpha=.95)
    assert d["hits"]==0
    assert d["iid_interval"]==pytest.approx((0.,1-.025**(1/20)))
    assert 0<=d["iid_binomial_p"]<=1
    assert exact_coverage_test(f.assign(loss=0.),alpha=.95)["iid_binomial_p"] is None


def test_clustering_exact_combinatorial_oracle():
    f=pd.DataFrame({"var":0.,"es":1.,"loss":[1.,1.,-1.,-1.,-1.]})
    # Four adjacent two-hit placements among choose(5,2)=10 possible orders.
    d=exact_hit_clustering(f,alpha=.6)
    assert d["conditional_cluster_p"]==pytest.approx(.4)
    assert d["adjacent_pairs"]==1
    assert exact_hit_clustering(f.assign(loss=[1.,-1.,1.,-1.,-1.]),alpha=.6)["conditional_cluster_p"]==1.
    assert exact_hit_clustering(f.assign(loss=-1.),alpha=.6)["conditional_cluster_p"] is None
    assert exact_hit_clustering(f.assign(loss=[1.,1.,0.,-1.,-1.]),alpha=.6)["conditional_cluster_p"] is None


def test_pair_alignment_and_bootstrap_identical_zero():
    r=pd.Series([-.02,.01,-.03,.02,-.01,.03]*5,index=pd.date_range("2020-01-01",periods=30))
    a=tail_model_forecasts(r,window=10)
    kwargs=dict(alpha=.95,block_len=4,n_boot=30,seed=2)
    d=paired_joint_score_comparison(a,a,**kwargs)
    assert d["mean_first_minus_second"]==0
    assert d["percentile_interval"]==[0.,0.]
    with pytest.raises(ValueError,match="labels"):
        paired_joint_score_comparison(a,a.iloc[1:],**kwargs)
    with pytest.raises(ValueError,match="losses"):
        paired_joint_score_comparison(a,a.assign(loss=a.loss+.1),**kwargs)
    with pytest.raises(ValueError,match="past-only"):
        paired_joint_score_comparison(a,a.assign(train_end=a.index),**kwargs)


def test_stress_currency_reconciliation_and_label_alignment():
    weights=pd.Series({"EUR":.25,"USD":.75})
    shocks=pd.DataFrame({"USD":[-.10,.05],"EUR":[.20,-.05]},index=["shock1","shock2"])
    components,total=stress_pnl_attribution(weights,shocks,notional=1000.,unit="USD")
    assert components.iloc[0].tolist()==pytest.approx([-75,50])
    assert total["pnl"].tolist()==pytest.approx([-25,25])
    assert total["signed_loss"].tolist()==pytest.approx([25,-25])
    assert total["portfolio_return"].tolist()==pytest.approx([-.025,.025])
    assert total.unit.tolist()==["USD","USD"]
    with pytest.raises(ValueError):
        stress_pnl_attribution(weights,shocks,notional=0.,unit="USD")

@pytest.mark.parametrize(("dataset","expected_delta"),[
    ("crypto_majors",.0677727),("equity_sectors",.069463),("multi_asset",.041908),
])
def test_committed_synthetic_panel_fixed_benchmark(dataset,expected_delta):
    import json
    from pathlib import Path
    path=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"/f"{dataset}.json"
    d=json.loads(path.read_text(encoding="utf8"))
    r=pd.DataFrame(d["returns"],index=pd.to_datetime(d["dates"])).mean(axis=1)
    a=tail_model_forecasts(r,window=120,alpha=.95,method="historical")
    b=tail_model_forecasts(r,window=120,alpha=.95,decay=.94,method="ewma_normal")
    paired=paired_joint_score_comparison(a,b,alpha=.95,block_len=10,n_boot=250,seed=42)
    assert paired["n"]==888
    assert paired["mean_first_minus_second"]==pytest.approx(expected_delta,abs=2e-6)
    for model in (a,b):
        assert exact_coverage_test(model,alpha=.95)["ties"]==0
        assert exact_hit_clustering(model,alpha=.95)["conditional_cluster_p"] is not None
