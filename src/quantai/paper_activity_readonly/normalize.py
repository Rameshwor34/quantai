"""Separate neutral activity observation schema, conservative cumulative prefix audit."""
from __future__ import annotations

from collections import Counter

from quantai.paper_provider_readonly.model import number, quantity
from quantai.quote_stream.model import clock, sha

from .model import CORRECTIONS, parse_fixture, signed_minor


def observation(row,observed):
    base={"schema":"quantai.neutral-account-activity-observation.v1","environment":"generated-paper-only",
          "activity_id":row["id"],"observed_at":clock(observed)[1],"source_row_sha256":sha(row)}
    if row["activity_type"]=="FILL":
        return {**base,"kind":"reported_fill_delta","provider_order_id":row["order_id"],"symbol":row["symbol"],
                "side":row["side"],"shares":quantity(row["qty"],positive=True),
                "reported_cumulative_shares":quantity(row["cum_qty"],positive=True),
                "reported_leaves_shares":quantity(row["leaves_qty"]),"price_cents_per_share":int(number(row["price"])*100),
                "source_transaction_at":clock(row["transaction_time"])[1],"reported_fill_type":row["type"],
                "fee_attribution_available":False}
    kind=("reported_usd_fee" if row["activity_type"]=="FEE" else
          "unsupported_correction_or_bust" if row["activity_type"] in CORRECTIONS else "unsupported_nontrade")
    return {**base,"kind":kind,"reported_activity_type":row["activity_type"],"reported_activity_date":row["date"],
            "reported_signed_amount_cents":signed_minor(row["net_amount"])}


def adapt(data,orders):
    parse_fixture(data)
    seen={}
    known={}
    tainted=set()
    counts=Counter()
    traces=[]
    fee_rows=[]
    fill_observations=[]
    fee_conflict=False
    unsupported=0
    for item in data["activities"]:
        row=item["record"]
        identity=row["id"]
        mapped=observation(row,item["observed_at"])
        old=seen.get(identity)
        if old is not None:
            if old==row:
                outcome="idempotent_activity_redelivery"
            else:
                for v in (old,row):
                    if v["activity_type"]=="FILL":
                        tainted.add(v["order_id"])
                    else:
                        fee_conflict=True
                outcome="conflicting_activity_identity"
        elif row["activity_type"]!="FILL":
            seen[identity]=row
            if mapped["kind"]=="reported_usd_fee" and mapped["reported_signed_amount_cents"]<=0:
                fee_rows.append(mapped)
                outcome="explicit_fee_observed"
            else:
                unsupported+=1
                outcome=("unsupported_fee_credit" if mapped["kind"]=="reported_usd_fee" else mapped["kind"])
        else:
            seen[identity]=row
            fill_observations.append(mapped)
            key=row["order_id"]
            contract=orders.get(key)
            prefix=known.get(key,[])
            if key in tainted:
                outcome="order_quarantine_refused"
            elif contract is None:
                tainted.add(key)
                outcome="unmatched_generated_order_unknown"
            elif (mapped["symbol"]!=contract["symbol"] or mapped["side"]!=contract["side"]
                    or mapped["reported_cumulative_shares"]+mapped["reported_leaves_shares"]!=contract["requested_shares"]
                    or (mapped["side"]=="buy" and mapped["price_cents_per_share"]>contract["limit_cents_per_share"])
                    or (mapped["side"]=="sell" and mapped["price_cents_per_share"]<contract["limit_cents_per_share"])):
                tainted.add(key)
                outcome="order_identity_quantity_or_limit_conflict"
            else:
                previous=prefix[-1] if prefix else None
                accumulated=sum(v["shares"] for v in prefix)
                if previous is not None and (clock(mapped["source_transaction_at"])[0]<clock(previous["source_transaction_at"])[0]
                        or previous["reported_leaves_shares"]==0):
                    tainted.add(key)
                    outcome="transaction_clock_or_terminal_conflict"
                elif mapped["reported_cumulative_shares"]!=accumulated+mapped["shares"]:
                    # No provider/source sequence inferred from opaque ID.
                    # Cumulative mismatch could be missing predecessor or
                    # contradictory evidence; do not reorder/repair suffix.
                    tainted.add(key)
                    outcome="cumulative_gap_or_conflict_unknown"
                else:
                    known.setdefault(key,[]).append(mapped)
                    outcome="explicit_fill_prefix_admitted"
        counts[outcome]+=1
        traces.append({"delivery_ordinal":item["delivery_ordinal"],"outcome":outcome,"source_row_sha256":sha(row)})
    prefix_rows=[r for key in sorted(known) for r in known[key]]
    valid_rows=[r for key in sorted(known) if key not in tainted for r in known[key]]
    # Known prefix observed before a contradictory claim remains diagnostic,
    # while no quarantined order contributes to fully reconciled fills.
    fee_sum=-sum(r["reported_signed_amount_cents"] for r in fee_rows)
    cumulative_high={}
    for r in fill_observations:
        key=r["provider_order_id"]
        cumulative_high[key]=max(cumulative_high.get(key,0),r["reported_cumulative_shares"])
    return {"raw_activity_rows":len(data["activities"]),"unique_activity_ids":len(seen),
            "outcome_counts":dict(sorted(counts.items())),"explicit_unique_fill_claim_rows":len(fill_observations),
            "explicit_unique_fill_claim_shares":sum(r["shares"] for r in fill_observations),
            "reported_cumulative_highwater_sum_diagnostic_shares":sum(cumulative_high.values()),
            "known_prefix_fill_rows_before_quarantine":len(prefix_rows),
            "known_prefix_fill_shares_before_quarantine":sum(r["shares"] for r in prefix_rows),
            "unquarantined_prefix_fill_rows":len(valid_rows),
            "unquarantined_prefix_fill_shares":sum(r["shares"] for r in valid_rows),
            "quarantined_order_identity_count":len(tainted),"unsupported_activity_count":unsupported,
            "fee_identity_conflict":fee_conflict,"explicit_fee_debit_rows":len(fee_rows),
            "explicit_fee_debit_observed_cents":fee_sum if fee_rows and not fee_conflict else None,
            "per_fill_fee_attribution_available":False,"activity_trace_sha256":sha(traces),
            "neutral_unquarantined_fill_observations_sha256":sha(valid_rows),
            "actual_provider_fill_created":False},known,tainted
