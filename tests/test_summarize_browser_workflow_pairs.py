import json

from scripts.summarize_browser_workflow_pairs import EXPECTED, summarize

PROTOCOL = {"execution": {"browser": "Chromium test", "planned_pairs": 2}}


def write(root, pair, label, duration, *, failure=False, changed=False, invalid=False):
    checks = [
        {"width": width, "step": step, "passed": True, "elapsed_ms": duration, "count": 1}
        for width, step in sorted(EXPECTED)
    ]
    if failure:
        checks[0].update(passed=False, error="synthetic timeout")
        checks[0].pop("count")
    if changed:
        checks[0]["count"] = 2
    if invalid:
        checks[0] = checks[1].copy()
    data = {"schema": 1, "base": "/", "chromium": "Chromium test", "checks": checks}
    (root / f"{pair}-{label}.json").write_text(json.dumps(data))


def test_complete_paired_semantic_timing(tmp_path):
    for pair in (1, 2):
        write(tmp_path, pair, "before", 100)
        write(tmp_path, pair, "after", 80)
    result = summarize(2, ("before", "after"), tmp_path, PROTOCOL)
    assert result["complete_pairs"] == 2
    assert result["matched_successful_task_pairs"] == 20
    assert result["workflow_checks_passed"] == 40
    assert result["sum_duration_descriptive"]["after_over_before_paired_ratio"]["median"] == 0.8
    assert result["failures_and_mismatches"] == []


def test_failed_task_not_hidden_and_pair_total_excluded(tmp_path):
    for pair in (1, 2):
        write(tmp_path, pair, "before", 100)
        write(tmp_path, pair, "after", 80, failure=(pair == 2))
    result = summarize(2, ("before", "after"), tmp_path, PROTOCOL)
    assert result["complete_pairs"] == 1
    assert result["workflow_checks_passed"] == 39
    assert result["matched_successful_task_pairs"] == 19
    assert result["failures_and_mismatches"][0]["issue"] == "synthetic timeout"


def test_semantic_mismatch_not_a_speed_improvement(tmp_path):
    for pair in (1, 2):
        write(tmp_path, pair, "before", 100)
        write(tmp_path, pair, "after", 10, changed=(pair == 2))
    result = summarize(2, ("before", "after"), tmp_path, PROTOCOL)
    assert result["complete_pairs"] == 1
    assert result["matched_successful_task_pairs"] == 19
    assert result["successful_non_timing_semantic_mismatches"] == 1


def test_duplicate_and_missing_receipts_fail_closed(tmp_path):
    write(tmp_path, 1, "before", 100, invalid=True)
    write(tmp_path, 1, "after", 80)
    result = summarize(2, ("before", "after"), tmp_path, PROTOCOL)
    assert result["complete_pairs"] == 0
    assert result["matched_successful_task_pairs"] == 0
    assert len(result["failures_and_mismatches"]) == 3


def test_malformed_json_object_is_a_recorded_failure(tmp_path):
    (tmp_path / "1-before.json").write_text("[]")
    write(tmp_path, 1, "after", 80)
    result = summarize(1, ("before", "after"), tmp_path, PROTOCOL)
    assert result["complete_pairs"] == 0
    assert result["failures_and_mismatches"][0]["issue"] == "unexpected receipt identity"
