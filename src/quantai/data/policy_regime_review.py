"""Q053: bounded official instrument witnesses and a strict local BIS gate.

Official facts are documentary snapshots, not an as-issued data feed. Never
extend the reviewed labels by carrying a rate forward or backfilling a regime.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from quantai.data.bis_policy_rate import CAPTURE, ZIP_SHA256, Pilot, Series, load_pilot

FED = "https://www.federalreserve.gov/newsevents/pressreleases/"
ECB = "https://www.ecb.europa.eu/press/pr/date/2024/html/"
ECB_TABLE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html"
ECB_FRAMEWORK = ECB + "ecb.pr240313~807e240020.en.html"


@dataclass(frozen=True)
class Setting:
    authority: str
    announcement: date
    effective: date
    regime: str
    source: str
    # All are exact 0.01 bp ticks, equivalent to BIS 4dp annual percentage.
    rates: tuple[tuple[str, int], ...]

    def level(self, instrument: str) -> int:
        return dict(self.rates)[instrument]


def _d(s: str) -> date:
    return date.fromisoformat(s)


# Hand reconciled factual values from the primary documents cited below.
# A target midpoint is explicitly derived, never a realized overnight rate.
SETTINGS = {
    "us_mar20": Setting("US", _d("2020-03-15"), _d("2020-03-16"), "ample_iorr_ioer",
                        FED + "monetary20200315a1.htm",
                        (("target_lower", 0), ("target_upper", 2500), ("target_midpoint", 1250),
                         ("iorr", 1000), ("ioer", 1000), ("on_rrp", 0))),
    "us_jun21": Setting("US", _d("2021-06-16"), _d("2021-06-17"), "ample_iorr_ioer",
                        FED + "monetary20210616a1.htm",
                        (("target_lower", 0), ("target_upper", 2500), ("target_midpoint", 1250),
                         ("iorr", 1500), ("ioer", 1500), ("on_rrp", 500))),
    "us_jul21": Setting("US", _d("2021-07-28"), _d("2021-07-29"), "ample_iorb",
                        FED + "monetary20210728a1.htm",
                        (("target_lower", 0), ("target_upper", 2500), ("target_midpoint", 1250),
                         ("iorb", 1500), ("on_rrp", 500))),
    "xm_jun24": Setting("XM", _d("2024-06-06"), _d("2024-06-12"), "mro_dfr_gap_50bp",
                        ECB + "ecb.mp240606~2148ecdb3c.en.html",
                        (("dfr", 37500), ("mro", 42500), ("mlf", 45000))),
    "xm_sep24": Setting("XM", _d("2024-09-12"), _d("2024-09-18"), "mro_dfr_gap_15bp",
                        ECB + "ecb.mp240912~67cb23badb.en.html",
                        (("dfr", 35000), ("mro", 36500), ("mlf", 39000))),
    "xm_oct24": Setting("XM", _d("2024-10-17"), _d("2024-10-23"), "mro_dfr_gap_15bp",
                        ECB + "ecb.mp241017~aa366eaf20.en.html",
                        (("dfr", 32500), ("mro", 34000), ("mlf", 36500))),
}


def compare_settings(
    earlier: str, later: str, earlier_instrument: str, later_instrument: str
) -> dict:
    """Admit only known same-authority, same-instrument, same-framework snapshots."""
    a, b = SETTINGS.get(earlier), SETTINGS.get(later)
    reason = None
    if a is None or b is None:
        reason = "unreviewed_setting"
    elif a.effective >= b.effective:
        reason = "nonascending_effective_dates"
    elif a.authority != b.authority:
        reason = "different_authorities_no_equivalence"
    elif earlier_instrument != later_instrument:
        reason = "different_instruments"
    elif earlier_instrument not in dict(a.rates) or later_instrument not in dict(b.rates):
        reason = "unreviewed_instrument"
    elif a.regime != b.regime:
        reason = "different_operational_framework"
    if reason:
        return {"status": "withheld", "reason": reason, "change_ticks": None}
    return {"status": "comparable_quoted_level_change", "reason": None,
            "change_ticks": b.level(later_instrument) - a.level(earlier_instrument)}


# Reviewed label -> (official setting, provider's indicated instrument).
# Monthly labels are source-period labels, not dates of observed transactions.
# The September switch must not be interpreted as an MRO or DFR decision alone.
WITNESSES = {
    ("D", "US", _d("2020-03-16")): ("us_mar20", "target_midpoint"),
    ("D", "US", _d("2021-06-17")): ("us_jun21", "target_midpoint"),
    ("D", "US", _d("2021-07-29")): ("us_jul21", "target_midpoint"),
    ("D", "XM", _d("2024-06-12")): ("xm_jun24", "mro"),
    ("D", "XM", _d("2024-09-17")): ("xm_jun24", "mro"),
    ("D", "XM", _d("2024-09-18")): ("xm_sep24", "dfr"),
    ("D", "XM", _d("2024-10-23")): ("xm_oct24", "dfr"),
    ("M", "XM", _d("2024-08-01")): ("xm_jun24", "mro"),
    ("M", "XM", _d("2024-09-01")): ("xm_sep24", "dfr"),
    ("M", "XM", _d("2024-10-01")): ("xm_oct24", "dfr"),
}


def _witness(s: Series, label: date) -> dict:
    key = (s.freq, s.code, label)
    rule = WITNESSES.get(key)
    base = {"frequency": s.freq, "area": s.code, "period_label": label.isoformat(),
            "metadata_sha256": s.metadata_hash, "official_setting": None, "instrument": None}
    if rule is None:
        return {**base, "status": "unreviewed_period"}
    setting, instrument = rule
    base.update(official_setting=setting, instrument=instrument)
    required = {"US": "mid-point", "XM": "18 Sep 2024"}[s.code]
    if required not in s.compilation:
        return {**base, "status": "metadata_definition_unverified"}
    if label not in s.observations:
        return {**base, "status": "explicit_nan" if label in s.explicit_nan else "missing"}
    if s.observations[label] != SETTINGS[setting].level(instrument):
        return {**base, "status": "official_value_mismatch"}
    return {**base, "status": "documentary_value_match"}


def compare_bis_labels(a: Series, t0: date, b: Series, t1: date) -> dict:
    """Diagnostic only. Never return source values or infer original availability."""
    left, right = _witness(a, t0), _witness(b, t1)
    base = {"earlier": left, "later": right, "change_ticks": None}
    if a.freq != b.freq:
        return {**base, "status": "withheld", "reason": "mixed_frequency"}
    if a.code != b.code:
        return {**base, "status": "withheld", "reason": "different_authorities_no_equivalence"}
    if a.metadata_hash != b.metadata_hash:
        return {**base, "status": "withheld", "reason": "metadata_identity_changed"}
    if t0 >= t1:
        return {**base, "status": "withheld", "reason": "nonascending_period_labels"}
    if left["status"] != "documentary_value_match" or right["status"] != "documentary_value_match":
        return {**base, "status": "withheld", "reason": "unmatched_or_unreviewed_witness"}
    # Same documented setting on two dates is a comparison of quoted levels;
    # no new committee decision is inferred.
    if (left["official_setting"] == right["official_setting"]
            and left["instrument"] == right["instrument"]):
        return {**base, "status": "comparable_quoted_level_change", "reason": None, "change_ticks": 0}
    return {**base, **compare_settings(left["official_setting"], right["official_setting"],
                                       left["instrument"], right["instrument"])}


def _canonical(body: dict) -> dict:
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return {**body, "body_sha256": hashlib.sha256(raw.encode()).hexdigest()}


def official_review() -> dict:
    a, b = SETTINGS["xm_jun24"], SETTINGS["xm_sep24"]
    dfr = b.level("dfr") - a.level("dfr")
    mro = b.level("mro") - a.level("mro")
    gap = (b.level("mro") - b.level("dfr")) - (a.level("mro") - a.level("dfr"))
    # Official cross-instrument arithmetic reconciles the published BIS
    # splice warning; it is not itself a valid policy-change comparator.
    splice = b.level("dfr") - a.level("mro")
    pairs = (
        ("us_mar20", "us_jun21", "target_midpoint", "target_midpoint"),
        ("us_mar20", "us_jun21", "ioer", "ioer"),
        ("us_jun21", "us_jul21", "ioer", "iorb"),
        ("us_jun21", "us_jul21", "target_midpoint", "target_midpoint"),
        ("xm_jun24", "xm_sep24", "mro", "dfr"),
        ("xm_jun24", "xm_sep24", "dfr", "dfr"),
        ("xm_sep24", "xm_oct24", "dfr", "dfr"),
        ("us_jul21", "xm_sep24", "target_midpoint", "dfr"),
    )
    return _canonical({
        "schema": 1, "units": "0.01 basis point ticks of annual quoted rate",
        "settings": {k: {"authority": v.authority, "announcement_date": v.announcement.isoformat(),
                         "effective_date": v.effective.isoformat(), "framework": v.regime,
                         "source": v.source, "rates_ticks": dict(v.rates)}
                     for k, v in SETTINGS.items()},
        "ecb_independent_table": ECB_TABLE, "ecb_framework_source": ECB_FRAMEWORK,
        "comparisons": [{"earlier": a, "later": b, "earlier_instrument": i, "later_instrument": j,
                         **compare_settings(a, b, i, j)} for a, b, i, j in pairs],
        "ecb_switch_arithmetic_only": {"dfr_change_ticks": dfr, "mro_change_ticks": mro,
                                       "corridor_gap_change_ticks": gap, "mro_to_dfr_splice_ticks": splice,
                                       "pre_switch_gap_ticks": a.level("mro") - a.level("dfr")},
        "limits": {"documentary_dates_not_receipt_times": True, "no_realized_rate": True,
                   "no_policy_stance_equivalence": True, "actual_native_bis_checked": False},
    })


def _bis_review(p: Pilot) -> dict:
    observations = [_witness(p.series[f, c], d) for f, c, d in WITNESSES]
    pairs = (
        ("D", "US", "2020-03-16", "2021-06-17"),
        ("D", "US", "2021-06-17", "2021-07-29"),
        ("D", "XM", "2024-06-12", "2024-09-17"),
        ("D", "XM", "2024-09-17", "2024-09-18"),
        ("D", "XM", "2024-09-18", "2024-10-23"),
        ("M", "XM", "2024-08-01", "2024-09-01"),
        ("M", "XM", "2024-09-01", "2024-10-01"),
    )
    results = [compare_bis_labels(p.series[f, c], _d(a), p.series[f, c], _d(b)) for f, c, a, b in pairs]
    return _canonical({"schema": 1, "source_attribution": "BIS WS_CBPOL 1.0, Central bank policy rates",
                       "source_pin": ZIP_SHA256, "captured_utc": CAPTURE.isoformat(),
                       "observations": observations, "comparisons": results,
                       "matched": sum(x["status"] == "documentary_value_match" for x in observations),
                       "admitted": sum(x["status"] == "comparable_quoted_level_change" for x in results),
                       "limits": {"raw_rows_exported": False, "source_clock_unknown": True,
                                  "not_exhaustive": True, "no_policy_stance_equivalence": True}})


def bis_review(source_dir: Path) -> dict:
    """Only the existing exact native capture, on the owner's local device."""
    return _bis_review(load_pilot(source_dir))
