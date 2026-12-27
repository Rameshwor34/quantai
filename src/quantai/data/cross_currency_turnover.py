"""Fictional global turnover conversion with explicit issue clocks and no execution claim."""

from fractions import Fraction


def _int(x, low=0):
    if type(x) is not int or not low <= x <= 10**12:
        raise ValueError("invalid bounded integer")
    return x


def _shape(x, keys):
    if not isinstance(x, dict) or set(x) != set(keys.split()):
        raise ValueError("invalid record shape")


def cross_currency_turnover(p):
    _shape(p, "scope base_currency minor_per_major expected_assets issue_ms max_fx_age_ms bars fx_marks")
    if p["scope"] != "fictional_global_turnover":
        raise ValueError("unsupported source scope")
    currencies = p["minor_per_major"]
    if not isinstance(currencies, dict) or not 1 <= len(currencies) <= 50:
        raise ValueError("invalid currency definitions")
    for k, v in currencies.items():
        if not isinstance(k, str) or len(k) != 3 or not k.isascii() or not k.isalpha() or not k.isupper():
            raise ValueError("invalid currency identity")
        _int(v, 1)
    base = p["base_currency"]
    if base not in currencies:
        raise ValueError("unknown base")
    assets = p["expected_assets"]
    if (
        not isinstance(assets, list)
        or not 1 <= len(assets) <= 10000
        or any(not isinstance(a, str) or not a for a in assets)
        or len(set(assets)) != len(assets)
    ):
        raise ValueError("invalid expected roster")
    issue, max_age = _int(p["issue_ms"], 1), _int(p["max_fx_age_ms"], 1)
    bars, marks = p["bars"], p["fx_marks"]
    if not isinstance(bars, list) or not isinstance(marks, list) or max(len(bars), len(marks)) > 10000:
        raise ValueError("invalid input collection")
    fx = {}
    fx_ids = set()
    for row in marks:
        _shape(row, "currency base source_ms available_ms numerator denominator")
        k = row["currency"]
        if k == base or k not in currencies or row["base"] != base:
            raise ValueError("incorrect FX direction or identity")
        source, available = _int(row["source_ms"]), _int(row["available_ms"])
        rate = Fraction(_int(row["numerator"], 1), _int(row["denominator"], 1))
        key = (k, source, available)
        if source > available or key in fx_ids:
            raise ValueError("invalid or duplicated FX clock")
        fx_ids.add(key)
        if available < issue:
            fx.setdefault(k, []).append((source, available, rate))
    by_asset = {}
    for row in bars:
        _shape(row, "asset currency close_minor shares close_ms available_ms")
        a, currency = row["asset"], row["currency"]
        if a not in assets or a in by_asset or currency not in currencies:
            raise ValueError("invalid, duplicate or unexpected asset")
        close, available = _int(row["close_ms"]), _int(row["available_ms"])
        if close > available:
            raise ValueError("noncausal bar")
        price = _int(row["close_minor"], 1)
        shares = _int(row["shares"])
        by_asset[a] = (currency, close, available, price, shares)
    results = []
    supported = []
    for a in assets:
        result = {
            "asset": a,
            "currency": None,
            "local_notional_major": None,
            "base_notional_major": None,
            "fx_source_ms": None,
            "status": None,
        }
        if a not in by_asset:
            result["status"] = "missing_bar"
        else:
            currency, close, available, price, shares = by_asset[a]
            result["currency"] = currency
            if available >= issue:
                result["status"] = "bar_not_available_at_issue"
            else:
                local = Fraction(price * shares, currencies[currency])
                result["local_notional_major"] = str(local)
                candidate = [mark for mark in fx.get(currency, []) if mark[0] <= close]
                candidate.sort(key=lambda m: (m[0], m[1]))
                if currency == base:
                    rate = Fraction(1)
                elif not candidate:
                    rate = None
                    result["status"] = "missing_prior_fx"
                else:
                    source, mark_available, rate = candidate[-1]
                    result["fx_source_ms"] = source
                    if close - source > max_age:
                        rate = None
                        result["status"] = "stale_prior_fx"
                if rate is not None:
                    converted = local * rate
                    result["base_notional_major"] = str(converted)
                    result["status"] = "supported"
                    supported.append((a, converted))
        results.append(result)
    rank = [a for a, _ in sorted(supported, key=lambda row: (-row[1], row[0]))]
    return {
        "scope": p["scope"],
        "issue_ms": issue,
        "base_currency": base,
        "expected_count": len(assets),
        "supported_count": len(supported),
        "all_roster_base_complete": len(supported) == len(assets),
        "supported_subset_rank": rank,
        "whole_roster_rank": rank if len(supported) == len(assets) else None,
        "rows": results,
        "reference_not_executable": True,
        "actual_source_validated": False,
    }
