"""Durable local paper intent ledger, with transactionally recorded dispatch fence.

A dispatch is never retried automatically after uncertainty. Provider snapshots
are observations, not independently verified fills or settlement.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from quantai.connected_paper.provider import amount, symbol, token, utc_now
from quantai.paper.journal import _checked_local_path
from quantai.quote_stream.model import clock

MAX_EVENTS = 5000
CAP_CENTS = 100_000  # prototype, not a recommended budget
GENESIS = "0" * 64
TERMINAL = {"filled", "canceled", "expired", "rejected"}
STATUSES = TERMINAL | {"new", "partially_filled", "accepted", "pending_new", "pending_cancel",
                       "pending_replace", "done_for_day", "held", "suspended", "replaced", "calculated"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY, client_id TEXT NOT NULL, kind TEXT NOT NULL, at TEXT NOT NULL,
    payload TEXT NOT NULL, previous TEXT NOT NULL, digest TEXT NOT NULL UNIQUE
);
CREATE INDEX IF NOT EXISTS event_client_idx ON events(client_id,seq);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
BEGIN SELECT RAISE(ABORT,'paper journal is append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
BEGIN SELECT RAISE(ABORT,'paper journal is append-only'); END;
"""


def canonical(value: dict) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, allow_nan=False, separators=(",", ":"))


def digest(value: dict) -> str:
    return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()


def cents(value: str) -> int:
    n = amount(value, positive=True) * 100
    if n != n.to_integral_value() or n > CAP_CENTS:
        raise ValueError("Paper limit price must be positive exact cents within prototype cap.")
    return int(n)


def intent(client_id: str, ticker: str, shares: int, price: str, account_scope: str) -> dict:
    token(client_id)
    symbol(ticker)
    if type(shares) is not int or not 1 <= shares <= 100:
        raise ValueError("Prototype permits 1-100 whole buy shares only.")
    if type(account_scope) is not str or not re.fullmatch(r"[0-9a-f]{64}", account_scope):
        raise ValueError("Explicit paper account scope digest required.")
    limit = cents(price)
    if limit * shares > CAP_CENTS:
        raise ValueError("Paper intent exceeds the fixed USD 1,000 prototype cap.")
    return {"client_id": client_id, "ticker": ticker, "shares": shares, "limit_cents": limit,
            "account_scope": account_scope, "side": "buy", "type": "limit", "time_in_force": "day"}


def reduce_event(state: dict[str, dict], client_id: str, kind: str, payload: dict) -> None:
    entry = state.get(client_id)
    if kind == "staged":
        if entry is not None or payload != intent(client_id, payload["ticker"], payload["shares"],
                                                  f'{payload["limit_cents"] // 100}.{payload["limit_cents"] % 100:02}',
                                                  payload["account_scope"]):
            raise ValueError("Invalid or repeated paper intent.")
        state[client_id] = {"intent": payload, "state": "staged", "observation": None, "cancel_attempted": False}
    elif entry is None:
        raise ValueError("Event has no staged intent.")
    elif kind == "abandoned":
        if entry["state"] != "staged" or payload != {}:
            raise ValueError("Only undispatched intents can be abandoned.")
        entry["state"] = "abandoned"
    elif kind == "dispatch_started":
        if entry["state"] != "staged" or set(payload) != {"quote_sha256", "quote_event_at", "quote_received_at"}:
            raise ValueError("Dispatch fence already consumed or invalid.")
        if not re.fullmatch(r"[0-9a-f]{64}", payload["quote_sha256"]):
            raise ValueError("Missing quote provenance.")
        if clock(payload["quote_event_at"])[0] > clock(payload["quote_received_at"])[0]:
            raise ValueError("Quote clock conflict.")
        entry["state"] = "dispatch_unknown"
    elif kind == "cancel_started":
        if (entry["state"] != "provider_observed" or entry["cancel_attempted"]
            or entry["observation"]["status"] not in {"new","partially_filled"}
            or payload != {"provider_id":entry["observation"]["provider_id"]}):
            raise ValueError("Paper cancellation fence unavailable.")
        entry["cancel_attempted"] = True
        entry["state"] = "cancel_unknown"
    elif kind == "provider_observed":
        if entry["state"] not in ("dispatch_unknown", "cancel_unknown", "provider_observed", "terminal"):
            raise ValueError("No attempted paper dispatch.")
        validate_observation(entry, payload)
        entry["observation"] = payload
        entry["state"] = "terminal" if payload["status"] in TERMINAL else "provider_observed"
    else:
        raise ValueError("Unknown paper journal event.")


