import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from quantai.portfolio.dependence_bounds import (
    coupling_es_report,
    coupling_scenarios,
    dependence_diagnostics,
    heldout_marginal_diagnostic,
    minimize_worst_marginal_es,
    run_dependence_bound_study,
    worst_coupling_bound,
)


def test_anticorrelated_two_asset_exact_comonotonic_bound_fractional_tail():
    x=pd.DataFrame({"a":[-.1,0.,.1],"b":[.1,0.,-.1]})
    w=pd.Series({"a":.5,"b":.5})
    s=coupling_scenarios(x,replicates=2,seed=2)
    d=coupling_es_report(w,s,alpha=.6)
    # Worst 1.2 equally weighted loss samples: .1 plus .2*0.
    assert d["worst_coupling_es"]==pytest.approx(.1/1.2)
    assert d["scenarios"]["observed_joint"]["signed_es"]==0.
    assert d["scenarios"]["comonotonic"]["signed_es"]==pytest.approx(.1/1.2)
    assert d["scenarios"]["alternating_rank"]["signed_es"]==0.
    assert d["comonotonic_equality_error"]==pytest.approx(0.)


def test_identical_returns_ties_and_marginal_multiset_rejection():
    x=pd.DataFrame({"a":[-.1,-.1,.2,.2],"b":[-.1,-.1,.2,.2]})
    w=pd.Series({"a":.8,"b":.2})
    a=coupling_scenarios(x,replicates=2,seed=42)
    b=coupling_scenarios(x,replicates=2,seed=42)
    for name in a:
        pd.testing.assert_frame_equal(a[name],b[name])
    d=coupling_es_report(w,a,alpha=.95)
    assert d["observed_diversification_gap"]==pytest.approx(0.)
    assert d["scenarios"]["observed_joint"]["dependence"]["marginal_tail_event_rate_mean"]==.5
    corrupted=dict(a)
    corrupted["random_permutation_1"]=a["random_permutation_1"]+.01
    with pytest.raises(ValueError,match="multisets"):
        coupling_es_report(w,corrupted,alpha=.95)
    constant=dependence_diagnostics(x*0.)
    assert constant["undefined_correlation_pairs"]==1
    assert constant["mean_defined_pearson_correlation"] is None


def test_exact_bounded_linear_marginal_optimizer_and_invalid_bounds():
    x=pd.DataFrame({"a":[-.1]*4,"b":[-.2]*4,"c":[.1]*4})
    w,d=minimize_worst_marginal_es(x,alpha=.95,bounds=(.1,.6))
    assert w.tolist()==pytest.approx([.3,.1,.6])
    assert d["objective_worst_coupling_es"]==pytest.approx(-.01)
    assert d["max_improving_exchange"]==0.
    with pytest.raises(ValueError):
        minimize_worst_marginal_es(x,alpha=.95,bounds=(0.,.2))
    with pytest.raises(ValueError,match="nonnegative"):
        worst_coupling_bound(pd.Series({"a":-.1,"b":.6,"c":.5}),x,alpha=.95)


def test_heldout_shift_does_not_invalidate_fixed_training_identity():
    x=pd.DataFrame({"a":[-.1,.1],"b":[.1,-.1]})
    y=pd.DataFrame({"a":[-.5,-.4],"b":[-.5,-.4]})
    w,d=minimize_worst_marginal_es(x,alpha=.95,bounds=(0.,1.))
    r=heldout_marginal_diagnostic(w,x,y,alpha=.95)
    assert r["training_empirical_marginal_bound"]==pytest.approx(.1)
    assert r["heldout_empirical_marginal_bound_hindsight"]==pytest.approx(.5)
    assert r["heldout_es_minus_training_bound"]==pytest.approx(.4)
    assert r["individual_losses_above_training_bound"]==2
    # Observing changed heldout data must never change the fitted training target.
    w2,d2=minimize_worst_marginal_es(x,alpha=.95,bounds=(0.,1.))
    pd.testing.assert_series_equal(w,w2)
    assert d==d2


def test_actual_fixed_three_panel_grid_and_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    report=run_dependence_bound_study(root)
    assert len(report["panels"])==3
    for panel in report["panels"]:
        assert len(panel["rebalances"])==4
        assert len(panel["paired_sensitivity"])==2
        for row in panel["rebalances"]:
            assert row["train_end"]<row["heldout_start"]
            p=row["policies"]
            assert len(p)==3
            for r in p.values():
                assert r["heldout"]["n"]==30
                assert len(r["training_coupling"]["scenarios"])==7
                assert abs(r["training_coupling"]["comonotonic_equality_error"])<1e-9
            optimum=p["marginal_worst_coupling_min_es"]["training_coupling"]["worst_coupling_es"]
            assert all(optimum<=r["training_coupling"]["worst_coupling_es"]+1e-9 for r in p.values())
    wire=json.dumps({k:v for k,v in report.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==report["receipt_sha256"]
