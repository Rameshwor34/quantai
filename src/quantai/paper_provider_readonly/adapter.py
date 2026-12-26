"""Snapshot evidence mapping, never manufacture neutral lifecycle deltas."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy

from quantai.quote_stream.model import clock, sha

from .model import number, parse_fixture, quantity

STATUS={
    "new":"reported_open",
    "partially_filled":"reported_partial",
    "filled":"reported_terminal_filled",
    "canceled":"reported_terminal_canceled",
    "expired":"reported_terminal_expired",
    "rejected":"reported_terminal_rejected",
    "pending_cancel":"pending_cancel_unconfirmed",
    "pending_replace":"pending_replace_unsupported",
    "accepted":"received_not_routed",
    "pending_new":"routed_acceptance_unconfirmed",
    "accepted_for_bidding":"special_status_unknown",
    "pending_review":"special_status_unknown",
    "held":"special_status_unknown",
    "done_for_day":"nonterminal_day_complete",
    "replaced":"replacement_lineage_unsupported",
    "stopped":"special_status_unknown",
    "suspended":"special_status_unknown",
    "calculated":"settlement_state_unknown",
}
TERMINAL={"filled","canceled","expired","rejected"}
IMMUTABLE={"client_order_id","symbol","asset_class","qty","limit_price","side","type","time_in_force","order_class","created_at"}


def observation(row,observed_at):
    """Read-only neutral status observation (NOT M1417 neutral lifecycle event)."""
    avg=None if row["filled_avg_price"] is None else number(row["filled_avg_price"])
    filled=quantity(row["filled_qty"])
    return {"schema":"quantai.neutral-order-status-observation.v1","environment":"synthetic-paper-only",
            "provider_order_id":row["id"],"client_order_id":row["client_order_id"],"symbol":row["symbol"],
            "side":row["side"],"requested_shares":quantity(row["qty"],positive=True),"reported_cumulative_filled_shares":filled,
            "reported_unfilled_quantity_arithmetic":quantity(row["qty"],positive=True)-filled,
            "limit_cents_per_share":int(number(row["limit_price"])*100),"tif":row["time_in_force"].upper(),
            "reported_status":row["status"],"neutral_reported_state":STATUS.get(row["status"],"unknown_provider_status"),
            "reported_terminal":row["status"] in TERMINAL,
            "reported_average_dollars":None if avg is None else {"numerator":avg.numerator,"denominator":avg.denominator},
            "source_updated_at":clock(row["updated_at"])[1],"observed_at":clock(observed_at)[1],
            "source_row_sha256":sha(row),"creates_lifecycle_event":False,"creates_fill_event":False,
            "ledger_effect_available":False}


def adapt(data):
    parse_fixture(data)
    latest={}
    client_ids={}
    source_versions={}
    bad=set()
    counts=Counter()
    states=Counter()
    trace=[]
    for entry in data["snapshots"]:
        row=entry["record"]
        key=row["id"]
        client=row["client_order_id"]
        version=(key,clock(row["updated_at"])[0])
        previous=latest.get(key)
        state=observation(row,entry["observed_at"])["neutral_reported_state"]
        states[state]+=1
        if client in client_ids and client_ids[client]!=key:
            bad.update((key,client_ids[client]))
            result="client_identity_conflict_quarantine"
        elif version in source_versions and source_versions[version]!=row:
            bad.add(key)
            result="same_update_conflict_quarantine"
        elif key in bad:
            result="quarantined_identity_refused"
        elif version in source_versions:
            result="idempotent_snapshot_redelivery"
        elif previous is not None and any(row[k]!=previous["record"][k] for k in IMMUTABLE):
            bad.add(key)
            result="immutable_order_identity_conflict_quarantine"
        elif previous is not None and version[1]<clock(previous["record"]["updated_at"])[0]:
            result="older_snapshot_ignored"
        elif previous is not None and (quantity(row["filled_qty"])<quantity(previous["record"]["filled_qty"])
                or previous["record"]["status"] in TERMINAL):
            bad.add(key)
            result="cumulative_or_terminal_conflict_quarantine"
        else:
            latest[key]=deepcopy(entry)
            result="status_observation_admitted"
        source_versions.setdefault(version,deepcopy(row))
        client_ids.setdefault(client,key)
        counts[result]+=1
        trace.append({"delivery_ordinal":entry["delivery_ordinal"],"outcome":result,
                      "source_row_sha256":sha(row),"mapped_state":state})
    latest_observations=tuple(observation(v["record"],v["observed_at"]) for k,v in sorted(latest.items()) if k not in bad)
    observed={v["neutral_reported_state"] for v in latest_observations}
    return {"raw_snapshot_rows":len(data["snapshots"]),"latest_unquarantined_orders":len(latest_observations),
            "quarantined_provider_identity_count":len(bad),"outcome_counts":dict(sorted(counts.items())),
            "all_reported_state_counts":dict(sorted(states.items())),
            "latest_state_counts":dict(sorted(Counter(v["neutral_reported_state"] for v in latest_observations).items())),
            "latest_unknown_or_special_state_count":sum(v["neutral_reported_state"] not in
                {"reported_open","reported_partial","reported_terminal_filled","reported_terminal_canceled",
                 "reported_terminal_expired","reported_terminal_rejected"} for v in latest_observations),
            "observed_state_category_count":len(observed),"snapshot_trace_sha256":sha(trace),
            "neutral_observation_trace_sha256":sha(latest_observations),
            "lifecycle_events_created":0,"fill_events_created":0,"actual_cash_or_position_ledger_created":False},latest_observations
