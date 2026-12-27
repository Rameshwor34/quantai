"""Read-only dated economic-issuer concentration and mark coverage.

Reuses the native exact fixed-basket valuation and strict-prior equity
security master. No issuer authentication, inferred symbol identity,
renormalization, portfolio trading, or stale marks presented as NAV.
"""

from __future__ import annotations

import hashlib
import re
from fractions import Fraction

from quantai.data import security_master as master

from .intake import admit_intake
from .model import age, array, bounded_int, fields, rational, sha, strict_json
from .valuation import _latest_mark, value_basket

SCHEMA = "quantai-private-issuer-concentration-v1"
_RECEIPT = re.compile(r"[0-9a-f]{64}\Z")
_BPS = 10_000
_MAP_FIELDS = {
    "schema",
    "classification",
    "intake_sha256",
    "security_master_sha256",
    "valuation_at",
    "position_bindings",
    "issuer_sector_claims",
    "issuer_cap_bps",
    "sector_cap_bps",
}
_COMMON = {
    "claim_id",
    "revision_key",
    "effective_from_utc",
    "effective_until_utc",
    "published_utc",
    "observed_utc",
    "source_ref",
    "receipt_sha256",
}
_BINDING = _COMMON | {"instrument", "security_id", "venue", "native_symbol"}
_SECTOR = _COMMON | {"issuer_id", "sector_id"}


def _hash(blob):
    return hashlib.sha256(blob).hexdigest()


def _claims(rows, *, bindings, instruments):
    out, ids, revisions = [], set(), {}
    for row in array(rows, 1024):
        fields(row, _BINDING if bindings else _SECTOR)
        ident = master._id(row["claim_id"], "claim")
        revision = master._id(row["revision_key"], "revision")
        if ident in ids:
            raise ValueError("duplicate mapping claim")
        ids.add(ident)
        if not isinstance(row["receipt_sha256"], str) or not _RECEIPT.fullmatch(row["receipt_sha256"]):
            raise ValueError("explicit mapping receipt SHA-256 required")
        master._clock(row)
        master._interval(row)
        if bindings:
            key = row["instrument"]
            if key not in instruments:
                raise ValueError("binding contains an instrument outside the fixed basket")
            master._id(row["security_id"], "security")
            master._venue(row["venue"])
            master._text(row["native_symbol"], "native symbol")
        else:
            key = master._id(row["issuer_id"], "issuer")
            sector = master._id(row["sector_id"], "sector")
            if sector.casefold() in {"unknown", "missing", "unclassified", "na"}:
                raise ValueError("unknown sector must be represented by absent claim, not a group")
        if revision in revisions and revisions[revision] != key:
            raise ValueError("mapping revision key cannot change its bound instrument or issuer")
        revisions[revision] = key
        out.append(row)
    return out


def _choose(selected, ambiguous, key, value):
    choices = [r for r in selected if r[key] == value]
    if any(r[key] == value for r in ambiguous) or len(choices) > 1:
        return None, "ambiguous_active_claim"
    if not choices:
        return None, "no_known_active_claim"
    return choices[0], "admitted_declared_claim"


def _identity(position, binding, selected, t):
    row, status = _choose(*binding, "instrument", position.symbol)
    if row is None:
        return None, status, None
    security, reason = master._pick_identity(
        selected,
        t,
        venue=row["venue"],
        security_id=row["security_id"],
    )
    if security is None:
        return None, reason, row["claim_id"]
    if security["symbol"] != row["native_symbol"] or security["currency"] != position.currency:
        return None, "binding_symbol_or_currency_disagrees", row["claim_id"]
    if security["issuer_id"].casefold() in {"unknown", "missing", "unclassified", "na", "n/a"}:
        return None, "unresolved_issuer_placeholder", row["claim_id"]
    if security["instrument_kind"] == "adr":
        terms = security["adr"]
        home, _ = master._pick_identity(
            selected, t, venue=terms["home_venue"], security_id=terms["home_security_id"]
        )
        if (
            home is None
            or home["instrument_kind"] != "ordinary"
            or home["issuer_id"] != security["issuer_id"]
            or home["currency"] != terms["home_currency"]
        ):
            return None, "unresolved_adr_home_issuer_identity", row["claim_id"]
    return security, "admitted_declared_identity", row["claim_id"]


