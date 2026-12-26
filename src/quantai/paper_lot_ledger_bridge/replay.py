"""Independent native lot and fill reconciliation with generated-only exact event parity."""
from __future__ import annotations

import hashlib
import re
from fractions import Fraction

from quantai.paper.journal import read_bounded
from quantai.paper_stock_lot_evidence.model import load_fixture
from quantai.paper_stock_lot_evidence.review import study as lot_study
from quantai.quote_stream.model import (
    canonical,
    choice,
    clock,
    exact_fields,
    identifier,
    rational,
    sha,
    strict_json,
)
from quantai.research.executed_fill_intake import MAX_SOURCE_BYTES, reconcile

MAX_BYTES=128*1024
PIN=re.compile(r"[0-9a-f]{64}\Z")


def load_inputs(plan_path,plan_pin,lot_path,ledger_path):
    raw=read_bounded(plan_path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=plan_pin:
        raise ValueError("independent plan pin differs")
    plan=strict_json(raw,maximum=MAX_BYTES)
    exact_fields(plan,{"schema","mode","lot_fixture_sha256","fill_fixture_sha256","scope","review_id"})
    choice(plan["schema"],{"quantai.generated-lot-ledger-bridge.plan.v1"},"schema")
    choice(plan["mode"],{"fictional-native-schema-parity-only"},"mode")
    for key in ("lot_fixture_sha256","fill_fixture_sha256"):
        if type(plan[key]) is not str or not PIN.fullmatch(plan[key]):
            raise ValueError("independent fixture pin required")
    identifier(plan["scope"])
    identifier(plan["review_id"])
    if not plan["scope"].startswith("generated-") or raw!=canonical(plan)+b"\n":
        raise ValueError("canonical fictional scope plan required")
    lot=load_fixture(lot_path,plan["lot_fixture_sha256"])
    ledger=read_bounded(ledger_path,MAX_SOURCE_BYTES)
    if hashlib.sha256(ledger).hexdigest()!=plan["fill_fixture_sha256"]:
        raise ValueError("independent generated ledger digest differs")
    return plan,plan_pin,lot,ledger


def _lot_events(lot,review,scope):
    result={}
    conflict=False
    for r in lot["events"][:review["through_ordinal"]]:
        if r["kind"] not in {"acquisition","disposal"} or r["scope"]!=scope["id"]:
            continue
        k=r["id"]
        normalized={"timestamp_ns":clock(r["source_at"])[0],"signed_units":r["units"] if r["kind"]=="acquisition" else -r["units"],
                    "gross_minor":r["gross_minor"],"fee_minor":r["fee_minor"]}
        if k in result and result[k]!=normalized:
            conflict=True
        else:
            result[k]=normalized
    return result,conflict


def _fill_events(fill,scope):
    result={}
    scale=10**scope["minor_units"]
    for r in fill["fills"]:
        q=Fraction(r["signed_quantity"])
        gross=abs(q)*Fraction(r["price"])*scale
        fee=Fraction(r["fee"])*scale
        result[r["fill_id"]]={"timestamp_ns":clock(r["timestamp"])[0],"signed_units":q,
                              "gross_minor":gross,"fee_minor":fee}
    return result


def _frac(r):
    return Fraction(int(r["numerator"]),int(r["denominator"]))


def study(plan,plan_pin,lot,ledger):
    if (hashlib.sha256(canonical(plan)+b"\n").hexdigest()!=plan_pin
            or hashlib.sha256(canonical(lot)+b"\n").hexdigest()!=plan["lot_fixture_sha256"]):
        raise ValueError("independent canonical plan or lot pin differs")
    # These two native validations are both independently recomputed. Their source formats
    # have different clocks, units, and meanings; neither aggregate implies event parity.
    lot_result=lot_study(lot,plan["lot_fixture_sha256"])
    fill_result=reconcile(ledger,expected_source_sha256=plan["fill_fixture_sha256"])
    fill=strict_json(ledger,maximum=MAX_SOURCE_BYTES)
    if len(lot["scopes"])!=1 or lot["scopes"][0]["id"]!=plan["scope"]:
        raise ValueError("exactly one generated lot scope required")
    scope=lot["scopes"][0]
    review=next((r for r in lot["reviews"] if r["id"]==plan["review_id"]),None)
    if review is None:
        raise ValueError("unknown named lot review")
    lot_review=next(r for r in lot_result["reviews"] if r["id"]==plan["review_id"])["scopes"][0]
    compatible=(fill["currency"]==scope["currency"] and fill["instruments"]==[scope["symbol"]]
                and clock(fill["opening"]["timestamp"])[0]==clock(scope["starts_at"])[0]
                and clock(fill["closing"]["timestamp"])[0]==clock(review["at"])[0]
                and Fraction(fill["opening"]["inventory"][scope["symbol"]])==0)
    body={"schema":"quantai.generated-lot-ledger-bridge.receipt.v1","mode":"offline-fictional-source-parity-only",
          "plan_sha256":plan_pin,"lot_fixture_sha256":plan["lot_fixture_sha256"],"fill_fixture_sha256":plan["fill_fixture_sha256"],
          "lot_native_body_sha256":lot_result["receipt_sha256"],"fill_native_body_sha256":fill_result["body_sha256"],
          "scope_compatible":compatible,"native_snapshot_status":fill_result["status"],
          "lot_review_complete":lot_review["complete_lot_reconciliation"],"event_comparison":None,"cash_cost_bridge":None,
          "cross_reconciliation":"withheld","actual_financial_account_verified":False,"trade_or_lot_selection_performed":False}
    if not compatible:
        return {**body,"receipt_sha256":sha(body)}
    left,conflict=_lot_events(lot,review,scope)
    right=_fill_events(fill,scope)
    overlap=set(left)&set(right)
    fields=("timestamp_ns","signed_units","gross_minor","fee_minor")
    differences={k:sum(left[id][k]!=right[id][k] for id in overlap) for k in fields}
    unsupported=sum(any(row[k].denominator!=1 for k in ("signed_units","gross_minor","fee_minor")) for row in right.values())
    exact=not conflict and set(left)==set(right) and not any(differences.values()) and unsupported==0
    body["event_comparison"]={"lot_only":len(set(left)-set(right)),"fill_only":len(set(right)-set(left)),
                              "shared":len(overlap),"field_mismatch_counts":differences,
                              "unrepresentable_fill_count":unsupported,"lot_identity_conflict":conflict,"exact":exact}
    if exact and lot_review["complete_lot_reconciliation"] and fill_result["status"]=="matched_declared_snapshots":
        t=lot_review["totals"]
        scale=10**scope["minor_units"]
        opening=Fraction(fill_result["cash"]["opening"])*scale
        ending=Fraction(fill_result["cash"]["computed_closing"])*scale
        net_cash=ending-opening
        realized=_frac(t["net_less_disposed_cost_minor"])
        kept=_frac(t["remaining_cost_minor"])
        if (net_cash!=t["net_proceeds_minor"]-t["original_acquisition_cost_minor"]
                or net_cash!=realized-kept or Fraction(fill["closing"]["inventory"][scope["symbol"]])!=t["remaining_units"]):
            raise ArithmeticError("independent exact lots/fills cash-cost bridge failed")
        body["cash_cost_bridge"]={"currency":scope["currency"],"minor_units":scope["minor_units"],
                                  "cash_change_minor":rational(net_cash),"net_less_disposed_cost_minor":rational(realized),
                                  "remaining_acquisition_cost_minor":rational(kept),"remaining_units":t["remaining_units"],
                                  "cash_change_equals_difference_less_remaining_cost":True}
        body["cross_reconciliation"]="matched_generated_scope"
    return {**body,"receipt_sha256":sha(body)}


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_BYTES:
        raise ValueError("receipt exceeds bound")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact lot-ledger recomputation differs")
    return strict_json(raw,maximum=MAX_BYTES)
