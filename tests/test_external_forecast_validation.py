"""Synthetic tests for externally asserted paired forecast validation."""
from __future__ import annotations

import hashlib
import json
import math
import random
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from quantai.research.external_forecast_validation import (
    BOOTSTRAP_DRAWS,
    BOOTSTRAP_SEED,
    EPSILON,
    HEADER,
    MAX_BYTES,
    _bootstrap,
    parse_forecast_csv,
    receipt_bytes,
    validate_forecasts,
    verify_against_source,
)

AS_OF = "2024-01-01T04:00:00Z"
FIXTURE = Path(__file__).parent / "fixtures/external_forecasts_synthetic.txt"
FIXTURE_CUTOFF = "2024-01-17T02:00:00Z"
HAND = (HEADER + "\n"
        "SYN_A,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,1,0.8,0.5\n"
        "SYN_B,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,0,0.3,0.4\n"
        "SYN_A,2024-01-01T02:00:00Z,2024-01-01T03:00:00Z,2024-01-01T05:00:00Z,1,0.9,0.1\n"
        "SYN_A,2024-01-01T03:00:00Z,2024-01-01T04:00:00Z,2024-01-01T04:00:00Z,0,,0.8\n"
        "SYN_A,2024-01-01T04:00:00Z,2024-01-01T05:00:00Z,,,0.4,\n").encode()


def run(blob=HAND, *, horizon=60, as_of=AS_OF, block=2):
    return validate_forecasts(blob, horizon_minutes=horizon, as_of=as_of, block_length=block)


def test_hand_oracle_exact_paired_metrics_and_abstention_coverage():
    result = run()
    cover = result["coverage"]
    assert cover["issued_rows"] == 5
    assert cover["instrument_count"] == 2
    assert cover["issue_cluster_count"] == 4
    assert cover["future_targets"] == 1
    assert cover["matured_targets"] == 4
    assert cover["label_observed_by_cutoff"] == 3
    assert cover["label_available_after_cutoff"] == 1
    assert cover["missing_label_and_availability"] == 1
    assert cover["matured_target_no_eligible_label"] == 1
    assert cover["all_issued_support"]["joint"] == 3
    assert cover["eligible_label_support"] == {
        "model": 2, "baseline": 3, "joint": 2, "model_only": 0, "baseline_only": 1,
        "both_abstain": 0, "model_coverage": 2/3, "baseline_coverage": 1.0, "joint_coverage": 2/3,
    }
    assert result["model"]["brier"] == pytest.approx((0.04 + 0.09)/2)
    assert result["baseline"]["brier"] == pytest.approx((0.25 + 0.16)/2)
    assert result["model"]["clipped_log_loss"] == pytest.approx(-(math.log(0.8)+math.log(0.7))/2)
    assert result["baseline"]["clipped_log_loss"] == pytest.approx(-(math.log(0.5)+math.log(0.6))/2)
    assert result["paired"]["brier_gap_model_minus_baseline"] == pytest.approx(-0.14)
    assert result["paired"]["brier_skill_over_baseline"] == pytest.approx(1 - 0.065/0.205)
    assert result["paired"]["positive_labels"] == 1
    assert result["uncertainty"]["status"] == "withheld_small_sample"


def test_calibration_bins_exact_partition_and_ece():
    result = run()["model"]
    bins = result["calibration_bins"]
    assert len(bins) == 10
    assert sum(row["count"] for row in bins) == 2
    assert bins[3]["mean_probability"] == 0.3
    assert bins[3]["observed_frequency"] == 0
    assert bins[8]["mean_probability"] == 0.8
    assert bins[8]["observed_frequency"] == 1
    assert bins[0]["mean_probability"] is None
    assert bins[0]["observed_frequency"] is None
    assert bins[-1]["upper_inclusive"] is True
    assert bins[3]["upper_inclusive"] is False
    assert all(row["small_sample"] for row in bins)
    assert result["calibration_ece_fixed_bins"] == pytest.approx(0.25)


def test_original_probability_brier_and_explicit_clipped_log_diagnostic():
    blob = HAND.replace(b",1,0.8,0.5", b",1,0,1").replace(b",0,0.3,0.4", b",0,1,0")
    result = run(blob)
    assert result["model"]["brier"] == 1
    assert result["baseline"]["brier"] == 0
    assert result["model"]["clipped_probability_count"] == 2
    assert result["baseline"]["clipped_probability_count"] == 2
    assert result["model"]["clipped_log_loss"] == pytest.approx(-math.log(EPSILON))
    assert result["baseline"]["clipped_log_loss"] == pytest.approx(-math.log1p(-EPSILON))
    assert result["paired"]["brier_skill_over_baseline"] is None
    assert result["model"]["calibration_bins"][-1]["count"] == 1
    assert "not full strict log score" in result["limitations"]["clipped_log_semantics"]


def test_future_labels_do_not_change_eligible_scores():
    late_changed = HAND.replace(b"T05:00:00Z,1,0.9,0.1", b"T05:00:00Z,0,0.9,0.1")
    first, second = run(), run(late_changed)
    assert first["input"] != second["input"]
    for field in ("coverage", "paired", "model", "baseline", "uncertainty"):
        assert first[field] == second[field]
    later = run(as_of="2024-01-01T05:00:00Z")
    assert later["coverage"]["label_observed_by_cutoff"] == 4
    assert later["paired"]["count"] == 3


