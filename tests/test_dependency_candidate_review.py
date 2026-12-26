"""No-cost candidate review tests; synthetic metadata and baseline-only compatibility."""
from pathlib import Path

import pytest

from quantai.paper.model import canonical
from quantai.research import dependency_candidate_review as candidate
from quantai.research.lightgbm_model_boundary import inspect_checkout, inspect_source
from quantai.research.validation_change_control import digest

ROOT = Path(__file__).resolve().parents[1]


def metadata(pkg, version, wheel=None):
    return canonical({"info": {"name": pkg, "version": version, "requires_python": ">=3.10"},
                      "urls": [wheel] if wheel else []})


def fake_wheel():
    return {
        "filename": candidate.EXACT_WHEEL, "url": "https://files.pythonhosted.org/packages/test/"+candidate.EXACT_WHEEL,
        "packagetype": "bdist_wheel", "yanked": False, "size": 7000000,
        "requires_python": ">=3.10", "digests": {"sha256": "a"*64},
    }


def generated_review(tmp_path, status=404, payload=b'{"message":"Not Found"}'):
    repo = tmp_path/"repo"
    repo.mkdir()
    project = b'[project]\ndependencies=["matplotlib>=3.8","lightgbm>=4.3"]\n'
    lock = b"matplotlib==3.11.2\nlightgbm==4.7.0\npillow==13.0.0\n"
    (repo/"pyproject.toml").write_bytes(project)
    (repo/"requirements.lock").write_bytes(lock)
    captures = tmp_path/"captures"
    captures.mkdir()
    records = []
    for key, code, data in (
        ("pillow-candidate", status, payload), ("pillow-baseline", 200, metadata("pillow", "13.0.0")),
        ("lightgbm-current", 200, metadata("lightgbm", "4.7.0")),
    ):
        (captures/(key+".json")).write_bytes(data)
        records.append({"id": key, "url": candidate.ENDPOINTS[key], "status": code, "bytes": len(data),
                        "sha256": digest(data), "observed_utc": "2026-12-26T08:59:32+00:00"})
    raw = canonical({"schema": candidate.CAPTURE, "records": records}) + b"\n"
    path = captures/"capture.json"
    path.write_bytes(raw)
    return repo, digest(project), digest(lock), path, digest(raw)


def test_unreleased_candidate_no_install_or_runtime_claim(tmp_path):
    args = generated_review(tmp_path)
    result = candidate.review(*args)
    assert result["pillow"]["status"] == "candidate_not_found_at_official_registry_capture"
    assert result["pillow"]["compatible_wheel_sha256"] is None
    assert not result["pillow"]["candidate_runtime_tested"]
    assert not result["authorization"]["lock_update"]
    assert not result["declared_dependencies"]["pillow"]["declared_direct_runtime"]
    assert result["declared_dependencies"]["lightgbm"]["declared_direct_runtime"]
    assert result == candidate.review(*args)


def test_future_compatible_metadata_still_not_tested(tmp_path):
    args = generated_review(tmp_path, 200, metadata("pillow", "13.1.0", fake_wheel()))
    result = candidate.review(*args)
    assert result["pillow"]["status"] == "compatible_wheel_metadata_only_requires_isolated_testing"
    assert result["pillow"]["compatible_wheel_sha256"] == "a"*64
    assert not result["pillow"]["candidate_downloaded"] and not result["pillow"]["candidate_runtime_tested"]


def test_200_without_exact_wheel_not_admitted(tmp_path):
    args = generated_review(tmp_path, 200, metadata("pillow", "13.1.0"))
    assert candidate.review(*args)["pillow"]["status"] == "release_found_but_exact_wheel_not_found"


@pytest.mark.parametrize("key,value", [
    ("url", "https://example.com/pillow.whl"), ("size", 100*1024*1024),
    ("yanked", True), ("requires_python", ">=3.13"), ("packagetype", "sdist"),
])
def test_future_wheel_guard(tmp_path, key, value):
    wheel = {**fake_wheel(), key: value}
    args = generated_review(tmp_path, 200, metadata("pillow", "13.1.0", wheel))
    with pytest.raises(ValueError):
        candidate.review(*args)


def test_registry_failure_not_unreleased_proof(tmp_path):
    args = generated_review(tmp_path, 403, b'{"message":"Forbidden"}')
    assert candidate.review(*args)["pillow"]["status"] == "registry_review_withheld"


