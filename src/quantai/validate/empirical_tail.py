"""Shared signed empirical quantile and fractional expected shortfall.

Extracted without changing the portfolio forecast estimator's formula.
"""
from __future__ import annotations

import math

import numpy as np

from quantai.validate.inputs import finite_vector


def historical_loss_tail(returns, alpha: float = 0.95) -> tuple[float, float]:
    """Signed empirical quantile and upper-tail mean with fractional boundary mass."""
    if not np.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    losses = np.sort(-finite_vector(returns, "returns"))
    if not len(losses):
        raise ValueError("historical loss tail requires observations")
    n = len(losses)
    rank = math.ceil(alpha * n)
    # Clamp to the nonempty empirical sample; no distributional extrapolation.
    rank = max(1, min(rank, n))
    mass = (1 - alpha) * n
    whole = min(int(math.floor(mass)), n - 1)
    fractional = mass - whole
    es = (losses[n - whole :].sum() + fractional * losses[n - whole - 1]) / mass
    return float(losses[rank - 1]), float(es)
