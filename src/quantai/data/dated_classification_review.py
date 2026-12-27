"""Generated dated classification and credit mandate review; no licensed source claims."""

from fractions import Fraction


def _int(x, minimum=0):
    if type(x) is not int or not minimum <= x <= 10**12:
        raise ValueError("invalid integer")
    return x


def _str(x):
    if not isinstance(x, str) or not 1 <= len(x) <= 100:
        raise ValueError("invalid identity")
    return x


def _shape(x, keys):
    if not isinstance(x, dict) or set(x) != set(keys.split()):
        raise ValueError("invalid record shape")


def dated_classification_review(p):
    _shape(
        p,
        "scope taxonomy_version rating_provider rating_scale minimum_rating watch_policy decisions classifications rating_events",
    )
    if p["scope"] != "fictional_dated_classification":
        raise ValueError("generated scope only")
    taxonomy, provider = _str(p["taxonomy_version"]), _str(p["rating_provider"])
    scale = p["rating_scale"]
    if (
        not isinstance(scale, list)
        or not 2 <= len(scale) <= 100
        or len({_str(x) for x in scale}) != len(scale)
    ):
        raise ValueError("invalid rating scale")
    minimum = p["minimum_rating"]
    if minimum not in scale or p["watch_policy"] not in ("allow_existing_rating", "withhold_negative_watch"):
        raise ValueError("invalid stipulated mandate")
    all_ids = set()

    def event_common(row):
        ident = _str(row["id"])
        if ident in all_ids:
            raise ValueError("duplicate event id")
        all_ids.add(ident)
        asset = _str(row["asset"])
        effective, available = _int(row["effective"]), _int(row["available"])
        # Advance publication of a future effective change is permitted.
        return asset, effective, available, ident

    def bounded_rows(key):
        rows = p[key]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 10000:
            raise ValueError("invalid record count")
        return rows

    mappings = {}
    for row in bounded_rows("classifications"):
        _shape(row, "id asset effective available version country sector status")
        asset, effective, available, ident = event_common(row)
        if row["version"] != taxonomy or row["status"] not in ("classified", "withdrawn"):
            raise ValueError("invalid taxonomy or status")
        if row["status"] == "classified":
            country, sector = _str(row["country"]), _str(row["sector"])
        else:
            if row["country"] is not None or row["sector"] is not None:
                raise ValueError("withdrawn mapping must be unknown")
            country = sector = None
        key = (effective, available)
        records = mappings.setdefault(asset, {})
        if key in records:
            raise ValueError("ambiguous classification revision")
        records[key] = (country, sector, ident)

    ratings = {}
    for row in bounded_rows("rating_events"):
        _shape(row, "id asset effective available provider rating watch status")
        asset, effective, available, ident = event_common(row)
        if row["provider"] != provider or row["status"] not in ("rated", "withdrawn"):
            raise ValueError("invalid rating provider or status")
        if row["status"] == "rated":
            if row["rating"] not in scale or row["watch"] not in ("none", "negative", "positive"):
                raise ValueError("invalid rating or watch")
        elif row["rating"] is not None or row["watch"] is not None:
            raise ValueError("withdrawn rating must be unknown")
        key = (effective, available)
        records = ratings.setdefault(asset, {})
        if key in records:
            raise ValueError("ambiguous rating revision")
        records[key] = (row["rating"], row["watch"], ident)

    def latest(records, issue):
        keys = [key for key in records if key[0] <= issue and key[1] < issue]
        return records[max(keys)] if keys else (None, None, None)

    result = []
    previous = {}
    last_issue = -1
    for d in bounded_rows("decisions"):
        _shape(d, "issue holdings")
        issue = _int(d["issue"])
        if issue <= last_issue:
            raise ValueError("decisions must strictly advance")
        last_issue = issue
        holdings = d["holdings"]
        if not isinstance(holdings, list) or not 1 <= len(holdings) <= 10000:
            raise ValueError("invalid holdings")
        total = 0
        seen = set()
        admitted = []
        sectors = {}
        countries = {}
        unknown_class = unknown_rating = eligible = ineligible = 0
        for h in holdings:
            _shape(h, "asset opening_value_minor")
            asset = _str(h["asset"])
            if asset in seen:
                raise ValueError("duplicate holding")
            seen.add(asset)
            value = _int(h["opening_value_minor"])
            total += value
            country, sector, classification_id = latest(mappings.get(asset, {}), issue)
            rating, watch, rating_id = latest(ratings.get(asset, {}), issue)
            if country is None:
                unknown_class += value
            else:
                countries[country] = countries.get(country, 0) + value
                sectors[sector] = sectors.get(sector, 0) + value
            if rating is None or watch == "negative" and p["watch_policy"] == "withhold_negative_watch":
                eligibility = "withheld"
                unknown_rating += value
            elif scale.index(rating) <= scale.index(minimum):
                eligibility = "eligible"
                eligible += value
            else:
                eligibility = "ineligible"
                ineligible += value
            state = (country, sector, rating, watch, eligibility)
            prior = previous.get(asset)
            admitted.append(
                {
                    "asset": asset,
                    "opening_value_minor": value,
                    "country": country,
                    "sector": sector,
                    "rating": rating,
                    "watch": watch,
                    "eligibility": eligibility,
                    "classification_event": classification_id,
                    "rating_event": rating_id,
                    "classification_changed": None if prior is None else prior[:2] != state[:2],
                    "rating_or_watch_changed": None if prior is None else prior[2:4] != state[2:4],
                }
            )
            previous[asset] = state
        previous = {a: s for a, s in previous.items() if a in seen}
        if total <= 0:
            raise ValueError("nonpositive opening value")
        assert (
            sum(countries.values()) + unknown_class == total
            and sum(sectors.values()) + unknown_class == total
        )
        assert unknown_rating + eligible + ineligible == total

        def weight(v, denominator=total):
            return str(Fraction(v, denominator))

        result.append(
            {
                "issue": issue,
                "opening_value_minor": total,
                "country_weights": {k: weight(v) for k, v in sorted(countries.items())},
                "sector_weights": {k: weight(v) for k, v in sorted(sectors.items())},
                "unknown_classification_weight": weight(unknown_class),
                "credit_eligible_weight": weight(eligible),
                "credit_ineligible_weight": weight(ineligible),
                "credit_withheld_weight": weight(unknown_rating),
                "holdings": admitted,
            }
        )
    return {
        "scope": p["scope"],
        "taxonomy_version": taxonomy,
        "rating_provider": provider,
        "decisions": result,
        "actual_source_validated": False,
        "trade_authorized": False,
    }