def _valuation_coverage(fixture):
    at = fixture.closing_at
    native = value_basket(fixture, at)
    currency_rows = {v.code: v for v in native.values}
    positions = []
    for p in fixture.positions:
        latest = max(
            (m for m in fixture.marks if m.symbol == p.symbol and m.observed_at <= at),
            key=lambda v: v.observed_at,
            default=None,
        )
        fresh = _latest_mark(fixture, p.symbol, at)
        factor = currency_rows[p.currency].factor
        local = p.units * fresh.minor_per_unit if fresh else None
        reference = p.units * latest.minor_per_unit if latest and fresh is None else None
        base = local * factor if local is not None and factor is not None else None
        stale_at_current_fx = reference * factor if reference is not None and factor is not None else None
        positions.append(
            {
                "instrument": p.symbol,
                "currency": p.currency,
                "admitted_quantity_lots": p.units,
                "mark_status": "fresh"
                if fresh
                else ("stale_reference_only" if latest else "no_observed_mark"),
                "mark_event_at": latest.event_at if latest else None,
                "mark_observed_at": latest.observed_at if latest else None,
                "mark_age_seconds": age(at, latest.event_at) if latest else None,
                "fx_supported": factor is not None,
                "fresh_local_value_minor": local,
                "current_base_value_minor": base,
                "obsolete_local_reference_minor": reference,
                "obsolete_reference_at_current_fx_base_minor": stale_at_current_fx,
            }
        )
    cash = []
    for row in native.values:
        if row.cash_minor:
            cash.append(
                {
                    "currency": row.code,
                    "local_cash_minor": row.cash_minor,
                    "base_cash_minor": row.cash_minor * row.factor if row.factor is not None else None,
                }
            )
    known_cash = sum((v["base_cash_minor"] for v in cash if v["base_cash_minor"] is not None), Fraction(0))
    known_positions = sum(
        (r["current_base_value_minor"] for r in positions if r["current_base_value_minor"] is not None),
        Fraction(0),
    )
    full = native.nav_minor
    incomplete = any(r["current_base_value_minor"] is None for r in positions) or any(
        c["base_cash_minor"] is None for c in cash
    )
    if (full is None) != incomplete or (full is not None and full != known_cash + known_positions):
        raise ArithmeticError("per-instrument coverage does not reconcile with native exact NAV")
    if full is not None and full <= 0:
        raise ArithmeticError("positive admitted basket required")
    obsolete = [r for r in positions if r["obsolete_local_reference_minor"] is not None]
    obsolete_base = [
        r["obsolete_reference_at_current_fx_base_minor"]
        for r in obsolete
        if r["obsolete_reference_at_current_fx_base_minor"] is not None
    ]
    per_currency = []
    for row in native.values:
        pr = [p for p in positions if p["currency"] == row.code]
        per_currency.append(
            {
                "currency": row.code,
                "minor_digits": row.minor_digits,
                "fresh_marked_local_subtotal_minor": sum(
                    p["fresh_local_value_minor"] for p in pr if p["fresh_local_value_minor"] is not None
                ),
                "obsolete_local_reference_subtotal_minor": sum(
                    p["obsolete_local_reference_minor"]
                    for p in pr
                    if p["obsolete_local_reference_minor"] is not None
                ),
                "stale_mark_positions": sum(p["mark_status"] == "stale_reference_only" for p in pr),
                "no_observed_mark_positions": sum(p["mark_status"] == "no_observed_mark" for p in pr),
                "fresh_but_unconverted_positions": sum(
                    p["mark_status"] == "fresh" and not p["fx_supported"] for p in pr
                ),
                "local_cash_minor": row.cash_minor,
                "fx_route": row.conversion.route,
            }
        )
    return (
        native,
        positions,
        {
            "nav_complete": full is not None,
            "complete_nav_base_minor": full,
            "known_current_base_subtotal_minor_not_nav": known_cash + known_positions,
            "known_current_position_subtotal_base_minor": known_positions,
            "known_current_cash_subtotal_base_minor": known_cash,
            "unvalued_position_count": sum(r["current_base_value_minor"] is None for r in positions),
            "unconverted_positive_cash_currency_count": sum(r["base_cash_minor"] is None for r in cash),
            "stale_reference_position_count": len(obsolete),
            "stale_reference_positions_with_current_fx": len(obsolete_base),
            "obsolete_reference_subtotal_at_current_fx_not_nav": sum(obsolete_base, Fraction(0))
            if obsolete_base
            else None,
            "no_observed_mark_position_count": sum(r["mark_status"] == "no_observed_mark" for r in positions),
            "fresh_but_unconverted_position_count": sum(
                r["mark_status"] == "fresh" and not r["fx_supported"] for r in positions
            ),
            "currencies": per_currency,
            "cash": cash,
        },
    )


