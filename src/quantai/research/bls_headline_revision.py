"""Compare archived headline CPI releases to a later pinned revised BLS capture."""
from __future__ import annotations

import re
from datetime import UTC, date, datetime
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

from quantai.data.bls_macro_source import CAPTURE, RECEIPT_SHA, load_bls, shift
from quantai.quote_stream.model import exact_fields, rational

SCHEMA = "quantai.bls-archived-headline-cpi-u-sa-2024-v1"
ARCHIVE = "https://www.bls.gov/news.release/archives/cpi_"
RIGHTS = "https://www.bls.gov/opub/copyright-information.htm"
NY = ZoneInfo("America/New_York")


def review_headline_releases(data, bls_source_dir: Path):
    exact_fields(data, {"schema", "source", "transcription_review_date", "rights_source", "series", "rows"})
    if (data["schema"] != SCHEMA or data["source"] != "U.S. Bureau of Labor Statistics"
            or data["rights_source"] != RIGHTS or data["transcription_review_date"] != "2026-12-27"):
        raise ValueError("explicit source and public-domain release transcription version required")
    if data["series"] != "CPI-U, all items, U.S. city average, seasonally adjusted one-month change; reported to 0.1 percentage point":
        raise ValueError("wrong headline CPI series")
    rows = data["rows"]
    if type(rows) is not list or len(rows) != 12:
        raise ValueError("fixed twelve release cohort required")
    captured, _ = load_bls(bls_source_dir)
    values = captured["CUSR0000SA0"]
    output = []
    archived = []
    previous_release = None
    for month, row in enumerate(rows, 1):
        exact_fields(row, {"month", "embargo_et", "release_id", "headline_mom_bp", "source", "reissue_note"})
        ref_month = date(2024, month, 1)
        if row["month"] != ref_month.isoformat()[:7]:
            raise ValueError("fixed native month labels must be complete and ordered")
        when = datetime.fromisoformat(row["embargo_et"])
        local = when.astimezone(NY)
        if (when.tzinfo is None or local.isoformat() != row["embargo_et"]
                or local.date().replace(day=1) != shift(ref_month, 1)
                or (local.hour, local.minute, local.second, local.microsecond) != (8, 30, 0, 0)):
            raise ValueError("documented New York embargo clock mismatch")
        event = when.astimezone(UTC)
        if previous_release is not None and previous_release >= event:
            raise ValueError("release chronology not increasing")
        previous_release = event
        if row["source"] != ARCHIVE + local.strftime("%m%d%Y") + ".pdf#page=1":
            raise ValueError("source and embargo date disagreement")
        if type(row["release_id"]) is not str or not re.fullmatch(r"USDL-2[45]-[0-9]{4}", row["release_id"]):
            raise ValueError("invalid release document id")
        if row["reissue_note"] not in {"not_noted", "same_day_reissued_cpi_w_not_headline",
                                       "same_day_reissued_inpatient_hospital_not_headline"}:
            raise ValueError("explicit archived reissue note required")
        headline = row["headline_mom_bp"]
        if type(headline) is not int or headline % 10 or not -1000 <= headline <= 1000:
            raise ValueError("headline rounded tenth percentage-point basis required")
        before, after = values[shift(ref_month, -1)].value, values[ref_month].value
        if before is None or after is None or before <= 0 or after <= 0:
            raise ValueError("exact same adjacent current capture CPI levels required")
        revised = Fraction(10000 * (after - before), before)
        difference = revised - headline
        # Half a displayed tenth of a percentage point = 5 bp.
        beyond_rounding = abs(difference) > 5
        persistence = archived[-1] if archived else None
        trailing = Fraction(sum(archived[-3:]), 3) if len(archived) >= 3 else None
        record = {**row, "documented_embargo_utc": event.isoformat(), "later_capture_mom_bp": rational(revised),
                  "later_minus_archived_bp": rational(difference),
                  "outside_archived_display_rounding_interval": beyond_rounding,
                  "previous_archive_headline_baseline_bp": persistence,
                  "previous_archive_baseline_error_bp": headline - persistence if persistence is not None else None,
                  "trailing_three_archive_baseline_bp": rational(trailing) if trailing is not None else None,
                  "trailing_three_archive_baseline_error_bp": rational(headline - trailing) if trailing is not None else None}
        output.append(record)
        archived.append(headline)
    # Only compare forecast-like baselines on identical support where both exist.
    common = output[3:]
    errors_a = [Fraction(row["previous_archive_baseline_error_bp"]) for row in common]
    errors_b = [Fraction(int(row["trailing_three_archive_baseline_error_bp"]["numerator"]),
                         int(row["trailing_three_archive_baseline_error_bp"]["denominator"])) for row in common]
    def mean(a):
        return sum(a, Fraction(0)) / len(a)
    return {"schema": "quantai.bls-archived-headline-cpi-revision-review-v1",
            "provider": data["source"], "rights_source": RIGHTS,
            "later_source_receipt_sha256": RECEIPT_SHA, "later_capture_at": CAPTURE.isoformat(),
            "fixed_release_count": len(output),
            "same_day_reissued_documents": sum(r["reissue_note"] != "not_noted" for r in output),
            "outside_display_rounding_count": sum(r["outside_archived_display_rounding_interval"] for r in output),
            "matched_prior_archive_baselines": {"count": len(common),
                "persistence_mae_bp": rational(mean([abs(x) for x in errors_a])),
                "trailing_three_mae_bp": rational(mean([abs(x) for x in errors_b]))},
            "rows": output, "archive_content_retrieval_authenticated_at_original_release": False,
            "historical_strategy_first_availability_established": False,
            "market_consensus_available": False, "market_return_or_predictive_claim": False,
            "limitations": ["Manual factual transcription from official public archive page 1, not original file bytes.",
                 "Document embargo timestamps are not observed historical publication/receipt timestamps.",
                 "Two archived documents were reissued the same day, with noted corrections outside the headline CPI-U.",
                 "Difference beyond reported rounding interval can reflect seasonal revisions, not demonstrated error.",
                 "Prior-archive persistence/three-release mean are retrospective hypothetical benchmarks, not consensus or prospective skill.",
                 "Twelve US release months are a narrow macro context, not global market data or trading signals."]}
