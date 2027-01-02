"""Known generated earlier-era exact ridge, clock and support controls."""
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction as F

import numpy as np
import pytest

from quantai.data.treasury_macro import Archive
from quantai.research.reference_era_stability import (
    FEATURE_SCALE_BP,
    PENALTY,
    SCALE,
    Sample,
    assess,
    fit,
    prepare,
)


def source():
    start, end = date(2022, 1, 1), date(2024, 12, 31)
    rates, dollar = {}, {}
    for i in range((end-start).days+1):
        day = start+timedelta(days=i)
        if day.weekday() < 5:
            rates[day] = {"2 Yr": Decimal(300+i%19)/100, "10 Yr": Decimal(400+i%13)/100}
            dollar[day] = 1_000_000 + (i%11)*1000 + i*10
    archive = Archive("nominal", ("2 Yr", "10 Yr"), rates, datetime(2026, 12, 26, tzinfo=UTC))
    eras = tuple((str(y), date(y,1,1), date(y,12,31)) for y in (2022,2023,2024))
    return archive, dollar, eras


def test_prepare_four_day_labels_no_weekend_no_missing_bridge():
    archive, panel, eras = source()
    before = prepare(archive,panel,eras)[0]
    date_missing = before[3][10].issue_label-timedelta(days=1)
    panel[date_missing] = None
    after = prepare(archive,panel,eras)[0]
    assert before[4] == after[4]
    assert after[5] > before[5]
    assert len(after[3])+after[5] == after[4]
    for row in after[3]:
        labels = [row.issue_label+timedelta(days=k) for k in (-2,-1,0,1)]
        assert all(x.weekday()<5 for x in labels) and date_missing not in labels
        assert row.target_end == row.issue_label+timedelta(days=1)


def test_prior_fit_matches_numpy_normal_equations_and_strict_issue():
    base = date(2020, 1, 1)
    rows = tuple(Sample(base+timedelta(days=i*2), base+timedelta(days=i*2+1),
                        (i*SCALE, (i%3)*SCALE, (i%7)*SCALE),
                        (i%5)*2*SCALE) for i in range(60))
    model = fit(rows)
    x = np.asarray([r.feature_ticks for r in rows])/SCALE/np.array(FEATURE_SCALE_BP)
    y = np.asarray([r.target_ticks for r in rows])/SCALE
    centered = x-x.mean(axis=0)
    slopes = np.linalg.solve(centered.T@centered+PENALTY*np.eye(3), centered.T@(y-y.mean()))
    assert np.allclose([float(v) for v in model.slopes], slopes, rtol=0, atol=1e-12)
    assert float(model.mean) == pytest.approx(y.mean())
    future = model.last_target+timedelta(days=2)
    raw = rows[0].feature_ticks
    assert float(model.predict(future, raw)) == pytest.approx(float(y.mean()+(x[0]-x.mean(axis=0))@slopes))
    with pytest.raises(ValueError,match="strictly before"):
        model.predict(model.last_target, raw)


def test_held_era_comparisons_complete_matching_and_no_future_fit():
    archive,panel,eras = source()
    full = assess(archive,panel,eras)
    assert full[0]["metrics"] is None and full[0]["expanding_prior_complete"] == 0
    assert all(row["fit_status"] == "retrospective_complete_held_era" for row in full[1:])
    assert full[1]["expanding_prior_complete"] == full[1]["previous_era_complete"] == full[0]["complete_issues"]
    assert full[2]["expanding_prior_complete"] == full[0]["complete_issues"]+full[1]["complete_issues"]
    assert full[2]["previous_era_complete"] == full[1]["complete_issues"]
    for row in full[1:]:
        assert set(row["metrics"]) == {"zero_reference_change", "expanding_prior_mean", "previous_era_mean",
                                       "expanding_prior_ridge", "previous_era_ridge"}
        m = row["metrics"]
        assert F(row["expanding_ridge_minus_zero_mse_bp2"]) == F(m["expanding_prior_ridge"]["mean_squared_error_bp2"])-F(m["zero_reference_change"]["mean_squared_error_bp2"])
    # Changing later labels cannot change earlier held-era measurements.
    for day in panel:
        if day.year == 2024 and panel[day] is not None:
            panel[day] += day.day*1000
    assert assess(archive,panel,eras)[:2] == full[:2]


def test_disordered_era_rejected():
    archive,panel,eras = source()
    with pytest.raises(ValueError):
        prepare(archive,panel,eras[::-1])


def test_redacted_output_never_contains_metrics():
    import json
    import runpy
    from pathlib import Path

    archive,panel,eras = source()
    report = {"design_sha256": "a"*64, "receipt_sha256": "b"*64,
              "era_results": assess(archive,panel,eras)}
    script = Path(__file__).resolve().parents[1]/"scripts/audit_reference_era_stability.py"
    summary = runpy.run_path(str(script))["redacted"](report, json.dumps(report).encode())
    assert len(summary["eras"]) == 3
    assert all("metrics" not in r and "ridge_minus_zero" not in str(r) for r in summary["eras"])
    assert not summary["as_issued_verified"]
