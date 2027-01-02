from copy import deepcopy
from itertools import product

import pytest

from quantai.backtest.intrabar_outcome_bounds import intrabar_outcome_bounds


def scenario():
    return {
        "scope": "fictional_long_intrabar_outcome",
        "decision_at": 9,
        "bar_start": 10,
        "bar_end": 20,
        "bar_available_at": 21,
        "evaluation_at": 22,
        "bar": {"open_minor": 100, "high_minor": 112, "low_minor": 88, "close_minor": 104},
        "position": {
            "basis_minor_per_unit": 100,
            "quantity": 10,
            "stop_minor": 95,
            "target_minor": 110,
            "exit_fee_minor_per_unit": 1,
        },
        "event_tape": None,
    }


def tape(prices):
    return {
        "availability_at": 21,
        "complete_declared": True,
        "events": [{"sequence": i, "event_at": 10 + i, "price_minor": p} for i, p in enumerate(prices)],
    }


def test_ambiguous_both_bounds():
    r = intrabar_outcome_bounds(scenario())
    assert r["first_trigger_order_ambiguous"]
    assert r["stop_trigger_price_ambiguous"]
    assert r["possible_outcomes"] == [
        {
            "outcome": "stop",
            "modeled_value_minor_per_unit_min": 88,
            "modeled_value_minor_per_unit_max": 95,
            "pnl_minor_min": -130,
            "pnl_minor_max": -60,
        },
        {
            "outcome": "target",
            "modeled_value_minor_per_unit_min": 110,
            "modeled_value_minor_per_unit_max": 110,
            "pnl_minor_min": 90,
            "pnl_minor_max": 90,
        },
    ]
    assert r["pnl_minor_min"] == -130
    assert r["pnl_minor_max"] == 90
    assert r["actual_fill_verified"] is False
    assert r["trade_authorized"] is False


def test_opening_stop_gap_has_precedence():
    p = scenario()
    p["bar"]["open_minor"] = 90
    r = intrabar_outcome_bounds(p)
    assert not r["first_trigger_order_ambiguous"]
    assert r["possible_outcomes"][0]["outcome"] == "stop"
    assert r["pnl_minor_min"] == r["pnl_minor_max"] == -110
    assert not r["stop_trigger_price_ambiguous"]


def test_opening_target_gap_no_optimistic_improvement():
    p = scenario()
    p["bar"]["open_minor"] = 112
    r = intrabar_outcome_bounds(p)
    assert r["possible_outcomes"][0]["outcome"] == "target"
    assert r["pnl_minor_min"] == r["pnl_minor_max"] == 90


def test_no_trigger_marks_close_without_exit_fee():
    p = scenario()
    p["bar"] = {"open_minor": 100, "high_minor": 109, "low_minor": 96, "close_minor": 104}
    r = intrabar_outcome_bounds(p)
    assert r["possible_outcomes"][0]["outcome"] == "mark_open_position"
    assert r["pnl_minor_min"] == r["pnl_minor_max"] == 40
    assert r["all_outcomes_modeled_exit"] is False


@pytest.mark.parametrize(
    "prices,expected_pnl,expected_outcome",
    [
        ([100, 88, 112, 104], -130, "stop"),
        ([100, 95, 88, 112, 104], -60, "stop"),
        ([100, 112, 88, 104], 90, "target"),
    ],
)
def test_declared_order_resolves_only_modeled_outcome(prices, expected_pnl, expected_outcome):
    p = scenario()
    p["event_tape"] = tape(prices)
    r = intrabar_outcome_bounds(p)
    assert r["event_tape_declared"]
    assert not r["first_trigger_order_ambiguous"]
    assert not r["stop_trigger_price_ambiguous"]
    assert r["possible_outcomes"][0]["outcome"] == expected_outcome
    assert r["pnl_minor_min"] == r["pnl_minor_max"] == expected_pnl
    assert r["actual_event_completeness_verified"] is False


@pytest.mark.parametrize(
    "change",
    [
        "wrong_first",
        "wrong_last",
        "missing_high",
        "missing_low",
        "late_tape",
        "early_tape",
        "bad_sequence",
        "wrong_clock_order",
        "out_of_bar",
        "not_complete",
        "empty",
    ],
)
def test_invalid_event_evidence_refused(change):
    p = scenario()
    t = tape([100, 88, 112, 104])
    p["event_tape"] = t
    if change == "wrong_first":
        t["events"][0]["price_minor"] = 101
    elif change == "wrong_last":
        t["events"][-1]["price_minor"] = 105
    elif change == "missing_high":
        t["events"][2]["price_minor"] = 111
    elif change == "missing_low":
        t["events"][1]["price_minor"] = 89
    elif change == "late_tape":
        t["availability_at"] = 23
    elif change == "early_tape":
        t["availability_at"] = 19
    elif change == "bad_sequence":
        t["events"][2]["sequence"] = 1
    elif change == "wrong_clock_order":
        t["events"][2]["event_at"] = 10
    elif change == "out_of_bar":
        t["events"][-1]["event_at"] = 20
    elif change == "not_complete":
        t["complete_declared"] = False
    else:
        t["events"] = []
    with pytest.raises(ValueError):
        intrabar_outcome_bounds(p)


