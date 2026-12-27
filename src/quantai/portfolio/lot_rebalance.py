"""Offline, exact-model integer-lot rebalance with opening holdings and cash.

The optimizer emits a hypothetical feasible fill and reconciles it using
integer minor currency units. No market connectivity, actual orders, inferred
marks, lot rounding after the solve, or authenticated financial advice.
"""

from __future__ import annotations

import re
from fractions import Fraction

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from quantai.multicurrency.model import Currency, array, bounded_int, clock, fields, rational, sha, symbol

SCHEMA = "quantai-lot-rebalance-scenario-v1"
MAX_NAV = 10**10  # minor units, bounded numerical model; not a capacity estimate
MAX_UNITS = 10**6
MAX_ASSETS = 24
MAX_SCENARIOS = 24
BPS = 10_000
_INTEGER_TOLERANCE = 1e-6
_OBJECTIVE_TOLERANCE = 1e-8
_RECEIPT = re.compile(r"[0-9a-f]{64}\Z")
_FIELDS = {
    "schema",
    "data_scope",
    "currency",
    "minor_digits",
    "decision_at",
    "holdings_at",
    "opening_state_receipt_sha256",
    "forecast_observed_at",
    "forecast_receipt_sha256",
    "opening_free_cash_minor",
    "opening_unsettled_minor",
    "reuse_sale_proceeds",
    "min_free_cash_weight_bps",
    "turnover_cap_bps",
    "max_mark_age_seconds",
    "objective",
    "target_cash_weight_bps",
    "target_asset_weight_bps",
    "tracking_cost_penalty_bps",
    "assets",
    "scenarios",
}
_ASSET_FIELDS = {
    "symbol",
    "opening_units",
    "lot_units",
    "mark_minor_per_unit",
    "min_trade_notional_minor",
    "max_trade_notional_minor",
    "fee_minor_per_lot",
    "spread_minor_per_lot",
    "eligible",
    "min_weight_bps",
    "max_weight_bps",
    "mark_event_at",
    "mark_observed_at",
    "mark_receipt_sha256",
}
_SCENARIO_FIELDS = {"id", "asset_return_bps", "free_cash_return_bps"}


def _integer(value, name, low=0, high=MAX_NAV):
    return bounded_int(value, name, low, high)


def _receipt(value, name):
    if not isinstance(value, str) or not _RECEIPT.fullmatch(value):
        raise ValueError(f"explicit {name} SHA-256 claim required")
    return value


def _ceil_div(numer, denom):
    return (numer + denom - 1) // denom


