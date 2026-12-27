"""Fictional fixed-opening signed-book financing scenarios, not execution.

This is the equity-NAV/financing bridge absent from the individual generated
borrow and cash-loan evidence reviews. Reuse the native strict exact-money
JSON, currency, clock and rational conventions. No loan, collateral transfer,
settlement, liquidation, order, or buying power is generated.
"""

from __future__ import annotations

import hashlib
from fractions import Fraction

from quantai.multicurrency.model import (
    age,
    array,
    bounded_int,
    clock,
    code,
    fields,
    rational,
    sha,
    strict_json,
    symbol,
)

SCHEMA = "quantai-private-financing-exposure-v1"
BPS = 10_000
CASH = (
    "free_minor",
    "reserved_minor",
    "restricted_short_proceeds_minor",
    "posted_collateral_minor",
)
ASSETS = (*CASH, "receivable_minor")
LIABILITIES = ("payable_minor", "debt_principal_minor", "accrued_costs_payable_minor")
RATE_FIELDS = (*ASSETS, "payable_minor", "debt_principal_minor")
CLOCK_FIELDS = {"source_at", "observed_at"}
CONSTRAINTS = (
    "positive_equity",
    "gross_risky_cap",
    "net_risky_range",
    "debt_to_equity_cap",
    "collateral",
    "free_cash_floor",
    "borrow_coverage",
    "no_recalled_borrow",
)
WITHIN = "within_stipulated_limit"
BREACH = "stipulated_limit_breached"


def _clock_status(row, at, max_age):
    source, observed, decision = (clock(v) for v in (row["source_at"], row["observed_at"], at))
    if source > observed:
        raise ValueError("source clock cannot follow observation")
    if observed > decision:
        return "not_yet_observed"
    return "fresh" if age(at, row["source_at"]) <= max_age else "stale_reference_only"


