"""Known-variance model planning, not real-market inference."""
import pytest
from scipy.stats import norm

from quantai.validate.financial_precision import paired_precision_plan


def plan(**kw):
    p=dict(margin_bp=5,assumed_daily_difference_sd_bp=[50],assumed_ar1=[0,.6],
           assumed_true_gap_bp=[0,2.5],alpha=.05,target_equivalence_power=.8,
           max_sessions=10000,sessions_per_year=252)
    p.update(kw)
    return paired_precision_plan(**p)


def test_iid_hand_oracle_and_positive_dependence():
    cells=plan()["cells"]
    iid= cells[0]
    # For true mean zero, P(|mean_hat| < margin - z*se) = 2Phi(margin/se-z)-1.
    expected=(50/5*(norm.ppf(.95)+norm.ppf(.9)))**2
    assert iid["minimum_sessions"]==int(expected)+1
    assert cells[1]["minimum_sessions"] > iid["minimum_sessions"]
    assert cells[2]["minimum_sessions"] > iid["minimum_sessions"]
    assert all(c["equivalence_power_at_minimum_or_cap"]>=.8 for c in cells)
    assert plan()["real_data_used"] is False


def test_unattained_precision_is_not_claimed():
    out=plan(max_sessions=10)
    assert all(c["minimum_sessions"] is None and not c["reached"] for c in out["cells"])
    assert out["equivalence_established"] is False


@pytest.mark.parametrize("bad", [{"assumed_ar1":[1.]},{"assumed_true_gap_bp":[5]},
                                 {"assumed_daily_difference_sd_bp":[0]},
                                 {"margin_bp":0},{"target_equivalence_power":1}])
def test_invalid_assumptions(bad):
    with pytest.raises(ValueError):
        plan(**bad)
