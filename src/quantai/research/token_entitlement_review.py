"""Fictional token identity, migration and distribution entitlement review.

No blockchain/wallet/venue connection or real account activity. A narrow
single opening snapshot is authoritative only inside the stipulated model;
all later unit changes require separately observed fictional settlement.
"""

from __future__ import annotations

import hashlib
import re
from fractions import Fraction

from quantai.multicurrency.model import array, bounded_int, clock, fields, rational, sha, strict_json, symbol

SCHEMA = "quantai-fictional-token-entitlement-v1"
MAX_ATOMIC = 10**18
RATIO_MAX = 10**9


def _id(x):
    symbol(x)
    if not x.startswith("FICT_"):
        raise ValueError("fictional symbolic identity required (no live address)")
    return x


def _receipt(x):
    if type(x) is not str or not re.fullmatch(r"[a-f0-9]{64}", x):
        raise ValueError("explicit declared source receipt SHA-256 required")
    return x


def _chronology(event, observed):
    a, b = clock(event), clock(observed)
    if a > b:
        raise ValueError("observation precedes declared source event")
    return a, b


def _ratio(a, b):
    return Fraction(
        bounded_int(a, "positive ratio numerator", 1, RATIO_MAX),
        bounded_int(b, "positive ratio denominator", 1, RATIO_MAX),
    )


def _atomic(x, name, low=0):
    return bounded_int(x, name, low, MAX_ATOMIC)


def _known(row, at):
    return clock(row["observed_at"]) < at


