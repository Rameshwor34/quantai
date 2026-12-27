"""Caller-declared point-in-time security identity and indicative lot sizing.

No external lookup, order placement, verified source rights or quote executability.
Identity, index membership, market state and price are separate evidence families.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from fractions import Fraction

SCHEMA = "quantai-equity-security-master-v1"
CAP = 2_000_000
MAX_ROWS = 5000
MAX_DECISIONS = 128


def _keys(obj, keys):
    if type(obj) is not dict or set(obj) != set(keys.split()):
        raise ValueError("unexpected record shape")


def _text(value, name, maxlen=96):
    if (type(value) is not str or not value or value != value.strip()
            or len(value) > maxlen or not value.isascii()
            or any(ord(c) < 32 or ord(c) > 126 for c in value)):
        raise ValueError(f"invalid {name}")
    return value


def _id(value, name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,95}", _text(value, name)):
        raise ValueError(f"invalid {name}")
    return value


def _currency(value):
    if not re.fullmatch(r"[A-Z]{3}", _text(value, "currency")):
        raise ValueError("currency must be explicit three-letter code")
    return value


def _venue(value):
    if not re.fullmatch(r"[A-Z0-9]{4}", _text(value, "venue")):
        raise ValueError("venue must be a four-character declared MIC")
    return value


def _utc(value):
    if (type(value) is not str
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value)):
        raise ValueError("exact UTC timestamp required; date-only/local clocks prohibited")
    stamp = datetime.fromisoformat(value)
    if not 1900 <= stamp.year <= 2100:
        raise ValueError("timestamp range")
    return stamp


def _positive(value, name, *, zero=False):
    # Decimal strings only, not floats or booleans. Exact fractional shares and prices.
    if type(value) is not str or not re.fullmatch(r"(?:0|[1-9]\d{0,14})(?:\.\d{1,8})?", value):
        raise ValueError(f"invalid exact decimal for {name}")
    q = Fraction(value)
    if not zero and q <= 0:
        raise ValueError(f"{name} must be positive")
    return q


def _ratio(value):
    _keys(value, "numerator denominator")
    n, d = value["numerator"], value["denominator"]
    if type(n) is not int or type(d) is not int or not 1 <= n <= 10**9 or not 1 <= d <= 10**9:
        raise ValueError("positive exact ratio required")
    return Fraction(n, d)


def _fraction(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def _json(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= CAP:
        raise ValueError("input byte bound")
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError("duplicate JSON key")
            out[k] = v
        return out
    def reject(_):
        raise ValueError("nonfinite JSON")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=reject,
                         parse_float=lambda _: reject(None))
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("invalid JSON") from exc
    return obj


def _records(doc, family):
    rows = doc[family]
    if type(rows) is not list or len(rows) > MAX_ROWS:
        raise ValueError("record family bound")
    return rows


def _clock(row):
    published, observed = _utc(row["published_utc"]), _utc(row["observed_utc"])
    if published > observed:
        raise ValueError("publication after observation")
    _text(row["source_ref"], "source reference", 256)
    return published, observed


def _interval(row):
    start, end = _utc(row["effective_from_utc"]), _utc(row["effective_until_utc"])
    if end <= start:
        raise ValueError("empty/reversed validity interval")
    return start, end


def _admit(doc):
    _keys(doc, "schema classification identities membership market_state indicative_quotes decisions")
    if doc["schema"] != SCHEMA or doc["classification"] not in (
        "generated_fixture", "caller_authorized_local_unverified"
    ):
        raise ValueError("explicit supported local scope")
    ids = set()
    families = {}
    for family in ("identities", "membership", "market_state", "indicative_quotes"):
        parsed = []
        for row in _records(doc, family):
            if family == "identities":
                _keys(row, "claim_id revision_key security_id issuer_id share_class instrument_kind venue symbol "
                      "currency effective_from_utc effective_until_utc published_utc observed_utc source_ref "
                      "lot_units adr")
                _id(row["revision_key"], "revision key")
                for name in ("security_id", "issuer_id", "share_class"):
                    _id(row[name], name)
                _venue(row["venue"])
                _text(row["symbol"], "symbol")
                _currency(row["currency"])
                _positive(row["lot_units"], "lot units")
                _interval(row)
                if row["instrument_kind"] == "adr":
                    a = row["adr"]
                    _keys(a, "home_security_id home_venue home_currency underlying_shares_per_receipt "
                          "annual_depositary_fee_per_receipt_quote_currency")
                    _id(a["home_security_id"], "home security")
                    if a["home_security_id"] == row["security_id"]:
                        raise ValueError("ADR cannot reference itself")
                    _venue(a["home_venue"])
                    _currency(a["home_currency"])
                    _ratio(a["underlying_shares_per_receipt"])
                    _positive(a["annual_depositary_fee_per_receipt_quote_currency"],
                              "stipulated annual depositary fee", zero=True)
                elif row["instrument_kind"] != "ordinary" or row["adr"] is not None:
                    raise ValueError("unsupported instrument kind/ADR terms")
            elif family == "membership":
                _keys(row, "claim_id index_id security_id effective_utc is_member published_utc observed_utc source_ref")
                _id(row["index_id"], "index")
                _id(row["security_id"], "security")
                _utc(row["effective_utc"])
                if type(row["is_member"]) is not bool:
                    raise ValueError("explicit membership state")
            elif family == "market_state":
                _keys(row, "claim_id security_id venue effective_from_utc effective_until_utc status "
                      "published_utc observed_utc source_ref")
                _id(row["security_id"], "security")
                _venue(row["venue"])
                _interval(row)
                if row["status"] not in ("open", "halted", "suspended", "closed", "unknown"):
                    raise ValueError("explicit market status")
            else:
                _keys(row, "claim_id security_id venue currency quote_utc bid ask published_utc observed_utc source_ref")
                _id(row["security_id"], "security")
                _venue(row["venue"])
                _currency(row["currency"])
                if _positive(row["bid"], "bid") > _positive(row["ask"], "ask"):
                    raise ValueError("crossed quote")
                if _utc(row["quote_utc"]) > _utc(row["published_utc"]):
                    raise ValueError("quote after publication")
            _clock(row)
            claim = _id(row["claim_id"], "claim")
            if claim in ids:
                raise ValueError("duplicate claim ID")
            ids.add(claim)
            parsed.append(row)
        families[family] = parsed
    ds = _records(doc, "decisions")
    if not 1 <= len(ds) <= MAX_DECISIONS:
        raise ValueError("decision scope")
    dids = set()
    for d in ds:
        _keys(d, "decision_id decision_utc venue symbol index_id budget_currency budget "
              "max_quote_age_seconds cash_fixed_fee cash_fee_per_unit")
        di = _id(d["decision_id"], "decision")
        if di in dids:
            raise ValueError("duplicate decision ID")
        dids.add(di)
        _utc(d["decision_utc"])
        _venue(d["venue"])
        _text(d["symbol"], "symbol")
        _id(d["index_id"], "index")
        _currency(d["budget_currency"])
        _positive(d["budget"], "budget", zero=True)
        _positive(d["cash_fixed_fee"], "fixed fee", zero=True)
        _positive(d["cash_fee_per_unit"], "cash fee per listed unit", zero=True)
        age = d["max_quote_age_seconds"]
        if type(age) is not int or not 1 <= age <= 3600:
            raise ValueError("bounded positive quote-age policy")
    return families, ds


def _known(rows, t):
    # At an equal clock we cannot force an event ordering. No equality admission.
    return [r for r in rows if _utc(r["published_utc"]) < t and _utc(r["observed_utc"]) < t]


def _active(row, t):
    start, end = _interval(row)
    return start <= t < end


def _identity_at(rows, t):
    # Revisions grouped by caller-supplied stable logical record key. If a correction
    # arrives after t it cannot change the earlier result. Tied conflicting revisions
    # are withheld, never selected lexicographically.
    grouped = defaultdict(list)
    for r in _known(rows, t):
        grouped[r["revision_key"]].append(r)
    selected, ambiguous = [], []
    business = set(rows[0]) - {"claim_id", "published_utc", "observed_utc", "source_ref"} if rows else set()
    for group in grouped.values():
        latest = max(_utc(r["observed_utc"]) for r in group)
        top = [r for r in group if _utc(r["observed_utc"]) == latest]
        if any(any(r[k] != top[0][k] for k in business) for r in top[1:]):
            ambiguous.extend(r for r in top if _active(r, t))
        elif _active(top[0], t):
            selected.append(min(top, key=lambda r: r["claim_id"]))
    return selected, ambiguous


def _pick_identity(all_rows, t, *, venue, symbol=None, security_id=None):
    assert (symbol is None) != (security_id is None)
    selected, ambiguous = _identity_at(all_rows, t)
    def match(r):
        return r["venue"] == venue and (r["symbol"] == symbol if symbol is not None else r["security_id"] == security_id)
    candidates = [r for r in selected if match(r)]
    if any(match(r) for r in ambiguous) or len(candidates) > 1:
        return None, "ambiguous_active_security_identity"
    if not candidates:
        return None, "no_known_active_security_identity"
    chosen = candidates[0]
    # A selected security is not safe if its raw symbol OR its venue/security has
    # another overlapping mapping, or if its stable issuer/class conflicts globally.
    same_alias = [r for r in selected if (r["venue"], r["symbol"]) == (venue, chosen["symbol"])]
    same_listing = [r for r in selected if (r["venue"], r["security_id"]) == (venue, chosen["security_id"])]
    same_security = [r for r in selected if r["security_id"] == chosen["security_id"]]
    key = (chosen["issuer_id"], chosen["share_class"], chosen["instrument_kind"])
    conflict = any(r["security_id"] == chosen["security_id"] or
                   (r["venue"], r["symbol"]) == (venue, chosen["symbol"]) for r in ambiguous)
    if conflict or len(same_alias) != 1 or len(same_listing) != 1 or any(
        (r["issuer_id"], r["share_class"], r["instrument_kind"]) != key for r in same_security
    ):
        return None, "ambiguous_active_security_identity"
    return chosen, "identity_admitted"


def _membership_at(rows, d, security_id, t):
    known = [r for r in _known(rows, t)
             if r["index_id"] == d["index_id"] and r["security_id"] == security_id]
    effective = [r for r in known if _utc(r["effective_utc"]) <= t]
    future = sum(_utc(r["effective_utc"]) > t for r in known)
    if not effective:
        return None, None, future
    last_effective = max(_utc(r["effective_utc"]) for r in effective)
    revisions = [r for r in effective if _utc(r["effective_utc"]) == last_effective]
    # Membership events carry no explicit revision linkage. Conflicting claims at
    # one effective instant are ambiguous, even when one was observed later.
    if len({r["is_member"] for r in revisions}) != 1:
        return None, None, future
    last_observed = max(_utc(r["observed_utc"]) for r in revisions)
    choices = [r for r in revisions if _utc(r["observed_utc"]) == last_observed]
    chosen = min(choices, key=lambda r: r["claim_id"])
    return chosen["is_member"], chosen["claim_id"], future


def _state_at(rows, security, t):
    candidates = [r for r in _known(rows, t) if r["security_id"] == security["security_id"]
                  and r["venue"] == security["venue"] and _active(r, t)]
    if len(candidates) != 1:
        return None, None
    return candidates[0]["status"], candidates[0]["claim_id"]


def _quote_at(rows, security, t, age):
    candidates = [r for r in _known(rows, t) if r["security_id"] == security["security_id"]
                  and r["venue"] == security["venue"] and _utc(r["quote_utc"]) < t]
    if not candidates:
        return None, "no_quote_observed_strictly_prior"
    latest = max(_utc(r["quote_utc"]) for r in candidates)
    choices = [r for r in candidates if _utc(r["quote_utc"]) == latest]
    if len({(r["bid"], r["ask"], r["currency"]) for r in choices}) != 1:
        return None, "ambiguous_latest_quote"
    chosen = min(choices, key=lambda r: r["claim_id"])
    if chosen["currency"] != security["currency"]:
        return None, "quote_currency_mismatch"
    # No stale carry across a symbol or listing revision boundary.
    if latest < _utc(security["effective_from_utc"]):
        return None, "quote_precedes_identity"
    if t - latest > timedelta(seconds=age):
        return None, "stale_quote"
    return chosen, "quote_admitted_indicative_only"


def _size(d, security, quote, home):
    budget = _positive(d["budget"], "budget", zero=True)
    fixed = _positive(d["cash_fixed_fee"], "fixed fee", zero=True)
    fee = _positive(d["cash_fee_per_unit"], "fee per unit", zero=True)
    lot = _positive(security["lot_units"], "lot units")
    ask = _positive(quote["ask"], "ask")
    lots = max(0, (budget - fixed) // (lot * (ask + fee)))
    units = lots * lot
    notional = units * ask
    total_fee = fixed + units * fee if lots else Fraction(0)
    cash = budget - notional - total_fee
    if cash < 0 or (cash >= lot * (ask + fee) if lots else cash >= fixed + lot * (ask + fee)):
        raise ArithmeticError("lot/cash conservative rounding invariant")
    result = {"purchased_units_illustrative": _fraction(units), "whole_declared_lots": lots,
              "indicative_ask_notional": _fraction(notional), "stipulated_cash_fees": _fraction(total_fee),
              "unallocated_cash": _fraction(cash), "currency": security["currency"],
              "underlying_equivalent_units": None, "annual_depositary_fee_scenario": None}
    if home is not None:
        result["underlying_equivalent_units"] = _fraction(units * _ratio(security["adr"]["underlying_shares_per_receipt"]))
        result["annual_depositary_fee_scenario"] = _fraction(
            units * _positive(security["adr"]["annual_depositary_fee_per_receipt_quote_currency"],
                              "annual fee", zero=True))
    return result


def evaluate(raw: bytes) -> dict:
    doc = _json(raw)
    f, decisions = _admit(doc)
    result = []
    for d in decisions:
        t = _utc(d["decision_utc"])
        row = {"decision_id": d["decision_id"], "decision_utc": d["decision_utc"],
               "status": None, "identity_claim_id": None, "security_id": None, "issuer_id": None,
               "share_class": None, "membership_claim_id": None, "membership": None,
               "known_future_membership_claims": None, "market_state": None, "market_state_claim_id": None,
               "quote_claim_id": None, "home_identity_claim_id": None, "indicative_sizing": None}
        security, reason = _pick_identity(f["identities"], t, venue=d["venue"], symbol=d["symbol"])
        if security is None:
            row["status"] = reason
        else:
            row.update({k: security[k] for k in ("security_id", "issuer_id", "share_class")})
            row["identity_claim_id"] = security["claim_id"]
            member, claim, future = _membership_at(f["membership"], d, security["security_id"], t)
            row.update(membership=member, membership_claim_id=claim, known_future_membership_claims=future)
            market, claim = _state_at(f["market_state"], security, t)
            row.update(market_state=market, market_state_claim_id=claim)
            home = None
            if security["instrument_kind"] == "adr":
                a = security["adr"]
                home, _ = _pick_identity(f["identities"], t, venue=a["home_venue"], security_id=a["home_security_id"])
                if home is not None and (home["instrument_kind"] != "ordinary" or
                                         home["issuer_id"] != security["issuer_id"] or
                                         home["currency"] != a["home_currency"]):
                    home = None
                row["home_identity_claim_id"] = None if home is None else home["claim_id"]
            if member is not True:
                row["status"] = "membership_unresolved" if member is None else "not_effective_member"
            elif market != "open":
                row["status"] = "market_not_explicitly_open"
            elif d["budget_currency"] != security["currency"]:
                row["status"] = "budget_currency_mismatch_no_implicit_fx"
            elif security["instrument_kind"] == "adr" and home is None:
                row["status"] = "unresolved_adr_underlying_identity"
            else:
                quote, qreason = _quote_at(f["indicative_quotes"], security, t, d["max_quote_age_seconds"])
                if quote is None:
                    row["status"] = qreason
                else:
                    row["quote_claim_id"] = quote["claim_id"]
                    row["indicative_sizing"] = _size(d, security, quote, home)
                    row["status"] = "indicative_lot_quantity_only"
        result.append(row)
    return {"schema": "quantai-equity-security-master-report-v1", "classification": doc["classification"],
            "input_sha256": hashlib.sha256(raw).hexdigest(), "decision_count": len(result),
            "status_counts": dict(sorted(Counter(r["status"] for r in result).items())),
            "scope": "local identity and index claims, conservative strict-prior indicative quote sizing; not executable",
            "claims": {"historical_identity_independently_verified": False, "membership_as_issued_verified": False,
                       "actual_quote_executability": False, "actual_orders": False, "commercial_rights_verified": False},
            "decisions": result}