def _admit(payload):
    fields(payload, _FIELDS)
    if payload["schema"] != SCHEMA or payload["data_scope"] not in {
        "stipulated_model_scenario",
        "caller_declared_private_model",
    }:
        raise ValueError("explicit offline lot-rebalance scenario required")
    Currency(payload["currency"], payload["minor_digits"])
    decision = clock(payload["decision_at"])
    if clock(payload["holdings_at"]) != decision:
        raise ValueError("opening holdings clock must equal decision, no unchanged-holdings assumption")
    if clock(payload["forecast_observed_at"]) >= decision:
        raise ValueError("scenario forecast must be observed strictly before decision")
    _receipt(payload["opening_state_receipt_sha256"], "opening state")
    _receipt(payload["forecast_receipt_sha256"], "forecast")
    free = _integer(payload["opening_free_cash_minor"], "free cash")
    pending = _integer(payload["opening_unsettled_minor"], "unsettled cash claim")
    if type(payload["reuse_sale_proceeds"]) is not bool:
        raise ValueError("sale proceeds reuse must explicitly be true or false")
    _integer(payload["min_free_cash_weight_bps"], "free-cash floor", 0, BPS)
    _integer(payload["turnover_cap_bps"], "gross turnover cap", 0, 2 * BPS)
    max_age = _integer(payload["max_mark_age_seconds"], "mark age", 0, 86400 * 31)
    objective = payload["objective"]
    if objective not in {"robust_wealth", "target_tracking"}:
        raise ValueError("unknown fixed rebalance objective")
    penalty = _integer(payload["tracking_cost_penalty_bps"], "tracking cost penalty", 0, 10 * BPS)
    if objective == "robust_wealth" and penalty != 0:
        raise ValueError("tracking penalty is unused in robust wealth objective")
    assets = array(payload["assets"], MAX_ASSETS, minimum=1)
    names = []
    marked = []
    lots_value = []
    per_lot_cost = []
    for a in assets:
        fields(a, _ASSET_FIELDS)
        name = symbol(a["symbol"])
        if name in names:
            raise ValueError("duplicate instrument")
        names.append(name)
        units = _integer(a["opening_units"], "opening units", 0, MAX_UNITS)
        lot = _integer(a["lot_units"], "units per lot", 1, MAX_UNITS)
        price = _integer(a["mark_minor_per_unit"], "unit mark", 1, MAX_NAV)
        marked.append(units * price)
        value = lot * price
        if value > MAX_NAV:
            raise ValueError("lot notional exceeds numerical model envelope")
        lots_value.append(value)
        fee = _integer(a["fee_minor_per_lot"], "per-lot fee")
        spread = _integer(a["spread_minor_per_lot"], "per-lot spread")
        if fee + spread >= value:
            raise ValueError("stipulated fee and spread per lot must be less than marked lot principal")
        per_lot_cost.append(fee + spread)
        _integer(a["min_trade_notional_minor"], "minimum trade notional")
        _integer(a["max_trade_notional_minor"], "maximum trade notional")
        if type(a["eligible"]) is not bool:
            raise ValueError("eligibility must explicitly be boolean")
        lo = _integer(a["min_weight_bps"], "minimum asset weight", 0, BPS)
        hi = _integer(a["max_weight_bps"], "maximum asset weight", 0, BPS)
        if lo > hi:
            raise ValueError("minimum asset weight exceeds maximum")
        event, observed = clock(a["mark_event_at"]), clock(a["mark_observed_at"])
        if not event <= observed <= decision:
            raise ValueError("opening mark must be observed at or before decision")
        if (decision - event).total_seconds() > max_age:
            raise ValueError("stale opening mark; do not optimize incomplete NAV")
        _receipt(a["mark_receipt_sha256"], "mark")
    nav = free + pending + sum(marked)
    if not 1 <= nav <= MAX_NAV:
        raise ValueError("positive opening NAV within numerical model envelope required")
    if sum(a["min_weight_bps"] for a in assets) + payload["min_free_cash_weight_bps"] > BPS:
        raise ValueError("asset and free-cash floors exceed full NAV")
    # Position constraints and cost/turnover are in exact opening minor units;
    # the solver works in normalized NAV units. Bound tiny lot coefficients
    # and enormous lot counts instead of hiding an unresolvable trade.
    minimum, max_buys, max_sells = [], [], []
    turn_budget = payload["turnover_cap_bps"] * nav // BPS
    for a, value in zip(assets, lots_value, strict=True):
        cap = min(a["max_trade_notional_minor"], turn_budget) // value
        cap = min(cap, MAX_UNITS // a["lot_units"])
        buy_cap = min(cap, (MAX_UNITS - a["opening_units"]) // a["lot_units"])
        sell_cap = min(cap, a["opening_units"] // a["lot_units"])
        floor = max(1, _ceil_div(a["min_trade_notional_minor"], value))
        if not a["eligible"]:
            buy_cap = sell_cap = 0
        if buy_cap < floor:
            buy_cap = 0
        if sell_cap < floor:
            sell_cap = 0
        if max(buy_cap, sell_cap) and value / nav < 1e-8:
            raise ValueError("eligible lot size below supported solver resolution relative to NAV")
        minimum.append(floor)
        max_buys.append(buy_cap)
        max_sells.append(sell_cap)
    targets = payload["target_asset_weight_bps"]
    cash_target = payload["target_cash_weight_bps"]
    if (targets is None) != (cash_target is None):
        raise ValueError("target assets and cash must be specified together")
    if targets is not None:
        if type(targets) is not dict or set(targets) != set(names):
            raise ValueError("target weights require exact complete asset identifiers")
        _integer(cash_target, "target cash weight", 0, BPS)
        for a in targets:
            _integer(targets[a], "target asset weight", 0, BPS)
        if sum(targets.values()) + cash_target != BPS:
            raise ValueError("target asset and cash weights must sum exactly to 10000 bp")
    if objective == "target_tracking" and targets is None:
        raise ValueError("integer target tracking requires explicit asset and cash weights")
    scenarios = array(payload["scenarios"], MAX_SCENARIOS, minimum=1)
    scenario_ids = set()
    for s in scenarios:
        fields(s, _SCENARIO_FIELDS)
        ident = symbol(s["id"])
        if ident in scenario_ids:
            raise ValueError("duplicate scenario identifier")
        scenario_ids.add(ident)
        a = s["asset_return_bps"]
        if type(a) is not dict or set(a) != set(names):
            raise ValueError("scenario returns require exact complete asset identifiers")
        for v in a.values():
            _integer(v, "stipulated asset simple return bp", -BPS, 10 * BPS)
        _integer(s["free_cash_return_bps"], "stipulated free cash return bp", -BPS + 1, 10 * BPS)
    return {
        "assets": assets,
        "names": names,
        "marked": marked,
        "lot_value": lots_value,
        "per_lot_cost": per_lot_cost,
        "nav": nav,
        "min_lots": minimum,
        "max_buys": max_buys,
        "max_sells": max_sells,
    }


def _ledger(payload, model, buys, sells):
    """Independent integer reconstruction; no use of solver cash slack."""
    nav = model["nav"]
    assets = model["assets"]
    free0 = payload["opening_free_cash_minor"]
    pending0 = payload["opening_unsettled_minor"]
    errors = []
    rows = []
    for i, (a, b, s) in enumerate(zip(assets, buys, sells, strict=True)):
        lv = model["lot_value"][i]
        if (
            type(b) is not int
            or type(s) is not int
            or min(b, s) < 0
            or b > model["max_buys"][i]
            or s > model["max_sells"][i]
            or (b and s)
            or ((b or s) and max(b, s) < model["min_lots"][i])
        ):
            errors.append(f"{a['symbol']}: invalid integer trade/size/eligibility/capacity")
        units = a["opening_units"] + (b - s) * a["lot_units"]
        if units < 0 or units > MAX_UNITS:
            errors.append(f"{a['symbol']}: invalid closing units")
        rows.append(
            {
                "symbol": a["symbol"],
                "mark_minor_per_unit": a["mark_minor_per_unit"],
                "opening_units": a["opening_units"],
                "lot_units": a["lot_units"],
                "opening_value_minor": model["marked"][i],
                "buy_lots": b,
                "sell_lots": s,
                "buy_units": b * a["lot_units"],
                "sell_units": s * a["lot_units"],
                "buy_principal_minor": b * lv,
                "sell_principal_minor": s * lv,
                "fee_minor": (b + s) * a["fee_minor_per_lot"],
                "spread_minor": (b + s) * a["spread_minor_per_lot"],
                "closing_units": units,
                "closing_mark_value_minor": units * a["mark_minor_per_unit"],
                "opening_odd_lot_units": a["opening_units"] % a["lot_units"],
                "eligible": a["eligible"],
                "declared_min_trade_minor": a["min_trade_notional_minor"],
                "declared_max_trade_minor": a["max_trade_notional_minor"],
                "effective_min_lots": model["min_lots"][i],
                "effective_max_buy_lots": model["max_buys"][i],
                "effective_max_sell_lots": model["max_sells"][i],
                "closing_odd_lot_units": units % a["lot_units"],
            }
        )
    buy = sum(r["buy_principal_minor"] for r in rows)
    sell = sum(r["sell_principal_minor"] for r in rows)
    fee = sum(r["fee_minor"] for r in rows)
    spread = sum(r["spread_minor"] for r in rows)
    cost = fee + spread
    gross = buy + sell
    free = free0 - buy - cost + (sell if payload["reuse_sale_proceeds"] else 0)
    pending = pending0 + (0 if payload["reuse_sale_proceeds"] else sell)
    cash_total = free + pending
    post = sum(r["closing_mark_value_minor"] for r in rows) + cash_total
    if post != nav - cost:
        errors.append("opening NAV, cost and closing NAV do not reconcile")
    if free < 0 or pending < 0 or post <= 0:
        errors.append("negative available cash, unsettled claim or nonpositive ending NAV")
    if gross * BPS > payload["turnover_cap_bps"] * nav:
        errors.append("gross actual notional exceeds opening-NAV turnover cap")
    if free * BPS < payload["min_free_cash_weight_bps"] * post:
        errors.append("free cash floor breached")
    for a, row in zip(assets, rows, strict=True):
        amount = row["closing_mark_value_minor"]
        if not a["min_weight_bps"] * post <= amount * BPS <= a["max_weight_bps"] * post:
            errors.append(f"{a['symbol']}: postcost weight outside box")
    scenario_values = {}
    for s in payload["scenarios"]:
        pnl_num = sum(r["closing_mark_value_minor"] * s["asset_return_bps"][r["symbol"]] for r in rows)
        free_num = free * s["free_cash_return_bps"]
        terminal_num = post * BPS + pnl_num + free_num
        scenario_values[s["id"]] = {
            "terminal_nav_minor_x10000": terminal_num,
            "modeled_asset_pnl_minor_x10000": pnl_num,
            "modeled_free_cash_pnl_minor_x10000": free_num,
            "modeled_unsettled_pnl_minor_x10000": 0,
        }
    worst = min(s["terminal_nav_minor_x10000"] for s in scenario_values.values())
    target_error = None
    exact_deviation_total = None
    if payload["target_asset_weight_bps"] is not None and post > 0:
        total = 0
        for r in rows:
            numerator = (
                r["closing_mark_value_minor"] * BPS - payload["target_asset_weight_bps"][r["symbol"]] * post
            )
            r["target_weight_deviation"] = rational(Fraction(numerator, post * BPS))
            total += abs(numerator)
        cash_error = cash_total * BPS - payload["target_cash_weight_bps"] * post
        total += abs(cash_error)
        target_error = {
            "half_l1_postcost_weight_deviation": rational(Fraction(total, 2 * post * BPS)),
            "cash_weight_deviation": rational(Fraction(cash_error, post * BPS)),
            "absolute_target_deviation_minor_x10000": total,
        }
        exact_deviation_total = total
    for r in rows:
        r["postcost_asset_weight"] = (
            rational(Fraction(r["closing_mark_value_minor"], post)) if post > 0 else None
        )
    tracking_objective = None
    if exact_deviation_total is not None:
        # sum absolute dollar deviations + declared multiple of actual costs,
        # expressed in exact minor*10000 units.
        tracking_objective = exact_deviation_total + payload["tracking_cost_penalty_bps"] * cost
    return {
        "feasible": not errors,
        "violations": errors,
        "opening_nav_minor": nav,
        "buy_principal_minor": buy,
        "sell_principal_minor": sell,
        "gross_trade_notional_minor": gross,
        "fee_minor": fee,
        "spread_minor": spread,
        "total_cost_minor": cost,
        "postcost_nav_minor": post,
        "opening_free_cash_minor": free0,
        "opening_unsettled_minor": pending0,
        "closing_free_cash_minor": free,
        "closing_unsettled_minor": pending,
        "gross_turnover_over_opening_nav": rational(Fraction(gross, nav)),
        "closing_free_cash_weight": rational(Fraction(free, post)) if post > 0 else None,
        "closing_total_cash_weight": rational(Fraction(cash_total, post)) if post > 0 else None,
        "assets": rows,
        "scenarios": scenario_values,
        "worst_terminal_nav_minor_x10000": worst,
        "target_deviation": target_error,
        "tracking_cost_objective_minor_x10000": tracking_objective,
    }


def _solve(payload, model):
    n = len(model["assets"])
    nav = model["nav"]
    tracking = payload["objective"] == "target_tracking"
    # [buy integer lots, sell integer lots, buy-active binary,
    # sell-active binary, absolute deviation auxiliaries (n+1) OR worst NAV]
    dim = 4 * n + (n + 1 if tracking else 1)
    ratio = np.asarray(model["lot_value"], dtype=float) / nav
    open_value = np.asarray(model["marked"], dtype=float) / nav
    fee = np.asarray(model["per_lot_cost"], dtype=float) / nav
    turnover = np.zeros(dim)
    turnover[:n] = ratio
    turnover[n : 2 * n] = ratio
    costs = np.zeros(dim)
    costs[:n] = fee
    costs[n : 2 * n] = fee
    delta = np.zeros((n, dim))
    delta[:, :n] = np.diag(ratio)
    delta[:, n : 2 * n] = -np.diag(ratio)
    free_change = -costs.copy()
    free_change[:n] -= ratio
    if payload["reuse_sale_proceeds"]:
        free_change[n : 2 * n] += ratio
    total_cash_change = -costs.copy()
    total_cash_change[:n] -= ratio
    total_cash_change[n : 2 * n] += ratio
    free0 = payload["opening_free_cash_minor"] / nav
    total_cash0 = (payload["opening_free_cash_minor"] + payload["opening_unsettled_minor"]) / nav
    rows, lower, upper = [], [], []

    def add(v, lo=-np.inf, hi=np.inf):
        rows.append(v)
        lower.append(lo)
        upper.append(hi)

    for i, a in enumerate(model["assets"]):
        for j, k, cap in ((i, 2 * n + i, model["max_buys"][i]), (n + i, 3 * n + i, model["max_sells"][i])):
            v = np.zeros(dim)
            v[j] = 1.0
            v[k] = -cap
            add(v, hi=0.0)
            v = np.zeros(dim)
            v[j] = 1.0
            v[k] = -model["min_lots"][i] if cap else 0.0
            add(v, lo=0.0)
        v = np.zeros(dim)
        v[2 * n + i] = v[3 * n + i] = 1.0
        add(v, hi=1.0)
        lo, hi = a["min_weight_bps"] / BPS, a["max_weight_bps"] / BPS
        add(delta[i] + lo * costs, lo=lo - open_value[i])
        add(delta[i] + hi * costs, hi=hi - open_value[i])
    floor = payload["min_free_cash_weight_bps"] / BPS
    add(free_change + floor * costs, lo=floor - free0)
    add(turnover, hi=payload["turnover_cap_bps"] / BPS)
    add(costs, hi=1.0 - 1.0 / nav)

    objective = np.zeros(dim)
    if tracking:
        penalty = payload["tracking_cost_penalty_bps"] / BPS
        objective += penalty * costs
        for i, name in enumerate(model["names"] + ["__CASH__"]):
            target = (
                payload["target_cash_weight_bps"] if i == n else payload["target_asset_weight_bps"][name]
            ) / BPS
            constant = (total_cash0 if i == n else open_value[i]) - target
            coefficient = (total_cash_change if i == n else delta[i]) + target * costs
            for sign in (1.0, -1.0):
                v = sign * coefficient.copy()
                v[4 * n + i] -= 1.0
                add(v, hi=-sign * constant)
            objective[4 * n + i] = 1.0
    else:
        objective[-1] = -1.0
        for s in payload["scenarios"]:
            returns = np.array([s["asset_return_bps"][name] / BPS for name in model["names"]])
            cr = s["free_cash_return_bps"] / BPS
            constant = 1.0 + float(open_value @ returns) + free0 * cr
            coefficient = -costs + returns @ delta + cr * free_change
            v = -coefficient
            v[-1] += 1.0
            add(v, hi=constant)
    lb = np.zeros(dim)
    ub = np.full(dim, np.inf)
    ub[:n] = model["max_buys"]
    ub[n : 2 * n] = model["max_sells"]
    ub[2 * n : 3 * n] = np.asarray(model["max_buys"]) > 0
    ub[3 * n : 4 * n] = np.asarray(model["max_sells"]) > 0
    # Scenario returns and costed NAV are bounded; target auxiliaries >=0.
    if not tracking:
        ub[-1] = 11.0
    integrality = np.zeros(dim, dtype=int)
    integrality[: 4 * n] = 1
    result = milp(
        objective,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(np.asarray(rows), np.asarray(lower), np.asarray(upper)),
        options={"mip_rel_gap": 0.0, "time_limit": 30.0},
    )
    if not result.success or result.status != 0 or result.x is None or not np.isfinite(result.x).all():
        raise ValueError(f"no optimal bounded lot allocation: {result.message}")
    # HiGHS returns numerically integral variables. Snap only those
    # within tolerance, then independently check the *exact* ledger.
    ints = np.rint(result.x[: 4 * n])
    if float(np.abs(result.x[: 4 * n] - ints).max()) > _INTEGER_TOLERANCE:
        raise ArithmeticError("solver did not return integral lots and activations")
    buys = tuple(int(v) for v in ints[:n])
    sells = tuple(int(v) for v in ints[n : 2 * n])
    if any(
        ints[2 * n + i] != int(b > 0) or ints[3 * n + i] != int(s > 0)
        for i, (b, s) in enumerate(zip(buys, sells, strict=True))
    ):
        raise ArithmeticError("solver activation differs from executed lots")
    ledger = _ledger(payload, model, buys, sells)
    if not ledger["feasible"]:
        raise ArithmeticError("solver candidate failed exact ledger: " + "; ".join(ledger["violations"]))
    exact = (
        ledger["tracking_cost_objective_minor_x10000"]
        if tracking
        else -ledger["worst_terminal_nav_minor_x10000"]
    ) / (BPS * nav)
    if not np.isfinite(result.fun) or abs(exact - float(result.fun)) > _OBJECTIVE_TOLERANCE:
        raise ArithmeticError("exact modeled objective disagrees with the MILP")
    dual = getattr(result, "mip_dual_bound", None)
    gap = getattr(result, "mip_gap", None)
    # HiGHS can presolve all integer variables away; then an
    # optimal status and primal check exist but there may be no MIP bound.
    if dual is not None and (
        not np.isfinite(dual)
        or float(dual) > exact + _OBJECTIVE_TOLERANCE
        or exact - float(dual) > _OBJECTIVE_TOLERANCE
    ):
        raise ArithmeticError("MILP dual bound does not reconcile with exact objective")
    if gap is not None and (not np.isfinite(gap) or gap > _OBJECTIVE_TOLERANCE):
        raise ArithmeticError("MILP relative gap exceeds numerical reporting tolerance")
    return ledger, {
        "status": "optimal_numerically_checked",
        "normalized_objective": exact,
        "normalized_solver_objective": float(result.fun),
        "normalized_dual_bound": None if dual is None else float(dual),
        "mip_relative_gap": None if gap is None else float(gap),
        "integer_tolerance": _INTEGER_TOLERANCE,
        "objective_tolerance": _OBJECTIVE_TOLERANCE,
    }


def optimize_lot_rebalance(payload: dict) -> dict:
    """Solve one bounded hypothetical rebalance; no orders or real fill claims."""
    model = _admit(payload)
    ledger, certificate = _solve(payload, model)
    zero = tuple(0 for _ in model["assets"])
    hold = _ledger(payload, model, zero, zero)
    if payload["objective"] == "robust_wealth":
        advantage = (
            ledger["worst_terminal_nav_minor_x10000"] - hold["worst_terminal_nav_minor_x10000"]
            if hold["feasible"]
            else None
        )
        if advantage is not None and advantage < 0:
            raise ArithmeticError("optimal modeled wealth worse than independently feasible no-trade witness")
        improvement = advantage
    else:
        improvement = (
            hold["tracking_cost_objective_minor_x10000"] - ledger["tracking_cost_objective_minor_x10000"]
            if hold["feasible"]
            else None
        )
        if improvement is not None and improvement < 0:
            raise ArithmeticError(
                "optimal modeled tracking worse than independently feasible no-trade witness"
            )
    state = {
        "units": {r["symbol"]: r["closing_units"] for r in ledger["assets"]},
        "free_cash_minor": ledger["closing_free_cash_minor"],
        "unsettled_minor": ledger["closing_unsettled_minor"],
    }
    body = {
        "schema": "quantai-lot-rebalance-report-v1",
        "scope": "hypothetical full integer-lot fills at stipulated marks; no broker, actual positions, trades or forecast validation",
        "input_sha256": sha(payload),
        "decision_at": payload["decision_at"],
        "currency": payload["currency"],
        "minor_digits": payload["minor_digits"],
        "data_scope": payload["data_scope"],
        "objective": payload["objective"],
        "reuse_sale_proceeds": payload["reuse_sale_proceeds"],
        "solver": certificate,
        "ledger": ledger,
        "no_trade": hold,
        "no_trade_comparator_improvement_minor_x10000": improvement,
        "comparison_status": "same_objective_feasible_no_trade"
        if hold["feasible"]
        else "no_trade_infeasible_no_benefit_claim",
        "closing_state": state,
        "closing_state_sha256": sha(state),
    }
    return body | {"receipt_sha256": sha(body)}


def compare_lot_friction(payload: dict) -> dict:
    """Separate exact costs on fixed quantities from reoptimized zero-cost path.

    The fixed-fill cost removal may violate a post-cost target box. The
    reoptimized zero-cost case has the same original holdings/constraints
    but may choose different trades or be infeasible; its wealth difference
    is not a pure cost or an inferred market impact estimate.
    """
    import copy

    costed = optimize_lot_rebalance(payload)
    free_case = copy.deepcopy(payload)
    for a in free_case["assets"]:
        a["fee_minor_per_lot"] = 0
        a["spread_minor_per_lot"] = 0
    model = _admit(free_case)
    buys = tuple(r["buy_lots"] for r in costed["ledger"]["assets"])
    sells = tuple(r["sell_lots"] for r in costed["ledger"]["assets"])
    fixed = _ledger(free_case, model, buys, sells)
    removed = fixed["postcost_nav_minor"] - costed["ledger"]["postcost_nav_minor"]
    if removed != costed["ledger"]["total_cost_minor"]:
        raise ArithmeticError("fixed-quantity zero-cost principal bridge fails exact cost reconciliation")
    try:
        reoptimized = optimize_lot_rebalance(free_case)
    except ValueError as exc:
        alternative = {"status": "withheld_zero_cost_reoptimization", "reason": str(exc), "report": None}
    else:
        alternative = {
            "status": "modeled_zero_cost_reoptimization",
            "report": reoptimized,
            "worst_modeled_terminal_nav_gap_minor_x10000": reoptimized["ledger"][
                "worst_terminal_nav_minor_x10000"
            ]
            - costed["ledger"]["worst_terminal_nav_minor_x10000"],
        }
    body = {
        "schema": "quantai-lot-friction-comparison-v1",
        "scope": "fixed-quantity cost bridge plus separately optimized hypothetical zero-cost alternative",
        "costed": costed,
        "same_quantity_zero_cost_ledger": fixed,
        "exact_postfill_nav_cost_removed_minor": removed,
        "zero_cost_reoptimization": alternative,
    }
    return body | {"receipt_sha256": sha(body)}


def _replay_transition(payload, model, settled, previous, *, withdrawn=0):
    """Exact common opening-state bridge; a stipulated withdrawal uses prior free cash only."""
    settled = _integer(settled, "explicit prior receivable settlement")
    withdrawn = _integer(withdrawn, "explicit hypothetical free cash withdrawal")
    if previous is None:
        if settled:
            raise ValueError("first replay step cannot settle an unobserved previous claim")
        if withdrawn:
            raise ValueError("first replay step cannot withdraw from unobserved previous free cash")
        return None
    state = previous["closing_state"]
    if clock(payload["decision_at"]) <= clock(previous["decision_at"]):
        raise ValueError("replay decisions must be strictly increasing")
    if payload["currency"] != previous["currency"] or payload["minor_digits"] != previous["minor_digits"]:
        raise ValueError("replay common monetary unit cannot change")
    if payload["opening_state_receipt_sha256"] != previous["closing_state_sha256"]:
        raise ValueError("next opening claim must identify the previous simulated closing state")
    if settled > state["unsettled_minor"]:
        raise ValueError("cannot settle more than prior outstanding claim")
    # Without a separately observed ordering, do not allow a withdrawal to
    # rely on the stipulated intervening settlement or new sale proceeds.
    if withdrawn > state["free_cash_minor"]:
        raise ValueError("withdrawal exceeds prior free cash; cannot assume settlement ordering")
    if (
        {a["symbol"]: a["opening_units"] for a in model["assets"]} != state["units"]
        or payload["opening_free_cash_minor"] != state["free_cash_minor"] + settled - withdrawn
        or payload["opening_unsettled_minor"] != state["unsettled_minor"] - settled
    ):
        raise ValueError(
            "opening holdings/cash do not reconcile to prior simulated ledger and explicit settlement"
            + ("/withdrawal" if withdrawn else "")
        )
    prior_marks = {r["symbol"]: r["mark_minor_per_unit"] for r in previous["ledger"]["assets"]}
    mark_pnl = sum(
        a["opening_units"] * (a["mark_minor_per_unit"] - prior_marks[a["symbol"]]) for a in model["assets"]
    )
    if model["nav"] != previous["ledger"]["postcost_nav_minor"] + mark_pnl - withdrawn:
        raise ArithmeticError(
            "mark drift/settlement"
            + ("/withdrawal" if withdrawn else "")
            + " bridge fails exact prior NAV reconciliation"
        )
    return mark_pnl


def replay_lot_rebalances(entries: list) -> dict:
    """Chain exact modeled closing holdings to next opening marks/cash.

    Explicit partial settlement reclassifies claims into free cash. No
    external flows, interest, corporate actions or actual settlement are
    inferred. Between decisions NAV changes only through stipulated marks.
    """
    array(entries, 40, minimum=1)
    records = []
    previous = None
    for i, entry in enumerate(entries):
        fields(entry, {"case", "settled_previous_minor"})
        payload = entry["case"]
        settled = _integer(entry["settled_previous_minor"], "explicit prior receivable settlement")
        model = _admit(payload)
        mark_pnl = _replay_transition(payload, model, settled, previous)
        report = optimize_lot_rebalance(payload)
        records.append(
            {
                "step": i,
                "settled_previous_minor": settled,
                "intervening_model_mark_pnl_minor": mark_pnl,
                "report": report,
            }
        )
        previous = report
    body = {
        "schema": "quantai-lot-rebalance-replay-v1",
        "scope": "hypothetical mark drift and exact simulated cash ledger; no external flows or actual settlement",
        "records": records,
    }
    return body | {"receipt_sha256": sha(body)}
