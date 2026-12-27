"""Generated declarations; cannot prove real benchmark or right to trade."""
import copy
import hashlib
import json

import pytest

from quantai.research import asset_class_benchmark_plan as m


def make(profile):
    p=m.PROFILES[profile]
    economic=p["kind"]=="costed_portfolio_return"
    roles=m.COMMON+(m.ECONOMIC if economic else m.REFERENCE)+p["extra_evidence"]
    evidence={key:hashlib.sha256(key.encode()).hexdigest() for key in roles}
    a={"kind":p["kind"],"measure":p["measure"],"base_currency":"USD","horizon_sessions":21,
       "calendar_pin":evidence["matched_session_calendar"],"return_or_target_basis_pin":"a"*64,
       "cost_and_funding_basis_pin":evidence["net_cost_methodology"] if economic else None,
       "exposure_mandate_pin":evidence["same_exposure_mandate"] if economic else None}
    return {"schema":m.SCHEMA,"scope":"generated_only","profile":profile,"selected_primary":p["primary"],
            "secondary_comparator":"available_cash_no_action_total_return" if economic else "strictly_prior_fit_mean_reference_change",
            "frozen_at_utc":"2026-01-01T00:00:00Z","first_outcome_access_declared_at_utc":"2026-02-01T00:00:00Z",
            "candidate":a,"benchmark":copy.deepcopy(a),"evidence":evidence}


def run(plan):
    raw=json.dumps(plan,sort_keys=True).encode()
    return m.review(raw,hashlib.sha256(raw).hexdigest())


@pytest.mark.parametrize("profile",tuple(m.PROFILES))
def test_fixed_asset_class_comparator_and_no_authorization(profile):
    plan=make(profile)
    result=run(plan)
    assert result["status"]=="declared_ready_for_independent_benchmark_review_only"
    assert result["expected_primary"]==plan["selected_primary"]
    assert not result["source_rights_or_actual_benchmark_verified"]
    assert not result["actual_returns_or_metrics_computed"] and not result["trade_authorized"]


@pytest.mark.parametrize("profile,role",[("equity_long_only","distribution_entitlement_and_cash"),
                                        ("nominal_bond","clean_dirty_and_coupon_schedule"),
                                        ("fx_carry","matched_executable_forward_quotes"),
                                        ("commodity_futures","dated_contract_multiplier_and_roll_calendar"),
                                        ("market_neutral_equity","short_borrow_and_margin_terms"),
                                        ("fx_reference","as_known_vintage_review")])
def test_specific_missing_evidence_never_assumed(profile,role):
    plan=make(profile)
    plan["evidence"][role]=None
    result=run(plan)
    assert result["status"]=="withheld_missing_evidence"
    assert role in result["missing_evidence_roles"]


@pytest.mark.parametrize("mutation",["reference_as_pnl","wrong_currency","wrong_horizon","wrong_risk","wrong_cost","bad_calendar","late_freeze","wrong_primary"])
def test_unmatched_measure_or_benchmark_refused(mutation):
    p=make("fx_carry")
    if mutation=="reference_as_pnl":
        p["benchmark"].update(kind="reference_forecast",measure="reference_index_change_bp")
    elif mutation=="wrong_currency":
        p["benchmark"]["base_currency"]="EUR"
    elif mutation=="wrong_horizon":
        p["benchmark"]["horizon_sessions"]=20
    elif mutation=="wrong_risk":
        p["benchmark"]["exposure_mandate_pin"]="b"*64
    elif mutation=="wrong_cost":
        p["candidate"]["cost_and_funding_basis_pin"]="b"*64
    elif mutation=="bad_calendar":
        p["evidence"]["matched_session_calendar"]="b"*64
    elif mutation=="late_freeze":
        p["first_outcome_access_declared_at_utc"]=p["frozen_at_utc"]
    else:
        p["selected_primary"]="zero_reference_change"
    assert run(p)["status"]=="incomparable_or_unresolved_basis"


def test_crypto_is_reference_research_not_execution():
    p=make("crypto_reference")
    p["profile"]="crypto_executable"
    with pytest.raises(ValueError):
        run(p)


def test_pin_and_unknown_evidence_keys_refused():
    p=make("nominal_bond")
    raw=json.dumps(p).encode()
    with pytest.raises(ValueError):
        m.review(raw,"a"*64)
    p["evidence"]["unreviewed_role"]="a"*64
    with pytest.raises(ValueError):
        run(p)


def test_local_cli_missing_or_declared_candidate_no_metric(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    path=tmp_path/"plan.json"
    script=Path(__file__).resolve().parents[1]/"scripts/review_asset_class_benchmark_plan.py"
    p=make("nominal_bond")
    for missing in (False,True):
        if missing:
            p["evidence"]["clean_dirty_and_coupon_schedule"]=None
        raw=json.dumps(p,sort_keys=True).encode()
        path.write_bytes(raw)
        call=subprocess.run([sys.executable,"-I","-B",str(script),"--plan",str(path),
                             "--plan-sha256",hashlib.sha256(raw).hexdigest()],capture_output=True)
        result=json.loads(call.stdout)
        assert call.returncode==(2 if missing else 0)
        assert not result["actual_returns_or_metrics_computed"]
        assert path.read_bytes()==raw
