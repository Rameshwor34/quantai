import copy
import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from quantai.research.reit_rate_sensitivity import evaluate

FIXTURE = Path(__file__).parents[1] / "scripts/fixtures/financial_reit_rate_generated.json"


@pytest.fixture
def doc():
    return json.loads(FIXTURE.read_bytes())


def run(doc):
    return evaluate(json.dumps(doc).encode())


def frac(v):
    return None if v is None else F(v["numerator"], v["denominator"])


def test_exact_income_bridge_and_benchmark(doc):
    r = run(doc)["periods"][0]
    h = r["holding_details"]["FICTION-E1"]
    assert frac(h["price_return"]) == F(-2, 100)
    assert [frac(h["known_paid"][k]) for k in ("ordinary_income", "special_income", "return_of_capital")] == [F(1), F(1, 2), F(1, 4)]
    assert frac(h["gross_paid_distribution_inclusive_return"]) == F(-1, 400)
    returns = r["returns"]
    assert frac(returns["fictional_equity_reit"]["total_return"]) == F(23, 1600)
    assert frac(returns["fictional_mortgage_reit"]["total_return"]) == F(-3, 200)
    assert frac(returns["separate_benchmark"]["total_return"]) == F(-1, 3200)
    assert frac(r["active_vs_separate_income_inclusive_benchmark"]["fictional_equity_reit"]) == F(47, 3200)
    assert frac(r["annual_incremental_interest_expense_bp_of_equity_stipulated_repricing"]["FICTION-M1"]) == 28


@pytest.mark.parametrize("mutation", ["missing_mark", "missing_holding", "unknown_coverage", "unknown_unit",
                                      "pending", "late_entitlement", "late_coverage"])
def test_missing_outcome_withholds_no_renormalization(doc, mutation):
    p = doc["periods"][0]
    h = p["holdings"][0]
    if mutation == "missing_mark":
        h["closing"] = None
    elif mutation == "missing_holding":
        p["holdings"].pop(0)
    elif mutation == "unknown_coverage":
        h["coverage"]["state"] = "unknown"
    elif mutation == "unknown_unit":
        h["coverage"]["unit_continuity"] = "unknown"
    elif mutation == "pending":
        h["distributions"][0]["settlement_utc"] = None
    elif mutation == "late_entitlement":
        h["distributions"][0]["observed_utc"] = doc["fit_freeze_utc"]
    else:
        h["coverage"]["observed_utc"] = doc["fit_freeze_utc"]
    r = run(doc)
    row = r["periods"][0]["returns"]
    assert row["separate_benchmark"]["total_return"] is None
    assert frac(row["separate_benchmark"]["missing_positive_weight_mass"]) == F(1, 4)
    assert row["fictional_equity_reit"]["total_return"] is None
    assert frac(row["fictional_mortgage_reit"]["total_return"]) == F(-3, 200)
    assert r["rate_associations"]["separate_benchmark"]["status"] == "withheld_incomplete_fixed_fit_roster"


@pytest.mark.parametrize("mutation", ["late_roster", "late_identity", "inactive", "partial_weights", "renorm"])
def test_opening_admission(doc, mutation):
    p = doc["periods"][0]
    roster = p["opening_roster"]
    if mutation == "late_roster":
        roster["observed_utc"] = p["start_utc"]
    elif mutation == "late_identity":
        doc["securities"][0]["observed_utc"] = p["start_utc"]
    elif mutation == "inactive":
        doc["securities"][0]["effective_from_utc"] = p["end_utc"]
    elif mutation == "partial_weights":
        roster["benchmark_weights"].pop()
    else:
        roster["benchmark_weights"][0]["weight"] = "0.1"
    r = run(doc)["periods"][0]
    assert r["returns"]["separate_benchmark"]["total_return"] is None
    if mutation in ("partial_weights", "renorm"):
        assert not r["benchmark_weights_complete_normalized"]
        assert r["returns"]["equal_weight_all"]["total_return"] is not None
    else:
        assert r["returns"]["equal_weight_all"]["total_return"] is None


@pytest.mark.parametrize("mutation", ["adjusted_field", "duplicate_distribution", "wrong_period", "premature_payment",
                                      "duplicate_member", "duplicate_weight", "unknown_category", "unexpected_holding",
                                      "wrong_mark_clock", "wrong_rate_clock", "shared_mark_conflict", "shared_rate_conflict",
                                      "outside_roster", "wrong_fit_roster", "fit_leak_gap", "wrong_freeze", "wrong_scope"])
def test_invalid_contract_rejected(doc, mutation):
    p = doc["periods"][0]
    h = p["holdings"][0]
    r = p["opening_roster"]
    if mutation == "adjusted_field":
        h["opening"]["adjusted_price"] = "100"
    elif mutation == "duplicate_distribution":
        h["distributions"].append(copy.deepcopy(h["distributions"][0]))
    elif mutation == "wrong_period":
        h["distributions"][0]["ex_utc"] = p["start_utc"]
    elif mutation == "premature_payment":
        h["distributions"][0]["settlement_utc"] = p["start_utc"]
    elif mutation == "duplicate_member":
        r["declared_members"].append(r["declared_members"][0])
    elif mutation == "duplicate_weight":
        r["benchmark_weights"].append(copy.deepcopy(r["benchmark_weights"][0]))
    elif mutation == "unknown_category":
        doc["securities"][0]["category"] = "unknown"
    elif mutation == "unexpected_holding":
        h["security_id"] = "unlisted"
    elif mutation == "wrong_mark_clock":
        h["opening"]["source_utc"] = p["end_utc"]
    elif mutation == "wrong_rate_clock":
        p["rate_open"]["source_utc"] = p["end_utc"]
    elif mutation == "shared_mark_conflict":
        doc["periods"][1]["holdings"][0]["opening"]["raw_unadjusted_unit_price"] = "99"
    elif mutation == "shared_rate_conflict":
        doc["periods"][1]["rate_open"]["rate_bp"] = 421
    elif mutation == "outside_roster":
        r["benchmark_weights"][0]["security_id"] = "unknown"
    elif mutation == "wrong_fit_roster":
        doc["fit_period_ids"].pop()
    elif mutation == "fit_leak_gap":
        doc["periods"][2]["start_utc"] = doc["periods"][1]["start_utc"]
    elif mutation == "wrong_freeze":
        doc["fit_freeze_utc"] = p["end_utc"]
    else:
        doc["classification"] = "actual_market"
    with pytest.raises(ValueError):
        run(doc)


