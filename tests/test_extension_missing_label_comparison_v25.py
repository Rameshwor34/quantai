"""Known-law informative missing-label comparison witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import missing_label_comparison as ml


@pytest.fixture(scope="module")
def receipt():
    return ml.run_missing_label_study()


def test_m967_fixed_truth_and_label_mask():
    a=ml.generate_cohorts("mcar",0)
    b=ml.generate_cohorts("mnar_outcome",0)
    np.testing.assert_array_equal(a["test"]["group"],b["test"]["group"])
    np.testing.assert_array_equal(a["test"]["latent_y"],b["test"]["latent_y"])
    hidden=ml.mask_labels(b["test"])
    assert np.isnan(hidden["y"][~hidden["observed"]]).all()
    with pytest.raises(ValueError,match="hidden"):
        ml.evaluate_available({**hidden,"y":b["test"]["latent_y"]},np.array([.5,.5]),"mnar_outcome")


def test_m968_exact_population_and_observed_sign_reversal():
    mcar=ml.exact_estimands("mcar")
    mar=ml.exact_estimands("mar_group")
    mnar=ml.exact_estimands("mnar_outcome")
    assert mcar["full"]==pytest.approx(.04125)
    assert mcar["complete_case"]==pytest.approx(.04125)
    assert mar["complete_case"]==pytest.approx(-.01045454545454545)
    assert mar["known_group_ht"]==pytest.approx(mar["full"])
    assert mnar["known_group_ht"]<0<mnar["oracle_ht"]


def test_m969_ipcw_and_calibration_only_propensity():
    result=ml.ipcw(np.array([.2,-.1]),np.array([.5,.25]),4)
    assert result["ht"]==pytest.approx(0)
    assert result["ess"]==pytest.approx(1.8)
    clipped=ml.ipcw(np.array([.2,-.1]),np.array([.5,.05]),4,floor=.25)
    assert clipped["clipped_rows"]==1 and clipped["max_weight"]==4
    data=ml.generate_cohorts("mnar_outcome",1)
    pi=ml.fit_group_propensity(data["calibration"])
    original=ml.evaluate_available(ml.mask_labels(data["test"]),pi,"mnar_outcome")
    changed=deepcopy(data["test"])
    changed["latent_y"][~changed["observed"]]=1-changed["latent_y"][~changed["observed"]]
    assert ml.evaluate_available(ml.mask_labels(changed),pi,"mnar_outcome")==original


def test_m970_sharp_missing_label_bounds_exact():
    masked={"group":np.array([0,1]),"observed":np.array([True,False]),"y":np.array([0.,np.nan])}
    bounds=ml.identification_bounds(masked)
    possible=[ml.brier_difference(np.array([0,1]),np.array([0.,y])).mean() for y in (0.,1.)]
    assert bounds["lower"]==pytest.approx(min(possible))
    assert bounds["upper"]==pytest.approx(max(possible))
    assert bounds["sign"]=="unidentified"


def test_m971_full_mc_mar_correction_and_mnar_failure(receipt):
    assert len(receipt["cells"])==3
    cells={r["regime"]:r for r in receipt["cells"]}
    for cell in cells.values():
        assert cell["bounds"]["contains_latent_full_sample"]["rate"]==1
        assert cell["methods"]["complete_case"]["estimate"]["defined_panels"]==48
    mar=cells["mar_group"]["methods"]
    assert mar["complete_case"]["estimate"]["mean"]<0
    assert mar["estimated_ht"]["estimate"]["mean"]>0
    mnar=cells["mnar_outcome"]["methods"]
    assert mnar["estimated_ht"]["estimate"]["mean"]<0
    assert mnar["oracle_ht"]["estimate"]["mean"]>0


def test_m972_receipt_and_determinism(receipt):
    assert ml.verify_missing_label_receipt(receipt)
    altered=deepcopy(receipt)
    altered["cells"][0]["regime"]="wrong"
    assert not ml.verify_missing_label_receipt(altered)
    assert ml.evaluate_panel("mar_group",0)==ml.evaluate_panel("mar_group",0)
