"""Known-law rare upper-tail frequency, severity and proper scoring witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import rare_tail_verification as rt


@pytest.fixture(scope="module")
def receipt():
    return rt.run_rare_tail_study()


def test_m927_stationary_transition_truth_and_shared_severity():
    p01,p11=rt.transition_probabilities(.01,"clustered")
    assert .99*p01+.01*p11==pytest.approx(.01)
    assert p11==.6
    with pytest.raises(ValueError,match="infeasible"):
        rt.transition_probabilities(.9,"clustered")
    a,ha=rt.generate_losses(500,.01,.25,"clustered",0)
    b,hb=rt.generate_losses(500,.01,1.,"clustered",0)
    np.testing.assert_array_equal(ha,hb)
    np.testing.assert_allclose(a[~ha],b[~hb])
    np.testing.assert_allclose((a[ha]-1)/.25,b[hb]-1)


def test_m928_same_var_quantile_score_cannot_distinguish_es():
    row=rt.evaluate_panel(2000,.05,1.,"iid",1)
    forecasts=row["forecasts"]
    assert len({r["quantile_score"] for r in forecasts.values()})==1
    assert len({r["forecast_var"] for r in forecasts.values()})==1
    assert forecasts["2.0"]["observed_joint_regret"]==0
    no_hits=rt.tail_diagnostics(np.zeros(10),.01,"iid")
    assert no_hits["observed_conditional_severity"] is None
    assert no_hits["observed_p_hit_given_previous_hit"] is None


def test_m929_fz0_upper_loss_sign_and_known_expected_score():
    x=np.array([.5,1.,2.,3.])
    q,es,alpha=1.,2.,.05
    y,v,e=-x,-q,-es
    canonical=-((y<=v)*(v-y))/(alpha*e)+v/e+np.log(-e)-1
    np.testing.assert_allclose(rt.fz0_score(x,q,es,alpha),canonical)
    for scale in rt.SCALES:
        expected=rt.expected_fz0(1.,1+scale,alpha,scale)
        assert expected==pytest.approx(np.log(1+scale))
        assert all(rt.expected_fz0(1.,other,alpha,scale)>=expected-1e-14 for other in rt.ES_FORECASTS)
        assert rt.expected_excess(1.,alpha,scale)==pytest.approx(alpha*scale)
        assert rt.expected_quantile(.8,alpha,scale)>rt.expected_quantile(1.,alpha,scale)
    with pytest.raises(ValueError):
        rt.fz0_score(x,2.,1.,alpha)


def test_m930_clustered_run_count_and_iid_invalid_label():
    x=np.array([0.,2.,3.,0.,2.,0.])
    result=rt.tail_diagnostics(x,.05,"clustered")
    assert result["hit_count"]==3 and result["adjacent_hit_pairs"]==1
    assert result["hit_runs"]==2 and result["mean_run_length"]==1.5
    assert result["observed_p_hit_given_previous_hit"]==pytest.approx(1/3)
    assert not result["iid_binomial_assumption_valid"]
    assert rt.tail_diagnostics(x,.05,"iid")["iid_binomial_assumption_valid"]


def test_m931_complete_mc_grid_rare_counts_and_regret(receipt):
    assert len(receipt["cells"])==16
    for cell in receipt["cells"]:
        assert cell["tail"]["no_hit_panel_rate"]["replicates"]==64
        k=str(cell["true_es"])
        assert cell["forecasts"][k]["known_expected_joint_regret"]["mean"]==pytest.approx(0)
        assert len({r["quantile_score"]["mean"] for r in cell["forecasts"].values()})==1
    iid=next(r for r in receipt["cells"] if r["n"]==500 and r["alpha"]==.01 and r["tail_scale"]==1 and r["dependence"]=="iid")
    cluster=next(r for r in receipt["cells"] if r["n"]==500 and r["alpha"]==.01 and r["tail_scale"]==1 and r["dependence"]=="clustered")
    assert cluster["tail"]["known_no_hit_probability"]>iid["tail"]["known_no_hit_probability"]
    assert cluster["tail"]["known_expected_adjacent_pairs"]>iid["tail"]["known_expected_adjacent_pairs"]


def test_m932_receipt_and_repeatable_panel(receipt):
    assert rt.verify_rare_tail_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["alpha"]=.9
    assert not rt.verify_rare_tail_receipt(changed)
    assert rt.evaluate_panel(500,.01,.25,"clustered",63)==rt.evaluate_panel(500,.01,.25,"clustered",63)
