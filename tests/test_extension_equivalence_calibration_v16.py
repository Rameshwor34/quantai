"""Known-truth practical-equivalence and nonrejection witnesses."""
from copy import deepcopy

import numpy as np
import pytest
from scipy.stats import t

from quantai.validate import equivalence_calibration as ec


@pytest.fixture(scope="module")
def receipt():
    return ec.run_equivalence_calibration()


def test_m607_fixed_truth_common_random_noise():
    a=ec.generate_difference(64,.6,0.,0)
    b=ec.generate_difference(64,.6,.35,0)
    np.testing.assert_allclose(b-a,.35,atol=1e-15)
    with pytest.raises(ValueError,match="predeclared"):
        ec.generate_difference(64,.6,.3,0)


def test_m608_tost_hand_witness_and_ci_duality():
    mean,se,df=.03,.04,63
    result=ec.tost_from_summary(mean,se,df=df)
    assert result["p_lower"]==pytest.approx(t.sf((mean+.2)/se,df))
    assert result["p_upper"]==pytest.approx(t.cdf((mean-.2)/se,df))
    assert result["equivalent"]==(result["tost_p"]<.05)
    assert result["equivalent"]
    with pytest.raises(ValueError):
        ec.tost_from_summary(mean,0,df=df)


def test_m609_nonrejection_not_equivalence_and_joint_outcomes():
    uncertain=ec.tost_from_summary(0,.3)
    assert not uncertain["zero_rejected"] and not uncertain["equivalent"]
    assert uncertain["outcome"]=="inconclusive_not_equivalent"
    precise=ec.tost_from_summary(.10,.01)
    assert precise["zero_rejected"] and precise["equivalent"]
    large=ec.tost_from_summary(.35,.02)
    assert large["zero_rejected"] and not large["equivalent"] and large["meaningful_superiority"]
    assert ec.tost_from_summary(-.35,.02)["meaningful_inferiority"]


def test_m610_exact_stationary_mean_variance():
    assert ec.finite_mean_variance(64,0)==pytest.approx(1/64)
    n=64
    phi=.6
    covariance=phi**np.abs(np.arange(n)[:,None]-np.arange(n)[None,:])
    assert ec.finite_mean_variance(n,phi)==pytest.approx(covariance.mean())
    assert 1/ec.finite_mean_variance(n,phi)<n


def test_m611_full_mc_grid_coverage_and_false_equivalence(receipt):
    assert len(receipt["cells"])==24
    for cell in receipt["cells"]:
        for result in cell["methods"].values():
            assert sum(v["count"] for v in result["joint_outcomes"].values())==96
            assert result["equivalence_rate"]["replicates"]==96
            assert (result["false_equivalence_rate"] is None)==cell["true_equivalent"]
            c=result["ci95_coverage"]
            assert c["mc_ci_low"]<=c["rate"]<=c["mc_ci_high"]
    null=next(r for r in receipt["cells"] if r["n"]==64 and r["ar"]==0 and r["true_effect"]==0)
    assert null["methods"]["iid_t_tost"]["ordinary_zero_nonrejection"]["rate"]>.8
    assert null["methods"]["iid_t_tost"]["equivalence_rate"]["rate"]<.5


def test_m612_receipt_tamper_and_deterministic_substudy(receipt):
    assert ec.verify_equivalence_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["true_effect"]=9
    assert not ec.verify_equivalence_receipt(changed)
    x=ec.generate_difference(256,.6,.1,20)
    assert ec.run_methods(x,123)==ec.run_methods(x,123)
