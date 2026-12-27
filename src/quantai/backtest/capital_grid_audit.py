"""Private fixed-intent capital-grid economics using strict B2 execution.

The same frozen target decisions, market/benchmark/support operands and costs
are replayed at each declared initial capital. ADV is a capacity proxy only.
No market data, portfolio recommendation, actual execution or capacity claim.
"""

from __future__ import annotations

import copy
import math

from quantai.backtest.source_admission import content_sha256

REQUIRED = {"schema", "base_financial_input", "initial_capital_grid"}
LEDGER_KEYS = (
    "requested_notional",
    "filled_notional",
    "unfilled_notional",
    "fees",
    "spread",
    "impact",
    "total_cost",
    "market_pnl",
    "terminal_nav",
    "requests_above_participation_cap",
    "participation_cap_hit_count",
    "order_bars",
    "cash_budget_hit_bars",
    "turnover_cap_hit_bars",
    "mean_turnover_per_bar",
)


def _digest(payload):
    return content_sha256(payload)


def _ratio(n, d):
    return n / d if d > 0 else None


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"finite numeric {name} required")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} outside finite numeric range") from exc
    if not math.isfinite(value):
        raise ValueError(f"finite numeric {name} required")
    return value


def _ledger(ledger, capital):
    data = {k: _finite(ledger[k], k) for k in LEDGER_KEYS}
    cash_interest = _finite(ledger.get("cash_interest", 0.0), "cash interest")
    if not ledger["reconciliation"]["passes"]:
        raise ArithmeticError("underlying cash-funded ledger not reconciled")
    if (
        min(
            data["requested_notional"],
            data["filled_notional"],
            data["unfilled_notional"],
            data["total_cost"],
            data["terminal_nav"],
        )
        < 0
    ):
        raise ArithmeticError("negative aggregate notional, cost or terminal NAV")
    for lhs, rhs in (
        (
            data["requested_notional"],
            data["filled_notional"] + data["unfilled_notional"],
        ),
        (data["total_cost"], data["fees"] + data["spread"] + data["impact"]),
        (
            data["terminal_nav"],
            capital + data["market_pnl"] + cash_interest - data["total_cost"],
        ),
    ):
        if not math.isclose(lhs, rhs, rel_tol=1e-11, abs_tol=1e-6):
            raise ArithmeticError("capital-grid cash/notional identity failed")
    return {
        **data,
        "cash_interest": cash_interest,
        "fill_fraction_of_requested": _ratio(
            data["filled_notional"], data["requested_notional"]
        ),
        "unfilled_fraction_of_requested": _ratio(
            data["unfilled_notional"], data["requested_notional"]
        ),
        "gross_requested_multiple_initial_capital": data["requested_notional"]
        / capital,
        "gross_filled_multiple_initial_capital": data["filled_notional"] / capital,
        "total_modeled_cost_bp_initial_capital": 1e4 * data["total_cost"] / capital,
        "cost_bp_per_filled_notional": None
        if data["filled_notional"] <= 0
        else 1e4 * data["total_cost"] / data["filled_notional"],
        "net_growth_fraction": data["terminal_nav"] / capital - 1.0,
    }


