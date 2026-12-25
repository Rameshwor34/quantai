"""Bounded exploratory purged-fold model study with atomic resumable receipts.

Not the registered campaign. Synthetic panel prefix only, no locked holdout,
no online trading, no trial-log writes. A checkpoint reuses an identical unit,
not a new statistical trial. Single-writer advisory locking is local-file only.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import tempfile
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.execution_study import PANEL_SHA256, load_pinned_panel
from quantai.backtest.models import make_long_frame, run_ml_oof
from quantai.validate.purge import PurgedWalkForward

MODELS = ("historical_mean", "ridge")
FEATURES = ("ret_1d", "ret_5d", "ret_21d", "vol_21d")
HORIZON = 1
N_FOLDS = 2
PREFIX = 360
SEED = 42
SCHEMA = "exploratory_checkpoint_study_v1"


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(payload: dict) -> str:
    return hashlib.sha256(_canonical(payload)).hexdigest()


def _source_identity() -> str:
    # Source closure for the selected fold runner and imported package modules.
    package = Path(__file__).resolve().parents[1]
    names = (
        "__init__.py", "config.py", "backtest/__init__.py",
        "backtest/checkpoint_study.py", "backtest/models.py",
        "backtest/execution_study.py", "backtest/execution.py", "backtest/engine.py",
        "backtest/costs.py", "backtest/metrics.py", "validate/__init__.py",
        "validate/purge.py", "validate/bootstrap.py", "validate/inputs.py",
        "validate/dm.py", "validate/dsr.py", "validate/spa.py", "validate/trials.py",
    )
    entries = {name: hashlib.sha256((package / name).read_bytes()).hexdigest() for name in names}
    return _digest(entries)


def study_identity(panels: tuple[str, ...]) -> dict:
    if not panels or len(set(panels)) != len(panels) or not set(panels) <= set(PANEL_SHA256):
        raise ValueError("unique allowlisted synthetic panels required")
    config = {
        "models": list(MODELS), "splitter": "purged_walk_forward",
        "features": list(FEATURES), "n_folds": N_FOLDS, "prefix_rows": PREFIX,
        "label_horizon": HORIZON, "seed": SEED, "ridge_tune": False,
        "min_train_frac": 0.6, "embargo_frac": 0.01,
        "panels": {key: PANEL_SHA256[key] for key in sorted(panels)},
    }
    runtime = {
        "python": sys.version, "system": platform.system(), "machine": platform.machine(),
        "versions": {pkg: version(pkg) for pkg in ("numpy", "pandas", "scipy", "scikit-learn")},
        "threads": {key: os.environ.get(key) for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")},
    }
    return {"schema": SCHEMA, "config": config, "source_sha256": _source_identity(), "runtime": runtime}


def _key(panel: str, model: str, fold: int) -> str:
    return f"{panel}:{model}:{fold}"


def expected_grid(identity: dict) -> list[str]:
    return [_key(p, m, k) for p in sorted(identity["config"]["panels"])
            for m in MODELS for k in range(N_FOLDS)]


@contextmanager
def _exclusive(path: Path):
    """OS-released advisory lock (local filesystem, no stale PID cleanup)."""
    lock = path.with_name(path.name+".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+b") as stream:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _atomic_write(path: Path, document: dict) -> None:
    """Replace only after full local temporary file flush/fsync; no partial bytes."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=path.name+".tmp.", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(_canonical(document))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _wrap(identity: dict, units: dict) -> dict:
    body = {
        "identity": identity, "identity_sha256": _digest(identity),
        "units": units, "expected_units": expected_grid(identity),
        "complete": set(units) == set(expected_grid(identity)),
        "unique_completed_units": len(units),
    }
    return {**body, "checkpoint_sha256": _digest(body)}


def _load(path: Path, identity: dict) -> dict:
    if not path.exists():
        return {}
    document = json.loads(path.read_bytes())
    digest = document.get("checkpoint_sha256")
    if digest != _digest({k:v for k,v in document.items() if k != "checkpoint_sha256"}):
        raise ValueError("checkpoint checksum mismatch")
    if document.get("identity") != identity or document.get("identity_sha256") != _digest(identity):
        raise ValueError("checkpoint study identity mismatch")
    units = document["units"]
    grid = expected_grid(identity)
    if not isinstance(units, dict) or not set(units) <= set(grid):
        raise ValueError("unexpected completed grid units")
    if document != _wrap(identity, units):
        raise ValueError("checkpoint grid/completion metadata inconsistent")
    for key, record in units.items():
        panel, model, fold = key.split(":")
        body = {k:v for k,v in record.items() if k != "unit_sha256"}
        if record.get("key") != key or record.get("unit_sha256") != _digest(body):
            raise ValueError("unit checksum or identity mismatch")
        if body.get("panel") != panel or body.get("model") != model or body.get("fold") != int(fold):
            raise ValueError("unit grid identity mismatch")
    return units


