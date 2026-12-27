"""Hypothetical equipment-project lifecycle economics.

Fictional reward units, not actual Bitcoin forecasts or mining operations.
No optimization, deployment, account, pool, wallet, acquisition or transaction.
"""

from __future__ import annotations

import math
from datetime import timedelta

from quantai.multicurrency.model import symbol
from quantai.research.derivative_economics import day, fields, integer, number, sequence


def subsidy_average(start, end, schedule):
    """Block-count-weighted hypothetical subsidy, not intra-day timing."""
    if not schedule[0][0] <= start < end:
        raise ValueError("explicit positive block interval within subsidy schedule required")
    weights = []
    for i, (height, subsidy) in enumerate(schedule):
        next_height = schedule[i + 1][0] if i + 1 < len(schedule) else end
        count = max(0, min(end, next_height) - max(start, height))
        if count:
            weights.append(
                {"schedule_height": height, "block_count": count, "stipulated_subsidy_units": subsidy}
            )
    if sum(x["block_count"] for x in weights) != end - start:
        raise ArithmeticError("subsidy block-count accounting failed")
    avg = math.fsum(x["block_count"] * x["stipulated_subsidy_units"] for x in weights) / (end - start)
    return avg, weights


def lifecycle_inputs(payload):
    names = {
        "schema",
        "data_scope",
        "opening_equity_cash_usd",
        "annual_effective_discount_rate",
        "pool_fee_fraction",
        "reward_cash_conversion_haircut_fraction",
        "expected_reward_blocks_per_capacity_day",
        "subsidy_schedule",
        "equipment_schedule",
        "operating_days",
        "billing_cycles",
        "debt",
        "terminal_equipment_sale_proceeds_usd",
        "market_paths",
    }
    fields(payload, names, "lifecycle scenario")
    if (
        payload["schema"] != "quantai-mining-lifecycle-scenario-v1"
        or payload["data_scope"] != "stipulated_equipment_project"
    ):
        raise ValueError("stipulated equipment lifecycle scenario v1 required")
    opening = number(payload["opening_equity_cash_usd"], "opening cash reserve", 0, 1e12)
    discount = number(payload["annual_effective_discount_rate"], "discount rate", 0, 1)
    pool = number(payload["pool_fee_fraction"], "pool-style fee fraction", 0, 1)
    haircut = number(
        payload["reward_cash_conversion_haircut_fraction"], "stipulated cash conversion haircut", 0, 1
    )
    rate = number(
        payload["expected_reward_blocks_per_capacity_day"],
        "stipulated expected blocks per capacity day",
        0,
        1e3,
    )
    subsidy = []
    for s in sequence(payload["subsidy_schedule"], "stipulated block subsidy schedule", 1, 50):
        fields(s, {"effective_height", "subsidy_units_per_block"}, "block subsidy")
        height = integer(s["effective_height"], "fictional block height", 0, 10**12)
        value = number(s["subsidy_units_per_block"], "subsidy reward units", 0, 1e6)
        if subsidy and height <= subsidy[-1][0]:
            raise ValueError("ordered distinct subsidy block heights required")
        subsidy.append((height, value))
    operations = sequence(payload["operating_days"], "consecutive operating days", 2, 366)
    dates = []
    for i, o in enumerate(operations):
        fields(
            o,
            {
                "date",
                "available_fraction",
                "curtailment_of_available_fraction",
                "cooling_load_fraction",
                "tariff_usd_kwh",
                "declared_billing_peak_kw",
                "fixed_cost_usd",
                "maintenance_cost_usd",
                "other_cost_usd",
                "stipulated_curtailment_credit_usd",
            },
            "operating day",
        )
        d = day(o["date"])
        if i and d != dates[-1] + timedelta(days=1):
            raise ValueError("complete contiguous modeled calendar required")
        dates.append(d)
        for k in ("available_fraction", "curtailment_of_available_fraction"):
            number(o[k], k, 0, 1)
        number(o["cooling_load_fraction"], "cooling/auxiliary active kW fraction", 0, 4)
        number(o["tariff_usd_kwh"], "energy tariff", 0, 10)
        number(o["declared_billing_peak_kw"], "stipulated billing peak", 0, 1e9)
        for k in (
            "fixed_cost_usd",
            "maintenance_cost_usd",
            "other_cost_usd",
            "stipulated_curtailment_credit_usd",
        ):
            number(o[k], k, 0, 1e12)
        if (
            o["stipulated_curtailment_credit_usd"]
            and not o["available_fraction"] * o["curtailment_of_available_fraction"]
        ):
            raise ValueError("no modeled curtailed availability for stipulated credit")
    equipment = {}
    previous = None
    for e in sequence(payload["equipment_schedule"], "dated equipment lifecycle", 1, 30):
        fields(
            e,
            {
                "date",
                "id",
                "productive_capacity_units",
                "rated_active_kw",
                "standby_kw",
                "capex_usd",
                "book_residual_usd",
                "useful_life_days",
                "retired_equipment_sale_usd",
            },
            "equipment",
        )
        d = day(e["date"])
        id_ = symbol(e["id"])
        if (
            d not in dates
            or (previous is not None and d <= previous)
            or id_ in {x["id"] for x in equipment.values()}
        ):
            raise ValueError("ordered unique date and equipment identity required")
        if previous is None and (d != dates[0] or e["retired_equipment_sale_usd"] != 0):
            raise ValueError("inception equipment first day; no prior retirement")
        previous = d
        number(e["productive_capacity_units"], "fictional productive capacity units", 0.000001, 1e9)
        active = number(e["rated_active_kw"], "active kW", 0.000001, 1e9)
        number(e["standby_kw"], "idle kW", 0, active)
        capex = number(e["capex_usd"], "capitalized hypothetical cost", 0.01, 1e12)
        number(e["book_residual_usd"], "noncash book residual", 0, capex)
        integer(e["useful_life_days"], "book useful life days", 1, 100000)
        number(e["retired_equipment_sale_usd"], "stipulated retired equipment proceeds", 0, 1e12)
        equipment[d] = e
    cycles = {}
    last = None
    for c in sequence(payload["billing_cycles"], "complete modeled billing cycles", 1, 366):
        fields(c, {"cycle_start", "cycle_end", "demand_usd_per_kw", "fixed_billing_usd"}, "billing cycle")
        a, b = day(c["cycle_start"]), day(c["cycle_end"])
        if (
            a not in dates
            or b not in dates
            or a > b
            or a != (dates[0] if last is None else last + timedelta(days=1))
        ):
            raise ValueError("billing windows must partition complete horizon; no extrapolated peak charge")
        last = b
        number(c["demand_usd_per_kw"], "stipulated demand charge rate", 0, 1e6)
        number(c["fixed_billing_usd"], "stipulated fixed billing charge", 0, 1e12)
        cycles[b] = c
    if last != dates[-1]:
        raise ValueError("final billing cycle must end on horizon")
    debt = payload["debt"]
    fields(
        debt, {"initial_draw_usd", "annual_simple_interest_rate", "principal_repayments"}, "stipulated debt"
    )
    draw = number(debt["initial_draw_usd"], "inception debt draw", 0, 1e12)
    apr = number(debt["annual_simple_interest_rate"], "debt interest rate", 0, 1)
    repayments = {}
    for p in sequence(debt["principal_repayments"], "dated principal repayments", 0, len(dates)):
        fields(p, {"date", "principal_usd"}, "debt repayment")
        d = day(p["date"])
        if d not in dates or d in repayments:
            raise ValueError("distinct in-horizon debt repayment dates required")
        repayments[d] = number(p["principal_usd"], "stipulated principal repayment", 0, draw)
    if math.fsum(repayments.values()) > draw + 1e-10 * max(1, draw):
        raise ValueError("principal repayment exceeds initial debt")
    terminal = payload["terminal_equipment_sale_proceeds_usd"]
    if terminal is not None:
        terminal = number(terminal, "stipulated terminal equipment sale", 0, 1e12)
    return (
        dates,
        operations,
        equipment,
        cycles,
        opening,
        discount,
        pool,
        haircut,
        rate,
        subsidy,
        draw,
        apr,
        repayments,
        terminal,
    )


