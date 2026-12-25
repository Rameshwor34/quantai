import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from quantai.portfolio.robust_certificates import (
    certified_minimax,
    fixed_shocks,
    independent_tail_dual,
    outside_support_diagnostics,
    run_outside_support_study,
    stress_loss_comparison,
)


def test_analytic_primal_dual_two_scenario_optimum():
    a=pd.DataFrame({"a":[-.2]*4,"b":[0.]*4})
    b=pd.DataFrame({"a":[0.]*4,"b":[-.1]*4})
    w,d=certified_minimax({"a":a,"b":b},alpha=.95,bounds=(0.,1.))
    assert w.tolist()==pytest.approx([1/3,2/3])
    assert d["primal"]["independent_worst_es"]==pytest.approx(1/15)
    assert d["dual"]["dual_lower_bound"]==pytest.approx(1/15)
    assert abs(d["primal_dual_gap"])<1e-8
    assert sum(d["dual"]["mixture_mass"].values())==pytest.approx(1.)
    assert max(d["dual"]["max_residuals"].values())<1e-8


def test_nonzero_lower_and_upper_box_bound_certificate():
    x=pd.DataFrame({"a":[.1]*4,"b":[.2]*4})
    w,d=certified_minimax({"a":x},alpha=.95,bounds=(.2,.8))
    assert w.tolist()==pytest.approx([.2,.8])
    assert d["dual"]["dual_lower_bound"]==pytest.approx(-.18)
    assert abs(d["primal_dual_gap"])<1e-8
    with pytest.raises(ValueError):
        independent_tail_dual({"a":x},alpha=.95,bounds=(0,.4))


def test_fractional_tail_mass_and_unequal_scenario_rows():
    a=pd.DataFrame({"a":[-.1,-.2,.01],"b":[.02,-.01,-.03]})
    b=pd.DataFrame({"a":[-.02,-.04,.01,.03,.04],"b":[-.1,-.2,-.01,-.01,0.]})
    _,d=certified_minimax({"a":a,"b":b},alpha=.73,bounds=(.1,.9))
    assert abs(d["primal_dual_gap"])<1e-8


def test_coordinate_witness_and_uniform_shock_no_advantage():
    x=pd.DataFrame({"a":[-.1,.05],"b":[-.08,.06]})
    shocks=fixed_shocks(x.columns)
    support=outside_support_diagnostics(x,shocks)
    assert all(r["outside_convex_hull_proven"] for r in support["coordinate_witnesses"])
    inner=pd.DataFrame({"a":[0.],"b":[0.]},index=["inside_coordinate"])
    assert not outside_support_diagnostics(x,inner)["coordinate_witnesses"][0]["outside_convex_hull_proven"]
    a=pd.Series({"a":.2,"b":.8})
    b=pd.Series({"a":.8,"b":.2})
    r=stress_loss_comparison(a,b,x,shocks,alpha=.95)
    assert r[0]["classical_loss"]==r[0]["robust_loss"]==pytest.approx(.6)
    assert r[1]["robust_minus_classical_loss"]>0
    assert r[2]["robust_minus_classical_loss"]<0


def test_full_pinned_matrix_certificates_and_separate_oos_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    report=run_outside_support_study(root)
    assert len(report["panels"])==3
    for p in report["panels"]:
        assert len(p["rebalance_witnesses"])==4
        assert p["paired_realized_oos"]["n"]==120
        assert len(p["paired_hypothetical_sensitivity"])==3
        for row in p["rebalance_witnesses"]:
            assert row["last_train"]<row["first_oos"]
            assert abs(row["classical_certificate"]["primal_dual_gap"])<1e-6
            assert abs(row["robust_certificate"]["primal_dual_gap"])<1e-6
            assert row["worst_training_family_es_improvement"]>=-1e-6
            assert len(row["hypothetical_shocks"])==3
            assert all(s["outside_convex_hull_proven"] for s in row["shock_support"]["coordinate_witnesses"])
            assert all(r["n"]==30 for r in row["realized_oos_fixed_target"].values())
        assert abs(p["paired_hypothetical_sensitivity"][0]["mean_robust_minus_classical_loss"])<1e-12
    receipt={k:v for k,v in report.items() if k!="receipt_sha256"}
    wire=json.dumps(receipt,sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==report["receipt_sha256"]
