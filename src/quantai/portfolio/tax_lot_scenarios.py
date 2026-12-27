"""Fictional stated-basis overlay on native exact B19 integer-lot candidates.

No actual tax rules, tax advice, order generation or financial recommendation.
For fixed sale quantities compare two declared lot-selection conventions and,
only within a small exhaustive set, the minimum stipulated model tax debit.
Recompute portfolio NAV, free-cash and weights once, after a hypothetical
immediate cash debit, rather than treating unsettled sales as available cash.
"""

from __future__ import annotations

import hashlib
from fractions import Fraction
from itertools import product

from quantai.multicurrency.model import array, bounded_int, clock, fields, rational, sha, strict_json, symbol
from quantai.portfolio.lot_rebalance import BPS, MAX_NAV, MAX_UNITS, _admit, _ledger, _receipt

SCHEMA = "quantai-tax-lot-scenario-v1"
MAX_EXACT = 2048


def _admit_overlay(case, spec, raw):
    model = _admit(case)
    fields(
        spec,
        {
            "schema",
            "classification",
            "rebalance_case_file_sha256",
            "opening_state_receipt_sha256",
            "decision_at",
            "currency",
            "inventory_scope",
            "max_exact_allocations",
            "lots",
            "tax_profiles",
            "candidates",
        },
    )
    if (
        spec["schema"] != SCHEMA
        or spec["classification"] != "fictional_stated_basis_only"
        or spec["inventory_scope"] != "complete_fictional_stated_basis"
        or case["data_scope"] != "stipulated_model_scenario"
    ):
        raise ValueError("complete fictional stated-basis inventory and rebalance scenario required")
    if spec["rebalance_case_file_sha256"] != hashlib.sha256(raw).hexdigest():
        raise ValueError("exact rebalance input byte pin differs")
    for k in ("opening_state_receipt_sha256", "decision_at", "currency"):
        if spec[k] != case[k]:
            raise ValueError(f"tax inventory does not identify same rebalance {k}")
    decision = clock(case["decision_at"])
    bounded_int(spec["max_exact_allocations"], "exact allocation count bound", 1, MAX_EXACT)
    names = model["names"]
    by_symbol = {k: [] for k in names}
    seen = set()
    for lot in array(spec["lots"], 32):
        fields(
            lot,
            {
                "id",
                "symbol",
                "units",
                "stated_adjusted_basis_minor",
                "acquired_at",
                "basis_observed_at",
                "basis_receipt_sha256",
            },
        )
        ident = symbol(lot["id"])
        if ident in seen or symbol(lot["symbol"]) not in by_symbol:
            raise ValueError("duplicate or unknown opening tax-lot identity")
        seen.add(ident)
        bounded_int(lot["units"], "opening lot units", 1, MAX_UNITS)
        bounded_int(
            lot["stated_adjusted_basis_minor"], "stated opening adjusted basis minor units", 0, MAX_NAV
        )
        acquired, basis = clock(lot["acquired_at"]), clock(lot["basis_observed_at"])
        if not acquired <= basis <= decision or acquired >= decision:
            raise ValueError("lot acquisition and adjusted-basis declaration must support opening decision")
        _receipt(lot["basis_receipt_sha256"], "stated adjusted basis")
        by_symbol[lot["symbol"]].append(lot)
    for a in model["assets"]:
        group = by_symbol[a["symbol"]]
        if sum(lot["units"] for lot in group) != a["opening_units"]:
            raise ValueError("complete lot inventory quantities must match exact B19 opening holdings")
        group.sort(key=lambda lot: lot["id"])
    seen.clear()
    for p in array(spec["tax_profiles"], 4, minimum=1):
        fields(
            p,
            {
                "id",
                "policy_observed_at",
                "holding_calendar_days_at_least",
                "short_gain_rate_bps",
                "long_gain_rate_bps",
                "loss_offset",
            },
        )
        k = symbol(p["id"])
        if k in seen or clock(p["policy_observed_at"]) >= decision:
            raise ValueError("unique strictly prior fictional rate policy required")
        seen.add(k)
        bounded_int(p["holding_calendar_days_at_least"], "declared UTC calendar-days cutoff", 0, 36525)
        for key in ("short_gain_rate_bps", "long_gain_rate_bps"):
            bounded_int(p[key], key, 0, BPS)
        if p["loss_offset"] not in ("none", "within_holding_bucket"):
            raise ValueError("only explicit no offset or same holding bucket offset supported")
    seen.clear()
    for i, c in enumerate(array(spec["candidates"], 8, minimum=1)):
        fields(c, {"id", "buy_lots", "sell_lots"})
        ident = symbol(c["id"])
        if ident in seen:
            raise ValueError("duplicate fixed rebalance candidate")
        seen.add(ident)
        for k in ("buy_lots", "sell_lots"):
            fields(c[k], set(names))
        for j, k in enumerate(names):
            buy = bounded_int(c["buy_lots"][k], "explicit buy lot count", 0, model["max_buys"][j])
            sell = bounded_int(c["sell_lots"][k], "explicit sell lot count", 0, model["max_sells"][j])
            if (buy and sell) or ((buy or sell) and max(buy, sell) < model["min_lots"][j]):
                raise ValueError("fixed candidate outside admitted direction or minimum trade envelope")
        if i == 0 and (ident != "HOLD" or any(c["buy_lots"].values()) or any(c["sell_lots"].values())):
            raise ValueError("first candidate must be explicit no-trade HOLD")
    return model, by_symbol


