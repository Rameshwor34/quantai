"""Recompose only notices/payments observed at each review; never infer settlement."""
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction

from quantai.paper_tiered_fee_parity.review import study as fee_study
from quantai.quote_stream.model import canonical, clock, sha

from .model import V2, V3, parse_fixture

ACTIONS={"split","dividend","unknown_action","conversion","unknown_exit","rights_notice"}


def rational(v):
    return {"numerator":v.numerator,"denominator":v.denominator}


def economic(e):
    return {k:v for k,v in e.items() if k!="observed_at"}


def evaluate_window(data,w):
    at=clock(w["at"])[0]
    v2=data["schema"] in {V2,V3}
    v3=data["schema"]==V3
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
        when=clock(e["record_at"] if e["kind"] in {"dividend","rights_notice"} else
                   e["effective_at"] if e["kind"] in ACTIONS else
                   e["resolved_at"] if e["kind"]=="rights_resolution" else e["paid_at"])[0]
        if when<=at:
            timeline.append((when,k,e))
        else:
            counts["known_future_action_not_applied"]+=1
    # Equal economic times for same symbol or an action's own payment are
    # ambiguous under this deliberately small profile; do not invent ordering.
    by_time=Counter((when,e.get("symbol",e.get("action_id"))) for when,k,e in timeline)
    ambiguous={(when,k) for when,k,e in timeline if by_time[(when,e.get("symbol",e.get("action_id")))]>1}
    if v2:
        # A reorganization affects both source and successor. Equal-time
        # operations touching either are withheld, including settlement.
        touched={}
        key_counts=Counter()
        for when,k,e in timeline:
            origin=by.get(e.get("action_id"),{})
            symbols={x for x in (e.get("symbol"),e.get("successor_symbol"),e.get("subscription_symbol"),origin.get("symbol"),origin.get("successor_symbol"),origin.get("subscription_symbol")) if x is not None}
            touched[when,k]=symbols
            key_counts.update((when,symbol) for symbol in symbols)
        ambiguous|={(when,k) for (when,k),symbols in touched.items() if any(key_counts[when,symbol]>1 for symbol in symbols)}
    units=dict(data["opening"]["units"])
    if v2:
        units.update(dict.fromkeys(data["new_symbols"],0))
    pending_conversion={}
    pending_rights={}
    rights_witness=[]
    rights_resolution_witness=[]
    untradeable={}
    unresolved_exits=set()
    consideration_witness=[]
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
        if v2 and kind in ACTIONS:
            # Do not invent ordering, ownership or distributions across a
            # pending reorganization or unresolved untradeable exit.
            symbols={v for v in (e.get("symbol"),e.get("successor_symbol"),e.get("subscription_symbol")) if v is not None}
            blocked_symbols=symbols & set(untradeable)
            # A distinct later effective final-distribution notice can
            # resolve an expressly unknown delisting, but not release cash.
            if kind=="conversion" and e["reason"]=="delisting_final_distribution" and e["symbol"] in unresolved_exits:
                blocked_symbols.discard(e["symbol"])
            if (blocked_symbols or any(symbols & {r["symbol"],r["successor_symbol"]} for r in pending_conversion.values())
                    or any(symbols & {r["symbol"],r["subscription_symbol"]} for r in pending_rights.values())):
                counts["action_with_unresolved_reorganization_unknown"]+=1
                unknown=True
                continue
        if kind=="rights_notice":
            symbol=e["symbol"]
            target=e["subscription_symbol"]
            if any(r["symbol"] in {symbol,target} for r in rights.values()):
                counts["rights_with_unresolved_split_fraction_unknown"]+=1
                unknown=True
                continue
            exact=Fraction(units[symbol]*e["rights_numerator"],e["rights_denominator"])
            whole=exact.numerator//exact.denominator
            if whole>100000000:
                raise ValueError("generated rights entitlement exceeds bound")
            fraction=exact-whole
            rights_witness.append({"action_id":k,"source_symbol":symbol,"subscription_symbol":target,"record_units":units[symbol],"right_type":e["right_type"],
                                   "exact_rights":rational(exact),"whole_rights":whole,"fraction":rational(fraction)})
            known_actions[k]=e
            if exact:
                pending_rights[k]={"symbol":symbol,"subscription_symbol":target,"whole":whole,"fraction":fraction,
                                   "shares_per_right":e["shares_per_right"],"price":e["subscription_cents_per_share"],
                                   "expiry":e["expires_at"],"right_type":e["right_type"]}
            counts["rights_entitlement_separate_from_stock"]+=1
        elif kind=="unknown_exit":
            untradeable[e["symbol"]]=units[e["symbol"]]
            counts["untradeable_exit_recovery_unknown"]+=1
            unresolved_exits.add(e["symbol"])
        elif kind=="conversion":
            symbol=e["symbol"]
            amount=e["units_exchanged"]
            before=units[symbol]
            if (amount>before or (e["reason"]=="delisting_final_distribution" and amount!=before)
                    or any(r["symbol"] in {symbol,e["successor_symbol"]} for r in rights.values())):
                counts["conversion_exchanged_units_or_fraction_scope_unknown"]+=1
                unknown=True
                continue
            exact=Fraction(amount*e["ratio_numerator"],e["ratio_denominator"])
            whole=exact.numerator//exact.denominator
            cash_due=amount*e["cash_cents_per_unit"]
            if whole>100000000 or cash_due>10**12:
                raise ValueError("conditional conversion entitlement exceeds bound")
            units[symbol]-=amount
            if units[symbol]+amount!=before or Fraction(whole)+(exact-whole)!=exact:
                raise ArithmeticError("conversion entitlement conservation failed")
            if e["reason"]=="delisting_final_distribution":
                untradeable[symbol]=0
                unresolved_exits.discard(symbol)
            known_actions[k]=e
            pending_conversion[k]={"symbol":symbol,"successor_symbol":e["successor_symbol"],"whole":whole,
                                   "fraction":exact-whole,"cash_cents":cash_due,"settlement":e["scheduled_settle_at"]}
            consideration_witness.append({"source_units_before":before,"source_units_exchanged":amount,
                                          "source_units_remaining":units[symbol],"whole_successor_due":whole,
                                          "fraction_due":rational(exact-whole),"cash_consideration_due_cents":cash_due})
            counts["conversion_entitlement_pending_separate_settlement"]+=1
        elif kind=="unknown_action":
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
        elif kind=="rights_resolution":
            action=e["action_id"]
            origin=known_actions.get(action)
            r=pending_rights.get(action)
            whole=e["resolved_whole_rights"]
            fraction=Fraction(e["fraction_numerator"],e["fraction_denominator"])
            credit,debit,shares=(e[k] for k in ("cash_credit_cents","cash_debit_cents","received_shares"))
            if (origin is None or origin["kind"]!="rights_notice" or r is None
                    or clock(origin["observed_at"])[0]>clock(e["observed_at"])[0]
                    or when<=clock(origin["record_at"])[0] or whole>r["whole"]
                    or (fraction and fraction!=r["fraction"]) or not (whole or fraction)):
                counts["rights_resolution_missing_or_excess_unknown"]+=1
                unknown=True
                continue
            expiry=clock(r["expiry"])[0]
            kind_resolution=e["outcome"]
            if kind_resolution=="exercise":
                expected_shares=whole*r["shares_per_right"]
                valid=(when<expiry and whole>0 and fraction==0 and shares==expected_shares
                       and debit==shares*r["price"] and not credit and cash>=debit)
            elif kind_resolution=="sale":
                valid=when<expiry and whole>0 and fraction==0 and not debit and not shares
            elif kind_resolution=="lapse":
                valid=when>=expiry and not credit and not debit and not shares
            else:  # Explicit cash in lieu, not a modeled rights price.
                valid=whole==0 and fraction>0 and not debit and not shares
            if not valid:
                counts["rights_resolution_terms_clock_or_cash_unknown"]+=1
                unknown=True
                continue
            before=Fraction(r["whole"])+r["fraction"]
            r["whole"]-=whole
            r["fraction"]-=fraction
            if Fraction(r["whole"])+r["fraction"]+whole+fraction!=before:
                raise ArithmeticError("rights conservation failed")
            units[r["subscription_symbol"]]+=shares
            if units[r["subscription_symbol"]]>100000000:
                raise ValueError("generated received subscription units exceed bound")
            cash+=credit-debit
            accepted_payment_ids.add(k)
            if not r["whole"] and not r["fraction"]:
                del pending_rights[action]
            rights_resolution_witness.append({"action_id":action,"outcome":kind_resolution,"whole_resolved":whole,
                                              "fraction_resolved":rational(fraction),"received_shares":shares,
                                              "cash_credit_cents":credit,"cash_debit_cents":debit})
            counts["rights_"+kind_resolution+"_explicitly_observed"]+=1
        elif kind=="conversion_settlement":
            action=e["action_id"]
            origin=known_actions.get(action)
            r=pending_conversion.get(action)
            if (origin is None or origin["kind"]!="conversion" or r is None or action in paid
                    or clock(origin["observed_at"])[0]>clock(e["observed_at"])[0]
                    or when<clock(r["settlement"])[0]
                    or e["received_whole_successor_units"]!=r["whole"]
                    or e["received_cash_consideration_cents"]!=r["cash_cents"]
                    or Fraction(e["fraction_numerator"],e["fraction_denominator"])!=r["fraction"]):
                counts["conversion_settlement_missing_or_mismatched_unknown"]+=1
                unknown=True
                continue
            if r["successor_symbol"] is not None:
                successor=r["successor_symbol"]
                units[successor]+=r["whole"]
                if units[successor]>100000000:
                    raise ValueError("settled successor units exceed bound")
            cash+=e["received_cash_consideration_cents"]+e["cash_in_lieu_cents"]
            del pending_conversion[action]
            paid.add(action)
            accepted_payment_ids.add(k)
            counts["conversion_settlement_explicitly_observed"]+=1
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
    def credited(e):
        if e["kind"]=="conversion_settlement":
            return e["received_cash_consideration_cents"]+e["cash_in_lieu_cents"]
        if e["kind"]=="rights_resolution":
            return e["cash_credit_cents"]
        return e["amount_cents"]
    explicit_credits=sum(credited(by[k]) for k in accepted_payment_ids)
    explicit_debits=sum(by[k].get("cash_debit_cents",0) for k in accepted_payment_ids)
    if cash!=data["opening"]["cash_cents"]+explicit_credits-explicit_debits:
        raise ArithmeticError("explicit payment cash conservation differs")
    complete=(w["action_coverage"]==w["payment_coverage"]=="complete_generated_scope" and not unknown and not rights and not overdue and not pending_conversion and not unresolved_exits and not pending_rights)
    # Diagnostic values are claims observed here, not validated actual
    # positions/cash or an inferred mark after the action.
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"observed_prefix_rows":len(observed),
            "observed_prefix_sha256":sha(observed),"coverage":{"action":w["action_coverage"],"payment":w["payment_coverage"]},
            "outcome_counts":dict(sorted(counts.items())),"split_witness":split_witness,
            "observed_whole_units_diagnostic":dict(sorted(units.items())),
            "explicit_cash_credits_diagnostic_cents":explicit_credits if v3 else cash-data["opening"]["cash_cents"],
            "unresolved_fractional_rights":[{"symbol":v["symbol"],"fraction_units":rational(v["fraction"])}
                                           for k,v in sorted(rights.items())],
            "unpaid_dividend_entitlements":[{**v,"payment_due_at_review":clock(v["scheduled_pay_at"])[0]<=at}
                                           for k,v in sorted(dividends.items())],
            "unpaid_due_dividend_count":overdue,"explicit_payment_cash_conservation":True,
            "conditional_generated_whole_unit_cash_ledger":None if not complete else {"cash_cents":cash,"whole_units":dict(sorted(units.items()))},
            "adjusted_nav_cents":None,"actual_settlement_inferred":False,
            **({"pending_conversion_entitlements":[{"symbol":r["symbol"],"successor_symbol":r["successor_symbol"],
                                                   "whole_successor_due":r["whole"],"fraction_due":rational(r["fraction"]),
                                                   "cash_consideration_due_cents":r["cash_cents"],
                                                   "settlement_due_at_review":clock(r["settlement"])[0]<=at}
                                                  for _,r in sorted(pending_conversion.items())],
                "conversion_entitlement_witness":consideration_witness,
                "untradeable_units_diagnostic":dict(sorted(untradeable.items())),
                "unresolved_exit_symbols":sorted(unresolved_exits)} if v2 else {}),
            **({"rights_entitlement_witness":rights_witness,
                "rights_resolution_witness":rights_resolution_witness,
                "pending_subscription_or_warrant_rights":[{"symbol":r["symbol"],"subscription_symbol":r["subscription_symbol"],
                                                         "right_type":r["right_type"],"whole_rights":r["whole"],
                                                         "fraction":rational(r["fraction"]),
                                                         "expiry_reached":clock(r["expiry"])[0]<=at}
                                                        for _,r in sorted(pending_rights.items())],
                "explicit_cash_debits_diagnostic_cents":explicit_debits,
                "net_cash_change_diagnostic_cents":cash-data["opening"]["cash_cents"]} if v3 else {})}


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
    body={"schema":"quantai.generated-action-entitlement.receipt.v3" if data["schema"]==V3 else "quantai.generated-action-entitlement.receipt.v2" if data["schema"]==V2 else "quantai.generated-action-entitlement.receipt.v1","scope":"generated post-trade corporate-action review; no actual settlement",
          "fixture_file_sha256":fixture_pin,"source_fee_fixture_sha256":fee_pin,"source_fee_receipt_sha256":source["receipt_sha256"],
          "opening_settlement_assumption_matches_fixed_fill_witness":True,"opening_is_actual_settlement":False,
          "windows":windows,"adjusted_price_or_cash_in_lieu_rate_inferred":False,"actual_execution_authorized":False,
          **({"new_successor_zero_opening_declared":True} if data["schema"] in {V2,V3} else {})}
    return {**body,"receipt_sha256":sha(body)}
