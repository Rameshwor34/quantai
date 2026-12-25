"""Alpha Survival Ladder: full 2x2x2 factorial with Shapley attribution.

Factors: split (random K-fold vs purged walk-forward), universe (survivors only vs
point-in-time + delisted), costs (zero vs fee + spread + impact). Each cell is a
combination of safeguards switched ON (honest = 1, optimistic = 0). Shapley values
attribute the Sharpe loss from the naive cell v({}) to the fully honest cell v(all).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from itertools import combinations
from math import factorial

import numpy as np

FACTORS: tuple[str, ...] = ("split", "universe", "costs")
FACTOR_LABELS = {
    "split": "Purged walk-forward",
    "universe": "Point-in-time universe",
    "costs": "Trading costs",
}


@dataclass
class LadderCell:
    split_on: bool
    universe_on: bool
    costs_on: bool
    sharpe: float
    metrics: dict = field(default_factory=dict)

    @property
    def key(self) -> frozenset[str]:
        s = set()
        if self.split_on:
            s.add("split")
        if self.universe_on:
            s.add("universe")
        if self.costs_on:
            s.add("costs")
        return frozenset(s)

    @property
    def honest(self) -> bool:
        return self.split_on and self.universe_on and self.costs_on

    @property
    def naive(self) -> bool:
        return not (self.split_on or self.universe_on or self.costs_on)

    def to_dict(self) -> dict:
        return {
            "split": "purged_walk_forward" if self.split_on else "random_kfold",
            "universe": "point_in_time" if self.universe_on else "survivors_only",
            "costs": "fee_spread_impact" if self.costs_on else "zero",
            "split_on": self.split_on,
            "universe_on": self.universe_on,
            "costs_on": self.costs_on,
            "honest": self.honest,
            "naive": self.naive,
            "sharpe": self.sharpe,
            "key": "|".join(sorted(self.key)),
        }


def shapley_values(cell_values: Mapping[frozenset[str], float], factors: Iterable[str] = FACTORS) -> dict[str, float]:
    """Shapley loss contribution of each safeguard for the game v(S) = Sharpe with S honest.

    phi_k = sum_S w(S) * [v(S) - v(S u {k})]: positive means switching safeguard k ON lowers
    Sharpe (it contributes to the Sharpe loss); sum_k phi_k = v({}) - v(all) = naive - honest.
    """
    factors = list(factors)
    n = len(factors)
    if len(set(factors)) != n:
        raise ValueError("factor names must be unique")
    expected = {frozenset(s) for r in range(n + 1) for s in combinations(factors, r)}
    if set(cell_values) != expected or not all(np.isfinite(v) for v in cell_values.values()):
        raise ValueError("Shapley attribution requires a complete finite factorial")
    if n == 0:
        return {}
    out: dict[str, float] = {}
    for f in factors:
        others = [g for g in factors if g != f]
        total = 0.0
        for r in range(len(others) + 1):
            weight = factorial(r) * factorial(n - r - 1) / factorial(n)
            for subset in combinations(others, r):
                s = frozenset(subset)
                v_with = float(cell_values.get(s | {f}, float("nan")))
                v_without = float(cell_values.get(s, float("nan")))
                if np.isfinite(v_with) and np.isfinite(v_without):
                    total += weight * (v_without - v_with)
        out[f] = float(total)
    return out


def ladder_loss_decomposition(cells: Iterable[LadderCell]) -> dict:
    """Return naive, honest, total loss and Shapley shares for a set of 8 cells."""
    cells = list(cells)
    values = {c.key: c.sharpe for c in cells}
    if len(values) != len(cells):
        raise ValueError("duplicate factorial cell")
    phi = shapley_values(values)
    naive = values.get(frozenset(), float("nan"))
    honest = values.get(frozenset(FACTORS), float("nan"))
    total_loss = naive - honest
    sum_phi = float(sum(phi.values()))
    return {
        "naive_sharpe": naive,
        "honest_sharpe": honest,
        "total_loss": total_loss,
        "shapley": phi,
        "shapley_sum": sum_phi,
        "shapley_check": abs(sum_phi - (total_loss if np.isfinite(total_loss) else sum_phi)),
        "shares": {k: (v / total_loss if np.isfinite(total_loss) and abs(total_loss) > 1e-12 else 0.0) for k, v in phi.items()},
    }


def verdict_gate(dsr_pass: bool, spa_pass: bool, honest_sharpe: float) -> dict:
    """Verdict gate: the fully honest cell must also pass DSR and SPA."""
    passed = bool(dsr_pass and spa_pass and np.isfinite(honest_sharpe) and honest_sharpe > 0)
    if not np.isfinite(honest_sharpe):
        verdict = "FAIL: invalid honest-cell Sharpe evidence"
    elif passed:
        verdict = "PASS: the honest cell survives DSR and SPA"
    elif honest_sharpe <= 0:
        verdict = "FAIL: no edge left after the honest safeguards"
    elif not dsr_pass and not spa_pass:
        verdict = "FAIL: edge is not significant after deflation and SPA"
    elif not dsr_pass:
        verdict = "FAIL: DSR does not pass (multiple-testing corrected)"
    else:
        verdict = "FAIL: SPA does not pass against the model set"
    return {"passed": passed, "dsr_pass": bool(dsr_pass), "spa_pass": bool(spa_pass), "verdict": verdict}
