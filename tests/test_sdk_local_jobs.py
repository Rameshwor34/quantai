"""Generated mixed-family SDK jobs and replay controls."""
import json
from pathlib import Path

import pytest

from quantai import local_validation_sdk as sdk
from quantai import sdk_local_jobs as jobs
from quantai.paper.model import canonical

FIX = Path(__file__).parent / "fixtures"
NAMES = {
    "strategy": "import_preflight_strategy_synthetic.txt",
    "forecast": "external_forecasts_synthetic.txt",
    "portfolio": "private_portfolio_table_native_synthetic.json",
    "fill": "executed_fill_ledger_synthetic.json",
}


def make_case(root):
    root.mkdir(exist_ok=True)
    def local(name, raw):
        (root / name).write_bytes(raw)
        return {"file": name, "sha256": sdk.sha256(raw)}
    sources, metas = {}, {}
    for family, name in NAMES.items():
        ext = name.rsplit(".", 1)[-1]
        sources[family] = local(f"{family}-data.{ext}", (FIX / name).read_bytes())
        metas[family] = local(f"{family}-meta.json", (FIX / f"import_preflight_{family}_metadata_synthetic.json").read_bytes())
    strategy_meta = (root / metas["strategy"]["file"]).read_bytes()
    gross = local("gross-meta.json", strategy_meta.replace(b'"net"', b'"gross"'))
    unknown = local("unknown-rights.json", strategy_meta.replace(b"user_owned_or_authorized", b"unknown_or_not_verified"))
    bad_source = local("malformed.txt", b"PRIVATE_SECRET_INVALID_SOURCE")
    def job(job_id, family, *, mode="preflight_then_native", output="redacted_only", source=None, metadata=None):
        return {"job_id": job_id, "family": family, "mode": mode, "output": output,
                "source": sources[family] if source is None else source,
                "metadata": metas[family] if metadata is None else metadata}
    rows = [
        job("PrivateStrategyName", "strategy"),
        job("RepeatedGross", "strategy", metadata=gross),
        job("ForecastOnly", "forecast"),
        job("PortfolioNativeOptIn", "portfolio", output="private_native_and_redacted"),
        job("FillNative", "fill"),
        job("WrongFamily", "strategy", source=sources["forecast"]),
        job("BadPin", "strategy", source={**sources["strategy"], "sha256": "0"*64}),
        job("Malformed", "strategy", source=bad_source),
        job("PreflightOnly", "forecast", mode="preflight_only"),
        job("RightsUnknown", "strategy", metadata=unknown),
        job("MissingFile", "strategy", source={"file": "missing.txt", "sha256": "1"*64}),
        job("FinalGood", "strategy"),
    ]
    manifest = root / "manifest.json"
    raw = canonical({"schema": jobs.SCHEMA, "jobs": rows}) + b"\n"
    manifest.write_bytes(raw)
    return manifest, sdk.sha256(raw)


@pytest.fixture
def case(tmp_path):
    return make_case(tmp_path / "source")


def result(case):
    files, completion = jobs.compose(*case)
    return files, json.loads(completion)


def test_mixed_and_repeated_explicit_jobs(case):
    files, body = result(case)
    assert body["job_count"] == 12
    rows = body["jobs"]
    assert [r["status"] for r in rows] == [
        "native_descriptive_receipt_completed", "native_descriptive_receipt_completed",
        "native_descriptive_receipt_completed", "native_descriptive_receipt_completed",
        "native_descriptive_receipt_completed", "preflight_blocked", "job_refused", "preflight_blocked",
        "preflight_only_completed", "rights_review_required", "job_refused", "native_descriptive_receipt_completed",
    ]
    assert rows[0]["native_receipt_sha256"] == rows[11]["native_receipt_sha256"]
    assert rows[0]["native_receipt_sha256"] != rows[1]["native_receipt_sha256"]
    assert rows[0]["preflight_receipt_sha256"] == rows[11]["preflight_receipt_sha256"]
    assert rows[0]["preflight_receipt_sha256"] != rows[1]["preflight_receipt_sha256"]  # metadata length differs
    assert rows[6]["failure"]["code"] == "pin_mismatch"
    assert rows[10]["failure"]["code"] == "invalid_local_path"
    assert rows[5]["native_dispatch_attempted"] is False and rows[8]["native_dispatch_attempted"] is False
    assert rows[9]["native_dispatch_attempted"] is False and rows[11]["native_dispatch_attempted"] is True
    assert list(n for n in files if n.endswith("-private-native.json")) == ["job-0004-private-native.json"]
    assert not any(body["assertions"].values())


def test_native_exact_parity_and_redacted_outputs(case):
    files, body = result(case)
    source = sdk.PinnedBytes.read(case[0].parent / "portfolio-data.json",
                                  sdk.sha256((case[0].parent/"portfolio-data.json").read_bytes()))
    expected = sdk.run_portfolio(sdk.PortfolioRequest(source))
    assert files["job-0004-private-native.json"] == expected.receipt
    assert files["job-0004-native-summary.json"] == expected.redacted_summary()
    for name, raw in files.items():
        if name.endswith("-private-native.json"):
            continue
        for forbidden in (b"PRIVATE_SECRET_INVALID_SOURCE", b"PrivateStrategyName", b"strategy-data.txt",
                          b"2026-01-02", b"nav_base_minor", b"0.005"):
            assert forbidden not in raw
    for row in body["jobs"]:
        for item in row["artifacts"]:
            assert item["sha256"] == sdk.sha256(files[item["file"]])


