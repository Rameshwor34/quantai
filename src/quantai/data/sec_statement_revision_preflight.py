"""Retrospective accession-rendered statement/correction comparison, not raw XBRL admission."""

import re
from datetime import date, datetime, timedelta
from decimal import Decimal


def _fields(r, expected):
    if not isinstance(r, dict) or set(r) != set(expected.split()):
        raise ValueError("unexpected exact record shape")


def _text(v, limit=512):
    if not isinstance(v, str) or not 1 <= len(v) <= limit or v != v.strip():
        raise ValueError("invalid label")
    return v


def _match(v, pattern):
    if not isinstance(v, str) or re.fullmatch(pattern, v) is None:
        raise ValueError("invalid identifier or native clock label")
    return v


def _day(v):
    return date.fromisoformat(_match(v, r"[0-9]{4}-[0-9]{2}-[0-9]{2}"))


def _utc(v):
    return datetime.fromisoformat(
        _match(v, r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z").replace("Z", "+00:00")
    )


def _native_accept(v):
    return datetime.fromisoformat(_match(v, r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}"))


def _rows(x):
    if not isinstance(x, list) or not 1 <= len(x) <= 10000:
        raise ValueError("invalid record count")
    return x


def _value(v, metric, unit):
    if metric == "net_income" and unit == "USD_million_displayed":
        return Decimal(_match(v, r"-?(?:0|[1-9][0-9]{0,9})"))
    if metric == "diluted_eps" and unit == "USD_per_share_displayed":
        return Decimal(_match(v, r"-?(?:0|[1-9][0-9]{0,7})\.[0-9]{2}"))
    raise ValueError("unsupported metric/display unit or precision")


def sec_statement_revision_preflight(spec):
    """Review isolated documented displays within a single explicit issuer.

    Accession identifiers and native acceptance labels are documentary metadata,
    not historical reception clocks. Source-reported fiscal spans are explicit;
    no canonicalization of a conflicting period label. A rendered concept name
    is not a native tagged fact/context receipt. 8-K correction rows preserve
    as-reported/adjustment/as-corrected values without acquiring a periodic form
    identity or rewriting any prior accession. Comparisons are read-only.
    """
    _fields(spec, "scope issuer_cik reviewed_at documents facts corrections comparisons bridge")
    if spec["scope"] not in ("fictional_sec_statement_revision", "retrospective_sec_statement_revision"):
        raise ValueError("documentary scope only")
    if int(_match(spec["issuer_cik"], r"[0-9]{10}")) == 0:
        raise ValueError("nonzero issuer ID required")
    reviewed = _utc(spec["reviewed_at"])
    docs, accessions = {}, set()
    for r in _rows(spec["documents"]):
        _fields(
            r,
            "id form accession report_end filed_or_release_day accepted_label recorded_at surface source_ref",
        )
        ident = _text(r["id"])
        if ident in docs:
            raise ValueError("duplicate document id")
        _text(r["source_ref"])
        filed, recorded = _day(r["filed_or_release_day"]), _utc(r["recorded_at"])
        if filed > recorded.date():
            raise ValueError("document date exceeds recording date")
        if r["surface"] == "issuer_release" and r["form"] == "issuer_release":
            if any(r[k] is not None for k in ("accession", "report_end", "accepted_label")):
                raise ValueError("issuer release is not an accession")
            report = None
            accepted = None
        else:
            if not (
                (r["surface"] == "rendered_xbrl" and r["form"] in ("10-Q", "10-K", "10-Q/A", "10-K/A"))
                or (r["surface"] == "correction_exhibit" and r["form"] == "8-K")
            ):
                raise ValueError("filing form and rendered/correction surface differ")
            accession = _match(r["accession"], r"[0-9]{10}-[0-9]{2}-[0-9]{6}")
            if accession in accessions:
                raise ValueError("duplicate accession")
            accessions.add(accession)
            accepted = _native_accept(r["accepted_label"])
            report = _day(r["report_end"])
            if not report <= min(filed, accepted.date()) <= max(filed, accepted.date()) <= recorded.date():
                raise ValueError("inconsistent report, filing and recording dates")
        docs[ident] = (r, filed, accepted, report, recorded <= reviewed)

    observations = {}
    correction_rows = {}

    def observation(id, document, period, weeks, metric, unit, value, concept):
        ident = _text(id)
        if ident in observations or document not in docs:
            raise ValueError("duplicate observation or unknown document")
        end = _day(period)
        if type(weeks) is not int or weeks not in (13, 14, 26, 39, 52, 53):
            raise ValueError("explicit documented fiscal span required")
        d, filed, _, report, _ = docs[document]
        if end > filed or report is not None and end > report:
            raise ValueError("fact ends after source period/date")
        parsed = _value(value, metric, unit)
        if d["surface"] == "rendered_xbrl":
            allowed = (
                ("us-gaap:ProfitLoss", "us-gaap:NetIncomeLoss")
                if metric == "net_income"
                else ("us-gaap:EarningsPerShareDiluted",)
            )
            if concept not in allowed:
                raise ValueError("explicit matching rendered concept required")
        elif concept is not None:
            raise ValueError("display source cannot claim a native concept")
        observations[ident] = (document, end, weeks, metric, unit, parsed, concept)

    fact_keys = set()
    for r in _rows(spec["facts"]):
        _fields(r, "id document period_end weeks metric unit value concept")
        if r["document"] in docs and docs[r["document"]][0]["surface"] == "correction_exhibit":
            raise ValueError("correction exhibit must retain the three displayed values")
        fact_key = (r["document"], r["period_end"], r["weeks"], r["metric"], r["unit"])
        if fact_key in fact_keys:
            raise ValueError("ambiguous duplicate period metric")
        fact_keys.add(fact_key)
        observation(
            r["id"],
            r["document"],
            r["period_end"],
            r["weeks"],
            r["metric"],
            r["unit"],
            r["value"],
            r["concept"],
        )
    unique = set()
    for r in _rows(spec["corrections"]):
        _fields(r, "id document period_end weeks metric unit as_reported adjustment as_corrected")
        ident = _text(r["id"])
        if r["document"] not in docs or docs[r["document"]][0]["surface"] != "correction_exhibit":
            raise ValueError("documented correction exhibit required")
        key = (r["document"], r["period_end"], r["weeks"], r["metric"], r["unit"])
        if ident in correction_rows or key in unique:
            raise ValueError("duplicate correction identity or period metric")
        unique.add(key)
        old, delta, new = (
            _value(r[k], r["metric"], r["unit"]) for k in ("as_reported", "adjustment", "as_corrected")
        )
        if old + delta != new:
            raise ValueError("displayed correction arithmetic differs")
        for suffix, k in (("reported", "as_reported"), ("corrected", "as_corrected")):
            observation(
                f"{ident}:{suffix}",
                r["document"],
                r["period_end"],
                r["weeks"],
                r["metric"],
                r["unit"],
                r[k],
                None,
            )
        correction_rows[ident] = (r, delta)

    def comparison(a, b):
        if a not in observations or b not in observations or a == b:
            raise ValueError("unknown or equal comparison reference")
        x, y = observations[a], observations[b]
        _, fx, ax, _, kx = docs[x[0]]
        _, fy, ay, _, ky = docs[y[0]]
        result = {"earlier": a, "later": b, "status": None, "change": None}
        if not kx or not ky:
            result["status"] = "withheld_document_not_recorded"
        elif not (ax < ay if ax is not None and ay is not None else fx < fy):
            result["status"] = "withheld_native_label_order"
        elif x[1:3] != y[1:3]:
            result["status"] = "withheld_period_mismatch"
        elif x[3:5] != y[3:5]:
            result["status"] = "withheld_metric_unit_mismatch"
        elif x[6] is not None and y[6] is not None and x[6] != y[6]:
            result["status"] = "withheld_concept_mismatch"
        else:
            result["status"] = (
                "same_rendered_concept_and_period"
                if x[6] is not None and y[6] is not None
                else "display_only_same_period"
            )
            result["change"] = str(y[5] - x[5])
        return result

    comparisons = []
    for c in _rows(spec["comparisons"]):
        _fields(c, "earlier later")
        comparisons.append(comparison(c["earlier"], c["later"]))

    b = spec["bridge"]
    _fields(b, "annual quarters")
    if (
        not isinstance(b["quarters"], list)
        or len(b["quarters"]) != 4
        or len(set(b["quarters"])) != 4
        or b["annual"] in b["quarters"]
    ):
        raise ValueError("explicit distinct annual and four quarterly corrections")
    ids = [b["annual"], *b["quarters"]]
    if any(k not in correction_rows for k in ids):
        raise ValueError("missing bridge correction")
    a, *q = [correction_rows[k] for k in ids]
    row = a[0]
    quarters = [r[0] for r in q]
    if (
        row["metric"] != "net_income"
        or row["weeks"] not in (52, 53)
        or any(
            x["document"] != row["document"]
            or x["metric"] != "net_income"
            or x["unit"] != row["unit"]
            or x["weeks"] not in (13, 14)
            for x in quarters
        )
    ):
        raise ValueError("bridge requires same-document additive annual/quarter displays")
    qends = [_day(r["period_end"]) for r in quarters]
    qstarts = [end - timedelta(days=r["weeks"] * 7 - 1) for end, r in zip(qends, quarters, strict=True)]
    annual_end = _day(row["period_end"])
    annual_start = annual_end - timedelta(days=row["weeks"] * 7 - 1)
    span = sum(r["weeks"] for r in quarters)
    contiguous = (
        span == row["weeks"]
        and qstarts[0] == annual_start
        and qends[-1] == annual_end
        and all(qends[i] + timedelta(days=1) == qstarts[i + 1] for i in range(3))
    )
    known = docs[row["document"]][4]
    bridge = {
        "annual_weeks": row["weeks"],
        "source_quarter_weeks": span,
        "displayed_adjustment_residual": str(a[1] - sum(r[1] for r in q)) if known else None,
        "displayed_as_reported_residual": str(
            Decimal(row["as_reported"]) - sum(Decimal(x["as_reported"]) for x in quarters)
        )
        if known
        else None,
        "displayed_as_corrected_residual": str(
            Decimal(row["as_corrected"]) - sum(Decimal(x["as_corrected"]) for x in quarters)
        )
        if known
        else None,
        "status": (
            "withheld_document_not_recorded"
            if not known
            else "exact_contiguous_displayed_spans"
            if contiguous
            else "withheld_period_coverage"
        ),
        "tagged_annual_bridge_admitted": False,
    }
    active = [x for x in docs.values() if x[4]]
    return {
        "scope": spec["scope"],
        "correction_count": sum(docs[r["document"]][4] for r, _ in correction_rows.values()),
        "comparisons": comparisons,
        "bridge": bridge,
        "formal_amendment_document_count": sum(r["form"] in ("10-Q/A", "10-K/A") for r, _, _, _, _ in active),
        "document_count": len(active),
        "filing_acceptance_day_differences": [
            {"document": r["id"], "filing_minus_accepted_calendar_days": (filed - accepted.date()).days}
            for r, filed, accepted, _, _ in active
            if accepted is not None and filed != accepted.date()
        ],
        "actual_historical_receipt_verified": False,
        "raw_tagged_fact_admitted": False,
        "source_rights_verified": False,
        "trade_authorized": False,
    }