@pytest.mark.parametrize(
    "path,value",
    [
        (("decision_at",), 10),
        (("bar_available_at",), 19),
        (("evaluation_at",), 20),
        (("bar_end",), 10),
        (("bar", "low_minor"), 113),
        (("bar", "open_minor"), 87),
        (("position", "quantity"), True),
        (("position", "quantity"), 0),
        (("position", "stop_minor"), 110),
        (("position", "target_minor"), 95),
        (("position", "exit_fee_minor_per_unit"), -1),
        (("bar", "low_minor"), 0),
    ],
)
def test_malformed_decision_or_input_refused(path, value):
    p = scenario()
    target = p
    for k in path[:-1]:
        target = target[k]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        intrabar_outcome_bounds(p)


def independent_outcome(seq):
    for price in seq:
        if price <= 2:
            return "stop", price
        if price >= 4:
            return "target", 4
    return "mark_open_position", seq[-1]


def test_exhaustive_print_sequences_independent_envelopes():
    # Six prints on a 5-price grid: explicitly enumerate each path, group
    # by the same OHLC, independently calculate possible first-trigger values.
    from collections import defaultdict

    grouped = defaultdict(lambda: defaultdict(set))
    for seq in product(range(1, 6), repeat=6):
        outcome, value = independent_outcome(seq)
        grouped[seq[0], max(seq), min(seq), seq[-1]][outcome].add(value)
    p = scenario()
    p["position"] = {
        "basis_minor_per_unit": 3,
        "quantity": 1,
        "stop_minor": 2,
        "target_minor": 4,
        "exit_fee_minor_per_unit": 1,
    }
    for (o, h, low, c), results in grouped.items():
        q = deepcopy(p)
        q["bar"] = dict(
            zip(("open_minor", "high_minor", "low_minor", "close_minor"), (o, h, low, c), strict=True)
        )
        r = intrabar_outcome_bounds(q)
        got = {
            row["outcome"]: (row["modeled_value_minor_per_unit_min"], row["modeled_value_minor_per_unit_max"])
            for row in r["possible_outcomes"]
        }
        assert got == {k: (min(v), max(v)) for k, v in results.items()}
        pnl = [v - 3 - (k != "mark_open_position") for k, vs in results.items() for v in vs]
        assert (r["pnl_minor_min"], r["pnl_minor_max"]) == (min(pnl), max(pnl))


def test_tied_event_clock_explicit_sequence_changes_outcome():
    s = scenario()
    for prices, expected in [([100, 88, 112, 104], "stop"), ([100, 112, 88, 104], "target")]:
        s["event_tape"] = tape(prices)
        for row in s["event_tape"]["events"]:
            row["event_at"] = 11
        assert intrabar_outcome_bounds(s)["possible_outcomes"][0]["outcome"] == expected


def test_increased_stipulated_cost_never_improves_bound():
    p = scenario()
    best, worst = [], []
    for fee in (0, 1, 2, 10, 100):
        p["position"]["exit_fee_minor_per_unit"] = fee
        r = intrabar_outcome_bounds(p)
        best.append(r["pnl_minor_max"])
        worst.append(r["pnl_minor_min"])
    assert best == sorted(best, reverse=True)
    assert worst == sorted(worst, reverse=True)


def test_stop_only_is_still_price_ambiguous():
    p = scenario()
    p["bar"]["high_minor"] = 109
    r = intrabar_outcome_bounds(p)
    assert not r["first_trigger_order_ambiguous"]
    assert r["stop_trigger_price_ambiguous"]
    assert [r["pnl_minor_min"], r["pnl_minor_max"]] == [-130, -60]


def test_target_only_has_fixed_modeled_value():
    p = scenario()
    p["bar"]["low_minor"] = 96
    r = intrabar_outcome_bounds(p)
    assert not r["first_trigger_order_ambiguous"]
    assert not r["stop_trigger_price_ambiguous"]
    assert [r["pnl_minor_min"], r["pnl_minor_max"]] == [90, 90]


def test_unknown_or_actual_scope_cannot_enter():
    p = scenario()
    p["scope"] = "actual_fill"
    with pytest.raises(ValueError):
        intrabar_outcome_bounds(p)
    p = scenario()
    p["actual_execution"] = True
    with pytest.raises(ValueError):
        intrabar_outcome_bounds(p)


def test_complete_declared_single_print_mark_still_hypothetical():
    p = scenario()
    p["bar"] = dict.fromkeys(p["bar"], 100)
    p["event_tape"] = tape([100])
    r = intrabar_outcome_bounds(p)
    assert r["possible_outcomes"][0]["outcome"] == "mark_open_position"
    assert r["pnl_minor_min"] == r["pnl_minor_max"] == 0
    assert r["actual_fill_verified"] is False


def test_isolated_cli_reproduces_generated_bounds(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).parents[1]
    cmd = [sys.executable, "-I", str(root / "scripts/audit_intrabar_outcome_bounds.py"), "--input"]
    data = root / "scripts/fixtures/intrabar_outcome_bounds.synthetic.json"
    assert json.loads(subprocess.check_output(cmd + [str(data)], cwd=tmp_path)) == intrabar_outcome_bounds(
        scenario()
    )
    bad = tmp_path / "bad.json"
    bad.write_text('{"scope":"x","scope":"y"}')
    result = subprocess.run(cmd + [str(bad)], cwd=tmp_path, capture_output=True)
    assert result.returncode == 2 and not result.stdout
