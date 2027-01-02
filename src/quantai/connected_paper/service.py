"""Live paper-account read model and bounded user-initiated sandbox dispatch."""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from quantai.connected_paper.journal import CAP_CENTS, Journal, intent
from quantai.connected_paper.provider import PaperProvider, ProviderError, amount, symbol, token, utc_now
from quantai.quote_stream.model import clock


def account_scope(record) -> str:
    if type(record) is not dict:
        raise ValueError("Expected a paper account object.")
    identity = token(record.get("id"))
    if record.get("currency") != "USD":
        raise ValueError("This paper prototype requires a USD account.")
    return hashlib.sha256(("alpaca-paper:" + identity).encode("ascii")).hexdigest()


def account_view(record, observed_at: str, sha: str) -> dict:
    scope = account_scope(record)
    if any(type(record.get(k)) is not bool for k in ("trading_blocked", "account_blocked", "trade_suspended_by_user")):
        raise ValueError("Missing paper account restrictions.")
    cash, equity = amount(record.get("cash")), amount(record.get("equity"))
    return {"scope": scope, "status": record.get("status"),
            "blocked": any(record[k] for k in ("trading_blocked", "account_blocked", "trade_suspended_by_user")),
            "cash_reported": str(cash), "equity_reported": str(equity), "as_of": observed_at,
            "payload_sha256": sha, "settled_cash_verified": False, "currency": "USD"}


def timestamp(value: str) -> str:
    """Provider account clocks may use offsets; quote events retain nanoseconds."""
    if type(value) is not str:
        raise ValueError("Timestamp required.")
    if value.endswith("Z"):
        return clock(value)[1]
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Offset required.")
    return parsed.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def whole(value, *, positive=False) -> int:
    n = amount(value, positive=positive)
    if n < 0 or n != n.to_integral_value():
        raise ValueError("Whole nonnegative shares required.")
    return int(n)


def normalize_order(row, observed_at: str, sha: str) -> dict:
    if type(row) is not dict or row.get("asset_class") != "us_equity" or any(
        row.get(k) != v for k,v in {"side":"buy","type":"limit","time_in_force":"day"}.items()
    ):
        raise ValueError("Unsupported provider order model.")
    if row.get("order_class") not in (None, "", "simple") or row.get("extended_hours") is not False:
        raise ValueError("Unsupported order class or session.")
    price = amount(row.get("limit_price"), positive=True) * 100
    if price != price.to_integral_value():
        raise ValueError("Non-cent limit outside prototype.")
    return {"provider_id":token(row.get("id")), "client_id":token(row.get("client_order_id")),
            "ticker":symbol(row.get("symbol")), "shares":whole(row.get("qty"), positive=True),
            "limit_cents":int(price), "status":row.get("status"), "filled":whole(row.get("filled_qty")),
            "source_at":timestamp(row.get("updated_at")), "observed_at":clock(observed_at)[1],
            "payload_sha256":sha}


def read_account(provider: PaperProvider) -> dict:
    return account_view(*provider.account())


def stage(provider: PaperProvider, journal: Journal, client_id: str, ticker: str, shares: int, price: str) -> dict:
    view = read_account(provider)
    if view["blocked"] or view["status"] not in {"ACTIVE","PAPER_ONLY"}:
        raise ValueError("Paper account is not active and unrestricted.")
    i = intent(client_id, ticker, shares, price, view["scope"])
    journal.append(client_id, "staged", i)
    return i


def dispatch(provider: PaperProvider, journal: Journal, client_id: str, confirmed: dict) -> dict:
    """Operator must separately confirm exact immutable paper intent; never retry uncertainty."""
    state, _, _ = journal.read()
    entry = state.get(token(client_id))
    if entry is None or entry["state"] != "staged" or entry["intent"] != confirmed:
        raise ValueError("Only exact separately confirmed staged paper intent can dispatch.")
    i = entry["intent"]
    view = read_account(provider)
    if view["scope"] != i["account_scope"] or view["blocked"] or view["status"] not in {"ACTIVE","PAPER_ONLY"}:
        raise ValueError("Paper account identity or status changed.")
    asset, _, _ = provider.asset(i["ticker"])
    if (type(asset) is not dict or asset.get("symbol") != i["ticker"] or asset.get("class") != "us_equity"
        or asset.get("status") != "active" or asset.get("tradable") is not True):
        raise ValueError("Provider does not confirm active tradable US equity.")
    session, received, _ = provider.market_clock()
    if type(session) is not dict or session.get("is_open") is not True:
        raise ValueError("Regular paper market session not confirmed open.")
    session_age = clock(received)[0]-clock(timestamp(session.get("timestamp")))[0]
    if not 0 <= session_age <= 30*10**9:
        raise ValueError("Market session clock stale or future-dated.")
    # Cash is broker-reported, not a verified settled-cash figure. No buying-power leverage.
    outstanding = sum(e["intent"]["shares"]*e["intent"]["limit_cents"] for e in state.values()
                      if e["state"] not in ("abandoned","terminal"))
    if outstanding > CAP_CENTS or amount(view["cash_reported"]) * 100 < outstanding:
        raise ValueError("Reported paper cash or local cap insufficient.")
    # GET by client id before the durable fence. Absence is not proof of nonexecution after dispatch.
    existing, _, _ = provider.find_order(client_id)
    if existing is not None:
        raise ValueError("Provider already reports this client identifier; do not resubmit.")
    q = provider.quote(i["ticker"], max_age_seconds=15)
    quote_age=clock(utc_now())[0]-clock(q["event_at"])[0]
    if q["state"] != "fresh_reference" or not 0<=quote_age<=15*10**9:
        raise ValueError("No fresh two-sided free IEX reference; paper dispatch withheld.")
    journal.append(client_id, "dispatch_started", { "quote_sha256":q["payload_sha256"],
                  "quote_event_at":q["event_at"], "quote_received_at":q["received_at"]})
    # A crash or timeout after this point leaves an unresolved attempt, never an automatic retry.
    try:
        row, observed, sha = provider.submit_paper_buy(client_id, i["ticker"], i["shares"], i["limit_cents"])
        normalized = normalize_order(row, observed, sha)
        journal.append(client_id, "provider_observed", normalized)
        return {"state": "provider_observed", "observation": normalized}
    except (ProviderError, ValueError, TypeError, KeyError):
        return {"state": "dispatch_unknown", "message": "Reconcile by client ID; do not resubmit."}


