"""Offline fictional futures margin, roll and calendar spread scenarios.

All prices are *supplied* signed integer ticks and all collateral units
are integer currency minor units. No actual fills or margin schedules.
"""

from __future__ import annotations

from quantai.multicurrency.model import code, symbol
from quantai.research.derivative_economics import day, fields, integer, sequence


def futures_report(payload):
    fields(
        payload,
        {"currency", "opening_collateral_minor", "contracts", "sessions", "calendar_spreads"},
        "futures scenario",
    )
    currency = code(payload["currency"])
    equity = integer(payload["opening_collateral_minor"], "opening collateral minor", 0, 10**15)
    opening = equity
    contracts = {}
    positions = {}
    last_marks = {}
    active_spreads = []
    for c in sequence(payload["contracts"], "contract master", 1, 12):
        fields(
            c,
            {
                "id",
                "underlying",
                "minor_per_tick_per_contract",
                "first_notice",
                "last_trade",
                "expiry",
                "settlement",
            },
            "contract terms",
        )
        name = symbol(c["id"])
        symbol(c["underlying"])
        if name in contracts:
            raise ValueError("duplicate contract")
        integer(c["minor_per_tick_per_contract"], "contract multiplier minor per tick", 1, 10**8)
        last_trade, expiry = day(c["last_trade"]), day(c["expiry"])
        if last_trade > expiry:
            raise ValueError("last trade cannot follow expiry")
        if c["settlement"] == "physical":
            first_notice = day(c["first_notice"])
            if first_notice > expiry:
                raise ValueError("first notice cannot follow expiry")
        elif c["settlement"] == "cash":
            if c["first_notice"] is not None:
                raise ValueError("cash contract has no modeled notice date")
        else:
            raise ValueError("explicit physical/cash settlement")
        contracts[name] = c
        positions[name] = 0
    for sp in sequence(payload["calendar_spreads"], "calendar spread declarations", 0, 12):
        fields(sp, {"near", "deferred"}, "calendar spread")
        near, deferred = sp["near"], sp["deferred"]
        if near not in contracts or deferred not in contracts:
            raise ValueError("spread contract absent")
        a, b = contracts[near], contracts[deferred]
        if (
            a["underlying"] != b["underlying"]
            or a["minor_per_tick_per_contract"] != b["minor_per_tick_per_contract"]
            or day(a["expiry"]) >= day(b["expiry"])
        ):
            raise ValueError("spread requires common underlying/tick scale and ordered maturities")
        if (near, deferred) in active_spreads:
            raise ValueError("duplicate spread")
        active_spreads.append((near, deferred))
    prev = None
    rows = []
    for session in sequence(payload["sessions"], "sessions", 2, 366):
        fields(session, {"date", "marks", "margin", "market_state", "trades"}, "futures session")
        date = day(session["date"])
        if prev is not None and date <= prev:
            raise ValueError("strictly increasing unique session dates required")
        prev = date
        for key in ("marks", "margin", "market_state"):
            if type(session[key]) is not dict or not set(session[key]) <= contracts.keys():
                raise ValueError("unknown futures contract in session")
        marks = {k: integer(v, "settlement ticks", -(10**9), 10**9) for k, v in session["marks"].items()}
        margin = {}
        for k, m in session["margin"].items():
            fields(m, {"initial_minor_per_contract", "maintenance_minor_per_contract"}, "margin terms")
            im = integer(m["initial_minor_per_contract"], "initial margin", 1, 10**13)
            mm = integer(m["maintenance_minor_per_contract"], "maintenance margin", 1, im)
            margin[k] = (im, mm)
        for state in session["market_state"].values():
            if state not in ("open", "locked", "halted", "unknown"):
                raise ValueError("explicit market state required")
        trades = {}
        for tr in sequence(session["trades"], "stipulated session trades", 0, 12):
            fields(tr, {"contract", "delta_contracts", "execution_ticks", "fee_minor"}, "futures trade")
            k = tr["contract"]
            if k not in contracts or k in trades:
                raise ValueError("unique known contract per session trade required")
            q = integer(tr["delta_contracts"], "signed delta contracts", -10000, 10000)
            if q == 0:
                raise ValueError("nonzero trade delta required")
            trades[k] = (
                q,
                integer(tr["execution_ticks"], "execution ticks", -(10**9), 10**9),
                integer(tr["fee_minor"], "stipulated fee", 0, 10**12),
            )
        active = {k for k, q in positions.items() if q != 0} | trades.keys()
        if (
            not active <= marks.keys()
            or not active <= margin.keys()
            or not active <= session["market_state"].keys()
        ):
            raise ValueError("all held or traded contracts require marks, margin terms and market states")
        # No silent extrapolation of missing predecessor marks.
        if any(k not in last_marks for k, q in positions.items() if q):
            raise ValueError("held contracts lack preceding settlement mark")
        mark_pnl = sum(
            q * (marks[k] - last_marks[k]) * contracts[k]["minor_per_tick_per_contract"]
            for k, q in positions.items()
            if q
        )
        equity_before_trades = equity + mark_pnl
        previous_initial = sum(abs(q) * margin[k][0] for k, q in positions.items() if q)
        previous_maintenance = sum(abs(q) * margin[k][1] for k, q in positions.items() if q)
        maintenance_deficit_before_trades = max(0, previous_maintenance - equity_before_trades)
        next_pos = positions.copy()
        gross_trade_pnl = 0
        fees = 0
        reason = []
        for k, (delta, executed, fee) in trades.items():
            c = contracts[k]
            if session["market_state"][k] != "open":
                reason.append(f"{k}: supplied market is not open")
            if date > day(c["last_trade"]):
                reason.append(f"{k}: after last trade")
            if c["first_notice"] is not None and date >= day(c["first_notice"]):
                reason.append(f"{k}: physical delivery/notice outside model")
            next_pos[k] += delta
            if abs(next_pos[k]) > 10000:
                reason.append(f"{k}: position cap exceeded")
            gross_trade_pnl += delta * (marks[k] - executed) * c["minor_per_tick_per_contract"]
            fees += fee
        proposed_initial = sum(abs(q) * margin[k][0] for k, q in next_pos.items() if q)
        proposed_equity = equity_before_trades + gross_trade_pnl - fees
        # Do not allow an opening/increasing/reversing leg unless funded.
        # Closing-only reductions may remain below initial margin; report
        # deficiency explicitly, never simulate a forced liquidation.
        adds_exposure = any(
            (next_pos[k] * positions[k] < 0 or abs(next_pos[k]) > abs(positions[k])) for k in trades
        )
        # Pre-trade collateral is the already-marked opening model ledger,
        # less all stipulated fees. An incoming leg's favorable execution-to-
        # settlement difference is not pre-posted capital. Require both
        # pre-trade and post-batch sufficiency, preserving the existing
        # post-batch reason when both fail. Never cap margin at notional.
        if trades and adds_exposure and proposed_equity < proposed_initial:
            reason.append("insufficient modeled initial margin for adding exposure")
        elif trades and adds_exposure and equity_before_trades - fees < proposed_initial:
            reason.append("insufficient pre-trade modeled initial margin for adding exposure")
        if trades and not adds_exposure and proposed_equity < 0:
            reason.append("modeled reduction would exhaust collateral")
        if reason:
            # This is an atomic *scenario* batch. No inferred partial execution.
            next_pos = positions.copy()
            gross_trade_pnl = fees = 0
            trade_status = "withheld_batch"
        elif trades:
            trade_status = "stipulated_batch_accounted"
        else:
            trade_status = "no_trades"
        # Holding beyond last-trade/first-notice is unsupported; no fictitious
        # expiry settlement. If a blocked batch leaves such a position, stop.
        unsupported = []
        for k, q in next_pos.items():
            if not q:
                continue
            c = contracts[k]
            if date >= day(c["last_trade"]) or (
                c["first_notice"] is not None and date >= day(c["first_notice"])
            ):
                unsupported.append(k)
        if unsupported:
            rows.append(
                {
                    "date": session["date"],
                    "status": "withheld_expiry_or_delivery_exposure",
                    "unsupported_open_contracts": unsupported,
                    "trade_status": trade_status,
                    "withholding_reasons": reason,
                }
            )
            return {
                "scope": "fictional scenario; no assumed expiry settlement, actual clearing or portfolio margin",
                "currency": currency,
                "opening_collateral_minor": opening,
                "session_records": rows,
                "status": "withheld_unmodeled_expiry_or_delivery",
                "ending_collateral_minor": None,
                "ending_position_contracts": None,
                "collateral_reconciliation_minor": None,
            }
        equity = equity_before_trades + gross_trade_pnl - fees
        positions = next_pos
        initial = sum(abs(q) * margin[k][0] for k, q in positions.items() if q)
        maintenance = sum(abs(q) * margin[k][1] for k, q in positions.items() if q)
        spreads = []
        for near, deferred in active_spreads:
            if near in marks and deferred in marks:
                spreads.append(
                    {
                        "near": near,
                        "deferred": deferred,
                        "deferred_minus_near_ticks": marks[deferred] - marks[near],
                        "curve_price_difference_not_cash_pnl": True,
                    }
                )
            else:
                spreads.append(
                    {
                        "near": near,
                        "deferred": deferred,
                        "deferred_minus_near_ticks": None,
                        "curve_price_difference_not_cash_pnl": True,
                    }
                )
        rows.append(
            {
                "date": session["date"],
                "status": "stipulated_accounted",
                "trade_status": trade_status,
                "withholding_reasons": reason,
                "positions": positions.copy(),
                "held_mark_variation_minor": mark_pnl,
                "trade_to_settlement_pnl_minor": gross_trade_pnl,
                "fee_minor": fees,
                "opening_initial_margin_minor": previous_initial,
                "opening_maintenance_margin_minor": previous_maintenance,
                "maintenance_shortfall_before_trades_minor": maintenance_deficit_before_trades,
                "ending_collateral_minor": equity,
                "ending_initial_margin_minor": initial,
                "ending_maintenance_margin_minor": maintenance,
                "ending_initial_shortfall_minor": max(0, initial - equity),
                "ending_maintenance_shortfall_minor": max(0, maintenance - equity),
                "gross_margin_no_netting": True,
                "calendar_spreads": spreads,
            }
        )
        last_marks = marks
        if equity < 0:
            return {
                "scope": "fictional scenario; negative modeled collateral terminates; no liquidation",
                "currency": currency,
                "opening_collateral_minor": opening,
                "session_records": rows,
                "status": "withheld_negative_collateral",
                "ending_collateral_minor": None,
                "ending_position_contracts": None,
                "collateral_reconciliation_minor": None,
            }
    reconciliation = (
        equity
        - opening
        - sum(
            row["held_mark_variation_minor"] + row["trade_to_settlement_pnl_minor"] - row["fee_minor"]
            for row in rows
        )
    )
    if reconciliation:
        raise ArithmeticError("exact futures cash arithmetic failed")
    return {
        "scope": "fictional scenario; trades are supplied assumptions, not filled orders; gross margin no offsets",
        "currency": currency,
        "opening_collateral_minor": opening,
        "session_records": rows,
        "status": "complete_conditional_model",
        "ending_collateral_minor": equity,
        "ending_position_contracts": positions,
        "collateral_reconciliation_minor": reconciliation,
        "gross_held_mark_variation_minor": sum(row["held_mark_variation_minor"] for row in rows),
        "gross_trade_to_settlement_pnl_minor": sum(row["trade_to_settlement_pnl_minor"] for row in rows),
        "total_fees_minor": sum(row["fee_minor"] for row in rows),
        "return_on_model_collateral": (equity - opening) / opening if opening > 0 else None,
    }
