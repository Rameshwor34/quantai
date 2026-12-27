"""Fictional isolated counterparty default, netting and cash timing review.

No legal netting opinion, actual venue solvency, settlement, credit trade,
collateral posting, or insolvency recovery prediction.
"""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction as F

from quantai.data.security_master import _clock, _currency, _fraction, _id, _json, _keys, _positive, _utc
from quantai.portfolio.benchmark_constituent_replay import _known, _weight

SCHEMA = "quantai-generated-counterparty-recovery-v1"
MODES = ("gross_separate_closeout", "stipulated_eligible_derivative_netting")


def q(v):
    return None if v is None else _fraction(F(v))


def _rows(v, limit, minimum=0):
    if type(v) is not list or not minimum <= len(v) <= limit:
        raise ValueError("bounded record list required")
    return v


def _amount(v):
    return _positive(v, "stipulated common-currency minor amount", zero=True)


def _unique(target, key, row):
    if key in target:
        raise ValueError("duplicate explicit identity")
    target[key] = row


def _recovery(row, default):
    _keys(row, "fraction settlement_utc")
    fraction = None if row["fraction"] is None else _weight(row["fraction"])
    at = None if row["settlement_utc"] is None else _utc(row["settlement_utc"])
    if at is not None and at < default:
        raise ValueError("hypothetical recovery must not settle before default")
    return fraction, at


def _payout(principal, term, checkpoint, *, include_current=True):
    """Known lower cash contribution and unknown-support flag.

    Missing recovery/settlement is not replaced with actual zero recovery.
    Zero principal has exactly zero obligation regardless of missing terms.
    """
    fraction, at = term
    if (
        principal == 0
        or (at is not None and (at > checkpoint or (at == checkpoint and not include_current)))
        or fraction == 0
    ):
        return F(0), False
    if fraction is None or at is None:
        return F(0), True
    return principal * fraction, False


