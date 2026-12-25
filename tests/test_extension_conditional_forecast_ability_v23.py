"""Known issue-state conditional forecast and selector witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import conditional_forecast_ability as cf


@pytest.fixture(scope="module")
def receipt():
    return cf.run_conditional_study()


def test_m887_fixed_state_and_cancellation_truth():
    null=cf.generate_panel("null",4,0)
    signal=cf.generate_panel("opposing_regimes",4,0)
    np.testing.assert_array_equal(null["state"],signal["state"])
    np.testing.assert_allclose(signal["difference"]-null["difference"],.35*signal["state"],atol=1e-15)
    cf.validate_panel(signal,4)
    bad=deepcopy(signal)
    bad["target"][1]+=1
    with pytest.raises(ValueError,match="alignment"):
        cf.validate_panel(bad,4)


def test_m888_hac_moment_and_loss_identity():
    panel=cf.generate_panel("opposing_regimes",4,0)
    d,state=panel["difference"],panel["state"]
    a,b=cf.positive_errors(d)
    np.testing.assert_allclose(b*b-a*a,d,atol=1e-14)
    result=cf.conditional_moment_test(d,state,4)
    assert result["moment_estimates"][0]==pytest.approx(d.mean())
    assert result["moment_estimates"][1]==pytest.approx((d*state).mean())
    assert result["conditional_wald"]>=0 and 0<=result["conditional_p"]<=1
    with pytest.raises(ValueError,match="rank-deficient"):
        cf.hac_covariance(np.ones((10,2)),1)


def test_m889_state_holm_block_and_insufficient_counts():
    panel=cf.generate_panel("opposing_regimes",1,0)
    result=cf.state_block_inference(panel["difference"],panel["state"],4,123)
    assert result["defined"] and result["valid_draws"]>0
    assert sum(result["counts"])==256
    assert all(s["holm_p"]>=s["null_centered_p"] for s in result["states"])
    missing=cf.state_block_inference(np.ones(32),np.ones(32),4,123)
    assert not missing["defined"] and missing["states"] is None


def test_m890_label_safe_selector_invariant_to_test_labels():
    panel=cf.generate_panel("opposing_regimes",4,0)
    train,test=cf.heldout_split(4)
    assert train[-1]+4+cf.EMBARGO<test[0]
    original=cf.heldout_selector(panel,4)
    changed=deepcopy(panel)
    changed["difference"][test]+=100
    altered=cf.heldout_selector(changed,4)
    assert original["fit"]==altered["fit"]
    assert original["test_label_end"]<cf.N
    with pytest.raises(ValueError,match="legal training"):
        cf.fit_selector(panel["difference"],panel["state"],np.r_[train,test[0]],4)


def test_m891_mc_conditional_cancellation_and_selector(receipt):
    assert len(receipt["cells"])==6
    for row in receipt["cells"]:
        assert row["conditional_wald_rejection"]["replicates"]==64
        rate=row["conditional_wald_rejection"]
        assert rate["mc_ci_low"]<=rate["rate"]<=rate["mc_ci_high"]
    opposing=next(r for r in receipt["cells"] if r["scenario"]=="opposing_regimes" and r["horizon"]==1)
    assert opposing["conditional_wald_rejection"]["rate"]>opposing["unconditional_dm_rejection"]["rate"]
    assert opposing["heldout_selector"]["conditional_minus_global_oracle_regret"]["mean"]<0


def test_m892_deterministic_receipt_and_substudy(receipt):
    assert cf.verify_conditional_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["scenario"]="wrong"
    assert not cf.verify_conditional_receipt(changed)
    panel=cf.generate_panel("uniform_advantage",4,31)
    assert cf.conditional_moment_test(panel["difference"],panel["state"],4)==cf.conditional_moment_test(panel["difference"],panel["state"],4)
