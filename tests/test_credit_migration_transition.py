import copy
import json
from pathlib import Path

import pytest

from quantai.data.credit_migration_transition import credit_migration_transition


@pytest.fixture
def case():
    data = json.loads(
        (Path(__file__).parents[1] / "scripts/fixtures/dated_classification.synthetic.json").read_text()
    )
    return {
        "scope": "fictional_credit_migration_transition",
        "classification": data,
        "before_issue": 200,
        "after_issue": 300,
        "sale_inputs": {"x": {"capacity_minor": 450, "cost_bps": 25}},
    }


def test_watch_then_downgrade_and_withdrawal(case):
    r = credit_migration_transition(case)
    assert r["before"]["credit_withheld_weight"] == "3/5"
    assert r["after"]["credit_ineligible_weight"] == "3/5"
    assert r["after"]["credit_withheld_weight"] == "2/5"
    assert r["opening_value_minor"] == 1000
    assert r["modeled_sale_minor"] == 450
    assert r["modeled_cost_minor"] == 2
    assert r["modeled_unsettled_proceeds_minor"] == 448
    assert r["remaining_security_minor"] == 550
    assert r["modeled_post_cost_value_minor"] == 998
    assert r["known_ineligible_residual_minor"] == 150
    assert r["unresolved_rating_minor"] == 400
    assert r["gross_turnover"] == "9/20"
    assert r["mandate_resolution"] == "unresolved"
    assert r["holdings"][0]["before_eligibility"] == "withheld"
    assert r["holdings"][1]["modeled_sale_minor"] == 0
    assert r["actual_market_validated"] is False
    assert r["trade_authorized"] is False


@pytest.mark.parametrize(
    "capacity,cost,sale,fee,residual",
    [
        (0, 0, 0, 0, 600),
        (600, 0, 600, 0, 0),
        (1000, 25, 600, 2, 0),
        (1, 1, 1, 1, 599),
        (450, 10000, 450, 450, 150),
    ],
)
def test_cost_and_capacity(case, capacity, cost, sale, fee, residual):
    case["sale_inputs"]["x"] = {"capacity_minor": capacity, "cost_bps": cost}
    r = credit_migration_transition(case)
    assert r["modeled_sale_minor"] == sale
    assert r["modeled_cost_minor"] == fee
    assert r["known_ineligible_residual_minor"] == residual
    assert r["modeled_unsettled_proceeds_minor"] == sale - fee
    assert r["modeled_post_cost_value_minor"] == 1000 - fee


def test_missing_capacity_is_unknown_not_zero(case):
    case["sale_inputs"] = {}
    r = credit_migration_transition(case)
    assert r["holdings"][0]["sale_status"] == "withheld_missing_inputs"
    assert r["missing_sale_input_minor"] == 600
    assert r["modeled_sale_minor"] == 0
    assert r["known_ineligible_residual_minor"] == 600


def test_watch_not_sale(case):
    case["before_issue"] = 100
    case["after_issue"] = 200
    r = credit_migration_transition(case)
    assert r["after"]["credit_withheld_weight"] == "3/5"
    assert r["modeled_sale_minor"] == 0
    assert r["known_ineligible_residual_minor"] == 0
    assert r["unresolved_rating_minor"] == 600


def test_resolution_with_fully_known_ratings(case):
    case["classification"]["rating_events"].pop()
    case["sale_inputs"]["x"]["capacity_minor"] = 600
    r = credit_migration_transition(case)
    assert r["mandate_resolution"] == "modeled_security_eligibility_resolved"
    assert r["unresolved_rating_minor"] == 0
    assert r["known_ineligible_residual_minor"] == 0
    assert r["modeled_unsettled_proceeds_minor"] == 598


@pytest.mark.parametrize("bad", [-1, True, 1.2, "10", None, 10**12 + 1])
def test_invalid_capacity(case, bad):
    case["sale_inputs"]["x"]["capacity_minor"] = bad
    with pytest.raises(ValueError):
        credit_migration_transition(case)


@pytest.mark.parametrize("bad", [-1, True, 1.2, "10", None, 10001])
def test_invalid_cost(case, bad):
    case["sale_inputs"]["x"]["cost_bps"] = bad
    with pytest.raises(ValueError):
        credit_migration_transition(case)


@pytest.mark.parametrize("before,after", [(300, 200), (200, 200), (100, 300), (201, 300), (True, 300)])
def test_invalid_decision_pair(case, before, after):
    case["before_issue"], case["after_issue"] = before, after
    with pytest.raises(ValueError):
        credit_migration_transition(case)


def test_no_unaccounted_position_changes(case):
    data = case["classification"]["decisions"][-1]["holdings"]
    data[0]["opening_value_minor"] -= 10
    data[1]["opening_value_minor"] += 10
    with pytest.raises(ValueError, match="same opening"):
        credit_migration_transition(case)


