"""Fictional same-mark credit migration exposure and disposition-cost scenario.

The dated classifier remains the admission authority. This is a pairwise
stress illustration, not a replay, trade instruction, market-liquidity estimate,
rating agency feed or regulatory capital model.
"""

from fractions import Fraction

from quantai.data.dated_classification_review import dated_classification_review


def _integer(value, limit=10**12):
    if type(value) is not int or not 0 <= value <= limit:
        raise ValueError("invalid bounded integer")
    return value


def _fields(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields.split()):
        raise ValueError("invalid record shape")


def credit_migration_transition(spec):
    """Compare adjacent, identically marked snapshots under one stipulated mandate.

    A known ineligible security is subject to a fictional immediate exit
    requirement; an unknown or watch-withheld rating is not a sell instruction.
    Capacity is independently stipulated, never inferred from rating. Sale
    proceeds are unsettled, costs round up in anonymous minor units, and no
    reinvestment or actual settlement is modeled. Each comparison is fresh.
    """
    _fields(spec, "scope classification before_issue after_issue sale_inputs")
    if spec["scope"] != "fictional_credit_migration_transition":
        raise ValueError("fictional scope only")
    before_issue, after_issue = _integer(spec["before_issue"]), _integer(spec["after_issue"])
    report = dated_classification_review(spec["classification"])
    rows = report["decisions"]
    issue_pair = next(
        (
            (before, after)
            for before, after in zip(rows, rows[1:], strict=False)
            if before["issue"] == before_issue and after["issue"] == after_issue
        ),
        None,
    )
    if issue_pair is None:
        raise ValueError("adjacent advancing decision pair required")
    before, after = issue_pair
    b = {h["asset"]: h for h in before["holdings"]}
    a = {h["asset"]: h for h in after["holdings"]}
    values = {k: h["opening_value_minor"] for k, h in b.items()}
    if values != {k: h["opening_value_minor"] for k, h in a.items()}:
        raise ValueError("same opening positions and marks required")
    supplied = spec["sale_inputs"]
    if not isinstance(supplied, dict) or not set(supplied) <= set(values):
        raise ValueError("sale inputs include unknown asset or invalid shape")
    for row in supplied.values():
        _fields(row, "capacity_minor cost_bps")
        _integer(row["capacity_minor"])
        _integer(row["cost_bps"], 10000)

    holdings = []
    sale = cost = known_residual = unresolved = missing = 0
    for asset, value in sorted(values.items()):
        prior, current = b[asset]["eligibility"], a[asset]["eligibility"]
        units, fee, residual, withheld = 0, 0, 0, 0
        if current == "eligible":
            status = "not_required"
        elif current == "withheld":
            status = "withheld_rating_or_watch"
            withheld = value
        elif asset not in supplied:
            status = "withheld_missing_inputs"
            missing += value
            residual = value
        else:
            scenario = supplied[asset]
            units = min(value, scenario["capacity_minor"])
            fee = (units * scenario["cost_bps"] + 9999) // 10000
            residual = value - units
            status = "modeled_full_disposition" if residual == 0 else "modeled_capacity_limited"
        sale += units
        cost += fee
        known_residual += residual
        unresolved += withheld
        holdings.append(
            {
                "asset": asset,
                "opening_value_minor": value,
                "before_eligibility": prior,
                "after_eligibility": current,
                "before_rating_event": b[asset]["rating_event"],
                "after_rating_event": a[asset]["rating_event"],
                "sale_status": status,
                "modeled_sale_minor": units,
                "modeled_cost_minor": fee,
                "known_ineligible_residual_minor": residual,
                "unresolved_rating_minor": withheld,
            }
        )

    opening = sum(values.values())
    securities, unsettled = opening - sale, sale - cost
    assert securities + unsettled == opening - cost
    assert known_residual + unresolved <= securities
    resolution = "unresolved" if known_residual or unresolved else "modeled_security_eligibility_resolved"
    return {
        "scope": spec["scope"],
        "rating_provider": report["rating_provider"],
        "before": before,
        "after": after,
        "holdings": holdings,
        "opening_value_minor": opening,
        "modeled_sale_minor": sale,
        "modeled_cost_minor": cost,
        "modeled_unsettled_proceeds_minor": unsettled,
        "remaining_security_minor": securities,
        "modeled_post_cost_value_minor": opening - cost,
        "known_ineligible_residual_minor": known_residual,
        "unresolved_rating_minor": unresolved,
        "missing_sale_input_minor": missing,
        "gross_turnover": str(Fraction(sale, opening)),
        "mandate_resolution": resolution,
        "actual_market_validated": False,
        "trade_authorized": False,
    }