def _parse(d):
    fields(
        d,
        {
            "schema",
            "classification",
            "base_currency",
            "max_mark_age_seconds",
            "registry",
            "opening",
            "actions",
            "entitlements",
            "settlements",
            "marks",
            "reviews",
        },
    )
    if (
        d["schema"] != SCHEMA
        or d["classification"] != "fictional_single_opening_snapshot"
        or d["base_currency"] != "USD"
    ):
        raise ValueError("fictional single-snapshot USD reference research only")
    bounded_int(d["max_mark_age_seconds"], "mark age", 1, 86400 * 31)
    reg, contracts = {}, set()
    for r in array(d["registry"], 24, minimum=2):
        fields(
            r,
            {
                "asset",
                "chain",
                "contract",
                "ticker",
                "decimals",
                "effective_at",
                "published_at",
                "observed_at",
                "receipt_sha256",
            },
        )
        key = _id(r["asset"])
        ident = (_id(r["chain"]), _id(r["contract"]))
        if key in reg or ident in contracts:
            raise ValueError(
                "duplicate immutable native chain-contract identity; use distinct fictional versions"
            )
        symbol(r["ticker"])
        bounded_int(r["decimals"], "native atomic decimals", 0, 12)
        clock(r["effective_at"])
        _chronology(r["published_at"], r["observed_at"])
        _receipt(r["receipt_sha256"])
        reg[key] = r
        contracts.add(ident)
    op = d["opening"]
    fields(op, {"snapshot", "scope", "snapshot_at", "observed_at", "receipt_sha256", "balances"})
    _id(op["snapshot"])
    _id(op["scope"])
    _receipt(op["receipt_sha256"])
    snap, opening_seen = _chronology(op["snapshot_at"], op["observed_at"])
    opening = {}
    known_at_open = {k for k, r in reg.items() if clock(r["effective_at"]) <= snap and _known(r, snap)}
    for b in array(op["balances"], 24):
        fields(b, {"asset", "atomic"})
        a = b["asset"]
        if a not in known_at_open or a in opening:
            raise ValueError("opening requires distinct prior-known effective native identities")
        opening[a] = _atomic(b["atomic"], "opening native atomic units")
    if set(opening) != known_at_open:
        raise ValueError("complete declared opening identity inventory required, including zero balances")
    actions, migrations, economic = {}, set(), set()
    claims_receipts = {op["receipt_sha256"]}

    def receipt(r):
        h = _receipt(r["receipt_sha256"])
        if h in claims_receipts:
            raise ValueError("duplicate action/eligibility/settlement evidence receipt")
        claims_receipts.add(h)

    for r in array(d["actions"], 24):
        fields(
            r,
            {
                "id",
                "kind",
                "source_asset",
                "target_asset",
                "snapshot",
                "effective_at",
                "published_at",
                "observed_at",
                "new_major_per_old_num",
                "new_major_per_old_den",
                "receipt_sha256",
            },
        )
        k = _id(r["id"])
        a, b = r["source_asset"], r["target_asset"]
        if k in actions or a not in opening or b not in reg or a == b or r["snapshot"] != op["snapshot"]:
            raise ValueError("action needs distinct declared opening and target identity and exact snapshot")
        if r["kind"] not in ("migration", "fork", "airdrop"):
            raise ValueError("unsupported fictional token action")
        key = (r["kind"], a, b, r["snapshot"])
        if key in economic:
            raise ValueError("duplicate economic entitlement")
        economic.add(key)
        effective = clock(r["effective_at"])
        _chronology(r["published_at"], r["observed_at"])
        if effective <= snap or clock(reg[b]["effective_at"]) > effective:
            raise ValueError("action effective clock or target registry effective scope differs")
        _ratio(r["new_major_per_old_num"], r["new_major_per_old_den"])
        if r["kind"] == "migration":
            if a in migrations:
                raise ValueError("duplicate competing migration from opening identity")
            migrations.add(a)
        receipt(r)
        actions[k] = r
    # Fixed snapshot semantics cannot chain a received reward as input to
    # another action. No rolling position or inferred chain snapshots.
    if {a["target_asset"] for a in actions.values()} & {a["source_asset"] for a in actions.values()}:
        raise ValueError("dependent rolling token action requires separate observed snapshot; unsupported")
    claims = {}
    for r in array(d["entitlements"], 24):
        fields(
            r,
            {
                "action",
                "snapshot",
                "source_at",
                "observed_at",
                "scope",
                "eligibility",
                "snapshot_atomic",
                "entitled_source_atomic",
                "receipt_sha256",
            },
        )
        k = r["action"]
        if k not in actions or k in claims or r["snapshot"] != op["snapshot"] or r["scope"] != op["scope"]:
            raise ValueError("duplicate or unlinked scope/snapshot entitlement")
        source, _ = _chronology(r["source_at"], r["observed_at"])
        if (
            source < snap
            or _atomic(r["snapshot_atomic"], "claimed snapshot units") != opening[actions[k]["source_asset"]]
        ):
            raise ValueError("entitlement units do not reconcile to explicit opening snapshot")
        elig, n = r["eligibility"], r["entitled_source_atomic"]
        if elig == "eligible":
            if _atomic(n, "eligible source atomic units", 1) > r["snapshot_atomic"]:
                raise ValueError("entitlement exceeds opening units")
        elif elig == "ineligible":
            if type(n) is not int or n != 0:
                raise ValueError("ineligible claim must stipulate exactly zero")
        elif elig == "unknown":
            if n is not None:
                raise ValueError("unknown eligibility cannot invent quantity")
        else:
            raise ValueError("explicit fictional eligibility scope required")
        receipt(r)
        claims[k] = r
    settlements = {}
    for r in array(d["settlements"], 24):
        fields(
            r,
            {
                "action",
                "scope",
                "source_at",
                "observed_at",
                "old_debit_atomic",
                "new_credit_atomic",
                "receipt_sha256",
            },
        )
        k = r["action"]
        if k not in actions or k in settlements or r["scope"] != op["scope"]:
            raise ValueError("duplicate or unlinked single full settlement")
        event, _ = _chronology(r["source_at"], r["observed_at"])
        if event < clock(actions[k]["effective_at"]):
            raise ValueError("settlement before effective action")
        _atomic(r["old_debit_atomic"], "observed fictional old debit")
        _atomic(r["new_credit_atomic"], "observed fictional new credit")
        receipt(r)
        settlements[k] = r
    marks = {}
    for r in array(d["marks"], 256):
        fields(
            r,
            {
                "asset",
                "source_at",
                "observed_at",
                "reference_num",
                "reference_den",
                "status",
                "receipt_sha256",
            },
        )
        k = r["asset"]
        if k not in reg:
            raise ValueError("mark requires declared native identity")
        a, b = _chronology(r["source_at"], r["observed_at"])
        if a < clock(reg[k]["effective_at"]):
            raise ValueError("reference mark predates native asset effective time")
        seq = marks.setdefault(k, [])
        if seq and (a <= clock(seq[-1]["source_at"]) or b <= clock(seq[-1]["observed_at"])):
            raise ValueError("ambiguous mark chronology")
        if r["status"] == "unknown":
            if r["reference_num"] is not None or r["reference_den"] is not None:
                raise ValueError("missing reference cannot carry a price")
        elif r["status"] in ("stipulated_realizable_reference", "restricted_reference"):
            _ratio(r["reference_num"], r["reference_den"])
        else:
            raise ValueError("explicit reference realizability required")
        _receipt(r["receipt_sha256"])
        seq.append(r)
    last = opening_seen
    for r in array(d["reviews"], 32, minimum=1):
        fields(r, {"at", "coverage"})
        at = clock(r["at"])
        if at <= last or r["coverage"] not in ("complete_declared_scope", "incomplete"):
            raise ValueError("ordered post-observation review and explicit coverage required")
        last = at
    return reg, opening, actions, claims, settlements, marks