def _validate(data):
    fields(
        data,
        {
            "schema",
            "classification",
            "base_currency",
            "minor_digits",
            "valuation_at",
            "max_age_seconds",
            "opening_claim",
            "balances",
            "positions",
            "scenarios",
        },
    )
    if data["schema"] != SCHEMA or data["classification"] != "fictional_fixed_opening_book":
        raise ValueError("fictional fixed opening book only")
    code(data["base_currency"])
    bounded_int(data["minor_digits"], "minor digits", 0, 4)
    clock(data["valuation_at"])
    bounded_int(data["max_age_seconds"], "maximum age seconds", 1, 86400)
    op = fields(data["opening_claim"], CLOCK_FIELDS | {"coverage"})
    if op["coverage"] not in ("complete_declared_scope", "partial"):
        raise ValueError("explicit opening ledger scope required")
    _clock_status(op, data["valuation_at"], data["max_age_seconds"])
    for k, amount in fields(data["balances"], set(ASSETS + LIABILITIES)).items():
        bounded_int(amount, k)
    names, shorts = set(), set()
    for row in array(data["positions"], 64):
        fields(row, {"instrument", "units", "mark", "borrow"})
        name = symbol(row["instrument"])
        if name in names:
            raise ValueError("duplicate fixed position")
        names.add(name)
        units = bounded_int(row["units"], "signed native units", -(10**6), 10**6)
        if units == 0:
            raise ValueError("zero unit positions must be omitted")
        if row["mark"] is not None:
            m = fields(row["mark"], CLOCK_FIELDS | {"minor_per_unit", "basis"})
            if m["basis"] != ("long_asset_reference" if units > 0 else "short_cover_reference"):
                raise ValueError("explicit corresponding long or short mark basis required")
            bounded_int(m["minor_per_unit"], "positive valuation mark", 1)
            _clock_status(m, data["valuation_at"], data["max_age_seconds"])
        if units > 0:
            if row["borrow"] is not None:
                raise ValueError("loan claim allowed only for an explicit short")
            continue
        shorts.add(name)
        if row["borrow"] is not None:
            b = fields(row["borrow"], CLOCK_FIELDS | {"outstanding_units", "recalled_units"})
            n = bounded_int(b["outstanding_units"], "outstanding stock loan units", 0, 10**6)
            bounded_int(b["recalled_units"], "recalled loan units", 0, n)
            _clock_status(b, data["valuation_at"], data["max_age_seconds"])
    seen = set()
    for i, scenario in enumerate(array(data["scenarios"], 16, minimum=1)):
        s = fields(
            scenario,
            {
                "id",
                "horizon_days",
                "day_count",
                "mark_shocks_bps",
                "annual_rates_bps",
                "borrow_annual_bps",
                "posted_collateral_eligible_bps",
                "restricted_proceeds_eligible_bps",
                "short_collateral_ratio_bps",
                "gross_cap_bps",
                "net_min_bps",
                "net_max_bps",
                "debt_to_equity_cap_bps",
                "minimum_free_cash_minor",
            },
        )
        ident = symbol(s["id"])
        if ident in seen:
            raise ValueError("duplicate scenario identity")
        seen.add(ident)
        days = bounded_int(s["horizon_days"], "fixed accrual days", 0, 365)
        if s["day_count"] not in ("ACT/360", "ACT/365F"):
            raise ValueError("explicit ACT/360 or ACT/365F required")
        shocks = fields(s["mark_shocks_bps"], names)
        for v in shocks.values():
            bounded_int(v, "positive terminal mark multiplier", -9999, 100_000)
        if i == 0:
            if ident != "BASE" or days or any(shocks.values()):
                raise ValueError("first scenario must be unshocked zero-horizon BASE")
        elif ident == "BASE":
            raise ValueError("BASE must be first")
        for k, v in fields(s["annual_rates_bps"], set(RATE_FIELDS)).items():
            bounded_int(v, f"annual rate {k}", -9999 if k in ASSETS else 0, 100_000)
        for v in fields(s["borrow_annual_bps"], shorts).values():
            bounded_int(v, "annual short borrowing fee basis points", 0, 100_000)
        for k in ("posted_collateral_eligible_bps", "restricted_proceeds_eligible_bps"):
            bounded_int(s[k], k, 0, BPS)
        for k in ("short_collateral_ratio_bps", "gross_cap_bps", "debt_to_equity_cap_bps"):
            bounded_int(s[k], k, 0, 1_000_000)
        low = bounded_int(s["net_min_bps"], "net exposure minimum", -1_000_000, 1_000_000)
        bounded_int(s["net_max_bps"], "net exposure maximum", low, 1_000_000)
        bounded_int(s["minimum_free_cash_minor"], "free cash floor")
    return data