def _mode(pools, terms, affected, mode, cash, checkpoints, demands, opening_nav, opening):
    results = []
    payout_legs = []
    payment_legs = []
    unresolved_netting = []
    nominal_low = nominal_high = F(cash)
    for k, p in pools.items():
        c, r, liability = (p[name] for name in ("custody", "receivable", "payable"))
        opening_value = c + r - liability
        if k not in affected:
            nominal_low += opening_value
            nominal_high += opening_value
            results.append(
                {
                    "pool_id": k,
                    "venue_id": p["venue_id"],
                    "legal_entity_id": p["legal_entity_id"],
                    "default_affected": False,
                    "opening_net_reference": q(opening_value),
                    "conditional_terminal_nominal_net_reference": q(opening_value),
                    "conditional_economic_loss": q(0),
                    "nondefault_claim_not_assumed_free_cash": True,
                }
            )
            continue
        if mode == MODES[1]:
            n = p["netting"]
            if n["status"] == "unknown" or not _known(n, opening):
                unresolved_netting.append(k)
                results.append(
                    {
                        "pool_id": k,
                        "venue_id": p["venue_id"],
                        "legal_entity_id": p["legal_entity_id"],
                        "default_affected": True,
                        "opening_net_reference": q(opening_value),
                        "conditional_terminal_nominal_net_reference": None,
                        "conditional_economic_loss": None,
                        "netting_support": "unknown_or_late",
                    }
                )
                continue
            allowed = n["status"] == "stipulated_derivative_netting_allowed"
        else:
            allowed = False
        positive_closeout = max(r - liability, F(0)) if allowed else r
        negative_closeout = max(liability - r, F(0)) if allowed else liability
        # Never net pledged custody, different pools or different entities.
        if positive_closeout - negative_closeout != r - liability:
            raise ArithmeticError("net closeout conservation failed")
        term = terms[k]
        recover_c, recover_r = term["custody_recovery"], term["closeout_recovery"]
        proceeds_c = c * recover_c[0] if recover_c[0] is not None else F(0) if c == 0 else None
        proceeds_r = (
            positive_closeout * recover_r[0]
            if recover_r[0] is not None
            else F(0)
            if positive_closeout == 0
            else None
        )
        payout_legs.extend([(c, recover_c), (positive_closeout, recover_r)])
        payment_legs.append((negative_closeout, term["liability_due"]))
        nominal = (
            None if proceeds_c is None or proceeds_r is None else proceeds_c + proceeds_r - negative_closeout
        )
        low = (
            (proceeds_c if proceeds_c is not None else F(0))
            + (proceeds_r if proceeds_r is not None else F(0))
            - negative_closeout
        )
        high = (
            (proceeds_c if proceeds_c is not None else c)
            + (proceeds_r if proceeds_r is not None else positive_closeout)
            - negative_closeout
        )
        nominal_low += low
        nominal_high += high
        results.append(
            {
                "pool_id": k,
                "venue_id": p["venue_id"],
                "legal_entity_id": p["legal_entity_id"],
                "default_affected": True,
                "opening_net_reference": q(opening_value),
                "conditional_nominal_loss_bounds_min_max": [q(opening_value - high), q(opening_value - low)],
                "netting_support": "stipulated_within_pool_derivatives_only" if allowed else "gross_separate",
                "custody_claim_principal": q(c),
                "positive_closeout_claim_principal": q(positive_closeout),
                "full_negative_closeout_liability": q(negative_closeout),
                "conditional_custody_nominal_recovery": q(proceeds_c),
                "conditional_positive_closeout_nominal_recovery": q(proceeds_r),
                "conditional_terminal_nominal_net_reference": q(nominal),
                "conditional_economic_loss": q(opening_value - nominal) if nominal is not None else None,
            }
        )
    complete_nominal = all(row["conditional_terminal_nominal_net_reference"] is not None for row in results)
    nominal_nav = (
        cash + sum(F(**row["conditional_terminal_nominal_net_reference"]) for row in results)
        if complete_nominal
        else None
    )
    if nominal_nav is not None and nominal_nav > opening_nav:
        raise ArithmeticError("recovery cannot exceed full pre-default economic reference")
    timeline = []
    for at in checkpoints:
        demand = sum(v for v, t in demands if t <= at)
        if unresolved_netting:
            timeline.append(
                {
                    "checkpoint_utc": at.isoformat(),
                    "status": "withheld_unresolved_pool_netting",
                    "stipulated_cumulative_independent_cash_demand": q(demand),
                    "known_cumulative_scheduled_recovery_cash": None,
                    "cumulative_closeout_liability_due": None,
                    "known_net_cash_lower_bound": None,
                    "conditional_full_net_cash": None,
                    "conditional_full_funding_gap": None,
                    "conditional_pre_receipt_funding_gap": None,
                    "known_pre_receipt_net_cash_lower_bound": None,
                    "conservative_pre_receipt_gap_upper_bound": None,
                    "conservative_funding_gap_upper_bound": None,
                    "unresolved_recovery_cash_leg_count": None,
                    "known_nominal_recoveries_not_yet_scheduled_settled": None,
                }
            )
            continue
        known = F(0)
        pre_known = F(0)
        missing = 0
        pre_missing = 0
        known_unreceived = F(0)
        for principal, term in payout_legs:
            value, unknown = _payout(principal, term, at)
            known += value
            missing += unknown
            pre_value, pre_unknown = _payout(principal, term, at, include_current=False)
            pre_known += pre_value
            pre_missing += pre_unknown
            if term[0] is not None:
                known_unreceived += principal * term[0] - value
        due = sum(v for v, t in payment_legs if t <= at)
        lower = cash + known - due - demand
        pre_lower = cash + pre_known - due - demand
        timeline.append(
            {
                "checkpoint_utc": at.isoformat(),
                "status": "conditional_scheduled_cash_complete"
                if not missing
                else "withheld_unresolved_recovery_cash",
                "stipulated_cumulative_independent_cash_demand": q(demand),
                "known_cumulative_scheduled_recovery_cash": q(known),
                "cumulative_closeout_liability_due": q(due),
                "known_net_cash_lower_bound": q(lower),
                "conditional_full_net_cash": q(lower) if not missing else None,
                "conditional_full_funding_gap": q(max(-lower, F(0))) if not missing else None,
                "known_pre_receipt_net_cash_lower_bound": q(pre_lower),
                "conditional_pre_receipt_funding_gap": q(max(-pre_lower, F(0))) if not pre_missing else None,
                "conservative_pre_receipt_gap_upper_bound": q(max(-pre_lower, F(0))),
                "conservative_funding_gap_upper_bound": q(max(-lower, F(0))),
                "unresolved_recovery_cash_leg_count": missing,
                "known_nominal_recoveries_not_yet_scheduled_settled": q(known_unreceived),
            }
        )
    if not unresolved_netting and (
        nominal_high < nominal_low
        or nominal_high > opening_nav
        or (nominal_nav is not None and nominal_nav != nominal_low)
    ):
        raise ArithmeticError("nominal recovery bounds invariant failed")

    def first_gap(key):
        return next((x["checkpoint_utc"] for x in timeline if x[key] is not None and F(**x[key]) > 0), None)

    return {
        "pool_results": results,
        "nominal_economic_loss_bounds_min_max": None
        if unresolved_netting
        else [q(opening_nav - nominal_high), q(opening_nav - nominal_low)],
        "first_known_conditional_pre_receipt_funding_gap_checkpoint": first_gap(
            "conditional_pre_receipt_funding_gap"
        ),
        "first_conservative_pre_receipt_gap_upper_bound_checkpoint": first_gap(
            "conservative_pre_receipt_gap_upper_bound"
        ),
        "unresolved_netting_pools": unresolved_netting,
        "conditional_terminal_nominal_equity_before_independent_cash_demands": q(nominal_nav),
        "conditional_economic_loss_before_independent_cash_demands": q(opening_nav - nominal_nav)
        if nominal_nav is not None
        else None,
        "timeline": timeline,
        "scope": "Nominal eventual recovery, not fair-value discounting or actual settlement. Timeline is cumulative requirement diagnostic with due outflows before same-clock receipts; a later recovery does not cure an earlier funding breach.",
    }


