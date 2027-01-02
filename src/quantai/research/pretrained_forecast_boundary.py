"""Candidate identity preflight and generated quantile-scoring witness, Q138.

Does not download or import a network model, execute weights, access
an account, certify training overlap/rights, or produce real forecasts.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import timedelta
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

from quantai.data.security_master import _fraction, _id, _json, _keys, _text, _utc
from quantai.paper.journal import read_bounded
from quantai.research.sec_fundamentals_admission import exact_json

CANDIDATE = "amazon/chronos-bolt-tiny"
REVISION = "f6ff2d2ba9168d498c015bc8dd07e3b395b31b3f"
PUBLISHER_WEIGHT_SHA256 = "75068728d376d2bec670379eeef4bfb4d24c0cfe24d957451f8d19b447030a32"
WEIGHTS_CAP = 40 * 1024 * 1024
CONFIG_CAP = 32 * 1024
CONTEXT_LENGTH = 128
QUANTILES = (F(1, 10), F(1, 2), F(9, 10))


def q(x):
    return _fraction(F(x))


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _pin(raw, expected):
    if type(expected) is not str or not re.fullmatch(r"[0-9a-f]{64}", expected) or _sha(raw) != expected:
        raise ValueError("independently pinned local identity mismatch")


def _config(raw):
    config = exact_json(raw)
    if (
        not isinstance(config, dict)
        or config.get("architectures") != ["ChronosBoltModelForForecasting"]
        or config.get("chronos_pipeline_class") != "ChronosBoltPipeline"
        or "auto_map" in config
    ):
        raise ValueError("expected fixed local Chronos-Bolt architecture, no remote auto_map")
    c = config.get("chronos_config")
    if (
        not isinstance(c, dict)
        or c.get("context_length") != 2048
        or c.get("input_patch_size") != 16
        or c.get("input_patch_stride") != 16
        or c.get("prediction_length") != 64
        or c.get("use_reg_token") is not True
        or not isinstance(c.get("quantiles"), list)
        or any(type(x) not in (int, Decimal) for x in c["quantiles"])
        or [F(x) for x in c["quantiles"]] != [F(k, 10) for k in range(1, 10)]
    ):
        raise ValueError("candidate config does not match reviewed publisher metadata")
    return {
        "architecture": "ChronosBoltModelForForecasting",
        "model_context_capacity": 2048,
        "model_prediction_capacity": 64,
        "native_quantile_count": 9,
        "separate_text_tokenizer": False,
    }


def preflight(root: Path, expected_manifest_sha256: str):
    """Check local bytes, not inference, authorization authenticity or training provenance."""
    raw = read_bounded(root / "candidate.json", CONFIG_CAP)
    _pin(raw, expected_manifest_sha256)
    d = _json(raw)
    _keys(
        d,
        "schema classification repository revision license publisher_weight_sha256 config_sha256 "
        "runtime_inventory_sha256 candidate_approval_ref private_data_rights_ref training_overlap_review_ref "
        "training_overlap_status",
    )
    if (
        d["schema"] != "quantai-local-pretrained-candidate-v1"
        or d["classification"] != "caller_authorized_private_candidate_unverified"
        or d["repository"] != CANDIDATE
        or d["revision"] != REVISION
        or d["license"] != "Apache-2.0"
        or d["publisher_weight_sha256"] != PUBLISHER_WEIGHT_SHA256
    ):
        raise ValueError("specific reviewed candidate/revision/publisher pointer required")
    _text(d["candidate_approval_ref"], "caller-declared approved candidate reference", 256)
    _text(d["private_data_rights_ref"], "caller-declared private data rights reference", 256)
    if d["training_overlap_status"] not in ("unknown", "caller_declared_independently_reviewed"):
        raise ValueError("explicit training-overlap disposition required")
    if d["training_overlap_status"] == "unknown":
        if d["training_overlap_review_ref"] is not None:
            raise ValueError("unknown overlap cannot carry a review attestation")
    else:
        _text(d["training_overlap_review_ref"], "caller-declared overlap review reference", 256)
    # Do not load/deserialize weights: verify bytes only. Local config
    # and environment inventory have separately retained caller pins.
    weights = read_bounded(root / "model.safetensors", WEIGHTS_CAP)
    _pin(weights, PUBLISHER_WEIGHT_SHA256)
    config = read_bounded(root / "config.json", CONFIG_CAP)
    _pin(config, d["config_sha256"])
    features = _config(config)
    runtime = read_bounded(root / "runtime-inventory.json", CONFIG_CAP)
    _pin(runtime, d["runtime_inventory_sha256"])
    inventory = _json(runtime)
    _keys(inventory, "mode device execution_network python_version preprocessing_source_sha256 dependencies")
    if (
        inventory["mode"] != "local_only_zero_shot"
        or inventory["device"] != "cpu"
        or inventory["execution_network"] != "disabled"
    ):
        raise ValueError("fixed local CPU/offline only declared runtime required")
    _text(inventory["python_version"], "declared local Python version")
    if not isinstance(inventory["preprocessing_source_sha256"], str) or not re.fullmatch(
        r"[0-9a-f]{64}", inventory["preprocessing_source_sha256"]
    ):
        raise ValueError("declared pinned preprocessing identity required")
    deps = inventory["dependencies"]
    if type(deps) is not list or not 1 <= len(deps) <= 64:
        raise ValueError("explicit bounded local dependency inventory required")
    names = set()
    for row in deps:
        _keys(row, "package version artifact_sha256")
        name = _id(row["package"], "dependency name")
        if name in names or not re.fullmatch(r"[0-9a-f]{64}", str(row["artifact_sha256"])):
            raise ValueError("unique pinned dependency artifact required")
        names.add(name)
        _text(row["version"], "dependency version")
    if not {"chronos-forecasting", "torch", "transformers"} <= names:
        raise ValueError("required candidate runtime dependency identities")
    body = {
        "schema": "quantai-local-pretrained-candidate-preflight-v1",
        "candidate": CANDIDATE,
        "revision": REVISION,
        "manifest_sha256": _sha(raw),
        "local_weight_sha256": _sha(weights),
        "local_weight_byte_count": len(weights),
        "local_config_sha256": _sha(config),
        "declared_runtime_inventory_sha256": _sha(runtime),
        **features,
        "caller_declared_training_overlap_status": d["training_overlap_status"],
        "status": "local_weight_bytes_equal_publisher_pointer_config_and_declared_inventory_match",
        "actual_runtime_installed_verified": False,
        "approval_or_rights_independently_verified": False,
        "training_overlap_independently_verified": False,
        "model_executed": False,
        "actual_prediction_validated": False,
        "future_evaluation_status": "withheld_until_independent_approval_overlap_source_and_as_issued_study_gates",
    }
    body["receipt_sha256"] = _sha(json.dumps(body, sort_keys=True, separators=(",", ":")).encode())
    return body


def _integer(x):
    if type(x) is not int or not -10000 <= x <= 10000:
        raise ValueError("bounded generated integer bp value required")
    return x


def _inverse_ecdf(values, a):
    target = len(values) * a
    index = (target.numerator + target.denominator - 1) // target.denominator - 1
    return F(sorted(values)[index])


def _pinball(qv, real, alpha):
    error = real - qv
    return max(alpha * error, (alpha - 1) * error)


def mock_comparison(raw: bytes):
    """Generated scoring mechanics, never Chronos predictions or actual inference."""
    d = _json(raw)
    _keys(d, "schema classification freeze_utc report_utc issue_ids rows")
    if (
        d["schema"] != "quantai-generated-pretrained-scoring-witness-v1"
        or d["classification"] != "generated_mock_not_pretrained_model"
    ):
        raise ValueError("generated mock predictions only; real model outputs not admitted here")
    freeze, report = _utc(d["freeze_utc"]), _utc(d["report_utc"])
    if freeze >= report:
        raise ValueError("freeze must precede report")
    rows = d["rows"]
    if type(rows) is not list or not 2 <= len(rows) <= 32 or d["issue_ids"] != [r.get("id") for r in rows]:
        raise ValueError("fixed bounded issue roster")
    seen = set()
    previous_target_end = None
    scored = {k: [] for k in ("generated_mock", "zero_degenerate", "prior_empirical_quantiles")}
    context_pins = []
    prior_observations = {}
    for row in rows:
        _keys(
            row,
            "id issue_utc prediction_recorded_utc target_start_utc target_end_utc "
            "label_observed_utc realized_return_bp context context_sha256 mock_quantiles_bp",
        )
        ident = _id(row["id"], "issue")
        issue, recorded, start, end, obs = (
            _utc(row[k])
            for k in (
                "issue_utc",
                "prediction_recorded_utc",
                "target_start_utc",
                "target_end_utc",
                "label_observed_utc",
            )
        )
        if (
            ident in seen
            or issue < freeze
            or not issue <= recorded < start
            or end - start != timedelta(days=1)
            or not end <= obs < report
            or start - issue != timedelta(days=1)
            or (previous_target_end is not None and issue <= previous_target_end)
        ):
            raise ValueError(
                "fixed one-day generated horizon, prior prediction and nonoverlapping issue clocks required"
            )
        seen.add(ident)
        previous_target_end = end
        context = row["context"]
        if type(context) is not list or len(context) != CONTEXT_LENGTH:
            raise ValueError("fixed 128-observation context required")
        _pin(json.dumps(context, sort_keys=True, separators=(",", ":")).encode(), row["context_sha256"])
        context_pins.append(row["context_sha256"])
        values = []
        for j, c in enumerate(context):
            _keys(c, "end_utc observed_utc return_bp")
            ce, co = _utc(c["end_utc"]), _utc(c["observed_utc"])
            if ce != issue - timedelta(days=CONTEXT_LENGTH - j) or not ce <= co < issue:
                raise ValueError("strictly prior complete fixed daily generated context")
            value = _integer(c["return_bp"])
            if ce in prior_observations and prior_observations[ce] != (co, value):
                raise ValueError("inconsistent repeated prior context or earlier realized target")
            prior_observations[ce] = (co, value)
            values.append(value)
        quant = row["mock_quantiles_bp"]
        if type(quant) is not list or len(quant) != 3:
            raise ValueError("fixed mock 10/50/90 quantiles required")
        mock = [F(_integer(x)) for x in quant]
        if mock != sorted(mock):
            raise ValueError("crossed quantile output not repaired")
        real = F(_integer(row["realized_return_bp"]))
        if end in prior_observations and prior_observations[end] != (obs, int(real)):
            raise ValueError("inconsistent repeated realized target")
        prior_observations[end] = (obs, int(real))
        candidates = {
            "generated_mock": mock,
            "zero_degenerate": [F(0)] * 3,
            "prior_empirical_quantiles": [_inverse_ecdf(values, k) for k in QUANTILES],
        }
        for name, forecast in candidates.items():
            losses = [_pinball(pred, real, alpha) for pred, alpha in zip(forecast, QUANTILES, strict=True)]
            scored[name].append(
                {
                    "id": ident,
                    "realized_return_bp": q(real),
                    "quantiles_bp": [q(v) for v in forecast],
                    "pinball_by_quantile_bp": [q(v) for v in losses],
                    "median_absolute_error_bp": q(abs(real - forecast[1])),
                    "strict_inside_10_90": forecast[0] < real < forecast[2],
                    "inclusive_inside_10_90": forecast[0] <= real <= forecast[2],
                }
            )
    results = {}
    for name, rows in scored.items():
        n = len(rows)
        mean = [q(sum(F(**x["pinball_by_quantile_bp"][k]) for x in rows) / n) for k in range(3)]
        results[name] = {
            "count": n,
            "mean_pinball_by_quantile_bp": mean,
            "median_mae_bp": q(sum(F(**x["median_absolute_error_bp"]) for x in rows) / n),
            "strict_inside_count": sum(x["strict_inside_10_90"] for x in rows),
            "inclusive_inside_count": sum(x["inclusive_inside_10_90"] for x in rows),
            "rows": rows,
        }
    body = {
        "schema": "quantai-generated-pretrained-scoring-report-v1",
        "input_sha256": _sha(raw),
        "scope": "Generated mock forecasts ONLY; no Chronos weights loaded and no real candidate result.",
        "candidate_planned_only": CANDIDATE,
        "candidate_revision": REVISION,
        "horizon_days_generated": 1,
        "context_length": CONTEXT_LENGTH,
        "quantiles": [q(k) for k in QUANTILES],
        "issue_ids": d["issue_ids"],
        "context_sha256s": context_pins,
        "model_results": results,
        "actual_pretrained_comparison_completed": False,
        "actual_economic_utility_completed": False,
    }
    body["receipt_sha256"] = _sha(json.dumps(body, sort_keys=True, separators=(",", ":")).encode())
    return body