def _review(d, parsed, r):
    reg, opening, actions, claims, settlements, marks = parsed
    at = clock(r["at"])
    known_reg = {k: v for k, v in reg.items() if _known(v, at)}
    known_actions = {k: v for k, v in actions.items() if _known(v, at)}
    known_claims = {k: v for k, v in claims.items() if _known(v, at)}
    known_settlements = {k: v for k, v in settlements.items() if _known(v, at)}
    holdings = dict(opening)
    orphan_known_ids = sorted((set(known_claims) | set(known_settlements)) - set(known_actions))
    complete = r["coverage"] == "complete_declared_scope" and not orphan_known_ids
    details = []
    for k, a in sorted(known_actions.items(), key=lambda item: (item[1]["effective_at"], item[0])):
        c = known_claims.get(k)
        s = known_settlements.get(k)
        state = "announced_not_effective"
        due = rem = None
        credit = debit = 0
        if clock(a["effective_at"]) <= at:
            if a["target_asset"] not in known_reg:
                state = "target_identity_unavailable"
            elif c is None or c["eligibility"] == "unknown":
                state = "entitlement_unresolved"
            elif c["eligibility"] == "ineligible":
                state = "declared_ineligible" if s is None else "settlement_without_entitlement"
            else:
                old, new = reg[a["source_asset"]], known_reg[a["target_asset"]]
                due = Fraction(
                    c["entitled_source_atomic"] * 10 ** new["decimals"], 10 ** old["decimals"]
                ) * _ratio(a["new_major_per_old_num"], a["new_major_per_old_den"])
                whole = due.numerator // due.denominator
                if whole > MAX_ATOMIC:
                    raise ValueError("target atomic entitlement exceeds bound")
                if s is None:
                    state = "awaiting_observed_settlement"
                else:
                    expected_debit = c["entitled_source_atomic"] if a["kind"] == "migration" else 0
                    if (
                        s["old_debit_atomic"] != expected_debit
                        or s["new_credit_atomic"] != whole
                        or holdings[a["source_asset"]] < expected_debit
                    ):
                        state = "settlement_quantity_conflict"
                    else:
                        debit, credit = expected_debit, whole
                        holdings[a["source_asset"]] -= debit
                        holdings[a["target_asset"]] = _atomic(
                            holdings.get(a["target_asset"], 0) + credit, "closing target native atomic units"
                        )
                        rem = due - whole
                        state = "settled_whole_fraction_unresolved" if rem else "settled_declared_units"
            if state not in ("declared_ineligible", "settled_declared_units"):
                complete = False
        details.append(
            {
                "action": k,
                "kind": a["kind"],
                "source_asset": a["source_asset"],
                "target_asset": a["target_asset"],
                "snapshot": a["snapshot"],
                "effective_at": a["effective_at"],
                "notice_published_at": a["published_at"],
                "notice_observed_at": a["observed_at"],
                "notice_receipt_sha256": a["receipt_sha256"],
                "new_major_per_old": rational(_ratio(a["new_major_per_old_num"], a["new_major_per_old_den"])),
                "entitlement_observed_at": None if c is None else c["observed_at"],
                "entitlement_receipt_sha256": None if c is None else c["receipt_sha256"],
                "entitled_source_atomic": None if c is None else c["entitled_source_atomic"],
                "settlement_observed_at": None if s is None else s["observed_at"],
                "settlement_receipt_sha256": None if s is None else s["receipt_sha256"],
                "eligibility": None if c is None else c["eligibility"],
                "state": state,
                "entitled_target_atomic": rational(due),
                "claimed_old_debit_atomic": None if s is None else s["old_debit_atomic"],
                "claimed_new_credit_atomic": None if s is None else s["new_credit_atomic"],
                "applied_old_debit_atomic": debit,
                "applied_new_credit_atomic": credit,
                "unresolved_fractional_target_atomic": rational(rem),
            }
        )
    # With incomplete global coverage the known subtotal is a diagnostic,
    # never a reconstructed economic portfolio NAV.
    independently_reconciled = dict(opening)
    for row in details:
        independently_reconciled[row["source_asset"]] -= row["applied_old_debit_atomic"]
        if row["state"] in ("settled_declared_units", "settled_whole_fraction_unresolved"):
            independently_reconciled[row["target_asset"]] = (
                independently_reconciled.get(row["target_asset"], 0) + row["applied_new_credit_atomic"]
            )
    if independently_reconciled != holdings:
        raise ArithmeticError("native unit opening/debit/credit bridge failed")
    known_marks = {k: [m for m in seq if _known(m, at)] for k, seq in marks.items()}
    known_marks = {k: seq for k, seq in known_marks.items() if seq}

    subtotal = Fraction(0)
    unpriced = []
    refs = []
    for k, units in sorted(holdings.items()):
        if not units:
            continue
        m = next(reversed(known_marks.get(k, [])), None)
        value = None
        if (
            m is None
            or m["status"] == "unknown"
            or (at - clock(m["source_at"])).total_seconds() > d["max_mark_age_seconds"]
        ):
            unpriced.append(k)
            complete = False
            status = (
                "unobserved_reference"
                if m is None
                else ("explicit_unknown_reference" if m["status"] == "unknown" else "stale_reference")
            )
        else:
            value = Fraction(units, 10 ** reg[k]["decimals"]) * _ratio(m["reference_num"], m["reference_den"])
            status = m["status"]
            if status != "stipulated_realizable_reference":
                unpriced.append(k)
                complete = False
            else:
                subtotal += value
        refs.append(
            {
                "asset": k,
                "atomic": units,
                "status": status,
                "conditional_reference_minor": rational(value),
                "mark_source_at": None if m is None else m["source_at"],
                "mark_observed_at": None if m is None else m["observed_at"],
                "mark_receipt_sha256": None if m is None else m["receipt_sha256"],
                "mark_age_seconds": None if m is None else int((at - clock(m["source_at"])).total_seconds()),
            }
        )
    prefix = {
        "registry": list(known_reg.values()),
        "opening": d["opening"],
        "actions": list(known_actions.values()),
        "entitlements": list(known_claims.values()),
        "settlements": list(known_settlements.values()),
        "marks": known_marks,
        "review": r,
    }
    return {
        "review_at": r["at"],
        "known_prefix_sha256": sha(prefix),
        "coverage": r["coverage"],
        "observed_entitlement_or_settlement_without_known_notice": orphan_known_ids,
        "exact_opening_plus_applied_settlement_unit_bridge": True,
        "known_registry_identities": [
            {
                "asset": v["asset"],
                "chain": v["chain"],
                "contract": v["contract"],
                "ticker": v["ticker"],
                "decimals": v["decimals"],
                "effective_at": v["effective_at"],
                "published_at": v["published_at"],
                "observed_at": v["observed_at"],
                "receipt_sha256": v["receipt_sha256"],
            }
            for v in known_reg.values()
        ],
        "opening_plus_supported_settlement_atomic": holdings,
        "actions": details,
        "position_references": refs,
        "unpriced_or_restricted_asset_ids": unpriced,
        "supported_reference_subtotal_minor_not_total": rational(subtotal),
        "conditional_complete_reference_total_minor": rational(subtotal) if complete else None,
        "status": "complete_conditional_reference_scope" if complete else "withheld_incomplete_scope",
        "actual_transfer_or_price_authenticated": False,
    }


def audit(raw: bytes):
    d = strict_json(raw)
    parsed = _parse(d)
    body = {
        "schema": SCHEMA + "-report",
        "fixture_file_sha256": hashlib.sha256(raw).hexdigest(),
        "scope": "Fictional single opening snapshot, immutable chain/contract identity and separately observed action settlement. No actual chain, account, token price, trade, transfer or entitlement established.",
        "reviews": [_review(d, parsed, r) for r in d["reviews"]],
        "limitations": [
            "Distinct native contract identities only; no inferred same-ticker fungibility or same-contract version mutation.",
            "Fork/airdrop rights depend on explicit fictional scope policy and opening snapshot; no actual address or wallet.",
            "No rolling snapshot after new credits, gas, tax, execution, or real finality. Fractional atomic rights remain unresolved without invented prices.",
            "Complete scope is solely the caller-declared coverage at review, not proof that no unknown blockchain event occurred. Later observed notices are not used to revise the earlier known prefix.",
        ],
    }
    return {**body, "receipt_sha256": sha(body)}