def _greedy(groups, sell, policy):
    chosen = {}
    for name, group in groups.items():
        remaining = sell[name]
        if policy == "OLDEST_FIRST":
            ordered = sorted(group, key=lambda lot: (clock(lot["acquired_at"]), lot["id"]))
        else:
            ordered = sorted(
                group,
                key=lambda lot: (-Fraction(lot["stated_adjusted_basis_minor"], lot["units"]), lot["id"]),
            )
        for lot in ordered:
            taken = min(remaining, lot["units"])
            chosen[lot["id"]] = taken
            remaining -= taken
        if remaining:
            raise ArithmeticError("opening inventory insufficient for fixed admitted sale")
    return dict(sorted(chosen.items()))


def _group_splits(group, qty, limit):
    """Bounded exact integer composition, no unit-by-unit enumeration."""
    suffix = [0] * (len(group) + 1)
    for i in range(len(group) - 1, -1, -1):
        suffix[i] = suffix[i + 1] + group[i]["units"]
    results = []

    def visit(i, n, prefix):
        if len(results) > limit:
            return
        if i == len(group):
            if n != 0:
                raise ArithmeticError("enumerator produced an inconsistent allocation")
            results.append(tuple(prefix))
            return
        lo, hi = max(0, n - suffix[i + 1]), min(n, group[i]["units"])
        for taken in range(lo, hi + 1):
            visit(i + 1, n - taken, [*prefix, taken])
            if len(results) > limit:
                return

    visit(0, qty, [])
    return None if len(results) > limit else results