def run_path(path, parsed):
    (
        dates,
        operations,
        equipment,
        cycles,
        opening,
        discount,
        pool,
        haircut,
        rate,
        subsidy,
        draw,
        apr,
        repayments,
        terminal,
    ) = parsed
    fields(path, {"id", "days"}, "stipulated market/reward path")
    id_ = symbol(path["id"])
    market = sequence(path["days"], "complete market scenario", len(dates), len(dates))
    previous_height = None
    cash = opening
    debt = draw
    book = 0.0
    current = None
    pending = {}
    equity_npv = project_npv = 0.0
    total_accrued_reward = total_cash_reward = 0.0
    age = 0
    first_shortfall = None
    first_stage = None
    min_cash = opening
    peak = 0.0
    records = []
    cycle_net = cycle_debt = 0.0
    cycle_summary = []
    for i, (d, o, m) in enumerate(zip(dates, operations, market, strict=True)):
        fields(
            m,
            {
                "date",
                "height_start",
                "height_end_exclusive",
                "difficulty_multiplier",
                "reward_unit_price_usd",
                "fee_units_per_block",
                "stipulated_payout_multiplier",
                "payout_delay_days",
            },
            "market/reward day",
        )
        if day(m["date"]) != d:
            raise ValueError("reward and operating day axes differ")
        h0 = integer(m["height_start"], "fictional block open", 0, 10**12)
        h1 = integer(m["height_end_exclusive"], "fictional block end", h0 + 1, 10**12)
        if previous_height is not None and h0 != previous_height:
            raise ValueError("contiguous stipulated block interval required")
        previous_height = h1
        avg, blocks = subsidy_average(h0, h1, subsidy)
        difficulty = number(m["difficulty_multiplier"], "stipulated difficulty ratio", 0.001, 1e3)
        price = number(m["reward_unit_price_usd"], "stipulated cash conversion per reward unit", 0, 1e9)
        fee_units = number(m["fee_units_per_block"], "stipulated independent fees per block", 0, 1e6)
        payout_factor = number(
            m["stipulated_payout_multiplier"], "stipulated payout variance multiplier", 0, 10
        )
        delay = integer(m["payout_delay_days"], "stipulated payout lag days", 0, 366)
        capex = sale = book_disposed = 0.0
        retired = None
        if d in equipment:
            new = equipment[d]
            capex = new["capex_usd"]
            sale = new["retired_equipment_sale_usd"]
            if current is not None:
                retired = current["id"]
                book_disposed = book
            current = new
            book = capex
            age = 0
        active_hours = 24 * o["available_fraction"] * (1 - o["curtailment_of_available_fraction"])
        curtailed_hours = 24 * o["available_fraction"] * o["curtailment_of_available_fraction"]
        idle_hours = 24 - active_hours
        active_kwh = current["rated_active_kw"] * active_hours
        cooling_kwh = active_kwh * o["cooling_load_fraction"]
        idle_kwh = current["standby_kw"] * idle_hours
        energy = active_kwh + cooling_kwh + idle_kwh
        if o["declared_billing_peak_kw"] + 1e-10 * max(1, energy) < energy / 24:
            raise ValueError("declared metered peak cannot be below modeled mean facility kW")
        peak = max(peak, o["declared_billing_peak_kw"])
        energy_cost = energy * o["tariff_usd_kwh"]
        operating = energy_cost + o["fixed_cost_usd"] + o["maintenance_cost_usd"] + o["other_cost_usd"]
        # Conditional abstract productivity, no fit of Bitcoin hash/difficulty.
        # Height-weighted subsidy is a count-based scenario average and does
        # not infer exact within-day timing or block finding probabilities.
        expected_blocks = current["productive_capacity_units"] * active_hours / 24 * rate / difficulty
        subsidy_units = expected_blocks * avg
        transaction_fee_reward_units = expected_blocks * fee_units
        expected_after_fee = (subsidy_units + transaction_fee_reward_units) * (1 - pool)
        payout_units = expected_after_fee * payout_factor
        due = d + timedelta(days=delay)
        pending[due] = pending.get(due, 0.0) + payout_units
        paid_units = pending.pop(d, 0.0)
        reward_cash = paid_units * price * (1 - haircut)
        total_accrued_reward += payout_units
        total_cash_reward += reward_cash
        # Open expenses precede close payouts. Sale is stipulated received at
        # opening and initial loan draw is financing, not project revenue.
        project_open = sale - capex - operating
        finance_draw = draw if i == 0 else 0.0
        cash_open = cash + project_open + finance_draw
        min_cash = min(min_cash, cash_open)
        if cash_open < 0 and first_shortfall is None:
            first_shortfall = d.isoformat()
            first_stage = "after_open_costs"
        bill = 0.0
        if d in cycles:
            c = cycles[d]
            bill = peak * c["demand_usd_per_kw"] + c["fixed_billing_usd"]
        # Noncash straight-line book depreciation; do not infer tax or
        # market value. Retired balance and disposal gain are distinct.
        dep = min(
            max(0.0, book - current["book_residual_usd"]),
            (current["capex_usd"] - current["book_residual_usd"]) / current["useful_life_days"],
        )
        book -= dep
        age += 1
        terminal_sale = 0.0
        terminal_book_disposed = 0.0
        if i == len(dates) - 1 and terminal is not None:
            terminal_sale = terminal
            terminal_book_disposed = book
            book = 0.0
        interest = debt * apr / 365
        repayment = repayments.get(d, 0.0)
        if repayment > debt + 1e-9 * max(1, debt):
            raise ValueError("dated repayment exceeds outstanding modeled principal")
        debt -= repayment
        if abs(debt) <= 1e-9 * max(1, draw):
            debt = 0.0
        project_close = reward_cash + o["stipulated_curtailment_credit_usd"] - bill + terminal_sale
        cash = cash_open + project_close - interest - repayment
        min_cash = min(min_cash, cash)
        if cash < 0 and first_shortfall is None:
            first_shortfall = d.isoformat()
            first_stage = "after_close_and_debt_service"
        project_npv += project_open / (1 + discount) ** (i / 365) + project_close / (1 + discount) ** (
            (i + 1) / 365
        )
        equity_npv += (project_open + finance_draw) / (1 + discount) ** (i / 365) + (
            project_close - interest - repayment
        ) / (1 + discount) ** ((i + 1) / 365)
        net_operations = reward_cash + o["stipulated_curtailment_credit_usd"] - operating - bill
        cycle_net += net_operations
        cycle_debt += interest + repayment
        if d in cycles:
            cycle_summary.append(
                {
                    "cycle_start": c["cycle_start"],
                    "cycle_end": c["cycle_end"],
                    "max_declared_peak_kw": peak,
                    "demand_and_fixed_billing_cash_usd": bill,
                    "net_operating_cash_pre_debt_usd": cycle_net,
                    "debt_service_cash_usd": cycle_debt,
                    "conditional_cash_debt_service_coverage_ratio": cycle_net / cycle_debt
                    if cycle_debt > 0
                    else None,
                }
            )
            peak = cycle_net = cycle_debt = 0.0
        records.append(
            {
                "date": d.isoformat(),
                "model_equipment": current["id"],
                "model_equipment_age_days": age,
                "retired_equipment": retired,
                "capex_usd": capex,
                "retired_sale_usd": sale,
                "retired_book_disposed_usd": book_disposed,
                "retired_sale_minus_book_usd": sale - book_disposed,
                "noncash_book_depreciation_usd": dep,
                "ending_book_basis_usd": book,
                "terminal_sale_usd": terminal_sale,
                "terminal_book_disposed_usd": terminal_book_disposed,
                "terminal_sale_minus_book_usd": terminal_sale - terminal_book_disposed,
                "active_hours": active_hours,
                "curtailed_hours": curtailed_hours,
                "idle_hours": idle_hours,
                "active_energy_kwh": active_kwh,
                "cooling_energy_kwh": cooling_kwh,
                "idle_energy_kwh": idle_kwh,
                "energy_total_kwh": energy,
                "energy_cost_usd": energy_cost,
                "operating_cash_cost_usd": operating,
                "declared_billing_peak_kw": o["declared_billing_peak_kw"],
                "demand_and_fixed_billing_cash_usd": bill,
                "stipulated_curtailment_credit_usd": o["stipulated_curtailment_credit_usd"],
                "block_interval_subsidy": blocks,
                "count_weighted_average_subsidy_units_per_block": avg,
                "difficulty_multiplier": difficulty,
                "expected_reward_blocks": expected_blocks,
                "expected_subsidy_reward_units": subsidy_units,
                "expected_transaction_fee_reward_units": transaction_fee_reward_units,
                "expected_reward_after_pool_fee_units": expected_after_fee,
                "stipulated_payout_multiplier": payout_factor,
                "accrued_stipulated_payout_units": payout_units,
                "payout_due_date": due.isoformat(),
                "settled_reward_units": paid_units,
                "reward_unit_price_usd": price,
                "settled_reward_cash_usd": reward_cash,
                "ending_pending_reward_units": math.fsum(pending.values()),
                "project_open_cashflow_usd": project_open,
                "project_close_cashflow_usd": project_close,
                "initial_debt_draw_usd": finance_draw,
                "interest_cash_usd": interest,
                "principal_cash_repayment_usd": repayment,
                "ending_debt_principal_usd": debt,
                "open_cash_after_costs_usd": cash_open,
                "closing_cash_usd": cash,
            }
        )
    spent = math.fsum(
        r["project_open_cashflow_usd"]
        + r["project_close_cashflow_usd"]
        + r["initial_debt_draw_usd"]
        - r["interest_cash_usd"]
        - r["principal_cash_repayment_usd"]
        for r in records
    )
    resid = cash - opening - spent
    unsettled = math.fsum(pending.values())
    unit_resid = total_accrued_reward - unsettled - math.fsum(r["settled_reward_units"] for r in records)
    booked = math.fsum(
        r["capex_usd"]
        - r["noncash_book_depreciation_usd"]
        - r["retired_book_disposed_usd"]
        - r["terminal_book_disposed_usd"]
        for r in records
    )
    depreciation_residual = book - booked
    for v, scale, label in (
        (resid, max(1, abs(cash), abs(opening), abs(spent)), "cash"),
        (unit_resid, max(1, total_accrued_reward), "reward units"),
        (depreciation_residual, max(1, abs(book), abs(booked), sum(r["capex_usd"] for r in records)), "book"),
    ):
        if abs(v) > 1e-8 * scale:
            raise ArithmeticError(f"{label} reconciliation failed")
    if not all(
        math.isfinite(x)
        for x in (cash, project_npv, equity_npv, total_cash_reward, unsettled, book, min_cash)
    ):
        raise ArithmeticError("nonfinite model economics")
    complete = not any(v > 0 for v in pending.values()) and terminal is not None
    return {
        "id": id_,
        "daily_records": records,
        "billing_cycle_summary": cycle_summary,
        "opening_equity_cash_reserve_usd": opening,
        "project_settled_cashflow_npv_through_horizon_usd": project_npv,
        "financed_settled_cashflow_npv_through_horizon_usd": equity_npv,
        "complete_project_liquidation_npv_usd": project_npv if complete else None,
        "complete_financed_liquidation_npv_usd": equity_npv if complete and debt == 0 else None,
        "ending_pending_reward_units": unsettled,
        "pending_payout_dates": [
            {"date": d.isoformat(), "units": v} for d, v in sorted(pending.items()) if v
        ],
        "ending_book_basis_usd": book,
        "ending_debt_principal_usd": debt,
        "ending_equity_cash_usd": cash,
        "minimum_cash_usd": min_cash,
        "first_liquidity_shortfall_date": first_shortfall,
        "first_liquidity_shortfall_stage": first_stage,
        "conditional_additional_opening_reserve_to_avoid_path_shortfall_usd": max(0, -min_cash),
        "total_settled_reward_cash_usd": total_cash_reward,
        "cash_reconciliation_residual_usd": resid,
        "reward_units_reconciliation_residual": unit_resid,
        "book_basis_reconciliation_residual_usd": depreciation_residual,
        "scope": "full stipulated path accounting even after liquidity breach; no actual obligations, funding recommendation, probability or future-known policy",
    }


def lifecycle_report(payload):
    parsed = lifecycle_inputs(payload)
    paths = []
    ids = set()
    for path in sequence(payload["market_paths"], "explicit paired reward scenarios", 1, 12):
        result = run_path(path, parsed)
        if result["id"] in ids:
            raise ValueError("duplicate scenario identity")
        ids.add(result["id"])
        paths.append(result)
    first = paths[0]
    contrasts = [
        {
            "base": first["id"],
            "variant": p["id"],
            "settled_project_npv_difference_usd": p["project_settled_cashflow_npv_through_horizon_usd"]
            - first["project_settled_cashflow_npv_through_horizon_usd"],
            "ending_cash_difference_usd": p["ending_equity_cash_usd"] - first["ending_equity_cash_usd"],
            "unsettled_reward_unit_difference": p["ending_pending_reward_units"]
            - first["ending_pending_reward_units"],
        }
        for p in paths[1:]
    ]
    return {
        "schema": "quantai-mining-lifecycle-report-v1",
        "paths": paths,
        "paired_contrasts_no_probabilities": contrasts,
        "scope": "fictional lifecycle/cashflow research; H4 historical difficulty forecast unsupported; no price/difficulty fit, actual mining, wallet, trade or investment advice",
    }
