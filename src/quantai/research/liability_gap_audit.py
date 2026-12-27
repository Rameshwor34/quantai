"""Dated liability/asset cash-flow gap and discounted duration research lane.

Minor-unit liquidity ladders are exact conditional scheduled-flow arithmetic;
PV/duration reuses the existing stipulated B9 par-curve model. A cash shortfall
is a funding requirement in the scenario, never an approved loan or trade.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta

from quantai.research.fixed_income import bootstrap_par_curve

MAX_MINOR = 10**12
MAX_FLOWS = 250
REQUIRED = {
    "schema",
    "data_scope",
    "source",
    "base_currency",
    "valuation_date",
    "liquidity_horizon_end",
    "opening_cash",
    "pending_receivables",
    "pending_payables",
    "asset_receipts",
    "liability_payments",
    "restricted_cash_releases",
    "discount_curve",
    "parallel_rate_shocks_bp",
    "liquidity_scenarios",
}
CASH_KEYS = {"free_minor", "reserved_minor", "collateral_minor"}
RELEASE_POCKETS = {"reserved_minor", "collateral_minor"}


def _fields(value, keys):
    if type(value) is not dict or set(value) != keys:
        raise ValueError("exact documented liability audit fields required")


def _name(x, name):
    if type(x) is not str or not x.strip() or len(x) > 200:
        raise ValueError(f"bounded {name} required")
    return x


def _day(x):
    if type(x) is not str:
        raise ValueError("canonical ISO calendar date required")
    d = date.fromisoformat(x)
    if d.isoformat() != x:
        raise ValueError("canonical ISO calendar date required")
    return d


def _int(x, lo, hi, name):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(f"{name} must be an integer in [{lo},{hi}]")
    return x


def _list(x, lo, hi, name):
    if type(x) is not list or not lo <= len(x) <= hi:
        raise ValueError(f"{name} must have {lo}..{hi} explicit entries")
    return x


def _num(x, name, bound):
    if type(x) not in {int, float}:
        raise ValueError(f"numeric {name} required")
    try:
        f = float(x)
    except OverflowError as exc:
        raise ValueError(f"{name} out of range") from exc
    if not math.isfinite(f) or abs(f) > bound:
        raise ValueError(f"finite bounded {name} required")
    return f


def _read_flows(raw, kind, asof, seen):
    entries = []
    keys = {"id", "amount_minor", "due_date", "available_date"}
    if kind == "restricted_cash_release":
        keys |= {"pocket"}
    for item in _list(raw, 0, MAX_FLOWS, kind):
        _fields(item, keys)
        ident = _name(item["id"], "event ID")
        if ident in seen:
            raise ValueError("duplicate event ID across financial roles")
        seen.add(ident)
        value = _int(
            item["amount_minor"], 1, MAX_MINOR, "positive cash-flow minor units"
        )
        due, available = (_day(item[k]) for k in ("due_date", "available_date"))
        if (
            due <= asof
            or available > asof
            or available >= due
            or (due - asof).days > 365 * 65
        ):
            raise ValueError(
                "require bounded future scheduled date and already available declaration"
            )
        row = {"id": ident, "kind": kind, "due": due, "minor": value}
        if kind == "restricted_cash_release":
            if item["pocket"] not in RELEASE_POCKETS:
                raise ValueError(
                    "release must belong to reserved or collateral opening cash"
                )
            row["pocket"] = item["pocket"]
        entries.append(row)
    return entries


def _pv(curve, cash, assets, liabilities, bp):
    opening = float(sum(cash.values()))
    # Restricted cash is an assumed owned, marked opening economic asset at
    # stated face amount, never free liquidity until explicit scheduled release.
    asset_terms = [(0.0, opening)]
    liability_terms = []
    for rows, terms in ((assets, asset_terms), (liabilities, liability_terms)):
        for flow in rows:
            t = (flow["due"] - curve.as_of).days / 365
            terms.append((t, flow["minor"] * curve.discount(t, parallel_bp=bp)))

    def summarize(terms):
        pv = math.fsum(v for _, v in terms)
        dd = math.fsum(t * v for t, v in terms)
        return pv, dd, dd / pv if pv > 0 else None

    av, ad, da = summarize(asset_terms)
    lv, ld, dl = summarize(liability_terms)
    out = {
        "parallel_zero_rate_shock_bp": bp,
        "scheduled_asset_pv_minor": av,
        "scheduled_liability_pv_minor": lv,
        "modeled_surplus_pv_minor": av - lv,
        "declared_schedule_funding_ratio": av / lv if lv > 0 else None,
        "asset_continuous_rate_duration_years": da,
        "liability_continuous_rate_duration_years": dl,
        "pv_weighted_duration_gap_years": (ad - ld) / av if av > 0 and lv > 0 else None,
        "signed_net_dollar_duration_minor_years": ad - ld,
        "first_order_surplus_change_per_positive_1bp_minor": -(ad - ld) / 10_000,
    }
    if not all(v is None or math.isfinite(v) for v in out.values()):
        raise ArithmeticError("discounted cash-flow analysis nonfinite")
    return out


def _schedule(cash, flows, horizon_end, scenario):
    pending = []
    days = defaultdict(list)
    skipped_asset_haircut = 0
    for r in flows:
        kind, amount, due = r["kind"], r["minor"], r["due"]
        applied = amount
        if kind == "asset_receipt":
            # Conservative minor-unit floor after an expressly stipulated
            # percentage receipt haircut: never round a partial minor up.
            applied = amount * scenario["asset_receipt_fraction_bp"] // 10_000
            skipped_asset_haircut += amount - applied
            shifted = due + timedelta(days=scenario["asset_delay_days"])
        elif kind == "receivable_settlement":
            shifted = due + timedelta(days=scenario["receivable_delay_days"])
        elif kind == "restricted_cash_release":
            shifted = due + timedelta(days=scenario["release_delay_days"])
        else:
            shifted = due
        record = {
            **r,
            "original_due": due.isoformat(),
            "scheduled_date": shifted.isoformat(),
            "applied_minor": applied,
        }
        if shifted > horizon_end:
            pending.append(record)
        else:
            days[shifted].append(record)
    free = cash["free_minor"]
    reserved = cash["reserved_minor"]
    collateral = cash["collateral_minor"]
    max_worst = max_best = 0
    ending_min = free
    cumulative_in = cumulative_out = 0
    first_worst = first_best = None
    output = []
    for day, events in sorted(days.items()):
        incoming = defaultdict(int)
        outgoing = defaultdict(int)
        starting = free
        for item in events:
            kind, amount = item["kind"], item["applied_minor"]
            if kind in {"liability_payment", "payable_settlement"}:
                outgoing[kind] += amount
            else:
                incoming[kind] += amount
                if kind == "restricted_cash_release":
                    if item["pocket"] == "reserved_minor":
                        reserved -= amount
                    else:
                        collateral -= amount
                    if min(reserved, collateral) < 0:
                        raise ArithmeticError(
                            "restricted release exceeded its opening pocket"
                        )
        ins, outs = sum(incoming.values()), sum(outgoing.values())
        # Same-day ordering is not observed. Show both extremes for the day.
        # Outflows-first low is conservative; inflows-first low is optimistic.
        worst_low = min(starting, starting - outs, starting + ins - outs)
        best_low = min(starting, starting + ins - outs)
        free = starting + ins - outs
        cumulative_in += ins
        cumulative_out += outs
        if worst_low < 0 and first_worst is None:
            first_worst = day.isoformat()
        if best_low < 0 and first_best is None:
            first_best = day.isoformat()
        max_worst = max(max_worst, -worst_low)
        max_best = max(max_best, -best_low)
        ending_min = min(ending_min, free)
        output.append(
            {
                "date": day.isoformat(),
                "opening_free_or_unfunded_minor": starting,
                "scheduled_receipt_by_kind_minor": dict(sorted(incoming.items())),
                "scheduled_outflow_by_kind_minor": dict(sorted(outgoing.items())),
                "inflow_total_minor": ins,
                "outflow_total_minor": outs,
                "outflows_first_low_minor": worst_low,
                "inflows_first_low_minor": best_low,
                "closing_free_or_unfunded_minor": free,
                "remaining_reserved_minor": reserved,
                "remaining_collateral_minor": collateral,
                "same_date_order_ambiguous": ins > 0 and outs > 0,
                "event_ids": [
                    item["id"] for item in sorted(events, key=lambda x: x["id"])
                ],
            }
        )
    if free != cash["free_minor"] + cumulative_in - cumulative_out:
        raise ArithmeticError("cash ladder does not conserve free balance")
    releases = cash["reserved_minor"] + cash["collateral_minor"] - reserved - collateral
    if releases != sum(
        row["scheduled_receipt_by_kind_minor"].get("restricted_cash_release", 0)
        for row in output
    ):
        raise ArithmeticError("cash-release bridge did not reconcile")
    pending_totals = defaultdict(int)
    for f in pending:
        pending_totals[f["kind"]] += f["applied_minor"]
    return {
        "id": scenario["id"],
        "assumptions": {k: v for k, v in scenario.items() if k != "id"},
        "horizon_end": horizon_end.isoformat(),
        "daily_ladder": output,
        "closing_free_or_unfunded_minor": free,
        "minimum_closing_free_or_unfunded_minor": ending_min,
        "peak_conservative_funding_requirement_minor": max_worst,
        "peak_optimistic_funding_requirement_minor": max_best,
        "first_conservative_shortfall_date": first_worst,
        "first_optimistic_shortfall_date": first_best,
        "opening_free_cash_minor": cash["free_minor"],
        "ending_reserved_minor": reserved,
        "ending_collateral_minor": collateral,
        "released_restricted_cash_minor": releases,
        "asset_receipt_haircut_minor": skipped_asset_haircut,
        "pending_beyond_horizon_by_kind_minor": dict(sorted(pending_totals.items())),
        "pending_beyond_horizon_count": len(pending),
        "cumulative_admitted_inflow_minor": cumulative_in,
        "cumulative_admitted_outflow_minor": cumulative_out,
    }


def audit_liability_gap(spec):
    _fields(spec, REQUIRED)
    if spec["schema"] != "financial-liability-gap-input-v1" or spec[
        "data_scope"
    ] not in {"synthetic", "locally_authorized_research"}:
        raise ValueError(
            "explicit synthetic or locally authorized research scope required"
        )
    source = _name(spec["source"], "source")
    currency = _name(spec["base_currency"], "base currency")
    asof = _day(spec["valuation_date"])
    horizon = _day(spec["liquidity_horizon_end"])
    if not asof < horizon or (horizon - asof).days > 365 * 65:
        raise ValueError("bounded forward liquidity horizon required")
    _fields(spec["opening_cash"], CASH_KEYS)
    cash = {
        k: _int(spec["opening_cash"][k], 0, MAX_MINOR, k) for k in sorted(CASH_KEYS)
    }
    seen = set()
    receive = _read_flows(
        spec["pending_receivables"], "receivable_settlement", asof, seen
    )
    pay = _read_flows(spec["pending_payables"], "payable_settlement", asof, seen)
    assets = _read_flows(spec["asset_receipts"], "asset_receipt", asof, seen)
    liabilities = _read_flows(
        spec["liability_payments"], "liability_payment", asof, seen
    )
    releases = _read_flows(
        spec["restricted_cash_releases"], "restricted_cash_release", asof, seen
    )
    if len(seen) > MAX_FLOWS:
        raise ValueError("combined event capacity exceeded")
    if not pay and not liabilities:
        raise ValueError(
            "at least one explicitly dated liability or pending payable required"
        )
    for kind in RELEASE_POCKETS:
        if sum(f["minor"] for f in releases if f["pocket"] == kind) > cash[kind]:
            raise ValueError(
                "scheduled releases may not exceed their declared opening pocket"
            )
    curve_spec = spec["discount_curve"]
    _fields(curve_spec, {"frequency", "par_grid"})
    curve = bootstrap_par_curve(
        as_of=asof.isoformat(),
        currency=currency,
        frequency=curve_spec["frequency"],
        par_grid=curve_spec["par_grid"],
    )
    # Releases are internal transfers of opening cash: never double count as
    # discounted asset receipts. Settlement of independently declared opening
    # claims is included once; pending claims are not free opening cash.
    av = assets + receive
    lv = liabilities + pay
    base = _pv(curve, cash, av, lv, 0)
    pv_up = _pv(curve, cash, av, lv, 1)
    pv_down = _pv(curve, cash, av, lv, -1)
    base["exact_positive_1bp_surplus_change_minor"] = (
        pv_up["modeled_surplus_pv_minor"] - base["modeled_surplus_pv_minor"]
    )
    base["central_1bp_surplus_change_minor"] = (
        pv_up["modeled_surplus_pv_minor"] - pv_down["modeled_surplus_pv_minor"]
    ) / 2
    shocks = []
    seen_bp = {0.0}
    for b in _list(spec["parallel_rate_shocks_bp"], 0, 15, "parallel shocks"):
        bp = _num(b, "zero-rate shock basis points", 2500)
        if bp in seen_bp:
            raise ValueError(
                "zero and repeated parallel shocks not allowed; baseline separate"
            )
        seen_bp.add(bp)
        row = _pv(curve, cash, av, lv, bp)
        row["surplus_pv_change_minor"] = (
            row["modeled_surplus_pv_minor"] - base["modeled_surplus_pv_minor"]
        )
        shocks.append(row)
    flow_all = av + lv + releases
    default = {
        "id": "stipulated_on_schedule",
        "asset_receipt_fraction_bp": 10000,
        "asset_delay_days": 0,
        "receivable_delay_days": 0,
        "release_delay_days": 0,
    }
    scenarios = [default]
    names = {default["id"]}
    for v in _list(spec["liquidity_scenarios"], 0, 20, "liquidity scenarios"):
        _fields(v, set(default))
        name = _name(v["id"], "scenario ID")
        if name in names:
            raise ValueError("unique scenario IDs required")
        names.add(name)
        scenarios.append(
            {
                "id": name,
                "asset_receipt_fraction_bp": _int(
                    v["asset_receipt_fraction_bp"],
                    0,
                    10000,
                    "asset receipt fraction bp",
                ),
                **{
                    k: _int(v[k], 0, 366, "delay days")
                    for k in (
                        "asset_delay_days",
                        "receivable_delay_days",
                        "release_delay_days",
                    )
                },
            }
        )
    return {
        "schema": "financial-liability-gap-report-v1",
        "data_scope": spec["data_scope"],
        "private_source_declaration": source,
        "source_rights_status": "caller_declaration_not_certified",
        "base_currency": currency,
        "valuation_date": asof.isoformat(),
        "opening_cash_minor": cash,
        "opening_cash_plus_pending_claims_at_face_minor": sum(cash.values())
        + sum(r["minor"] for r in receive)
        - sum(r["minor"] for r in pay),
        "opening_free_cash_minor": cash["free_minor"],
        "opening_pending_receivable_minor": sum(r["minor"] for r in receive),
        "opening_pending_payable_minor": sum(r["minor"] for r in pay),
        "discount_curve": curve.document(),
        "baseline_discounted_gap": base,
        "parallel_rate_sensitivity": shocks,
        "liquidity_schedules": [
            _schedule(cash, flow_all, horizon, v) for v in scenarios
        ],
        "interpretation": [
            "Declared gross cash-flow schedule in one base-currency minor-unit scale; ownership, obligations and dates are not independently authenticated.",
            "PV and duration are conditional on stipulated B9 par curve, ACT/365F continuous zero-rate shocks, curve support and scheduled gross flows; no credit/default valuation or complete portfolio NAV.",
            "Opening restricted cash valued at stated face for economic PV but unavailable as free cash. Internal releases excluded from PV asset receipts; pending claims included once at scheduled settlement, not opening free cash.",
            "Liquidity is exact conditional minor-unit cash arithmetic; asset haircuts floor receipts to whole minor units; stress delays do not mechanically change contractual PV.",
            "Same-date order bounds are conditional on listed events; no observed intraday order, netting agreement, business-day adjustment or guaranteed receipt.",
            "Negative projected free balance means unfunded gap, not permitted borrowing; no cash interest, liquidation proceeds, collateral calls not explicitly declared, or actual financial action inferred.",
            "Delayed receipts beyond horizon are disclosed as pending; no hidden forward fill. Report is private research, not readiness or regulated advice.",
        ],
    }
