"""Aggregate generated quote normalization and local paper-quote replay."""
from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

from quantai.paper.journal import read_bounded
from quantai.paper.model import event_document

from .admission import ADMISSION_CODES, Admission
from .model import MAX_FIXTURE_BYTES, Fixture, canonical, parse_fixture, sha, strict_json
from .paper_adapter import PAPER_CODES, paper_engine, project_quote

MAX_RECEIPT_BYTES=128*1024
SCOPE=("Generated doc-shaped offline quote fixtures only; no provider connection, credentials, actual data, "
       "orders, fills, market-depth validation or proven provider feed equivalence.")


def load_fixture(path:Path,expected_sha256:str):
    raw=read_bounded(path,MAX_FIXTURE_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("fixture differs from independent file SHA-256 pin")
    fixture=parse_fixture(strict_json(raw))
    encoded=canonical(fixture.document())
    if raw not in {encoded,encoded+b"\n"}:
        raise ValueError("fixture must use exact canonical JSON")
    return fixture


def replay(fixture:Fixture):
    if type(fixture) is not Fixture:
        raise ValueError("strict generated fixture required")
    states={s.stream_id:Admission(s) for s in fixture.streams}
    engines={s.stream_id:paper_engine(s) for s in fixture.streams if s.price_currency=="USD"}
    papers={s.stream_id:Counter() for s in fixture.streams}
    accepted={s.stream_id:[] for s in fixture.streams}
    projected={s.stream_id:[] for s in fixture.streams}
    ages={s.stream_id:[] for s in fixture.streams}
    for envelope in fixture.envelopes:
        key=envelope.stream_id
        state=states[key]
        status,quote=state.admit(envelope)
        if status!="admitted":
            continue
        if quote is None:
            raise ArithmeticError("admitted quote missing")
        accepted[key].append({"content_sha256":quote.content_sha256,"arrival_at":quote.arrival_at})
        ages[key].append(quote.arrival_ns-quote.event_ns)
        label,paper=project_quote(state.stream,quote)
        papers[key][label]+=1
        if paper is not None:
            result=engines[key].apply(paper)
            if result["result"]!="quote_observed" or result["fills"]:
                raise ArithmeticError("quote-only paper replay unexpectedly changed scope")
            projected[key].append(event_document(paper))
    rows=[]
    totals=Counter()
    paper_totals=Counter()
    for key,state in sorted(states.items()):
        engine=(engines[key].summary() if key in engines else
                {"observations":0,"fill_events":0,"distinct_orders":0})
        counts={name:state.counts[name] for name in ADMISSION_CODES}
        pcounts={name:papers[key][name] for name in PAPER_CODES}
        if (sum(pcounts.values())!=counts["admitted"] or pcounts["converted"]!=len(projected[key])
                or len(projected[key])!=engine["observations"] or engine["fill_events"]
                or engine["distinct_orders"]):
            raise ArithmeticError("quote admission/projection accounting failed")
        totals.update(counts)
        paper_totals.update(pcounts)
        stream=state.stream
        rows.append({"stream_id":key,"source":stream.source,"schema":stream.schema,"feed":stream.feed,
                     "price_currency":stream.price_currency,"size_unit":stream.size_unit,
                     "size_unit_contract":stream.size_unit_contract,
                     "source_units_per_size":stream.source_units_per_size,
                     "native_units_per_paper_lot":stream.native_units_per_paper_lot,
                     "paper_tick_cents_per_lot":stream.paper_tick_cents_per_lot,
                     "max_age_ns":str(stream.max_age_ns),
                     "synthetic_capacity_limit_lots":stream.synthetic_capacity_limit_lots,
                     "counts":counts,"paper_projection_counts":pcounts,
                     "max_admitted_age_ns":str(max(ages[key])) if ages[key] else None,
                     "admitted_sequence_sha256":sha(accepted[key]),
                     "paper_quote_sequence_sha256":sha(projected[key]),
                     "paper_quote_replay_count":engine["observations"],
                     "hypothetical_bid_capacity_lots_sum":sum(v["bid_capacity_lots"] for v in projected[key]),
                     "hypothetical_ask_capacity_lots_sum":sum(v["ask_capacity_lots"] for v in projected[key])})
    if sum(totals.values())!=len(fixture.envelopes):
        raise ArithmeticError("complete input accounting failed")
    body={"schema":"quantai.quote-stream.receipt.v1","mode":"generated-offline","scope":SCOPE,
          "fixture_sha256":sha(fixture.document()),"envelope_count":len(fixture.envelopes),
          "quote_sequence_gap_status":"unknown_no_quote_sequence_id",
          "feed_equivalence_asserted":False,"source_streams":rows,
          "admission_counts":dict(totals),"paper_projection_counts":dict(paper_totals),
          "paper_quote_replay_count":paper_totals["converted"],"paper_orders":0,"paper_fills":0}
    return {**body,"receipt_sha256":sha(body)}


def receipt_bytes(fixture:Fixture):
    raw=canonical(replay(fixture))+b"\n"
    if len(raw)>MAX_RECEIPT_BYTES:
        raise ValueError("receipt exceeds bounded size")
    return raw


def verify_receipt(path:Path,fixture:Fixture,expected_sha256:str):
    raw=read_bounded(path,MAX_RECEIPT_BYTES)
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("receipt differs from independent file SHA-256 pin")
    if raw!=receipt_bytes(fixture):
        raise ValueError("receipt differs from exact fixture replay")
    return strict_json(raw)
