"""Retrospective filing-label preflight; never a point-in-time security master."""

import re
from collections import defaultdict
from datetime import date, datetime


def _fields(row, expected):
    if not isinstance(row, dict) or set(row) != set(expected.split()):
        raise ValueError("unexpected exact record shape")


def _text(x, limit=120):
    if not isinstance(x, str) or not 1 <= len(x) <= limit or x != x.strip():
        raise ValueError("invalid text label")
    return x


def _match(x, pattern):
    if not isinstance(x, str) or re.fullmatch(pattern, x) is None:
        raise ValueError("invalid strict identifier or clock label")
    return x


def _day(x):
    return date.fromisoformat(_match(x, r"[0-9]{4}-[0-9]{2}-[0-9]{2}"))


def _stamp(x):
    return datetime.fromisoformat(
        _match(x, r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z").replace("Z", "+00:00")
    )


def _accepted(x):
    # Preserve the native displayed label. No guessed timezone or historical
    # observation equivalence: only calendar-day differences are diagnostic.
    return datetime.fromisoformat(_match(x, r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}")).date()


def _symbol(x):
    return _match(x, r"[A-Za-z0-9][A-Za-z0-9.\-/:]{0,31}")


def _rows(x):
    if not isinstance(x, list) or not 1 <= len(x) <= 10000:
        raise ValueError("invalid record count")
    return x


def filing_ticker_label_review(spec):
    """Compare caller-recorded filing labels and retrospective rename evidence.

    CIK identifies a registrant, not a security. A fund class is scoped by
    registrant + EDGAR series + contract; an equity class by registrant +
    caller-declared class label, with one declared listing venue per identity.
    These documentary keys are not licensed universal security identifiers.
    Preserve filing date, native acceptance label, period end and recording
    time separately. No evidence establishes original receipt, active
    interval completeness, source-rights permission, or market access.
    """
    _fields(spec, "scope reviewed_at identities filings notices")
    if spec["scope"] not in (
        "fictional_documentary_ticker_labels",
        "retrospective_documentary_ticker_labels",
    ):
        raise ValueError("documentary scope only")
    reviewed = _stamp(spec["reviewed_at"])
    identities, keys = {}, set()
    for r in _rows(spec["identities"]):
        _fields(r, "id cik kind series contract class_label venue")
        ident, cik, label = _text(r["id"]), _match(r["cik"], r"[0-9]{10}"), _text(r["class_label"])
        _text(r["venue"])
        if int(cik) == 0:
            raise ValueError("nonzero registrant identifier required")
        if r["kind"] == "fund_class":
            key = (cik, r["kind"], _match(r["series"], r"S[0-9]{9}"), _match(r["contract"], r"C[0-9]{9}"))
        elif r["kind"] == "equity_class" and r["series"] is None and r["contract"] is None:
            key = (cik, r["kind"], label)
        else:
            raise ValueError("fund and equity class identities must remain distinct")
        if ident in identities or key in keys:
            raise ValueError("duplicate identity or stable documentary key")
        keys.add(key)
        identities[ident] = r

    seen, accession_keys = set(), set()
    excluded = 0
    filings, notices = [], []

    def common(r):
        ident, claim_id = _text(r["identity"]), _text(r["id"])
        if ident not in identities or claim_id in seen:
            raise ValueError("unknown identity or duplicate record id")
        seen.add(claim_id)
        _text(r["source_ref"], 512)
        return _stamp(r["recorded_at"])

    for r in _rows(spec["filings"]):
        _fields(
            r,
            "id identity accession period_end filed_on accepted_label symbol label_basis recorded_at source_ref",
        )
        observed = common(r)
        accession = _match(r["accession"], r"[0-9]{10}-[0-9]{2}-[0-9]{6}")
        identity = r["identity"]
        if (accession, identity) in accession_keys:
            raise ValueError("duplicate filing identity label")
        accession_keys.add((accession, identity))
        period, filed, accepted = _day(r["period_end"]), _day(r["filed_on"]), _accepted(r["accepted_label"])
        _symbol(r["symbol"])
        basis = (
            "edgar_class_contract_header"
            if identities[identity]["kind"] == "fund_class"
            else "filing_cover_security_class"
        )
        if (
            r["label_basis"] != basis
            or not period <= min(filed, accepted) <= max(filed, accepted) <= observed.date()
        ):
            raise ValueError("filing label basis or documentary dates differ")
        if observed <= reviewed:
            filings.append((r, period, filed, accepted))
        else:
            excluded += 1

    for r in _rows(spec["notices"]):
        _fields(
            r,
            "id identity state old_symbol new_symbol effective_day document_label_day recorded_at source_ref",
        )
        observed = common(r)
        effective = _day(r["effective_day"])
        document = None if r["document_label_day"] is None else _day(r["document_label_day"])
        old, new = _symbol(r["old_symbol"]), _symbol(r["new_symbol"])
        if old == new or r["state"] not in ("announced", "confirmed"):
            raise ValueError("invalid notice state")
        if document is not None and document > observed.date():
            raise ValueError("document label later than recording")
        if r["state"] == "confirmed" and (
            effective > observed.date() or document is not None and effective > document
        ):
            raise ValueError("confirmed event cannot be future to the documentary record")
        if observed <= reviewed:
            notices.append((r, effective))
        else:
            excluded += 1

    filings.sort(key=lambda item: item[0]["id"])
    notices.sort(key=lambda item: item[0]["id"])
    confirmed = {}
    confirmed_keys = set()
    for r, effective in notices:
        if r["state"] == "confirmed":
            key = (r["identity"], effective)
            pair = (r["old_symbol"], r["new_symbol"])
            if key in confirmed and confirmed[key][0] != pair:
                raise ValueError("conflicting confirmed notices")
            if key not in confirmed:
                confirmed[key] = (pair, r["id"])
            confirmed_keys.add((r["identity"], effective, *pair))

    announced = [
        {
            "id": r["id"],
            "status": "documented_matching_confirmation"
            if (r["identity"], effective, r["old_symbol"], r["new_symbol"]) in confirmed_keys
            else "not_confirmed_in_supplied_evidence",
        }
        for r, effective in notices
        if r["state"] == "announced"
    ]
    tickers = defaultdict(set)
    warnings, same_day, acceptance = [], [], []
    for r, period, filed, accepted in filings:
        tickers[r["symbol"]].add(r["identity"])
        if filed != accepted:
            acceptance.append(
                {"filing_id": r["id"], "filing_minus_accepted_calendar_days": (filed - accepted).days}
            )
        for (identity, effective), (pair, notice_id) in confirmed.items():
            if identity != r["identity"] or r["symbol"] != pair[1]:
                continue
            # A date-only transition cannot tell which side of an intraday
            # change applied on the effective date.
            if period <= effective <= filed and (period == effective or filed == effective):
                same_day.append(
                    {"filing_id": r["id"], "effective_day": effective.isoformat(), "notice_id": notice_id}
                )
            elif period < effective < filed:
                warnings.append(
                    {
                        "filing_id": r["id"],
                        "identity": identity,
                        "notice_id": notice_id,
                        "symbol": r["symbol"],
                        "period_end": period.isoformat(),
                        "effective_day": effective.isoformat(),
                        "filed_on": filed.isoformat(),
                        "period_to_effective_days": (effective - period).days,
                        "effective_to_filing_days": (filed - effective).days,
                        "period_to_filing_days": (filed - period).days,
                    }
                )
    return {
        "scope": spec["scope"],
        "filing_label_count": len(filings),
        "confirmed_transition_count": len(confirmed),
        "confirmed_notice_count": sum(r["state"] == "confirmed" for r, _ in notices),
        "announced_notices": announced,
        "multi_identity_ticker_labels": [
            {"symbol": k, "identities": sorted(v)} for k, v in sorted(tickers.items()) if len(v) > 1
        ],
        "post_period_new_label_warnings": warnings,
        "same_day_boundary_warnings": same_day,
        "filing_acceptance_day_differences": acceptance,
        "excluded_later_records": excluded,
        "historical_receipt_verified": False,
        "point_in_time_mapping_admitted": False,
        "source_rights_verified": False,
        "trade_authorized": False,
    }