def test_frozen_regression_independent_normal_equations_and_later_no_refit(doc):
    r = run(doc)
    m = r["rate_associations"]["equal_weight_all"]
    xy = [(frac(p["rate_change_bp"]), frac(p["returns"]["equal_weight_all"]["total_return"]) * 10000)
          for p in r["periods"][:4]]
    # determinant form independent of centered implementation.
    n = len(xy)
    sx, sy = sum(x for x, _ in xy), sum(y for _, y in xy)
    b = (n*sum(x*y for x,y in xy)-sx*sy)/(n*sum(x*x for x,_ in xy)-sx*sx)
    a = (sy-b*sx)/n
    assert frac(m["return_bp_per_rate_bp"]) == b
    assert frac(m["intercept_return_bp"]) == a
    future = doc["periods"][-1]
    future["holdings"][0]["closing"]["raw_unadjusted_unit_price"] = "200"
    future["rate_close"]["rate_bp"] = 200
    later = run(doc)["rate_associations"]["equal_weight_all"]
    assert frac(later["return_bp_per_rate_bp"]) == b
    assert later["later_scores"] != m["later_scores"]


def test_later_gap_withholds_all_scores_retains_rows(doc):
    doc["periods"][-1]["rate_close"] = None
    r = run(doc)["rate_associations"]["separate_benchmark"]
    assert r["status"] == "fixed_prior_fit"
    assert not r["later_complete_matched_scores"]
    assert len(r["later_rows"]) == 4
    assert all(x is None for x in r["later_scores"].values())


def test_zero_variation_withholds(doc):
    for p in doc["periods"][:4]:
        p["rate_open"]["rate_bp"] = p["rate_close"]["rate_bp"] = 400
    r = run(doc)["rate_associations"]
    assert all(v["status"] == "withheld_zero_prior_rate_variation" for v in r.values())


def test_future_rate_unavailable_in_fit(doc):
    p = doc["periods"][3]
    p["rate_close"]["observed_utc"] = doc["fit_freeze_utc"]
    r = run(doc)
    assert all(v["status"] == "withheld_incomplete_fixed_fit_roster" for v in r["rate_associations"].values())


def test_duplicate_json_rejected():
    with pytest.raises(ValueError):
        evaluate(b'{"schema":"a","schema":"b"}')


def test_duplicate_entitlement_across_periods(doc):
    doc["periods"][1]["holdings"][0]["distributions"][0]["id"] = doc["periods"][0]["holdings"][0]["distributions"][0]["id"]
    with pytest.raises(ValueError, match="duplicate security entitlement"):
        run(doc)


def test_native_benchmark_constituent_replay_parity(doc):
    from quantai.portfolio.benchmark_constituent_replay import evaluate as native

    p = doc["periods"][0]
    start, end = p["start_utc"], p["end_utc"]
    source = p["opening_roster"]
    clock = {k: source[k] for k in ("published_utc", "observed_utc", "source_ref")}
    ids = source["declared_members"]
    ins = [dict(instrument_id=i, kind="fund", currency="USD", venue="XNYS", closure=None,
                launch=dict(effective_utc="2024-01-01T00:00:00Z", **clock)) for i in ids]
    ins.append(dict(instrument_id="CASH", kind="cash", currency="USD", venue=None, closure=None, launch=None))
    outcomes = [dict(instrument_id=i, period_id="P1", start_utc=start, end_utc=end,
                     currency="USD", kind="declared_base_total_return", total_return=v,
                     opening_mark=None, liquidation_cash_per_opening_unit=None,
                     other_paid_distribution_per_opening_unit=None, settlement_utc=None,
                     published_utc=end, observed_utc=end, source_ref="fictional independent hand return")
                for i,v in zip(ids, ["-0.0025", "0.03125", "-0.015"], strict=True)]
    native_doc = dict(schema="quantai-opening-constituent-replay-v1", classification="generated_fixture",
                      base_currency="USD", benchmark_id=doc["benchmark_id"], evaluation_cutoff_utc=doc["fit_freeze_utc"],
                      weight_basis="declared_daily_replication_proxy", investor_profile_ref="fictional",
                      period_frequency_basis="declared_equal_session_periods", periods_per_year=52,
                      cash_id="CASH", instruments=ins,
                      periods=[dict(period_id="P1", start_utc=start,end_utc=end,policy="rebalance")],
                      weights=[dict(period_id="P1", effective_utc=start, **clock,
                                    declared_members=ids+["CASH"],
                                    weights=[dict(instrument_id=i,weight=w) for i,w in zip(ids+["CASH"], ["0.25","0.25","0.5","0"], strict=True)])],
                      access=[], outcomes=outcomes, reference_returns=[])
    r = native(json.dumps(native_doc).encode())
    row = r["periods"][0]
    assert frac(row["benchmark_constituent_return"]) == frac(run(doc)["periods"][0]["returns"]["separate_benchmark"]["total_return"])
