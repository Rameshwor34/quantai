"""Recompose only notices/payments observed at each review; never infer settlement."""
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction

from quantai.paper_tiered_fee_parity.review import study as fee_study
from quantai.quote_stream.model import canonical, clock, sha

from .model import parse_fixture

ACTIONS={"split","dividend","unknown_action"}


def rational(v):
    return {"numerator":v.numerator,"denominator":v.denominator}


def economic(e):
    return {k:v for k,v in e.items() if k!="observed_at"}


def evaluate_window(data,w):
    at=clock(w["at"])[0]
    observed=[e for e in data["events"] if clock(e["observed_at"])[0]<=at]
    by={}
    conflicting=set()
    counts=Counter()
    for e in observed:
        k=e["id"]
        if k in by:
            if economic(e)==economic(by[k]):
                counts["idempotent_notice_or_payment_redelivery"]+=1
            else:
                conflicting.add(k)
                counts["conflicting_event_identity"]+=1
        else:
            by[k]=e
    # Exact economic timestamps govern the known as-of actions, while observed
    # timestamps govern admission to this review. No later source row is used.
    timeline=[]
    for k,e in by.items():
        if k in conflicting:
            continue
        when=clock(e["record_at"] if e["kind"]=="dividend" else
                   e["effective_at"] if e["kind"] in ACTIONS else e["paid_at"])[0]
        if when<=at:
            timeline.append((when,k,e))
        else:
            counts["known_future_action_not_applied"]+=1
    # Equal economic times for same symbol or an action's own payment are
    # ambiguous under this deliberately small profile; do not invent ordering.
    by_time=Counter((when,e.get("symbol",e.get("action_id"))) for when,k,e in timeline)
    ambiguous={(when,k) for when,k,e in timeline if by_time[(when,e.get("symbol",e.get("action_id")))]>1}
    units=dict(data["opening"]["units"])
    cash=data["opening"]["cash_cents"]
    rights={}
    dividends={}
    paid=set()
    accepted_payment_ids=set()
    known_actions={}
    split_witness=[]
    unknown=bool(conflicting or ambiguous)
    for when,k,e in sorted(timeline,key=lambda v:(v[0],v[1])):
        kind=e["kind"]
        if (when,k) in ambiguous:
            counts["ambiguous_same_time_operation"]+=1
            unknown=True
            continue
        if kind=="unknown_action":
            counts["unsupported_action_unknown"]+=1
            unknown=True
        elif kind=="split":
            symbol=e["symbol"]
            # A further split with unresolved fractional entitlement cannot
            # be composed without an explicit treatment rule.
            if any(r["symbol"]==symbol for r in rights.values()):
                counts["split_with_unresolved_fraction_unknown"]+=1
                unknown=True
                continue
            before=units[symbol]
            exact=Fraction(before*e["numerator"],e["denominator"])
            whole=exact.numerator//exact.denominator
            if whole>100000000:
                raise ValueError("generated adjusted whole units exceed bound")
            fraction=exact-whole
            units[symbol]=whole
            if fraction:
                rights[k]={"symbol":symbol,"fraction":fraction}
            if Fraction(whole)+fraction!=exact:
                raise ArithmeticError("split share conservation differs")
            known_actions[k]=e
            split_witness.append({"symbol":symbol,"before_units":before,"exact_post_units":rational(exact),
                                  "whole_post_units":whole,"fraction_right":rational(fraction)})
            counts["split_applied_to_generated_whole_units"]+=1
        elif kind=="dividend":
            symbol=e["symbol"]
            if any(r["symbol"]==symbol for r in rights.values()):
                counts["dividend_with_unresolved_fraction_unknown"]+=1
                unknown=True
                continue
            amount=units[symbol]*e["cents_per_unit"]
            dividends[k]={"symbol":symbol,"record_units":units[symbol],"amount_cents":amount,
                          "scheduled_pay_at":clock(e["scheduled_pay_at"])[1]}
            known_actions[k]=e
            counts["explicit_record_entitlement_calculated"]+=1
        else:
            action=e["action_id"]
            origin=known_actions.get(action)
            expected_kind="split" if kind=="cash_in_lieu" else "dividend"
            # Payment is a separate explicit claim, not automatic on scheduled date.
            if (origin is None or origin["kind"]!=expected_kind or action in paid
                    or clock(origin["observed_at"])[0]>clock(e["observed_at"])[0]):
                counts["unmatched_or_repeat_payment_unknown"]+=1
                unknown=True
                continue
            action_when=clock(origin["effective_at"] if expected_kind=="split" else origin["record_at"])[0]
            if when<=action_when:
                counts["payment_not_strictly_after_entitlement_unknown"]+=1
                unknown=True
                continue
            if kind=="cash_in_lieu":
                r=rights.get(action)
                if r is None or r["fraction"]!=Fraction(e["fraction_numerator"],e["fraction_denominator"]):
                    counts["fraction_payment_scope_discrepancy"]+=1
                    unknown=True
                    continue
                del rights[action]
            else:
                r=dividends.get(action)
                if (r is None or r["amount_cents"]!=e["amount_cents"]
                        or when<clock(origin["scheduled_pay_at"])[0]):
                    counts["dividend_payment_amount_or_clock_discrepancy"]+=1
                    unknown=True
                    continue
                del dividends[action]
            paid.add(action)
            accepted_payment_ids.add(k)
            cash+=e["amount_cents"]
            counts[kind+"_explicitly_observed"]+=1
    overdue=sum(clock(v["scheduled_pay_at"])[0]<=at for v in dividends.values())
    if cash!=data["opening"]["cash_cents"]+sum(by[k]["amount_cents"] for k in accepted_payment_ids):
        raise ArithmeticError("explicit payment cash conservation differs")
    complete=(w["action_coverage"]==w["payment_coverage"]=="complete_generated_scope" and not unknown and not rights and not overdue)
    # Diagnostic values are claims observed here, not validated actual
    # positions/cash or an inferred mark after the action.
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"observed_prefix_rows":len(observed),
            "observed_prefix_sha256":sha(observed),"coverage":{"action":w["action_coverage"],"payment":w["payment_coverage"]},
            "outcome_counts":dict(sorted(counts.items())),"split_witness":split_witness,
            "observed_whole_units_diagnostic":dict(sorted(units.items())),
            "explicit_cash_credits_diagnostic_cents":cash-data["opening"]["cash_cents"],
            "unresolved_fractional_rights":[{"symbol":v["symbol"],"fraction_units":rational(v["fraction"])}
                                           for k,v in sorted(rights.items())],
            "unpaid_dividend_entitlements":[{**v,"payment_due_at_review":clock(v["scheduled_pay_at"])[0]<=at}
                                           for k,v in sorted(dividends.items())],
            "unpaid_due_dividend_count":overdue,"explicit_payment_cash_conservation":True,
            "conditional_generated_whole_unit_cash_ledger":None if not complete else {"cash_cents":cash,"whole_units":dict(sorted(units.items()))},
            "adjusted_nav_cents":None,"actual_settlement_inferred":False}


