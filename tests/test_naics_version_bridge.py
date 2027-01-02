from hashlib import sha256

import pytest

from quantai.data.naics_version_bridge import bfs_bridge_diagnostics


def raw(text):
    return ("tab_22,tab_17,weight\n" + text).encode()


def audit(text):
    b = raw(text)
    return bfs_bridge_diagnostics(b, sha256(b).hexdigest())


def test_direction_and_rounding():
    r = audit("441,442,60.0000\n441,443,40.0000\n449,442,20.0000\n449,443,80.0000\n")
    assert r["edges"] == 4
    assert r["new_groups"] == 2
    assert r["old_groups"] == 2
    assert r["new_group_sum_min_pct"] == "100.0000"
    assert r["reverse_sum_min_pct"] == "80.0000"
    assert r["reverse_sum_max_pct"] == "120.0000"
    assert r["reversal_authorized"] is False
    assert r["security_weight_use_authorized"] is False


@pytest.mark.parametrize(
    "text",
    [
        "441,442,50.0000\n441,442,50.0000\n",
        "441,442,99.0000\n",
        "441,442,100.0001\n",
        "441,442,100.00000\n",
        "441,442,NaN\n",
        "441,442,-100.0000\n",
        "441,442,0.0000\n441,443,100.0000\n",
        "441,442,100.0000,extra\n",
        "441,442\n",
    ],
)
def test_invalid_rows(text):
    with pytest.raises(ValueError):
        audit(text)


def test_pin_rejects_altered_bytes():
    b = raw("441,441,100.0000\n")
    with pytest.raises(ValueError, match="digest"):
        bfs_bridge_diagnostics(b, sha256(b + b"\n").hexdigest())


def test_valid_rounded_source_sum():
    r = audit("441,442,33.3333\n441,443,33.3333\n441,444,33.3333\n")
    assert r["new_group_sum_min_pct"] == "99.9999"
    assert r["maximum_abs_new_group_residual_pct"] == "0.0001"


def migration_case():
    return {
        "scope": "fictional_versioned_classification",
        "versions": [
            {"version": "FICT-old", "effective": 0, "available": 1},
            {"version": "FICT-new", "effective": 20, "available": 19},
        ],
        "before_issue": 10,
        "after_issue": 30,
        "holdings": [
            {"asset": "x", "opening_value_minor": 50},
            {"asset": "y", "opening_value_minor": 30},
            {"asset": "z", "opening_value_minor": 20},
        ],
        "classifications": [
            {
                "asset": "x",
                "version": "FICT-old",
                "effective": 0,
                "available": 1,
                "country": "A",
                "sector": "S1",
            },
            {
                "asset": "y",
                "version": "FICT-old",
                "effective": 0,
                "available": 1,
                "country": "A",
                "sector": "S2",
            },
            {
                "asset": "z",
                "version": "FICT-old",
                "effective": 0,
                "available": 1,
                "country": "B",
                "sector": "S2",
            },
            {
                "asset": "x",
                "version": "FICT-new",
                "effective": 20,
                "available": 21,
                "country": "A",
                "sector": "S2",
            },
            {
                "asset": "y",
                "version": "FICT-new",
                "effective": 20,
                "available": 30,
                "country": "A",
                "sector": "S1",
            },
            {
                "asset": "z",
                "version": "FICT-new",
                "effective": 20,
                "available": 21,
                "country": "C",
                "sector": "S2",
            },
        ],
    }


def test_versioned_comparison_unknown_keeps_full_denominator():
    from quantai.data.naics_version_bridge import classification_version_comparison

    r = classification_version_comparison(migration_case())
    assert r["before_version"] == "FICT-old"
    assert r["after_version"] == "FICT-new"
    assert r["sector_code_changed_weight"] == "1/2"
    assert r["sector_code_same_weight"] == "1/5"
    assert r["sector_unknown_weight"] == "3/10"
    assert r["country_code_changed_weight"] == "1/5"
    assert r["country_code_same_weight"] == "1/2"
    assert r["country_unknown_weight"] == "3/10"
    assert r["after_sector_weights"] == {"S2": "7/10"}
    assert r["attributed_actual_issuer_migration"] is False


def test_late_version_keeps_before_vintage():
    from quantai.data.naics_version_bridge import classification_version_comparison

    case = migration_case()
    case["versions"][1]["available"] = 30
    r = classification_version_comparison(case)
    assert r["after_version"] == "FICT-old"
    assert r["sector_code_same_weight"] == "1"


