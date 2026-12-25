import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.risk_family import (
    FAMILY_PROTOCOL,
    centered_whole_block_test,
    holm_family,
    paired_score_differences,
    risk_family_report,
)
from quantai.portfolio.tail_benchmarks import tail_model_forecasts


def test_zero_mean_null_and_shift_alternative_reproducible():
    rng=np.random.default_rng(172)
    d=rng.normal(size=500)
    d-=d.mean()
    null=centered_whole_block_test(d,block_len=10,n_boot=399,seed=10)
    alt=centered_whole_block_test(d+.7,block_len=10,n_boot=399,seed=10)
    assert null["p_value"]>.95
    assert alt["p_value"]<=.01
    assert alt["basic_interval"][0]>0
    assert alt==centered_whole_block_test(d+.7,block_len=10,n_boot=399,seed=10)
    assert alt["standardized_effect"]==pytest.approx(.7/d.std(ddof=1))


def test_ties_constant_and_degenerate_reference():
    zero=centered_whole_block_test([0.]*20,block_len=3)
    assert zero["status"]=="identical_scores"
    assert zero["p_value"]==1.
    assert zero["basic_interval"]==[0.,0.]
    nonzero=centered_whole_block_test([-.1]*20,block_len=3)
    assert nonzero["p_value"] is None
    assert nonzero["status"]=="degenerate_nonzero"
    # Every length-2 overlapping block has exactly zero centered mean.
    d=centered_whole_block_test([1.,-1.]*10,block_len=2)
    assert d["status"]=="degenerate_null_resampling"
    assert d["p_value"] is None
    # Finite Monte Carlo floor; ties counted conservatively.
    a=centered_whole_block_test([0.,0.,-1.,1.]*6,block_len=3,n_boot=29)
    assert a["zero_differences"]==12
    assert a["p_value"]==1.


def test_whole_blocks_keep_explicit_bootstrap_length_and_shift_grid():
    d=np.arange(11,dtype=float)
    a=centered_whole_block_test(d,block_len=4,n_boot=99,shifts_sd=(-1.,0.,1.))
    assert a["n"]==11 and a["bootstrap_observations"]==12
    q=a["conditional_shift_rejection"]
    assert [r["shift_sd"] for r in q]==[-1.,0.,1.]
    assert all(0<=r["conditional_rejection_fraction"]<=1 for r in q)
    assert q[1]["conditional_rejection_fraction"]<=.05
    with pytest.raises(ValueError):
        centered_whole_block_test(d,block_len=11)


def test_holm_denominator_includes_unsupported_and_stable_ties():
    p=holm_family({"a":.01,"b":.04,"c":.03,"d":None})
    assert p["a"]["adjusted_p"]==pytest.approx(.04)
    assert p["a"]["reject"]
    assert p["b"]["adjusted_p"]==p["c"]["adjusted_p"]==pytest.approx(.09)
    assert p["d"]["family_input_p"]==1 and not p["d"]["reject"]
    assert all(v["family_size"]==4 for v in p.values())
    q=holm_family({"a":.01,"b":.01,"c":None})
    assert q["a"]["adjusted_p"]==q["b"]["adjusted_p"]==pytest.approx(.03)


def test_pair_rejects_mismatches_and_retains_unsupported_domain():
    r=pd.Series([.01]*25,index=pd.date_range("2020-01-01",periods=25))
    a=tail_model_forecasts(r,window=10,method="historical")
    b=tail_model_forecasts(r,window=10,method="ewma_normal")
    status=paired_score_differences(a,b,alpha=.95)
    assert status["status"]=="unsupported_domain"
    assert status["n"]==15 and status["first_nonpositive_es"]==15
    assert status["differences"] is None
    with pytest.raises(ValueError,match="labels"):
        paired_score_differences(a,b.iloc[1:],alpha=.95)
    with pytest.raises(ValueError,match="losses"):
        paired_score_differences(a,b.assign(loss=b.loss+.1),alpha=.95)


def test_pinned_family_full_deterministic_witness():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    report=risk_family_report(root)
    assert report["family_size"]==12
    assert report["protocol"]==FAMILY_PROTOCOL
    assert len({r["test_id"] for r in report["rows"]})==12
    for row in report["rows"]:
        assert row["n"]==888
        assert row["holm"]["family_size"]==12
        assert row["primary"]["block_len"]==10
        assert [d["block_len"] for d in row["block_sensitivity"]]==[5,10,20]
        assert row["holm"]["adjusted_p"]>=row["primary"]["p_value"]
    assert hashlib.sha256(json.dumps(FAMILY_PROTOCOL,sort_keys=True,separators=(",",":")).encode()).hexdigest()==report["protocol_sha256"]
    wire=json.dumps(report,sort_keys=True,allow_nan=False)
    assert json.dumps(json.loads(wire),sort_keys=True,allow_nan=False)==wire
