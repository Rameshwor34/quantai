"""Bounded fictional tax-lot disposal sensitivity; no actual tax or trade advice."""

from datetime import date
from fractions import Fraction
from itertools import product
from math import prod


def _int(x, minimum=0):
    if type(x) is not int or not minimum <= x <= 10**12:
        raise ValueError("expected bounded nonnegative integer")
    return x


def _date(x):
    d = date.fromisoformat(x)
    if d.isoformat() != x:
        raise ValueError("use canonical dates")
    return d


def tax_lot_review(payload):
    if (
        set(payload)
        != {
            "scope",
            "currency",
            "valuation_date",
            "lots",
            "sale_units",
            "sale_unit_price_minor",
            "sale_fee_minor",
            "short_rate_bps",
            "long_rate_bps",
            "long_holding_days",
        }
        or payload["scope"] != "fictional_tax_sensitivity"
    ):
        raise ValueError("unsupported scenario")
    if payload["currency"] not in ("USD", "EUR", "JPY"):
        raise ValueError("unsupported currency")
    asof = _date(payload["valuation_date"])
    units = _int(payload["sale_units"], 1)
    price = _int(payload["sale_unit_price_minor"], 1)
    fee = _int(payload["sale_fee_minor"])
    short_rate = _int(payload["short_rate_bps"])
    long_rate = _int(payload["long_rate_bps"])
    threshold = _int(payload["long_holding_days"], 1)
    if max(short_rate, long_rate) > 10000 or fee >= price * units:
        raise ValueError("invalid rates or net proceeds")
    lots = payload["lots"]
    if not isinstance(lots, list) or not 1 <= len(lots) <= 8:
        raise ValueError("one to eight lots required")
    admitted = []
    ids = set()
    for lot in lots:
        if set(lot) != {
            "id",
            "acquisition_date",
            "observed_date",
            "units",
            "cost_minor",
        }:
            raise ValueError("unsupported lot")
        ident = lot["id"]
        if not isinstance(ident, str) or not ident or ident in ids:
            raise ValueError("duplicate or invalid identity")
        acquired = _date(lot["acquisition_date"])
        observed = _date(lot["observed_date"])
        if not acquired <= observed < asof:
            raise ValueError("noncausal lot observation")
        n = _int(lot["units"], 1)
        cost = _int(lot["cost_minor"])
        ids.add(ident)
        days = (asof - acquired).days
        admitted.append(
            (
                ident,
                acquired,
                n,
                Fraction(cost, n),
                short_rate if days < threshold else long_rate,
            )
        )
    admitted.sort()
    if units > sum(lot[2] for lot in admitted):
        raise ValueError("insufficient units")
    sizes = [range(min(units, lot[2]) + 1) for lot in admitted]
    candidate_bound = prod(len(x) for x in sizes)
    if candidate_bound > 50000:
        return {
            "state": "withheld_complexity_limit",
            "candidate_bound": candidate_bound,
        }
    proceeds = Fraction(price * units - fee)
    net_per_unit = proceeds / units

    def evaluate(alloc):
        assigned = sum((n * lot[3] for n, lot in zip(alloc, admitted)), Fraction())
        gains = [n * (net_per_unit - lot[3]) for n, lot in zip(alloc, admitted)]
        tax = sum(
            (max(g, Fraction()) * lot[4] / 10000 for g, lot in zip(gains, admitted)),
            Fraction(),
        )
        return {
            "allocation": {lot[0]: n for n, lot in zip(alloc, admitted)},
            "allocated_basis_minor": str(assigned),
            "net_proceeds_minor": str(proceeds),
            "gain_minor": str(proceeds - assigned),
            "positive_gain_only_charge_minor": str(tax),
            "after_charge_proceeds_minor": str(proceeds - tax),
            "remaining_basis_minor": str(
                sum(lot[2] * lot[3] for lot in admitted) - assigned
            ),
        }

    def greedy(order):
        remaining = units
        alloc = [0] * len(admitted)
        for i in order:
            alloc[i] = min(admitted[i][2], remaining)
            remaining -= alloc[i]
        return tuple(alloc)

    oldest = greedy(
        sorted(range(len(admitted)), key=lambda i: (admitted[i][1], admitted[i][0]))
    )
    highest = greedy(
        sorted(range(len(admitted)), key=lambda i: (-admitted[i][3], admitted[i][0]))
    )
    feasible = 0
    best = None
    for alloc in product(*sizes):
        if sum(alloc) != units:
            continue
        feasible += 1
        result = evaluate(alloc)
        key = (Fraction(result["positive_gain_only_charge_minor"]), alloc)
        if best is None or key < best[0]:
            best = (key, result)
    return {
        "state": "conditional_fictional_sensitivity",
        "candidate_bound": candidate_bound,
        "feasible_allocations": feasible,
        "rate_rule": "positive gain separately by lot; no loss credit/netting, settlement or legal tax treatment",
        "oldest_first": evaluate(oldest),
        "highest_basis_first": evaluate(highest),
        "min_declared_charge": best[1],
    }