def test_zero_joint_and_zero_eligible_not_performance_claims():
    blank = HAND.replace(b",1,0.8,0.5", b",1,,0.5").replace(b",0,0.3,0.4", b",0,0.3,")
    result = run(blank)
    assert result["paired"]["count"] == 0
    assert result["paired"]["brier_gap_model_minus_baseline"] is None
    assert result["model"]["brier"] is None
    assert result["baseline"]["clipped_log_loss"] is None
    assert result["model"]["calibration_ece_fixed_bins"] is None
    pending = (HEADER + "\n"
               "SYN_A,2024-01-01T04:00:00Z,2024-01-01T05:00:00Z,,,0.4,0.5\n").encode()
    result = run(pending)
    assert result["coverage"]["eligible_label_support"]["joint_coverage"] is None
    assert result["paired"]["count"] == 0
    assert result["uncertainty"]["status"] == "withheld_small_sample"


@pytest.mark.parametrize("old,new", [
    (b"T00:00:00Z", b"T00:00:00+00:00"),
    (b"T00:00:00Z", b"T00:00:00.000Z"),
    (b"2024-01-01T00:00:00Z", b"2024-02-30T00:00:00Z"),
    (b"2024-01-01T00:00:00Z", b"1899-12-31T00:00:00Z"),
    (b"2024-01-01T01:00:00Z", b"2024-01-01T00:00:00Z"),
    (b"T01:00:00Z,2024-01-01T01:00:00Z", b"T01:00:00Z,2024-01-01T00:59:59Z"),
    (b"T01:00:00Z,1,0.8", b"T01:00:00Z,2,0.8"),
    (b"T01:00:00Z,1,0.8", b"T01:00:00Z,,0.8"),
    (b"T01:00:00Z,1,0.8", b"T01:00:00Z,1,NaN"),
    (b",1,0.8,0.5", b",1,Infinity,0.5"),
    (b",1,0.8,0.5", b",1,1e-999,0.5"),
    (b",1,0.8,0.5", b",1,1.000000000000000001,0.5"),
    (b",1,0.8,0.5", b",1,-1e-999,0.5"),
    (b",1,0.8,0.5", b",1,1.01,0.5"),
    (b",1,0.8,0.5", b",1,-0.01,0.5"),
    (b",1,0.8,0.5", b",1,=1+1,0.5"),
    (b",1,0.8,0.5", b",1, 0.8,0.5"),
    (b",1,0.8,0.5", b',1,"0.8",0.5'),
    (b"SYN_A", b"=bad"),
    (b"SYN_B", b"SYN_A"),
    (b"SYN_B", b" AAA"),
    (b"T04:00:00Z,2024-01-01T05:00:00Z", b"T06:00:00Z,2024-01-01T07:00:00Z"),
    (b",,,0.4,", b",,1,0.4,"),
    (b"baseline_probability", b"pred"),
])
def test_admission_negative_controls(old,new):
    with pytest.raises(ValueError):
        run(HAND.replace(old,new,1))


@pytest.mark.parametrize("blob", [
    b"", b"\xef\xbb\xbf"+HAND, b"x"*(MAX_BYTES+1), HAND+b"\n", HAND.replace(b"\n",b"\r"),
    HAND.replace(b"\n",b"\r\n",1), HAND.replace(b"SYN_A",b"\xff",1),
])
def test_strict_encoding_and_size(blob):
    with pytest.raises(ValueError):
        run(blob)


def test_explicit_declared_inputs_and_numeric_aliases():
    for horizon, block, as_of in ((True,2,AS_OF),(0,2,AS_OF),(60,0,AS_OF),(60,33,AS_OF),
                                   (10081,2,AS_OF),(60,2,"2024-01-01")):
        with pytest.raises(ValueError):
            run(horizon=horizon,block=block,as_of=as_of)
    rows = parse_forecast_csv(HAND.replace(b"0.8,0.5",b"8e-1,5E-1",1).replace(b"\n",b"\r\n"),
                              horizon_minutes=60,as_of=AS_OF,block_length=2)
    assert rows[0].model == 0.8
    assert rows[0].baseline == 0.5


