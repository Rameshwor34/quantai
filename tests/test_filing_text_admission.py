"""Generated filing source pins, chronology and exact feature evaluation."""

import copy
import json
import subprocess
import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

from quantai.research.filing_text_admission import audit, digest, feature, project
from scripts.audit_filing_text_admission import make_generated

ROOT = Path(__file__).parents[1]


@pytest.fixture
def fixture(tmp_path):
    root = tmp_path / "generated"
    pin = make_generated(root)
    return root, json.loads((root / "manifest.json").read_bytes()), pin


def write(root, doc):
    raw = (json.dumps(doc, sort_keys=True, indent=2) + "\n").encode()
    (root / "manifest.json").write_bytes(raw)
    return digest(raw)


def run(root, doc):
    return audit(root, write(root, doc))


def f(v):
    return F(**v)


def rewrite_metadata(root, row, mutate):
    path = root / f"metadata-{row['accession']}.json"
    obj = json.loads(path.read_bytes())
    mutate(obj)
    data = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    path.write_bytes(data)
    row.update(metadata_sha256=digest(data), metadata_bytes=len(data))


def test_text_projection_and_negation():
    text = project(
        b"<html><body>Growth. Not growth. no loss; uncertainty. <script>Growth default</script><style>risk</style></body></html>",
        "a.htm",
    )
    assert text == "Growth. Not growth. no loss; uncertainty."
    stats = feature(text)
    assert stats["token_count"] == 6
    assert stats["positive_count"] == 2 and stats["negative_count"] == 2
    assert f(stats["net_lexical_score_per_100_words"]) == 0
    assert feature("no one two three risk")["negative_count"] == 1
    assert feature("no one two risk")["positive_count"] == 1
    with pytest.raises(ValueError):
        project(b"<script>growth", "a.html")
    with pytest.raises(ValueError):
        feature("123")


def test_native_source_binding_and_generated_negative_results(fixture):
    root, doc, pin = fixture
    r = audit(root, pin)
    assert r["classification"] == "generated_fixture"
    assert [q["selected_accession"] for q in r["queries"]] == [x["accession"] for x in doc["filings"]]
    assert all(q["selected_available_utc"] < q["issue_utc"] for q in r["queries"])
    assert r["queries"][0]["feature"]["token_count"] == 7
    e = r["generated_evaluation"]
    assert e["status"] == "generated_fixed_prior_forecast_error_comparison"
    assert len(e["fit_ids"]) == 8 and len(e["later_ids"]) == 5
    m = e["model_results"]
    assert f(m["numeric_plus_text"]["later_mse_bp2"]) > f(m["numeric_only"]["later_mse_bp2"])
    assert f(m["numeric_plus_text"]["later_mse_bp2"]) > f(
        m["numeric_plus_prior_issue_text_placebo"]["later_mse_bp2"]
    )
    assert e["economic_utility_status"] == "not_evaluated_no_real_market_costs_or_execution"
    rendered = json.dumps(r)
    assert "Fictional growth continued" not in rendered and "<script>" not in rendered
    for v in m.values():
        assert [x["query_id"] for x in v["later_rows"]] == e["later_ids"]


def test_later_target_changes_scores_not_frozen_coefficients(fixture):
    root, d, pin = fixture
    a = audit(root, pin)["generated_evaluation"]["model_results"]
    d["generated_evaluation"]["rows"][-1]["target_bp"] = -900
    b = run(root, d)["generated_evaluation"]["model_results"]
    for k in a:
        assert a[k]["fixed_prior_coefficients_bp"] == b[k]["fixed_prior_coefficients_bp"]
        assert [r["prediction_bp"] for r in a[k]["later_rows"]] == [
            r["prediction_bp"] for r in b[k]["later_rows"]
        ]
        assert a[k]["later_mse_bp2"] != b[k]["later_mse_bp2"]


def test_independent_one_predictor_ridge_and_prior_mean(fixture):
    root, d, pin = fixture
    r = audit(root, pin)["generated_evaluation"]["model_results"]
    fit = d["generated_evaluation"]["rows"][1:9]
    x = [F(row["baseline_bp"], 100) for row in fit]
    y = [F(row["target_bp"]) for row in fit]
    n = len(x)
    xb = sum(x) / n
    yb = sum(y) / n
    slope = sum((a - xb) * (b - yb) for a, b in zip(x, y, strict=True)) / (
        sum((a - xb) ** 2 for a in x) + F(n, 10)
    )
    intercept = yb - slope * xb
    assert [f(x) for x in r["numeric_only"]["fixed_prior_coefficients_bp"]] == [intercept, slope]
    assert f(r["prior_mean"]["fixed_prior_coefficients_bp"][0]) == yb


