"""Cash-flow-aware NAV performance from caller-supplied local valuations.

Not a positions ledger, accounting opinion, broker interface or proof of actual
account correctness. External flows are investor cash contributions/withdrawals;
fees, dividends, FX and internal transfers must already be reflected in NAV.
"""
from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation, localcontext

import numpy as np
from scipy.optimize import brentq

SHA = re.compile(r"[0-9a-f]{64}\Z")
AMOUNT = re.compile(r"-?(?:0|[1-9]\d{0,17})(?:\.\d{1,8})?\Z")
YEAR_SECONDS = 365.2425 * 86400


def _stamp(raw):
    if type(raw) is not str or "T" not in raw or not raw.endswith(("Z", "+00:00")):
        raise ValueError("valuation requires explicit UTC timestamps")
    return datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(UTC)


def _amount(raw, places):
    if type(raw) is not str or not AMOUNT.fullmatch(raw):
        raise ValueError("money must be a bounded plain decimal string, not a float")
    value = Decimal(raw)
    quantum = Decimal(1).scaleb(-places)
    if value != value.quantize(quantum):
        raise ValueError("money contains units smaller than the declared precision")
    return value.quantize(quantum)


def _digest_or_none(raw, required):
    if raw is None and not required:
        return
    if type(raw) is not str or not SHA.fullmatch(raw):
        raise ValueError("local statement and rights evidence requires SHA-256 commitments")


def money_weighted_rate(times, flows):
    """Unique-root XIRR only for one sign change of aggregated dated cash flows.

    Cash flow signs are from the investor's perspective: contributions negative,
    withdrawals and terminal liquidation positive. Root-search variable is the
    logarithm of the annual gross growth factor. Multiple sign changes can imply
    zero, one, or several IRRs; the routine intentionally does not pick one.
    """
    times = np.asarray(times, dtype=float)
    flows = np.asarray(flows, dtype=float)
    if times.ndim != 1 or flows.ndim != 1:
        raise ValueError("XIRR inputs must be one-dimensional")
    if (len(times) != len(flows) or len(times) < 2 or not np.isfinite(times).all()
            or not np.isfinite(flows).all() or times[0] != 0 or np.any(np.diff(times) <= 0)):
        raise ValueError("XIRR requires finite cashflows on distinct increasing elapsed dates from zero")
    signs = [int(np.sign(x)) for x in flows if x != 0]
    changes = sum(a != b for a, b in zip(signs[:-1], signs[1:], strict=True))
    result = {"annualized_rate": None, "sign_changes": changes, "status": "undefined_no_opposing_flows"}
    if changes != 1 or signs[0] != -1 or signs[-1] != 1:
        if changes > 1:
            result["status"] = "withheld_possible_multiple_or_no_roots"
        return result
    # Positive scaling by the largest exponent prevents overflow while
    # preserving every root and the NPV sign. Monetary input is normalized.
    nonzero = flows != 0
    times, flows = times[nonzero], flows[nonzero]
    scale = np.max(np.abs(flows))
    f = flows / scale

    def npv(log_rate):
        exponent = -times * log_rate
        return float(np.dot(f, np.exp(exponent - exponent.max())))

    lo, hi = -1., 1.
    while np.sign(npv(lo)) == np.sign(npv(hi)) and npv(lo) != 0 and hi < 1024:
        lo *= 2
        hi *= 2
    if np.sign(npv(lo)) == np.sign(npv(hi)) and npv(lo) != 0:
        result["status"] = "withheld_root_outside_numerical_bracket"
        return result
    root = brentq(npv, lo, hi, xtol=1e-13)
    try:
        rate = math.expm1(root)
    except OverflowError:
        rate = math.inf
    if not math.isfinite(rate) or rate <= -1.:
        result["status"] = "withheld_rate_outside_finite_representation"
        return result
    return {**result, "annualized_rate": rate, "status": "unique_sign_change_root",
            "normalized_scaled_npv_residual": abs(npv(root))}