def test_prespecified_contiguous_issue_bootstrap_independent_oracle():
    # One issue cluster has two-label sufficient statistics, another has none.
    clusters = tuple((i%3, (i%3)*(i-15)/30, (i%3)*(i-10)/10) for i in range(24))
    out = _bootstrap(clusters,3)
    rng = random.Random(BOOTSTRAP_SEED)
    briers, logs = [], []
    for _ in range(BOOTSTRAP_DRAWS):
        chosen = []
        while len(chosen)<len(clusters):
            first = rng.randrange(len(clusters)-3+1)
            chosen.extend(clusters[first:first+3])
        chosen = chosen[:len(clusters)]
        count = sum(c[0] for c in chosen)
        if count:
            briers.append(math.fsum(c[1] for c in chosen)/count)
            logs.append(math.fsum(c[2] for c in chosen)/count)
    assert out["status"] == "descriptive_percentile_only"
    assert out["valid_draws"] == len(briers)
    assert out["paired_issue_clusters"] == 16
    assert out["retains_zero_paired_issue_clusters"]
    # Independent explicit percentile interpolation (no numpy dependency).
    for name, vector in (("brier_gap_interval",briers),("clipped_log_gap_interval",logs)):
        vector.sort()
        expected = []
        for q in (0.025,0.975):
            k = (len(vector)-1)*q
            i = int(k)
            expected.append(vector[i]*(1-(k-i)) + vector[i+1]*(k-i))
        assert out[name] == pytest.approx(expected,abs=1e-12)
    assert out == _bootstrap(clusters,3)
    assert _bootstrap(clusters,7)["status"] == "withheld_small_sample"


def test_same_issue_correlation_does_not_create_inference_support():
    start = datetime(2024,1,1,tzinfo=UTC)
    target = start + timedelta(hours=1)
    z = lambda d: d.isoformat(timespec="seconds").replace("+00:00","Z")  # noqa: E731
    lines = [HEADER] + [f"SYN{i:03d},{z(start)},{z(target)},{z(target)},0,0.1,0.2" for i in range(100)]
    result = run(("\n".join(lines)+"\n").encode())
    assert result["paired"]["count"] == 100
    assert result["uncertainty"]["paired_issue_clusters"] == 1
    assert result["uncertainty"]["brier_gap_interval"] is None


def test_generated_fixture_repeat_receipt_and_aggregate_only():
    data = FIXTURE.read_bytes()
    result = run(data,as_of=FIXTURE_CUTOFF,block=3)
    assert result["scope"] == "descriptive_only"
    assert result["uncertainty"]["status"] == "descriptive_percentile_only"
    assert result["uncertainty"]["valid_draws"] == BOOTSTRAP_DRAWS
    assert result["coverage"]["issued_rows"] == 33
    assert result["coverage"]["issue_cluster_count"] == 17
    assert result["coverage"]["label_observed_by_cutoff"] == 30
    assert result["paired"]["count"] == 27
    receipt = receipt_bytes(data,horizon_minutes=60,as_of=FIXTURE_CUTOFF,block_length=3)
    assert receipt == receipt_bytes(data,horizon_minutes=60,as_of=FIXTURE_CUTOFF,block_length=3)
    assert b"SYN0" not in receipt and b"SYN1" not in receipt
    assert HEADER.encode() not in receipt
    assert result["provenance"]["timing_and_labels"] == "externally_asserted_not_independently_verified"
    pin = hashlib.sha256(receipt).hexdigest()
    assert verify_against_source(receipt,data,expected_sha256=pin,horizon_minutes=60,
                                 as_of=FIXTURE_CUTOFF,block_length=3)["verified"]
    with pytest.raises(ValueError,match="digest"):
        verify_against_source(receipt,data,expected_sha256="0"*64,horizon_minutes=60,
                              as_of=FIXTURE_CUTOFF,block_length=3)
    with pytest.raises(ValueError,match="recomputation"):
        verify_against_source(receipt,data,expected_sha256=pin,horizon_minutes=60,
                              as_of=FIXTURE_CUTOFF,block_length=2)


def test_isolated_cli_and_opt_in_no_overwrite(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts/validate_external_forecasts.py"
    source = tmp_path/"private-forecast-source.csv"
    output = tmp_path/"receipt.json"
    source.write_bytes(HAND)
    cmd = [sys.executable,"-I","-S","-B",str(script)]
    args = [str(source),"--horizon-minutes","60","--as-of",AS_OF,"--block-length","2"]
    preview = subprocess.run(cmd+["create",*args],capture_output=True,check=True)
    assert b"private-forecast-source" not in preview.stdout
    assert not output.exists()
    result = subprocess.run(cmd+["create",*args,"--out",str(output)],capture_output=True,check=True)
    assert result.stdout == preview.stdout
    content = output.read_bytes()
    assert json.loads(content)["scope"] == "descriptive_only"
    check = subprocess.run(cmd+["verify",*args,"--receipt",str(output),"--expected-sha256",
                               hashlib.sha256(content).hexdigest()],capture_output=True,check=True)
    assert json.loads(check.stdout)["verified"]
    denied = subprocess.run(cmd+["create",*args,"--out",str(output)],capture_output=True,check=False)
    assert denied.returncode == 2
    assert b"private-forecast-source" not in denied.stderr
    assert output.read_bytes() == content


@pytest.mark.parametrize("tiny,expected", [("1e-160","withheld_nonfinite_ratio"),
                                           ("1e-200","withheld_zero_or_rounded_zero_baseline")])
def test_near_zero_baseline_brier_never_emits_nonfinite_skill(tiny,expected):
    blob = (HEADER + "\n"
            f"SYN_A,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,0,0.5,{tiny}\n").encode()
    result = run(blob)
    assert result["paired"]["brier_skill_over_baseline"] is None
    assert result["paired"]["brier_skill_status"] == expected
    assert result["model"]["brier"] == 0.25
