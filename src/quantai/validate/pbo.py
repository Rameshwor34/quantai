"""Probability of backtest overfitting by combinatorially symmetric cross-validation (CSCV).

Bailey, Borwein, Lopez de Prado and Zhu (2017), J. Computational Finance 20(4).

Split the sample into S blocks. For every way to choose S/2 of them as "in sample", pick the
configuration with the best in-sample Sharpe ratio and look up its rank among all configurations on the
other half. PBO is the share of splits in which that winner lands in the bottom half out of sample. A
selection process with real skill gives PBO near 0; choosing among noise gives about 0.5.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from numbers import Integral

import numpy as np
import pandas as pd

from quantai.validate.inputs import finite_matrix


@dataclass(frozen=True)
class PBOResult:
    pbo: float
    n_configs: int
    n_splits: int
    n_blocks: int
    median_logit: float
    mean_is_sharpe: float  # per period, of the in-sample winner
    mean_oos_sharpe: float  # per period, of the same configuration out of sample
    prob_oos_loss: float  # share of splits with negative out-of-sample Sharpe (not compounded loss)

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def _sharpe(total: np.ndarray, total_sq: np.ndarray, n: int) -> np.ndarray:
    mean = total / n
    var = (total_sq - n * mean**2) / (n - 1)
    return np.where(var > 1e-18, mean / np.sqrt(np.maximum(var, 1e-18)), 0.0)


def probability_of_backtest_overfitting(returns: pd.DataFrame, n_blocks: int = 16) -> PBOResult:
    """One column of finite per-period returns per configuration, on the same ordered dates.

    Identical complete configurations are deduplicated, retaining first occurrence.
    In-sample score ties select the first remaining configuration in caller order;
    no held-out returns are used to reorder the configurations.
    """
    if isinstance(n_blocks, bool) or not isinstance(n_blocks, Integral) or n_blocks < 4 or n_blocks % 2:
        raise ValueError("n_blocks must be an even integer of at least 4")
    x, _ = finite_matrix(returns, "returns")
    # np.unique sorts by values across *all* periods, including held-out blocks.
    # Keep the initial column order for a deterministic, outcome-independent tie break.
    _, first = np.unique(x, axis=1, return_index=True)
    x = x[:, np.sort(first)]
    if x.shape[1] < 2:
        raise ValueError("need at least two distinct configurations")
    size = len(x) // n_blocks
    if size < 5:
        raise ValueError("too few observations for this many blocks")
    x = x[len(x) - size * n_blocks:].reshape(n_blocks, size, -1)
    s1, s2 = x.sum(axis=1), (x**2).sum(axis=1)
    all1, all2, half = s1.sum(axis=0), s2.sum(axis=0), size * n_blocks // 2
    n_cfg = x.shape[2]
    logits, is_sr, oos_sr = [], [], []
    for pick in combinations(range(n_blocks), n_blocks // 2):
        a1, a2 = s1[list(pick)].sum(axis=0), s2[list(pick)].sum(axis=0)
        ins, oos = _sharpe(a1, a2, half), _sharpe(all1 - a1, all2 - a2, half)
        best = int(np.argmax(ins))
        rank = (np.sum(oos < oos[best]) + 0.5 * (np.sum(oos == oos[best]) - 1) + 1) / (n_cfg + 1)
        logits.append(np.log(rank / (1 - rank)))
        is_sr.append(ins[best])
        oos_sr.append(oos[best])
    lg, o = np.array(logits), np.array(oos_sr)
    return PBOResult(float(np.mean(lg <= 0)), n_cfg, len(lg), n_blocks, float(np.median(lg)),
                     float(np.mean(is_sr)), float(o.mean()), float(np.mean(o < 0)))