def _group_summary(positions, full, cap, key):
    groups = {}
    unknown = []
    for p in positions:
        ident = p[key]
        if ident is None:
            unknown.append(p)
        else:
            groups.setdefault(ident, []).append(p)
    missing = sum(
        (p["current_base_value_minor"] for p in unknown if p["current_base_value_minor"] is not None),
        Fraction(0),
    )
    unknown_unpriced = sum(p["current_base_value_minor"] is None for p in unknown)
    complete_mapping = not unknown
    results = []
    for ident, rows in sorted(groups.items()):
        known = sum(
            (p["current_base_value_minor"] for p in rows if p["current_base_value_minor"] is not None),
            Fraction(0),
        )
        unpriced = sum(p["current_base_value_minor"] is None for p in rows)
        lower = upper = exact = None
        if full is not None:
            lower = known / full
            upper = (known + missing) / full
            if not 0 <= lower <= upper <= 1:
                raise ArithmeticError("concentration bounds fail exact full-NAV reconciliation")
            exact = lower if complete_mapping else None
        if cap is None:
            cap_status = "not_stipulated"
        elif full is None:
            cap_status = "withheld_incomplete_nav"
        elif lower > Fraction(cap, _BPS):
            cap_status = "known_weight_already_breaches"
        elif upper <= Fraction(cap, _BPS):
            cap_status = "upper_bound_not_above_cap"
        else:
            cap_status = "unmapped_mass_prevents_determination"
        results.append(
            {
                "group": ident,
                "instrument_count": len(rows),
                "instruments": [p["instrument"] for p in rows],
                "known_current_base_subtotal_minor": known,
                "unvalued_instruments": unpriced,
                "complete_group_weight": exact,
                "group_weight_lower_bound": lower,
                "group_weight_upper_bound": upper,
                "cap_status": cap_status,
            }
        )
    known_total = sum(
        (p["current_base_value_minor"] for p in positions if p["current_base_value_minor"] is not None),
        Fraction(0),
    )
    if sum((g["known_current_base_subtotal_minor"] for g in results), Fraction(0)) + missing != known_total:
        raise ArithmeticError("mapped and unmapped known value do not exactly partition marked holdings")
    if full is None:
        status = "withheld_incomplete_nav"
    elif cap is None:
        status = "not_stipulated"
    elif any(r["cap_status"] == "known_weight_already_breaches" for r in results):
        status = "known_weight_already_breaches"
    elif not complete_mapping:
        status = "withheld_incomplete_mapping"
    else:
        status = "complete_declared_mapping_not_above_cap"
    return {
        "groups": results,
        "mapping_complete": complete_mapping,
        "unmapped_position_count": len(unknown),
        "unmapped_unvalued_position_count": unknown_unpriced,
        "unmapped_known_current_base_minor": missing,
        "unmapped_weight_of_complete_nav": missing / full if full is not None else None,
        "unseen_group_weight_upper_bound": missing / full if full is not None else None,
        "cap_bps": cap,
        "portfolio_cap_status": status,
        "exact_concentration_withheld": full is None or not complete_mapping,
    }


