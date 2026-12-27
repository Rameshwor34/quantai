"""Standard-library validation of the versioned, gap-aware public chart contract.

Validates serialized path consistency and explicit support states, not return
source truth. Legacy snapshots remain frozen and are not re-certified.
"""
from __future__ import annotations

import math
from datetime import date

CHART_SCHEMA = "cashflow_free_nav_path_v1"
CHART_SERIES = ("gross", "net", "benchmark")
_FIRST_GAP = {"missing_return", "rejected_return", "unsupported_return", "numerical_range"}
_MAX_ROWS = 10_000


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def validate_gap_aware_chart(record: dict) -> None:
    """Reject null coercions, false restarts, date mismatch and false drawdown.

    This contract is used only for new chart_path records. Legacy artifact
    validation remains with the existing callers.
    """
    try:
        contract, meta = record["chart_path"], record["meta"]
        equity, drawdown = record["equity"], record["drawdown"]
        days = equity["dates"]
        if (not isinstance(contract, dict) or contract.get("schema") != CHART_SCHEMA
                or set(contract) != {"schema", "status", "validated_net_max_drawdown"}
                or not isinstance(days, list) or not 1 <= len(days) <= _MAX_ROWS
                or drawdown["dates"] != days or type(meta["n_days"]) is not int
                or meta["n_days"] != len(days) or meta["eval_start"] != days[0]
                or meta["eval_end"] != days[-1]):
            raise ValueError("invalid chart schema or complete date grid")
        parsed = [date.fromisoformat(d) for d in days]
        if (any(d.isoformat() != raw for d, raw in zip(parsed, days, strict=True))
                or any(a >= b for a, b in zip(parsed[:-1], parsed[1:], strict=True))):
            raise ValueError("invalid chart calendar")
        status = contract["status"]
        if not isinstance(status, dict) or set(status) != set(CHART_SERIES):
            raise ValueError("invalid chart status fields")
        net_dd = drawdown["net"]
        if not isinstance(net_dd, list) or len(net_dd) != len(days):
            raise ValueError("invalid drawdown chart length")
        for key in CHART_SERIES:
            series, states = equity[key], status[key]
            if (not isinstance(series, list) or not isinstance(states, list)
                    or len(series) != len(days) or len(states) != len(days)):
                raise ValueError("invalid chart observations")
            stopped, peak = None, 1.
            for i, (value, state) in enumerate(zip(series, states, strict=True)):
                if stopped is not None:
                    if state != stopped or value is not None:
                        raise ValueError("chart resumes after a gap or ruin")
                elif state == "validated":
                    if not _finite(value) or value < 0:
                        raise ValueError("invalid validated NAV")
                    peak = max(peak, value)
                    if value == 0:
                        stopped = "after_ruin"
                elif isinstance(state, str) and state in _FIRST_GAP and value is None:
                    stopped = "prior_gap"
                else:
                    raise ValueError("invalid chart support state")
                if key == "net":
                    dd = net_dd[i]
                    if value is None:
                        if dd is not None:
                            raise ValueError("unsupported NAV cannot have a drawdown")
                    elif not _finite(dd) or not -1 <= dd <= 0 or not math.isclose(
                            dd, value / peak - 1., abs_tol=1e-12, rel_tol=1e-12):
                        raise ValueError("drawdown does not match validated NAV and initial peak")
        reported = contract["validated_net_max_drawdown"]
        if all(s == "validated" for s in status["net"]):
            expected = max(0., -min(net_dd))
            if (not _finite(reported) or not 0 <= reported <= 1
                    or not math.isclose(reported, expected, rel_tol=1e-12, abs_tol=1e-12)):
                raise ValueError("complete validated maximum drawdown disagrees with chart")
            headline = record["metrics"]["max_drawdown"]
            if not _finite(headline) or not math.isclose(headline, reported, rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError("complete validated maximum drawdown disagrees with run metric")
        elif reported is not None:
            raise ValueError("incomplete net path cannot report complete maximum drawdown")
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("invalid gap-aware chart") from exc