def test_withdrawal_not_filled_from_old():
    from quantai.data.naics_version_bridge import classification_version_comparison

    case = migration_case()
    case["classifications"].append(
        {
            "asset": "x",
            "version": "FICT-new",
            "effective": 22,
            "available": 23,
            "country": None,
            "sector": None,
        }
    )
    r = classification_version_comparison(case)
    assert r["sector_unknown_weight"] == "4/5"
    assert r["sector_code_changed_weight"] == "0"


@pytest.mark.parametrize(
    "change",
    [
        "duplicate_version",
        "same_effective",
        "duplicate_mapping",
        "wrong_version",
        "wrong_asset",
        "premature_mapping",
        "duplicate_holding",
    ],
)
def test_rejects_ambiguous_version_or_mapping(change):
    from copy import deepcopy

    from quantai.data.naics_version_bridge import classification_version_comparison

    c = migration_case()
    if change == "duplicate_version":
        c["versions"].append(deepcopy(c["versions"][1]))
    elif change == "same_effective":
        c["versions"].append({"version": "FICT-other", "effective": 20, "available": 21})
    elif change == "duplicate_mapping":
        c["classifications"].append(deepcopy(c["classifications"][0]))
    elif change == "wrong_version":
        c["classifications"][0]["version"] = "wrong"
    elif change == "wrong_asset":
        c["classifications"][0]["asset"] = "wrong"
    elif change == "premature_mapping":
        c["classifications"][3]["effective"] = 19
    else:
        c["holdings"].append(deepcopy(c["holdings"][0]))
    with pytest.raises(ValueError):
        classification_version_comparison(c)


def test_missing_country_and_known_sector_independent():
    from quantai.data.naics_version_bridge import classification_version_comparison

    c = migration_case()
    c["classifications"][3]["country"] = None
    r = classification_version_comparison(c)
    assert r["country_unknown_weight"] == "4/5"
    assert r["sector_code_changed_weight"] == "1/2"


def test_unknown_version_withholds_even_if_mapping_known():
    from quantai.data.naics_version_bridge import classification_version_comparison

    c = migration_case()
    c["versions"][0]["available"] = 10
    r = classification_version_comparison(c)
    assert r["before_version"] is None
    assert r["sector_unknown_weight"] == "1"
    assert r["before_sector_weights"] == {}
    assert r["after_sector_unknown_weight"] == "3/10"


def test_future_version_and_mapping_do_not_change_prior_comparison():
    from quantai.data.naics_version_bridge import classification_version_comparison

    c = migration_case()
    old = classification_version_comparison(c)
    c["versions"].append({"version": "FICT-3", "effective": 27, "available": 30})
    c["classifications"].append(
        {"asset": "x", "version": "FICT-3", "effective": 27, "available": 28, "country": "D", "sector": "S3"}
    )
    assert classification_version_comparison(c) == old


def test_future_effective_version_is_not_active():
    from quantai.data.naics_version_bridge import classification_version_comparison

    c = migration_case()
    c["versions"].append({"version": "FICT-3", "effective": 31, "available": 29})
    assert classification_version_comparison(c)["after_version"] == "FICT-new"


def test_malformed_csv_refuses():
    b = raw('441,442,"100.0000\n')
    with pytest.raises(ValueError, match="syntax"):
        bfs_bridge_diagnostics(b, sha256(b).hexdigest())


def test_both_cli_lanes_from_independent_workdir(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).parents[1]
    cli = [sys.executable, "-I", str(root / "scripts/audit_naics_version_bridge.py")]
    generated = subprocess.check_output(
        cli
        + ["--fictional", str(root / "scripts/fixtures/classification_version_comparison.synthetic.json")],
        cwd=tmp_path,
    )
    from quantai.data.naics_version_bridge import classification_version_comparison

    assert json.loads(generated) == classification_version_comparison(migration_case())
    b = raw("441,442,60.0000\n441,443,40.0000\n")
    file = tmp_path / "private.csv"
    file.write_bytes(b)
    output = subprocess.check_output(
        cli + ["--private-bfs", str(file), "--sha256", sha256(b).hexdigest()], cwd=tmp_path
    )
    assert json.loads(output)["edges"] == 2
    fail = subprocess.run(cli + ["--private-bfs", str(file)], cwd=tmp_path, capture_output=True)
    assert fail.returncode == 2 and not fail.stdout
