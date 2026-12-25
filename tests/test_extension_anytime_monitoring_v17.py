"""Known conditional-null and anytime evidence witnesses."""
from copy import deepcopy

import numpy as np
import pytest
from scipy.stats import binom

from quantai.validate import anytime_monitoring as am


@pytest.fixture(scope="module")
def receipt():
    return am.run_monitoring_study()


def test_m647_fixed_conditional_null_and_marginal_violation():
    x,p=am.generate_path("conditional_null",0)
    assert (p<=.5).all()
    assert np.array_equal(p[1:],np.where(x[:-1]>0,.35,.5))
    x,p=am.generate_path("markov_marginal_null_violation",0)
    assert p[0]==.5
    assert np.array_equal(p[1:],np.where(x[:-1]>0,.8,.2))
    assert (p>.5).any()
    assert len(am.LOOKS)==16 and am.LOOKS[-1]==400
    with pytest.raises(ValueError,match="predeclared"):
        am.generate_path("unknown",0)


def test_m648_exact_binomial_terminal_and_look_multiplicity():
    x=np.r_[np.ones(250),-np.ones(150)]
    p=am.exact_look_p(x)
    assert p[-1]==pytest.approx(binom.sf(249,400,.5))
    result=am.monitor_path(x)["first_crossing"]
    assert result["naive_repeated_binomial"]<=result["bonferroni_looks"]
    assert result["terminal_binomial"]==400


def test_m649_e_process_nonnegative_supermartingale_witness():
    positive=np.exp(am.log_mixture_e(np.array([1.]))[-1])
    negative=np.exp(am.log_mixture_e(np.array([-1.]))[-1])
    assert .5*(positive+negative)==pytest.approx(1)
    assert .35*positive+.65*negative<1
    x=np.array([1.,1.,-1.,1.])
    changed=x.copy()
    changed[-1]=-1
    np.testing.assert_array_equal(am.adaptive_bets(x),am.adaptive_bets(changed))
    np.testing.assert_array_equal(am.log_adaptive_e(x)[:-1],am.log_adaptive_e(changed)[:-1])
    np.testing.assert_array_equal(am.log_mixture_e(x)[:-1],am.log_mixture_e(changed)[:-1])
    with pytest.raises(ValueError,match="bounded"):
        am.log_mixture_e(np.array([1.1]))


def test_m650_first_crossing_and_anytime_p_monotone():
    x=np.ones(400)
    for trace in (am.log_mixture_e(x),am.log_adaptive_e(x)):
        p=am.anytime_p(trace)
        assert p[0]==1 and (np.diff(p)<=0).all()
        assert p[-1]<.05
    crossings=am.monitor_path(x)["first_crossing"]
    assert all(v is not None and 0<v<=400 for v in crossings.values())
    assert all(v is None for v in am.monitor_path(-x)["first_crossing"].values())


def test_m651_complete_mc_rates_and_assumption_labels(receipt):
    cells={c["regime"]:c for c in receipt["cells"]}
    assert len(cells)==5
    for regime,cell in cells.items():
        assert cell["conditional_null_valid"]==(regime in ("iid_null","conditional_null"))
        for m in cell["methods"].values():
            r=m["crossing"]
            assert r["replicates"]==512 and r["mc_ci_low"]<=r["rate"]<=r["mc_ci_high"]
    assert cells["markov_marginal_null_violation"]["marginal_zero_but_conditional_null_invalid"]
    assert cells["iid_null"]["methods"]["naive_repeated_binomial"]["crossing"]["rate"]>cells["iid_null"]["methods"]["terminal_binomial"]["crossing"]["rate"]
    assert cells["iid_alt60"]["methods"]["mixture_e_process"]["crossing"]["rate"]>cells["iid_null"]["methods"]["mixture_e_process"]["crossing"]["rate"]


def test_m652_receipt_tamper_and_repeatable_path(receipt):
    assert am.verify_monitoring_receipt(receipt)
    altered=deepcopy(receipt)
    altered["cells"][0]["conditional_null_valid"]=False
    assert not am.verify_monitoring_receipt(altered)
    x,_=am.generate_path("iid_null",63)
    assert am.monitor_path(x)==am.monitor_path(x)
