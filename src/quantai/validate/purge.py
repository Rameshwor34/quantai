"""Purged splitters.

Purge + embargo (guide p.2): drop train sample i if its label window [t0_i, t1_i]
overlaps the test window; also drop the next h (about 1% of T) after it.
Purged walk-forward is the only splitter allowed to report headline numbers.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from quantai.config import DEFAULT_SEED, EMBARGO_FRAC, HOLDOUT_MONTHS, LABEL_HORIZON, TRADING_DAYS


@dataclass(frozen=True)
class Fold:
    index: int
    train: np.ndarray
    test: np.ndarray
    purged: np.ndarray
    embargoed: np.ndarray

    @property
    def max_train_label_end(self) -> int:
        return int(self.train.max()) if len(self.train) else -1


class PurgedWalkForward:
    """Expanding-window walk-forward with purging of overlapping labels and an embargo.

    Sample ``t`` has label window ``[t, t + label_horizon]``. For a test block
    ``[a, b)``: every train candidate ``t < a`` with ``t + label_horizon >= a`` is
    purged, and samples in the embargo window ``[end, end + e)`` after each earlier
    test block (and after the current one for future folds) are excluded, where
    ``e = round(embargo_frac * T)``.
    """

    def __init__(
        self,
        n_folds: int = 4,
        embargo_frac: float = EMBARGO_FRAC,
        label_horizon: int = LABEL_HORIZON,
        min_train_frac: float = 0.3,
    ) -> None:
        if n_folds < 1:
            raise ValueError("n_folds must be >= 1")
        if not 0 <= embargo_frac < 1 or not 0 < min_train_frac < 1:
            raise ValueError("invalid embargo or training fraction")
        if label_horizon < 0:
            raise ValueError("label_horizon must be >= 0")
        self.n_folds = int(n_folds)
        self.embargo_frac = float(embargo_frac)
        self.label_horizon = int(label_horizon)
        self.min_train_frac = float(min_train_frac)

    def embargo_size(self, n_samples: int) -> int:
        if self.embargo_frac <= 0:
            return 0
        return max(1, int(round(self.embargo_frac * n_samples)))

    def _test_blocks(self, n_samples: int) -> list[tuple[int, int]]:
        n = int(n_samples)
        first = max(int(np.ceil(n * self.min_train_frac)), self.label_horizon + 1)
        if first >= n - 1:
            raise ValueError(f"not enough samples ({n}) for walk-forward splits")
        remaining = n - first
        k = min(self.n_folds, remaining)
        bounds = np.linspace(first, n, k + 1).round().astype(int)
        blocks: list[tuple[int, int]] = []
        for i in range(k):
            a, b = int(bounds[i]), int(bounds[i + 1])
            if b > a and (not blocks or a >= blocks[-1][1]):
                blocks.append((a, b))
        if blocks:
            blocks[-1] = (blocks[-1][0], n)
        return blocks

    def split(self, n_samples: int) -> list[Fold]:
        n = int(n_samples)
        e = self.embargo_size(n)
        h = self.label_horizon
        blocks = self._test_blocks(n)
        folds: list[Fold] = []
        prev_ends: list[int] = []
        for k, (a, b) in enumerate(blocks):
            cand = np.arange(0, a)
            test = np.arange(a, b)
            # Purge train samples whose label window [t, t+h] touches the test window.
            purged_mask = (cand + h) >= a
            purged = cand[purged_mask]
            keep = cand[~purged_mask]
            emb_parts = [np.arange(end, min(end + e, a)) for end in prev_ends if e > 0]
            embargoed = np.unique(np.concatenate(emb_parts)) if emb_parts else np.array([], dtype=int)
            train = np.setdiff1d(keep, embargoed)
            folds.append(Fold(k, train, test, purged, embargoed))
            prev_ends.append(b)
        return folds

    def split_with_embargo_after(self, n_samples: int) -> list[Fold]:
        """Also report the embargo window right after each fold's own test block."""
        return self.split(n_samples)