def _prepare(directory: Path, panel: str):
    returns, _ = load_pinned_panel(directory, panel)
    # Prefix fixed before any fitted models. Last prefix observation is retained
    # only to form the last legal forward label; no label can reach later rows.
    returns = returns.iloc[:PREFIX]
    close = 100.0*(1.0+returns).cumprod()
    long = make_long_frame(close, horizon=HORIZON)
    folds = PurgedWalkForward(n_folds=N_FOLDS, embargo_frac=0.01,
                              label_horizon=HORIZON, min_train_frac=0.6).split(len(close)-HORIZON)
    return long, folds


def _unit(panel: str, model: str, fold, long: pd.DataFrame) -> dict:
    if model not in MODELS or fold.index not in range(N_FOLDS):
        raise ValueError("unsupported model or fold")
    if fold.train.max()+HORIZON >= fold.test.min() or fold.test.max()+HORIZON >= PREFIX:
        raise ValueError("label boundary violation")
    valid = np.isfinite(long[list(FEATURES)].to_numpy()).all(axis=1) & np.isfinite(long.label)
    train = long.loc[long.time_idx.isin(fold.train) & valid]
    test = long.loc[long.time_idx.isin(fold.test) & valid]
    if train.empty or test.empty:
        raise ValueError("no comparable fold observations")
    if model == "historical_mean":
        mean = train.groupby("ticker").label.mean()
        pred = test.ticker.map(mean).to_numpy(dtype=float)
    else:
        result = run_ml_oof("ridge", long, [fold], seed=SEED, tune=False,
                            feature_cols=list(FEATURES), label_horizon=HORIZON)
        scores = result.predictions.set_index(["date", "ticker"]).score
        requested = pd.MultiIndex.from_frame(test[["date", "ticker"]])
        pred = scores.reindex(requested).to_numpy(dtype=float)
    if not np.isfinite(pred).all():
        raise ValueError("missing fold predictions")
    y = test.label.to_numpy(dtype=float)
    errors = pred-y
    body = {
        "key": _key(panel, model, int(fold.index)), "panel": panel, "model": model,
        "fold": int(fold.index), "train_rows": len(train), "test_rows": len(test),
        "train_label_end": int(fold.train.max()+HORIZON), "test_start": int(fold.test.min()),
        "test_label_end": int(fold.test.max()+HORIZON), "prefix_last_index": PREFIX-1,
        "mse": float(np.mean(errors**2)), "mae": float(np.mean(abs(errors))),
        "prediction_sha256": hashlib.sha256(np.asarray(pred, dtype="<f8").tobytes()).hexdigest(),
    }
    return {**body, "unit_sha256": _digest(body)}


def run_checkpoint_study(directory: Path, checkpoint: Path, *,
                         panels: tuple[str, ...] = tuple(PANEL_SHA256), max_new_units: int = 12) -> dict:
    """Compute at most the requested NEW units, resume exact matching completed units."""
    if isinstance(max_new_units, bool) or not isinstance(max_new_units, int) or not 0 <= max_new_units <= 12:
        raise ValueError("new-unit budget must be an integer in [0, 12]")
    identity = study_identity(panels)
    # Validate all pinned bytes even when the checkpoint is already complete.
    for panel in panels:
        load_pinned_panel(directory, panel)
    with _exclusive(checkpoint):
        units = _load(checkpoint, identity)
        remaining = [key for key in expected_grid(identity) if key not in units]
        prepared = {}
        if not checkpoint.exists():
            _atomic_write(checkpoint, _wrap(identity, units))
        for key in remaining[:max_new_units]:
            panel, model, fold_str = key.split(":")
            if panel not in prepared:
                prepared[panel] = _prepare(directory, panel)
            long, folds = prepared[panel]
            record = _unit(panel, model, folds[int(fold_str)], long)
            units[key] = record
            _atomic_write(checkpoint, _wrap(identity, units))
        return _wrap(identity, units)