def test_late_capture_uses_prior_not_future_and_missing_seed_withholds(fixture):
    root, d, _ = fixture
    # First query at strict equality to acceptance+24h: unavailable.
    q = d["queries"][0]
    q["issue_utc"] = "2025-01-02T15:00:00Z"
    d["generated_evaluation"]["rows"][0]["baseline_observed_utc"] = "2025-01-02T14:00:00Z"
    r = run(root, d)
    assert r["queries"][0]["selected_accession"] is None
    assert r["generated_evaluation"]["status"] == "withheld_incomplete_fixed_text_or_lag_support"
    # For separate feature query, later document known strictly after issue.
    d["generated_evaluation"] = None
    d["filings"][1]["document_captured_utc"] = "2025-01-12T15:00:00Z"
    r = run(root, d)
    assert r["queries"][1]["selected_accession"] == d["filings"][0]["accession"]


def test_stale_source_and_conflicting_same_time(fixture):
    root, d, _ = fixture
    d["generated_evaluation"] = None
    d["queries"] = [{"query_id": "old", "issue_utc": "2026-01-01T00:00:00Z", "section_id": "Item 2.02"}]
    assert run(root, d)["queries"][0]["selected_accession"] is None
    # Two distinct accessions with same most recent accepted clock remain tied.
    d["queries"] = [{"query_id": "tie", "issue_utc": "2025-01-10T15:00:00Z", "section_id": "Item 2.02"}]
    row = d["filings"][0]
    rewrite_metadata(
        root,
        row,
        lambda x: x["filings"]["recent"].update(
            filingDate=["2025-01-08"], acceptanceDateTime=["2025-01-08T15:00:00Z"]
        ),
    )
    row["metadata_captured_utc"] = "2025-01-08T18:00:00Z"
    row["document_captured_utc"] = "2025-01-08T19:00:00Z"
    assert run(root, d)["queries"][0]["selected_accession"] is None


def test_private_mode_feature_only_no_economic_evaluation(fixture):
    root, d, _ = fixture
    d.update(
        classification="caller_authorized_private_unverified_text",
        rights_scope="caller_declared_private_research_only",
        approval_ref="explicit local fictional test permission",
    )
    with pytest.raises(ValueError, match="features only"):
        run(root, d)
    d["generated_evaluation"] = None
    r = run(root, d)
    assert r["generated_evaluation"] is None
    assert "not independently certified" in r["scope"]
    d["approval_ref"] = None
    with pytest.raises(ValueError):
        run(root, d)


@pytest.mark.parametrize(
    "mutation",
    [
        "source_pin",
        "metadata_pin",
        "projection_pin",
        "wrong_url",
        "wrong_issuer",
        "wrong_primary",
        "wrong_form",
        "bad_section",
        "wrong_boundary",
        "short_section",
        "duplicate_accession",
        "wrong_rights",
        "late_fit_label",
        "late_baseline",
        "bad_roster",
        "overlap",
        "mixed_section",
    ],
)
def test_fail_closed_for_malformed_evidence(fixture, mutation):
    root, d, _ = fixture
    row = d["filings"][0]
    if mutation == "source_pin":
        (root / f"document-{row['accession']}.bin").write_bytes(b"wrong")
    elif mutation == "metadata_pin":
        (root / f"metadata-{row['accession']}.json").write_bytes(b"{}")
    elif mutation == "projection_pin":
        row["projection_sha256"] = "0" * 64
    elif mutation == "wrong_url":
        row["source_url"] = "https://example.invalid/filing"
    elif mutation == "wrong_issuer":
        rewrite_metadata(root, row, lambda x: x.update(cik="0000000012"))
    elif mutation == "wrong_primary":
        rewrite_metadata(root, row, lambda x: x["filings"]["recent"].update(primaryDocument=["other.htm"]))
    elif mutation == "wrong_form":
        rewrite_metadata(root, row, lambda x: x["filings"]["recent"].update(form=["10-Q"]))
    elif mutation == "bad_section":
        row["section_id"] = "Item 1A"
    elif mutation == "wrong_boundary":
        row["section_start"] = 1
    elif mutation == "short_section":
        row["section_end"] = row["section_start"] + len(row["section_id"])
    elif mutation == "duplicate_accession":
        d["filings"].append(copy.deepcopy(row))
    elif mutation == "wrong_rights":
        d["rights_scope"] = "unknown"
    elif mutation == "late_fit_label":
        d["generated_evaluation"]["rows"][2]["target_observed_utc"] = d["generated_evaluation"][
            "fit_freeze_utc"
        ]
    elif mutation == "late_baseline":
        d["generated_evaluation"]["rows"][2]["baseline_observed_utc"] = d["queries"][2]["issue_utc"]
    elif mutation == "bad_roster":
        d["generated_evaluation"]["fit_ids"].pop()
    elif mutation == "overlap":
        d["generated_evaluation"]["rows"][2]["target_end_utc"] = d["queries"][3]["issue_utc"]
        d["generated_evaluation"]["rows"][2]["target_observed_utc"] = d["queries"][3]["issue_utc"]
    else:
        d["queries"][2]["section_id"] = "Item 1A"
    with pytest.raises((ValueError, UnicodeError)):
        run(root, d)