def reconcile_order(provider: PaperProvider, journal: Journal, client_id: str) -> dict:
    state, _, _ = journal.read()
    entry = state.get(token(client_id))
    if not entry or entry["state"] not in ("dispatch_unknown","cancel_unknown","provider_observed","terminal"):
        raise ValueError("No recorded outbound paper attempt.")
    if read_account(provider)["scope"] != entry["intent"]["account_scope"]:
        raise ValueError("Wrong paper account scope.")
    row, at, sha = provider.find_order(client_id)
    if row is None:
        return {"state":"unresolved", "message":"Not found is not proof that submission failed; never retry automatically."}
    observation = normalize_order(row, at, sha)
    journal.append(client_id, "provider_observed", observation)
    return {"state":"observed", "observation":observation}


def cancel(provider: PaperProvider, journal: Journal, client_id: str, provider_id: str) -> dict:
    """Record cancellation attempt before the paper delete; no terminal inference from 204."""
    state,_,_=journal.read()
    e=state.get(token(client_id))
    if (e is None or e["state"]!="provider_observed" or e["cancel_attempted"]
        or e["observation"]["provider_id"]!=token(provider_id)):
        raise ValueError("No eligible previously observed paper order.")
    if read_account(provider)["scope"]!=e["intent"]["account_scope"]:
        raise ValueError("Wrong paper account scope.")
    row,at,sha=provider.find_order(client_id)
    if row is None:
        raise ValueError("Order status unavailable; cancellation withheld.")
    fresh=normalize_order(row,at,sha)
    journal.append(client_id,"provider_observed",fresh)
    if fresh["status"] not in {"new","partially_filled"} or fresh["provider_id"]!=provider_id:
        raise ValueError("Order now terminal or not a supported cancellation state.")
    journal.append(client_id,"cancel_started",{"provider_id":provider_id})
    try:
        provider.cancel_paper_order(provider_id)
    except ProviderError:
        return {"state":"cancel_unknown","message":"Cancellation response uncertain. Reconcile; do not repeat automatically."}
    return {"state":"cancel_unknown","message":"Paper cancellation request acknowledged, not terminal proof. Reconcile by client ID."}


def account_reconciliation(provider: PaperProvider, journal: Journal) -> dict:
    """Report independent snapshots, never imply an atomic cash/fill reconciliation."""
    view = read_account(provider)
    positions, p_at, p_sha = provider.positions()
    orders, o_at, o_sha = provider.orders()
    if type(positions) is not list or type(orders) is not list or len(positions)>500 or len(orders)>100:
        raise ValueError("Provider snapshot coverage outside supported bounds.")
    state, tip, n = journal.read()
    ids = set()
    duplicates = 0
    external = 0
    for row in orders:
        if type(row) is not dict:
            raise ValueError("Malformed provider order list.")
        cid = token(row.get("client_order_id"))
        if cid in ids:
            duplicates += 1
        ids.add(cid)
        if cid not in state or state[cid]["intent"]["account_scope"] != view["scope"]:
            external += 1
    unmatched = sorted(cid for cid,e in state.items() if e["intent"]["account_scope"] == view["scope"]
                       and e["state"] in ("dispatch_unknown","cancel_unknown","provider_observed") and cid not in ids)
    return {"account":view,"position_count":len(positions),"positions_observed_at":p_at,"positions_sha256":p_sha,
            "recent_orders_count":len(orders),"recent_orders_observed_at":o_at,"recent_orders_sha256":o_sha,
            "order_window_may_be_truncated":len(orders)==100,"duplicate_client_ids":duplicates,
            "outside_local_journal_count":external,"unmatched_local_attempts":unmatched,
            "journal_tip":tip,"journal_events":n,"settlement_reconciled":False,
            "scope":"separate non-atomic paper account/position/order snapshots, not complete history"}
