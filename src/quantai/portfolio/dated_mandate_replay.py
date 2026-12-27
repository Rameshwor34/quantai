"""Append-only fictional mandate revisions and exact B19 predecessor decisions."""

from __future__ import annotations

import hashlib

from quantai.multicurrency.model import array, bounded_int, clock, fields, sha, strict_json, symbol
from quantai.portfolio.lot_rebalance import BPS, _admit, _receipt, _replay_transition, optimize_lot_rebalance

SCHEMA = "quantai-dated-mandate-replay-v1"
_POLICY_KEYS = {
    "min_free_cash_weight_bps",
    "turnover_cap_bps",
    "objective",
    "target_cash_weight_bps",
    "target_asset_weight_bps",
    "tracking_cost_penalty_bps",
}
_ASSET_POLICY_KEYS = {"eligible", "min_weight_bps", "max_weight_bps"}
_REV_FIELDS = {
    "id",
    "effective_at",
    "observed_at",
    "source_receipt_sha256",
    "prior_revision_sha256",
    "policy",
    "revision_sha256",
}


def policy_for(case):
    """Exact mandate subset of the native B19 input (not marks or forecasts)."""
    return {
        **{k: case[k] for k in sorted(_POLICY_KEYS)},
        "assets": {a["symbol"]: {k: a[k] for k in sorted(_ASSET_POLICY_KEYS)} for a in case["assets"]},
    }


def _policy(p):
    fields(p, _POLICY_KEYS | {"assets"})
    bounded_int(p["min_free_cash_weight_bps"], "free cash floor", 0, BPS)
    bounded_int(p["turnover_cap_bps"], "gross turnover cap", 0, 2 * BPS)
    penalty = bounded_int(p["tracking_cost_penalty_bps"], "tracking cost penalty", 0, 10 * BPS)
    if p["objective"] not in ("robust_wealth", "target_tracking") or (
        p["objective"] == "robust_wealth" and penalty
    ):
        raise ValueError("invalid mandate objective")
    assets = p["assets"]
    if type(assets) is not dict or not 1 <= len(assets) <= 24:
        raise ValueError("complete bounded declared mandate asset axis required")
    for k, v in assets.items():
        symbol(k)
        fields(v, _ASSET_POLICY_KEYS)
        if type(v["eligible"]) is not bool:
            raise ValueError("explicit mandate eligibility required")
        low = bounded_int(v["min_weight_bps"], "asset floor", 0, BPS)
        bounded_int(v["max_weight_bps"], "asset cap", low, BPS)
    if sum(a["min_weight_bps"] for a in assets.values()) + p["min_free_cash_weight_bps"] > BPS:
        raise ValueError("mandate floors exceed full equity")
    target, cash = p["target_asset_weight_bps"], p["target_cash_weight_bps"]
    if (target is None) != (cash is None) or (target is None and p["objective"] == "target_tracking"):
        raise ValueError("complete mandate target required for target tracking")
    if target is not None:
        fields(target, set(assets))
        bounded_int(cash, "target cash", 0, BPS)
        if cash + sum(bounded_int(v, "target asset", 0, BPS) for v in target.values()) != BPS:
            raise ValueError("mandate targets must sum to 10000 bp")


def revision_digest(row):
    return sha({k: v for k, v in row.items() if k != "revision_sha256"})


def _revisions(rows):
    array(rows, 32, minimum=1)
    last = None
    ids = set()
    axis = None
    for r in rows:
        fields(r, _REV_FIELDS)
        ident = symbol(r["id"])
        observed, effective = clock(r["observed_at"]), clock(r["effective_at"])
        _policy(r["policy"])
        if axis is None:
            axis = set(r["policy"]["assets"])
        if axis != set(r["policy"]["assets"]):
            raise ValueError("mandate revision may not silently change stable inventory axis")
        if ident in ids or r["prior_revision_sha256"] != (last["revision_sha256"] if last else None):
            raise ValueError("revision predecessor or identity differs")
        if last and (observed <= clock(last["observed_at"]) or effective <= clock(last["effective_at"])):
            raise ValueError("strictly increasing revision observation and effective ordering required")
        _receipt(r["source_receipt_sha256"], "declared mandate source")
        if r["revision_sha256"] != revision_digest(r):
            raise ValueError("revision digest differs")
        last = r
        ids.add(ident)
    return rows


def _asof(revisions, at):
    known = [r for r in revisions if clock(r["observed_at"]) < at]
    active = [r for r in known if clock(r["effective_at"]) <= at]
    return (known[-1] if known else None), (active[-1] if active else None)


