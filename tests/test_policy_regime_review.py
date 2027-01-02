from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from quantai.data.bis_policy_rate import Pilot, Series
from quantai.data.policy_regime_review import (
    SETTINGS,
    WITNESSES,
    _bis_review,
    _witness,
    compare_bis_labels,
    compare_settings,
    official_review,
)

ROOT = Path(__file__).resolve().parents[1]


def d(s: str) -> date:
    return date.fromisoformat(s)


# Independent transcription from official notes, in annual percentage points;
# the exact expected arithmetic does not depend on production tick constants.
OFFICIAL = {
    "us_mar20": ("0", ".25", ".125", ".10", ".10", "0"),
    "us_jun21": ("0", ".25", ".125", ".15", ".15", ".05"),
    "us_jul21": ("0", ".25", ".125", ".15", ".05"),
    "xm_jun24": ("3.75", "4.25", "4.50"),
    "xm_sep24": ("3.50", "3.65", "3.90"),
    "xm_oct24": ("3.25", "3.40", "3.65"),
}


def fixture() -> Pilot:
    # Generated only, not a recreation or inference about the native capture.
    series = {}
    for freq, code in {(f, c) for f, c, _ in WITNESSES}:
        rate = {}
        for (f, c, label), (setting, instrument) in WITNESSES.items():
            if (f, c) == (freq, code):
                rate[label] = SETTINGS[setting].level(instrument)
        compilation = "fixture mid-point" if code == "US" else "fixture 18 Sep 2024"
        series[freq, code] = Series(freq, code, code, rate, frozenset(), "a" * 64, compilation, "")
    return Pilot((), (), series)


def test_actual_document_values_and_target_midpoint_oracle():
    for key, expected in OFFICIAL.items():
        s = SETTINGS[key]
        assert s.announcement < s.effective
        assert tuple(v for _, v in s.rates) == tuple(int(Decimal(x) * 10000) for x in expected)
        if s.authority == "US":
            assert 2 * s.level("target_midpoint") == s.level("target_lower") + s.level("target_upper")
        else:
            assert s.level("dfr") < s.level("mro") < s.level("mlf")
            assert s.level("mlf") - s.level("mro") == 2500


@pytest.mark.parametrize("a,b,i,j,reason,change", [
    ("us_mar20", "us_jun21", "target_midpoint", "target_midpoint", None, 0),
    ("us_mar20", "us_jun21", "ioer", "ioer", None, 500),
    ("us_jun21", "us_jul21", "ioer", "iorb", "different_instruments", None),
    ("us_jun21", "us_jul21", "target_midpoint", "target_midpoint", "different_operational_framework", None),
    ("xm_jun24", "xm_sep24", "mro", "dfr", "different_instruments", None),
    ("xm_jun24", "xm_sep24", "dfr", "dfr", "different_operational_framework", None),
    ("xm_sep24", "xm_oct24", "dfr", "dfr", None, -2500),
    ("us_jul21", "xm_sep24", "target_midpoint", "dfr", "different_authorities_no_equivalence", None),
    ("xm_sep24", "xm_oct24", "effr", "effr", "unreviewed_instrument", None),
    ("xm_oct24", "xm_sep24", "dfr", "dfr", "nonascending_effective_dates", None),
    ("xm_oct24", "unreviewed", "dfr", "dfr", "unreviewed_setting", None),
])
def test_gate(a, b, i, j, reason, change):
    r = compare_settings(a, b, i, j)
    assert r["reason"] == reason and r["change_ticks"] == change
    assert (r["status"] == "withheld") == (reason is not None)


def test_ecb_arithmetic_independent_decimal_oracle():
    a, b = map(lambda x: tuple(map(Decimal, OFFICIAL[x])), ("xm_jun24", "xm_sep24"))
    r = official_review()["ecb_switch_arithmetic_only"]
    unit = Decimal(10000)
    assert r["dfr_change_ticks"] == (b[0] - a[0]) * unit
    assert r["mro_change_ticks"] == (b[1] - a[1]) * unit
    assert r["corridor_gap_change_ticks"] == ((b[1] - b[0]) - (a[1] - a[0])) * unit
    assert r["mro_to_dfr_splice_ticks"] == (b[0] - a[1]) * unit
    assert r["mro_to_dfr_splice_ticks"] == r["dfr_change_ticks"] - r["pre_switch_gap_ticks"]
    assert r["mro_change_ticks"] == r["dfr_change_ticks"] + r["corridor_gap_change_ticks"]


def test_generated_bis_witnesses_and_admissions():
    p = fixture()
    r = _bis_review(p)
    assert r["matched"] == 10 and r["admitted"] == 4
    assert all(o["metadata_sha256"] == "a" * 64 for o in r["observations"])
    assert all(o["status"] == "documentary_value_match" for o in r["observations"])
    assert [c["change_ticks"] for c in r["comparisons"]] == [0, None, 0, None, -2500, None, -2500]
    assert r["limits"]["source_clock_unknown"]


def test_bis_missing_metadata_mismatch_and_unreviewed():
    s = fixture().series["D", "XM"]
    label = d("2024-09-18")
    assert _witness(replace(s, compilation="other"), label)["status"] == "metadata_definition_unverified"
    assert _witness(replace(s, observations={label: 36500}), label)["status"] == "official_value_mismatch"
    assert _witness(replace(s, observations={}), label)["status"] == "missing"
    assert _witness(replace(s, observations={}, explicit_nan=frozenset({label})), label)["status"] == "explicit_nan"
    assert _witness(s, d("2024-09-19"))["status"] == "unreviewed_period"
    bad = replace(s, observations={label: 36500})
    assert compare_bis_labels(s, d("2024-09-17"), bad, label)["change_ticks"] is None


def test_bis_mixed_frequency_authority_and_order():
    p = fixture()
    x, m, u = (p.series[k] for k in (("D", "XM"), ("M", "XM"), ("D", "US")))
    a, b = d("2024-09-17"), d("2024-09-18")
    assert compare_bis_labels(x, a, m, d("2024-10-01"))["reason"] == "mixed_frequency"
    assert compare_bis_labels(u, d("2021-07-29"), x, b)["reason"] == "different_authorities_no_equivalence"
    assert compare_bis_labels(x, b, x, a)["reason"] == "nonascending_period_labels"
    assert compare_bis_labels(x, a, replace(x, metadata_hash="b" * 64), b)["reason"] == "metadata_identity_changed"


def test_official_cli_repeat_pin_and_missing_native_fail_closed(tmp_path):
    cmd = [sys.executable, "-I", "-B", str(ROOT / "scripts/audit_policy_regime_review.py")]
    first = subprocess.check_output(cmd, cwd=tmp_path)
    second = subprocess.check_output(cmd, cwd=tmp_path)
    assert first == second
    body = json.loads(first)
    pin = body.pop("body_sha256")
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    assert hashlib.sha256(raw.encode()).hexdigest() == pin
    assert body == {k: v for k, v in official_review().items() if k != "body_sha256"}
    assert not body["limits"]["actual_native_bis_checked"]
    failure = subprocess.run([*cmd, "--source-dir", str(tmp_path)], cwd=tmp_path, capture_output=True)
    assert failure.returncode == 2 and json.loads(failure.stdout)["status"] == "blocked"
