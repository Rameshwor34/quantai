"""One-period partial identification; no fabricated delisting outcomes."""
import json
from decimal import Decimal

import pytest

from quantai.data.equity_missingness_bounds import fixed_position_return_bounds
from scripts.bound_missing_held_equity import audit, main


def test_weighted_equity_missing_loss_and_upside_cap():
    r=fixed_position_return_bounds([".4",".5","0"],[".05",None,None],cash_weight=".1",cash_return=".001",missing_upper_caps=[0,.2,1])
    assert Decimal(r["known_contribution_to_full_opening_nav"])==Decimal(".0201")
    assert Decimal(r["missing_opening_nav_weight"])==Decimal(".5")
    assert Decimal(r["conditional_gross_return_lower"])==Decimal("-.4799")
    assert r["conditional_gross_return_upper"] is None and r["upper_unbounded"]
    assert Decimal(r["upper_cap_sensitivity"][1]["conditional_upper"])==Decimal(".1201")
    assert r["missing_held_asset_count"]==1 and r["missing_unheld_asset_count"]==1


def test_all_missing_and_zero_weight_or_all_known():
    r=fixed_position_return_bounds([1,0],[None,None],cash_weight=0,cash_return=None)
    assert Decimal(r["conditional_gross_return_lower"])==-1
    assert r["upper_unbounded"]
    r=fixed_position_return_bounds([.5,0],[.02,None],cash_weight=.5,cash_return=.001)
    assert Decimal(r["conditional_gross_return_lower"])==Decimal(".0105")
    assert r["conditional_gross_return_upper"]==r["conditional_gross_return_lower"] and not r["upper_unbounded"]


@pytest.mark.parametrize("w,r,c,cr",[
    ([.5],[.1],.4,0),([-1],[.1],2,0),([.5],[-1.1],.5,0),([1],[float("inf")],0,0),
    ([.5],[.1],.5,None),([True],[.1],0,0),
])
def test_invalid_holdings_or_returns_rejected(w,r,c,cr):
    with pytest.raises(ValueError):
        fixed_position_return_bounds(w,r,cash_weight=c,cash_return=cr)


def synthetic_payload():
    return {"schema":"financial-missing-held-v1","data_scope":"synthetic","period_start":"2025-01-02T16:00:00Z",
            "period_end":"2025-01-03T16:00:00Z","currency":"USD","position_weights":[".4",".5"],
            "observed_returns":[".05",None],"cash_weight":".1","cash_return":".001","missing_upper_caps":[0,.2,1],
            "opening_weights_receipt_sha256":None,"returns_receipt_sha256":None,"rights_receipt_sha256":None,
            "weight_basis":"opening_nav_held_weights"}


def test_no_target_weights_and_real_requires_receipt_commitments():
    p=synthetic_payload()
    r=audit(p)
    assert r["rights_verified"] is False and r["opening_holdings_verified"] is False
    p["weight_basis"]="target_weights"
    with pytest.raises(ValueError,match="opening held"):
        audit(p)
    p=synthetic_payload()
    p["data_scope"]="locally_authorized_research"
    with pytest.raises(ValueError,match="commitments"):
        audit(p)
    for k in ("opening_weights_receipt_sha256","returns_receipt_sha256","rights_receipt_sha256"):
        p[k]="a"*64
    assert audit(p)["return_lineage_verified"] is False


def test_local_cli_and_invalid_input(tmp_path,capsys):
    path=tmp_path/"synthetic.json"
    p=synthetic_payload()
    path.write_text(json.dumps(p))
    assert main(["--input",str(path)])==0
    out=json.loads(capsys.readouterr().out)
    assert out["bounds"]["upper_unbounded"] and "position_weights" not in out
    p["missing_upper_caps"]={"cap":.2}
    path.write_text(json.dumps(p))
    with pytest.raises(SystemExit):
        main(["--input",str(path)])