def _opening(data):
    at, max_age = data["valuation_at"], data["max_age_seconds"]
    op = data["opening_claim"]
    ledger_status = _clock_status(op, at, max_age)
    rows = []
    known = {}
    borrow_known = {}
    stale_long = stale_short = 0
    stale_long_count = stale_short_count = 0
    for p in data["positions"]:
        key, units = p["instrument"], p["units"]
        m, b = p["mark"], p["borrow"]
        mstate = "absent" if m is None else _clock_status(m, at, max_age)
        mark = abs(units) * m["minor_per_unit"] if mstate == "fresh" else None
        stale = abs(units) * m["minor_per_unit"] if mstate == "stale_reference_only" else None
        if ledger_status != "fresh":
            # A fresh quote cannot make older or not-yet-observed position
            # quantities current. Do not multiply such quantities into a
            # known-current exposure or return an unavailable future amount.
            mark = stale = None
        if mark is not None:
            known[key] = mark if units > 0 else -mark
        if stale is not None:
            if units > 0:
                stale_long += stale
                stale_long_count += 1
            else:
                stale_short += stale
                stale_short_count += 1
        bstate = (
            "not_required_for_long"
            if units > 0
            else ("absent" if b is None else _clock_status(b, at, max_age))
        )
        if bstate == "fresh":
            borrow_known[key] = b
        rows.append(
            {
                "instrument": key,
                "signed_opening_units": units if ledger_status != "not_yet_observed" else None,
                "position_quantity_clock_status": ledger_status,
                "mark_status": mstate,
                "borrow_status": bstate,
                "observed_mark_clock": {k: m[k] for k in sorted(CLOCK_FIELDS)}
                if mstate in {"fresh", "stale_reference_only"}
                else None,
                "observed_borrow_clock": {k: b[k] for k in sorted(CLOCK_FIELDS)}
                if bstate in {"fresh", "stale_reference_only"}
                else None,
                "opening_marked_minor": rational(mark),
                "obsolete_reference_minor_not_nav": rational(stale),
                "known_outstanding_borrow_units": b["outstanding_units"] if bstate == "fresh" else None,
                "known_recalled_borrow_units": b["recalled_units"] if bstate == "fresh" else None,
            }
        )
    complete = (
        op["coverage"] == "complete_declared_scope"
        and ledger_status == "fresh"
        and len(known) == len(rows)
        and len(borrow_known) == sum(p["units"] < 0 for p in data["positions"])
    )
    coverage = {
        "ledger_claim_clock_status": ledger_status,
        "ledger_declared_coverage": op["coverage"] if ledger_status != "not_yet_observed" else None,
        "observed_ledger_clock": {k: op[k] for k in sorted(CLOCK_FIELDS)}
        if ledger_status != "not_yet_observed"
        else None,
        "maximum_allowed_source_age_seconds": max_age,
        "positions": rows,
        "known_long_marked_minor_not_nav": rational(sum(max(0, n) for n in known.values()))
        if ledger_status == "fresh"
        else None,
        "known_short_liability_minor_not_nav": rational(sum(max(0, -n) for n in known.values()))
        if ledger_status == "fresh"
        else None,
        "obsolete_long_reference_minor_not_nav": rational(stale_long) if stale_long_count else None,
        "obsolete_short_reference_minor_not_nav": rational(stale_short) if stale_short_count else None,
        "unknown_mark_count": sum(r["mark_status"] != "fresh" for r in rows),
        "current_quantity_and_mark_unsupported_count": len(rows) - len(known),
        "unknown_borrow_count": sum(p["units"] < 0 for p in data["positions"]) - len(borrow_known),
        "opening_balances_as_declared_not_independently_verified": (
            data["balances"] if ledger_status != "not_yet_observed" else None
        ),
    }
    return known, borrow_known, complete, coverage


def _accrual(balances, signed_marks, loans, positions, scenario):
    # Same simple actual-day convention as the B4 cash audit. This fixed
    # scenario uses separately declared pocket rates, not a market rate
    # interpolation. Terminal mark shocks occur after fixed-opening accrual.
    day_basis = 360 if scenario["day_count"] == "ACT/360" else 365
    year = Fraction(scenario["horizon_days"], day_basis * BPS)
    by_balance = {
        k: balances[k] * v * year * (1 if k in ASSETS else -1)
        for k, v in scenario["annual_rates_bps"].items()
    }
    # Charge the explicitly outstanding loan units, including unused
    # borrowed units, using the fixed opening cover reference per unit.
    short_units = {p["instrument"]: -p["units"] for p in positions if p["units"] < 0}
    borrow = {
        k: -Fraction(abs(signed_marks[k]), short_units[k]) * loans[k]["outstanding_units"] * v * year
        for k, v in scenario["borrow_annual_bps"].items()
    }
    values = list(by_balance.values()) + list(borrow.values())
    income = sum((max(0, v) for v in values), Fraction(0))
    expense = sum((max(0, -v) for v in values), Fraction(0))
    if income - expense != sum(values):
        raise ArithmeticError("accrual bridge failed")
    return (
        income,
        expense,
        {
            "horizon_days": scenario["horizon_days"],
            "day_count": scenario["day_count"],
            "fixed_opening_balance_and_loan_reference": True,
            "borrow_fee_basis": "outstanding loan units, including unused borrowed units, times opening short cover reference",
            "by_balance_minor": {k: rational(v) for k, v in by_balance.items()},
            "borrow_fee_signed_minor_by_instrument": {k: rational(v) for k, v in borrow.items()},
            "income_minor": rational(income),
            "expense_minor": rational(expense),
            "net_accrual_minor": rational(income - expense),
            "accrual_posted_or_spendable": False,
        },
    )


