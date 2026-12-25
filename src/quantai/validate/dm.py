"""Diebold-Mariano test for H4 (forecast accuracy comparison, rolling out-of-sample)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import norm

from quantai.validate.inputs import paired_vectors
from quantai.validate.spa import newey_west_var


@dataclass
class DMResult:
    statistic: float
    p_value: float
    p_two_sided: float
    mean_loss_diff: float
    n: int
    h: int
    better: str

    def to_dict(self) -> dict:
        return {
            "statistic": self.statistic,
            "p_value": self.p_value,
            "p_two_sided": self.p_two_sided,
            "mean_loss_diff": self.mean_loss_diff,
            "n": self.n,
            "h": self.h,
            "better": self.better,
        }


def diebold_mariano(
    errors_candidate: np.ndarray,
    errors_benchmark: np.ndarray,
    *,
    h: int = 1,
    power: float = 2.0,
    two_sided: bool = False,
) -> DMResult:
    """DM test of H0: equal expected loss against H1: candidate has lower loss.

    d_t = L(benchmark_t) - L(candidate_t). Positive mean d means the candidate is better.
    The variance is the larger of the horizon-lag and automatic-lag Newey-West estimates
    for samples over 20 observations; inputs must be finite and paired in temporal order.
    """
    if isinstance(h, bool) or not isinstance(h, (int, np.integer)) or h < 1:
        raise ValueError('h must be a positive integer')
    if not np.isfinite(power) or power <= 0:
        raise ValueError('power must be positive and finite')
    e1, e2 = paired_vectors(errors_candidate, errors_benchmark, ('errors_candidate', 'errors_benchmark'))
    n = len(e1)
    if n < 8:
        nan = float("nan")
        return DMResult(nan, nan, nan, nan, n, h, "insufficient data")
    d = np.abs(e2) ** power - np.abs(e1) ** power
    if not np.isfinite(d).all():
        raise ValueError('loss differential is not finite')
    mean_diff = float(d.mean())
    lag = max(int(h) - 1, 0)
    var = newey_west_var(d, lag=lag)
    if n > 20:
        # Use the larger of the h-step lag and a modest automatic lag for robustness.
        var = max(var, newey_west_var(d, lag=None))
    se = float(np.sqrt(var / n))
    if se <= 1e-15:
        stat = 0.0
    else:
        stat = mean_diff / se
    p_one = float(norm.sf(stat))
    p_two = float(2.0 * norm.sf(abs(stat)))
    better = 'candidate' if mean_diff > 0 else 'benchmark' if mean_diff < 0 else 'tie'
    return DMResult(
        statistic=float(stat),
        p_value=p_one if not two_sided else p_two,
        p_two_sided=p_two,
        mean_loss_diff=mean_diff,
        n=int(n),
        h=int(h),
        better=better,
    )
