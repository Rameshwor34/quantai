"""Independent bounded fill-activity reconciliation, not a settlement ledger."""
from __future__ import annotations

import re
from collections import defaultdict
from decimal import Decimal

from quantai.connected_paper.journal import Journal
from quantai.connected_paper.provider import PaperProvider, amount, token
from quantai.connected_paper.service import read_account, timestamp, whole
from quantai.quote_stream.model import clock

ACTIVITY_ID = re.compile(r"[A-Za-z0-9_-]{1,64}::[A-Za-z0-9_-]{1,64}\Z")


def compare_fills(state: dict, scope: str, rows: list, observed: str) -> dict:
    if type(rows) is not list or len(rows)>100:
        raise ValueError("Bounded fill activity page required.")
    observation_ns=clock(observed)[0]
    by_order=defaultdict(list)
    seen=set()
    for row in rows:
        if type(row) is not dict or row.get("activity_type")!="FILL":
            raise ValueError("Unexpected activity record.")
        activity_id=row.get("id")
        if type(activity_id) is not str or not ACTIVITY_ID.fullmatch(activity_id) or activity_id in seen:
            raise ValueError("Duplicate or invalid fill activity identity.")
        seen.add(activity_id)
        by_order[token(row.get("order_id"))].append(row)
    result=[]
    matched=set()
    for cid,e in state.items():
        i=e["intent"]
        if i["account_scope"]!=scope or e["observation"] is None:
            continue
        o=e["observation"]
        oid=o["provider_id"]
        matched.add(oid)
        diagnostics=[]
        pieces=[]
        for row in by_order.get(oid,[]):
            try:
                if row.get("symbol")!=i["ticker"] or row.get("side")!="buy" or row.get("type") not in {"fill","partial_fill"}:
                    raise ValueError("Fill identity or type conflict.")
                qty=whole(row.get("qty"),positive=True)
                cumulative=whole(row.get("cum_qty"),positive=True)
                leaves=whole(row.get("leaves_qty"))
                px=amount(row.get("price"),positive=True)
                at=clock(timestamp(row.get("transaction_time")))[0]
                if (qty>cumulative or cumulative+leaves!=i["shares"] or px*100>i["limit_cents"]
                    or at>observation_ns):
                    raise ValueError("Fill quantity, limit or timestamp conflict.")
                pieces.append((cumulative,qty,px,at))
            except (ValueError,TypeError,KeyError):
                diagnostics.append("Invalid matched fill activity; comparison withheld.")
        prior=0
        gross=Decimal(0)
        last_time=0
        for cum,qty,px,at in sorted(pieces):
            if cum!=prior+qty or at<last_time:
                diagnostics.append("Cumulative fill sequence is incomplete or inconsistent.")
            prior=cum
            last_time=at
            gross+=qty*px
        count=sum(x[1] for x in pieces)
        if count!=o["filled"]:
            diagnostics.append("Activity quantity differs from latest observed order cumulative; snapshots may be asynchronous.")
        if len(rows)==100:
            diagnostics.append("Activity page may be truncated; completeness not established.")
        if not pieces and o["filled"]!=0:
            diagnostics.append("No identifiable fill activities in the bounded page.")
        result.append({"client_id":cid,"observed_order_filled":o["filled"],"activity_shares":count,
                       "matched_activity_count":len(pieces),"gross_before_fees":str(gross) if not diagnostics else None,
                       "state":"quantity_agrees_on_page" if not diagnostics else "withheld",
                       "diagnostics":sorted(set(diagnostics))})
    return {"matched_orders":result,"activity_rows":len(rows),
            "unmatched_activity_rows":sum(len(v) for k,v in by_order.items() if k not in matched),
            "page_may_be_truncated":len(rows)==100,"cash_or_settlement_verified":False}


def fill_reconciliation(provider: PaperProvider, journal: Journal) -> dict:
    view=read_account(provider)
    rows,at,sha=provider.fill_activities()
    state,tip,_=journal.read()
    return {**compare_fills(state,view["scope"],rows,at),"observed_at":at,"payload_sha256":sha,
            "journal_tip":tip,"scope":"private bounded paper activity page; no verified cash or settlement"}
