"""Hierarchical Risk Parity (Lopez de Prado, 2016).

d_ij = sqrt((1 - rho_ij) / 2) -> cluster -> reorder (quasi-diagonalisation) ->
recursive bisection, splitting capital by inverse cluster variance.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage
from scipy.spatial.distance import squareform


def quasi_diagonal_order(link: np.ndarray, n: int) -> list[int]:
    """Leaf order from SciPy's linkage matrix (root is cluster id 2n-2)."""
    order: list[int] = []

    def recurse(node: int) -> None:
        if node < n:
            order.append(int(node))
            return
        row = link[node - n]
        recurse(int(row[0]))
        recurse(int(row[1]))

    recurse(2 * n - 2)
    return order


def _inverse_variance(cov: np.ndarray) -> np.ndarray:
    ivp = 1.0 / np.maximum(np.diag(cov), 1e-18)
    return ivp / ivp.sum()


def _cluster_var(cov: np.ndarray, subset: list[int]) -> float:
    sub = cov[np.ix_(subset, subset)]
    w = _inverse_variance(sub)
    return float(w @ sub @ w)


def hrp_weights(returns: pd.DataFrame, linkage_method: str = "single") -> pd.Series:
    """HRP weights for a T x N return frame (rows = time, columns = assets)."""
    if not isinstance(returns, pd.DataFrame):
        returns = pd.DataFrame(returns)
    cols = [c for c in returns.columns if returns[c].notna().sum() >= 3]
    if len(cols) == 0:
        raise ValueError("HRP needs at least one asset with 3+ observations")
    x = returns[cols]
    n = len(cols)
    if n == 1:
        return pd.Series([1.0], index=cols, name="weight")
    corr = x.corr().fillna(0.0).clip(-1.0, 1.0)
    cov = x.cov().fillna(0.0).to_numpy(dtype=float)
    dist = np.sqrt(np.clip((1.0 - corr.to_numpy(dtype=float)) / 2.0, 0.0, 1.0))
    np.fill_diagonal(dist, 0.0)
    dist = (dist + dist.T) / 2.0
    if n == 2:
        link = np.array([[0.0, 1.0, float(dist[0, 1]), 2.0]])
    else:
        link = linkage(squareform(dist, checks=False), method=linkage_method)
    order = quasi_diagonal_order(link, n)
    weights = np.ones(n)
    clusters: list[list[int]] = [list(order)]
    while clusters:
        new: list[list[int]] = []
        for cl in clusters:
            if len(cl) > 1:
                half = len(cl) // 2
                new.append(cl[:half])
                new.append(cl[half:])
        for i in range(0, len(new), 2):
            left, right = new[i], new[i + 1]
            v_l = _cluster_var(cov, left)
            v_r = _cluster_var(cov, right)
            denom = v_l + v_r
            alpha = 1.0 - v_l / denom if denom > 1e-24 else 0.5
            weights[left] *= alpha
            weights[right] *= 1.0 - alpha
        clusters = [c for c in new if len(c) > 1]
    w = pd.Series(weights, index=[cols[i] for i in order]).reindex(cols)
    w = w.clip(lower=0.0)
    total = float(w.sum())
    if total <= 0:
        w = pd.Series(1.0 / n, index=cols)
    else:
        w = w / total
    w.name = "weight"
    return w
