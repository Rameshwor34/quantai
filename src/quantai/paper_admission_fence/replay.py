"""Independent historical-chain review, generated registry checkpoint, and exact replay."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.paper.journal import read_bounded
from quantai.paper_evidence_chain.replay import load_inputs as chain_load
from quantai.paper_evidence_chain.review import study as chain_study
from quantai.quote_stream.model import canonical, sha, strict_json

from .model import load_fixture, parse_fixture
from .registry import Registry

MAX_RECEIPT=128*1024
NAMES={"status":"paper_provider_readonly.json","activity":"paper_activity_readonly.json","neutral":"paper_neutral_export.json",
       "signals":"multi_paper_signals.json","quotes":"multi_paper_quotes.json","windows_plan":"paper_statement_windows.json",
       "revision_plan":"paper_statement_revision_plan.json","revision_capture":"paper_statement_revision_capture.json"}


def load_inputs(fixture,fixture_pin,chain_plan,chain_pin,source_dir):
    if not isinstance(source_dir,Path):
        raise ValueError("explicit local generated source directory required")
    data=load_fixture(fixture,fixture_pin)
    chain=chain_load(chain_plan,chain_pin,{k:source_dir/v for k,v in NAMES.items()})
    return data,fixture_pin,chain


def run_registry(data):
    parse_fixture(data)
    full=Registry(data["max_evidence_age_seconds"])
    prefix=Registry(data["max_evidence_age_seconds"])
    events=data["events"]
    i=data["checkpoint_ordinal"]
    for event in events:
        full.apply(event)
    for event in events[:i]:
        prefix.apply(event)
    checkpoint=prefix.document()
    restored=Registry.reconstruct(checkpoint,data["max_evidence_age_seconds"])
    for event in events[i:]:
        restored.apply(event)
    if prefix.trace!=full.trace[:i] or restored.trace!=full.trace[i:] or restored.document()!=full.document():
        raise ArithmeticError("checkpoint reconstruction differs from independent uninterrupted replay")
    return full,prefix,checkpoint


def study(data,fixture_pin,chain_inputs):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independently pinned registry source differs")
    if data["historical_chain_plan_file_sha256"]!=chain_inputs[1]:
        raise ValueError("historical chain plan differs")
    chain=chain_study(*chain_inputs)
    if chain["receipt_sha256"]!=data["historical_chain_receipt_sha256"]:
        raise ValueError("independently rederived historical chain differs")
    if chain["actual_execution_authorized"] is not False or chain["current_account_reconciliation_available"] is not False:
        raise ValueError("chain must be generated historical evidence only")
    full,prefix,checkpoint=run_registry(data)
    reviews=[{"ordinal":r["ordinal"],"local_gates":r["gates"],"local_review_status":r["outcome"],
              "historical_chain_current_reconciliation_available":False,"new_submission_authorized":False,
              "actual_order_authorized":False} for r in full.trace if r["gates"] is not None]
    from collections import Counter
    body={"schema":"quantai.generated-admission-fence.receipt.v1","scope":"generated local identity registry; no order or transport",
          "fixture_file_sha256":fixture_pin,"historical_chain_plan_file_sha256":chain_inputs[1],
          "historical_chain_receipt_sha256":chain["receipt_sha256"],"historical_label":chain["historical_label"],
          "current_chain_label":chain["current_label"],"current_account_reconciliation_available":False,
          "checkpoint_ordinal":data["checkpoint_ordinal"],"checkpoint_sha256":sha(checkpoint),
          "prefix_summary":prefix.summary(),"final_summary":full.summary(),
          "independent_checkpoint_continuation_matches":True,
          "trace_sha256":sha(full.trace),"outcome_counts":dict(sorted(Counter(r["outcome"] for r in full.trace).items())),
          "reviews":reviews,"scope_wide_submission_review_withheld":True,
          "actual_order_authorized":False,"actual_order_performed":False,"actual_account_access":False}
    return {**body,"receipt_sha256":sha(body)}


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("admission evidence exceeds bound")
    return raw


def verify(path,expected,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact independent replay differs")
    return strict_json(raw,maximum=MAX_RECEIPT)