def test_exact_manifest_pin_and_repeat_cli(fixture):
    root, doc, pin = fixture
    with pytest.raises(ValueError, match="source SHA"):
        audit(root, "0" * 64)
    cmd = [
        sys.executable,
        "-I", "-B",
        str(ROOT / "scripts/audit_filing_text_admission.py"),
        "--source-dir",
        str(root),
        "--expected-manifest-sha256",
        pin,
    ]
    a = subprocess.check_output(cmd)
    b = subprocess.check_output(cmd)
    assert a == b
    x = json.loads(a)
    sha = x.pop("receipt_sha256")
    assert digest(json.dumps(x, sort_keys=True, separators=(",", ":")).encode()) == sha
    with pytest.raises(FileExistsError):
        make_generated(root)


def test_generated_10k_section_identity(fixture):
    root, d, _ = fixture
    row = d["filings"][0]
    rewrite_metadata(root, row, lambda x: x["filings"]["recent"].update(form=["10-K"]))
    source = (
        b"<h2>Item 1A</h2><p>Fictional risk and uncertainty.</p><h2>Item 1B</h2><p>Fictional closing.</p>"
    )
    (root / f"document-{row['accession']}.bin").write_bytes(source)
    norm = project(source, row["primary_document"])
    row.update(
        document_sha256=digest(source),
        document_bytes=len(source),
        projection_sha256=digest(norm.encode()),
        section_id="Item 1A",
        section_end=norm.index("Item 1B"),
        following_heading="Item 1B",
    )
    d["queries"] = [{"query_id": "annual", "issue_utc": "2025-01-03T15:00:00Z", "section_id": "Item 1A"}]
    d["generated_evaluation"] = None
    r = run(root, d)["queries"][0]
    assert r["selected_accession"] == row["accession"]
    assert r["feature"]["negative_count"] == 2


def test_later_document_perturbation_never_changes_prior_fit(fixture):
    root, d, pin = fixture
    before = audit(root, pin)
    row = d["filings"][-1]
    source = b"<h2>Item 2.02</h2><p>Fictional severe loss risk default impairment.</p><h2>Item 9.01</h2><p>Fictional exhibit.</p>"
    (root / f"document-{row['accession']}.bin").write_bytes(source)
    norm = project(source, row["primary_document"])
    row.update(
        document_sha256=digest(source),
        document_bytes=len(source),
        projection_sha256=digest(norm.encode()),
        section_end=norm.index("Item 9.01"),
    )
    after = run(root, d)
    assert before["queries"][:-1] == after["queries"][:-1]
    assert before["queries"][-1]["feature"] != after["queries"][-1]["feature"]
    for k, m in before["generated_evaluation"]["model_results"].items():
        other = after["generated_evaluation"]["model_results"][k]
        assert m["fixed_prior_coefficients_bp"] == other["fixed_prior_coefficients_bp"]
        assert m["later_rows"][:-1] == other["later_rows"][:-1]
