"""Allowlist exact test skips; stale or re-sealed inconsistent inputs fail closed."""
import hashlib
import json
import xml.etree.ElementTree as ET

import pytest

from quantai.research.test_selection import digest, junit_identity_summary
from quantai.research.test_skip_policy import POLICY, admit_skips
from quantai.research.test_validation_receipt import summarize_junit

REV = "a" * 40
WIN = ("tests.test_extension_store_content", "test_links_rejected_and_optional_absence")
NODE = ("tests.test_extension_web_v3", "test_typescript_python_forecast_parity")


def write_json(p, obj):
    p.write_text(json.dumps(obj, sort_keys=True), encoding="utf-8")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sealed(obj):
    return obj | {"content_sha256": digest(obj)}


def fixture(tmp_path, rows, *, leakage_skip=False):
    unit, leakage = tmp_path / "unit.xml", tmp_path / "leakage.xml"
    for path, _profile, entries in (
        (unit, "unit", rows),
        (leakage, "leakage", [
            (("tests.leakage.test_example", f"test_{i}"), "bad" if i == 0 and leakage_skip else None, "pytest.skip")
            for i in range(26)
        ]),
    ):
        root = ET.Element("testsuites")
        s = ET.SubElement(root, "testsuite", tests=str(len(entries)), errors="0", failures="0",
                          skipped=str(sum(r[1] is not None for r in entries)), time="1")
        for (cls, name), reason, typ in entries:
            c = ET.SubElement(s, "testcase", classname=cls, name=name)
            if reason is not None:
                ET.SubElement(c, "skipped", type=typ, message=reason).text = "private path"
        ET.ElementTree(root).write(path, encoding="utf-8")
    suites = {"unit": summarize_junit(unit), "leakage": summarize_junit(leakage)}
    total = sum(s["tests"] for s in suites.values())
    passed = sum(s["passed"] for s in suites.values())
    skips = total - passed
    val = tmp_path / "validation.json"
    vsha = write_json(val, sealed({
        "schema": "quantai-test-validation-v1", "revision": REV, "declared_profile": "full-ci",
        "passing_report": True, "scope": "synthetic receipt", "suites": suites,
        "total_tests": total, "total_passed": passed, "total_skipped": skips,
    }))
    selection = tmp_path / "selection.json"
    profile_rows = {
        k: junit_identity_summary(p) | {"selection_file_sha256": "b" * 64}
        for k, p in (("unit", unit), ("leakage", leakage))
    }
    ssha = write_json(selection, sealed({
        "schema": "quantai-selection-reconciliation-v1", "revision": REV,
        "validation_receipt_sha256": vsha, "profiles": profile_rows, "total_reported": total,
        "passed": passed, "skipped": skips, "selection_matches_junit": True, "scope": "synthetic",
    }))
    def run(platform="win32", **overrides):
        kwargs = {"expected_validation_sha256": vsha, "expected_selection_sha256": ssha, "platform": platform}
        return admit_skips(val, selection, unit, leakage, **(kwargs | overrides))
    return run, val, selection, unit


def approved(key):
    return key, POLICY[key][0], "pytest.skip"


def test_windows_and_node_optional_categories(tmp_path):
    run, _, _, _ = fixture(tmp_path, [approved(WIN), approved(NODE)])
    result = run()
    assert result["admitted_skips"] == 2 and result["passed"] == 26
    assert result["skip_category_counts"] == {"optional-node-parity": 1, "windows-symlink-privilege": 1}
    assert "private path" not in json.dumps(result) and "test_links" not in json.dumps(result)
    assert run() == result
    with pytest.raises(ValueError, match="unapproved"):
        run("linux")


def test_no_skips_and_optional_linux(tmp_path):
    run, *_ = fixture(tmp_path, [(("tests.test_common", "test_ok"), None, "pytest.skip")])
    assert run("linux")["admitted_skips"] == 0
    run, *_ = fixture(tmp_path, [approved(NODE)])
    assert run("linux")["skip_category_counts"] == {"optional-node-parity": 1}


@pytest.mark.parametrize("row", [
    (("tests.test_other", "test_ok"), POLICY[NODE][0], "pytest.skip"),
    (NODE, "unrelated failure", "pytest.skip"),
    (NODE, POLICY[NODE][0], "xfail"),
    (("tests.test_extension_runtime_compatibility", "test_exact_blob_extraction_of_local_head"),
     "local Git object store unavailable", "pytest.skip"),
    (("tests.test_data", "test_manifest_records_synthetic_datasets"),
     "data/manifest.yaml not built", "pytest.skip"),
])
def test_unknown_skip_denied(tmp_path, row):
    run, *_ = fixture(tmp_path, [row])
    with pytest.raises(ValueError, match="unapproved"):
        run()


def test_leakage_skip_denied(tmp_path):
    run, *_ = fixture(tmp_path, [approved(NODE)], leakage_skip=True)
    with pytest.raises(ValueError, match="mandatory leakage"):
        run()


def test_independent_pins_and_xml_mutation(tmp_path):
    run, _, _, unit = fixture(tmp_path, [approved(NODE)])
    with pytest.raises(ValueError, match="pinned"):
        run(expected_selection_sha256="0" * 64)
    unit.write_bytes(unit.read_bytes().replace(b"private path", b"private text"))
    with pytest.raises(ValueError, match="JUnit bytes"):
        run()


def test_resealed_selection_identity_substitution_denied(tmp_path):
    run, _, selection, _ = fixture(tmp_path, [approved(NODE)])
    altered = json.loads(selection.read_text(encoding="utf-8"))
    altered.pop("content_sha256")
    altered["profiles"]["unit"]["identity_sha256"] = "0" * 64
    sha = write_json(selection, sealed(altered))
    with pytest.raises(ValueError, match="reconciled selection"):
        run(expected_selection_sha256=sha)


def test_new_archive_symlink_skip_only_on_windows(tmp_path):
    key = ("tests.test_extension_result_archive", "test_symlink_entry_refused")
    run, *_ = fixture(tmp_path, [approved(key)])
    assert run("win32")["skip_category_counts"] == {"windows-symlink-privilege": 1}
    with pytest.raises(ValueError, match="unapproved"):
        run("linux")
