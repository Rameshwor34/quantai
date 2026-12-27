"""Generated-only fixed lending book and conditional collateral/claim stress.

No actual protocol, transactions, borrowing, lending, wallet, chain, or
liquidation mechanics. A stipulated threshold breach is an unresolved path.
"""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction as F

from quantai.data.security_master import _clock, _fraction, _id, _json, _keys, _positive, _utc
from quantai.portfolio.benchmark_constituent_replay import _known, _weight

SCHEMA = "quantai-fictional-lending-economics-v1"


def q(v):
    return None if v is None else _fraction(F(v))


def records(v, bound):
    if type(v) is not list or len(v) > bound:
        raise ValueError("bounded list required")
    return v


def int_value(v, lo, hi):
    if type(v) is not int or not lo <= v <= hi:
        raise ValueError("bounded exact integer required")
    return v


def reference(row, when, cutoff):
    if row is None:
        return None
    _keys(row, "source_utc published_utc observed_utc source_ref value")
    pub, obs = _clock(row)
    if _utc(row["source_utc"]) != when or when > pub:
        raise ValueError("valuation must have exact endpoint/source chronology")
    value = _positive(row["value"], "fictional unit reference")
    return value if obs < cutoff else None


def rate(row, start, end):
    if row is None:
        return None
    _keys(row, "effective_from_utc effective_until_utc published_utc observed_utc source_ref annual_rate_bp")
    lo, hi = _utc(row["effective_from_utc"]), _utc(row["effective_until_utc"])
    _clock(row)
    v = int_value(row["annual_rate_bp"], 0, 50000)
    if hi <= lo:
        raise ValueError("invalid rate effective interval")
    return v if lo <= start < end <= hi and _known(row, start) else None


def accrual(balance, principal, annual_bp, days, convention, basis):
    base = principal if convention == "simple_on_opening_principal" else balance
    return base * F(annual_bp * days, 10000 * basis)


def assess(
    collateral_units,
    supply_units,
    debt_units,
    cash,
    marks,
    threshold,
    haircut,
    collateral_recovery=F(1),
    supply_recovery=F(1),
    debt_multiplier=F(1),
):
    if any(v is None for v in marks.values()):
        return None
    fair_c = collateral_units * marks["collateral"] * collateral_recovery
    fair_s = supply_units * marks["supply"] * supply_recovery
    debt = debt_units * marks["debt"] * debt_multiplier
    eligible = fair_c * (1 - haircut)
    required = threshold * debt
    return {
        "collateral_fair_reference": q(fair_c),
        "supply_claim_reference": q(fair_s),
        "debt_reference": q(debt),
        "free_cash_reference": q(cash),
        "conditional_equity_reference": q(fair_c + fair_s + cash - debt),
        "eligible_collateral_reference": q(eligible),
        "threshold_required_reference": q(required),
        "eligible_collateral_to_debt": q(eligible / debt) if debt else None,
        "conditional_collateral_shortfall": q(max(required - eligible, F(0))),
        "below_stipulated_threshold": eligible < required,
    }


