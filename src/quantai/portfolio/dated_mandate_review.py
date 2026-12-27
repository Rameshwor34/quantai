"""Dated hypothetical mandate transitions using the existing causal target solver."""

from dataclasses import dataclass

import pandas as pd

from quantai.portfolio._inputs import finite_returns, positive_integer
from quantai.portfolio._inputs import utc_timestamp as utc
from quantai.portfolio.benchmark_mandate import MandateLimits, MandateSnapshot, solve_benchmark_mandate


@dataclass(frozen=True)
class MandateVersion:
    version: str
    predecessor: str | None
    effective_at: pd.Timestamp
    available_at: pd.Timestamp
    limits: MandateLimits


def dated_mandate_review(
    returns, *, return_observed_at, expected_return_labels, snapshots, versions, lookback
):
    """Explicit decision sequence, no forward fill of classifications or benchmark snapshots."""
    x = finite_returns(returns, min_rows=4)
    if (
        not isinstance(x.index, pd.DatetimeIndex)
        or str(x.index.tz) != "UTC"
        or not x.index.equals(expected_return_labels)
    ):
        raise ValueError("complete UTC return calendar required")
    if not isinstance(return_observed_at, pd.Series) or not return_observed_at.index.equals(x.index):
        raise ValueError("aligned return clocks required")
    lookback = positive_integer(lookback, "lookback", minimum=3)
    if not 1 <= len(versions) <= 100 or not 1 <= len(snapshots) <= 1000:
        raise ValueError("bounded versions and snapshots required")
    ledger = []
    seen = set()
    prior_effective = None
    prior_id = None
    for version in versions:
        effective = utc(version.effective_at, "mandate effective")
        available = utc(version.available_at, "mandate available")
        if not isinstance(version.version, str) or not version.version or version.version in seen:
            raise ValueError("invalid version identity")
        if version.predecessor != prior_id or prior_effective is not None and effective <= prior_effective:
            raise ValueError("mandate version chain broken or ambiguous chronology")
        seen.add(version.version)
        prior_id = version.version
        prior_effective = effective
        ledger.append((effective, available, version))
    last_decision = None
    preceding_target = None
    preceding_version = None
    results = []
    for snapshot in snapshots:
        if not isinstance(snapshot, MandateSnapshot):
            raise ValueError("explicit snapshot required")
        issue = utc(snapshot.decision_at, "issue")
        if issue not in x.index or last_decision is not None and issue <= last_decision:
            raise ValueError("invalid or unordered decision clock")
        i = x.index.get_loc(issue)
        if i < lookback:
            raise ValueError("insufficient prior window")
        last_decision = issue
        # A declared change effective by the decision but not admitted by that
        # clock renders the mandate unresolved in this retrospective review.
        # Do not silently reuse old limits or disclose its future parameters.
        effective_rows = [row for row in ledger if row[0] <= issue]
        if not effective_rows or effective_rows[-1][1] >= issue:
            results.append(
                {
                    "decision": issue.isoformat(),
                    "status": "mandate_unavailable",
                    "target": None,
                    "preceding_target_delta": None,
                }
            )
            preceding_target = None
            preceding_version = None
            continue
        effective, available, version = effective_rows[-1]
        r = solve_benchmark_mandate(
            x.iloc[i - lookback : i],
            snapshot,
            version.limits,
            return_observed_at=return_observed_at.iloc[i - lookback : i],
            expected_return_labels=expected_return_labels[i - lookback : i],
        )
        target = r["weights"]
        delta = None if preceding_target is None else float((target - preceding_target).abs().sum() / 2)
        results.append(
            {
                "decision": issue.isoformat(),
                "status": "hypothetical_target",
                "version": version.version,
                "version_predecessor": version.predecessor,
                "effective": effective.isoformat(),
                "available": available.isoformat(),
                "preceding_admitted_version": preceding_version,
                "preceding_target_delta": delta,
                "target": {str(k): float(v) for k, v in target.items()},
                "forecast_tracking_error": float(r["forecast_tracking_error"]),
                "annual_variance": float(r["annual_variance"]),
                "max_constraint_violation": float(r["max_constraint_violation"]),
            }
        )
        preceding_target = target.copy()
        preceding_version = version.version
    return {
        "scope": "hypothetical_dated_mandate",
        "retrospective_declared_schedule_support_only": True,
        "decisions": results,
        "delta_is_executed_turnover": False,
        "real_source_validated": False,
    }