_NULL_FIELDS = (
    "equity_nav_minor",
    "long_market_value_minor",
    "short_marked_liability_minor",
    "gross_risky_exposure_minor",
    "net_risky_exposure_minor",
    "gross_risky_exposure_to_equity",
    "net_risky_exposure_to_equity",
    "debt_principal_to_equity",
    "eligible_collateral_minor",
    "required_collateral_minor",
    "collateral_shortfall_minor",
    "free_cash_available_minor",
    "gross_assets_minor",
    "gross_liabilities_minor",
    "accrual",
    "borrow_shortage_units_by_instrument",
    "recalled_units_by_instrument",
    "hypothetical_cash_only_call",
    "nav_bridge",
)


def _status(passed):
    return WITHIN if passed else BREACH


def _scenario(data, signed_marks, loans, complete, s):
    out = {"id": s["id"], "stipulated_assumptions": s}
    if not complete:
        return {
            **out,
            **dict.fromkeys(_NULL_FIELDS),
            "constraint_status": dict.fromkeys(CONSTRAINTS, "unknown"),
            "overall_status": "unknown_incomplete_opening",
        }
    balances = data["balances"]
    stressed = {k: Fraction(n * (BPS + s["mark_shocks_bps"][k]), BPS) for k, n in signed_marks.items()}
    long = sum((max(0, n) for n in stressed.values()), Fraction(0))
    short = sum((max(0, -n) for n in stressed.values()), Fraction(0))
    gross, net = long + short, long - short
    cash_assets = sum(balances[k] for k in ASSETS)
    obligations = sum(balances[k] for k in LIABILITIES)
    income, expense, accrual = _accrual(balances, signed_marks, loans, data["positions"], s)
    assets, liabilities = long + cash_assets + income, short + obligations + expense
    nav = assets - liabilities
    opening_nav = sum(signed_marks.values()) + cash_assets - obligations
    mark_delta = sum(stressed.values()) - sum(signed_marks.values())
    if nav != opening_nav + mark_delta + income - expense or net != sum(stressed.values()):
        raise ArithmeticError("signed NAV and mark bridge failed")
    gross_ratio = gross / nav if nav > 0 else None
    net_ratio = net / nav if nav > 0 else None
    debt_ratio = Fraction(balances["debt_principal_minor"], 1) / nav if nav > 0 else None
    eligible = Fraction(
        balances["posted_collateral_minor"] * s["posted_collateral_eligible_bps"]
        + balances["restricted_short_proceeds_minor"] * s["restricted_proceeds_eligible_bps"],
        BPS,
    )
    required = short * Fraction(s["short_collateral_ratio_bps"], BPS)
    shortfall = max(0, required - eligible)
    free = balances["free_minor"]
    # Q214 conditional cash-only coverage diagnostic. It assumes new
    # posted cash has the scenario's posted-cash eligibility fraction;
    # never adjust the holdings/cash ledger or infer actual call terms.
    eligible_fraction = Fraction(s["posted_collateral_eligible_bps"], BPS)
    if not shortfall:
        call = 0
    elif not eligible_fraction:
        call = None
    else:
        unrounded = shortfall / eligible_fraction
        call = -(-unrounded.numerator // unrounded.denominator)
        if call * eligible_fraction < shortfall or (call - 1) * eligible_fraction >= shortfall:
            raise ArithmeticError("minimum conditional cash coverage rounding failed")
    cash_call = {
        "basis": "hypothetical cash-only coverage of eligible gap at same posted-cash eligibility; not a broker call or transfer",
        "required_new_cash_minor": call,
        "free_cash_gap_minor": None if call is None else max(0, call - free),
        "free_cash_gap_preserving_stipulated_floor_minor": (
            None if call is None else max(0, call + s["minimum_free_cash_minor"] - free)
        ),
        "status": (
            "no_finite_cash_at_zero_eligibility"
            if call is None
            else "no_eligible_gap"
            if call == 0
            else "conditional_requirement_only"
        ),
        "cash_or_collateral_moved": False,
    }
    shortage = {
        p["instrument"]: max(0, -p["units"] - loans[p["instrument"]]["outstanding_units"])
        for p in data["positions"]
        if p["units"] < 0
    }
    recalls = {k: v["recalled_units"] for k, v in loans.items()}
    constraints = {
        "positive_equity": _status(nav > 0),
        "gross_risky_cap": _status(gross_ratio <= Fraction(s["gross_cap_bps"], BPS))
        if nav > 0
        else "unknown",
        "net_risky_range": _status(
            Fraction(s["net_min_bps"], BPS) <= net_ratio <= Fraction(s["net_max_bps"], BPS)
        )
        if nav > 0
        else "unknown",
        "debt_to_equity_cap": _status(debt_ratio <= Fraction(s["debt_to_equity_cap_bps"], BPS))
        if nav > 0
        else "unknown",
        "collateral": _status(shortfall == 0),
        "free_cash_floor": _status(free >= s["minimum_free_cash_minor"]),
        "borrow_coverage": _status(not any(shortage.values())),
        "no_recalled_borrow": _status(not any(recalls.values())),
    }
    return {
        **out,
        "equity_nav_minor": rational(nav),
        "long_market_value_minor": rational(long),
        "short_marked_liability_minor": rational(short),
        "gross_risky_exposure_minor": rational(gross),
        "net_risky_exposure_minor": rational(net),
        "gross_risky_exposure_to_equity": rational(gross_ratio),
        "net_risky_exposure_to_equity": rational(net_ratio),
        "debt_principal_to_equity": rational(debt_ratio),
        "eligible_collateral_minor": rational(eligible),
        "required_collateral_minor": rational(required),
        "collateral_shortfall_minor": rational(shortfall),
        "free_cash_available_minor": rational(free),
        "gross_assets_minor": rational(assets),
        "gross_liabilities_minor": rational(liabilities),
        "accrual": accrual,
        "borrow_shortage_units_by_instrument": shortage,
        "recalled_units_by_instrument": recalls,
        "hypothetical_cash_only_call": cash_call,
        "nav_bridge": {
            "opening_equity_minor": rational(opening_nav),
            "signed_mark_change_minor": rational(mark_delta),
            "net_accrual_minor": rational(income - expense),
            "exact_reconciliation": True,
        },
        "constraint_status": constraints,
        "overall_status": BREACH if BREACH in constraints.values() else WITHIN,
    }


def audit(raw: bytes):
    """Validate an explicitly fictional book; emit exact local report and receipt."""
    data = _validate(strict_json(raw))
    marks, loans, complete, coverage = _opening(data)
    body = {
        "schema": "quantai-private-financing-exposure-receipt-v1",
        "scope": "Fictional same-currency fixed positions and disjoint opening cash/debt claims; not buying power, actual lender terms, trading or margin instructions.",
        "fixture_file_sha256": hashlib.sha256(raw).hexdigest(),
        "valuation_at": data["valuation_at"],
        "base_currency": data["base_currency"],
        "minor_digits": data["minor_digits"],
        "complete_opening_evidence": complete,
        "opening_coverage": coverage,
        "scenarios": [_scenario(data, marks, loans, complete, s) for s in data["scenarios"]],
        "limitations": [
            "Declared disjoint balance scope, no independent source or lender authentication.",
            "Rates are fixed simple assumptions on opening balances and outstanding loan units at opening short cover references; terminal mark shocks are not an actual price path.",
            "Haircuts affect eligible collateral, not economic NAV. A conditional cash-only call diagnostic does not move cash or infer actual margin. No release, transfer, settlement, loan, cover or liquidation occurs.",
            "Free cash is not buying power; restricted funds, receivables and hypothetical accruals are not spendable.",
            "No cross-currency, derivative notional, counterparty netting, executable liquidity, actual account rates or enforceable financing rules inferred.",
        ],
        "actual_order_or_transfer_authorized": False,
    }
    return {**body, "receipt_sha256": sha(body)}
