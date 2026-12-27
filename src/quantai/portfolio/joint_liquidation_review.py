"""Offline fictional discontinuous mark shock and constrained liquidation accounting."""

from fractions import Fraction


def _int(x, minimum=0):
    if type(x) is not int or not minimum <= x <= 10**12:
        raise ValueError("invalid bounded integer")
    return x


def _shape(x, keys):
    if not isinstance(x, dict) or set(x) != set(keys.split()):
        raise ValueError("invalid record shape")


def joint_liquidation_review(p):
    _shape(p, "scope currency opening_cash_minor holdings days")
    if (
        p["scope"] != "fictional_joint_liquidation"
        or not isinstance(p["currency"], str)
        or len(p["currency"]) != 3
    ):
        raise ValueError("invalid scenario")
    cash = _int(p["opening_cash_minor"])
    holdings = p["holdings"]
    if not isinstance(holdings, list) or not 1 <= len(holdings) <= 100:
        raise ValueError("invalid holdings")
    inventory = {}
    opening_marks = {}
    for h in holdings:
        _shape(h, "asset lots opening_mark_minor")
        a = h["asset"]
        if not isinstance(a, str) or not a or a in inventory:
            raise ValueError("invalid asset identity")
        inventory[a] = _int(h["lots"], 1)
        opening_marks[a] = _int(h["opening_mark_minor"], 1)
    initial_nav = cash + sum(inventory[a] * opening_marks[a] for a in inventory)
    days = p["days"]
    if not isinstance(days, list) or not 1 <= len(days) <= 365:
        raise ValueError("invalid scenario horizon")
    prior = -1
    arrears = 0
    receipts = []
    total_paid = total_due = total_gross = total_fee = 0
    for d in days:
        _shape(d, "day obligation_minor quotes")
        day = _int(d["day"])
        if day != prior + 1:
            raise ValueError("require exact daily chronology starting at zero")
        prior = day
        obligation = _int(d["obligation_minor"])
        arrears += obligation
        total_due += obligation
        quotes = d["quotes"]
        if not isinstance(quotes, list) or len(quotes) != len(inventory):
            raise ValueError("every holding needs explicit daily observation including unavailable")
        by_asset = {}
        for q in quotes:
            _shape(q, "asset mark_minor bid_minor displayed_lots fee_per_lot_minor")
            a = q["asset"]
            if a not in inventory or a in by_asset:
                raise ValueError("unknown or duplicate quote asset")
            mark = q["mark_minor"]
            if mark is not None:
                mark = _int(mark, 1)
            bid = q["bid_minor"]
            cap = _int(q["displayed_lots"])
            fee = _int(q["fee_per_lot_minor"])
            if bid is None:
                if cap or fee:
                    raise ValueError("unavailable executable slice cannot imply capacity")
            else:
                bid = _int(bid, 1)
                if fee >= bid or mark is None:
                    raise ValueError("invalid net bid or unobserved mark")
            by_asset[a] = (mark, bid, cap, fee)
        nav_before = cash + sum(
            inventory[a] * by_asset[a][0] for a in inventory if by_asset[a][0] is not None
        )
        if any(inventory[a] > 0 and by_asset[a][0] is None for a in inventory):
            nav_before = None
        # Stipulated policy: sell lexicographic assets only to fund declared due amounts.
        # Not an optimal execution policy; consumed capacity is bounded and does not refill.
        sales = []
        for a in sorted(inventory):
            mark, bid, cap, fee = by_asset[a]
            short = max(0, arrears - cash)
            if not short or bid is None or not inventory[a] or not cap:
                continue
            net = bid - fee
            lots = min(inventory[a], cap, (short + net - 1) // net)
            before = inventory[a]
            inventory[a] -= lots
            gross = lots * bid
            charge = lots * fee
            cash += gross - charge
            total_gross += gross
            total_fee += charge
            sales.append(
                {
                    "asset": a,
                    "lots": lots,
                    "opening_lots": before,
                    "closing_lots": inventory[a],
                    "bid_minor": bid,
                    "gross_minor": gross,
                    "fee_minor": charge,
                    "mark_shortfall_minor": lots * (mark - bid),
                }
            )
        paid = min(cash, arrears)
        cash -= paid
        arrears -= paid
        total_paid += paid
        missing = [a for a, n in inventory.items() if n > 0 and by_asset[a][0] is None]
        marked_assets = (
            None if missing else cash + sum(inventory[a] * by_asset[a][0] for a in inventory if inventory[a])
        )
        net_wealth = None if marked_assets is None else marked_assets - arrears
        receipts.append(
            {
                "day": day,
                "new_due_minor": obligation,
                "pre_sale_marked_assets_minor": nav_before,
                "sales": sales,
                "paid_minor": paid,
                "cash_minor": cash,
                "arrears_minor": arrears,
                "remaining_lots": dict(inventory),
                "missing_mark_assets": missing,
                "post_payment_marked_assets_minor": marked_assets,
                "post_payment_net_wealth_minor": net_wealth,
                "conditional_net_wealth_vs_opening": None
                if net_wealth is None
                else str(Fraction(net_wealth, initial_nav)),
            }
        )
    if (
        total_due - total_paid != arrears
        or p["opening_cash_minor"] + total_gross - total_fee - total_paid != cash
    ):
        raise RuntimeError("cash/obligation identity failed")
    return {
        "scope": p["scope"],
        "opening_marked_assets_minor": initial_nav,
        "day_receipts": receipts,
        "total_due_minor": total_due,
        "total_paid_minor": total_paid,
        "ending_arrears_minor": arrears,
        "ending_cash_minor": cash,
        "gross_liquidation_receipts_minor": total_gross,
        "liquidation_fees_minor": total_fee,
        "actual_executable_evidence": False,
        "execution_authorized": False,
    }