def evaluate(raw):
    d = _json(raw)
    _keys(d, "schema classification currency opening_utc opening_claim free_cash pools scenarios")
    if d["schema"] != SCHEMA or d["classification"] != "generated_fixture":
        raise ValueError("generated fictional counterparty contract required")
    _currency(d["currency"])
    opening = _utc(d["opening_utc"])
    _keys(d["opening_claim"], "published_utc observed_utc source_ref coverage")
    _clock(d["opening_claim"])
    if d["opening_claim"]["coverage"] != "complete_stipulated_book" or not _known(
        d["opening_claim"], opening
    ):
        raise ValueError("complete fictional book known strictly prior required")
    cash = _amount(d["free_cash"])
    pools = {}
    venues = {}
    for x in _rows(d["pools"], 32, 2):
        _keys(x, "pool_id venue_id legal_entity_id custody receivable payable netting")
        i = _id(x["pool_id"], "explicit pool identity")
        venue = _id(x["venue_id"], "fictional venue")
        entity = _id(x["legal_entity_id"], "fictional legal entity")
        if venue in venues and venues[venue] != entity:
            raise ValueError("venue identity cannot silently refer to multiple entities")
        venues[venue] = entity
        n = x["netting"]
        _keys(n, "status published_utc observed_utc source_ref")
        _clock(n)
        if n["status"] not in ("stipulated_derivative_netting_allowed", "stipulated_no_netting", "unknown"):
            raise ValueError("explicit fictional netting claim required")
        _unique(
            pools,
            i,
            {
                "venue_id": venue,
                "legal_entity_id": entity,
                "netting": n,
                **{k: _amount(x[k]) for k in ("custody", "receivable", "payable")},
            },
        )
    opening_nav = cash + sum(p["custody"] + p["receivable"] - p["payable"] for p in pools.values())
    if opening_nav <= 0:
        raise ValueError("positive stipulated opening reference required")
    scenarios = {}
    for s in _rows(d["scenarios"], 12, 1):
        _keys(
            s,
            "scenario_id isolated_default_legal_entity_id default_utc checkpoints independent_cash_demands pool_terms",
        )
        ident = _id(s["scenario_id"], "scenario ID")
        default = _utc(s["default_utc"])
        if default <= opening:
            raise ValueError("default must follow declared opening")
        entity = _id(s["isolated_default_legal_entity_id"], "default entity")
        affected = {i for i, p in pools.items() if p["legal_entity_id"] == entity}
        if not affected:
            raise ValueError("default entity must belong to opening legal roster")
        cps = [_utc(x) for x in _rows(s["checkpoints"], 32, 1)]
        if cps[0] != default or cps != sorted(set(cps)):
            raise ValueError("distinct ordered checkpoints starting at default required")
        demands = {}
        for row in _rows(s["independent_cash_demands"], 32):
            _keys(row, "id due_utc amount")
            due = _utc(row["due_utc"])
            if due < default:
                raise ValueError("stipulated demand cannot precede default")
            _unique(demands, _id(row["id"], "independent demand"), (_amount(row["amount"]), due))
        terms = {}
        for row in _rows(s["pool_terms"], 32):
            _keys(row, "pool_id custody_recovery closeout_recovery liability_due_utc")
            i = row["pool_id"]
            if i not in affected:
                raise ValueError("default terms must cover only the isolated entity's pools")
            due = _utc(row["liability_due_utc"])
            if due < default:
                raise ValueError("stipulated closeout liability cannot precede default")
            _unique(
                terms,
                i,
                {
                    "custody_recovery": _recovery(row["custody_recovery"], default),
                    "closeout_recovery": _recovery(row["closeout_recovery"], default),
                    "liability_due": due,
                },
            )
        if set(terms) != affected:
            raise ValueError("all affected pools require explicit default terms")
        events = {t for _, t in demands.values()}
        for term in terms.values():
            events.add(term["liability_due"])
            events.update(
                at for _, at in (term["custody_recovery"], term["closeout_recovery"]) if at is not None
            )
        if any(default <= at <= cps[-1] and at not in cps for at in events):
            raise ValueError("checkpoint roster must include every specified within-horizon cash event")
        modes = {
            m: _mode(pools, terms, affected, m, cash, cps, list(demands.values()), opening_nav, opening)
            for m in MODES
        }
        a, b = (modes[m]["conditional_economic_loss_before_independent_cash_demands"] for m in MODES)
        _unique(
            scenarios,
            ident,
            {
                "isolated_default_legal_entity_id": entity,
                "all_affected_pools": sorted(affected),
                "all_affected_venues": sorted({pools[i]["venue_id"] for i in affected}),
                "modes": modes,
                "netting_minus_gross_nominal_loss": q(F(**b) - F(**a))
                if a is not None and b is not None
                else None,
            },
        )
    result = {
        "schema": "quantai-generated-counterparty-recovery-report-v1",
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "currency": d["currency"],
        "scope": "Fictional fixed opening counterparty claims, separate closeout pools, isolated entity default and hypothetical cash timing only; no actual insolvency, legally verified rights, trade or cash movement.",
        "opening_free_cash": q(cash),
        "opening_nominal_equity": q(opening_nav),
        "scenarios": scenarios,
    }
    result["receipt_sha256"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return result
