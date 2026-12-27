from datetime import date, time
from fractions import Fraction as F

import pytest

from quantai.research.treasury_auction_curve_context import auction_context, parse_curve_xml


def xml(kind="nominal", null=False, duplicate=False):
    prefix, title = ("BC", "DailyTreasuryYieldCurveRateData") if kind == "nominal" else (
        "TC", "DailyTreasuryRealYieldCurveRateData")
    rate = "".join(f"<d:{prefix}_{n}YEAR>2.30</d:{prefix}_{n}YEAR>" for n in (5, 7, 10, 20, 30))
    if null:
        rate = rate.replace(f"<d:{prefix}_5YEAR>2.30</d:{prefix}_5YEAR>", f'<d:{prefix}_5YEAR m:null="true"/>')
    e = f"<entry><content><m:properties><d:NEW_DATE>2024-01-02T00:00:00</d:NEW_DATE>{rate}</m:properties></content></entry>"
    return (f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices" '
            f'xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata"><title>{title}</title>{e}'
            f'{e if duplicate else ""}</feed>').encode()


def test_nominal_real_native_schema_explicit_and_missing_null():
    n = parse_curve_xml(xml(), kind="nominal", year=2024)
    r = parse_curve_xml(xml("real", null=True), kind="real", year=2024)
    assert n[date(2024, 1, 2)][5] == F("2.30")
    assert r[date(2024, 1, 2)][5] is None
    with pytest.raises(ValueError, match="source type"):
        parse_curve_xml(xml(), kind="real", year=2024)


@pytest.mark.parametrize("raw", [xml(duplicate=True), xml().replace(b"00:00:00", b"15:30:00"),
                                 xml().replace(b"2.30", b"NA", 1),
                                 xml().replace(b"<d:BC_5YEAR>2.30</d:BC_5YEAR>", b""),
                                 b"<!DOCTYPE feed>" + xml()])
def test_xml_fail_closed(raw):
    with pytest.raises(ValueError):
        parse_curve_xml(raw, kind="nominal", year=2024)


def params():
    day, prior = date(2024, 1, 4), date(2024, 1, 3)
    return dict(nominal={day: {10: F("4.20")}, prior: {10: F("4.05")}},
                real={day: {10: F("1.90")}, prior: {10: F("1.80")}},
                auction=day, original_tenor=10, actual_term_label="9-Year 10-Month",
                high_yield_percent=F("1.932"), competitive_close=time(13))


def test_auction_context_distinct_schedule_and_quote_identities():
    a = auction_context(**params())
    assert a["same_day_par_spread_bp"] == 230
    assert a["mixed_auction_proxy_bp"] == F("226.8")
    assert a["substitution_difference_bp"] == F("-3.2")
    assert a["same_minus_prior_bp"] == 5
    assert a["indicative_clock_after_close_minutes"] == 150
    assert a["usual_release_clock_after_close_minutes"] == 300
    assert a["scheduled_curve_clock_precedes_bid_cutoff"] is False
    assert a["auction_original_label_matches_tenor"] is False
    assert a["prior_day_actual_receipt_verified"] is False
    assert a["actual_auction_tail_identified"] is False


@pytest.mark.parametrize("move", ["mismatch", "missing", "null", "gap"])
def test_prior_or_same_native_missing_refuses_bridge(move):
    p = params()
    if move == "mismatch":
        p["real"][date(2024, 1, 2)] = p["real"].pop(date(2024, 1, 3))
    elif move == "missing":
        p["real"].pop(p["auction"])
    elif move == "null":
        p["real"][p["auction"]][10] = None
    else:
        for key in ("nominal", "real"):
            p[key][date(2023, 12, 25)] = p[key].pop(date(2024, 1, 3))
    with pytest.raises(ValueError):
        auction_context(**p)


def test_east_coast_schedule_across_dst():
    p = params()
    for day in (date(2024, 1, 4), date(2024, 7, 4)):
        prior = date(day.year, day.month, 3)
        for k in ("nominal", "real"):
            p[k] = {day: {10: F(4)}, prior: {10: F(3)}}
        p["auction"] = day
        assert auction_context(**p)["indicative_clock_after_close_minutes"] == 150


def test_schedule_admissibility_does_not_establish_receipt():
    p = params()
    for clock, expected in ((time(15, 30), False), (time(16), True)):
        p["competitive_close"] = clock
        a = auction_context(**p)
        assert a["scheduled_curve_clock_precedes_bid_cutoff"] is expected
        assert a["prior_day_actual_receipt_verified"] is False
        assert a["actual_market_instant_match"] is False