def _withdrawal(row, previous, at):
    if row is None:
        return 0
    fields(row, {"minor", "stipulated_at", "observed_at", "receipt_sha256"})
    amount = bounded_int(row["minor"], "positive fictional withdrawal", 1)
    _receipt(row["receipt_sha256"], "stipulated withdrawal")
    event, observed = clock(row["stipulated_at"]), clock(row["observed_at"])
    if previous is None or not clock(previous["decision_at"]) < event <= observed <= at:
        raise ValueError("withdrawal must be explicitly stipulated and known between decisions")
    return amount


def audit(raw: bytes):
    spec = strict_json(raw)
    fields(spec, {"schema", "classification", "revisions", "decisions"})
    if spec["schema"] != SCHEMA or spec["classification"] != "fictional_append_only_mandate":
        raise ValueError("fictional mandate revision ledger required")
    revisions = _revisions(spec["revisions"])
    rows = []
    previous = None
    previous_digest = None
    previous_policy = None
    blocker = None
    for step, item in enumerate(array(spec["decisions"], 12, minimum=1)):
        fields(
            item,
            {
                "case",
                "known_revision_head_sha256",
                "active_revision_sha256",
                "prior_decision_sha256",
                "settled_previous_minor",
                "withdrawal",
            },
        )
        case = item["case"]
        if case.get("data_scope") != "stipulated_model_scenario":
            raise ValueError("fictional rebalance cases only")
        if item["prior_decision_sha256"] != previous_digest:
            raise ValueError("prior decision receipt differs; do not rewrite predecessor")
        at = clock(case["decision_at"])
        known, active = _asof(revisions, at)
        if known is None or active is None:
            raise ValueError("no strictly prior observed effective mandate at decision")
        if (
            item["known_revision_head_sha256"] != known["revision_sha256"]
            or item["active_revision_sha256"] != active["revision_sha256"]
        ):
            raise ValueError("as-of revision receipt differs; no retrospective mandate substitution")
        model = _admit(case)
        if policy_for(case) != active["policy"]:
            raise ValueError("native case constraints differ from admitted dated mandate")
        amount = _withdrawal(item["withdrawal"], previous, at)
        settled = bounded_int(item["settled_previous_minor"], "explicit hypothetical settlement")
        drift = _replay_transition(case, model, settled, previous, withdrawn=amount)
        try:
            native = optimize_lot_rebalance(case)
        except (ValueError, ArithmeticError) as exc:
            # Never relax the new mandate or generate later simulated
            # holdings from a missing closing state. Prior archived rows stay.
            blocker = {
                "step": step,
                "decision_at": case["decision_at"],
                "active_revision_sha256": active["revision_sha256"],
                "prior_decision_sha256": previous_digest,
                "known_revision_head_sha256": known["revision_sha256"],
                "status": "withheld_native_solver_or_certificate",
                "reason": str(exc),
            }
            break
        body = {
            "step": step,
            "decision_at": case["decision_at"],
            "prior_decision_sha256": previous_digest,
            "known_revision_head_sha256": known["revision_sha256"],
            "active_revision_sha256": active["revision_sha256"],
            "active_revision_id": active["id"],
            "active_revision_effective_at": active["effective_at"],
            "active_revision_observed_at": active["observed_at"],
            "active_policy": active["policy"],
            "policy_top_level_keys_changed": (
                None
                if previous_policy is None
                else sorted(k for k in active["policy"] if active["policy"][k] != previous_policy[k])
            ),
            "known_revision_head_id": known["id"],
            "known_revision_head_effective_at": known["effective_at"],
            "known_revision_head_observed_at": known["observed_at"],
            "active_revision_source_receipt_sha256": active["source_receipt_sha256"],
            "settled_previous_minor": settled,
            "withdrawal": item["withdrawal"],
            "withdrawn_free_cash_minor": amount,
            "intervening_model_mark_pnl_minor": drift,
            "native_report": native,
        }
        previous_digest = sha(body)
        rows.append({**body, "decision_sha256": previous_digest})
        previous = native
        previous_policy = active["policy"]
    body = {
        "schema": "quantai-dated-mandate-replay-receipt-v1",
        "scope": "Fictional dated mandate and exact B19 predecessor-state replay; no actual holdings, mandates, external cash flows or execution authenticated.",
        "fixture_file_sha256": hashlib.sha256(raw).hexdigest(),
        "decision_records": rows,
        "blocker": blocker,
        "status": "complete_model_replay" if blocker is None else "stopped_at_unresolved_decision",
        "actual_trade_or_withdrawal_performed": False,
        "limitations": "Strict forward revision effective/observation ordering; late observations apply only to later decisions. No authority, jurisdiction, real withdrawal or actual investor risk preference is inferred.",
    }
    return {**body, "receipt_sha256": sha(body)}
