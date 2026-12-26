"""Synthetic-only controls for the separate frozen retrospective commodity study."""
from __future__ import annotations

import math
import random
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from quantai.data.worldbank_commodity import Pilot, load_pilot
from quantai.research.commodity_forecast import (
    BLOCK_LENGTH,
    BOOTSTRAP_DRAWS,
    BOOTSTRAP_SEED,
    DESIGN,
    FeatureRow,
    Sample,
    _block_sensitivity,
    _chronology,
    _digest,
    _months,
    _study_mode,
    build_feature,
    fit_ridge,
    prepare_cohorts,
    sample,
)


def generated() -> Pilot:
    months = _months(date(1984, 1, 1), date(2025, 12, 1))
    rows = {}
    for i, month in enumerate(months):
        rows[month] = {
            "brent": Decimal(20 + i % 17 + i // 9),
            "wti": Decimal(21 + (i*3) % 29 + i // 8),
            "gas_us": Decimal(3 + (i*5) % 11),
            "copper": Decimal(200 + (i*13) % 43 + i // 2),
        }
    return Pilot(rows, {}, 0)


def test_frozen_design_digest():
    assert _digest(DESIGN) == "ef21ebb2119ef775c7a89dc27b31f8fd567316b8a9140fd1a744d7d2bdfc7095"


def test_explicit_feature_month_and_mathematical_target():
    pilot = generated()
    month = date(2016, 6, 1)
    row = sample(pilot, month, 0)
    assert row.feature.issue == datetime(2016, 6, 10, tzinfo=UTC)
    assert row.feature.source_month == date(2016, 5, 1)
    assert row.target_month == date(2016, 7, 1)
    assert row.label == pytest.approx(math.log(float(pilot.rows[date(2016, 7, 1)]["brent"]
                                                     /pilot.rows[date(2016, 6, 1)]["brent"])))
    p, p1, p3 = (pilot.rows[d] for d in (date(2016, 5, 1), date(2016, 4, 1), date(2016, 2, 1)))
    assert row.feature.values[0] == pytest.approx(math.log(float(p["brent"]/p1["brent"])))
    assert row.feature.values[1] == pytest.approx(math.log(float(p["brent"]/p3["brent"])))
    assert row.feature.values[-1] == pytest.approx(math.log(float(p["brent"]/p["wti"])))
    assert row.label_available_proxy > row.feature.issue


def test_sensitivity_lag_clocks_and_capture_block():
    pilot = generated()
    # In May 2016, the second calendar weekday is May 3; proxy +7 is May 11.
    month = date(2016, 5, 1)
    assert build_feature(pilot, month, 0).source_month == date(2016, 4, 1)
    assert build_feature(pilot, month, 3).source_month == date(2016, 4, 1)
    assert build_feature(pilot, month, 7).source_month == date(2016, 3, 1)
    assert build_feature(pilot, month, None) is None
    with pytest.raises(ValueError, match="lag"):
        build_feature(pilot, month, 5)


def test_future_label_mutation_cannot_change_feature_and_prefix_invariance():
    pilot = generated()
    issue = date(2018, 4, 1)
    original = sample(pilot, issue, 3)
    later = Pilot({day:row.copy() for day,row in pilot.rows.items()}, {}, 0)
    later.rows[date(2018, 5, 1)]["brent"] *= 7
    changed = sample(later, issue, 3)
    assert changed.feature == original.feature
    assert changed.label != original.label
    prefix = Pilot({day:row for day,row in pilot.rows.items() if day <= original.feature.source_month}, {}, 0)
    assert build_feature(prefix, issue, 3) == original.feature


def test_common_support_and_three_gap_clocks():
    cohorts = prepare_cohorts(generated())
    for delay in (0, 3, 7):
        mode = cohorts[delay]
        assert [len(mode[key]) for key in ("train","tune","holdout")] == [237,117,131]
        assert mode["train"][-1].label_available_proxy < mode["tune"][0].feature.issue
        assert mode["tune"][-1].label_available_proxy < mode["holdout"][0].feature.issue
        assert [s.label for s in mode["holdout"]] == [s.label for s in cohorts[3]["holdout"]]
    altered = generated()
    # Require the exact month on which a lagged feature depends.
    altered.rows[date(1984, 12, 1)]["brent"] = None
    with pytest.raises(ValueError, match="missing"):
        prepare_cohorts(altered)


def test_wrong_label_clock_rejected():
    pilot = generated()
    before = sample(pilot, date(2004, 9, 1), 3)
    after = sample(pilot, date(2005, 1, 1), 3)
    _chronology((before,), (after,))
    changed = replace(before, label_available_proxy=after.feature.issue)
    with pytest.raises(ValueError, match="availability"):
        _chronology((changed,), (after,))


def test_exact_ridge_hand_oracle_and_feature_only_prediction():
    now = datetime(2020, 1, 10, tzinfo=UTC)
    features = tuple(FeatureRow(now, date(2019,12,1), (v,0.,0.,0.,0.,0.)) for v in (-1.,1.))
    rows = tuple(Sample(f,date(2020,2,1),now+timedelta(days=60),2*f.values[0]) for f in features)
    model = fit_ridge(rows,1.)
    assert model.coefficients[0] == pytest.approx(4/3)
    assert model.response_mean == 0
    assert model.predict(features) == pytest.approx([-4/3,4/3])
    with pytest.raises(ValueError,match="prespecified"):
        fit_ridge(rows, 2.)


def test_holdout_label_change_does_not_change_tuning_choice():
    mode = prepare_cohorts(generated())[3]
    first = _study_mode(mode)
    changed = {**mode,"holdout":tuple(replace(row,label=-10*row.label) for row in mode["holdout"])}
    other = _study_mode(changed)
    for key in ("selected_alpha","tune_candidate_rmse","tune_zero","tune_prior_fit_mean"):
        assert first[key] == other[key]
    assert first["holdout_metrics"] != other["holdout_metrics"]


def test_block_bootstrap_independent_direct_ordered_oracle_and_gap_gate():
    issues = _months(date(2015, 1, 1), date(2020, 12, 1))
    gap = tuple((i % 13 - 6)/100 for i in range(len(issues)))
    actual = _block_sensitivity(gap, issues)
    rng = random.Random(BOOTSTRAP_SEED)
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        starts = [rng.randrange(len(gap)-BLOCK_LENGTH+1) for _ in range(math.ceil(len(gap)/BLOCK_LENGTH))]
        indexes = [i for start in starts for i in range(start,start+BLOCK_LENGTH)][:len(gap)]
        draws.append(math.fsum(gap[i] for i in indexes)/len(gap))
    draws.sort()
    expected = []
    for q in (0.025,0.975):
        k = q*(len(draws)-1)
        lo = int(k)
        expected.append(draws[lo]*(1-(k-lo))+draws[lo+1]*(k-lo))
    assert actual["percentile_interval"] == pytest.approx(expected,abs=1e-12)
    assert actual["valid_draws"] == BOOTSTRAP_DRAWS
    assert actual == _block_sensitivity(gap, issues)
    assert _block_sensitivity(gap[:24], issues[:24])["percentile_interval"] is None
    assert _block_sensitivity(gap[1:], issues[:3]+issues[4:])["percentile_interval"] is None


def test_source_admission_does_not_accept_unpinned_modified_source(tmp_path):
    from quantai.data.worldbank_commodity import RECEIPT_FILENAME

    (tmp_path/RECEIPT_FILENAME).write_bytes(b"{}")
    with pytest.raises(ValueError,match="identity"):
        load_pilot(tmp_path)


def test_cli_isolated_help_no_network():
    script = Path(__file__).resolve().parents[1]/"scripts/audit_commodity_forecast.py"
    result = subprocess.run([sys.executable,"-I","-B",str(script),"--help"],
                            capture_output=True,check=True)
    assert b"--source-dir" in result.stdout
