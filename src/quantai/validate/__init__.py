"""Validation toolkit: purged splitters, DSR, SPA, bootstrap intervals, DM test, trial log."""

from quantai.validate.bootstrap import (
    block_bootstrap_ci,
    circular_block_indices,
    paired_block_bootstrap_gap,
    stationary_block_indices,
)
from quantai.validate.dm import DMResult, diebold_mariano, newey_west_var
from quantai.validate.dsr import (
    DSRResult,
    deflated_sharpe_ratio,
    expected_max_sharpe,
    probabilistic_sharpe_ratio,
)
from quantai.validate.purge import (
    Fold,
    PurgedKFold,
    PurgedWalkForward,
    RandomKFoldSplitter,
    freeze_holdout,
    inner_purged_splits,
)
from quantai.validate.spa import SPAResult, reality_check, spa_test
from quantai.validate.trials import TrialLog

__all__ = [
    "DMResult",
    "DSRResult",
    "Fold",
    "PurgedKFold",
    "PurgedWalkForward",
    "RandomKFoldSplitter",
    "SPAResult",
    "TrialLog",
    "block_bootstrap_ci",
    "circular_block_indices",
    "deflated_sharpe_ratio",
    "diebold_mariano",
    "expected_max_sharpe",
    "freeze_holdout",
    "inner_purged_splits",
    "newey_west_var",
    "paired_block_bootstrap_gap",
    "probabilistic_sharpe_ratio",
    "reality_check",
    "spa_test",
    "stationary_block_indices",
]
