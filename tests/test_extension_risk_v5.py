import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from quantai.portfolio.aggregate_benchmark import (
    PANEL_HASHES,
    PROTOCOL,
    _score_record,
    aggregate_risk_benchmark,
    forecast_report,
    load_pinned_panel,
)

ROOT=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"


@pytest.fixture(scope="module")
def report():
    return aggregate_risk_benchmark(ROOT)


def test_pins_and_modified_bytes_fail_before_parsing(tmp_path):
    for panel_id, digest in PANEL_HASHES.items():
        x, metadata=load_pinned_panel(ROOT,panel_id)
        assert metadata["sha256"]==digest
        assert len(x)==1008
        assert hashlib.sha256((ROOT/f"{panel_id}.json").read_bytes()).hexdigest()==digest
    (tmp_path/"crypto_majors.json").write_bytes(b"not valid json")
    with pytest.raises(ValueError,match="checksum mismatch"):
        load_pinned_panel(tmp_path,"crypto_majors")
    with pytest.raises(ValueError,match="not in"):
        load_pinned_panel(ROOT,"unknown")


def test_fixed_grid_common_clock_no_winner_selected(report):
    assert len(report["panels"])==3
    assert "no winner selected" in report["scope"]
    assert "unadjusted and exploratory" in report["inference"]
    for p in report["panels"]:
        rows=p["forecast_comparisons"]
        assert [(r["window"],r["alpha"]) for r in rows]==[(60,.9),(60,.95),(120,.9),(120,.95)]
        assert all(r["n"]==888 for r in rows)
        assert len({(r["evaluation_start"],r["evaluation_end"]) for r in rows})==1
        assert all(r["paired_fz0"]["status"]=="computed" for r in rows)
        for r in rows:
            assert r["paired_fz0"]["n"]==888
            assert r["paired_fz0"]["mean_first_minus_second"]==pytest.approx(
                r["historical"]["fz0"]["mean"]-r["ewma_normal"]["fz0"]["mean"])


def test_domain_ineligible_explicit_no_dropping():
    f=pd.DataFrame({"var":[-.02,.01],"es":[-.01,.02],"loss":[-.03,.03]})
    a=_score_record(f,.95)
    assert a["fz0"]=={"status":"unsupported_domain","n_nonpositive_es":1,"mean":None}
    assert a["coverage"]["n"]==2
    # Always positive returns imply historical signed ES < 0.
    x=pd.DataFrame({"a":[.01]*125},index=pd.date_range("2020-01-01",periods=125))
    # Full grid needs a block length smaller than its common clock, but FZ0 is
    # unsupported here, so no pairwise bootstrap is attempted.
    for row in forecast_report(x):
        assert row["paired_fz0"]["status"]=="unsupported_domain"
        assert row["historical"]["coverage"]["n"]==5


def test_allocation_and_drawdown_reconciliation(report):
    for p in report["panels"]:
        rows=p["allocation_scenarios"]
        assert len(rows)==9
        assert all(r["summary"]["n_observations"]==888 and r["summary"]["evaluation_complete"] for r in rows)
        assert all(r["scheduled_rebalances"]==30 and r["executed_rebalances"]==30 for r in rows)
        for r in rows:
            assert max(r["reconciliation"].values())<1e-8
            d=r["drawdowns"]
            assert d["episodes"]==d["recovered"]+d["right_censored"]
            assert d["worst_depth"]==pytest.approx(r["summary"]["max_drawdown"])
        for method in PROTOCOL["allocation_methods"]:
            nav=[r["summary"]["terminal_nav"] for r in rows if r["method"]==method]
            assert nav==sorted(nav,reverse=True)


def test_stress_and_finite_serialization(report):
    for p in report["panels"]:
        s=p["stress"]
        for name,total in s["totals"].items():
            assert sum(s["pnl_components"][name].values())==pytest.approx(total["pnl"])
            assert total["signed_loss"]==-total["pnl"]
        assert s["totals"]["uniform_drop"]["pnl"]==pytest.approx(-100)
    wire=json.dumps(report,sort_keys=True,allow_nan=False)
    assert json.dumps(json.loads(wire),sort_keys=True,allow_nan=False)==wire
    expected=hashlib.sha256(json.dumps(PROTOCOL,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    assert report["protocol_sha256"]==expected
