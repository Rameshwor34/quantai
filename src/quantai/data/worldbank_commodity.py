"""Read-only World Bank Pink Sheet monthly historical archive audit.

Bounded XLSX parser, never executes formulas/connections, never fetches or writes raw
records. This is latest captured historical data, not an as-issued vintage archive.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
import stat
import zipfile
from bisect import bisect_right
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, localcontext
from pathlib import Path, PurePosixPath
from typing import Literal
from xml.etree import ElementTree as ET

FILENAME = "CMO-Historical-Data-Monthly.xlsx"
RECEIPT_FILENAME = "worldbank-commodity-source-receipt.json"
SOURCE_URL = "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx"
CATALOG_URL = "https://datacatalog.worldbank.org/search/dataset/0038238/commodity-prices-history-and-projections"
LICENSE_URL = "https://datacatalog.worldbank.org/public-licenses"
SOURCE_SHA256 = "d7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14"
RECEIPT_SHA256 = "a5f213e599885f5567950021543b8410fd40ff4b094906f3903e708201082bc3"
CAPTURE = datetime.fromisoformat("2026-12-26T04:41:33.854842+00:00")
FIRST = date(1960, 1, 1)
LAST = date(2026, 11, 1)
ROW_COUNT = 803
LNG_ESTIMATE_MONTHS = (date(2026, 10, 1), date(2026, 11, 1))
M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
P = "{http://schemas.openxmlformats.org/package/2006/relationships}"
Mode = Literal["capture_only", "release_proxy"]
DELAYS = (0, 3, 7)
MISSING_TOKENS = {"…", "...", ""}


@dataclass(frozen=True)
class Series:
    key: str
    col: str
    title: str
    units: str
    category: str
    description_row: int
    known_breaks: tuple[date, ...] = ()


SERIES = (
    Series("oil_average", "B", "Crude oil, average", "($/bbl)", "energy", 7),
    Series("brent", "C", "Crude oil, Brent", "($/bbl)", "energy", 8),
    Series("wti", "E", "Crude oil, WTI", "($/bbl)", "energy", 10),
    Series("coal_au", "F", "Coal, Australian", "($/mt)", "energy", 4,
           (date(2002, 1, 1), date(2015, 1, 1), date(2022, 2, 1))),
    Series("gas_us", "H", "Natural gas, US", "($/mmbtu)", "energy", 13),
    Series("gas_eu", "I", "Natural gas, Europe", "($/mmbtu)", "energy", 12,
           (date(2000, 6, 1), date(2010, 4, 1), date(2015, 4, 1))),
    Series("lng_japan", "J", "Liquefied natural gas, Japan", "($/mmbtu)", "energy", 14),
    Series("gas_index", "K", "Natural gas index", "(2010=100)", "energy", 11),
    Series("cocoa", "L", "Cocoa", "($/kg)", "agriculture", 18),
    Series("coffee_arabica", "M", "Coffee, Arabica", "($/kg)", "agriculture", 19),
    Series("soybeans", "Y", "Soybeans", "($/mt)", "agriculture", 36,
           (date(2007, 12, 1), date(2021, 1, 1), date(2025, 1, 1))),
    Series("maize", "AE", "Maize", "($/mt)", "agriculture", 41),
    Series("rice_thai5", "AG", "Rice, Thai 5% ", "($/mt)", "agriculture", 42),
    Series("wheat_hrw", "AL", "Wheat, US HRW", "($/mt)", "agriculture", 48, (date(2020, 7, 1),)),
    Series("aluminum", "BK", "Aluminum", "($/mt)", "metals", 88, (date(2005, 1, 1),)),
    Series("copper", "BM", "Copper", "($/mt)", "metals", 89),
    Series("nickel", "BP", "Nickel", "($/mt)", "metals", 93, (date(2005, 1, 1),)),
    Series("gold", "BR", "Gold", "($/troy oz)", "metals", 103, (date(2025, 6, 1),)),
    Series("silver", "BT", "Silver", "($/troy oz)", "metals", 105, (date(1962, 1, 1), date(1976, 7, 1))),
)
SPECS = {s.key: s for s in SERIES}


@dataclass(frozen=True)
class Pilot:
    rows: dict[date, dict[str, Decimal | None]]
    source_mentions: dict[str, bool]
    excluded_error_cells: int


@dataclass(frozen=True)
class Observation:
    month: date
    value: Decimal
    captured_at: datetime


def _bytes(root: Path, name: str, sha: str, cap: int) -> bytes:
    root = Path(root)
    if not root.is_dir() or root.is_symlink() or root.is_junction():
        raise ValueError("explicit regular source directory required")
    p = root / name
    if not p.is_file() or p.is_symlink() or p.is_junction():
        raise ValueError("regular source file required")
    before = p.stat()
    if before.st_size > cap:
        raise ValueError("source size cap exceeded")
    with p.open("rb") as handle:
        data = handle.read(cap + 1)
    after = p.stat()
    ident = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)  # noqa: E731
    if len(data) > cap or ident(before) != ident(after) or hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("source identity mismatch")
    return data


def _zip(data: bytes) -> zipfile.ZipFile:
    if not data or len(data) > 2 * 1024 * 1024:
        raise ValueError("compressed workbook size cap")
    z = zipfile.ZipFile(io.BytesIO(data))
    try:
        members = z.infolist()
        if not 1 <= len(members) <= 64 or sum(i.file_size for i in members) > 8 * 1024 * 1024:
            raise ValueError("workbook archive member/size cap")
        names = set()
        for item in members:
            name = item.filename
            candidate = PurePosixPath(name)
            if (not name or item.orig_filename != name or "\\" in name or ":" in name or candidate.is_absolute() or item.is_dir()
                    or any(v in {"", ".", ".."} for v in name.split("/")) or name.casefold() in names
                    or item.flag_bits & 1 or stat.S_ISLNK(item.external_attr >> 16)
                    or item.file_size > 4 * 1024 * 1024
                    or item.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}):
                raise ValueError("unsafe or unsupported workbook member")
            names.add(name.casefold())
    except Exception:
        z.close()
        raise
    return z


def _xml(z: zipfile.ZipFile, name: str, cap: int) -> ET.Element:
    info = z.getinfo(name)
    if info.file_size > cap:
        raise ValueError("XML member size cap")
    with z.open(info) as handle:
        content = handle.read(cap + 1)
    if len(content) > cap or len(content) != info.file_size:
        raise ValueError("XML size mismatch")
    # For the explicitly pinned UTF-8 format, reject declarations of DTD/entities
    # and NUL bytes before using the non-networking stdlib ElementTree parser.
    if b"<!DOCTYPE" in content.upper() or b"<!ENTITY" in content.upper() or b"\x00" in content:
        raise ValueError("DTD/entity/unsupported XML encoding")
    return ET.fromstring(content)


def _sheet_paths(workbook: ET.Element, relationships: ET.Element) -> dict[str, str]:
    sheets = workbook.findall(M + "sheets/" + M + "sheet")
    rels = relationships.findall(P + "Relationship")
    ids = [r.get("Id") for r in rels]
    names = [s.get("name") for s in sheets]
    if len(set(ids)) != len(ids) or len(set(names)) != len(names):
        raise ValueError("duplicate workbook relationships/sheet names")
    targets = {}
    for name, expected in (("Monthly Prices", "worksheets/sheet2.xml"), ("Description", "worksheets/sheet4.xml")):
        matched = [s for s in sheets if s.get("name") == name and s.get("state", "visible") == "visible"]
        if len(matched) != 1:
            raise ValueError("required named visible worksheet absent")
        rid = matched[0].get(R + "id")
        matches = [r for r in rels if r.get("Id") == rid]
        if (len(matches) != 1 or matches[0].get("Target") != expected
                or matches[0].get("TargetMode", "Internal") != "Internal"
                or matches[0].get("Type") != R[1:-1] + "/worksheet"):
            raise ValueError("unexpected worksheet relationship")
        targets[name] = "xl/" + expected
    shared = [r for r in rels if r.get("Type") == R[1:-1] + "/sharedStrings"]
    if len(shared) != 1 or shared[0].get("Target") != "sharedStrings.xml" or shared[0].get("TargetMode", "Internal") != "Internal":
        raise ValueError("unexpected shared string target")
    return targets


def _strings(root: ET.Element) -> list[str]:
    strings = ["".join(t.text or "" for t in si.iter(M + "t")) for si in root.findall(M + "si")]
    if not 1 <= len(strings) <= 5000 or any(len(s) > 20000 for s in strings):
        raise ValueError("shared strings cap")
    return strings


def _row_cells(row: ET.Element, strings: list[str], *, allow_external_error: bool = False) -> dict[str, tuple[str, str]]:
    rn = row.get("r", "")
    if not re.fullmatch(r"[1-9][0-9]{0,3}", rn):
        raise ValueError("invalid worksheet row reference")
    cells = {}
    for c in row.findall(M + "c"):
        ref = c.get("r", "")
        match = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,3})", ref)
        if match is None or match.group(2) != rn or match.group(1) in cells:
            raise ValueError("invalid or duplicate cell reference")
        col = match.group(1)
        if c.find(M + "f") is not None:
            raise ValueError("formula cell forbidden")
        t, raw = c.get("t", "n"), c.findtext(M + "v")
        if raw is None:
            if t != "n":
                raise ValueError("unsupported empty typed cell")
            cells[col] = ("empty", "")
        elif t == "s":
            if not re.fullmatch(r"0|[1-9][0-9]{0,4}", raw) or int(raw) >= len(strings):
                raise ValueError("invalid shared string index")
            cells[col] = ("s", strings[int(raw)])
        elif t == "n":
            if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]{1,3})?", raw) or len(raw) > 80:
                raise ValueError("malformed numeric cell")
            v = Decimal(raw)
            if not v.is_finite() or abs(v) > 1000000000:
                raise ValueError("unbounded numeric cell")
            cells[col] = ("n", raw)
        elif t == "e" and allow_external_error and raw == "#VALUE!":
            cells[col] = ("e", raw)
        else:
            raise ValueError("unsupported typed worksheet cell")
    return cells


def _month(text: str) -> date:
    if not re.fullmatch(r"[0-9]{4}M(?:0[1-9]|1[0-2])", text):
        raise ValueError("invalid monthly label")
    return date(int(text[:4]), int(text[5:]), 1)


def _next(month: date) -> date:
    if month.day != 1:
        raise ValueError("month must be the first day")
    return date(month.year + (month.month == 12), (month.month % 12) + 1, 1)


def _month_gap(a: date, b: date) -> int:
    return 12 * (b.year - a.year) + b.month - a.month


def _selected_value(cell: tuple[str, str]) -> Decimal | None:
    t, raw = cell
    if t in {"empty", "s"} and raw in MISSING_TOKENS:
        return None
    if t != "n":
        raise ValueError("unexpected selected price token")
    value = Decimal(raw)
    if not value.is_finite() or value <= 0:
        raise ValueError("nonpositive/nonfinite selected monthly quotation")
    return value


def parse_workbook(data: bytes) -> Pilot:
    with _zip(data) as z:
        paths = _sheet_paths(_xml(z, "xl/workbook.xml", 65536), _xml(z, "xl/_rels/workbook.xml.rels", 65536))
        strings = _strings(_xml(z, "xl/sharedStrings.xml", 262144))
        sheet = _xml(z, paths["Monthly Prices"], 4 * 1024 * 1024)
        rows = sheet.findall(M + "sheetData/" + M + "row")
        if len(rows) != 809:
            raise ValueError("unexpected monthly worksheet row count")
        parsed = [_row_cells(r, strings, allow_external_error=True) for r in rows]
        if [r.get("r") for r in rows] != [str(i) for i in range(1, 810)]:
            raise ValueError("missing or unordered worksheet row")
        if parsed[0].get("A") != ("s", "World Bank Commodity Price Data (The Pink Sheet)") or parsed[1].get("A") != ("s", "monthly prices in nominal US dollars, 1960 to present") or parsed[2].get("A") != ("s", "(monthly series are available only in nominal US dollars)") or parsed[3].get("A") != ("s", "Updated on December 02, 2026"):
            raise ValueError("unexpected edition/currency/worksheet metadata")
        for spec in SERIES:
            if parsed[4].get(spec.col) != ("s", spec.title) or parsed[5].get(spec.col) != ("s", spec.units):
                raise ValueError("selected series name/unit mismatch")
        # The excluded iron-ore field has a conflicting header/description unit history.
        if parsed[4].get("BL") != ("s", "Iron ore, cfr spot") or parsed[5].get("BL") != ("s", "($/dmtu)"):
            raise ValueError("unexpected excluded iron ore identity")
        results = {}
        month = FIRST
        errors = 0
        for row in parsed[6:]:
            cell = row.get("A")
            if cell is None or cell[0] != "s" or _month(cell[1]) != month:
                raise ValueError("nonconsecutive or duplicate month")
            if any(col not in row for col in (s.col for s in SERIES)):
                raise ValueError("selected cell absent")
            results[month] = {s.key: _selected_value(row[s.col]) for s in SERIES}
            errors += sum(t == "e" for t, _ in row.values())
            month = _next(month)
        if len(results) != ROW_COUNT or max(results) != LAST:
            raise ValueError("unexpected monthly date coverage")
        desc = _xml(z, paths["Description"], 1024 * 1024)
        desc_rows = {r.get("r"): r for r in desc.findall(M + "sheetData/" + M + "row")}
        mentions = {}
        for spec in SERIES:
            selected = desc_rows.get(str(spec.description_row))
            if selected is None:
                raise ValueError("missing source-description row")
            # Description sheet may contain complex formatting; inspect only B/T exact
            # cells, never evaluate formulas or browse listed source links.
            text = _row_cells(selected, strings)
            source = text.get("T")
            definition = text.get("B")
            if (source is None or source[0] != "s" or definition is None or definition[0] != "s"
                    or "World Bank." not in source[1]):
                raise ValueError("missing source description")
            mentions[spec.key] = source[1].strip() != "World Bank."
        iron = _row_cells(desc_rows["90"], strings)
        if "US dollar/dry ton and contract in US cents/dmtu" not in iron["B"][1]:
            raise ValueError("excluded iron ore unit conflict not witnessed")
    return Pilot(results, mentions, errors)


def load_pilot(root: Path) -> Pilot:
    receipt = json.loads(_bytes(root, RECEIPT_FILENAME, RECEIPT_SHA256, 4096))
    expected = {"source": SOURCE_URL, "bytes": 588632, "sha256": SOURCE_SHA256,
                "retrieved_utc": CAPTURE.isoformat(), "metadata": CATALOG_URL,
                "license": "CC BY 4.0 dataset metadata; third-party exceptions and terms require review"}
    if receipt != expected:
        raise ValueError("unexpected source receipt")
    data = _bytes(root, FILENAME, SOURCE_SHA256, 2 * 1024 * 1024)
    if len(data) != expected["bytes"]:
        raise ValueError("source size mismatch")
    return parse_workbook(data)


def _float(d: Decimal) -> float:
    out = float(d)
    if not math.isfinite(out):
        raise ValueError("nonfinite derived feature")
    return out


def coverage(pilot: Pilot) -> dict:
    months = sorted(pilot.rows)
    out = {}
    for spec in SERIES:
        valid = [m for m in months if pilot.rows[m][spec.key] is not None]
        before = sum(m < valid[0] for m in months) if valid else len(months)
        after = sum(m > valid[-1] for m in months) if valid else 0
        internal = len(months)-len(valid)-before-after
        out[spec.key] = {
            "category": spec.category, "unit": spec.units,
            "currency": "dimensionless index" if spec.key == "gas_index" else "nominal USD",
            "observed": len(valid), "missing": len(months)-len(valid), "missing_before_first": before,
            "missing_after_last": after, "missing_between": internal,
            "first_observed_month": valid[0].isoformat() if valid else None,
            "last_observed_month": valid[-1].isoformat() if valid else None,
            "known_definition_break_months": [m.isoformat() for m in spec.known_breaks],
            "provider_estimate_months": [m.isoformat() for m in LNG_ESTIMATE_MONTHS if m in pilot.rows] if spec.key == "lng_japan" else [],
            "description_lists_non_world_bank_sources": pilot.source_mentions[spec.key],
        }
    return out


PAIRS = {
    "brent_minus_wti": ("brent", "wti", "difference"),
    "gas_eu_minus_us": ("gas_eu", "gas_us", "difference"),
    "gold_to_silver": ("gold", "silver", "ratio"),
    "wheat_to_maize": ("wheat_hrw", "maize", "ratio"),
    "copper_to_nickel": ("copper", "nickel", "ratio"),
}


def build_features(pilot: Pilot) -> tuple[dict[str, tuple[Observation, ...]], dict]:
    features, exclusions = {}, {}
    months = sorted(pilot.rows)
    with localcontext() as ctx:
        ctx.prec = 34
        for spec in SERIES:
            missing = breaks = estimates = 0
            obs = []
            for prior, current in zip(months, months[1:]):
                previous_value = pilot.rows[prior][spec.key]
                current_value = pilot.rows[current][spec.key]
                if _month_gap(prior, current) != 1 or previous_value is None or current_value is None:
                    missing += 1
                elif spec.key == "lng_japan" and (prior in LNG_ESTIMATE_MONTHS or current in LNG_ESTIMATE_MONTHS):
                    estimates += 1
                elif current in spec.known_breaks:
                    breaks += 1
                else:
                    obs.append(Observation(current, (current_value / previous_value - 1) * 100, CAPTURE))
            name = f"{spec.key}_monthly_quote_change_percent"
            features[name] = tuple(obs)
            exclusions[name] = {"missing_or_nonadjacent_pair": missing, "known_definition_break_crossing": breaks,
                                "provider_estimate_pair": estimates,
                                "unit": "percentage change in adjacent monthly quoted averages/index, not trade return"}
        for name, (left, right, op) in PAIRS.items():
            if SPECS[left].units != SPECS[right].units:
                raise ValueError("cross-unit pair forbidden")
            obs = []
            for month in months:
                a, b = pilot.rows[month][left], pilot.rows[month][right]
                if a is not None and b is not None:
                    obs.append(Observation(month, a-b if op == "difference" else a/b, CAPTURE))
            features[name] = tuple(obs)
            exclusions[name] = {"missing_matched_month": len(months)-len(obs),
                                "unit": SPECS[left].units if op == "difference" else "dimensionless ratio of like units",
                                "definition_breaks_can_change_level_comparability": True}
    return features, exclusions


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("aware instant required")
    return value.astimezone(UTC)


def _second_weekday(next_month: date) -> date:
    if next_month.day != 1:
        raise ValueError("calendar month expected")
    d = next_month
    count = 0
    while count < 2:
        if d.weekday() < 5:
            count += 1
        if count < 2:
            d += timedelta(days=1)
    return d


def available_at(obs: Observation, mode: Mode, delay_days: int | None = None) -> datetime:
    if mode == "capture_only" and delay_days is None:
        instant = _utc(obs.captured_at)
    elif mode == "release_proxy" and type(delay_days) is int and delay_days in DELAYS:
        # Source says second business day; holiday calendar and original issue/revision
        # timestamp unverified. Interpret second Mon-Fri date + next UTC midnight + lag.
        d = _second_weekday(_next(obs.month)) + timedelta(days=1+delay_days)
        instant = datetime.combine(d, time.min, UTC)
    else:
        raise ValueError("invalid release mode/lag")
    if instant < datetime.combine(_next(obs.month), time.min, UTC):
        raise ValueError("availability before completed calendar month")
    return instant


class FeatureIndex:
    def __init__(self, observations: tuple[Observation, ...], mode: Mode, delay_days: int | None = None):
        self.observations = observations
        self.available = tuple(available_at(o, mode, delay_days) for o in observations)
        if any(a.month >= b.month for a, b in zip(observations, observations[1:])) or any(a > b for a, b in zip(self.available, self.available[1:])):
            raise ValueError("nonmonotone feature months/availability")

    def lookup(self, decision: datetime, max_age_months: int = 2) -> tuple[str, Observation | None]:
        when = _utc(decision)
        if type(max_age_months) is not int or not 1 <= max_age_months <= 12:
            raise ValueError("invalid month age cap")
        i = bisect_right(self.available, when)-1
        if i < 0:
            return "clock_unavailable", None
        obs = self.observations[i]
        age = _month_gap(obs.month, when.date())
        if age < 1:
            raise ValueError("same or future month lookup")
        if age > max_age_months:
            return "stale", None
        return "supported", obs


def _schedule() -> tuple[datetime, ...]:
    months, month = [], date(2016, 1, 1)
    while month <= date(2024, 12, 1):
        months.append(month)
        month = _next(month)
    return tuple(datetime.combine(m.replace(day=d), time.min, UTC) for m in months for d in (1, 5, 10, 15))


def _schedule_audit(index: FeatureIndex, dates: tuple[datetime, ...]) -> dict:
    counts = {str(d): {"decisions": 0, "supported": 0, "clock_unavailable": 0, "stale": 0,
                       "age_one_month": 0, "age_two_months": 0} for d in (1, 5, 10, 15)}
    for when in dates:
        bucket = counts[str(when.day)]
        bucket["decisions"] += 1
        state, obs = index.lookup(when)
        bucket[state] += 1
        if obs is not None:
            age = _month_gap(obs.month, when.date())
            bucket["age_one_month" if age == 1 else "age_two_months"] += 1
    return counts


def audit_worldbank_commodity(root: Path) -> dict:
    pilot = load_pilot(root)
    features, excluded = build_features(pilot)
    schedule = _schedule()
    summaries = {}
    for name, obs in features.items():
        exact = FeatureIndex(obs, "capture_only")
        summaries[name] = {
            "supported_source_months": len(obs), "unit_and_pair_exclusions": excluded[name],
            "minimum": _float(min(o.value for o in obs)) if obs else None,
            "maximum": _float(max(o.value for o in obs)) if obs else None,
            "capture_immediately_before": exact.lookup(CAPTURE-timedelta(microseconds=1))[0],
            "capture_exact": exact.lookup(CAPTURE)[0],
            "capture_only": _schedule_audit(exact, schedule),
            "release_proxy": {str(d): _schedule_audit(FeatureIndex(obs, "release_proxy", d), schedule) for d in DELAYS},
        }
    result = {
        "schema_version": 1, "scope": "latest captured historical quoted monthly prices; no as-issued claim",
        "source": {"attribution": "World Bank, Commodity Price Data (The Pink Sheet), edition 2 December 2026",
                   "catalog_url": CATALOG_URL, "license_url": LICENSE_URL, "source_url": SOURCE_URL,
                   "sha256": SOURCE_SHA256, "receipt_sha256": RECEIPT_SHA256, "bytes": 588632,
                   "captured_at": CAPTURE.isoformat(), "worksheet": "Monthly Prices", "named_description_read": True,
                   "edition": "2026-12-02", "source_rows": len(pilot.rows),
                   "first_month": FIRST.isoformat(), "last_month": LAST.isoformat(),
                   "metadata_license": "CC-BY 4.0; terms and third-party sources require independent redistribution review",
                   "source_description_non_world_bank_flags": sum(pilot.source_mentions.values()),
                   "commercial_redistribution_cleared": False},
        "coverage": coverage(pilot), "features": summaries,
        "excluded": {"unselected_series_error_cells": pilot.excluded_error_cells,
                     "iron_ore": "header $/dmtu conflicts with description's spot USD/dry ton and contract US cents/dmtu",
                     "no_formula_or_external_connection_execution": True,
                     "lng_japan_recent_two_observations_provider_estimates": True},
        "clock": {"published_schedule_claim": "second business day of following month; actual historic timing absent",
                  "retrospective_proxy": "second Monday-Friday calendar date of following month, next UTC midnight plus delay; holidays and provider timezone not established",
                  "delay_days": list(DELAYS), "max_age_calendar_months": 2,
                  "hypothetical_schedule": "UTC label day 1, 5, 10, 15 of each month 2016–2024; no market labels"},
        "limits": {"quote_change_not_tradable_return": True, "known_break_list_not_exhaustive": True,
                   "gas_index_can_reweight_every_five_years": True,
                   "true_vintage_unknown": True, "raw_rows_exported": False,
                   "registered_holdout_reopened": False, "forecast_performance_evaluated": False, "live_trading": False},
    }
    canonical = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    result["aggregate_sha256"] = hashlib.sha256(canonical.encode()).hexdigest()
    return result
