"""Pinned CFTC 2024 futures-only position audit. No signals, orders or raw export."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import stat
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.paper.journal import read_bounded

INDEX = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm"
TERMS = "https://www.cftc.gov/WebPolicy/index.htm"
SCHEDULE = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm"
SCHEDULE_CHANGE = "https://www.cftc.gov/PressRoom/PressReleases/9336-26"
TFF_NOTES = "https://www.cftc.gov/sites/default/files/idc/groups/public/%40commitmentsoftraders/documents/file/tfmexplanatorynotes.pdf"
DISAGG_NOTES = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/DisaggregatedExplanatoryNotes/index.htm"
RECEIPT = "cftc-source-receipt.json"
RECEIPT_SHA = "2202df30aa10f5be64b80bf5da2d6f19c61b50e65c2e0379a8e755a2f48df5d0"
DATES = tuple(date(2024, 1, 2) + timedelta(days=7*i) for i in range(53))
SCALE = 100_000  # share ticks per 100% (one-share unit)
CODE = re.compile(r"[A-Z0-9+]{6}\Z")
INT = re.compile(r"[0-9]{1,12}\Z")
SIGNED = re.compile(r"[+-]?[0-9]{1,12}\Z")


@dataclass(frozen=True)
class Spec:
    family: str
    file: str
    member: str
    sha: str
    payload_sha: str
    header_sha: str
    archive_bytes: int
    expanded_bytes: int
    compressed_bytes: int
    width: int
    row_count: int
    market_count: int
    requested_at: str
    categories: tuple[tuple[str, int, int | None], ...]
    total_idx: int
    change_idx: int
    selected: tuple[str, ...]

    @property
    def capture_entry(self):
        return {"source": "https://www.cftc.gov/files/dea/history/" + self.file,
                "retrieved_utc": self.requested_at, "status": 200,
                "bytes": self.archive_bytes, "sha256": self.sha}


SPECS = (
    Spec("disaggregated", "fut_disagg_txt_2024.zip", "f_year.txt",
         "5e40f60993120d26c116ab347beaf93702f5da60c7bdccbbee43cb3d0a91d01a",
         "3505542af3b83cb6c0187b7c6161f5b002828e461d0e57a74230c302a7ea2b95",
         "c90472ca3e659196581baf698081a1b61c2104352186858fe27321044f6c63d3",
         2381296, 21944711, 2381178, 191, 13601, 311, "2026-12-26T06:04:45.593551+00:00",
         (("producer_merchant", 8, None), ("swap_dealer", 10, 12), ("managed_money", 13, 15),
          ("other_reportable", 16, 18)), 19, 55, ("001602", "067411", "088691", "088695")),
    Spec("financial", "fut_fin_txt_2024.zip", "FinFutYY.txt",
         "3f00585741a7cf76c207df640951d644dd91ff22a1106b38ca37a2469c765637",
         "a91545400fd780a3d7c390cbb02fb5bf085e96e410fafa128dd4f72f62b608f2",
         "d06466b76647943cebbdab425b2a661d53f0ab7a60f890cf1aa581d167dfd05d",
         563591, 2446910, 563469, 87, 3163, 74, "2026-12-26T06:04:46.019644+00:00",
         (("dealer", 8, 10), ("asset_manager", 11, 13), ("leveraged_money", 14, 16),
          ("other_reportable", 17, 19)), 20, 24, ("099741", "133741", "133742", "13874A", "13874+")),
)


@dataclass(frozen=True)
class Row:
    day: date
    code: str
    name: str
    identity: tuple[str, str, str]
    units: str
    oi: int
    parts: dict[str, tuple[int, int, int]]
    errors: tuple[int, int, int, int]
    provider_change: int | None


def pinned(path: Path, expected: str, limit: int) -> bytes:
    payload = read_bounded(path, limit)
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("source SHA mismatch")
    return payload


def unzip(data: bytes, spec: Spec) -> bytes:
    if len(data) != spec.archive_bytes or len(data) > 4_000_000:
        raise ValueError("unexpected archive size")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        members = z.infolist()
        if len(members) != 1:
            raise ValueError("exact one ZIP member required")
        item = members[0]
        if (item.filename != spec.member or item.orig_filename != spec.member or item.is_dir()
                or item.file_size != spec.expanded_bytes or item.file_size > 24_000_000
                or item.compress_size != spec.compressed_bytes or item.flag_bits & 1
                or stat.S_ISLNK(item.external_attr >> 16)
                or item.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}):
            raise ValueError("unsafe/unexpected ZIP member")
        with z.open(item) as f:
            payload = f.read(spec.expanded_bytes+1)
    if len(payload) != spec.expanded_bytes or hashlib.sha256(payload).hexdigest() != spec.payload_sha:
        raise ValueError("expanded payload mismatch")
    return payload


def text(value: str) -> str:
    value = value.strip()
    if not value or len(value) > 250 or not value.isascii() or any(ord(x) < 32 for x in value):
        raise ValueError("invalid selected text")
    return value


def integer(value: str) -> int:
    value = value.strip()
    if not INT.fullmatch(value):
        raise ValueError("noncanonical contract count")
    return int(value)


def change(value: str) -> int | None:
    value = value.strip()
    if value == ".":
        return None
    if not SIGNED.fullmatch(value):
        raise ValueError("invalid weekly published change")
    return int(value)


def parse_row(raw: list[str], spec: Spec) -> Row:
    if len(raw) != spec.width:
        raise ValueError("unexpected CSV width")
    day = date.fromisoformat(raw[2])
    if day not in DATES or raw[2] != day.isoformat() or raw[1] != day.strftime("%y%m%d"):
        raise ValueError("report date mismatch/unsupported calendar")
    code = raw[3]
    if not CODE.fullmatch(code) or code != raw[-5].strip() or raw[-1] != "FutOnly":
        raise ValueError("invalid contract identifier or report scope")
    market, region, commodity = (text(raw[i]) for i in (4, 5, 6))
    if market != raw[-4].strip() or commodity != raw[-3].strip() or region not in {"00", "01"}:
        raise ValueError("inconsistent provider identity fields")
    name, units = text(raw[0]), text(raw[-6])
    oi = integer(raw[7])
    if oi <= 0:
        raise ValueError("positive open interest required")
    parts = {cat: (integer(raw[i]), integer(raw[i+1]), integer(raw[s]) if s is not None else 0)
             for cat, i, s in spec.categories}
    j = spec.total_idx
    tl, ts, nl, ns = (integer(raw[i]) for i in range(j, j+4))
    parts["nonreportable"] = (nl, ns, 0)
    if any(v > oi for x in parts.values() for v in x) or tl > oi or ts > oi:
        raise ValueError("category count exceeds open interest")
    spread = sum(p[2] for k, p in parts.items() if k != "nonreportable")
    errors = (tl-sum(p[0] for k,p in parts.items() if k != "nonreportable")-spread,
              ts-sum(p[1] for k,p in parts.items() if k != "nonreportable")-spread,
              oi-tl-nl, oi-ts-ns)
    # Do not silently repair consolidated source discrepancies.
    return Row(day, code, name, (market, region, commodity), units, oi, parts, errors,
               change(raw[spec.change_idx]))


def parse_payload(payload: bytes, spec: Spec) -> list[Row]:
    if len(payload) != spec.expanded_bytes or hashlib.sha256(payload).hexdigest() != spec.payload_sha:
        raise ValueError("unexpected payload")
    # Full schema header pinned, only explicitly selected fields interpreted.
    reader = csv.reader(io.StringIO(payload.decode("utf-8-sig")), strict=True)
    header = next(reader)
    if (len(header) != spec.width or len(set(header)) != spec.width
            or hashlib.sha256("\x1f".join(header).encode()).hexdigest() != spec.header_sha):
        raise ValueError("unexpected CSV schema")
    rows = []
    keys = set()
    for raw in reader:
        item = parse_row(raw, spec)
        key = (item.code, item.day)
        if key in keys or len(rows) >= spec.row_count:
            raise ValueError("duplicate or excessive contract/date rows")
        keys.add(key)
        rows.append(item)
    if len(rows) != spec.row_count or len({r.code for r in rows}) != spec.market_count or {r.day for r in rows} != set(DATES):
        raise ValueError("pinned source coverage mismatch")
    return rows


def profile(rows: list[Row]) -> dict:
    if len(rows) < 12:
        return {"rows": len(rows), "suppressed": True}
    if len({(r.code,r.identity,r.units) for r in rows}) != 1 or any(any(r.errors) for r in rows):
        raise ValueError("noncomparable or unreconciled row")
    categories = sorted(rows[0].parts)
    return {"rows": len(rows), "suppressed": False,
            "category_mean_net_share_ticks": {
                c: round(sum((Fraction((r.parts[c][0]-r.parts[c][1])*SCALE, r.oi) for r in rows), Fraction())/len(rows))
                for c in categories},
            "category_mean_matched_spreading_share_ticks": {
                c: round(sum((Fraction(r.parts[c][2]*SCALE, r.oi) for r in rows), Fraction())/len(rows))
                for c in categories if c not in {"nonreportable", "producer_merchant"}},
            "mean_open_interest_contracts_rounded": round(Fraction(sum(r.oi for r in rows), len(rows)))}


def summarize(rows: list[Row], spec: Spec) -> dict:
    by = defaultdict(list)
    for r in rows:
        by[r.code].append(r)
    counts = Counter()
    examples = {}
    errors_by_code = Counter()
    max_error = 0
    for code, rs in sorted(by.items()):
        rs.sort(key=lambda r:r.day)
        names, units, identities = ({getattr(r, attr) for r in rs} for attr in ("name", "units", "identity"))
        counts["codes_with_name_variation"] += len(names)>1
        counts["codes_with_unit_label_variation"] += len(units)>1
        counts["codes_with_market_region_commodity_variation"] += len(identities)>1
        counts["codes_observed_all_53_labels"] += len(rs)==53
        changes = {"unobserved_labels": len(DATES)-len(rs), "candidate_adjacent_pairs": max(0,len(rs)-1),
                   "gap_pairs": 0, "identity_or_unit_change_pairs": 0,
                   "unreconciled_endpoint_pairs": 0, "provider_change_missing_pairs": 0,
                   "comparable_weekly_change_pairs": 0, "published_oi_change_mismatch_pairs": 0}
        for r in rs:
            if any(r.errors):
                errors_by_code[code] += 1
                max_error = max(max_error, *(abs(v) for v in r.errors))
        for old, new in zip(rs[:-1], rs[1:], strict=True):
            if (new.day-old.day).days != 7:
                changes["gap_pairs"] += 1
            elif (old.units,old.identity)!=(new.units,new.identity):
                changes["identity_or_unit_change_pairs"] += 1
            elif any(old.errors) or any(new.errors):
                changes["unreconciled_endpoint_pairs"] += 1
            elif new.provider_change is None:
                changes["provider_change_missing_pairs"] += 1
            else:
                changes["comparable_weekly_change_pairs"] += 1
                changes["published_oi_change_mismatch_pairs"] += new.provider_change != new.oi-old.oi
        counts.update(changes)
        if code in spec.selected:
            eligible = [r for r in rs if not any(r.errors)] if len(units)==len(identities)==1 else []
            examples[code] = {
                "provider_name_label": sorted(names)[0] if len(names)==1 else "VARIES",
                "provider_unit_label": sorted(units)[0] if len(units)==1 else "VARIES",
                "observed_rows": len(rs), "quarantined_rows": errors_by_code[code],
                "weekly_changes_coverage": changes,
                "first_half_profile": profile([r for r in eligible if r.day.month<=6]),
                "second_half_profile": profile([r for r in eligible if r.day.month>6]),
            }
    if not set(examples)==set(spec.selected):
        raise ValueError("selected market absent")
    return {"source_rows": len(rows), "source_dates": len({r.day for r in rows}),
            "contract_codes": len(by), "coverage_and_change_counts": dict(counts),
            "reconciliation": {"rows_quarantined": sum(errors_by_code.values()),
                               "quarantined_codes": dict(sorted(errors_by_code.items())),
                               "maximum_absolute_identity_residual_contracts": max_error,
                               "no_source_values_repaired": True},
            "fixed_selected_codes": examples}


def receipt_bytes(root: Path) -> bytes:
    root = Path(root)
    source_receipt = json.loads(pinned(root/RECEIPT, RECEIPT_SHA, 4096))
    if source_receipt != [s.capture_entry for s in SPECS]:
        raise ValueError("source acquisition receipt mismatch")
    family = {}
    for spec in SPECS:
        source = pinned(root/spec.file, spec.sha, 4_000_000)
        family[spec.family] = summarize(parse_payload(unzip(source, spec), spec), spec)
    result = {
        "schema": "quantai-cftc-futures-only-2024-local-audit-v1",
        "status": "latest-capture public CFTC historical source, local research only",
        "source": {"official_index": INDEX, "terms": TERMS, "release_schedule": SCHEDULE,
                   "schedule_change": SCHEDULE_CHANGE, "tff_notes": TFF_NOTES,
                   "disaggregated_notes": DISAGG_NOTES, "receipt_sha256": RECEIPT_SHA,
                   "archives": {s.family: {**s.capture_entry, "payload_sha256": s.payload_sha,
                                           "header_sha256": s.header_sha} for s in SPECS},
                   "capture_clock_note": "receipt timestamps are request starts on 2026-12-26; exact completion clock not logged",
                   "rights": "conditional-review; acknowledge CFTC and review potential third-party rights"},
        "protocol": {"futures_only": True, "fixed_year": 2024, "expected_tuesday_labels": 53,
                     "group_families_distinct": True, "units": "reported contract counts, not notional or cross-market physical equivalents",
                     "category_net_share": "(long-short)/open_interest, mean of per-row ratios; matched spreading cancels in net and is profiled separately",
                     "share_ticks_per_one": SCALE, "rounding": "exact rational nearest ties even",
                     "availability": "2024 position date historically normally released later that week, holiday delays possible; no verified historical release event or as-issued data; December 2026 schedule changed, not back-applied",
                     "weekly_change": "exact seven-day same code/unit/identity without quarantined endpoints; compare OI difference with source published change, missing and mismatch not repaired",
                     "selected_profile": "fixed contract identifiers chosen from source metadata before numerical aggregate; code-level unit/identity variation withholds all profiles; half-year cells below 12 suppressed",
                     "quarantine": "nonzero category/total/open-interest integer reconciliation residual, exact record excluded from profiles and pairs",
                     "no_cross_code_pooling": True, "no_trader_counts_inferred": True},
        "families": family,
        "claims": {"as_issued_verified": False, "historical_publication_verified": False,
                   "complete_market_or_spot_coverage": False, "notional_estimated": False,
                   "trading_signal": False, "performance_verified": False, "orders_authorized": False,
                   "commercial_clearance": False, "raw_rows_exported": False},
    }
    raw = json.dumps(result, sort_keys=True, ensure_ascii=True, separators=(",",":"), allow_nan=False).encode()
    result["aggregate_sha256"] = hashlib.sha256(raw).hexdigest()
    return json.dumps(result, sort_keys=True, ensure_ascii=True, separators=(",",":"), allow_nan=False).encode()+b"\n"