def _all_splits(groups, sell, limit):
    group_choices = []
    count = 1
    for name, lots in groups.items():
        splits = _group_splits(lots, sell[name], limit // count)
        if splits is None:
            return None, None
        if not splits:
            raise ArithmeticError("no allocation exists for admitted fixed sale")
        count *= len(splits)
        group_choices.append((lots, splits))
    # Product is bounded by the declared maximum; complete, never a prefix.
    return count, group_choices


def _allocations(group_choices):
    for choices in product(*(c[1] for c in group_choices)):
        values = {
            lot["id"]: amount
            for (lots, _), units in zip(group_choices, choices, strict=True)
            for lot, amount in zip(lots, units, strict=True)
        }
        yield dict(sorted(values.items()))


def _realization(case, ledger, groups, allocation, profile):
    decision = clock(case["decision_at"]).date()
    rows = {r["symbol"]: r for r in ledger["assets"]}
    details = []
    buckets = {
        k: {"gross_positive_gain": Fraction(0), "gross_loss_absolute": Fraction(0)} for k in ("short", "long")
    }
    total_basis = total_opening = total_kept = net = gain = Fraction(0)
    new_basis = 0
    hypothetical_new_lots = []
    for name, group in groups.items():
        trade = rows[name]
        qty = trade["sell_units"]
        if sum(allocation[lot["id"]] for lot in group) != qty:
            raise ArithmeticError("fixed sale quantity does not reconcile to allocated lot units")
        # B19 forbids same-instrument buys and sells. Allocate the explicit
        # sale fee and spread pro rata by disposed whole units, exactly.
        seller_net = trade["sell_principal_minor"] - trade["fee_minor"] - trade["spread_minor"] if qty else 0
        if qty and seller_net < 0:
            raise ArithmeticError("admitted sale cannot have negative net proceeds")
        allocated_net = Fraction(0)
        for lot in group:
            n = allocation[lot["id"]]
            if not 0 <= n <= lot["units"]:
                raise ArithmeticError("allocated lot exceeds stated inventory")
            basis = Fraction(lot["stated_adjusted_basis_minor"] * n, lot["units"])
            kept = lot["stated_adjusted_basis_minor"] - basis
            proceeds = Fraction(seller_net * n, qty) if qty else Fraction(0)
            result = proceeds - basis
            days = (decision - clock(lot["acquired_at"]).date()).days
            band = "long" if days >= profile["holding_calendar_days_at_least"] else "short"
            buckets[band]["gross_positive_gain"] += max(0, result)
            buckets[band]["gross_loss_absolute"] += max(0, -result)
            total_opening += lot["stated_adjusted_basis_minor"]
            total_basis += basis
            total_kept += kept
            allocated_net += proceeds
            gain += result
            details.append(
                {
                    "lot_id": lot["id"],
                    "symbol": name,
                    "opening_units": lot["units"],
                    "disposed_units": n,
                    "remaining_units": lot["units"] - n,
                    "acquired_at": lot["acquired_at"],
                    "basis_observed_at": lot["basis_observed_at"],
                    "basis_receipt_sha256": lot["basis_receipt_sha256"],
                    "utc_calendar_holding_days": days,
                    "stipulated_holding_bucket": band,
                    "disposed_stated_basis_minor": rational(basis),
                    "remaining_stated_basis_minor": rational(kept),
                    "allocated_net_proceeds_minor": rational(proceeds),
                    "realized_model_gain_minor": rational(result),
                }
            )
        if allocated_net != seller_net:
            raise ArithmeticError("exact sale fee/net allocation does not reconcile")
        net += allocated_net
        if (
            sum(lot["units"] - allocation[lot["id"]] for lot in group) + trade["buy_units"]
            != trade["closing_units"]
        ):
            raise ArithmeticError("closing inventory does not reconcile to native B19 units")
        if trade["buy_units"]:
            amount = trade["buy_principal_minor"] + trade["fee_minor"] + trade["spread_minor"]
            new_basis += amount
            hypothetical_new_lots.append(
                {
                    "symbol": name,
                    "modeled_purchase_units": trade["buy_units"],
                    "modeled_purchase_at": case["decision_at"],
                    "hypothetical_stated_basis_minor": amount,
                    "actual_acquisition_or_tax_basis_claimed": False,
                }
            )
    if total_opening != total_basis + total_kept or gain != net - total_basis:
        raise ArithmeticError("exact opening basis or realized model gain bridge fails")
    tax = Fraction(0)
    bucket_rows = {}
    for band, value in buckets.items():
        gross, loss = value["gross_positive_gain"], value["gross_loss_absolute"]
        taxable = max(0, gross - loss) if profile["loss_offset"] == "within_holding_bucket" else gross
        rate = profile[f"{band}_gain_rate_bps"]
        charge = taxable * Fraction(rate, BPS)
        tax += charge
        bucket_rows[band] = {
            "gross_positive_gain_minor": rational(gross),
            "gross_loss_absolute_minor": rational(loss),
            "taxable_gain_minor": rational(taxable),
            "stipulated_rate_bps": rate,
            "unrounded_tax_minor": rational(charge),
        }
    debit = -(-tax.numerator // tax.denominator)
    if not debit - 1 < tax <= debit and tax != 0:
        raise ArithmeticError("aggregate modeled tax debit rounding differs")
    return {
        "disposed_units_by_lot": allocation,
        "lot_details": details,
        "holding_buckets": bucket_rows,
        "opening_stated_basis_minor": rational(total_opening),
        "disposed_stated_basis_minor": rational(total_basis),
        "remaining_stated_opening_basis_minor": rational(total_kept),
        "new_hypothetical_purchase_basis_minor": new_basis,
        "new_hypothetical_purchase_lots": hypothetical_new_lots,
        "exact_units_basis_and_proceeds_conservation": True,
        "closing_stated_plus_hypothetical_basis_minor": rational(total_kept + new_basis),
        "net_disposal_proceeds_minor": rational(net),
        "realized_model_gain_minor": rational(gain),
        "unrounded_scenario_tax_minor": rational(tax),
        "modeled_tax_debit_minor": debit,
    }


def _after_tax(case, ledger, debit):
    # Deliberately a same-point hypothetical debit from free cash alone.
    # Recognition does not assert any real tax due date or settlement.
    free = ledger["closing_free_cash_minor"] - debit
    pending = ledger["closing_unsettled_minor"]
    nav = ledger["postcost_nav_minor"] - debit
    if nav != free + pending + sum(r["closing_mark_value_minor"] for r in ledger["assets"]):
        raise ArithmeticError("exact post-scenario tax cash/NAV bridge differs")
    violations = []
    if free < 0:
        violations.append("post-tax free cash deficit; unsettled is not spendable")
    if nav <= 0:
        violations.append("post-tax equity is nonpositive")
    if nav > 0:
        if free * BPS < case["min_free_cash_weight_bps"] * nav:
            violations.append("post-tax free cash floor breached")
        for a, r in zip(case["assets"], ledger["assets"], strict=True):
            value = r["closing_mark_value_minor"]
            if not a["min_weight_bps"] * nav <= value * BPS <= a["max_weight_bps"] * nav:
                violations.append(f"{a['symbol']}: post-tax asset weight outside box")
    distance = objective = None
    if case["target_asset_weight_bps"] is not None and nav > 0:
        deviation = sum(
            abs(r["closing_mark_value_minor"] * BPS - case["target_asset_weight_bps"][r["symbol"]] * nav)
            for r in ledger["assets"]
        )
        deviation += abs((free + pending) * BPS - case["target_cash_weight_bps"] * nav)
        distance = rational(Fraction(deviation, 2 * nav * BPS))
        objective = deviation + case["tracking_cost_penalty_bps"] * (ledger["total_cost_minor"] + debit)
    terminal = None
    if not violations:
        terminal = {}
        for scenario in case["scenarios"]:
            sid = scenario["id"]
            expected = ledger["scenarios"][sid]
            value = (
                nav * BPS
                + expected["modeled_asset_pnl_minor_x10000"]
                + free * scenario["free_cash_return_bps"]
            )
            if value != expected["terminal_nav_minor_x10000"] - debit * (
                BPS + scenario["free_cash_return_bps"]
            ):
                raise ArithmeticError("fixed quantity post-tax scenario bridge failed")
            terminal[sid] = value
    return {
        "feasible": not violations,
        "violations": violations,
        "post_tax_nav_minor": nav,
        "free_cash_minor": free,
        "unsettled_minor": pending,
        "cash_deficit_minor": max(0, -free),
        "post_tax_asset_weights": {
            r["symbol"]: rational(Fraction(r["closing_mark_value_minor"], nav)) for r in ledger["assets"]
        }
        if nav > 0
        else None,
        "post_tax_free_cash_weight": rational(Fraction(free, nav)) if nav > 0 else None,
        "post_tax_total_cash_weight": rational(Fraction(free + pending, nav)) if nav > 0 else None,
        "half_l1_post_tax_weight_deviation": distance,
        "stipulated_tracking_cost_and_tax_objective_minor_x10000": objective,
        "terminal_nav_minor_x10000": terminal,
        "worst_terminal_nav_minor_x10000": min(terminal.values()) if terminal is not None else None,
        "future_scenario_returns_taxed": False,
        "scope": "current hypothetical disposal tax debit only; no future return or terminal liquidation tax inferred",
    }


def _evaluate(case, ledger, groups, allocation, profile, policy):
    r = _realization(case, ledger, groups, allocation, profile)
    return {
        "allocation_policy": policy,
        **r,
        "after_tax": _after_tax(case, ledger, r["modeled_tax_debit_minor"]),
    }


def _key(row):
    # Rank unrounded exact model liability first, even if two rounding
    # outcomes tie; stable lot-id order breaks only exact equality.
    tax = row["unrounded_scenario_tax_minor"]
    return Fraction(int(tax["numerator"]), int(tax["denominator"])), tuple(
        row["disposed_units_by_lot"].values()
    )


def _profile(case, ledger, groups, sale, policy, limit):
    alternatives = [
        _evaluate(case, ledger, groups, _greedy(groups, sale, k), policy, k)
        for k in ("OLDEST_FIRST", "HIGHEST_STATED_BASIS_FIRST")
    ]
    count, choices = _all_splits(groups, sale, limit)
    if choices is None:
        exact = {
            "status": "withheld_allocation_count_above_bound",
            "allocation_count": None,
            "minimum_modeled_tax_minor": None,
            "min_tax_allocation": None,
            "min_tax_feasible_allocation": None,
        }
    else:
        best = feasible_best = None
        checked = 0
        for allocation in _allocations(choices):
            checked += 1
            row = _evaluate(case, ledger, groups, allocation, policy, "EXHAUSTIVE_FIXED_VECTOR")
            if best is None or _key(row) < _key(best):
                best = row
            if row["after_tax"]["feasible"] and (feasible_best is None or _key(row) < _key(feasible_best)):
                feasible_best = row
        if checked != count or best is None or any(_key(best)[0] > _key(a)[0] for a in alternatives):
            raise ArithmeticError("exact complete allocation count or comparator optimality failed")
        exact = {
            "status": "complete_bounded_fixed_vector_search",
            "allocation_count": checked,
            "minimum_modeled_tax_minor": best["modeled_tax_debit_minor"],
            "min_tax_allocation": best,
            "min_tax_feasible_allocation": feasible_best,
        }
    return {
        "id": policy["id"],
        "stipulated_profile": policy,
        "alternatives": alternatives,
        "exact_search": exact,
    }


def _compare_reported_candidates(results, profiles, *, has_target):
    """Finite reported alternatives only; no broader allocation frontier."""
    out = []
    for profile in profiles:
        entries = []
        for c in results:
            p = next((v for v in c["tax_profiles"] if v["id"] == profile["id"]), None)
            if p is None:
                continue
            alternatives = list(p["alternatives"])
            best = p["exact_search"]["min_tax_allocation"]
            feasible_best = p["exact_search"]["min_tax_feasible_allocation"]
            if best is not None:
                alternatives.append(best)
            if feasible_best is not None and feasible_best != best:
                alternatives.append({**feasible_best, "allocation_policy": "EXHAUSTIVE_FEASIBLE_MIN_TAX"})
            for a in alternatives:
                post = a["after_tax"]
                pre = c["pre_tax_ledger"]["worst_terminal_nav_minor_x10000"]
                entries.append(
                    {
                        "candidate_id": c["id"],
                        "allocation_policy": a["allocation_policy"],
                        "disposed_units_by_lot": a["disposed_units_by_lot"],
                        "modeled_tax_debit_minor": a["modeled_tax_debit_minor"],
                        "pre_tax_worst_terminal_nav_minor_x10000": pre,
                        "post_tax_worst_terminal_nav_minor_x10000": post["worst_terminal_nav_minor_x10000"],
                        "post_tax_half_l1_weight_deviation": post["half_l1_post_tax_weight_deviation"],
                        "feasible": post["feasible"],
                        "non_dominated_among_reported_feasible": None,
                    }
                )
        feasible = [v for v in entries if v["feasible"]]

        def key(v):
            components = (v["modeled_tax_debit_minor"], -v["post_tax_worst_terminal_nav_minor_x10000"])
            if has_target:
                x = v["post_tax_half_l1_weight_deviation"]
                components += (Fraction(int(x["numerator"]), int(x["denominator"])),)
            return components

        keys = [key(v) for v in feasible]
        for i, (v, a) in enumerate(zip(feasible, keys, strict=True)):
            v["non_dominated_among_reported_feasible"] = not any(
                i != j
                and all(x <= y for x, y in zip(b, a, strict=True))
                and any(x < y for x, y in zip(b, a, strict=True))
                for j, b in enumerate(keys)
            )
        out.append(
            {
                "profile_id": profile["id"],
                "scope": "reported feasible fixed vectors and reported lot alternatives only; duplicates can tie, no global frontier or recommended trade",
                "comparison_dimensions": ["minimize_model_tax", "maximize_worst_stipulated_terminal_nav"]
                + (["minimize_post_tax_half_l1_target_distance"] if has_target else []),
                "alternatives": entries,
            }
        )
    return out


def audit(case_raw: bytes, spec_raw: bytes):
    case = strict_json(case_raw)
    spec = strict_json(spec_raw)
    model, groups = _admit_overlay(case, spec, case_raw)
    results = []
    for c in spec["candidates"]:
        buys = [c["buy_lots"][k] for k in model["names"]]
        sells = [c["sell_lots"][k] for k in model["names"]]
        ledger = _ledger(case, model, buys, sells)
        sale = {a["symbol"]: a["sell_units"] for a in ledger["assets"]}
        profiles = (
            [
                _profile(case, ledger, groups, sale, p, spec["max_exact_allocations"])
                for p in spec["tax_profiles"]
            ]
            if ledger["feasible"]
            else []
        )
        results.append(
            {
                "id": c["id"],
                "pre_tax_ledger": ledger,
                "tax_profiles": profiles,
                "status": "fixed_vector_review" if ledger["feasible"] else "withheld_pre_tax_infeasible",
            }
        )
    body = {
        "schema": "quantai-tax-lot-scenario-receipt-v1",
        "scope": "Fictional stated adjusted basis and fixed candidate vectors; not tax advice, actual tax rules, investment recommendations or order generation.",
        "rebalance_case_file_sha256": hashlib.sha256(case_raw).hexdigest(),
        "tax_scenario_file_sha256": hashlib.sha256(spec_raw).hexdigest(),
        "opening_state_receipt_sha256": spec["opening_state_receipt_sha256"],
        "decision_at": case["decision_at"],
        "currency": case["currency"],
        "minor_digits": case["minor_digits"],
        "max_exact_allocations": spec["max_exact_allocations"],
        "candidates": results,
        "finite_reported_candidate_comparisons": _compare_reported_candidates(
            results, spec["tax_profiles"], has_target=case["target_asset_weight_bps"] is not None
        ),
        "limitations": [
            "Caller-stated fictional adjusted basis is not independently established or adjusted by corporate actions here.",
            "Holding-day cutoff and gain rates are stipulated scenarios, not any jurisdiction's law; UTC calendar-date difference only.",
            "Loss offset is none or within the same holding bucket only; no cross-bucket offset, refund, carryforward, wash sale, tax lot election or legal determination.",
            "Round total nonnegative model tax once upward to a whole minor unit. Hypothetical immediate debit only from free cash; not a payment or real due date.",
            "Purchase basis is stipulated marked principal plus modeled buy fee/spread; no real after-tax basis or return claimed.",
            "Terminal NAV comparisons reflect only the current stipulated disposal debit, not taxes on modeled subsequent returns or future liquidation.",
            "Only pre-tax feasible supplied fixed vectors are reviewed, no global allocation optimization or preferred actual trades. Bounded exhaustive search minimizes model tax for the same fixed quantities only.",
        ],
        "actual_trade_tax_payment_or_recommendation": False,
    }
    return {**body, "receipt_sha256": sha(body)}
