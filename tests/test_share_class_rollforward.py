from copy import deepcopy

import pytest

from quantai.data.share_class_rollforward import share_class_rollforward


def fixture():
    def s(ai, at, ao, bi, bt, bo, eq=None):
        return {
            "a": {"issued": ai, "treasury": at, "outstanding": ao},
            "b": {"issued": bi, "treasury": bt, "outstanding": bo},
            "reported_a_equivalent_rounded": eq,
        }

    v = {
        "id": "one",
        "source_filed_day": "2024-02-01",
        "recorded_day": "2024-03-01",
        "basis": "post-split",
        "opening_year": 2022,
        "opening": s(10, 2, 8, 20, 4, 16, 16),
        "periods": [
            {
                "year": 2023,
                "converted_a": 2,
                "created_b": 4,
                "treasury_acquired_a": 1,
                "treasury_acquired_b": 2,
                "treasury_reissued_a": 0,
                "treasury_reissued_b": 1,
                "closing": s(8, 3, 5, 24, 5, 19, 15),
            }
        ],
        "source_ref": "generated",
    }
    w = deepcopy(v)
    w["id"] = "two"
    w["source_filed_day"] = "2024-02-02"
    return {
        "scope": "fictional_share_class_rollforward",
        "issuer": "fictional",
        "class_a_id": "A",
        "class_b_id": "B",
        "rights": {
            "basis": "post-split",
            "effective_day": "2020-01-01",
            "conversion_multiplier": 2,
            "b_economic_denominator": 2,
            "b_vote_denominator": 4,
            "reverse_allowed": False,
        },
        "split_bridge": {
            "factor": 2,
            "old_conversion_multiplier": 1,
            "old_b_economic_denominator": 1,
            "old_b_vote_denominator": 2,
            "effective_day": "2020-01-01",
        },
        "vintages": [v, w],
    }


def test_economic_and_voting_claims_distinct():
    r = share_class_rollforward(fixture())
    p = r["vintages"][0]["periods"][0]
    assert p["converted_a"] == 2
    assert p["created_b"] == 4
    assert p["opening_economic_a_equivalent"] == "16"
    assert p["closing_economic_a_equivalent"] == "29/2"
    assert p["conversion_economic_change"] == "0"
    assert p["treasury_economic_change"] == "-3/2"
    assert p["opening_a_vote_equivalent"] == "12"
    assert p["closing_a_vote_equivalent"] == "39/4"
    assert p["conversion_vote_change"] == "-1"
    assert p["treasury_vote_change"] == "-5/4"
    assert r["cross_vintage"]["matched_snapshot_cells"] == 12
    assert r["cross_vintage"]["matched_action_cells"] == 6
    assert r["split_bridge"]["old_votes_after_conversion"] == "1/2"
    assert r["split_bridge"]["new_votes_after_conversion"] == "1/2"
    assert not r["actual_holder_entitlements_verified"]


@pytest.mark.parametrize(
    "change",
    [
        "wrong_conversion",
        "issued_mismatch",
        "treasury_mismatch",
        "outstanding_mismatch",
        "rounding_mismatch",
        "reverse",
        "bad_economic",
        "bad_old_split",
        "pre_effective",
        "noncontiguous",
        "wrong_basis",
        "negative_count",
        "bool_count",
        "same_class",
        "source_before_period",
        "future_record",
    ],
)
def test_fail_closed_ledger(change):
    p = fixture()
    v = p["vintages"][0]
    y = v["periods"][0]
    if change == "wrong_conversion":
        y["created_b"] = 3
    elif change == "issued_mismatch":
        y["closing"]["a"]["issued"] = 9
    elif change == "treasury_mismatch":
        y["closing"]["b"]["treasury"] = 4
    elif change == "outstanding_mismatch":
        y["closing"]["b"]["outstanding"] = 18
    elif change == "rounding_mismatch":
        y["closing"]["reported_a_equivalent_rounded"] = 14 - 1
    elif change == "reverse":
        p["rights"]["reverse_allowed"] = True
    elif change == "bad_economic":
        p["rights"]["b_economic_denominator"] = 3
    elif change == "bad_old_split":
        p["split_bridge"]["old_b_vote_denominator"] = 3
    elif change == "pre_effective":
        p["rights"]["effective_day"] = "2023-01-01"
        p["split_bridge"]["effective_day"] = "2023-01-01"
    elif change == "noncontiguous":
        y["year"] = 2024
    elif change == "wrong_basis":
        v["basis"] = "old"
    elif change == "negative_count":
        y["treasury_acquired_a"] = -1
    elif change == "bool_count":
        y["treasury_acquired_a"] = True
    elif change == "same_class":
        p["class_b_id"] = "A"
    elif change == "source_before_period":
        v["source_filed_day"] = "2023-12-30"
    else:
        v["recorded_day"] = "2023-01-01"
    with pytest.raises(ValueError):
        share_class_rollforward(p)


def test_consistent_individual_vintages_disagree_detected():
    p = fixture()
    v = p["vintages"][1]
    v["opening"]["a"]["issued"] += 1
    v["opening"]["a"]["outstanding"] += 1
    v["opening"]["reported_a_equivalent_rounded"] = 17
    v["periods"][0]["closing"]["a"]["issued"] += 1
    v["periods"][0]["closing"]["a"]["outstanding"] += 1
    v["periods"][0]["closing"]["reported_a_equivalent_rounded"] = 16
    r = share_class_rollforward(p)
    assert r["cross_vintage"]["snapshot_conflicts"] == 2
    assert not r["cross_vintage"]["all_overlapping_cells_equal"]


def test_overlap_actions_conflict_even_when_snapshots_match():
    p = fixture()
    y = p["vintages"][1]["periods"][0]
    y["treasury_acquired_b"] += 1
    y["treasury_reissued_b"] += 1
    r = share_class_rollforward(p)
    assert r["cross_vintage"]["snapshot_conflicts"] == 0
    assert r["cross_vintage"]["action_conflicts"] == 1
    assert not r["cross_vintage"]["all_overlapping_cells_equal"]


def test_missing_comparative_rounded_value_is_not_a_conflict():
    p = fixture()
    p["vintages"][1]["periods"][0]["closing"]["reported_a_equivalent_rounded"] = None
    r = share_class_rollforward(p)
    assert r["cross_vintage"]["all_overlapping_cells_equal"]
    assert r["cross_vintage"]["reported_rounded_conflicts"] == 0


def test_rounded_tie_different_displays_preserved():
    p = fixture()
    p["vintages"][1]["periods"][0]["closing"]["reported_a_equivalent_rounded"] = 14
    r = share_class_rollforward(p)
    assert r["cross_vintage"]["reported_rounded_conflicts"] == 1
    assert not r["cross_vintage"]["all_overlapping_cells_equal"]


def test_isolated_pinned_cli(tmp_path):
    import json
    import subprocess
    import sys
    from hashlib import sha256
    from pathlib import Path

    root = Path(__file__).parents[1]
    f = root / "scripts/fixtures/share_class_rollforward.synthetic.json"
    args = [
        sys.executable,
        "-I",
        str(root / "scripts/audit_share_class_rollforward.py"),
        "--input",
        str(f),
        "--expected-input-sha256",
        sha256(f.read_bytes()).hexdigest(),
    ]
    assert json.loads(subprocess.check_output(args, cwd=tmp_path)) == share_class_rollforward(fixture())
    args[-1] = "0" * 64
    r = subprocess.run(args, cwd=tmp_path, capture_output=True)
    assert r.returncode == 2 and not r.stdout