def test_pin_or_changed_lock_refused(tmp_path):
    args = generated_review(tmp_path)
    with pytest.raises(ValueError):
        candidate.review(*args[:-1], "0"*64)
    (args[0]/"requirements.lock").write_bytes(b"pillow==13.1.0\n")
    with pytest.raises(ValueError):
        candidate.review(*args)


def test_changed_capture_payload_refused(tmp_path):
    args = generated_review(tmp_path)
    (args[3].parent/"pillow-candidate.json").write_bytes(b'{"message":"Forged"}')
    with pytest.raises(ValueError):
        candidate.review(*args)


def test_registry_response_identity_refused(tmp_path):
    args = generated_review(tmp_path, 200, metadata("other", "13.1.0", fake_wheel()))
    with pytest.raises(ValueError):
        candidate.review(*args)


@pytest.mark.parametrize("source,expected", [
    ("import lightgbm as lgb", "unreviewed_lightgbm_import"),
    ("from lightgbm import Booster", "unreviewed_lightgbm_import"),
    ("thing.Booster(model_file='sample')", "model_artifact_loader_pattern"),
    ("thing.predict(x,pred_contrib=True)", "model_or_contribution_keyword_pattern"),
    ("thing.fit(x,y,init_model='sample')", "model_or_contribution_keyword_pattern"),
    ("importlib.import_module('lightgbm')", "dynamic_lightgbm_import_pattern"),
    ("getattr(model,'model_from_string')", "dynamic_model_loader_pattern"),
])
def test_future_external_model_or_shap_patterns_require_review(source, expected):
    assert expected in inspect_source("src/quantai/new_feature.py", source)


def test_existing_scoped_lightgbm_boundary():
    report = inspect_checkout(ROOT)
    assert report["findings"] == []
    assert report["reviewed_training_callsites"] == [
        "src/quantai/backtest/models.py", "src/quantai/btcx/models.py",
    ]
    assert report["vulnerability_reachability_proven"] is False


def baseline_probe():
    """Generated plot and training-only inference smoke; not candidate test."""
    import importlib.metadata as md
    import io

    import numpy as np
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from PIL import Image

    from quantai.backtest.models import LGBMRegressor
    from quantai.btcx.data import BtcxGraph
    from quantai.btcx.models import train_node_model

    fig = Figure(figsize=(2, 1), dpi=80)
    FigureCanvasAgg(fig)
    axes = fig.subplots()
    axes.plot([0, 1, 2], [0.1, 0.2, 0.1])
    out = io.BytesIO()
    fig.savefig(out, format="png", dpi=80)
    png = out.getvalue()
    with Image.open(io.BytesIO(png)) as image:
        image.load()
        assert image.size == (160, 80) and image.format == "PNG"
    data = np.arange(96, dtype=float).reshape(32, 3)
    labels = np.sin(np.arange(32, dtype=float))
    regressor = LGBMRegressor(num_leaves=4, min_child_samples=2, n_estimators=5).fit(data, labels)
    predicted = regressor.predict(data[0:4])
    assert predicted.shape == (4,) and np.isfinite(predicted).all()
    graph = BtcxGraph(tx_id=np.arange(40), step=np.array([1]*32+[35]*8),
                      features=np.arange(80, dtype=np.float32).reshape(40, 2), labels=np.arange(40)%2,
                      edges=np.empty((0, 2), dtype=np.int64))
    idx, probability = train_node_model("lightgbm", graph)
    assert idx.tolist() == list(range(32, 40))
    assert probability.shape == (8,) and np.isfinite(probability).all() and ((0 <= probability)&(probability <= 1)).all()
    return {
        "scope": "existing_installed_baseline_generated_smoke_only",
        "versions": {name: md.version(name) for name in ("Pillow", "matplotlib", "lightgbm")},
        "png_dimensions": [160, 80], "generated_png_decoded": True,
        "generated_regression_prediction_count": len(predicted),
        "generated_classification_probability_count": len(probability),
        "external_model_loaded": False, "shap_prediction_called": False,
        "candidate_runtime_tested": False, "security_clearance": False,
    }


def test_existing_baseline_generated_compatibility_smoke(tmp_path, monkeypatch):
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path))
    report = baseline_probe()
    assert report["generated_png_decoded"] and not report["candidate_runtime_tested"]
