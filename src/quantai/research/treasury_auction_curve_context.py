"""Retrospective auction-vs-constant-maturity context, never a matched trade."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, time
from fractions import Fraction as F
from zoneinfo import ZoneInfo

ATOM = "{http://www.w3.org/2005/Atom}"
M = "{http://schemas.microsoft.com/ado/2007/08/dataservices/metadata}"
D = "{http://schemas.microsoft.com/ado/2007/08/dataservices}"
TENORS = (5, 7, 10, 20, 30)


def parse_curve_xml(raw: bytes, *, kind: str, year: int) -> dict:
    """Exact nominal or real CMT par quote percent, no synthetic fills."""
    if kind not in ("nominal", "real") or type(year) is not int:
        raise ValueError("explicit curve kind/year required")
    if type(raw) is not bytes or len(raw) > 2_000_000 or re.search(b"<!DOCTYPE|<!ENTITY", raw, re.I):
        raise ValueError("bounded ordinary XML required")
    root = ET.fromstring(raw)
    expected = ("DailyTreasuryYieldCurveRateData" if kind == "nominal"
                else "DailyTreasuryRealYieldCurveRateData")
    if root.tag != ATOM + "feed" or root.findtext(ATOM + "title") != expected:
        raise ValueError("curve source type mismatch")
    out = {}
    for entry in root.findall(ATOM + "entry"):
        prop = entry.findall(".//" + M + "properties")
        if len(prop) != 1:
            raise ValueError("each XML entry needs one properties record")
        d = prop[0].findall(D + "NEW_DATE")
        if len(d) != 1 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00", d[0].text or ""):
            raise ValueError("daily label is not an observation timestamp")
        day = date.fromisoformat(d[0].text[:10])
        if day.year != year or day in out:
            raise ValueError("unexpected date or duplicate quote")
        rates = {}
        prefix = "BC" if kind == "nominal" else "TC"
        for tenor in TENORS:
            matches = prop[0].findall(D + f"{prefix}_{tenor}YEAR")
            if len(matches) != 1:
                raise ValueError("missing or duplicate native tenor field")
            value = matches[0]
            if value.get(M + "null") == "true":
                rates[tenor] = None
                continue
            if not re.fullmatch(r"-?\d{1,2}(?:\.\d{1,2})?", value.text or ""):
                raise ValueError("invalid exact CMT annual percent")
            rates[tenor] = F(value.text)
        out[day] = rates
    if not out:
        raise ValueError("empty source")
    return out


def auction_context(*, nominal: dict, real: dict, auction: date, original_tenor: int,
                    actual_term_label: str, high_yield_percent: F, competitive_close: time) -> dict:
    """Same-label retrospective comparison; not evidence available at bidding cutoff."""
    if original_tenor not in TENORS or type(high_yield_percent) is not F:
        raise ValueError("quoted original tenor and exact auction yield required")
    if type(auction) is not date or type(competitive_close) is not time or competitive_close.tzinfo:
        raise ValueError("auction date and local scheduled clock required")
    if auction not in nominal or auction not in real:
        raise ValueError("both same-day source labels required")
    nprev = max((d for d in nominal if d < auction), default=None)
    rprev = max((d for d in real if d < auction), default=None)
    if nprev is None or nprev != rprev or (auction - nprev).days > 4:
        raise ValueError("prior native predecessors differ or exceed bound")
    n, r, np, rp = (table[day].get(original_tenor) for table, day in
                    ((nominal, auction), (real, auction), (nominal, nprev), (real, nprev)))
    if any(type(v) is not F for v in (n, r, np, rp)):
        raise ValueError("missing exact same-tenor support; no interpolation")
    same = (n - r) * 100
    previous = (np - rp) * 100
    mixed = (n - high_yield_percent) * 100
    # All clock values are schedule/method descriptions; receipt remains unknown.
    zone = ZoneInfo("America/New_York")
    close = datetime.combine(auction, competitive_close, zone)
    indicative = datetime.combine(auction, time(15, 30), zone)
    usual_release = datetime.combine(auction, time(18), zone)
    return {"previous_native_label": nprev.isoformat(), "prior_gap_days": (auction - nprev).days,
            "same_day_par_spread_bp": same, "prior_day_par_spread_bp": previous,
            "same_minus_prior_bp": same - previous, "mixed_auction_proxy_bp": mixed,
            "substitution_difference_bp": mixed - same,
            "auction_original_label_matches_tenor": actual_term_label == f"{original_tenor}-Year",
            "indicative_clock_after_close_minutes": int((indicative - close).total_seconds() / 60),
            "usual_release_clock_after_close_minutes": int((usual_release - close).total_seconds() / 60),
            "scheduled_curve_clock_precedes_bid_cutoff": indicative < close,
            "prior_day_actual_receipt_verified": False, "actual_market_instant_match": False,
            "pure_expected_inflation_identified": False, "actual_auction_tail_identified": False}