def validate_observation(entry: dict, row: dict) -> None:
    if set(row) != {"provider_id", "client_id", "ticker", "shares", "limit_cents", "status", "filled",
                   "source_at", "observed_at", "payload_sha256"}:
        raise ValueError("Unexpected normalized paper observation shape.")
    i = entry["intent"]
    if any(row[k] != i[k] for k in ("client_id", "ticker", "shares", "limit_cents")):
        raise ValueError("Provider observation conflicts with immutable paper intent.")
    token(row["provider_id"])
    if row["status"] not in STATUSES or type(row["filled"]) is not int or not 0 <= row["filled"] <= i["shares"]:
        raise ValueError("Unknown status or invalid cumulative whole-share quantity.")
    if (row["status"] == "filled") != (row["filled"] == i["shares"]):
        raise ValueError("Terminal filled status and cumulative quantity disagree.")
    if not re.fullmatch(r"[0-9a-f]{64}", row["payload_sha256"]):
        raise ValueError("Missing provider response digest.")
    source, observed = clock(row["source_at"])[0], clock(row["observed_at"])[0]
    if source > observed:
        raise ValueError("Provider update timestamp is after observation.")
    prev = entry["observation"]
    if prev is not None:
        if (row["provider_id"] != prev["provider_id"] or source < clock(prev["source_at"])[0]
                or observed < clock(prev["observed_at"])[0] or row["filled"] < prev["filled"]):
            raise ValueError("Provider identity, update clock or cumulative quantity conflict.")
        if prev["status"] in TERMINAL and (row["status"], row["filled"]) != (prev["status"], prev["filled"]):
            raise ValueError("Terminal observation changed; independent review required.")
        if source == clock(prev["source_at"])[0] and (row["status"], row["filled"]) != (prev["status"], prev["filled"]):
            raise ValueError("Conflicting observations share the same provider update time.")


class Journal:
    def __init__(self, path: Path):
        if path.is_symlink():
            raise ValueError("Symbolic journal path unsupported.")
        path = _checked_local_path(path, exists=path.exists())
        for suffix in ("-wal", "-shm", "-journal"):
            sidecar = Path(str(path) + suffix)
            if sidecar.exists() or sidecar.is_symlink():
                _checked_local_path(sidecar, exists=True)
        self.db = sqlite3.connect(path, timeout=5, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    @contextmanager
    def write(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def read(self) -> tuple[dict, str, int]:
        state: dict[str, dict] = {}
        tip, seq = GENESIS, 0
        for idx, client_id, kind, at, body, previous, actual in self.db.execute(
            "SELECT seq,client_id,kind,at,payload,previous,digest FROM events ORDER BY seq LIMIT ?", (MAX_EVENTS+1,)
        ):
            if idx != seq+1 or idx > MAX_EVENTS or previous != tip or len(body) > 4096:
                raise ValueError("Journal discontinuity or resource bound.")
            clock(at)
            payload = json.loads(body)
            expected = digest({"seq": idx, "client_id": client_id, "kind": kind, "at": at,
                               "payload": payload, "previous": previous})
            if canonical(payload) != body or actual != expected:
                raise ValueError("Journal digest mismatch.")
            reduce_event(state, client_id, kind, payload)
            if kind == "provider_observed" and any(
                other != client_id and e["observation"] is not None
                and e["observation"]["provider_id"] == payload["provider_id"] for other, e in state.items()
            ):
                raise ValueError("Duplicate provider order identity.")
            tip, seq = actual, idx
        return state, tip, seq

    def append(self, client_id: str, kind: str, payload: dict) -> str:
        token(client_id)
        with self.write():
            state, tip, seq = self.read()
            if seq >= MAX_EVENTS:
                raise ValueError("Journal bound reached; preserve existing state.")
            entry = state.get(client_id)
            if kind == "staged" and entry is not None and entry["intent"] == payload:
                return tip
            if kind == "provider_observed" and entry is not None and entry["observation"] == payload:
                return tip
            if kind == "provider_observed" and any(
                other != client_id and e["observation"] is not None
                and e["observation"]["provider_id"] == payload["provider_id"] for other,e in state.items()
            ):
                raise ValueError("Duplicate provider order identity.")
            reduce_event(state, client_id, kind, payload)
            if kind == "staged":
                active = [e["intent"] for e in state.values() if e["state"] not in ("terminal", "abandoned")]
                if len({i["account_scope"] for i in active}) > 1 or sum(i["shares"]*i["limit_cents"] for i in active) > CAP_CENTS:
                    raise ValueError("Outstanding local paper cap or account scope conflict.")
            at = utc_now()
            body = canonical(payload)
            if len(body) > 4096:
                raise ValueError("Bounded event payload exceeded.")
            idx = seq + 1
            sha = digest({"seq": idx, "client_id": client_id, "kind": kind, "at": at,
                          "payload": payload, "previous": tip})
            self.db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?)", (idx, client_id, kind, at, body, tip, sha))
            return sha
