"""Alpha Survival Ladder: Shapley attribution and verdict gate."""

from __future__ import annotations

import itertools

import pytest

from quantai.backtest.ladder import (
    FACTORS,
    LadderCell,
    ladder_loss_decomposition,
    shapley_values,
    verdict_gate,
)


def _cells_from(values: dict[frozenset, float]) -> list[LadderCell]:
    return [
        LadderCell(
            split_on="split" in k,
            universe_on="universe" in k,
            costs_on="costs" in k,
            sharpe=v,
        )
        for k, v in values.items()
    ]


def test_shapley_additive_game_returns_factor_losses():
    # v(S) = 10 - sum of the losses of safeguards in S: Shapley loss contribution = w.
    w = {"split": 1.0, "universe": 2.0, "costs": 3.0}
    values = {frozenset(s): 10.0 - sum(w[k] for k in s) for r in range(4) for s in itertools.combinations(FACTORS, r)}
    phi = shapley_values(values)
    assert phi == pytest.approx(w)
    assert sum(phi.values()) == pytest.approx(values[frozenset()] - values[frozenset(FACTORS)])


def test_shapley_matches_carrier_game():
    # Game where only the costs factor matters: v(S) = -2 if costs in S else 0
    # (switching costs on removes 2 Sharpe points of loss attribution).
    values = {}
    for r in range(4):
        for s in itertools.combinations(FACTORS, r):
            values[frozenset(s)] = -2.0 if "costs" in s else 0.0
    phi = shapley_values(values)
    assert phi["costs"] == pytest.approx(2.0)
    assert phi["split"] == pytest.approx(0.0)
    assert phi["universe"] == pytest.approx(0.0)


def test_ladder_decomposition_sums_to_total_loss():
    values = {
        frozenset(): 2.0,
        frozenset({"split"}): 1.4,
        frozenset({"universe"}): 2.3,
        frozenset({"costs"}): 1.1,
        frozenset({"split", "universe"}): 1.7,
        frozenset({"split", "costs"}): 0.4,
        frozenset({"universe", "costs"}): 1.2,
        frozenset(FACTORS): 0.5,
    }
    cells = _cells_from(values)
    dec = ladder_loss_decomposition(cells)
    assert dec["naive_sharpe"] == pytest.approx(2.0)
    assert dec["honest_sharpe"] == pytest.approx(0.5)
    assert dec["total_loss"] == pytest.approx(1.5)
    assert dec["shapley_sum"] == pytest.approx(1.5)
    assert dec["shapley_check"] == pytest.approx(0.0, abs=1e-12)
    assert sum(dec["shares"].values()) == pytest.approx(1.0)
    # universe alone raises Sharpe (negative loss share); the total is still positive
    assert dec["shapley"]["universe"] < 0
    assert sum(dec["shapley"].values()) == pytest.approx(dec["total_loss"])


def test_cell_flags_identify_naive_and_honest():
    cells = _cells_from({frozenset(): 2.0, frozenset(FACTORS): 0.5})
    naive = [c for c in cells if c.naive]
    honest = [c for c in cells if c.honest]
    assert len(naive) == 1 and naive[0].key == frozenset()
    assert len(honest) == 1 and honest[0].key == frozenset(FACTORS)
    assert "split" in honest[0].to_dict()["key"]


def test_verdict_gate_requires_dsr_spa_and_positive_sharpe():
    assert verdict_gate(True, True, 1.0)["passed"] is True
    assert verdict_gate(True, False, 1.0)["passed"] is False
    assert verdict_gate(False, True, 1.0)["passed"] is False
    assert verdict_gate(True, True, 0.0)["passed"] is False
    assert verdict_gate(True, True, -0.5)["passed"] is False
    g = verdict_gate(False, False, 0.4)
    assert "FAIL" in g["verdict"]