def test_reordered_holdings_do_not_change_result(case):
    old = credit_migration_transition(case)
    case["classification"]["decisions"][-1]["holdings"].reverse()
    new = credit_migration_transition(case)
    assert old["holdings"] == new["holdings"]
    assert old["modeled_cost_minor"] == new["modeled_cost_minor"]


def test_unknown_assets_refused(case):
    case["sale_inputs"]["z"] = {"capacity_minor": 1, "cost_bps": 1}
    with pytest.raises(ValueError, match="unknown asset"):
        credit_migration_transition(case)


def test_future_rating_not_used(case):
    old = credit_migration_transition(case)
    future = copy.deepcopy(case["classification"]["rating_events"][0])
    future.update({"id": "future", "effective": 0, "available": 301, "rating": "C"})
    case["classification"]["rating_events"].append(future)
    assert credit_migration_transition(case) == old


def test_wrong_scope_and_extra_field_refused(case):
    case["scope"] = "actual"
    with pytest.raises(ValueError):
        credit_migration_transition(case)
    case["scope"] = "fictional_credit_migration_transition"
    case["unverified"] = True
    with pytest.raises(ValueError):
        credit_migration_transition(case)


@pytest.mark.parametrize("capacity", [0, 1, 17, 250, 450, 599, 600, 1000])
def test_independent_cost_monotonicity_grid(case, capacity):
    from math import ceil

    amounts = []
    for bps in (0, 1, 5, 25, 100, 1000, 10000):
        case["sale_inputs"]["x"] = {"capacity_minor": capacity, "cost_bps": bps}
        result = credit_migration_transition(case)
        independently_sold = min(600, capacity)
        independently_fee = ceil(independently_sold * bps / 10000)
        assert result["modeled_cost_minor"] == independently_fee
        assert result["remaining_security_minor"] + result["modeled_unsettled_proceeds_minor"] == (
            1000 - independently_fee
        )
        amounts.append(result["modeled_post_cost_value_minor"])
    assert amounts == sorted(amounts, reverse=True)


def test_cli_isolated_checkout(tmp_path, case):
    import os
    import subprocess
    import sys

    root = Path(__file__).parents[1]
    cmd = [
        sys.executable,
        "-I",
        str(root / "scripts/audit_credit_migration_transition.py"),
        "--classification",
        str(root / "scripts/fixtures/dated_classification.synthetic.json"),
        "--before",
        "200",
        "--after",
        "300",
        "--sale-inputs",
        str(root / "scripts/fixtures/credit_migration_sale_inputs.synthetic.json"),
    ]
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    output = subprocess.check_output(cmd, cwd=tmp_path, env=env)
    assert json.loads(output) == credit_migration_transition(case)


@pytest.mark.parametrize(
    "script,fixture,expected_digest",
    [
        (
            "audit_dated_classification.py",
            "dated_classification.synthetic.json",
            "3702dc14cfc9df7c73706c1fa1499f6bed7419ccb05ff12881dc5af13f7a21d0",
        ),
        (
            "audit_dated_mandate_replay.py",
            "financial_dated_mandate_synthetic.json",
            "cca984b8d00743f94c68a39ae2abf17b24bbcf69b970a6202ed508135083a006",
        ),
    ],
)
def test_existing_related_cli_runs_identically_isolated(tmp_path, script, fixture, expected_digest):
    import hashlib
    import subprocess
    import sys

    root = Path(__file__).parents[1]
    out = subprocess.check_output(
        [
            sys.executable,
            "-I",
            str(root / "scripts" / script),
            "--input",
            str(root / "scripts/fixtures" / fixture),
        ],
        cwd=tmp_path,
    )
    assert hashlib.sha256(out.replace(b"\r\n", b"\n")).hexdigest() == expected_digest


@pytest.mark.parametrize(
    "payload",
    [
        '{"x":{"capacity_minor":1,"capacity_minor":2,"cost_bps":1}}',
        '{"x":{"capacity_minor":NaN,"cost_bps":1}}',
        "",
    ],
)
def test_cli_rejects_ambiguous_json(tmp_path, payload):
    import subprocess
    import sys

    root = Path(__file__).parents[1]
    f = tmp_path / "bad.json"
    f.write_text(payload)
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            str(root / "scripts/audit_credit_migration_transition.py"),
            "--classification",
            str(root / "scripts/fixtures/dated_classification.synthetic.json"),
            "--before",
            "200",
            "--after",
            "300",
            "--sale-inputs",
            str(f),
        ],
        cwd=tmp_path,
        capture_output=True,
    )
    assert result.returncode == 2
    assert not result.stdout