def test_full_repeat_and_exact_readback(case, tmp_path):
    a = jobs.compose(*case)
    b = jobs.compose(*case)
    assert a == b
    output = tmp_path / "output"
    written = jobs.run(*case, output)
    check = jobs.verify(*case, output, written["job_run_sha256"])
    assert check["exact_local_recomputation"] and check["output_files"] == len(a[0])+1
    with pytest.raises(FileExistsError):
        jobs.run(*case, output)


def test_redacted_completion_no_source_info(case):
    _, content = jobs.compose(*case)
    for v in (b"source.txt", b"PrivateStrategyName", b"calendar_daily", b"2024-01-17",
              b"source_sha256", b"PRIVATE_SECRET_INVALID_SOURCE", b"gross-meta.json"):
        assert v not in content
    obj = json.loads(content)
    claimed = obj.pop("content_sha256")
    assert claimed == sdk.sha256(canonical(obj))


def repin(case, mutate):
    path, _ = case
    doc = json.loads(path.read_bytes())
    mutate(doc)
    raw = canonical(doc) + b"\n"
    path.write_bytes(raw)
    return path, sdk.sha256(raw)


@pytest.mark.parametrize("name", ["../other.txt", "CON.txt", "x.exe", "C:/private.txt", "manifest.json"])
def test_traversal_and_unsafe_names_manifest_refusal(case, name):
    changed = repin(case, lambda m: m["jobs"][0]["source"].update(file=name))
    with pytest.raises(ValueError):
        jobs.compose(*changed)


def test_duplicate_job_labels(case):
    changed = repin(case, lambda m: m["jobs"][1].update(job_id="privatestrategyname"))
    with pytest.raises(ValueError):
        jobs.compose(*changed)


def test_job_bound(case):
    changed = repin(case, lambda m: m["jobs"].append({**m["jobs"][0], "job_id": "extra"}))
    with pytest.raises(ValueError):
        jobs.compose(*changed)


@pytest.mark.parametrize("key,value", [("family", "automatic"), ("mode", "live"), ("output", "share_public")])
def test_explicit_modes(case, key, value):
    changed = repin(case, lambda m: m["jobs"][0].update({key: value}))
    with pytest.raises(ValueError):
        jobs.compose(*changed)


def test_preflight_only_no_private_native_request(case):
    changed = repin(case, lambda m: m["jobs"][8].update(output="private_native_and_redacted"))
    with pytest.raises(ValueError):
        jobs.compose(*changed)


def test_manifest_wrong_pin(case):
    with pytest.raises(ValueError):
        jobs.compose(case[0], "0"*64)


@pytest.mark.parametrize("kind", ["tamper", "add", "remove", "completion"])
def test_replay_rejects_output_inventory_or_content(case, tmp_path, kind):
    output = tmp_path / "output"
    p = jobs.run(*case, output)["job_run_sha256"]
    if kind == "tamper":
        (output / "job-0001-native-summary.json").write_bytes(b"tampered")
    elif kind == "add":
        (output / "extra.json").write_bytes(b"extra")
    elif kind == "remove":
        (output / "job-0001-native-summary.json").unlink()
    else:
        (output / jobs.COMPLETE).write_bytes(b"changed")
    with pytest.raises(ValueError):
        jobs.verify(*case, output, p)


def test_changed_original_pin_is_replayed_refusal(case, tmp_path):
    output = tmp_path / "output"
    p = jobs.run(*case, output)["job_run_sha256"]
    (case[0].parent / "strategy-data.txt").write_bytes(b"changed")
    with pytest.raises(ValueError):
        jobs.verify(*case, output, p)


def test_job_failure_isolated_after_preflight(case, monkeypatch):
    original = sdk.run_strategy
    def reject_one(req):
        if req.basis == "gross":
            raise sdk.LocalValidationError("native_rejected")
        return original(req)
    monkeypatch.setattr(sdk, "run_strategy", reject_one)
    _, body = result(case)
    assert body["jobs"][1]["status"] == "job_refused"
    assert body["jobs"][1]["failure"]["code"] == "native_rejected"
    assert body["jobs"][1]["preflight_status"] == "preflight_ready_for_designated_native_validation"
    assert body["jobs"][1]["native_dispatch_attempted"] is True
    assert body["jobs"][11]["status"] == "native_descriptive_receipt_completed"


def test_withheld_portfolio_is_not_success(case):
    path, _ = case
    doc = json.loads((path.parent/"portfolio-data.json").read_bytes())
    doc["positions"][0]["mark"] = None
    raw = canonical(doc)
    (path.parent/"portfolio-data.json").write_bytes(raw)
    changed = repin(case, lambda m: m["jobs"][3]["source"].update(sha256=sdk.sha256(raw)))
    _, body = result(changed)
    assert body["jobs"][3]["native_status"] == "support_withheld"
    assert body["jobs"][3]["status"] == "native_result_withheld_or_mismatch"
    assert body["jobs"][11]["status"] == "native_descriptive_receipt_completed"


def test_no_network(case, monkeypatch):
    import socket
    def refuse(*a, **kw):
        pytest.fail("unexpected network interaction")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    assert result(case)[1]["job_count"] == 12
