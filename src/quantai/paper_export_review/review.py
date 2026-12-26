"""Redacted structured triage of explicit discrepancies vs unknown evidence."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.multi_paper.schedule import schedule
from quantai.paper_export_audit.compare import _semantic, compare, expected_events
from quantai.paper_export_audit.lifecycle import reconstruct
from quantai.paper_export_audit.model import parse_export
from quantai.quote_stream.model import canonical, clock, sha

from .model import parse_plan, transform

# Severity is deterministic review priority, not actual financial loss.
RULES={
    "order_identity":"critical","lifecycle_state":"critical","instrument_or_side":"critical",
    "quantity_lots":"critical","principal_cents":"critical","cash_ledger":"critical",
    "quantity_ledger":"critical","holding_ledger":"critical","state_ledger":"critical",
    "fee_cents":"high","price_or_limit_cents":"high","source_clock":"high",
    "terminal_reason":"high","time_in_force":"high","fee_ledger":"high","principal_ledger":"critical",
    "unexpected_known_row":"critical","declared_horizon":"high",
    "missing_coverage":"unknown","invalid_export":"critical",
}
NUMERIC={"lots":"quantity_lots","gross_cents":"principal_cents","price_cents":"price_or_limit_cents",
         "limit_cents":"price_or_limit_cents","fee_cents":"fee_cents"}
TEXT={"symbol":"instrument_or_side","side":"instrument_or_side","tif":"time_in_force","reason":"terminal_reason"}


def _evidence(known,expected):
    issues=[]
    deltas={}
    for row in known:
        ordinal=row["sequence"]
        actual=_semantic(row)
        if ordinal>len(expected):
            issues.append((ordinal,"unexpected_known_row"))
            continue
        other=expected[ordinal-1]
        if actual["order_id"]!=other["order_id"]:
            # Comparing unrelated order prices/quantity would be fabricated.
            issues.append((ordinal,"order_identity"))
            continue
        if actual["kind"]!=other["kind"]:
            issues.append((ordinal,"lifecycle_state"))
            continue
        if actual["source_at"]!=other["source_at"]:
            issues.append((ordinal,"source_clock"))
            deltas.setdefault("source_clock_ns",[]).append(clock(actual["source_at"])[0]-clock(other["source_at"])[0])
        for field,category in NUMERIC.items():
            if field in actual and actual[field]!=other[field]:
                issues.append((ordinal,category))
                deltas.setdefault(field,[]).append(actual[field]-other[field])
        for field,category in TEXT.items():
            if field in actual and actual[field]!=other[field]:
                issues.append((ordinal,category))
    issue_rows=sorted(set(issues))
    groups=[]
    for category in sorted({c for _,c in issue_rows}):
        indexes=[i for i,c in issue_rows if c==category]
        groups.append({"category":category,"severity":RULES[category],"affected_rows":len(indexes),
                       "first_ordinal":min(indexes),"last_ordinal":max(indexes)})
    aggregate_deltas={field:{"signed_sum":sum(values),"absolute_sum":sum(abs(v) for v in values),
                             "max_absolute":max(abs(v) for v in values),"comparable_differing_fields":len(values)}
                      for field,values in sorted(deltas.items())}
    return groups,aggregate_deltas,len({i for i,_ in issue_rows})


def _ledger(known,baseline):
    if known is None:
        return None,()
    money={"cash_cents":"cash_ledger","fees_cents":"fee_ledger","principal_buy_cents":"principal_ledger",
           "principal_sell_cents":"principal_ledger"}
    quantity=("requested_lots","accepted_lots","executed_lots","rejected_lots","unacknowledged_lots",
              "closed_unfilled_lots","open_accepted_unfilled_lots")
    delta={k:known[k]-baseline[k] for k in (*money,*quantity)}
    categories={v for k,v in money.items() if delta[k]}
    if any(delta[k] for k in quantity):
        categories.add("quantity_ledger")
    if set(known["holdings_lots"])!=set(baseline["holdings_lots"]):
        raise ArithmeticError("portfolio scope differs")
    differences=[known["holdings_lots"][k]-baseline["holdings_lots"][k] for k in known["holdings_lots"]]
    if any(differences):
        categories.add("holding_ledger")
    states=set(known["order_states"])|set(baseline["order_states"])
    state_delta={k:known["order_states"].get(k,0)-baseline["order_states"].get(k,0) for k in sorted(states)}
    if any(state_delta.values()):
        categories.add("state_ledger")
    return {"aggregate_signed_deltas":delta,
            "holdings_changed_instrument_count":sum(v!=0 for v in differences),
            "holdings_absolute_lots_difference":sum(abs(v) for v in differences),
            "state_count_signed_deltas":state_delta},tuple(sorted(categories))


def review_case(data,inputs,expected,baseline):
    # Identity/source pins were verified by the baseline; altered input
    # examples are explicit local transformations, not trusted as authentic.
    validation_stage="schema_or_field"
    try:
        parse_export(data)
        validation_stage="lifecycle_or_sequence"
        audit,known=reconstruct(data)
        validation_stage="source_comparison"
        receipt=compare(data,*inputs)
    except ValueError:
        # No raw exception text/IDs/values; invalid input is not evidence of a
        # comparable discrepancy in a real or simulated financial ledger.
        return {"status":"hold_for_invalid_export","structural_validation":"failed","validation_stage":validation_stage,
                "known_comparable_discrepancy":None,"complete_coverage":None,
                "severity_counts":{"critical":1},"findings":[{"category":"invalid_export",
                "severity":"critical","affected_rows":None,"first_ordinal":None,"last_ordinal":None}],
                "observed_delta_summary":None,"complete_ledger_deltas":None,"auto_repair_performed":False}
    groups,deltas,affected=_evidence(known,expected)
    ledger,ledger_categories=_ledger(audit["full_export_totals"],baseline)
    for category in ledger_categories:
        groups.append({"category":category,"severity":RULES[category],
                       "affected_rows":None,"first_ordinal":None,"last_ordinal":None})
    if not receipt["comparison"]["declared_horizon_matches"]:
        groups.append({"category":"declared_horizon","severity":RULES["declared_horizon"],
                       "affected_rows":None,"first_ordinal":None,"last_ordinal":None})
    discrepancy=bool(groups)
    unknown=not audit["coverage_complete"]
    if unknown:
        groups.append({"category":"missing_coverage","severity":"unknown","affected_rows":None,
                       "first_ordinal":audit["first_missing_sequence"],"last_ordinal":None})
    status=("hold_for_discrepancy_and_missing" if discrepancy and unknown else
            "hold_for_discrepancy" if discrepancy else "hold_for_missing_evidence" if unknown else "clear_exact")
    if (status=="clear_exact")!=(receipt["comparison"]["status"]=="exact_complete_match"):
        raise ArithmeticError("review semantic and native comparator disagreement")
    return {"status":status,"structural_validation":"passed","known_comparable_discrepancy":discrepancy,
            "complete_coverage":not unknown,"findings":groups,
            "severity_counts":dict(sorted(Counter(v["severity"] for v in groups).items())),
            "known_discrepant_row_count":affected,"known_prefix_rows":len(known),
            "quarantined_after_gap_rows":audit["quarantined_after_gap_rows"],
            "expected_lifecycle_rows":len(expected),"observed_delta_summary":deltas,
            "complete_ledger_deltas":ledger,"import_receipt_sha256":receipt["receipt_sha256"],
            "redacted_known_semantic_trace_sha256":receipt["comparison"]["known_export_semantic_trace_sha256"],
            "auto_repair_performed":False}


def study(plan,data,signals,quotes,signal_pin,quote_pin,paper_pin,export_pin):
    parse_plan(plan)
    pins=(plan["signal_file_sha256"],plan["quote_file_sha256"],
          plan["expected_paper_receipt_sha256"],plan["export_file_sha256"])
    if pins!=(signal_pin,quote_pin,paper_pin,export_pin):
        raise ValueError("independent review pins differ")
    # In-memory content must also match the canonical pinned file.
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=export_pin:
        raise ValueError("review source export content differs")
    inputs=(signals,quotes,signal_pin,quote_pin,paper_pin)
    base=compare(data,*inputs)
    if base["comparison"]["status"]!="exact_complete_match":
        raise ValueError("declared baseline is not exact independently verified export")
    expected=expected_events(schedule(signals,quotes))
    results=[]
    original=sha(data)
    for case in plan["cases"]:
        altered=transform(data,case)
        result=review_case(altered,inputs,expected,base["export_audit"]["full_export_totals"])
        results.append({"case_id":case["case_id"],"transformed_export_sha256":sha(altered),
                        "declared_patch_count":len(case["patches"]),"declared_drop_count":len(case["drop_sequences"]),
                        **result})
    if sha(data)!=original:
        raise ArithmeticError("baseline source mutated")
    body={"schema":"quantai.paper-export-review.receipt.v1",
          "scope":"Fixed local synthetic discrepancy review only; no broker, market, account, actual trade, auto repair or operational escalation.",
          "plan_sha256":sha(plan),"export_file_sha256":export_pin,"signal_file_sha256":signal_pin,
          "quote_file_sha256":quote_pin,"expected_paper_receipt_sha256":paper_pin,
          "baseline_import_receipt_sha256":base["receipt_sha256"],"native_semantic_trace_sha256":sha(expected),
          "severity_policy":RULES,"severity_is_review_priority_not_financial_loss":True,
          "redaction":"aggregate counts and deltas, ordinal bounds and trace digests; no event/order IDs, symbols, raw clock values or field-level source values",
          "case_count":len(results),"baseline_unchanged":True,"cases":results}
    return {**body,"receipt_sha256":sha(body)}