def reconcile_cashflow_performance(payload: dict) -> dict:
    required = {"schema", "data_scope", "currency", "decimal_places", "fee_basis", "fee_basis_note",
                "initial_time", "initial_nav", "opening_receipt_sha256", "rights_receipt_sha256", "periods"}
    if type(payload) is not dict or set(payload) != required or payload["schema"] != "quantai-dated-nav-v1":
        raise ValueError("exact quantai-dated-nav-v1 fields required")
    if payload["data_scope"] not in {"synthetic", "locally_authorized_research"}:
        raise ValueError("research-only data scope required")
    real = payload["data_scope"] == "locally_authorized_research"
    currency = payload["currency"]
    if type(currency) is not str or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("single explicitly declared valuation currency required")
    places = payload["decimal_places"]
    if type(places) is not int or not 0 <= places <= 8:
        raise ValueError("decimal_places must be an integer from 0 through 8")
    if (payload["fee_basis"] not in {"gross_of_fees", "net_of_trading_costs", "net_of_all_stated_fees"}
            or type(payload["fee_basis_note"]) is not str or not payload["fee_basis_note"].strip()):
        raise ValueError("declare exactly which fees are reflected in valuations")
    _digest_or_none(payload["opening_receipt_sha256"], real)
    _digest_or_none(payload["rights_receipt_sha256"], real)
    periods = payload["periods"]
    if type(periods) is not list or not 1 <= len(periods) <= 10000:
        raise ValueError("bounded nonempty ordered valuation periods required")
    start = prior_time = _stamp(payload["initial_time"])
    try:
        with localcontext() as ctx:
            ctx.prec = 50
            opening = prior = _amount(payload["initial_nav"], places)
            if opening <= 0:
                raise ValueError("initial NAV must be positive")
            linked = Decimal(1)
            positive, withdrawn = _amount("0", places), _amount("0", places)
            investor_flows = [-opening]
            times = [0.]
            seen_receipts = set()
            for i, row in enumerate(periods):
                if type(row) is not dict or set(row) != {"at", "pre_flow_nav", "external_flow", "post_flow_nav", "valuation_receipt_sha256"}:
                    raise ValueError("each period needs a valuation immediately before and after its external flow")
                end = _stamp(row["at"])
                if end <= prior_time:
                    raise ValueError("valuation dates must be strictly increasing")
                _digest_or_none(row["valuation_receipt_sha256"], real)
                if real:
                    seen_receipts.add(row["valuation_receipt_sha256"])
                pre, flow, post = (_amount(row[key], places) for key in ("pre_flow_nav", "external_flow", "post_flow_nav"))
                if min(pre, post) < 0 or pre + flow != post:
                    raise ValueError("post-flow NAV must reconcile exactly to pre-flow NAV plus external flow")
                if prior <= 0 or (min(pre, post) == 0 and i < len(periods)-1):
                    raise ValueError("capital was extinguished; separate performance segments are required")
                linked *= pre / prior
                if flow > 0:
                    positive += flow
                elif flow < 0:
                    withdrawn -= flow
                prior = post
                prior_time = end
                times.append((end-start).total_seconds() / YEAR_SECONDS)
                investor_flows.append(-flow)
            if real and payload["opening_receipt_sha256"] in seen_receipts:
                raise ValueError("opening snapshot must have a separate evidence commitment from period valuations")
            # Liquidation immediately after the final flow, netted at identical timestamp.
            investor_flows[-1] += prior
            pnl = prior - opening - positive + withdrawn
            if linked.is_zero():
                annual_twr = -1.
            else:
                exponent = float(linked.ln()) / times[-1]
                try:
                    annual_twr = math.expm1(exponent)
                except OverflowError:
                    annual_twr = math.inf
            twr = float(linked - 1)
            mwrr = money_weighted_rate(np.asarray(times), np.asarray([float(f) for f in investor_flows]))
            return {"schema": "quantai-dated-nav-performance-v1", "data_scope_declared_by_caller": payload["data_scope"],
                    "currency": currency, "decimal_places": places, "valuation_fee_basis_declared": payload["fee_basis"],
                    "fee_basis_note": payload["fee_basis_note"], "periods": len(periods), "elapsed_years_act3652425": times[-1],
                    "opening_nav": str(opening), "closing_nav": str(prior), "contributions": str(positive),
                    "withdrawals": str(withdrawn), "gain_after_external_flows": str(pnl),
                    "time_weighted_total_return": twr if math.isfinite(twr) else None,
                    "time_weighted_annualized_return": annual_twr if math.isfinite(annual_twr) else None,
                    "money_weighted": mwrr, "flow_convention": "period-end pre-flow valuation, then investor flow, then post-flow valuation",
                    "reconciled_external_flow_identities": len(periods), "independent_statement_reconciled": False,
                    "source_rights_verified": False, "actual_account_verified": False, "commercial_release_cleared": False}
    except InvalidOperation as exc:
        raise ValueError("decimal valuation arithmetic failed") from exc
