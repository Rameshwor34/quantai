"""Process-local weighted admission for validated, read-only research calculations.

Counts are conservative policy proxies, not benchmarks, memory estimates or
distributed quotas. No raw request content, identifiers or history retained.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager

from quantai_api import schemas
from quantai_api.store import MAX_RETURN_ROWS

# A single maximum legal request fits every dimension. The existing separate
# middleware cap still bounds simultaneous POST handlers irrespective of weight.
LIMITS = {
    "path_time_cells": 1_000_000,
    "bootstrap_draws": 2_000,
    "execution_observation_scenarios": 900,
    "stress_scenarios": 12,
    "optimizer_slots": 2,
    "rolling_window_proxy": 2 * MAX_RETURN_ROWS * 366,
    "drawdown_scan_proxy": 2 * MAX_RETURN_ROWS,
}


class WorkloadBusy(RuntimeError):
    """Local weighted budget is currently unavailable."""


def estimate(request: schemas.RequestModel) -> dict[str, int]:
    """Estimate from validated request values; never inspect raw wire data."""
    cost = dict.fromkeys(LIMITS, 0)
    model = type(request)
    if model is schemas.MineSensitivityRequest:
        cost["path_time_cells"] = (request.baseline.n_paths * request.baseline.horizon_months
                                   * (1 + len(request.variants)))
    elif model is schemas.MineRequest:
        cost["path_time_cells"] = request.n_paths * request.horizon_months
    elif model in (schemas.MineEconomicRequest, schemas.MinePairedEconomicRequest):
        factor = 2 if model is schemas.MinePairedEconomicRequest else 1
        cost["path_time_cells"] = factor * request.witness.paths * request.witness.days
    elif model is schemas.PortfolioRequest:
        cost["optimizer_slots"] = 1
    elif model is schemas.ExecutionCapacityRequest:
        cost["execution_observation_scenarios"] = request.observations * len(request.participation_limits)
    elif model is schemas.TailComparisonRequest:
        cost["bootstrap_draws"] = request.n_boot
        cost["rolling_window_proxy"] = 2 * MAX_RETURN_ROWS * request.window
    elif model is schemas.ForecastBootstrapRequest:
        cost["bootstrap_draws"] = request.n_boot
        cost["rolling_window_proxy"] = MAX_RETURN_ROWS * request.window
    elif model is schemas.CoverageStressRequest:
        cost["stress_scenarios"] = len(request.shocks)
        cost["rolling_window_proxy"] = MAX_RETURN_ROWS * request.window
    elif model is schemas.ForecastRequest:
        cost["rolling_window_proxy"] = MAX_RETURN_ROWS * request.window
    elif model is schemas.DrawdownRequest:
        cost["drawdown_scan_proxy"] = MAX_RETURN_ROWS
    elif model not in (schemas.RunRequest, schemas.MineOperatingRequest):
        raise ValueError("unregistered workload request model")
    return cost


class WorkloadGate:
    def __init__(self, limits: dict[str, int] | None = None) -> None:
        limits = LIMITS if limits is None else limits
        if set(limits) != set(LIMITS) or any(type(v) is not int or v < 0 for v in limits.values()):
            raise ValueError("invalid workload limits")
        self._limits = dict(limits)
        self._active = dict.fromkeys(LIMITS, 0)
        self._lock = threading.Lock()

    @contextmanager
    def reserve(self, cost: dict[str, int]):
        if set(cost) != set(LIMITS) or any(type(v) is not int or v < 0 for v in cost.values()):
            raise ValueError("invalid workload reservation")
        # Snapshot caller's mapping before reserve/release; do not retain
        # potentially mutable user input or permit a caller to corrupt counters.
        reserved = dict(cost)
        with self._lock:
            if any(self._active[key] + amount > self._limits[key] for key, amount in reserved.items()):
                raise WorkloadBusy("local research workload capacity busy")
            for key, amount in reserved.items():
                self._active[key] += amount
        try:
            yield
        finally:
            with self._lock:
                for key, amount in reserved.items():
                    self._active[key] -= amount

    def snapshot(self) -> dict:
        """Fixed-cardinality internal witness; not a new public endpoint."""
        with self._lock:
            return {"limits": dict(self._limits), "active": dict(self._active)}


GATE = WorkloadGate()


@contextmanager
def admitted(request: schemas.RequestModel):
    # Reservation lasts until synchronous calculation exits, including errors.
    # No claim that disconnect/cancellation terminates numerical work.
    with GATE.reserve(estimate(request)):
        yield
