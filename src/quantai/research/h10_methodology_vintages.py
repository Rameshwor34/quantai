"""Documentary H.10 old/new series overlap and base break, private review only.

No historical receipt, tradable currency basket, benchmark replication or
licensed constituent source. Input is a manually reviewed, pinned transcription.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, timedelta
from fractions import Fraction as F

from quantai.research import external_strategy_validation as native

SCHEMA = "quantai-h10-broad-methodology-archive-v1"
ARCHIVE = "https://www.federalreserve.gov/releases/h10/"
TECHNICAL = ARCHIVE + "h10_technical_qa.htm"
ANNOUNCEMENTS = "https://www.federalreserve.gov/feeds/h10.html"
METHODOLOGY = "https://www.federalreserve.gov/econres/notes/feds-notes/revisions-to-the-federal-reserve-dollar-indexes-20190115.html"
DISCLAIMER = "https://www.federalreserve.gov/disclaimer.htm"
MAX_BYTES = 64 * 1024
REBASING = F("1.014163")
SWITCH = "2019-02-04"
REBASE = "2019-06-24"
WEIGHT_UPDATE = "2019-12-16"
OLD_END = "2019-12-31"
# Date metadata, NOT values or original receipt evidence.
# key, first native label, displayed release day, footer last update, extra
# correction date (when the announcement is later than the archived footer).
PLAN = (
    ("2019-01-28", "2019-01-21", "2019-01-28", "2019-01-28", None),
    ("2019-02-05", "2019-01-28", "2019-02-05", "2019-02-05", None),
    ("2019-02-11", "2019-02-04", "2019-02-11", "2019-03-21", "2019-03-25"),
    ("2019-06-17", "2019-06-10", "2019-06-17", "2019-06-17", None),
    ("2019-06-24", "2019-06-17", "2019-06-24", "2019-06-24", None),
    ("2019-07-01", "2019-06-24", "2019-07-01", "2019-07-01", None),
    ("2019-12-30", "2019-12-23", "2019-12-30", "2019-12-30", None),
    ("2020-01-06", "2019-12-30", "2020-01-30", "2020-01-30", "2020-01-30"),
)
# Distinct official date-level operational records; no measured uptime or
# actual channel observation timestamps. The source is the Board notices.
EVENTS = (
    ("2019-02-04", "2019-02-05", "H10_weekly_HTML", "release_delay", "archive_displayed_day"),
    ("2019-03-21", "2019-03-25", "H10_G5_historical", "correction_notice", "notice_text_correction_day"),
    ("2019-06-03", "2019-06-04", "DDP_H10_G5", "publication_delay", "subsequent_availability_notice"),
    ("2019-12-02", "2019-12-03", "DDP_monthly", "missing_date", "reported_correction"),
    ("2020-01-30", "2020-01-30", "H10_DDP_broad_EME", "correction_notice", "reported_correction"),
)
DECIMAL = re.compile(r"[1-9][0-9]{0,3}\.[0-9]{4}\Z")


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _unique(pairs):
    out = {}
    for key, value in pairs:
        _need(key not in out, "duplicate input key")
        out[key] = value
    return out


def _bad(_):
    raise ValueError("nonfinite JSON")


def source_url(key):
    return ARCHIVE + key.replace("-", "") + "/"


def labels(start):
    first = date.fromisoformat(start)
    return [(first + timedelta(days=i)).isoformat() for i in range(5)]


def _kind(key):
    if key < SWITCH:
        return "legacy_only"
    if key >= "2020-01-01":
        return "modern_only"
    return "parallel"


def _base(key):
    if key < SWITCH:
        return None
    return "first_day_2006" if key < REBASE else "january2006_mean"


def _level(value):
    if value is None:
        return None
    _need(type(value) is str and DECIMAL.fullmatch(value), "positive four-decimal native level required")
    return F(value)


def _vector(value, *, present):
    if not present:
        _need(value is None, "unreported method must not be filled")
        return [None] * 5
    _need(type(value) is list and len(value) == 5, "exact five native labels needed")
    return [_level(x) for x in value]


def parse(blob, expected_sha, *, generated):
    _need(type(blob) is bytes and 0 < len(blob) <= MAX_BYTES
          and hashlib.sha256(blob).hexdigest() == expected_sha, "exact transcription pin mismatch")
    doc = json.loads(blob.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_bad)
    _need(type(doc) is dict and set(doc) == {"schema", "input_kind", "weeks"}
          and doc["schema"] == SCHEMA and
          doc["input_kind"] == ("generated_only" if generated else "caller_attested_private_archive_transcription"),
          "explicit input kind or schema mismatch")
    _need(type(doc["weeks"]) is list and len(doc["weeks"]) == len(PLAN), "fixed archive plan required")
    rows, documents = [], []
    for spec, week in zip(PLAN, doc["weeks"], strict=True):
        key, start, display, updated, correction = spec
        expected = {"archive_day": key, "source": source_url(key), "displayed_release_day": display,
                    "footer_update_day": updated, "additional_correction_day": correction,
                    "labels": labels(start), "modern_base": _base(key)}
        _need(type(week) is dict and set(week) == set(expected) | {"legacy_levels", "modern_levels"},
              "unexpected archive week keys")
        _need(all(week[k] == v for k, v in expected.items()), "fixed archive metadata mismatch")
        kind = _kind(key)
        legacy = _vector(week["legacy_levels"], present=kind != "modern_only")
        modern = _vector(week["modern_levels"], present=kind != "legacy_only")
        _need(all(d < key for d in expected["labels"]), "nonprior observation label")
        floor = max(display, updated, correction or display)
        documents.append({**expected, "kind": kind, "documentary_day_floor_not_receipt": floor,
                          "archive_key_differs_from_displayed_date": key != display,
                          "documentary_later_update": updated > key or correction is not None,
                          "original_publication_utc": None, "actual_capture_utc": None,
                          "original_revision_utc": None})
        for day, old, new in zip(expected["labels"], legacy, modern, strict=True):
            rows.append({"date": day, "archive_day": key, "legacy": old, "modern": new,
                         "modern_base": _base(key), "kind": kind, "document_day_floor": floor,
                         "modern_backcast_before_switch": new is not None and day < SWITCH})
    dates = [r["date"] for r in rows]
    _need(dates == sorted(set(dates)), "ordered unique archive date labels required")
    return rows, documents


def _prior_weekday(day):
    x = date.fromisoformat(day) - timedelta(days=1)
    while x.weekday() >= 5:
        x -= timedelta(days=1)
    return x.isoformat()


def _change(a, b):
    return (b / a - 1) * 10000 if a is not None and b is not None else None


def _normalized(row):
    v = row["modern"]
    return None if v is None else v * (REBASING if row["modern_base"] == "first_day_2006" else 1)


def _string(value):
    return None if value is None else str(value)


def audit(blob, expected_sha, *, generated=False):
    rows, documents = parse(blob, expected_sha, generated=generated)
    pairs = []
    for a, b in zip(rows[:-1], rows[1:], strict=True):
        consecutive = _prior_weekday(b["date"]) == a["date"]
        legacy = modern = raw_default = methodology = None
        basis_changed = a["modern_base"] != b["modern_base"] and a["modern"] is not None and b["modern"] is not None
        switch = a["kind"] == "legacy_only" and b["kind"] != "legacy_only"
        old_end = a["kind"] == "parallel" and b["kind"] == "modern_only"
        status = "gap_between_sampled_weeks"
        if consecutive:
            legacy = _change(a["legacy"], b["legacy"])
            modern = _change(_normalized(a), _normalized(b))
            if legacy is not None and modern is not None:
                methodology = modern - legacy
            # An invalid raw ratio is kept privately for two documented break
            # witnesses only; it is never admitted as a reference movement.
            if switch:
                raw_default = _change(a["legacy"], b["modern"])
                status = "identity_change_raw_splice_rejected"
            elif basis_changed:
                raw_default = _change(a["modern"], b["modern"])
                status = "declared_rebase_bridge_not_verified_original"
            elif old_end:
                status = "legacy_row_absent_in_final_sampled_archive"
            elif legacy is None and modern is None:
                status = "missing_native_values"
            elif methodology is None:
                status = "single_method_support"
            else:
                status = "parallel_method_support"
        pairs.append({
            "from": a["date"], "to": b["date"], "consecutive_weekday_labels": consecutive,
            "status": status, "legacy_change_bp": _string(legacy),
            "modern_compatible_base_change_bp": _string(modern),
            "modern_minus_legacy_change_bp": _string(methodology),
            "inadmissible_raw_splice_or_base_change_bp": _string(raw_default),
            "historical_decision_use_admitted": False,
            "economic_return_admitted": False,
        })
    counts = {
        "archive_documents": len(documents), "native_labels": len(rows),
        "legacy_numeric": sum(r["legacy"] is not None for r in rows),
        "modern_numeric": sum(r["modern"] is not None for r in rows),
        "parallel_numeric_labels": sum(r["legacy"] is not None and r["modern"] is not None for r in rows),
        "modern_pre_switch_backcast_labels": sum(r["modern_backcast_before_switch"] for r in rows),
        "consecutive_label_pairs": sum(x["consecutive_weekday_labels"] for x in pairs),
        "legacy_supported_pairs": sum(x["legacy_change_bp"] is not None for x in pairs),
        "modern_supported_pairs": sum(x["modern_compatible_base_change_bp"] is not None for x in pairs),
        "matched_method_pairs": sum(x["modern_minus_legacy_change_bp"] is not None for x in pairs),
        "late_update_documents": sum(d["documentary_later_update"] for d in documents),
        "archive_display_mismatch": sum(d["archive_key_differs_from_displayed_date"] for d in documents),
        "historical_availability_admitted": 0,
    }
    states = {status: sum(x["status"] == status for x in pairs) for status in sorted({x["status"] for x in pairs})}
    events = [{"event_day": start, "documented_followup_day": end, "channel_scope": channel,
               "event_kind": kind, "followup_evidence": evidence,
               "calendar_day_difference_not_downtime": (date.fromisoformat(end)-date.fromisoformat(start)).days,
               "source": ANNOUNCEMENTS, "actual_start_utc": None, "actual_recovery_utc": None,
               "historical_receipt_verified": False}
              for start, end, channel, kind, evidence in EVENTS]
    body = {
        "schema": "quantai-h10-broad-methodology-vintage-review-v1",
        "input_kind": "generated_only" if generated else "caller_attested_private_archive_transcription",
        "source_transcription_sha256": expected_sha,
        "source": "Board of Governors of the Federal Reserve System, H.10",
        "source_terms": DISCLAIMER, "technical_qa": TECHNICAL, "announcements": ANNOUNCEMENTS,
        "methodology_note": METHODOLOGY, "methodology_effective_day": SWITCH,
        "new_base_effective_release_day": REBASE, "declared_new_over_old_base_factor": str(REBASING),
        "new_weights_effective_day": WEIGHT_UPDATE, "legacy_update_end_day": OLD_END,
        "scope": "documentary retrospective index-level change diagnostics; no as-issued or executable return",
        "rights_certified": False, "original_receipt_verified": False,
        "actual_constituents_or_weights_reconstructed": False,
        "exact_rebase_on_same_observation_verified": False,
        "methodology_causal_attribution_established": False,
        "counts": counts, "pair_states": states, "documents": documents, "pairs": pairs,
        "documentary_source_events": events, "verified_service_uptime": False,
    }
    return {**body, "body_sha256": hashlib.sha256(native.canonical_json(body)).hexdigest()}


def redacted(report, receipt):
    return {"schema": report["schema"], "input_kind": report["input_kind"],
            "counts": report["counts"], "pair_states": report["pair_states"],
            "documentary_source_event_count": len(report["documentary_source_events"]),
            "verified_service_uptime": False,
            "body_sha256": report["body_sha256"], "receipt_sha256": hashlib.sha256(receipt).hexdigest(),
            "original_receipt_verified": False, "rights_certified": False,
            "methodology_causal_attribution_established": False}
