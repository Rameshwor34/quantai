from __future__ import annotations

import hashlib
import io
import zipfile
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from xml.etree import ElementTree as ET

import pytest

from quantai.data.worldbank_commodity import (
    CAPTURE,
    SERIES,
    FeatureIndex,
    M,
    Observation,
    Pilot,
    _bytes,
    _month,
    _row_cells,
    _selected_value,
    _sheet_paths,
    _xml,
    _zip,
    available_at,
    build_features,
    coverage,
)


def _archive(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in entries:
            z.writestr(name, data)
    return stream.getvalue()


@pytest.mark.parametrize("name", ["../bad", "/bad", "C:/bad", "xl/../bad", "xl\\bad"])
def test_unsafe_zip_name_rejected(name):
    with pytest.raises(ValueError, match="unsafe"):
        _zip(_archive([(name.replace("\\", "/"), "x")]).replace(b"xl/bad", b"xl\\bad") if "\\" in name else _archive([(name, "x")]))


def test_duplicate_and_xml_entity_rejected():
    with pytest.raises(ValueError, match="unsafe"):
        _zip(_archive([("xl/a.xml", "x"), ("XL/A.XML", "y")]))
    with _zip(_archive([("xl/a.xml", '<!DOCTYPE x [<!ENTITY a "x">]><x>&a;</x>')])) as z:
        with pytest.raises(ValueError, match="DTD"):
            _xml(z, "xl/a.xml", 1024)


def test_pin_cap_tamper(tmp_path):
    p = tmp_path / "p.xlsx"
    p.write_bytes(b"hello")
    pin = hashlib.sha256(b"hello").hexdigest()
    assert _bytes(tmp_path, p.name, pin, 5) == b"hello"
    with pytest.raises(ValueError, match="size cap"):
        _bytes(tmp_path, p.name, pin, 4)
    p.write_bytes(b"other")
    with pytest.raises(ValueError, match="identity mismatch"):
        _bytes(tmp_path, p.name, pin, 5)


def test_shared_strings_and_no_formula():
    n = M[1:-1]
    row = ET.fromstring(f'<row xmlns="{n}" r="7"><c r="A7" t="s"><v>0</v></c><c r="B7"><v>1.25</v></c></row>')
    assert _row_cells(row, ["1960M01"]) == {"A": ("s", "1960M01"), "B": ("n", "1.25")}
    for body in ('<c r="B7"><f>1+1</f><v>2</v></c>', '<c r="B6"><v>1</v></c>',
                 '<c r="B7" t="s"><v>99999</v></c>', '<c r="B7"><v>NaN</v></c>',
                 '<c r="B7"><v>1</v></c><c r="B7"><v>2</v></c>'):
        with pytest.raises(ValueError):
            _row_cells(ET.fromstring(f'<row xmlns="{n}" r="7">{body}</row>'), ["ok"])


def test_workbook_named_sheet_must_be_internal():
    workbook = ET.fromstring('<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Monthly Prices" r:id="x"/><sheet name="Description" r:id="d"/></sheets></workbook>')
    raw = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="x" Target="worksheets/sheet2.xml" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/><Relationship Id="d" Target="worksheets/sheet4.xml" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/><Relationship Id="s" Target="sharedStrings.xml" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings"/></Relationships>'
    assert _sheet_paths(workbook, ET.fromstring(raw))["Monthly Prices"] == "xl/worksheets/sheet2.xml"
    with pytest.raises(ValueError):
        _sheet_paths(workbook, ET.fromstring(raw.replace('Target="worksheets/sheet2.xml"', 'TargetMode="External" Target="worksheets/sheet2.xml"')))


@pytest.mark.parametrize("text", ["1960M00", "1960M13", "1960-01", "2026M1"])
def test_month_invalid(text):
    with pytest.raises(ValueError):
        _month(text)


def test_values_missing_and_invalid():
    for s in ("…", "...", ""):
        assert _selected_value(("s", s)) is None
    assert _selected_value(("n", "1.25")) == Decimal("1.25")
    for cell in (("s", "1.25"), ("n", "0"), ("n", "-1"), ("n", "NaN"), ("e", "#VALUE!")):
        with pytest.raises(ValueError):
            _selected_value(cell)


def _fixture():
    months = (date(2021, 11, 1), date(2021, 12, 1), date(2022, 1, 1), date(2022, 2, 1), date(2022, 3, 1))
    rows = {m: {s.key: Decimal(10+i) for s in SERIES} for i, m in enumerate(months)}
    rows[months[1]]["wti"] = None
    rows[months[2]]["brent"] = Decimal(18)
    return Pilot(rows, {s.key: True for s in SERIES}, 0)


def test_adjacent_quote_change_no_gap_and_known_break():
    pilot = _fixture()
    features, excluded = build_features(pilot)
    wti = features["wti_monthly_quote_change_percent"]
    assert len(wti) == 2 and wti[0].month == date(2022, 2, 1)
    assert excluded["wti_monthly_quote_change_percent"]["missing_or_nonadjacent_pair"] == 2
    coal = features["coal_au_monthly_quote_change_percent"]
    assert all(o.month != date(2022, 2, 1) for o in coal)
    assert excluded["coal_au_monthly_quote_change_percent"]["known_definition_break_crossing"] == 1
    assert coverage(pilot)["wti"]["missing_between"] == 1
    assert [o.value for o in features["brent_minus_wti"] if o.month == date(2022, 1, 1)] == [Decimal(6)]
    assert not any(o.month == date(2021, 12, 1) for o in features["brent_minus_wti"])


def test_monthly_release_proxy_no_same_month_and_boundary():
    nov = Observation(date(2024, 11, 1), Decimal(5), CAPTURE)
    # Dec 1 2024 Sunday; first weekday Monday 2nd, second Tuesday 3rd.
    instant = datetime(2024, 12, 4, tzinfo=UTC)
    assert available_at(nov, "release_proxy", 0) == instant
    assert available_at(nov, "release_proxy", 7) == instant + timedelta(days=7)
    idx = FeatureIndex((nov,), "release_proxy", 0)
    assert idx.lookup(datetime(2024, 11, 30, 23, tzinfo=UTC)) == ("clock_unavailable", None)
    assert idx.lookup(instant-timedelta(microseconds=1)) == ("clock_unavailable", None)
    assert idx.lookup(instant) == ("supported", nov)
    assert idx.lookup(datetime(2025, 2, 1, tzinfo=UTC)) == ("stale", None)


def test_capture_exact_independent_of_release_proxy():
    recent = Observation(date(2026, 11, 1), Decimal(5), CAPTURE)
    idx = FeatureIndex((recent,), "capture_only")
    assert idx.lookup(CAPTURE-timedelta(microseconds=1)) == ("clock_unavailable", None)
    assert idx.lookup(CAPTURE) == ("supported", recent)
    with pytest.raises(ValueError):
        available_at(recent, "capture_only", 0)
    with pytest.raises(ValueError):
        available_at(recent, "release_proxy", 2)
    with pytest.raises(ValueError):
        idx.lookup(datetime(2026, 12, 26))
    with pytest.raises(ValueError):
        FeatureIndex((recent, recent), "capture_only")
    with pytest.raises(ValueError):
        available_at(Observation(date(2026, 12, 1), Decimal(1), CAPTURE), "capture_only")



def test_provider_lng_estimates_not_admitted_as_quote_changes():
    months = (date(2026, 8, 1), date(2026, 9, 1), date(2026, 10, 1), date(2026, 11, 1))
    rows = {m: {s.key: Decimal(10+i) for s in SERIES} for i, m in enumerate(months)}
    pilot = Pilot(rows, {s.key: True for s in SERIES}, 0)
    features, controls = build_features(pilot)
    assert len(features["lng_japan_monthly_quote_change_percent"]) == 1
    assert controls["lng_japan_monthly_quote_change_percent"]["provider_estimate_pair"] == 2
    assert coverage(pilot)["lng_japan"]["provider_estimate_months"] == ["2026-10-01", "2026-11-01"]
    assert len(features["brent_monthly_quote_change_percent"]) == 3
