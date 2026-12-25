"""Known-truth repeated-sampling statistical calibration witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import inference_calibration as ic
from quantai.validate.dm import diebold_mariano
from quantai.validate.robustness import holm_adjust


@pytest.fixture(scope="module")
def receipt():
    return ic.run_calibration()


def test_m487_dgp_truth_joint_and_mixed():
    null=ic.generate_loss_differences(128,4,.6,"joint_null",0)
    mixed=ic.generate_loss_differences(128,4,.6,"mixed",0)
    assert null.shape==(128,4)
    np.testing.assert_allclose(mixed-null,np.broadcast_to(ic.EFFECTS["mixed"],null.shape),atol=1e-15)
    assert np.array_equal(null,ic.generate_loss_differences(128,4,.6,"joint_null",0))
    with pytest.raises(ValueError,match="unregistered"):
        ic.generate_loss_differences(64,4,.6,"mixed",48)


def test_m488_loss_identity_and_test_witness():
    d=ic.generate_loss_differences(128,4,.6,"mixed",0)
    candidate,benchmark=ic.squared_loss_errors(d)
    np.testing.assert_allclose(benchmark**2-candidate**2,d,atol=1e-14)
    values=ic.inference_methods(d,4,123)
    assert set(values)==set(ic.METHODS)
    assert values["dm_hac"]["p"][0]==pytest.approx(diebold_mariano(candidate[:,0],benchmark[:,0],h=4,two_sided=True).p_two_sided)
    for method in values:
        assert np.isfinite(values[method]["p"]).all()
        assert (values[method]["low"]<=values[method]["high"]).all()
    with pytest.raises(ValueError,match="degenerate"):
        ic.inference_methods(np.ones((64,4)),1,123)


def test_m489_holm_family_false_rejections_and_power(receipt):
    for cell in receipt["cells"]:
        for method in cell["methods"].values():
            assert method["holm_false_rejection_family_rate"]["count"]<=method["raw_false_rejection_family_rate"]["count"]
            assert all(a["count"]<=b["count"] for a,b in zip(method["holm_per_hypothesis_rejection"],method["raw_per_hypothesis_rejection"],strict=True))
            if cell["pattern"]=="mixed":
                assert method["holm_all_planted_detection"]["count"]<=method["holm_any_planted_detection"]["count"]
            else:
                assert method["holm_any_planted_detection"] is None
    np.testing.assert_allclose(holm_adjust(np.array([.001,.01,.2,.8])),[.004,.03,.4,.8])


def test_m490_monte_carlo_uncertainty_and_bootstrap_resolution():
    zero=ic._rate(np.zeros(48,dtype=bool))
    assert zero["rate"]==0 and zero["mc_ci_low"]==0
    assert zero["mc_ci_high"]==pytest.approx(1-.025**(1/48))
    d=ic.generate_loss_differences(64,1,0.,"mixed",0)
    p=ic.inference_methods(d,1,5)["block_4"]["p"]
    assert (p>=1/(ic.BOOT_DRAWS+1)).all()
    np.testing.assert_allclose(p*(ic.BOOT_DRAWS+1),np.round(p*(ic.BOOT_DRAWS+1)))


def test_m491_complete_sensitivity_grid_and_coverage(receipt):
    assert len(receipt["cells"])==16
    assert receipt["total_independent_panel_replicates_per_pattern"]==384
    for cell in receipt["cells"]:
        for method in cell["methods"].values():
            assert len(method["marginal_interval_coverage"])==4
            assert all(0<=r["rate"]<=1 and r["replicates"]==48 for r in method["marginal_interval_coverage"])
            assert all(w>0 for w in method["mean_interval_width"])
    null=next(c for c in receipt["cells"] if c["n"]==128 and c["h"]==4 and c["ar"]==.6 and c["pattern"]=="joint_null")
    assert null["methods"]["iid_t"]["raw_false_rejection_family_rate"]["rate"]>0.05


def test_m492_receipt_hash_and_repeatable_substudy(receipt):
    assert ic.verify_calibration(receipt)
    altered=deepcopy(receipt)
    altered["cells"][0]["truth"][0]=99
    assert not ic.verify_calibration(altered)
    d=ic.generate_loss_differences(128,4,.6,"mixed",12)
    a,b=ic.inference_methods(d,4,88),ic.inference_methods(d,4,88)
    for method in a:
        for key in a[method]:
            np.testing.assert_array_equal(a[method][key],b[method][key])