class PurgedKFold:
    """Purged K-fold (Lopez de Prado, 2018): contiguous test blocks over the whole range."""

    def __init__(
        self,
        n_folds: int = 4,
        embargo_frac: float = EMBARGO_FRAC,
        label_horizon: int = LABEL_HORIZON,
    ) -> None:
        self.n_folds = int(n_folds)
        self.embargo_frac = float(embargo_frac)
        self.label_horizon = int(label_horizon)

    def split(self, n_samples: int) -> list[Fold]:
        n = int(n_samples)
        e = max(1, int(round(self.embargo_frac * n))) if self.embargo_frac > 0 else 0
        h = self.label_horizon
        bounds = np.linspace(0, n, self.n_folds + 1).round().astype(int)
        folds: list[Fold] = []
        for k in range(self.n_folds):
            a, b = int(bounds[k]), int(bounds[k + 1])
            test = np.arange(a, b)
            all_idx = np.arange(n)
            # t's label window [t, t+h] overlaps test [a, b) iff t <= b-1 and t + h >= a
            purged_mask = (all_idx >= a - h) & (all_idx <= b - 1) & ~((all_idx >= a) & (all_idx < b))
            embargo_mask = (all_idx >= b) & (all_idx < b + e)
            bad = ((all_idx >= a) & (all_idx < b)) | purged_mask | embargo_mask
            folds.append(
                Fold(
                    k,
                    train=all_idx[~bad],
                    test=test,
                    purged=all_idx[purged_mask],
                    embargoed=all_idx[embargo_mask],
                )
            )
        return folds


class RandomKFoldSplitter:
    """Shuffled K-fold: the optimistic splitter that leaks through overlapping labels."""

    def __init__(self, n_folds: int = 4, seed: int = DEFAULT_SEED) -> None:
        self.n_folds = int(n_folds)
        self.seed = int(seed)

    def split(self, n_samples: int) -> list[Fold]:
        n = int(n_samples)
        rng = np.random.default_rng(self.seed)
        order = rng.permutation(n)
        blocks = np.array_split(order, self.n_folds)
        folds: list[Fold] = []
        for k, test in enumerate(blocks):
            train = np.concatenate([b for j, b in enumerate(blocks) if j != k])
            folds.append(
                Fold(
                    k,
                    train=np.sort(train),
                    test=np.sort(test),
                    purged=np.array([], dtype=int),
                    embargoed=np.array([], dtype=int),
                )
            )
        return folds


def inner_purged_splits(
    indices: np.ndarray,
    n_folds: int = 2,
    embargo_frac: float = EMBARGO_FRAC,
    label_horizon: int = LABEL_HORIZON,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Nested tuning inside one outer training window only.

    ``indices`` are positional row numbers in time order. Returns (train, test)
    positional-index arrays that refer to the full sample.
    """
    raw = np.asarray(indices)
    if raw.ndim != 1 or not np.issubdtype(raw.dtype, np.integer) or (raw < 0).any() or len(np.unique(raw)) != len(raw):
        raise ValueError("inner positions must be unique nonnegative integers")
    idx = np.sort(raw)
    if len(idx) < 12:
        return []
    splitter = PurgedWalkForward(
        n_folds=n_folds,
        embargo_frac=embargo_frac,
        label_horizon=label_horizon,
        min_train_frac=0.5,
    )
    try:
        inner = splitter.split(len(idx))
    except ValueError:
        return []
    return [(idx[f.train], idx[f.test]) for f in inner if len(f.train) and len(f.test)]


def freeze_holdout(
    n_samples: int,
    n_folds: int = 4,
    embargo_frac: float = EMBARGO_FRAC,
    label_horizon: int = LABEL_HORIZON,
    holdout_months: int = HOLDOUT_MONTHS,
    periods_per_year: int = TRADING_DAYS,
    min_train_frac: float = 0.3,
) -> tuple[np.ndarray, np.ndarray, PurgedWalkForward]:
    """Freeze the last 18 months as a holdout and fit walk-forward folds on the rest.

    The last `label_horizon` development start rows are excluded so that
    forward labels used in selection cannot access the frozen holdout.
    Returns ``(dev_folds, holdout_idx, splitter)`` where ``dev_folds`` are Fold objects
    whose indices refer to the full sample and never touch the holdout.
    """
    n = int(n_samples)
    holdout_len = int(round(holdout_months / 12.0 * periods_per_year))
    holdout_len = max(1, min(holdout_len, n // 3))
    n_dev = n - holdout_len
    splitter = PurgedWalkForward(
        n_folds=n_folds,
        embargo_frac=embargo_frac,
        label_horizon=label_horizon,
        min_train_frac=min_train_frac,
    )
    dev_folds = splitter.split(n_dev - label_horizon)
    holdout_idx = np.arange(n_dev, n)
    return dev_folds, holdout_idx, splitter
