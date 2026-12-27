"""Exact local multi-period opening-weight benchmark and fund liquidation replay.

Reference arithmetic only, no inferred market cap/float, actual access rights,
market fills, verified index membership, or trading authority.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import defaultdict
from fractions import Fraction

from quantai.data.security_master import (
    _clock,
    _currency,
    _fraction,
    _id,
    _interval,
    _json,
    _keys,
    _positive,
    _text,
    _utc,
)

SCHEMA = "quantai-opening-constituent-replay-v1"
MAX_PERIODS = 252
MAX_INSTRUMENTS = 2000
MAX_ROWS = 20_000


def _weight(value):
    if type(value) is not str or not re.fullmatch(r"(?:0|1)(?:\.\d{1,18})?", value):
        raise ValueError("explicit normalized decimal constituent fraction required")
    w = Fraction(value)
    if w > 1:
        raise ValueError("weight above one")
    return w


def _return(value):
    if type(value) is not str or not re.fullmatch(r"-?(?:0|[1-9]\d{0,8})(?:\.\d{1,12})?", value):
        raise ValueError("explicit decimal simple total return required")
    r = Fraction(value)
    if r < -1:
        raise ValueError("simple return below total loss")
    return r


def _known(row, cutoff):
    return _utc(row["published_utc"]) < cutoff and _utc(row["observed_utc"]) < cutoff


def _records(doc, name, limit=MAX_ROWS):
    raw = doc[name]
    if type(raw) is not list or len(raw) > limit:
        raise ValueError(f"{name} cardinality")
    return raw


def _unique(target, key, row, label):
    if key in target:
        raise ValueError(f"duplicate {label}")
    target[key] = row


def _lifecycle(raw, required):
    if raw is None:
        if required:
            raise ValueError("non-cash instrument requires declared launch")
        return
    _keys(raw, "effective_utc published_utc observed_utc source_ref")
    _utc(raw["effective_utc"])
    _clock(raw)


def _period_coordinates(row, periods):
    p = periods.get(row["period_id"])
    if (p is None or row["start_utc"] != p["start_utc"] or row["end_utc"] != p["end_utc"]):
        raise ValueError("outcome not on exact declared period")
    _, observed = _clock(row)
    if _utc(row["published_utc"]) < _utc(row["end_utc"]) or observed < _utc(row["end_utc"]):
        raise ValueError("outcome reported before period end")


def _admit(doc):
    _keys(doc, "schema classification base_currency benchmark_id evaluation_cutoff_utc weight_basis "
          "investor_profile_ref period_frequency_basis periods_per_year cash_id instruments periods weights access outcomes reference_returns")
    if (doc["schema"] != SCHEMA
            or doc["classification"] not in ("generated_fixture", "caller_authorized_local_unverified")
            or doc["weight_basis"] not in ("declared_daily_index_weight", "declared_daily_replication_proxy")
            or doc["period_frequency_basis"] != "declared_equal_session_periods"
            or type(doc["periods_per_year"]) is not int or not 1 <= doc["periods_per_year"] <= 366):
        raise ValueError("fixed research scope and stipulated annualization")
    _currency(doc["base_currency"])
    _id(doc["benchmark_id"], "benchmark")
    _id(doc["cash_id"], "cash ID")
    _text(doc["investor_profile_ref"], "declared investor profile", 256)
    cutoff = _utc(doc["evaluation_cutoff_utc"])
    instruments = {}
    for x in _records(doc, "instruments", MAX_INSTRUMENTS):
        _keys(x, "instrument_id kind venue currency launch closure")
        iid = _id(x["instrument_id"], "instrument ID")
        _currency(x["currency"])
        if x["kind"] not in ("equity", "fund", "cash"):
            raise ValueError("explicit instrument kind")
        cash = x["kind"] == "cash"
        if cash:
            if (iid != doc["cash_id"] or x["currency"] != doc["base_currency"] or x["venue"] is not None
                    or x["launch"] is not None or x["closure"] is not None):
                raise ValueError("exact one separately identified base cash component")
        else:
            if iid == doc["cash_id"] or not re.fullmatch(r"[A-Z0-9]{4}", _text(x["venue"], "declared MIC")):
                raise ValueError("explicit noncash venue")
            _lifecycle(x["launch"], True)
            _lifecycle(x["closure"], False)
            if x["closure"] and _utc(x["closure"]["effective_utc"]) <= _utc(x["launch"]["effective_utc"]):
                raise ValueError("closure must follow launch")
        _unique(instruments, iid, x, "instrument ID")
    if doc["cash_id"] not in instruments:
        raise ValueError("explicit base cash instrument required")
    periods = {}
    prev = None
    for p in _records(doc, "periods", MAX_PERIODS):
        _keys(p, "period_id start_utc end_utc policy")
        pid = _id(p["period_id"], "period")
        start, end = _utc(p["start_utc"]), _utc(p["end_utc"])
        if (end <= start or end >= cutoff or (prev is not None and start != prev)
                or p["policy"] not in ("rebalance", "hold_drift")):
            raise ValueError("ordered exact contiguous intervals and later reporting cutoff")
        prev = end
        _unique(periods, pid, p, "period")
    if not periods or next(iter(periods.values()))["policy"] != "rebalance":
        raise ValueError("first period must explicitly rebalance")
    weights = {}
    for row in _records(doc, "weights", MAX_PERIODS):
        _keys(row, "period_id effective_utc published_utc observed_utc source_ref declared_members weights")
        p = periods.get(row["period_id"])
        if p is None or p["policy"] != "rebalance" or row["effective_utc"] != p["start_utc"]:
            raise ValueError("weight snapshot not on declared rebalance boundary")
        _clock(row)
        members, supplied = row["declared_members"], row["weights"]
        if (type(members) is not list or not 1 <= len(members) <= MAX_INSTRUMENTS
                or any(type(i) is not str or i not in instruments for i in members)
                or len(members) != len(set(members)) or doc["cash_id"] not in members
                or type(supplied) is not list or len(supplied) > len(members)):
            raise ValueError("explicit declared member set including base cash")
        entries = {}
        for w in supplied:
            _keys(w, "instrument_id weight")
            if w["instrument_id"] not in members:
                raise ValueError("weight outside declared member set")
            value = _weight(w["weight"])
            _unique(entries, w["instrument_id"], value, "constituent weight")
        _unique(weights, row["period_id"], (row, entries), "opening weights")
    access = defaultdict(list)
    for row in _records(doc, "access"):
        _keys(row, "instrument_id investor_profile_ref venue effective_from_utc effective_until_utc "
              "published_utc observed_utc source_ref ownership_access currency_conversion_access")
        if (row["instrument_id"] not in instruments
                or row["investor_profile_ref"] != doc["investor_profile_ref"]
                or row["venue"] != instruments[row["instrument_id"]]["venue"]
                or row["ownership_access"] not in ("declared_allowed", "declared_restricted", "unknown")
                or row["currency_conversion_access"] not in ("declared_allowed", "declared_restricted",
                                                              "not_required_same_currency", "unknown")):
            raise ValueError("explicit scoped access claim")
        _interval(row)
        _clock(row)
        access[row["instrument_id"]].append(row)
    outcomes = {}
    for row in _records(doc, "outcomes"):
        _keys(row, "instrument_id period_id start_utc end_utc currency kind total_return "
              "opening_mark liquidation_cash_per_opening_unit other_paid_distribution_per_opening_unit "
              "settlement_utc published_utc observed_utc source_ref")
        _period_coordinates(row, periods)
        iid = row["instrument_id"]
        if iid not in instruments or row["currency"] != doc["base_currency"]:
            raise ValueError("declared return on exact common base-currency basis")
        null_keys = ("opening_mark", "liquidation_cash_per_opening_unit",
                     "other_paid_distribution_per_opening_unit", "settlement_utc")
        if row["kind"] == "declared_base_total_return":
            if any(row[k] is not None for k in null_keys):
                raise ValueError("incompatible total-return and settlement claims")
            _return(row["total_return"])
        elif row["kind"] == "terminal_fund_liquidation":
            if row["total_return"] is not None or instruments[iid]["kind"] != "fund":
                raise ValueError("explicit terminal fund settlement only")
            _positive(row["opening_mark"], "opening mark")
            _positive(row["liquidation_cash_per_opening_unit"], "liquidation cash", zero=True)
            _positive(row["other_paid_distribution_per_opening_unit"], "other paid distribution", zero=True)
            if _utc(row["settlement_utc"]) != _utc(row["end_utc"]):
                raise ValueError("terminal paid cash must match common endpoint; never accelerate settlement")
        elif row["kind"] == "unresolved_terminal_fund_liquidation":
            if row["total_return"] is not None or instruments[iid]["kind"] != "fund" or any(
                row[k] is not None for k in null_keys
            ):
                raise ValueError("unresolved closure cannot assert cash/returns")
        else:
            raise ValueError("unsupported economic outcome kind")
        _unique(outcomes, (row["period_id"], iid), row, "economic outcome")
    references = {}
    for row in _records(doc, "reference_returns", MAX_PERIODS):
        _keys(row, "period_id start_utc end_utc currency benchmark_id total_return published_utc observed_utc source_ref")
        _period_coordinates(row, periods)
        if row["currency"] != doc["base_currency"] or row["benchmark_id"] != doc["benchmark_id"]:
            raise ValueError("exact matched reference benchmark ID/currency")
        _return(row["total_return"])
        _unique(references, row["period_id"], row, "reference")
    return instruments, periods, weights, access, outcomes, references, cutoff


def _eligible(instrument, start):
    if instrument["kind"] == "cash":
        return True
    launch = instrument["launch"]
    if not _known(launch, start) or _utc(launch["effective_utc"]) > start:
        return False
    closure = instrument["closure"]
    if closure and _known(closure, start) and _utc(closure["effective_utc"]) <= start:
        return False
    return True


def _access_state(rows, instrument, base_currency, start):
    active = [r for r in rows if _known(r, start) and
              _utc(r["effective_from_utc"]) <= start < _utc(r["effective_until_utc"])]
    if len(active) != 1:
        return "unknown"
    row = active[0]
    ownership, fx = row["ownership_access"], row["currency_conversion_access"]
    if ownership == "declared_restricted" or fx == "declared_restricted":
        return "declared_restricted"
    if ownership == "declared_allowed" and (fx == "declared_allowed" or
                                            (fx == "not_required_same_currency" and instrument["currency"] == base_currency)):
        return "declared_allowed"
    return "unknown"


def _outcome(instrument, row, p, cutoff):
    lo, hi = _utc(p["start_utc"]), _utc(p["end_utc"])
    closure = instrument["closure"]
    actual_closure = _utc(closure["effective_utc"]) if closure and _known(closure, cutoff) else None
    if actual_closure is not None and actual_closure <= lo:
        return None, False, "declared_already_closed_by_opening"
    terminal = actual_closure is not None and lo < actual_closure <= hi
    if row is None or not _known(row, cutoff):
        return None, False, "missing_or_not_yet_observed_outcome"
    if terminal:
        if instrument["kind"] != "fund" or row["kind"] != "terminal_fund_liquidation":
            return None, False, "known_closure_without_matched_paid_liquidation"
        opening = _positive(row["opening_mark"], "opening mark")
        proceeds = _positive(row["liquidation_cash_per_opening_unit"], "liquidation cash", zero=True)
        distribution = _positive(row["other_paid_distribution_per_opening_unit"], "paid distribution", zero=True)
        return (proceeds + distribution) / opening - 1, True, "terminal_paid_fund_liquidation"
    if row["kind"] != "declared_base_total_return":
        return None, False, "terminal_claim_without_known_in_period_closure"
    return _return(row["total_return"]), False, "declared_base_total_return"


def _weights_output(weights):
    return None if weights is None else {k: _fraction(v) for k, v in sorted(weights.items())}


def _turnover(previous, opening):
    if previous is None or opening is None:
        return None
    return _fraction(sum(abs(previous.get(i, 0) - opening.get(i, 0)) for i in previous.keys() | opening.keys()) / 2)


def evaluate(raw: bytes) -> dict:
    doc = _json(raw)
    instruments, periods, snapshots, access, outcomes, references, cutoff = _admit(doc)
    previous = None
    wealth, reference_wealth = Fraction(1), Fraction(1)
    active_returns = []
    results = []
    for pid, p in periods.items():
        start = _utc(p["start_utc"])
        opening = None
        supplied_mass = None
        missing_member_weights = None
        reason = None
        if p["policy"] == "rebalance":
            if pid not in snapshots:
                reason = "missing_explicit_opening_weights"
            else:
                s, entries = snapshots[pid]
                if not _known(s, start):
                    reason = "opening_weights_not_known_strictly_prior"
                else:
                    supplied_mass = _fraction(sum(entries.values(), Fraction(0)))
                    missing_member_weights = len(set(s["declared_members"]) - set(entries))
                    if missing_member_weights or sum(entries.values()) != 1:
                        reason = "incomplete_or_unnormalized_weight_mass_no_renormalization"
                    else:
                        opening = entries
        elif previous is None:
            reason = "prior_drift_unavailable"
        else:
            opening = previous.copy()
        row = {"period_id": pid, "start_utc": p["start_utc"], "end_utc": p["end_utc"],
               "target_policy": p["policy"], "supplied_weight_mass": supplied_mass,
               "missing_member_weights": missing_member_weights,
               "opening_weights": _weights_output(opening), "opening_target_turnover": _turnover(previous, opening),
               "positive_weight_outcome_mass": None, "missing_positive_weight_mass": None,
               "known_weighted_return_contribution": None, "component_details": [],
               "access_mass": None, "declared_accessible_replication_return": None,
               "benchmark_constituent_return": None, "closing_weights_after_liquidations": None,
               "paid_terminal_liquidation_weight": None, "matched_reference_return": None,
               "active_return": None, "continuous_wealth": None, "status": reason}
        previous = None
        r_value = None
        if opening is not None:
            admitted = {}
            terminals = set()
            known = Fraction(0)
            supported = Fraction(0)
            access_mass = {k: Fraction(0) for k in ("declared_allowed", "declared_restricted", "unknown")}
            for iid, w in sorted(opening.items()):
                if w == 0:
                    continue
                instrument = instruments[iid]
                state = _access_state(access[iid], instrument, doc["base_currency"], start)
                access_mass[state] += w
                # An unknown listing or already closed instrument cannot be treated as investable.
                if not _eligible(instrument, start):
                    value, terminal, why = None, False, "opening_lifecycle_not_eligible_as_declared"
                else:
                    value, terminal, why = _outcome(instrument, outcomes.get((pid, iid)), p, cutoff)
                row["component_details"].append({"instrument_id": iid, "weight": _fraction(w),
                                                 "state": why, "access": state,
                                                 "return": None if value is None else _fraction(value)})
                if value is not None:
                    admitted[iid] = value
                    known += w * value
                    supported += w
                    if terminal:
                        terminals.add(iid)
            row["positive_weight_outcome_mass"] = _fraction(supported)
            row["missing_positive_weight_mass"] = _fraction(1 - supported)
            row["known_weighted_return_contribution"] = _fraction(known)
            row["access_mass"] = {k: _fraction(v) for k, v in access_mass.items()}
            if supported != 1:
                row["status"] = "incomplete_same_period_total_return_support_no_renormalization"
            else:
                r_value = known
                row["status"] = "conditional_reference_return_complete"
                row["benchmark_constituent_return"] = _fraction(r_value)
                if access_mass["declared_allowed"] == 1:
                    row["declared_accessible_replication_return"] = _fraction(r_value)
                if r_value > -1:
                    closing = defaultdict(Fraction)
                    terminal_weight = Fraction(0)
                    for iid, w in opening.items():
                        if w == 0:
                            continue
                        amount = w * (1 + admitted[iid]) / (1 + r_value)
                        if iid in terminals:
                            terminal_weight += amount
                            closing[doc["cash_id"]] += amount
                        else:
                            closing[iid] += amount
                    if sum(closing.values()) != 1:
                        raise ArithmeticError("exact drift mass invariant")
                    previous = dict(closing)
                    row["closing_weights_after_liquidations"] = _weights_output(previous)
                    row["paid_terminal_liquidation_weight"] = _fraction(terminal_weight)
                else:
                    row["status"] = "complete_total_loss_no_closing_weight_denominator"
        refrow = references.get(pid)
        ref_value = _return(refrow["total_return"]) if refrow and _known(refrow, cutoff) else None
        if ref_value is not None:
            row["matched_reference_return"] = _fraction(ref_value)
        if r_value is not None and ref_value is not None:
            diff = r_value - ref_value
            row["active_return"] = _fraction(diff)
            active_returns.append(diff)
        if wealth is not None:
            wealth = None if r_value is None else wealth * (1 + r_value)
        if reference_wealth is not None:
            reference_wealth = None if ref_value is None else reference_wealth * (1 + ref_value)
        row["continuous_wealth"] = None if wealth is None else _fraction(wealth)
        results.append(row)
    tracking_var = annualized_te = None
    n = len(active_returns)
    if n == len(periods) and n > 1:
        mean = sum(active_returns) / n
        variance = sum((x - mean) ** 2 for x in active_returns) / (n - 1)
        tracking_var = _fraction(variance)
        annualized_te = math.sqrt(float(variance) * doc["periods_per_year"])
    return {"schema": "quantai-opening-constituent-replay-report-v1", "classification": doc["classification"],
            "input_sha256": hashlib.sha256(raw).hexdigest(), "weight_basis": doc["weight_basis"],
            "base_currency": doc["base_currency"], "period_count": len(periods), "matched_active_return_periods": n,
            "continuous_ending_wealth": None if wealth is None else _fraction(wealth),
            "continuous_reference_wealth": None if reference_wealth is None else _fraction(reference_wealth),
            "continuous_wealth_difference": None if wealth is None or reference_wealth is None else
                _fraction(wealth - reference_wealth),
            "full_support_period_active_return_sample_variance": tracking_var,
            "approx_annualized_tracking_error": annualized_te, "stipulated_periods_per_year": doc["periods_per_year"],
            "period_frequency_basis": doc["period_frequency_basis"],
            "periods": results,
            "scope": "declared base-currency total returns; strict-prior known opening weights and lifecycle/access claims; "
                     "reference arithmetic without execution/fees. No implicit normalization, cash rate or currency conversion.",
            "claims": {"index_weights_independently_verified": False, "fund_lifecycle_independently_verified": False,
                       "actual_investability_certified": False, "actual_orders": False,
                       "as_issued_market_data_verified": False, "commercial_rights_verified": False}}