def study(data,fixture_pin,fee_data,fee_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin or data["source_fee_fixture_sha256"]!=fee_pin:
        raise ValueError("independent notice or source fee fixture differs")
    source=fee_study(fee_data,fee_pin)
    if source["receipt_sha256"]!=data["source_fee_receipt_sha256"]:
        raise ValueError("independently recomputed source fee witness differs")
    tier=next((r for r in source["fee_scenarios"] if r["scenario_id"]=="tiered"),None)
    opening=data["opening"]
    if (tier is None or not tier["fee_aware_same_fill_feasible"] or tier["fee_aware_ledger"] is None
            or tier["fee_aware_ledger"]["cash_cents"]!=opening["cash_cents"]
            or tier["fee_aware_ledger"]["holdings_source_units"]!=opening["units"]
            or clock(opening["at"])[0]<=max(clock(r["at"])[0] for r in fee_data["events"])):
        raise ValueError("opening generated settlement assumption does not match exact earlier fixed-fill witness")
    windows=[evaluate_window(data,w) for w in data["reviews"]]
    body={"schema":"quantai.generated-action-entitlement.receipt.v1","scope":"generated post-trade corporate-action review; no actual settlement",
          "fixture_file_sha256":fixture_pin,"source_fee_fixture_sha256":fee_pin,"source_fee_receipt_sha256":source["receipt_sha256"],
          "opening_settlement_assumption_matches_fixed_fill_witness":True,"opening_is_actual_settlement":False,
          "windows":windows,"adjusted_price_or_cash_in_lieu_rate_inferred":False,"actual_execution_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
