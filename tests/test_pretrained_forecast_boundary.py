"""Model-specific identity and deliberately generated mock scoring mechanics."""

import hashlib
import json
from fractions import Fraction as F

import pytest

from quantai.research import pretrained_forecast_boundary as m
from scripts.audit_pretrained_forecast_boundary import make_mock


def f(x):
    return F(**x)


def raw(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode()


def context_pin(row):
    row["context_sha256"] = hashlib.sha256(raw(row["context"])).hexdigest()


def test_mock_scores_explicit_not_actual_candidate():
    x = m.mock_comparison(make_mock())
    assert not x["actual_pretrained_comparison_completed"]
    assert not x["actual_economic_utility_completed"]
    models = x["model_results"]
    assert f(models["generated_mock"]["median_mae_bp"]) == F(165, 2)
    assert f(models["prior_empirical_quantiles"]["median_mae_bp"]) == 77
    assert f(models["zero_degenerate"]["median_mae_bp"]) == F(155, 2)
    assert models["generated_mock"]["count"] == 4
    for name, r in models.items():
        assert [v["id"] for v in r["rows"]] == x["issue_ids"]
        assert r["strict_inside_count"] <= r["inclusive_inside_count"] <= 4
        for row in r["rows"]:
            if name == "generated_mock":
                for k, alpha in enumerate(m.QUANTILES):
                    error = f(row["realized_return_bp"]) - f(row["quantiles_bp"][k])
                    assert f(row["pinball_by_quantile_bp"][k]) == max(alpha * error, (alpha - 1) * error)
    assert f(models["generated_mock"]["median_mae_bp"]) > f(
        models["prior_empirical_quantiles"]["median_mae_bp"]
    )


def test_empirical_quantiles_fixed_context_independent():
    d = json.loads(make_mock())
    values = sorted(x["return_bp"] for x in d["rows"][0]["context"])
    exp = [values[12], values[63], values[115]]
    score = m.mock_comparison(raw(d))["model_results"]["prior_empirical_quantiles"]["rows"][0]
    assert [f(x) for x in score["quantiles_bp"]] == exp


@pytest.mark.parametrize(
    "mutation",
    [
        "real_model",
        "crossed",
        "missing_context",
        "context_pin",
        "late_context",
        "late_prediction",
        "wrong_horizon",
        "target_unknown_report",
        "duplicate_id",
        "changed_roster",
        "context_gap",
        "repeated_prior_changed",
        "label_context_conflict",
        "late_freeze",
    ],
)
def test_mock_clock_and_support_fail_closed(mutation):
    d = json.loads(make_mock())
    row = d["rows"][0]
    if mutation == "real_model":
        d["classification"] = "actual_chronos"
    elif mutation == "crossed":
        row["mock_quantiles_bp"] = [30, 0, -5]
    elif mutation == "missing_context":
        row["context"].pop()
    elif mutation == "context_pin":
        row["context"][0]["return_bp"] = 999
    elif mutation == "late_context":
        row["context"][-1]["observed_utc"] = row["issue_utc"]
        context_pin(row)
    elif mutation == "late_prediction":
        row["prediction_recorded_utc"] = row["target_start_utc"]
    elif mutation == "wrong_horizon":
        row["target_end_utc"] = row["target_start_utc"]
    elif mutation == "target_unknown_report":
        row["label_observed_utc"] = d["report_utc"]
    elif mutation == "duplicate_id":
        d["rows"][1]["id"] = row["id"]
        d["issue_ids"][1] = row["id"]
    elif mutation == "changed_roster":
        d["issue_ids"].pop()
    elif mutation == "context_gap":
        row["context"][1]["end_utc"] = row["context"][0]["end_utc"]
        context_pin(row)
    elif mutation == "repeated_prior_changed":
        r = d["rows"][1]
        r["context"][0]["return_bp"] = 900
        context_pin(r)
    elif mutation == "label_context_conflict":
        r = d["rows"][1]
        entry = next(c for c in r["context"] if c["end_utc"] == row["target_end_utc"])
        entry["return_bp"] = 800
        context_pin(r)
    else:
        d["freeze_utc"] = "2026-01-01T00:00:00Z"
    with pytest.raises(ValueError):
        m.mock_comparison(raw(d))


def _fictional_candidate(tmp_path, monkeypatch):
    # This is explicitly a monkeypatched TEST weight identity; never
    # actual publisher bytes, no model execution.
    weights = b"generated test placeholder not a pretrained model"
    config = raw(
        {
            "architectures": ["ChronosBoltModelForForecasting"],
            "chronos_pipeline_class": "ChronosBoltPipeline",
            "chronos_config": {
                "context_length": 2048,
                "input_patch_size": 16,
                "input_patch_stride": 16,
                "prediction_length": 64,
                "quantiles": [k / 10 for k in range(1, 10)],
                "use_reg_token": True,
            },
        }
    )
    runtime = raw(
        {
            "mode": "local_only_zero_shot",
            "device": "cpu",
            "execution_network": "disabled",
            "python_version": "3.12",
            "preprocessing_source_sha256": "a" * 64,
            "dependencies": [
                {"package": k, "version": "test", "artifact_sha256": "b" * 64}
                for k in ("chronos-forecasting", "torch", "transformers")
            ],
        }
    )
    manifest = {
        "schema": "quantai-local-pretrained-candidate-v1",
        "classification": "caller_authorized_private_candidate_unverified",
        "repository": m.CANDIDATE,
        "revision": m.REVISION,
        "license": "Apache-2.0",
        "publisher_weight_sha256": hashlib.sha256(weights).hexdigest(),
        "config_sha256": hashlib.sha256(config).hexdigest(),
        "runtime_inventory_sha256": hashlib.sha256(runtime).hexdigest(),
        "candidate_approval_ref": "generated test only",
        "private_data_rights_ref": "generated test only",
        "training_overlap_review_ref": None,
        "training_overlap_status": "unknown",
    }
    for name, content in (
        ("model.safetensors", weights),
        ("config.json", config),
        ("runtime-inventory.json", runtime),
        ("candidate.json", raw(manifest)),
    ):
        (tmp_path / name).write_bytes(content)
    monkeypatch.setattr(m, "PUBLISHER_WEIGHT_SHA256", hashlib.sha256(weights).hexdigest())
    return manifest


def test_candidate_byte_preflight_never_authenticates_training_or_executes(tmp_path, monkeypatch):
    doc = _fictional_candidate(tmp_path, monkeypatch)
    r = m.preflight(tmp_path, hashlib.sha256(raw(doc)).hexdigest())
    assert r["status"] == "local_weight_bytes_equal_publisher_pointer_config_and_declared_inventory_match"
    assert not r["model_executed"] and not r["actual_prediction_validated"]
    assert not r["approval_or_rights_independently_verified"]
    assert not r["training_overlap_independently_verified"]


@pytest.mark.parametrize(
    "mutation",
    [
        "wrong_rev",
        "changed_weights",
        "changed_config",
        "remote_code",
        "unknown_runtime",
        "missing_approval",
        "changed_manifest",
        "unsupported_config",
    ],
)
def test_preflight_rejects_mismatch(tmp_path, monkeypatch, mutation):
    doc = _fictional_candidate(tmp_path, monkeypatch)
    if mutation == "wrong_rev":
        doc["revision"] = "main"
    elif mutation == "changed_weights":
        (tmp_path / "model.safetensors").write_bytes(b"changed")
    elif mutation == "changed_config":
        (tmp_path / "config.json").write_bytes(b"{}")
    elif mutation in ("remote_code", "unsupported_config"):
        p = tmp_path / "config.json"
        c = json.loads(p.read_bytes())
        if mutation == "remote_code":
            c["auto_map"] = {"AutoModel": "external"}
        else:
            c["chronos_config"]["context_length"] = 32
        p.write_bytes(raw(c))
        doc["config_sha256"] = hashlib.sha256(raw(c)).hexdigest()
    elif mutation == "unknown_runtime":
        p = tmp_path / "runtime-inventory.json"
        c = json.loads(p.read_bytes())
        c["execution_network"] = "enabled"
        p.write_bytes(raw(c))
        doc["runtime_inventory_sha256"] = hashlib.sha256(raw(c)).hexdigest()
    elif mutation == "missing_approval":
        doc["candidate_approval_ref"] = None
    (tmp_path / "candidate.json").write_bytes(raw(doc))
    pin = hashlib.sha256(raw(doc)).hexdigest() if mutation != "changed_manifest" else "0" * 64
    with pytest.raises(ValueError):
        m.preflight(tmp_path, pin)


def test_cli_generated_repeat_and_no_overwrite(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).parents[1] / "scripts/audit_pretrained_forecast_boundary.py"
    target = tmp_path / "mock.json"
    cmd = [sys.executable, "-I", "-B", str(script), "--make-generated-mock", str(target)]
    subprocess.check_output(cmd)
    assert target.read_bytes() == make_mock()
    assert subprocess.run(cmd, capture_output=True).returncode != 0
    score_cmd = [sys.executable, "-I", "-B", str(script), "--mock-input", str(target)]
    a = subprocess.check_output(score_cmd)
    b = subprocess.check_output(score_cmd)
    assert a == b
    r = json.loads(a)
    receipt = r.pop("receipt_sha256")
    assert hashlib.sha256(raw(r)).hexdigest() == receipt
