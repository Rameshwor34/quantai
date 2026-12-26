"""Exact independent source replay, prefix recovery and aggregate receipt."""
from __future__ import annotations

import hashlib

from quantai.multi_paper.replay import load_pair
from quantai.paper.journal import read_bounded
from quantai.paper_export_audit.compare import compare
from quantai.paper_export_audit.model import load_export
from quantai.quote_stream.model import canonical, sha, strict_json

from .model import load_plan, parse_plan
from .simulator import Sandbox

MAX_RECEIPT=128*1024


def load_inputs(plan_path,plan_pin,export_path,export_pin,signals_path,signals_pin,quotes_path,quotes_pin,paper_pin):
    plan=load_plan(plan_path,plan_pin)
    if (plan["export_file_sha256"],plan["signal_file_sha256"],plan["quote_file_sha256"],
            plan["expected_paper_receipt_sha256"])!=(export_pin,signals_pin,quotes_pin,paper_pin):
        raise ValueError("independent input pins differ from in-memory plan")
    export=load_export(export_path,export_pin)
    s,q=load_pair(signals_path,signals_pin,quotes_path,quotes_pin)
    return plan,export,s,q,signals_pin,quotes_pin,paper_pin,export_pin


def replay(export,frames):
    transport=Sandbox(export)
    for frame in frames:
        transport.apply(frame)
    return transport


def study(plan,export,signals,quotes,signal_pin,quote_pin,paper_pin,export_pin):
    parse_plan(plan)
    if (plan["signal_file_sha256"],plan["quote_file_sha256"],plan["expected_paper_receipt_sha256"],
            plan["export_file_sha256"])!=(signal_pin,quote_pin,paper_pin,export_pin):
        raise ValueError("plan source pins mismatch")
    if hashlib.sha256(canonical(export)+b"\n").hexdigest()!=export_pin:
        raise ValueError("in-memory export differs from external file pin")
    source=compare(export,signals,quotes,signal_pin,quote_pin,paper_pin)
    if source["comparison"]["status"]!="exact_complete_match":
        raise ValueError("pinned generated neutral source does not match known paper replay")
    original=sha(export)
    frames=plan["frames"]
    cut=plan["checkpoint_wire_sequence"]
    uninterrupted=replay(export,frames)
    prefix=replay(export,frames[:cut])
    checkpoint=prefix.summary()
    # No serialized mutable state trusted: reconstruct exact original prefix
    # from externally pinned frames and source, then continue same suffix.
    resumed=replay(export,frames[:cut])
    if resumed.summary()!=checkpoint or prefix.trace!=uninterrupted.trace[:cut]:
        raise ArithmeticError("checkpoint recomposition or append-only trace mismatch")
    for f in frames[cut:]:
        resumed.apply(f)
    final=uninterrupted.summary()
    if resumed.summary()!=final or resumed.trace!=uninterrupted.trace:
        raise ArithmeticError("resumed transport differs from uninterrupted execution")
    if final["source_complete"]:
        if final["full_ledger"]!=source["export_audit"]["full_export_totals"]:
            raise ArithmeticError("in-memory delivered source ledger diverges from neutral ledger")
    elif final["full_ledger"] is not None:
        raise ArithmeticError("incomplete delivery fabricated complete ledger")
    if sha(export)!=original:
        raise ArithmeticError("original synthetic export mutated")
    body={"schema":"quantai.paper-transport-sandbox.receipt.v1",
          "scope":"Generated in-memory wire simulation only; no endpoint, credentials, broker connection, real order or financial transaction.",
          "plan_sha256":sha(plan),"export_file_sha256":export_pin,"signal_file_sha256":signal_pin,
          "quote_file_sha256":quote_pin,"expected_paper_receipt_sha256":paper_pin,
          "neutral_source_receipt_sha256":source["receipt_sha256"],"checkpoint_wire_sequence":cut,
          "checkpoint":checkpoint,"final":final,"wire_prefix_unchanged":True,
          "independent_recomposition_equal":True,"resumed_equals_uninterrupted":True,
          "complete_source_ledger_matches_neutral":True if final["source_complete"] else None,
          "timeout_semantics":"ambiguous until explicit source result; retry is idempotent, not new order",
          "cancel_semantics":"terminal observation may resolve exposure uncertainty, never proves cancellation causality",
          "external_transport_implemented":False,"actual_execution_implemented":False}
    return {**body,"receipt_sha256":sha(body)}


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("transport receipt byte bound exceeded")
    return raw


def verify_receipt(path,expected_sha256,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256 or raw!=receipt_bytes(*inputs):
        raise ValueError("transport receipt pin or exact recomputation mismatch")
    return strict_json(raw,maximum=MAX_RECEIPT)
