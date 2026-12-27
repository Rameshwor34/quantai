"""Exact generated REIT holding-period economics and prior-block rate association.

No actual REIT designation, index, traded quote, tax, causality or forecast.
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from fractions import Fraction as F

from quantai.data.security_master import (
    _clock,
    _currency,
    _fraction,
    _id,
    _interval,
    _json,
    _keys,
    _positive,
    _utc,
)
from quantai.portfolio.benchmark_constituent_replay import _known, _unique, _weight

SCHEMA = "quantai-generated-reit-rate-v1"
KINDS = ("fictional_equity_reit", "fictional_mortgage_reit")
EVENTS = ("ordinary_income", "special_income", "return_of_capital")


def q(x):
    return None if x is None else _fraction(F(x))


def rows(raw, limit):
    if type(raw) is not list or len(raw) > limit:
        raise ValueError("bounded record list required")
    return raw


def integer(x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError("bounded exact integer required")
    return x


def mark(row, at, cutoff):
    if row is None:
        return None
    _keys(row, "source_utc published_utc observed_utc source_ref raw_unadjusted_unit_price")
    pub, obs = _clock(row)
    source = _utc(row["source_utc"])
    if source != at or source > pub:
        raise ValueError("raw mark must match the exact endpoint and observation chronology")
    v = _positive(row["raw_unadjusted_unit_price"], "raw mark")
    return v if obs < cutoff else None


def rate(row, at, cutoff):
    if row is None:
        return None
    _keys(row, "source_utc published_utc observed_utc source_ref rate_bp")
    pub, obs = _clock(row)
    if _utc(row["source_utc"]) != at or at > pub:
        raise ValueError("rate source must match exact endpoint")
    val = integer(row["rate_bp"], -5000, 20000)
    return val if obs < cutoff else None


def holding(row, start, end, cutoff):
    _keys(row, "security_id opening closing coverage distributions")
    p0, p1 = mark(row["opening"], start, cutoff), mark(row["closing"], end, cutoff)
    coverage = row["coverage"]
    _keys(coverage, "state unit_continuity published_utc observed_utc source_ref")
    pub, obs = _clock(coverage)
    if (pub < end or coverage["state"] not in ("complete_stipulated", "unknown")
            or coverage["unit_continuity"] not in ("fixed_raw_unit_no_split_stipulated", "unknown")):
        raise ValueError("period coverage must be explicitly declared after the endpoint")
    paid = dict.fromkeys(EVENTS, F(0))
    pending = dict.fromkeys(EVENTS, F(0))
    event_details = []
    ids = set()
    unit_supported = coverage["unit_continuity"] == "fixed_raw_unit_no_split_stipulated" and obs < cutoff
    complete = coverage["state"] == "complete_stipulated" and unit_supported
    for e in rows(row["distributions"], 64):
        _keys(e, "id kind ex_utc due_utc settlement_utc published_utc observed_utc source_ref amount_per_opening_unit")
        eid = _id(e["id"], "distribution ID")
        if eid in ids or e["kind"] not in EVENTS:
            raise ValueError("unique explicitly classified distribution required")
        ids.add(eid)
        ex, due = _utc(e["ex_utc"]), _utc(e["due_utc"])
        pub, obs = _clock(e)
        if not start < ex <= end or due < ex:
            raise ValueError("entitlement outside exact holding horizon")
        amount = _positive(e["amount_per_opening_unit"], "cash amount", zero=True)
        settle = None if e["settlement_utc"] is None else _utc(e["settlement_utc"])
        if settle is not None and (settle < ex or pub < settle):
            raise ValueError("settlement cannot precede ex or be asserted before observation")
        known = obs < cutoff
        if not known:
            complete = False
        elif settle is not None and settle <= end:
            paid[e["kind"]] += amount
        else:
            pending[e["kind"]] += amount
            # Even zero unresolved claims are not evidence of paid settlement.
            complete = False
        event_details.append({"id": eid, "kind": e["kind"], "known_by_cutoff": known,
                              "paid_by_endpoint": known and settle is not None and settle <= end,
                              "known_entitlement": q(amount) if known else None})
    price = None if p0 is None or p1 is None or not unit_supported else p1 / p0 - 1
    cash_only = None if price is None else price + sum(paid.values()) / p0
    total = cash_only if complete and cash_only is not None else None
    return total, {"price_return": q(price), "known_paid": {k: q(v) for k, v in paid.items()},
                   "known_unsettled": {k: q(v) for k, v in pending.items()},
                   "known_paid_cash_only_return_not_full_total": q(cash_only),
                   "gross_paid_distribution_inclusive_return": q(total),
                   "complete_period_coverage_and_settlement": complete,
                   "fixed_raw_unit_supported": unit_supported,
                   "events": event_details}


def weighted(weights, values):
    """Same exact fixed-opening weighted contribution / missing mass rule as constituent replay."""
    contribution = sum((w * values[k] for k, w in weights.items()
                        if w and values.get(k) is not None), F(0))
    mass = sum((w for k, w in weights.items() if w and values.get(k) is not None), F(0))
    return contribution if mass == 1 else None, {"known_weighted_contribution": q(contribution),
                                                "missing_positive_weight_mass": q(1 - mass)}


def fit(series, training, evaluation):
    # Contemporaneous returns on realized rate changes, not future rate forecasts.
    if len(training) < 3 or any(x is None or y is None for _, x, y in training):
        return {"status": "withheld_incomplete_fixed_fit_roster"}
    n = len(training)
    xb = sum(x for _, x, _ in training) / F(n)
    yb = sum(y for _, _, y in training) / F(n)
    sxx = sum((x - xb)**2 for _, x, _ in training)
    if not sxx:
        return {"status": "withheld_zero_prior_rate_variation"}
    beta = sum((x - xb) * (y - yb) for _, x, y in training) / sxx
    alpha = yb - beta * xb
    resid = [y - alpha - beta * x for _, x, y in training]
    if sum(resid) or sum(x * e for (_, x, _), e in zip(training, resid, strict=True)):
        raise ArithmeticError("exact intercept/slope normal equations failed")
    later = []
    for pid, x, y in evaluation:
        pred = None if x is None else alpha + beta * x
        later.append({"period_id": pid, "rate_change_bp": q(x), "actual_return_bp": q(y),
                      "conditional_fitted_return_bp": q(pred),
                      "prior_mean_return_bp": q(yb)})
    complete = bool(evaluation) and all(x is not None and y is not None for _, x, y in evaluation)
    losses = {}
    for name, fn in (("frozen_rate_association", lambda x: alpha + beta*x),
                     ("prior_mean", lambda x: yb), ("zero", lambda x: F(0))):
        errors = [fn(x) - y for _, x, y in evaluation] if complete else None
        losses[name] = None if errors is None else {
            "mse_bp2": q(sum(e*e for e in errors) / len(errors)),
            "mae_bp": q(sum(abs(e) for e in errors) / len(errors))}
    return {"status": "fixed_prior_fit", "series": series, "fit_count": n,
            "fit_period_ids": [p for p, _, _ in training],
            "intercept_return_bp": q(alpha), "return_bp_per_rate_bp": q(beta),
            "prior_mean_return_bp": q(yb), "later_rows": later,
            "later_complete_matched_scores": complete, "later_scores": losses}


def evaluate(raw: bytes):
    doc = _json(raw)
    _keys(doc, "schema classification currency benchmark_id rate_series_id fit_freeze_utc report_utc "
               "period_seconds securities periods fit_period_ids later_period_ids")
    if doc["schema"] != SCHEMA or doc["classification"] != "generated_fixture":
        raise ValueError("generated fictional REIT contract only")
    _currency(doc["currency"])
    _id(doc["benchmark_id"], "benchmark ID")
    _id(doc["rate_series_id"], "fictional rate series ID")
    freeze, report = _utc(doc["fit_freeze_utc"]), _utc(doc["report_utc"])
    if freeze >= report:
        raise ValueError("freeze must strictly precede report")
    duration = integer(doc["period_seconds"], 86400, 31*86400)
    securities = {}
    for s in rows(doc["securities"], 64):
        _keys(s, "security_id category effective_from_utc effective_until_utc published_utc observed_utc source_ref "
                 "debt_to_equity_bp repricing_debt_fraction")
        sid = _id(s["security_id"], "fictional security identity")
        _interval(s)
        _clock(s)
        if s["category"] not in KINDS:
            raise ValueError("explicit fictional REIT exposure category")
        integer(s["debt_to_equity_bp"], 0, 100000)
        _weight(s["repricing_debt_fraction"])
        _unique(securities, sid, s, "security identity")
    if not securities:
        raise ValueError("explicit fictional securities required")
    prev = None
    seen = set()
    fit_ids, later_ids, reports = [], [], []
    samples = defaultdict(lambda: [[], []])
    boundary_prices, boundary_rates = {}, {}
    entitlement_ids = set()
    all_series = ("equal_weight_all", *KINDS, "separate_benchmark")
    for p in rows(doc["periods"], 128):
        _keys(p, "period_id start_utc end_utc opening_roster rate_open rate_close holdings")
        pid = _id(p["period_id"], "period ID")
        start, end = _utc(p["start_utc"]), _utc(p["end_utc"])
        if (pid in seen or (end-start).total_seconds() != duration or end >= report
                or (prev is not None and start != prev and not prev < freeze <= start)):
            raise ValueError("unique equal-duration periods, contiguous within blocks with explicit freeze gap")
        prev = end
        seen.add(pid)
        train = end < freeze
        if not train and start < freeze:
            raise ValueError("period straddles prior fit freeze")
        (fit_ids if train else later_ids).append(pid)
        cutoff = freeze if train else report
        roster = p["opening_roster"]
        _keys(roster, "effective_utc published_utc observed_utc source_ref declared_members benchmark_weights")
        _clock(roster)
        if _utc(roster["effective_utc"]) != start:
            raise ValueError("roster must be effective at exact opening")
        members = rows(roster["declared_members"], 64)
        if not members or any(type(i) is not str or i not in securities for i in members) or len(set(members)) != len(members):
            raise ValueError("full explicit distinct member roster")
        weights = {}
        for w in rows(roster["benchmark_weights"], 64):
            _keys(w, "security_id weight")
            if w["security_id"] not in members:
                raise ValueError("weight outside declared cohort")
            _unique(weights, w["security_id"], _weight(w["weight"]), "benchmark weight")
        roster_known = _known(roster, start)
        identities = {i: (_known(securities[i], start) and
                          _utc(securities[i]["effective_from_utc"]) <= start <
                          _utc(securities[i]["effective_until_utc"])) for i in members}
        support = roster_known and all(identities.values())
        holdings = {}
        values, details = {}, {}
        for h in rows(p["holdings"], 64):
            sid = h["security_id"]
            if sid not in members:
                raise ValueError("holding outside declared opening roster")
            _unique(holdings, sid, h, "period holding")
            val, detail = holding(h, start, end, cutoff)
            for event in detail["events"]:
                key = (sid, event["id"])
                if key in entitlement_ids:
                    raise ValueError("duplicate security entitlement across periods")
                entitlement_ids.add(key)
            for at, raw_mark in ((start, h["opening"]), (end, h["closing"])):
                if raw_mark is not None:
                    key = (sid, at)
                    price = F(raw_mark["raw_unadjusted_unit_price"])
                    if key in boundary_prices and boundary_prices[key] != price:
                        raise ValueError("inconsistent same-security shared raw endpoint")
                    boundary_prices[key] = price
            values[sid] = val if support else None
            details[sid] = detail
        ro, rc = rate(p["rate_open"], start, cutoff), rate(p["rate_close"], end, cutoff)
        for at, raw_rate in ((start, p["rate_open"]), (end, p["rate_close"])):
            if raw_rate is not None:
                val = raw_rate["rate_bp"]
                if at in boundary_rates and boundary_rates[at] != val:
                    raise ValueError("inconsistent shared rate endpoint")
                boundary_rates[at] = val
        delta = None if ro is None or rc is None else F(rc-ro)
        # A separate conditional annual expense sensitivity, not actual interest charges or return attribution.
        debt = {}
        for sid in members:
            s = securities[sid]
            debt[sid] = q(delta * F(s["debt_to_equity_bp"], 10000) * _weight(s["repricing_debt_fraction"])) if delta is not None and support else None
        series = {}
        for name in all_series[:-1]:
            cohort = members if name == "equal_weight_all" else [i for i in members if securities[i]["category"] == name]
            eq = {i: F(1, len(cohort)) for i in cohort}
            value, diag = weighted(eq, values)
            series[name] = (value if support else None, diag)
        full_weights = set(weights) == set(members) and sum(weights.values()) == 1
        bench, diag = weighted(weights, values) if full_weights else (None, {"missing_positive_weight_mass": None,
                                                                            "known_weighted_contribution": None})
        series["separate_benchmark"] = (bench if support else None, diag)
        for name, (value, _) in series.items():
            samples[name][0 if train else 1].append((pid, delta, None if value is None else value*10000))
        reports.append({"period_id": pid, "block": "fit" if train else "later", "source_cutoff_utc": doc["fit_freeze_utc"] if train else doc["report_utc"],
                        "roster_known_strictly_prior": roster_known, "identity_support": identities,
                        "rate_change_bp": q(delta), "holding_details": details,
                        "benchmark_weights_complete_normalized": full_weights,
                        "supplied_benchmark_weight_mass": q(sum(weights.values())),
                        "returns": {name: {"total_return": q(v), **d} for name, (v, d) in series.items()},
                        "active_vs_separate_income_inclusive_benchmark": {
                            name: q(v-bench) if v is not None and bench is not None and support else None
                            for name, (v, _) in series.items() if name != "separate_benchmark"},
                        "annual_incremental_interest_expense_bp_of_equity_stipulated_repricing": debt})
    if doc["fit_period_ids"] != fit_ids or doc["later_period_ids"] != later_ids or len(fit_ids) < 3 or not later_ids:
        raise ValueError("exact fixed chronological fit and later rosters required")
    result = {"schema": "quantai-generated-reit-rate-report-v1", "input_sha256": hashlib.sha256(raw).hexdigest(),
              "scope": "Generated fiction only: fixed raw-unit, same-currency, gross paid distributions retained until end; no real REIT, index, tax, trade or causal rate inference.",
              "benchmark_id": doc["benchmark_id"], "rate_series_id": doc["rate_series_id"],
              "periods": reports,
              "rate_associations": {name: fit(name, *samples[name]) for name in all_series}}
    result["receipt_sha256"] = hashlib.sha256(json.dumps(result, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return result