def evaluate(raw: bytes):
    d = _json(raw)
    _keys(
        d,
        "schema classification fictional_book_id report_utc day_count accrual_convention opening periods scenarios",
    )
    if d["schema"] != SCHEMA or d["classification"] != "generated_research_only":
        raise ValueError("explicit fictional generated-only input required")
    _id(d["fictional_book_id"], "fictional book ID")
    report = _utc(d["report_utc"])
    if d["day_count"] not in ("ACT/360", "ACT/365F") or d["accrual_convention"] not in (
        "simple_on_opening_principal",
        "compound_at_declared_interval_boundaries",
    ):
        raise ValueError("explicit accrual convention required")
    basis = 360 if d["day_count"] == "ACT/360" else 365
    op = d["opening"]
    _keys(
        op,
        "effective_utc published_utc observed_utc source_ref collateral_id supply_id debt_id "
        "collateral_units supply_principal_units debt_principal_units free_reference_cash "
        "collateral_haircut threshold_ratio opening_marks",
    )
    opening = _utc(op["effective_utc"])
    _clock(op)
    ids = [_id(op[k], "fictional unit identity") for k in ("collateral_id", "supply_id", "debt_id")]
    if len(set(ids)) != 3:
        raise ValueError("distinct unpledged supply, pledged collateral and debt units required")
    c = _positive(op["collateral_units"], "pledged collateral")
    s0 = _positive(op["supply_principal_units"], "separate unpledged supply")
    b0 = _positive(op["debt_principal_units"], "debt")
    cash = _positive(op["free_reference_cash"], "separate free cash", zero=True)
    haircut = _weight(op["collateral_haircut"])
    threshold = _positive(op["threshold_ratio"], "stipulated threshold")
    if threshold < 1 or threshold > 10:
        raise ValueError("threshold must be explicitly 1 to 10")
    names = ("collateral", "supply", "debt")
    _keys(op["opening_marks"], "collateral supply debt")
    marks = {k: reference(op["opening_marks"][k], opening, report) for k in names}
    base = assess(c, s0, b0, cash, marks, threshold, haircut) if _known(op, opening) else None
    reason = (
        None
        if base is not None and not base["below_stipulated_threshold"]
        else "opening_unsupported_or_breached"
    )
    supply, debt = s0, b0
    prev_marks = marks
    prev_equity = None if base is None else F(**base["conditional_equity_reference"])
    prev = opening
    period_rows = []
    seen = set()
    for p in records(d["periods"], 32):
        _keys(p, "period_id start_utc end_utc supply_rate debt_rate closing_marks hypothetical_fee")
        pid = _id(p["period_id"], "period ID")
        start, end = _utc(p["start_utc"]), _utc(p["end_utc"])
        elapsed = (end - start).total_seconds()
        if pid in seen or start != prev or not 0 < elapsed <= 31 * 86400 or elapsed % 86400 or end >= report:
            raise ValueError("exact ordered contiguous day intervals before report required")
        days = int(elapsed // 86400)
        prev = end
        seen.add(pid)
        sr, br = rate(p["supply_rate"], start, end), rate(p["debt_rate"], start, end)
        _keys(p["closing_marks"], "collateral supply debt")
        marks = {k: reference(p["closing_marks"][k], end, report) for k in names}
        fee = p["hypothetical_fee"]
        _keys(fee, "stipulated_units unit_reference_cost published_utc observed_utc source_ref")
        pub, obs = _clock(fee)
        if pub < end:
            raise ValueError("closing-period fictional fee cannot be observed before end")
        cost = _positive(fee["stipulated_units"], "fictional fee units", zero=True) * _positive(
            fee["unit_reference_cost"], "fictional fee price"
        )
        row = {
            "period_id": pid,
            "status": "withheld_after_unresolved_prefix",
            "supply_interest_units": None,
            "debt_interest_units": None,
            "closing_supply_claim_units": None,
            "closing_debt_units": None,
            "fee_reference": None,
            "state_before_any_unmodeled_resolution": None,
            "pnl_bridge": None,
            "strict_prior_supply_annual_bp": sr,
            "strict_prior_debt_annual_bp": br,
        }
        if reason is None:
            if sr is None or br is None or obs >= report or any(x is None for x in marks.values()):
                reason = "missing_prior_rate_or_closing_evidence"
                row["status"] = reason
            elif cost > cash:
                reason = "stipulated_free_cash_insufficient"
                row["status"] = reason
            else:
                si = accrual(supply, s0, sr, days, d["accrual_convention"], basis)
                bi = accrual(debt, b0, br, days, d["accrual_convention"], basis)
                bridge = {
                    "collateral_mark_change": c * (marks["collateral"] - prev_marks["collateral"]),
                    "opening_supply_claim_mark_change": supply * (marks["supply"] - prev_marks["supply"]),
                    "opening_debt_mark_change_signed": -debt * (marks["debt"] - prev_marks["debt"]),
                    "new_supply_interest_at_closing_reference": si * marks["supply"],
                    "new_debt_interest_at_closing_reference_signed": -bi * marks["debt"],
                    "stipulated_paid_fee_signed": -cost,
                }
                supply += si
                debt += bi
                cash -= cost
                state = assess(c, supply, debt, cash, marks, threshold, haircut)
                equity = F(**state["conditional_equity_reference"])
                delta = equity - prev_equity
                if sum(bridge.values()) != delta:
                    raise ArithmeticError("exact fixed-book mark and accrual bridge failed")
                bridge["equity_change"] = delta
                prev_marks, prev_equity = marks, equity
                row.update(
                    pnl_bridge={k: q(v) for k, v in bridge.items()},
                    status="conditional_supported",
                    supply_interest_units=q(si),
                    debt_interest_units=q(bi),
                    closing_supply_claim_units=q(supply),
                    closing_debt_units=q(debt),
                    fee_reference=q(cost),
                    state_before_any_unmodeled_resolution=state,
                )
                if state["below_stipulated_threshold"]:
                    reason = "stipulated_threshold_breach_resolution_unknown"
                    row["status"] = reason
        period_rows.append(row)
    if not period_rows:
        raise ValueError("at least one fixed accrual period required")
    scenarios = []
    scenario_ids = set()
    for st in records(d["scenarios"], 16):
        _keys(
            st,
            "id collateral_mark_factor supply_mark_factor debt_mark_factor collateral_recovery_fraction supply_recovery_fraction",
        )
        i = _id(st["id"], "fictional scenario")
        if i in scenario_ids:
            raise ValueError("duplicate stress identity")
        scenario_ids.add(i)
        factors = {k: _positive(st[k + "_mark_factor"], "stipulated mark factor") for k in names}
        cr, sr = _weight(st["collateral_recovery_fraction"]), _weight(st["supply_recovery_fraction"])
        stress_marks = {k: None if marks[k] is None else marks[k] * factors[k] for k in names}
        state = (
            assess(c, supply, debt, cash, stress_marks, threshold, haircut, cr, sr)
            if reason is None
            else None
        )
        scenarios.append(
            {
                "id": i,
                "conditional_fixed_book_state": state,
                "outcome_after_unresolved_liquidation": None,
                "scope": "stipulated impairment and mark shocks only; no actual liquidation or contract recovery",
            }
        )
    result = {
        "schema": "quantai-fictional-lending-economics-report-v1",
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "classification": d["classification"],
        "scope": "Generated fixed fictional claim/collateral book; no actual lending, transaction, wallet, protocol or historical rate evidence.",
        "day_count": d["day_count"],
        "accrual_convention": d["accrual_convention"],
        "mark_scope": "retrospective exact-endpoint reference values observed before report, not contemporaneous execution or decision data",
        "opening": base,
        "periods": period_rows,
        "unresolved_path_reason": reason,
        "complete_conditional_path": reason is None,
        "scenarios": scenarios,
        "economic_resolution_after_breach": None,
    }
    result["receipt_sha256"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return result