def audit_capital_grid(payload, audit_engine):
    """Recompute the strict financial audit for each capital; no result reuse.

    The engine is supplied by the trusted local CLI, not user input. B2's
    inputs, gates, and ledger computations are reused without modifying them.
    """
    if (
        type(payload) is not dict
        or set(payload) != REQUIRED
        or payload["schema"] != "financial-capital-grid-input-v1"
    ):
        raise ValueError("exact documented capital-grid input fields required")
    base = payload["base_financial_input"]
    if (
        type(base) is not dict
        or base.get("schema") != "financial-audit-input-v1"
        or "execution_policy" not in base
        or not {"eligible", "sigma", "adv"} <= base.keys()
    ):
        raise ValueError(
            "explicit strict cash-funded financial audit base input required"
        )
    dates, assets = base.get("dates"), base.get("assets")
    if (
        type(dates) is not list
        or not 2 <= len(dates) <= 2000
        or type(assets) is not list
        or not 1 <= len(assets) <= 50
    ):
        raise ValueError("bounded capital-grid date and asset support required")
    # The native research engine permits unused missing return cells. This
    # comparison is deliberately stricter: every capital scenario must carry
    # the exact same complete asset-by-date price/return support, even for a
    # security held only in larger-capital rows. No common-support selection
    # after seeing strategy holdings or performance.
    returns = base.get("returns")
    if type(returns) is not list or len(returns) != len(dates):
        raise ValueError("complete common return panel required")
    if any(type(row) is not list or len(row) != len(assets) for row in returns):
        raise ValueError("complete common asset-by-date support required")
    for row in returns:
        for v in row:
            if _finite(v, "market return") <= -1:
                raise ValueError(
                    "capital-grid comparison requires positive-wealth complete return support"
                )
    grid = payload["initial_capital_grid"]
    if type(grid) is not list or not 2 <= len(grid) <= 8:
        raise ValueError("require 2..8 prespecified strictly increasing capital values")
    capitals = [_finite(v, "capital") for v in grid]
    if not all(1 <= x <= 1e8 for x in capitals) or any(
        a >= b for a, b in zip(capitals, capitals[1:])
    ):
        raise ValueError(
            "strictly ascending capital grid in [1, 100 million] common-currency units required"
        )
    if len(dates) * len(assets) * len(capitals) > 250_000:
        raise ValueError("combined replay input exceeds bounded local profile")
    if (
        type(base.get("cost_model")) is not dict
        or _finite(base["cost_model"].get("capital"), "base capital") != capitals[0]
    ):
        raise ValueError("base cost-model capital must equal first grid value")
    frozen = copy.deepcopy(base)
    frozen["cost_model"]["capital"] = "only-varied-grid-operand"
    digest = _digest(frozen)
    rows = []
    reference = None
    benchmark_reference = None
    source_reference = None
    for capital in capitals:
        candidate = copy.deepcopy(base)
        candidate["cost_model"]["capital"] = capital
        native_input_digest = _digest(candidate)
        output = audit_engine(candidate)
        candidate["cost_model"]["capital"] = "only-varied-grid-operand"
        if _digest(candidate) != digest:
            raise ValueError("noncapital operand changed during replay")
        if (
            output.get("schema") != "financial-audit-report-v1"
            or output.get("rights_verified") is not False
        ):
            raise ValueError("unexpected strict financial audit scope")
        metrics = output["metrics"]
        if (
            metrics.get("profile") != "financial-audit-cash-funded-v1"
            or metrics.get("initial_cash") != capital
        ):
            raise ValueError("wrong underlying cash-funded profile or capital")
        source_review = copy.deepcopy(output["source_admission"])
        if source_review.pop("input_canonical_sha256") != native_input_digest:
            raise ValueError("strict native audit input commitment mismatch")
        refs = (metrics["benchmark"], source_review, metrics["currency"])
        if reference is None:
            benchmark_reference = refs[0]
            source_reference = refs[1]
            reference = refs
        elif refs != reference:
            raise ValueError(
                "benchmark reference, support or source admission changed across capital scenarios"
            )
        funded = _ledger(metrics["funded_ledger"], capital)
        zero = _ledger(metrics["zero_friction_ledger"], capital)
        bridge = metrics["funded_minus_zero_friction"]
        nav_delta = funded["terminal_nav"] - zero["terminal_nav"]
        market_delta = funded["market_pnl"] - zero["market_pnl"]
        interest_delta = funded["cash_interest"] - zero["cash_interest"]
        costs_delta = funded["total_cost"] - zero["total_cost"]
        if not math.isclose(
            nav_delta,
            market_delta + interest_delta - costs_delta,
            rel_tol=1e-10,
            abs_tol=1e-6,
        ):
            raise ArithmeticError(
                "capital-grid funded versus zero-friction bridge failed"
            )
        if abs(_finite(bridge["bridge_error"], "native bridge error")) > 1e-6:
            raise ArithmeticError("native counterfactual bridge failed")
        benchmark_return = metrics["benchmark"]["total_return"]
        net_return = metrics["net"]["total_return"]
        if (
            benchmark_return is None
            or net_return is None
            or not math.isclose(
                net_return, funded["net_growth_fraction"], rel_tol=1e-10, abs_tol=1e-8
            )
        ):
            raise ArithmeticError(
                "matched benchmark or net financial summary unsupported"
            )
        row = {
            "initial_capital": capital,
            "native_input_sha256": native_input_digest,
            "funded": funded,
            "zero_friction_same_caps": zero,
            "funded_minus_zero_friction": {
                "wealth_difference_bp_initial_capital": 1e4 * nav_delta / capital,
                "market_pnl_difference_bp_initial_capital": 1e4
                * market_delta
                / capital,
                "cash_interest_difference_bp_initial_capital": 1e4
                * interest_delta
                / capital,
                "modeled_cost_difference_bp_initial_capital": 1e4
                * costs_delta
                / capital,
                "nav_bridge_residual": nav_delta
                - market_delta
                - interest_delta
                + costs_delta,
            },
            "net_minus_benchmark_bp_same_horizon": 1e4
            * (net_return - benchmark_return),
            "net_excess_sharpe_mechanical": metrics["net"]["excess_sharpe"],
            "net_max_drawdown": metrics["net"]["max_drawdown"],
            "net_signed_period_es": metrics["net"]["tail_risk"]["signed_es"],
            "tail_alpha": metrics["net"]["tail_risk"]["alpha"],
            "observation_count": len(dates),
        }
        rows.append(row)
    smallest = rows[0]["funded"]
    for row in rows:
        actual = row["funded"]
        fill_diff = (
            actual["fill_fraction_of_requested"]
            - smallest["fill_fraction_of_requested"]
            if actual["fill_fraction_of_requested"] is not None
            and smallest["fill_fraction_of_requested"] is not None
            else None
        )
        row["versus_smallest_grid_scenario"] = {
            "net_growth_difference_bp": 1e4
            * (actual["net_growth_fraction"] - smallest["net_growth_fraction"]),
            "cost_bp_initial_capital_difference": actual[
                "total_modeled_cost_bp_initial_capital"
            ]
            - smallest["total_modeled_cost_bp_initial_capital"],
            "fill_fraction_difference": fill_diff,
        }
    exceeded = [
        r["initial_capital"]
        for r in rows
        if r["funded"]["requests_above_participation_cap"] > 0
    ]
    not_exceeded = [
        r["initial_capital"]
        for r in rows
        if r["funded"]["requests_above_participation_cap"] == 0
    ]
    filled = [
        r["initial_capital"]
        for r in rows
        if r["funded"]["requested_notional"] > 0
        and math.isclose(
            r["funded"]["filled_notional"],
            r["funded"]["requested_notional"],
            abs_tol=1e-6,
            rel_tol=1e-12,
        )
    ]
    return {
        "schema": "financial-capital-grid-report-v1",
        "data_scope": base["data_scope"],
        "currency": reference[2],
        "fixed_noncapital_input_sha256": digest,
        "only_varied_operand": "cost_model.capital",
        "source_and_rights_admission": source_reference,
        "benchmark": benchmark_reference,
        "capital_grid_rows": rows,
        "first_observed_cap_exceedance_grid_capital": min(exceeded)
        if exceeded
        else None,
        "observed_grid_capitals_without_request_above_proxy_cap": not_exceeded,
        "observed_grid_capitals_with_all_nonzero_requests_filled": filled,
        "interpretation": [
            "All grid rows reuse identical dated targets, complete market return support, cash reference, benchmark, eligibility, sigma, ADV/caps and cost assumptions; only starting hypothetical AUM changes.",
            "Cash-funded holdings and realized modeled request notionals evolve endogenously with capital/costs/caps. Same target decisions do not imply same achieved asset exposure.",
            "Zero-friction counterfactual retains participation and turnover caps, and recomputes its own path; wealth difference includes differing exposure/cash interest as well as direct costs.",
            "All cost bps normalized by initial capital or filled notional as named, not elapsed annualized costs. Fill fraction excludes not-requested assets.",
            "Observed first proxy-cap breach is a grid point, not a mathematical threshold, optimum capital or actual fillability/capacity. No interpolation or extrapolation.",
            "ADV, return and cost inputs are stipulated or caller-declared local evidence; no market impact calibration, quote queue, execution/settlement or commercial readiness established.",
        ],
    }
