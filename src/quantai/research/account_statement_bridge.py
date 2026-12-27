"""Private, broker-neutral cross-export reconciliation of spot cash/settlement claims.

No orders, market prices, account access, actual authority, NAV, or return calculation.
This joins independently pinned statement snapshots, executions and activities; it is
not an order or settlement simulator and never manufactures a missing cash movement.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from fractions import Fraction

from quantai.multicurrency.model import array, code
from quantai.quote_stream.model import bounded_int, clock, exact_fields, identifier, sha, strict_json

SCHEMA = "quantai.statement-bridge-manifest.v1"
ROLES = {"opening", "closing", "fills", "activity"}
MAX_BYTES = 1024 * 1024
MAX_AMOUNT = 10**18
_PIN = re.compile(r"[0-9a-f]{64}\Z")
OBLIGATION = {"fill_id", "instrument", "side", "quantity_atomic", "price_minor_per_major",
              "gross_minor", "fee_minor", "trade_at", "due_at"}
ACTIVITY = {"event_id", "sequence", "kind", "source_at", "observed_at", "reference", "instrument",
            "cash_delta_minor", "units_delta_atomic", "reserved_cash_delta_minor", "reserved_units_delta_atomic",
            "prior_fee_minor", "revised_fee_minor"}


def _t(value):
    return clock(value)[0]


def _n(value, name, signed=False):
    return bounded_int(value, name, -MAX_AMOUNT if signed else 0, MAX_AMOUNT)


def _positive(value, name):
    n = _n(value, name)
    if n == 0:
        raise ValueError(f"zero {name}")
    return n


def _pin(value):
    if type(value) is not str or not _PIN.fullmatch(value):
        raise ValueError("independent lowercase SHA-256 pin required")
    return value


def _scope(value):
    if value not in ("complete_declared", "partial_declared"):
        raise ValueError("explicit source coverage declaration required")
    return value


def _manifest(raw, expected):
    if hashlib.sha256(raw).hexdigest() != _pin(expected):
        raise ValueError("manifest pin mismatch")
    m = strict_json(raw, maximum=MAX_BYTES)
    exact_fields(m, {"schema", "mode", "account", "currency", "minor_digits", "opened_at", "closed_at",
                     "review_at", "instruments", "sources", "rights_review_sha256", "reservation_scope"})
    if m["schema"] != SCHEMA or m["mode"] not in ("generated_fixture", "caller_declared_local_research"):
        raise ValueError("unsupported private statement bridge scope")
    if m["mode"] == "generated_fixture":
        if m["rights_review_sha256"] is not None:
            raise ValueError("generated fixture must not claim external rights")
    else:
        _pin(m["rights_review_sha256"])
    if m["reservation_scope"] != "declared_nonoverlapping_pending_trade_obligations":
        raise ValueError("reservation scope must explicitly exclude pending trade obligations")
    identifier(m["account"])
    code(m["currency"])
    bounded_int(m["minor_digits"], "currency minor precision", 0, 6)
    start, end, review = (_t(m[k]) for k in ("opened_at", "closed_at", "review_at"))
    if not start < end <= review:
        raise ValueError("invalid statement and review window")
    instruments = {}
    for row in array(m["instruments"], 128, minimum=1):
        exact_fields(row, {"id", "quantity_digits"})
        instrument = identifier(row["id"])
        if instrument in instruments:
            raise ValueError("duplicate instrument")
        instruments[instrument] = bounded_int(row["quantity_digits"], "atomic precision", 0, 12)
    roles, identities, pins = {}, set(), set()
    for row in array(m["sources"], 4, minimum=4):
        exact_fields(row, {"role", "source_id", "sha256"})
        r, ident, pin = row["role"], identifier(row["source_id"]), _pin(row["sha256"])
        if r not in ROLES or r in roles or ident in identities or pin in pins:
            raise ValueError("require four role-distinct files, source declarations and byte pins")
        roles[r] = row
        identities.add(ident)
        pins.add(pin)
    if set(roles) != ROLES:
        raise ValueError("missing independent source role")
    return m, instruments, roles, start, end, review


def _load_sources(m, roles, raw_sources, review):
    exact_fields(raw_sources, ROLES)
    result = {}
    for role in sorted(ROLES):
        raw = raw_sources[role]
        if type(raw) is not bytes or hashlib.sha256(raw).hexdigest() != roles[role]["sha256"]:
            raise ValueError("source file pin mismatch")
        doc = strict_json(raw, maximum=MAX_BYTES)
        common = {"schema", "role", "source_id", "account", "currency", "captured_at", "coverage"}
        extra = ({"as_of", "settled_cash_minor", "settled_units", "reserved_cash_minor", "reserved_units", "pending"}
                 if role in ("opening", "closing") else {"from_at", "through_at", "rows"})
        exact_fields(doc, common | extra)
        if (doc["schema"] != ("quantai.statement-snapshot.v1" if role in ("opening", "closing") else
                              "quantai.statement-" + role + "-export.v1") or
                doc["role"] != role or doc["source_id"] != roles[role]["source_id"] or
                doc["account"] != m["account"] or doc["currency"] != m["currency"]):
            raise ValueError("source schema, role, account, denomination or source identity mismatch")
        if _t(doc["captured_at"]) > review:
            raise ValueError("source capture not available at review")
        _scope(doc["coverage"])
        result[role] = doc
    return result


def _obligation(row, instruments):
    if row["instrument"] not in instruments or row["side"] not in ("buy", "sell"):
        raise ValueError("unsupported instrument or trade side")
    identifier(row["fill_id"])
    quantity = _positive(row["quantity_atomic"], "trade quantity")
    price = _positive(row["price_minor_per_major"], "unit price")
    gross = _positive(row["gross_minor"], "trade gross")
    _n(row["fee_minor"], "original fee")
    when, due = _t(row["trade_at"]), _t(row["due_at"])
    if due < when:
        raise ValueError("due precedes trade")
    # Exact product: a broker rounded/fractional minor amount needs a separate declared policy.
    trade = {key: row[key] for key in OBLIGATION}
    trade["trade_at"], trade["due_at"] = clock(row["trade_at"])[1], clock(row["due_at"])[1]
    return trade, Fraction(quantity * price, 10**instruments[row["instrument"]]) == gross


def _snapshot(doc, instruments, when):
    if _t(doc["as_of"]) != when or _t(doc["captured_at"]) < when:
        raise ValueError("snapshot as-of/capture clock mismatches declared boundary")
    for k in ("settled_units", "reserved_units"):
        exact_fields(doc[k], instruments)
        for amount in doc[k].values():
            _n(amount, k)
    pending = {}
    for row in array(doc["pending"], 512):
        exact_fields(row, OBLIGATION)
        trade, matches = _obligation(row, instruments)
        fid = trade["fill_id"]
        if not matches or _t(trade["trade_at"]) > when or fid in pending:
            raise ValueError("snapshot has invalid, duplicate or future carried obligation")
        pending[fid] = trade
    snapshot = {"cash": _n(doc["settled_cash_minor"], "settled cash"), "units": dict(doc["settled_units"]),
                "reserved_cash": _n(doc["reserved_cash_minor"], "reserved cash"),
                "reserved_units": dict(doc["reserved_units"]), "pending": pending}
    if any(v < 0 for v in _economic(snapshot, instruments)[1].values()):
        raise ValueError("unsupported negative economic inventory in declared snapshot")
    return snapshot


def _stream(doc, start, end, role, instruments):
    captured = _t(doc["captured_at"])
    if _t(doc["from_at"]) != start or _t(doc["through_at"]) != end or captured < end:
        raise ValueError("export window/capture mismatch")
    out, seen_ids = [], set()
    previous = start
    for sequence, row in enumerate(array(doc["rows"], 4096), 1):
        exact_fields(row, OBLIGATION | {"sequence", "observed_at"} if role == "fills" else ACTIVITY)
        if type(row["sequence"]) is not int or row["sequence"] != sequence:
            raise ValueError("source sequence not contiguous")
        event = _t(row["trade_at"] if role == "fills" else row["source_at"])
        observed = _t(row["observed_at"])
        identity = identifier(row["fill_id"] if role == "fills" else row["event_id"])
        if identity in seen_ids or not start < event <= end or not previous <= event <= observed <= captured:
            raise ValueError("duplicate, missing chronology or out-of-window event")
        seen_ids.add(identity)
        previous = event
        if role == "fills":
            trade, matches = _obligation(row, instruments)
            out.append((event, sequence, role, trade, matches))
        else:
            if row["reference"] is not None:
                identifier(row["reference"])
            if row["instrument"] is not None and row["instrument"] not in instruments:
                raise ValueError("activity instrument not declared")
            for k in ("cash_delta_minor", "units_delta_atomic", "reserved_cash_delta_minor",
                      "reserved_units_delta_atomic"):
                _n(row[k], k, signed=True)
            for k in ("prior_fee_minor", "revised_fee_minor"):
                if row[k] is not None:
                    _n(row[k], k)
            out.append((event, sequence, role, row, True))
    return out


def _obligation_delta(trade):
    sign = 1 if trade["side"] == "buy" else -1
    return -sign * trade["gross_minor"] - trade["fee_minor"], sign * trade["quantity_atomic"]


def _pending_views(pending, instruments):
    payable = receivable = 0
    buy, sell = dict.fromkeys(instruments, 0), dict.fromkeys(instruments, 0)
    for row in pending.values():
        cash, units = _obligation_delta(row)
        payable += max(0, -cash)
        receivable += max(0, cash)
        (buy if units > 0 else sell)[row["instrument"]] += abs(units)
    return payable, receivable, buy, sell


def _economic(state, instruments):
    payable, receivable, buy, sell = _pending_views(state["pending"], instruments)
    return (state["cash"] - payable + receivable,
            {i: state["units"][i] + buy[i] - sell[i] for i in instruments})


def _view(state, instruments):
    payable, receivable, buy, sell = _pending_views(state["pending"], instruments)
    economic_cash, economic_units = _economic(state, instruments)
    free = state["cash"] - payable - state["reserved_cash"]
    return {"settled_cash_minor": state["cash"], "pending_payable_minor": payable,
            "pending_receivable_minor": receivable, "declared_nonoverlap_reserved_cash_minor": state["reserved_cash"],
            "economic_cash_minor": economic_cash, "conditional_cash_after_payable_reserve_minor": free,
            "conditional_cash_shortfall_minor": max(0, -free),
            "instrument_balances": [
                {"instrument_ref_sha256": sha(i), "settled_atomic": state["units"][i],
                 "pending_receive_atomic": buy[i], "pending_deliver_atomic": sell[i],
                 "reserved_atomic": state["reserved_units"][i], "economic_atomic": economic_units[i],
                 "conditional_uncommitted_settled_atomic": state["units"][i] - sell[i] - state["reserved_units"][i]}
                for i in sorted(instruments)]}


def _replay(start, instruments, events, end):
    issues, counts = [], Counter()
    state = {**start, "units": dict(start["units"]), "reserved_units": dict(start["reserved_units"]),
             "pending": dict(start["pending"])}
    trade_book = dict(state["pending"])
    settled, settlements, adjusted = {}, {}, set()
    fees, fee_clocks, reversal_clocks = {}, {}, {}
    initial_cash, initial_units = _economic(state, instruments)
    expected_cash, expected_units = initial_cash, initial_units.copy()
    market_cash = external_cash = expense_income_cash = adjustment_cash = 0
    buy_principal = sell_principal = original_new_fees = deposits = withdrawals = 0

    def issue(kind, owner, ref, severity="blocking", **detail):
        issues.append({"code": kind, "owner_role": owner, "severity": severity,
                       "reference_sha256": None if ref is None else sha(ref), **detail})

    # Cross-source same-time events do not have a declared global sequence.
    roles_by_clock = {}
    for when, _, role, _, _ in events:
        roles_by_clock.setdefault(when, set()).add(role)
    ambiguous = {t for t, roles in roles_by_clock.items() if len(roles) > 1}
    for when, _, role, row, matches in sorted(events, key=lambda x: (x[0], x[1], x[2])):
        if when in ambiguous:
            issue("cross_source_same_clock_order_unknown", "source_data_operator",
                  row.get("fill_id", row.get("event_id")))
            continue
        if role == "fills":
            fid, inst = row["fill_id"], row["instrument"]
            if fid in trade_book or not matches:
                detail = {} if fid in trade_book else {
                    "computed_principal_minor": str(Fraction(row["quantity_atomic"] * row["price_minor_per_major"], 10**instruments[inst])),
                    "declared_principal_minor": row["gross_minor"]}
                issue("duplicate_carried_fill" if fid in trade_book else "fill_principal_mismatch", "execution_reviewer", fid, **detail)
                continue
            cash, units = _obligation_delta(row)
            if expected_units[inst] + units < 0:
                issue("unsupported_negative_economic_inventory", "execution_reviewer", fid)
                continue
            trade_book[fid] = state["pending"][fid] = row
            expected_cash += cash
            expected_units[inst] += units
            market_cash += cash
            original_new_fees += row["fee_minor"]
            if row["side"] == "buy":
                buy_principal += row["gross_minor"]
            else:
                sell_principal += row["gross_minor"]
            counts["new_fills"] += 1
            continue

        eid, kind, ref, inst = row["event_id"], row["kind"], row["reference"], row["instrument"]
        cash, units = row["cash_delta_minor"], row["units_delta_atomic"]
        rc, ru = row["reserved_cash_delta_minor"], row["reserved_units_delta_atomic"]
        old_fee, new_fee = row["prior_fee_minor"], row["revised_fee_minor"]
        observed = _t(row["observed_at"])

        def reject(reason, owner, event_id=eid):
            issue(reason, owner, event_id)

        if kind in ("settlement", "reverse_settlement"):
            if rc or ru or old_fee is not None or new_fee is not None or ref is None:
                reject("invalid_settlement_fields", "settlement_reviewer")
                continue
            if kind == "settlement":
                trade = state["pending"].get(ref)
                prior = reversal_clocks.get(ref)
                if (trade is None or when <= _t(trade["trade_at"]) or inst != trade["instrument"] or
                        (cash, units) != _obligation_delta(trade) or
                        prior is not None and (when <= prior[0] or observed <= prior[1])):
                    detail = {}
                    if trade is not None:
                        expected_leg = _obligation_delta(trade)
                        detail = {"cash_difference_minor": cash - expected_leg[0],
                                  "unit_difference_atomic": units - expected_leg[1]}
                    issue("unmatched_or_wrong_settlement_leg", "settlement_reviewer", eid, **detail)
                    continue
                fid = ref
            else:
                previous = settlements.get(ref)
                if previous is None:
                    reject("unmatched_settlement_reversal_or_fee_adjusted", "settlement_reviewer")
                    continue
                fid, prior_event, prior_obs = previous
                if settled.get(fid) != ref or fid in adjusted or when <= prior_event or observed <= prior_obs:
                    reject("unmatched_settlement_reversal_or_fee_adjusted", "settlement_reviewer")
                    continue
                trade = trade_book[fid]
                delta = _obligation_delta(trade)
                if inst != trade["instrument"] or (cash, units) != (-delta[0], -delta[1]):
                    reject("wrong_full_settlement_reversal", "settlement_reviewer")
                    continue
            if state["cash"] + cash < 0 or state["units"][inst] + units < 0:
                reject("infeasible_settled_cash_or_inventory", "settlement_reviewer")
                continue
            state["cash"] += cash
            state["units"][inst] += units
            if kind == "settlement":
                del state["pending"][fid]
                settlements[eid] = (fid, when, observed)
                settled[fid] = eid
                fees[fid] = trade["fee_minor"]
                fee_clocks[fid] = (when, observed)
                counts["matched_settlements"] += 1
                counts["settled_late" if when > _t(trade["due_at"]) else "settled_early" if when < _t(trade["due_at"]) else "settled_on_due"] += 1
            else:
                del settled[fid]
                reversal_clocks[fid] = (when, observed)
                state["pending"][fid] = trade
                counts["explicit_full_settlement_reversals"] += 1
            continue

        if kind == "fee_adjustment":
            if (ref not in settled or inst is not None or units or rc or ru or
                    when <= fee_clocks[ref][0] or observed <= fee_clocks[ref][1] or
                    old_fee != fees[ref] or new_fee is None or old_fee == new_fee or cash != old_fee - new_fee or
                    state["cash"] + cash < 0):
                reject("unsupported_or_mismatched_fee_adjustment", "accounting_reviewer")
                continue
            state["cash"] += cash
            fees[ref] = new_fee
            fee_clocks[ref] = (when, observed)
            adjusted.add(ref)
            expected_cash += cash
            adjustment_cash += cash
            counts["explicit_fee_adjustments"] += 1
            continue

        if kind in ("reserve_cash", "reserve_units"):
            valid = (ref is None and not cash and not units and old_fee is None and new_fee is None and
                     ((kind == "reserve_cash" and inst is None and rc and not ru and state["reserved_cash"] + rc >= 0) or
                      (kind == "reserve_units" and inst in instruments and ru and not rc and state["reserved_units"][inst] + ru >= 0)))
            if not valid:
                reject("invalid_reservation_change", "funding_ops_reviewer")
                continue
            state["reserved_cash"] += rc
            if inst is not None:
                state["reserved_units"][inst] += ru
            counts["explicit_reservation_changes"] += 1
            continue

        signs = {"deposit": 1, "withdrawal": -1, "cash_income": 1, "cash_interest": 1, "other_cash_fee": -1}
        if kind in signs:
            if (ref is not None or inst is not None or units or rc or ru or old_fee is not None or new_fee is not None or
                    signs[kind] * cash <= 0 or state["cash"] + cash < 0):
                reject("unsupported_or_infeasible_nontrade_cash", "funding_ops_reviewer")
                continue
            state["cash"] += cash
            expected_cash += cash
            if kind in ("deposit", "withdrawal"):
                external_cash += cash
                if kind == "deposit":
                    deposits += cash
                else:
                    withdrawals -= cash
            else:
                expense_income_cash += cash
            counts[kind] += 1
            continue

        reject("unsupported_activity_or_unresolved_correction", "accounting_reviewer")

    actual_cash, actual_units = _economic(state, instruments)
    if actual_cash != expected_cash or actual_units != expected_units:
        raise ArithmeticError("admitted economic flow reconciliation failed")
    for fid, trade in state["pending"].items():
        if _t(trade["due_at"]) < end:
            issue("unsettled_past_declared_due", "settlement_reviewer", fid, severity="warning")
    return state, issues, counts, {"opening_economic_cash_minor": initial_cash,
                                  "new_execution_buy_principal_minor": buy_principal,
                                  "new_execution_sell_principal_minor": sell_principal,
                                  "new_execution_original_fees_minor": original_new_fees,
                                  "new_execution_obligations_net_minor": market_cash,
                                  "external_deposits_minor": deposits, "external_withdrawals_minor": withdrawals,
                                  "external_cash_net_minor": external_cash,
                                  "other_explicit_cash_income_expense_net_minor": expense_income_cash,
                                  "explicit_fee_adjustment_net_minor": adjustment_cash,
                                  "reconstructed_economic_cash_minor": actual_cash,
                                  "economic_cash_identity_error_minor": 0,
                                  "economic_units_conservation": True}


def _compare(computed, declared, instruments, issues):
    match = True
    for field in ("cash", "reserved_cash"):
        delta = computed[field] - declared[field]
        if delta:
            match = False
            issues.append({"code": "closing_" + field + "_difference", "owner_role": "statement_reviewer",
                           "severity": "blocking", "reference_sha256": None, "computed_minus_declared_minor": delta})
    for field in ("units", "reserved_units"):
        for inst in instruments:
            delta = computed[field][inst] - declared[field][inst]
            if delta:
                match = False
                issues.append({"code": "closing_" + field + "_difference", "owner_role": "statement_reviewer",
                               "severity": "blocking", "reference_sha256": sha(inst), "computed_minus_declared_atomic": delta})
    for fid in sorted(set(computed["pending"]) | set(declared["pending"])):
        a, b = computed["pending"].get(fid), declared["pending"].get(fid)
        if a != b:
            match = False
            issue = ("missing_declared_pending" if b is None else "unreconstructed_declared_pending" if a is None else
                     "pending_obligation_terms_difference")
            issues.append({"code": issue, "owner_role": "settlement_reviewer", "severity": "blocking",
                           "reference_sha256": sha(fid)})
    return match


def reconcile_statement_exports(manifest_bytes, raw_sources, *, expected_manifest_sha256):
    m, instruments, roles, start, end, review = _manifest(manifest_bytes, expected_manifest_sha256)
    sources = _load_sources(m, roles, raw_sources, review)
    opening, closing = _snapshot(sources["opening"], instruments, start), _snapshot(sources["closing"], instruments, end)
    events = (_stream(sources["fills"], start, end, "fills", instruments) +
              _stream(sources["activity"], start, end, "activity", instruments))
    reconstructed, issues, counts, bridge = _replay(opening, instruments, events, end)
    matched = _compare(reconstructed, closing, instruments, issues)
    for role, doc in sources.items():
        if doc["coverage"] != "complete_declared":
            issues.append({"code": "source_coverage_partial", "owner_role": "source_data_operator", "severity": "blocking",
                           "reference_sha256": None, "role": role})
    modeled = _view(reconstructed, instruments)
    if modeled["conditional_cash_shortfall_minor"] or any(v["conditional_uncommitted_settled_atomic"] < 0 for v in modeled["instrument_balances"]):
        issues.append({"code": "conditional_payable_reservation_shortfall", "owner_role": "funding_ops_reviewer",
                       "severity": "warning", "reference_sha256": None})
    valid = matched and not any(v["severity"] == "blocking" for v in issues)
    # Even a matched complete declaration isn't externally proved. Do not promote to buying power.
    return {"schema": "quantai.statement-bridge-report.v1", "mode": m["mode"], "currency": m["currency"],
            "minor_digits": m["minor_digits"], "manifest_sha256": expected_manifest_sha256,
            "window": {k: m[k] for k in ("opened_at", "closed_at", "review_at")},
            "source_receipts": [{"role": role, "sha256": roles[role]["sha256"],
                                 "captured_at": sources[role]["captured_at"], "coverage": sources[role]["coverage"]}
                                for role in sorted(ROLES)],
            "status": "matched_declared_complete_sources" if valid else "withheld_incomplete_or_discrepant",
            "snapshot_comparison_matched_on_admitted_arithmetic": matched,
            "complete_conditional_reconciliation": modeled if valid else None,
            "admitted_diagnostic_only": modeled, "opening": _view(opening, instruments),
            "closing_declared": _view(closing, instruments), "admitted_economic_bridge": bridge,
            "coverage_counts": dict(counts), "exceptions": issues,
            "limits": {"verified_actual_account": False, "actual_buying_power": None, "actual_reservations": None,
                       "actual_profit": None, "actual_data_rights_verified": False,
                       "coverage": "four independently pinned normalized exports; source declarations not independently authenticated",
                       "scope": "single account/currency, spot long-only, exact minor units; no FX, loans, derivatives or tax lots",
                       "reservations": "explicit claimed changes, declared nonoverlap with pending obligations, no inferred order release",
                       "corrections": "exact supplied full settlement reversal/rebook or separate postsettlement fee delta; other notices withheld",
                       "availability": "payables and reserved subtracted; receivables not usable; no actual account permission or enforceability",
                       "privacy": "private descriptive financial information; hashed identifiers are not anonymization; no external publication"}}