def _serial(value, key=None):
    if isinstance(value, Fraction) or (
        type(value) is int and isinstance(key, str) and key.endswith("_minor")
    ):
        return rational(value)
    if isinstance(value, dict):
        return {k: _serial(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_serial(v) for v in value]
    return value


def audit(intake_blob: bytes, security_blob: bytes, mapping_blob: bytes) -> dict:
    """Private fixed-basket concentration, with full NAV/weights withheld when unsupported."""
    intake = admit_intake(intake_blob)
    fixture = intake.fixture
    doc = master._json(security_blob)
    families, _ = master._admit(doc)
    mapping = strict_json(mapping_blob)
    fields(mapping, _MAP_FIELDS)
    if mapping["schema"] != SCHEMA or mapping["classification"] != doc["classification"]:
        raise ValueError("mapping must declare compatible security-master scope")
    if (
        mapping["intake_sha256"] != _hash(intake_blob)
        or mapping["security_master_sha256"] != _hash(security_blob)
        or mapping["valuation_at"] != fixture.closing_at
    ):
        raise ValueError("mapping must pin exact intake, security master and valuation instant")
    for key in ("issuer_cap_bps", "sector_cap_bps"):
        if mapping[key] is not None:
            bounded_int(mapping[key], key, 0, _BPS)
    instruments = {p.symbol for p in fixture.positions}
    binds = _claims(mapping["position_bindings"], bindings=True, instruments=instruments)
    sectors = _claims(mapping["issuer_sector_claims"], bindings=False, instruments=instruments)
    if {r["claim_id"] for r in binds} & {r["claim_id"] for r in sectors}:
        raise ValueError("duplicate binding/sector claim identifier")
    t = master._utc(fixture.closing_at)
    binding = master._identity_at(binds, t)
    sector_selected = master._identity_at(sectors, t)
    native, rows, coverage = _valuation_coverage(fixture)
    pos = {p.symbol: p for p in fixture.positions}
    binding_by_id = {r["claim_id"]: r for r in binds}
    for r in rows:
        security, status, binding_id = _identity(pos[r["instrument"]], binding, families["identities"], t)
        r.update(
            binding_claim_id=binding_id,
            binding_receipt_sha256=binding_by_id[binding_id]["receipt_sha256"] if binding_id else None,
            identity_status=status,
            security_id=security["security_id"] if security else None,
            economic_issuer_id=security["issuer_id"] if security else None,
            security_identity_claim_id=security["claim_id"] if security else None,
        )
        if security is None:
            sector, reason = None, "issuer_identity_unresolved"
        else:
            sector, reason = _choose(*sector_selected, "issuer_id", security["issuer_id"])
        r.update(
            sector_id=sector["sector_id"] if sector else None,
            sector_status=reason,
            sector_claim_id=sector["claim_id"] if sector else None,
            sector_receipt_sha256=sector["receipt_sha256"] if sector else None,
        )
        r["complete_nav_weight"] = (
            r["current_base_value_minor"] / native.nav_minor if native.nav_minor is not None else None
        )
    body = {
        "schema": "quantai-private-issuer-concentration-report-v1",
        "classification": mapping["classification"],
        "scope": "fixed long-only portfolio and declared dated equity-linked issuer/sector mapping; no independent source verification",
        "intake_sha256": _hash(intake_blob),
        "security_master_sha256": _hash(security_blob),
        "mapping_sha256": _hash(mapping_blob),
        "valuation_at": fixture.closing_at,
        "base_currency": fixture.base_currency,
        "coverage": coverage,
        "positions": rows,
        "issuer_concentration": _group_summary(
            rows, native.nav_minor, mapping["issuer_cap_bps"], "economic_issuer_id"
        ),
        "sector_concentration": _group_summary(
            rows, native.nav_minor, mapping["sector_cap_bps"], "sector_id"
        ),
        "limitations": "Stale references are obsolete amounts, never current NAV or risk weights. Unpriced mass is unknown; known subvalues are not portfolio NAV. Caps are caller-stipulated model bounds, not investment advice.",
    }
    serialized = _serial(body)
    return serialized | {"receipt_sha256": sha(serialized)}
